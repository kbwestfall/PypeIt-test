"""
The steps of the new engine: one class per PypeIt script a dataset's testing path runs.

Each :class:`Step` wraps one step table of a dataset's ``dataset.toml`` (a
:class:`pypeit_test.config.Step`) and declares:

- :meth:`Step.requires`: the step kinds whose products it consumes;
- :meth:`Step.inputs`: the files and directories that must exist before it runs (its
  input files in the dataset's directory, and the raw data if it reads it);
- :meth:`Step.commands`: the commands it runs, in order;
- :meth:`Step.outputs`: the products it must leave behind, checked after it runs, so
  that a script that exits with status 0 but writes nothing fails at the step.

:meth:`Step.run` runs the commands and returns a :class:`StepResult`.  The classes are
ported from the ``PypeItTest`` subclasses in :mod:`pypeit_test.pypeit_tests`, which
the old engine keeps using until cut-over.
"""
import dataclasses
import datetime
import hashlib
import json
from importlib import resources
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback

import numpy as np
import psutil
from astropy.table import Table

import pypeit
from pypeit import calibrations
from pypeit import inputfiles

from . import paths


@dataclasses.dataclass
class Context:
    """
    What the steps of one dataset need to know about the run.

    Parameters
    ----------
    dataset : pypeit_test.config.Dataset
        The dataset.
    workdir : pathlib.Path
        The dataset's output directory, ``<redux_out>/<instrument>/<setup>``.
    redux_out : pathlib.Path
        The run's output directory.
    default_unregistered : bool, optional
        The dataset is the default one built for an unregistered raw directory, which
        must contain exactly one configuration.
    coverage : bool, optional
        Run the PypeIt scripts under ``coverage``.
    ignore_calibs : bool, optional
        Reduce without reusing existing calibrations (``run_pypeit -m``).
    """
    dataset: object
    workdir: Path
    redux_out: Path
    default_unregistered: bool = False
    coverage: bool = False
    ignore_calibs: bool = False

    @property
    def raw_dir(self):
        """
        The dataset's raw-data directory.
        """
        return self.dataset.raw_dir

    def has_kind(self, kind):
        """
        Check whether the dataset has a step of a given kind.

        Parameters
        ----------
        kind : str
            The step kind.

        Returns
        -------
        bool
            True if the dataset has at least one step of this kind.
        """
        return any(step.kind == kind for step in self.dataset.steps)

    @property
    def products_dir(self):
        """
        The directory holding the reduction products.

        This is :attr:`workdir`, except for a dataset whose ``.pypeit`` file is written
        by ``pypeit_setup``: its products are in ``<workdir>/<instrument>_A``.
        """
        if self.has_kind('pypeit_setup'):
            return self.workdir / f'{self.dataset.instrument}_A'
        return self.workdir

    def pypeit_file(self, std=False):
        """
        Return the ``.pypeit`` file a reduction uses, in the products directory.

        Parameters
        ----------
        std : bool, optional
            Return the file of the standards reduction instead of the main one.

        Returns
        -------
        pathlib.Path
            The file.  For the main reduction of a dataset with a ``[[pypeit_setup]]``
            step, it is the file ``pypeit_setup`` writes; otherwise it is the copy of
            the dataset's file written by :meth:`write_pypeit_file`.

        Raises
        ------
        ValueError
            Raised if the dataset has no such reduction.
        """
        if not std and self.has_kind('pypeit_setup'):
            return self.products_dir / f'{self.dataset.instrument}_A.pypeit'
        for step in self.dataset.steps:
            if step.kind == 'reduce' and step.std == std and step.pypeit_file is not None:
                return self.products_dir / step.pypeit_file
        label = 'standards reduction' if std else 'reduction'
        raise ValueError(f'{self.dataset.name} has no {label} with a .pypeit file')

    def write_pypeit_file(self, std=False):
        """
        Copy a reduction's ``.pypeit`` file into the products directory, pointing its
        data block at the dataset's raw data.

        Nothing is written for a file that ``pypeit_setup`` writes.

        Parameters
        ----------
        std : bool, optional
            Write the file of the standards reduction instead of the main one.

        Returns
        -------
        pathlib.Path
            The file, as returned by :meth:`pypeit_file`.
        """
        outfile = self.pypeit_file(std=std)
        if not std and self.has_kind('pypeit_setup'):
            return outfile
        template = self.dataset.directory / outfile.name
        write_pypeit_file(template, self.raw_dir, outfile)
        return outfile


def write_pypeit_file(template, raw_dir, outfile):
    """
    Write a copy of a ``.pypeit`` file whose data block reads a given raw directory.

    Parameters
    ----------
    template : pathlib.Path
        The ``.pypeit`` file to copy.
    raw_dir : pathlib.Path
        The raw-data directory to read.
    outfile : pathlib.Path
        The file to write; its directory is created if needed.
    """
    lines = template.read_text().splitlines(keepends=True)
    for i, line in enumerate(lines[:-1]):
        if 'data read' in line:
            prefix = ' path ' if 'path' in lines[i+1] else ' '
            lines[i+1] = f'{prefix}{raw_dir}/\n'
    outfile.parent.mkdir(parents=True, exist_ok=True)
    outfile.write_text(''.join(lines))


