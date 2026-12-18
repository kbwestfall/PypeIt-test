"""
The scheduler of the new engine: runs each dataset's job on a pool of workers, with the
cloud stages around it when they are requested.

Jobs start strictly in the order given (slowest first, each after the datasets it
depends on; see :func:`pypeit_test.engine.order_for_dependencies`).  A job waiting for a
dataset it depends on therefore always waits for one that has already started, so the
waits can't deadlock.

Before a job can start it is *admitted*: its disk footprint is reserved within the disk
budget, and, with FETCH, its raw directories are downloaded.  One admitting thread
works through the queue in order, ahead of the workers, so downloads overlap with the
jobs that are running.  It admits at most as many jobs ahead as there are workers.

When a job finishes, its logs and results are uploaded (UPLOAD), and with CLEANUP:

- a raw directory is deleted when no admitted, unfinished job needs it (reference
  counting, so a directory shared by several datasets, or read by the datasets that
  depend on its own, is fetched once and kept until the last of them finishes);
- a dataset's output directory is deleted when it and every dataset in the run that
  depends on it have finished (their vet tests read its products).

The budget counts, from admission until CLEANUP releases them:

- each held raw directory's downloaded bytes, once, however many jobs share it;
- each admitted dataset's product disk use, from ``timings.json``;
- a fixed reserve for the PypeIt cache (see :class:`Scheduler`).

A job that doesn't fit waits, and so do the jobs behind it.  A job that can't fit
while other jobs are admitted or running still runs once they have all finished, alone,
with a warning.
"""
import dataclasses
import threading
import traceback

from pypeit import log

from . import cloud

CACHE_RESERVE = 20 * 2**30
"""
The disk, in bytes, reserved in a disk budget for the PypeIt cache (telluric grids,
archived wavelength solutions), which every dataset in a pod shares and which is never
cleaned up.  The two TelFit telluric grids alone are 7.7 GiB each.
``pypeit_test kube devsuite`` includes it when it sizes a job's disk.
"""


@dataclasses.dataclass
class CloudStages:
    """
    Which cloud stages a run uses, and what they need.

    Parameters
    ----------
    raw_root : pathlib.Path
        The local ``RAW_DATA``.
    source : pypeit_test.transport.Mirror, optional
        The mirror FETCH downloads from; None means no FETCH.
    manifest : dict, optional
        The mirror's manifest; required with ``source``.
    destination : pypeit_test.transport.Destination, optional
        Where UPLOAD sends each dataset's logs and results; None means no UPLOAD.
    cleanup : bool, optional
        Run CLEANUP.
    ledger : pypeit_test.cloud.Ledger, optional
        Records what FETCH downloads; required with ``source`` or ``cleanup``.
    """
    raw_root: object
    source: object = None
    manifest: dict | None = None
    destination: object = None
    cleanup: bool = False
    ledger: object = None


@dataclasses.dataclass
class _Raw:
    """
    The state of one raw directory in the run.
    """
    refs: int = 0
    held: bool = False
    nbytes: int = 0
    fetched: threading.Event = dataclasses.field(default_factory=threading.Event)
    errors: list = dataclasses.field(default_factory=list)


@dataclasses.dataclass
class _Job:
    """
    The state of one dataset's job.
    """
    plan: object
    raw_dirs: list
    products: int
    index: int
    admitted: bool = False
    fetch_done: bool = False
    started: bool = False
    finished: bool = False
    products_held: bool = False
    errors: list = dataclasses.field(default_factory=list)
    result: object = None
    done: threading.Event = dataclasses.field(default_factory=threading.Event)