@dataclasses.dataclass
class Command:
    """
    One command a step runs.

    Parameters
    ----------
    argv : list of str
        The command and its arguments.
    log_file : pathlib.Path
        The file that receives the command's output.
    cwd : pathlib.Path
        The directory the command runs in; created if needed.
    env : dict, optional
        Environment variables to set, in addition to the current environment.
    coverage : bool, optional
        The command is a PypeIt script, which runs under ``coverage`` when the run
        collects coverage.
    """
    argv: list
    log_file: Path
    cwd: Path
    env: dict | None = None
    coverage: bool = True


@dataclasses.dataclass
class ProcessResult:
    """
    The outcome of one command.

    Parameters
    ----------
    argv : list of str
        The command line actually run (including ``coverage``, if used).
    returncode : int
        The exit status.
    start, end : datetime.datetime
        When the command started and finished.
    max_mem : int
        The largest unique set size of the process seen, in bytes.
    pid : int
        The process id.
    """
    argv: list
    returncode: int
    start: datetime.datetime
    end: datetime.datetime
    max_mem: int
    pid: int


def coverage_options():
    """
    Return the options of ``coverage run`` used for every measured process.

    Each process writes its own data file (``--parallel-mode``), in its working
    directory; the files are combined at the end of the run.  PypeIt's own unit tests
    are left out of the measurement.

    Returns
    -------
    list of str
        The options.
    """
    return [
        '--source', 'pypeit', '--omit', str(resources.files('pypeit') / 'tests' / '*'),
        '--parallel-mode'
    ]


def coverage_command(argv):
    """
    Wrap a PypeIt script's command line in ``coverage run``.

    Parameters
    ----------
    argv : list of str
        The command line; its first element is the script's name.

    Returns
    -------
    list of str
        The wrapped command line.

    Raises
    ------
    FileNotFoundError
        Raised if the script is not on the ``PATH``; ``coverage`` needs its full path.
    """
    script = shutil.which(argv[0])
    if script is None:
        raise FileNotFoundError(f'Could not find {argv[0]} on the PATH')
    return [sys.executable, '-m', 'coverage', 'run'] + coverage_options() + [script] + argv[1:]


def run_command(command, coverage=False):
    """
    Run one command, sending its output to its log file and recording its peak memory.

    Parameters
    ----------
    command : Command
        The command.
    coverage : bool, optional
        Run it under ``coverage`` if it is a PypeIt script.

    Returns
    -------
    ProcessResult
        The outcome.
    """
    argv = [str(a) for a in command.argv]
    if coverage and command.coverage:
        argv = coverage_command(argv)
    env = None
    if command.env is not None:
        env = dict(os.environ) | {k: str(v) for k, v in command.env.items()}
    command.cwd.mkdir(parents=True, exist_ok=True)
    command.log_file.parent.mkdir(parents=True, exist_ok=True)
    max_mem = 0
    start = datetime.datetime.now()
    with command.log_file.open('a') as log_file:
        log_file.write(f'# {" ".join(argv)}\n')
        log_file.flush()
        with subprocess.Popen(
            argv, stdout=log_file, stderr=subprocess.STDOUT, cwd=command.cwd, env=env
        ) as child:
            try:
                process = psutil.Process(child.pid)
                returncode = None
                while returncode is None:
                    try:
                        max_mem = max(max_mem, process.memory_full_info().uss)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
                    try:
                        returncode = child.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                # An exception (e.g. Ctrl-C) may leave the child running; stop it, because
                # leaving the Popen context waits for it.
                if child.poll() is None:
                    child.terminate()
    return ProcessResult(
        argv=argv, returncode=returncode, start=start, end=datetime.datetime.now(),
        max_mem=max_mem, pid=child.pid
    )


@dataclasses.dataclass
class StepResult:
    """
    The outcome of one step, as recorded in the dataset's ``test_state.json``.

    Parameters
    ----------
    label : str
        The step's label, unique within its dataset.
    kind : str
        The step kind.
    stage : str
        The step's stage.
    description : str
        What the step does, for reports.
    status : str
        ``passed``, ``failed``, ``skipped`` (not run, because a step it requires did
        not succeed) or ``reused`` (not run, because a previous success is reused).
    start, end : datetime.datetime, optional
        When the step started and finished; None if it did not run.
    max_mem : int, optional
        The largest memory use of its commands, in bytes.
    logs : list of str
        Its commands' log files.
    commands : list of list of str
        The command lines it ran.
    messages : list of str
        Errors and notes, for reports.
    inputs_hash : str, optional
        The hash of its inputs (see :meth:`Step.inputs_hash`).
    pypeit_version : str, optional
        The PypeIt version it ran with.
    """
    label: str
    kind: str
    stage: str
    description: str
    status: str
    start: datetime.datetime | None = None
    end: datetime.datetime | None = None
    max_mem: int | None = None
    logs: list = dataclasses.field(default_factory=list)
    commands: list = dataclasses.field(default_factory=list)
    messages: list = dataclasses.field(default_factory=list)
    inputs_hash: str | None = None
    pypeit_version: str | None = None

    @property
    def duration(self):
        """
        The step's run time, as a :class:`datetime.timedelta`; None if it did not run.
        """
        return None if self.start is None or self.end is None else self.end - self.start

    def to_dict(self):
        """
        Return the result as a JSON-serializable dictionary.

        Returns
        -------
        dict
            The fields, with the times as ISO 8601 strings, plus ``duration`` in
            seconds.
        """
        data = dataclasses.asdict(self)
        for key in ['start', 'end']:
            data[key] = None if data[key] is None else data[key].isoformat()
        data['duration'] = None if self.duration is None else self.duration.total_seconds()
        return data

    @classmethod
    def from_dict(cls, data):
        """
        Rebuild a result from :meth:`to_dict`'s output.

        Parameters
        ----------
        data : dict
            The dictionary.

        Returns
        -------
        StepResult
            The result.
        """
        names = {f.name for f in dataclasses.fields(cls)}
        values = {k: v for k, v in data.items() if k in names}
        for key in ['start', 'end']:
            if values.get(key) is not None:
                values[key] = datetime.datetime.fromisoformat(values[key])
        return cls(**values)


class Step:
    """
    Base class of the steps.

    Parameters
    ----------
    context : Context
        The dataset and run.
    cfg : pypeit_test.config.Step
        The step's table from ``dataset.toml``.
    label : str
        The step's label, unique within the dataset (see :func:`build_steps`).
    """

    requires_kinds = ()
    """The step kinds whose products this step consumes."""

    reads_raw = False
    """Whether the step reads the dataset's raw data."""

    def __init__(self, context, cfg, label):
        self.context = context
        self.cfg = cfg
        self.label = label

    def __repr__(self):
        return f'{type(self).__name__}({self.context.dataset.name}, {self.label})'

    @property
    def kind(self):
        """
        The step kind.
        """
        return self.cfg.kind

    @property
    def stage(self):
        """
        The step's stage: ``PREP``, ``REDUCE``, ``AFTERBURN`` or ``QL``.
        """
        return self.cfg.stage

    @property
    def dataset(self):
        """
        The step's dataset.
        """
        return self.context.dataset

    def description(self):
        """
        Return what the step does, for reports; e.g. ``pypeit_sensfunc``.
        """
        return self.kind

    def requires(self):
        """
        Return the step kinds that must succeed before this step runs.

        Returns
        -------
        list of str
            :attr:`requires_kinds` and the table's ``after``, each once.  Kinds the
            dataset doesn't have are included; the plan ignores them.
        """
        return list(dict.fromkeys(list(self.requires_kinds) + list(self.cfg.after)))

    def input_files(self):
        """
        Return the dataset's input files the step names.

        Returns
        -------
        list of pathlib.Path
            The files, in the dataset's directory.
        """
        return [
            self.dataset.directory / getattr(self.cfg, f.name)
            for f in dataclasses.fields(self.cfg)
            if 'input_file' in f.metadata and getattr(self.cfg, f.name) is not None
        ]

    def inputs(self):
        """
        Return the files and directories that must exist before the step runs.

        Returns
        -------
        list of pathlib.Path
            The step's input files, and the raw-data directory if it reads it.
        """
        return self.input_files() + ([self.context.raw_dir] if self.reads_raw else [])

    def inputs_hash(self):
        """
        Return a hash of everything the step's result depends on, apart from the
        products of the steps it requires.

        The hash covers the step's table, the contents of its input files, the names
        and sizes of the raw files it reads, and the options of the run that change
        what it does.  ``--reuse`` reuses a previous success only if the hash is
        unchanged.

        Returns
        -------
        str
            The SHA-256 hex digest.
        """
        digest = hashlib.sha256()
        table = dataclasses.asdict(self.cfg)
        table['ignore_calibs'] = self.context.ignore_calibs
        digest.update(json.dumps(table, sort_keys=True, default=str).encode())
        for path in self.input_files():
            digest.update(path.name.encode())
            digest.update(path.read_bytes() if path.is_file() else b'<missing>')
        if self.reads_raw:
            raw_dir = self.context.raw_dir
            if raw_dir.is_dir():
                for path in sorted(raw_dir.rglob('*')):
                    if path.is_file():
                        digest.update(f'{path.relative_to(raw_dir)}:{path.stat().st_size}'
                                      .encode())
            else:
                digest.update(b'<no raw data>')
        return digest.hexdigest()

    def log_file(self, suffix=None):
        """
        Return the log file of one of the step's commands.

        Parameters
        ----------
        suffix : str, optional
            Distinguishes the commands of a step that runs several.

        Returns
        -------
        pathlib.Path
            ``<workdir>/logs/<label>[.<suffix>].log``.
        """
        name = self.label if suffix is None else f'{self.label}.{suffix}'
        return self.context.workdir / 'logs' / f'{name}.log'

    def prepare(self):
        """
        Do any work needed before the commands are built, e.g. write files they read.

        Returns
        -------
        list of str
            Notes for the step's report.
        """
        return []

    def commands(self):
        """
        Return the commands to run, in order.

        Called after :meth:`prepare`, when the products of the required steps exist.

        Returns
        -------
        list of Command
            The commands.
        """
        raise NotImplementedError

    def outputs(self):
        """
        Return the products the step must leave behind.

        Returns
        -------
        list of tuple
            ``(directory, pattern)`` pairs: each glob pattern, relative to its
            directory, must match at least one file after the step runs.
        """
        return []

    def output_problems(self):
        """
        Check the step's products after it runs.

        Returns
        -------
        list of str
            One message per pattern of :meth:`outputs` that matches no file.
        """
        return [
            f'Expected output not found: {directory / pattern}'
            for directory, pattern in self.outputs() if len(find_files(directory, pattern)) == 0
        ]

    def run(self):
        """
        Run the step: :meth:`prepare`, then each command until one fails, then check
        :meth:`outputs`.

        Returns
        -------
        StepResult
            The outcome; ``status`` is ``passed`` or ``failed``.  Exceptions are
            recorded in it rather than raised.
        """
        result = StepResult(
            label=self.label, kind=self.kind, stage=self.stage,
            description=self.description(), status='failed',
            start=datetime.datetime.now(), max_mem=0, pypeit_version=pypeit.__version__
        )
        try:
            result.inputs_hash = self.inputs_hash()
            result.messages += self.prepare()
            failed = False
            for command in self.commands():
                result.logs.append(str(command.log_file))
                process = run_command(command, coverage=self.context.coverage)
                result.commands.append(process.argv)
                result.max_mem = max(result.max_mem, process.max_mem)
                if process.returncode != 0:
                    result.messages.append(
                        f'{Path(command.argv[0]).name} exited with status '
                        f'{process.returncode}; see {command.log_file}'
                    )
                    failed = True
                    break
            if not failed:
                problems = self.output_problems()
                result.messages += problems
                failed = len(problems) > 0
            result.status = 'failed' if failed else 'passed'
        except Exception:
            result.messages.append(f'Exception in {self}:\n{traceback.format_exc()}')
            result.status = 'failed'
        result.end = datetime.datetime.now()
        return result