class Scheduler:
    """
    Run the jobs of a set of plans; see the module docstring.

    The cache reserve (:data:`CACHE_RESERVE`, 20 GiB) is counted once for the run when
    there is a budget.  It is an estimate, to be revised from the disk use measured on
    Nautilus.

    Parameters
    ----------
    plans : list
        The plans, in the order the jobs must start.  Each has ``dataset`` (with
        ``name`` and ``depends_on``) and ``context.workdir``.
    run_job : callable
        Called as ``run_job(plan, dependencies)`` to run a job, where
        ``dependencies`` maps the name of each dataset in the run that the plan's
        depends on to a :class:`threading.Event` set when its job finishes.  Returns
        the job's result, which has an ``errors`` list.
    stop_job : callable
        Called as ``stop_job(plan, errors)`` for a job that can't run (e.g. its FETCH
        failed).  Returns the job's result.
    threads : int, optional
        The number of workers.
    raw_dirs : dict, optional
        Maps each dataset's name to the raw directories its job reads (relative to
        ``RAW_DATA``).  Only needed with FETCH or CLEANUP.
    products : dict, optional
        Maps each dataset's name to its product disk use, in bytes.  Only needed with a
        budget.
    budget : int, optional
        The disk budget, in bytes; None for no budget.
    stages : CloudStages, optional
        The cloud stages; None for none.
    """

    def __init__(
        self, plans, run_job, stop_job, threads=1, raw_dirs=None, products=None, budget=None,
        stages=None
    ):
        self.run_job = run_job
        self.stop_job = stop_job
        self.threads = threads
        self.budget = budget
        self.stages = stages
        self.fetch = stages is not None and stages.source is not None
        self.cleanup = stages is not None and stages.cleanup
        raw_dirs = {} if raw_dirs is None else raw_dirs
        products = {} if products is None else products
        self.jobs = [
            _Job(
                plan=plan, raw_dirs=list(raw_dirs.get(plan.dataset.name, [])),
                products=products.get(plan.dataset.name, 0), index=i
            )
            for i, plan in enumerate(plans)
        ]
        self.by_name = {job.plan.dataset.name: job for job in self.jobs}
        # The datasets in the run that depend on each one
        self.dependents = {name: [] for name in self.by_name}
        for job in self.jobs:
            for dep in job.plan.dataset.depends_on:
                if dep in self.dependents:
                    self.dependents[dep].append(job.plan.dataset.name)
        self.raws = {raw: _Raw() for job in self.jobs for raw in job.raw_dirs}
        self.reserved = 0 if budget is None else CACHE_RESERVE
        self.next_start = 0
        self.lock = threading.Condition()

    # --- admission

    def _active(self):
        """
        Return True if a job is admitted or running; the caller holds the lock.
        """
        return any(j.admitted and not j.finished for j in self.jobs)

    def _raw_cost(self, raw):
        """
        Return the bytes a raw directory adds to the budget if it isn't held yet.
        """
        if not self.fetch or self.raws[raw].held:
            return 0
        return cloud.missing_bytes(self.stages.manifest, raw, self.stages.raw_root)

    def _admit_one(self, job):
        """
        Wait until a job can be admitted, reserve its footprint, and fetch its raw
        directories.
        """
        name = job.plan.dataset.name
        with self.lock:
            while True:
                ahead = len([j for j in self.jobs if j.admitted and not j.started])
                if ahead < self.threads:
                    costs = {raw: self._raw_cost(raw) for raw in job.raw_dirs}
                    need = sum(costs.values()) + job.products
                    if self.budget is None or self.reserved + need <= self.budget:
                        break
                    if not self._active():
                        log.warning(
                            f'{name}: its disk footprint ({_gib(need)}) doesn\'t fit the disk '
                            f'budget ({_gib(self.budget)}, {_gib(self.reserved)} in use); '
                            'running it alone'
                        )
                        break
                self.lock.wait()
            to_fetch = []
            for raw in job.raw_dirs:
                state = self.raws[raw]
                state.refs += 1
                if not state.held:
                    state.held = True
                    state.nbytes = costs[raw]
                    self.reserved += state.nbytes
                    state.fetched.clear()
                    state.errors = []
                    to_fetch.append(raw)
            self.reserved += job.products
            job.products_held = True
            job.admitted = True

        for raw in to_fetch:
            if self.fetch:
                self._fetch(raw)
            self.raws[raw].fetched.set()
        for raw in job.raw_dirs:
            self.raws[raw].fetched.wait()
            job.errors += self.raws[raw].errors
        with self.lock:
            job.fetch_done = True
            self.lock.notify_all()

    def _fetch(self, raw):
        """
        FETCH one raw directory, recording any problems in its state.
        """
        log.info(f'FETCH {raw}')
        try:
            fetched, errors = cloud.fetch_raw(
                self.stages.source, self.stages.manifest, raw, self.stages.raw_root,
                self.stages.ledger
            )
        except Exception:
            errors = [f'FETCH {raw} failed:\n{traceback.format_exc()}']
        self.raws[raw].errors = errors
        if len(errors) > 0:
            log.error(f'FETCH {raw} failed:\n    ' + '\n    '.join(errors))
        else:
            log.info(f'FETCH {raw}: {cloud.fetch_summary(self.stages.manifest, raw, fetched)}')

    def _admitter(self):
        """
        Admit the jobs in order.  An unexpected exception stops only the job being
        admitted.
        """
        for job in self.jobs:
            try:
                self._admit_one(job)
            except Exception:
                message = f'Exception while admitting the job:\n{traceback.format_exc()}'
                log.error(f'{job.plan.dataset.name}: {message}')
                with self.lock:
                    job.errors.append(message)
                    job.admitted = True
                    job.fetch_done = True
                    self.lock.notify_all()

    # --- running

    def _worker(self):
        """
        Start the next admitted job, in order, until every job has started.
        """
        while True:
            with self.lock:
                while (
                    self.next_start < len(self.jobs)
                    and not self.jobs[self.next_start].fetch_done
                ):
                    self.lock.wait()
                if self.next_start == len(self.jobs):
                    return
                job = self.jobs[self.next_start]
                self.next_start += 1
                job.started = True
                self.lock.notify_all()
            self._run(job)

    def _run(self, job):
        """
        Run one job and its UPLOAD, then release what it held.
        """
        plan = job.plan
        dependencies = {
            dep: self.by_name[dep].done for dep in plan.dataset.depends_on if dep in self.by_name
        }
        try:
            if len(job.errors) > 0:
                job.result = self.stop_job(plan, job.errors)
            else:
                job.result = self.run_job(plan, dependencies)
        except Exception:
            job.result = self.stop_job(plan, [f'Exception: {traceback.format_exc()}'])
        finally:
            # The jobs that depend on this one wait only for its products
            job.done.set()
        try:
            if self.stages is not None and self.stages.destination is not None:
                self._upload(job)
        finally:
            self._release(job)

    def _upload(self, job):
        """
        UPLOAD a job's logs and results; a failure is recorded as a job error.
        """
        name = job.plan.dataset.name
        try:
            uploaded, errors = cloud.upload_dataset(
                self.stages.destination, job.plan.context.workdir, name
            )
        except Exception:
            uploaded, errors = 0, [traceback.format_exc()]
        if len(errors) > 0:
            job.result.errors += [f'UPLOAD failed: {e}' for e in errors]
            log.error(f'UPLOAD {name} failed:\n    ' + '\n    '.join(errors))
        else:
            log.info(f'UPLOAD {name}: {uploaded} file(s) to {self.stages.destination}')

    def _release(self, job):
        """
        Mark a job finished, and CLEANUP the raw directories and products no unfinished
        job needs.

        Raw directories are deleted while the lock is held, so that a job admitted at
        the same time can't count on a directory that is being deleted; deleting the
        fetched files is quick.  Output directories, which can be large, are deleted
        without the lock: no other job uses them.
        """
        with self.lock:
            job.finished = True
            for raw in job.raw_dirs:
                state = self.raws[raw]
                state.refs -= 1
                if state.refs == 0 and self.cleanup:
                    try:
                        n = cloud.cleanup_raw(raw, self.stages.raw_root, self.stages.ledger)
                        if n > 0:
                            log.info(f'CLEANUP {raw}: deleted {n} fetched file(s)')
                    except OSError as e:
                        log.error(f'CLEANUP {raw} failed: {e}')
                    state.held = False
                    self.reserved -= state.nbytes
                    state.nbytes = 0
            names = [job.plan.dataset.name] + [
                d for d in job.plan.dataset.depends_on if d in self.by_name
            ]
            workdirs = []
            for name in names:
                candidate = self.by_name[name]
                if (
                    self.cleanup and candidate.finished and candidate.products_held
                    and all(self.by_name[d].finished for d in self.dependents[name])
                ):
                    candidate.products_held = False
                    workdirs.append(candidate)
            self.lock.notify_all()

        for candidate in workdirs:
            cloud.cleanup_workdir(candidate.plan.context.workdir)
            log.info(f'CLEANUP {candidate.plan.dataset.name}: deleted its output directory')

        with self.lock:
            for candidate in workdirs:
                self.reserved -= candidate.products
            self.lock.notify_all()

    def run(self):
        """
        Run every job.

        Returns
        -------
        list
            The jobs' results, in the order of the plans.
        """
        admitter = threading.Thread(target=self._admitter, daemon=True)
        workers = [threading.Thread(target=self._worker) for _ in range(self.threads)]
        admitter.start()
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()
        admitter.join()
        return [job.result for job in self.jobs]


def _gib(nbytes):
    """
    Format a number of bytes in GiB.
    """
    return f'{nbytes / 2**30:.2f} GiB'