def find_files(directory, pattern):
    """
    Return the files in a directory matching a glob pattern.

    Parameters
    ----------
    directory : pathlib.Path
        The directory, taken literally.
    pattern : str
        The pattern, relative to the directory; ``**`` matches any depth.

    Returns
    -------
    list of pathlib.Path
        The matching files (not directories), sorted.
    """
    return sorted(p for p in directory.glob(pattern) if p.is_file())


def _det_label(detector):
    """
    Return the label of a detector or mosaic in log-file names, e.g. ``DET1`` or
    ``DET(1,5)``.
    """
    return f'DET{detector}'.replace(' ', '')


def _frame_label(frame):
    """
    Return a raw frame's name without its ``.fits`` or ``.fits.gz`` extension.
    """
    name = Path(frame).name
    for ext in ['.gz', '.fits']:
        if name.endswith(ext):
            name = name[:-len(ext)]
    return name


class PypeItSetup(Step):
    """
    Run ``pypeit_setup`` to write the ``.pypeit`` file the main reduction uses.

    For the default dataset of an unregistered raw directory, the step fails if
    ``pypeit_setup`` finds more than one configuration.
    """
    reads_raw = True

    def description(self):
        return 'pypeit_setup'

    def commands(self):
        workdir = self.context.workdir
        argv = [
            'pypeit_setup', '-r', self.context.raw_dir, '-s', self.dataset.instrument,
            '-c', 'all', '-o', '--output_path', workdir
        ]
        return [Command(argv=argv, log_file=self.log_file(), cwd=workdir)]

    def outputs(self):
        pypeit_file = self.context.pypeit_file()
        return [(pypeit_file.parent, pypeit_file.name)]

    def output_problems(self):
        problems = super().output_problems()
        if self.context.default_unregistered:
            instr = self.dataset.instrument
            found = sorted(self.context.workdir.glob(f'{instr}_*/{instr}_*.pypeit'))
            if len(found) > 1:
                configs = ', '.join(p.stem[len(instr)+1:] for p in found)
                problems.append(
                    f'pypeit_setup found {len(found)} configurations ({configs}) in '
                    f'{self.context.raw_dir}; an unregistered dataset must have exactly one'
                )
        return problems


class CalibStepByStep(Step):
    """
    Run ``pypeit_run_to_calibstep`` for each calibration step, science frame and
    detector.
    """
    requires_kinds = ('pypeit_setup',)
    reads_raw = True

    def description(self):
        return 'calib step-by-step'

    def prepare(self):
        self.context.write_pypeit_file()
        return []

    def commands(self):
        pypeit_file = self.context.pypeit_file()
        spectrograph = inputfiles.PypeItFile.from_file(str(pypeit_file)).get_pypeitpar()[0]
        calibclass = (
            calibrations.MultiSlitCalibrations if spectrograph.pypeline in ['MultiSlit', 'Echelle']
            else calibrations.IFUCalibrations
        )
        return [
            Command(
                argv=[
                    'pypeit_run_to_calibstep', pypeit_file, step, '--science_frame', frame,
                    '--det', det
                ],
                log_file=self.log_file(f'{_frame_label(frame)}_{_det_label(det)}_{step}'),
                cwd=self.context.products_dir
            )
            for frame in self.cfg.files for det in self.cfg.detectors
            for step in calibclass.default_steps()
        ]


class Reduce(Step):
    """
    Run ``run_pypeit``.
    """
    requires_kinds = ('pypeit_setup',)
    reads_raw = True

    def requires(self):
        # A standards reduction has its own .pypeit file, not pypeit_setup's.
        kinds = super().requires()
        return [k for k in kinds if k != 'pypeit_setup'] if self.cfg.std else kinds

    def ignore_calibs(self):
        """
        Whether to reduce without reusing existing calibrations.
        """
        return self.cfg.ignore_calibs or self.context.ignore_calibs

    def description(self):
        return (
            f'pypeit{" standards" if self.cfg.std else ""}'
            f'{" (calib only)" if self.cfg.calib_only else ""}'
            f'{" (ignore calibrations)" if self.ignore_calibs() else ""}'
        )

    def prepare(self):
        self.context.write_pypeit_file(std=self.cfg.std)
        return []

    def run_pypeit_argv(self):
        """
        Return the ``run_pypeit`` command line.
        """
        argv = ['run_pypeit', self.context.pypeit_file(std=self.cfg.std), '-o']
        if self.ignore_calibs():
            argv.append('-m')
        if self.cfg.calib_only:
            argv.append('-c')
        return argv

    def commands(self):
        return [
            Command(argv=self.run_pypeit_argv(), log_file=self.log_file(),
                    cwd=self.context.products_dir)
        ]

    def outputs(self):
        products = self.context.products_dir
        patterns = [(products, 'Calibrations/*')]
        if not self.cfg.calib_only:
            patterns.append((products, 'Science/spec2d_*.fits'))
        return patterns


class Ncpu(Step):
    """
    Reduce again with ``run_pypeit --ncpu``, into the ``ncpu`` subdirectory, for
    comparison with the serial reduction.
    """
    requires_kinds = ('reduce',)
    reads_raw = True

    def description(self):
        return f'pypeit (--ncpu {self.cfg.ncpu})'

    def ncpu_dir(self):
        """
        The directory holding this reduction.
        """
        return self.context.products_dir / 'ncpu'

    def prepare(self):
        # Start from an empty directory: run_pypeit merges detectors into an existing
        # spec1d/spec2d, so stale products would show up as a serial/parallel mismatch.
        if self.ncpu_dir().is_dir():
            shutil.rmtree(self.ncpu_dir())
        self.ncpu_dir().mkdir(parents=True)
        self.context.write_pypeit_file()
        return []

    def commands(self):
        argv = ['run_pypeit', self.context.pypeit_file(), '-o']
        if self.context.ignore_calibs:
            argv.append('-m')
        argv += ['-r', self.ncpu_dir(), '--ncpu', self.cfg.ncpu]
        return [Command(argv=argv, log_file=self.log_file(), cwd=self.context.products_dir)]

    def outputs(self):
        return [(self.ncpu_dir(), 'Science/spec2d_*.fits')]


class StepByStep(Step):
    """
    Run ``pypeit_reduce_by_step`` for each reduction step, science frame and detector,
    in the ``step_by_step`` subdirectory, using the main reduction's calibrations.
    """
    requires_kinds = ('reduce',)
    reads_raw = True

    def description(self):
        return 'reduce step-by-step'

    def step_dir(self):
        """
        The directory the steps run in.
        """
        return self.context.products_dir / 'step_by_step'

    def prepare(self):
        calib_dir = self.context.products_dir / 'Calibrations'
        if not calib_dir.is_dir():
            raise FileNotFoundError(f'The reduction wrote no calibrations: {calib_dir}')
        self.step_dir().mkdir(parents=True, exist_ok=True)
        link = self.step_dir() / 'Calibrations'
        if link.is_symlink():
            link.unlink()
        elif link.exists():
            shutil.rmtree(link)
        link.symlink_to(calib_dir, target_is_directory=True)
        shutil.copy2(self.context.pypeit_file(), self.step_dir())
        return []

    def commands(self):
        name = self.context.pypeit_file().name
        return [
            Command(
                argv=['pypeit_reduce_by_step', name, frame, step, '--det', det],
                log_file=self.log_file(f'{_frame_label(frame)}_{_det_label(det)}_{step}'),
                cwd=self.step_dir()
            )
            for frame in self.cfg.files for det in self.cfg.detectors
            for step in ['process', 'findobj', 'extract']
        ]


class Sensfunc(Step):
    """
    Run ``pypeit_sensfunc`` on the standard star's ``spec1d`` file(s).
    """
    requires_kinds = ('reduce',)

    def description(self):
        return 'pypeit_sensfunc'

    def commands(self):
        products = self.context.products_dir
        std_files = sorted(products.glob(self.cfg.std_file))
        if len(std_files) == 0:
            raise FileNotFoundError(
                f'No standard-star file matches {products / self.cfg.std_file}'
            )
        argv = ['pypeit_sensfunc'] + std_files
        if self.cfg.sens_file is not None:
            argv += ['-s', self.dataset.directory / self.cfg.sens_file]
        return [Command(argv=argv, log_file=self.log_file(), cwd=products)]

    def outputs(self):
        return [(self.context.products_dir, 'sens_*.fits')]


class FluxSetup(Step):
    """
    Run ``pypeit_flux_setup``.
    """
    requires_kinds = ('reduce', 'sensfunc')

    def description(self):
        return 'pypeit_flux_setup'

    def commands(self):
        products = self.context.products_dir
        argv = ['pypeit_flux_setup', products, products / 'Science']
        return [Command(argv=argv, log_file=self.log_file(), cwd=products)]

    def outputs(self):
        return [(self.context.products_dir, '*.flux')]


class Flux(Step):
    """
    Run ``pypeit_flux_calib``.
    """
    requires_kinds = ('reduce', 'sensfunc')

    def description(self):
        return 'pypeit_flux'

    def commands(self):
        argv = ['pypeit_flux_calib', self.dataset.directory / self.cfg.file]
        return [Command(argv=argv, log_file=self.log_file(), cwd=self.context.products_dir)]


class Flexure(Step):
    """
    Run ``pypeit_multislit_flexure``.
    """
    requires_kinds = ('reduce',)

    def description(self):
        return 'pypeit_multislit_flexure'

    def commands(self):
        argv = ['pypeit_multislit_flexure', self.dataset.directory / self.cfg.file, 'testing_']
        return [Command(argv=argv, log_file=self.log_file(), cwd=self.context.products_dir)]

    def outputs(self):
        return [(self.context.products_dir, 'testing_*.fits')]


def _options_argv(options, placeholders=None):
    """
    Turn a step's ``options`` table into command-line arguments.

    Parameters
    ----------
    options : dict
        The options, in order; a value of True gives the option alone.
    placeholders : dict, optional
        Values (e.g. ``{calib_dir}``) to replace with paths.

    Returns
    -------
    list
        The arguments.
    """
    placeholders = {} if placeholders is None else placeholders
    argv = []
    for option, value in options.items():
        argv.append(option)
        if value is not True:
            argv.append(placeholders.get(value, value) if isinstance(value, str) else value)
    return argv


class Collate1d(Step):
    """
    Run ``pypeit_collate_1d``.
    """
    requires_kinds = ('reduce',)

    def description(self):
        return 'pypeit_collate'

    def prepare(self):
        # pypeit_collate_1d appends to these; start afresh so the step is repeatable.
        for name in ['collate_report.dat', 'collate_warnings.txt']:
            (self.context.products_dir / name).unlink(missing_ok=True)
        return []

    def commands(self):
        products = self.context.products_dir
        files = [p for pattern in self.cfg.files for p in sorted(products.glob(pattern))]
        if len(files) == 0:
            raise FileNotFoundError(
                f'No spec1d file in {products} matches {", ".join(self.cfg.files)}'
            )
        argv = (
            ['pypeit_collate_1d', '--spec1d_outdir', products, '--spec1d_files'] + files
            + _options_argv(self.cfg.options)
        )
        return [Command(argv=argv, log_file=self.log_file(), cwd=products)]

    def outputs(self):
        return [(self.context.products_dir, 'collate_report.dat')]


def merge_coadd1d_file(coadd_file, products_dir, outfile):
    """
    Write a copy of a ``.coadd1d`` file whose object names match the reduction.

    An object's name encodes its spatial position, which can shift by a pixel or two
    between PypeIt versions.  Each object in the file that is not in its ``spec1d``
    file's object list (the ``.txt`` file next to it) is replaced by the listed object
    nearest in position, if that is within 2 pixels.

    Parameters
    ----------
    coadd_file : pathlib.Path
        The dataset's ``.coadd1d`` file.
    products_dir : pathlib.Path
        The directory holding the reduction products; the file names in the
        ``.coadd1d`` file are relative to it.
    outfile : pathlib.Path
        The file to write.

    Returns
    -------
    list of str
        A note for each object that could not be matched.
    """
    original = inputfiles.Coadd1DFile.from_file(str(coadd_file))
    objects = {
        filename: Table.read(products_dir / Path(filename).with_suffix('.txt'),
                             format='ascii.fixed_width')['name']
        for filename in sorted(set(original.data['filename']))
    }
    notes = []
    obj_ids = []
    for filename, obj_id in zip(original.data['filename'], original.data['obj_id']):
        listed = objects[filename]
        prefix = next((p for p in ['SPAT', 'OBJ'] if obj_id.startswith(p)), None)
        if obj_id in listed:
            obj_ids.append(obj_id)
            continue
        if prefix is None:
            notes.append(f'Could not correct {obj_id} in {coadd_file.name}: unknown format')
            obj_ids.append(obj_id)
            continue
        position = float(obj_id.split('-')[0][len(prefix):])
        distances = np.fabs(
            np.array([float(name.split('-')[0][len(prefix):]) for name in listed]) - position
        )
        nearest = np.argmin(distances)
        if distances[nearest] <= 2:
            obj_ids.append(listed[nearest])
        else:
            notes.append(
                f'Could not correct {obj_id} in {coadd_file.name}: the nearest object, '
                f'{listed[nearest]}, is more than 2 pixels away'
            )
            obj_ids.append(obj_id)
    data = original.data.copy()
    data['obj_id'] = obj_ids
    inputfiles.Coadd1DFile(config=original.cfg_lines, data_table=data).write(str(outfile))
    return notes


class Coadd1d(Step):
    """
    Run ``pypeit_coadd_1dspec``, on a copy of the dataset's ``.coadd1d`` file whose
    object names are matched to the reduction (see :func:`merge_coadd1d_file`).
    """
    requires_kinds = ('reduce', 'flux')

    def description(self):
        return 'pypeit_coadd_1dspec'

    def merged_file(self):
        """
        The ``.coadd1d`` file the step writes and runs.
        """
        dataset = self.dataset
        return (
            self.context.products_dir
            / f'{dataset.instrument}_{dataset.setup.lower()}_merged.coadd1d'
        )

    def prepare(self):
        return merge_coadd1d_file(
            self.dataset.directory / self.cfg.file, self.context.products_dir,
            self.merged_file()
        )

    def commands(self):
        argv = ['pypeit_coadd_1dspec', self.merged_file()]
        return [Command(argv=argv, log_file=self.log_file(), cwd=self.context.products_dir)]

    def outputs(self):
        coadd = inputfiles.Coadd1DFile.from_file(str(self.dataset.directory / self.cfg.file))
        coaddfile = coadd.config.get('coadd1d', {}).get('coaddfile')
        return [] if coaddfile is None else [(self.context.products_dir, coaddfile)]


class Coadd2d(Step):
    """
    Run ``pypeit_coadd_2dspec``.
    """
    requires_kinds = ('reduce',)

    def description(self):
        return 'pypeit_coadd_2dspec'

    def commands(self):
        argv = ['pypeit_coadd_2dspec', self.dataset.directory / self.cfg.file]
        return [Command(argv=argv, log_file=self.log_file(), cwd=self.context.products_dir)]

    def outputs(self):
        return [(self.context.products_dir, 'Science_coadd/spec2d_*.fits')]


class _Datacube(Step):
    """
    Base class of the datacube steps, which work on one target.
    """

    def stub(self):
        """
        The target's name without spaces, as used in the file names.
        """
        return self.cfg.target.replace(' ', '')

    def source_file(self, suffix):
        """
        Return a file ``pypeit_setup_datacube`` writes for the target.
        """
        stub = self.stub()
        return self.context.products_dir / 'sources' / stub / f'{stub}.{suffix}'

    def cube_file(self):
        """
        Return the datacube ``pypeit_coadd_datacube`` writes for the target.
        """
        return self.context.products_dir / 'Science_cube' / f'{self.stub()}.fits'


class DatacubeSetup(_Datacube):
    """
    Run ``pypeit_setup_datacube`` for one target.
    """
    requires_kinds = ('reduce',)

    def description(self):
        return f'pypeit_setup_datacube ({self.cfg.target})'

    def commands(self):
        argv = ['pypeit_setup_datacube', self.context.pypeit_file(), self.cfg.target, '-o']
        return [Command(argv=argv, log_file=self.log_file(), cwd=self.context.products_dir)]

    def outputs(self):
        return [(f.parent, f.name) for f in [self.source_file('coadd3d'),
                                             self.source_file('extract')]]


class DatacubeCoadd(_Datacube):
    """
    Run ``pypeit_coadd_datacube`` for one target.
    """
    requires_kinds = ('datacube_setup',)

    def description(self):
        return f'pypeit_coadd_datacube ({self.cfg.target})'

    def commands(self):
        argv = ['pypeit_coadd_datacube', self.source_file('coadd3d'), '-o']
        return [Command(argv=argv, log_file=self.log_file(), cwd=self.context.products_dir)]

    def outputs(self):
        return [(self.cube_file().parent, self.cube_file().name)]


class DatacubeExtract(_Datacube):
    """
    Run ``pypeit_extract_datacube`` for one target.
    """
    requires_kinds = ('datacube_coadd',)

    def description(self):
        return f'pypeit_extract_datacube ({self.cfg.target})'

    def commands(self):
        argv = [
            'pypeit_extract_datacube', self.cube_file(), '-e', self.source_file('extract'), '-o'
        ]
        return [Command(argv=argv, log_file=self.log_file(), cwd=self.context.products_dir)]


class Tellfit(Step):
    """
    Run ``pypeit_tellfit`` on a coadded spectrum.
    """
    requires_kinds = ('coadd1d',)

    def description(self):
        return 'pypeit_tellfit'

    def commands(self):
        products = self.context.products_dir
        argv = [
            'pypeit_tellfit', products / self.cfg.coadd_file, '-t',
            self.dataset.directory / self.cfg.file
        ]
        return [Command(argv=argv, log_file=self.log_file(), cwd=products)]

    def outputs(self):
        coadd = Path(self.cfg.coadd_file)
        return [(self.context.products_dir / coadd.parent, f'{coadd.stem}_tellcorr.fits')]


def builds_ql_calibs(dataset):
    """
    Check whether ``tools/build_ql_calibs`` builds quick-look calibrations from a
    dataset's reduction.

    The tool supports two datasets, ``keck_nires/ABpat_wstandard`` and
    ``keck_mosfire/Y_long``; their QL runs set ``{archive_calib_dir}`` to the
    calibrations it builds, in ``<workdir>/QL_CALIB``.

    Parameters
    ----------
    dataset : pypeit_test.config.Dataset
        The dataset.

    Returns
    -------
    bool
        True for the two supported datasets.
    """
    return dataset.name in ['keck_nires/ABpat_wstandard', 'keck_mosfire/Y_long']


class QuickLook(Step):
    """
    Run ``pypeit_ql``, first building the quick-look calibrations if the run needs
    them (see :func:`builds_ql_calibs`).
    """
    reads_raw = True

    def description(self):
        return 'pypeit_ql' if self.cfg.name is None else f'pypeit_ql ({self.cfg.name})'

    def uses(self, placeholder):
        """
        Check whether the run's options use a placeholder, e.g. ``{calib_dir}``.
        """
        return placeholder in self.cfg.options.values()

    def requires(self):
        kinds = super().requires()
        if self.uses('{calib_dir}') or self.uses('{archive_calib_dir}'):
            kinds = ['reduce'] + [k for k in kinds if k != 'reduce']
        return kinds

    def ql_calib_dir(self):
        """
        The directory the quick-look calibrations are built in.
        """
        return self.context.workdir / 'QL_CALIB'

    def redux_dir(self):
        """
        The directory ``pypeit_ql`` writes to: ``<workdir>/QL[_<name>]``.
        """
        name = 'QL' if self.cfg.name is None else f'QL_{self.cfg.name}'
        return self.context.workdir / name

    def commands(self):
        context = self.context
        build = builds_ql_calibs(self.dataset) and self.uses('{archive_calib_dir}')
        env = {'QL_CALIB': self.ql_calib_dir()}
        placeholders = {
            '{calib_dir}': context.products_dir / 'Calibrations',
            '{archive_calib_dir}': self.ql_calib_dir() if build else context.workdir
        }
        commands = []
        if build:
            argv = [
                sys.executable, paths.tool_path('build_ql_calibs'), self.dataset.instrument,
                '-s', self.dataset.setup, '--output_dir', self.ql_calib_dir(),
                '--redux_dir', context.redux_out, '--force_copy'
            ]
            commands.append(Command(
                argv=argv, log_file=self.log_file('build_ql_calibs'), cwd=context.workdir,
                env=env, coverage=False
            ))
        argv = (
            ['pypeit_ql', self.dataset.instrument, '--skip_display', '--redux_path',
             self.redux_dir(), '--raw_path', context.raw_dir, '--raw_files']
            + list(self.cfg.files) + _options_argv(self.cfg.options, placeholders=placeholders)
        )
        commands.append(Command(argv=argv, log_file=self.log_file(), cwd=context.workdir,
                                env=env))
        return commands

    def outputs(self):
        return [(self.redux_dir(), '**/*')]


def step_classes():
    """
    Return the step classes, keyed by kind.

    Returns
    -------
    dict
        Maps each step kind of :func:`pypeit_test.config.step_classes` to its
        :class:`Step` subclass.
    """
    return {
        'pypeit_setup': PypeItSetup, 'calib_step_by_step': CalibStepByStep,
        'reduce': Reduce, 'ncpu': Ncpu, 'step_by_step': StepByStep, 'sensfunc': Sensfunc,
        'flux_setup': FluxSetup, 'flux': Flux, 'flexure': Flexure, 'collate1d': Collate1d,
        'coadd1d': Coadd1d, 'coadd2d': Coadd2d, 'datacube_setup': DatacubeSetup,
        'datacube_coadd': DatacubeCoadd, 'datacube_extract': DatacubeExtract,
        'tellfit': Tellfit, 'ql': QuickLook
    }


def base_label(cfg):
    """
    Return the label of a step before it is made unique within its dataset.

    Parameters
    ----------
    cfg : pypeit_test.config.Step
        The step's table.

    Returns
    -------
    str
        The kind, qualified for the kinds that commonly appear more than once: e.g.
        ``reduce_std``, ``ql_cooked``, ``datacube_setup_Feige110``.
    """
    if cfg.kind == 'reduce':
        return (
            'reduce' + ('_std' if cfg.std else '') + ('_calib_only' if cfg.calib_only else '')
        )
    if cfg.kind == 'ql':
        return 'ql' if cfg.name is None else f'ql_{cfg.name}'
    if cfg.kind.startswith('datacube_'):
        return f'{cfg.kind}_{cfg.target.replace(" ", "")}'
    return cfg.kind


def build_steps(context):
    """
    Build the steps of a dataset, in the order of its ``dataset.toml``.

    Parameters
    ----------
    context : Context
        The dataset and run.

    Returns
    -------
    list of Step
        The steps, each with a label unique within the dataset: its
        :func:`base_label`, followed by ``_2``, ``_3``, ... for repeats.
    """
    classes = step_classes()
    steps = []
    counts = {}
    for cfg in context.dataset.steps:
        label = base_label(cfg)
        counts[label] = counts.get(label, 0) + 1
        if counts[label] > 1:
            label = f'{label}_{counts[label]}'
        steps.append(classes[cfg.kind](context, cfg, label))
    return steps
