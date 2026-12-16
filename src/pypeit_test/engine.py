"""
The new engine: runs each selected dataset's testing path as an independent job.

A run (:func:`run`) goes through these stages:

1. **Select** the datasets, by the strict ``-i``/``-s`` rules
   (:func:`select_datasets`).  A full run, an instrument or a bare setup name selects
   only the datasets in the development tests (``development_test = true``); the
   others run only when named as ``<instrument>/<setup>``.
2. **Expand** each into a :class:`TestPlan`: its steps for the requested test types,
   in dependency order (:func:`expand_plan`).
3. Run PypeIt's own tests (``pypeit_tests``), the one global pytest stage; ``all``
   includes them only when no instrument or setup is named.
4. **Schedule** each plan as one job on a pool of ``-t`` workers, slowest first
   (:mod:`pypeit_test.timings`).  A job runs the dataset's ``unit/`` tests, its steps,
   and its ``vet/`` tests.  A step whose required steps did not succeed is skipped.
   Each step's result is recorded in ``<workdir>/test_state.json``.  A ``vet/`` test
   whose required steps didn't succeed is skipped, so ``pypeit_test vet`` checks the
   products already in the output directory; a dataset that has never run there (no
   ``test_state.json``) has its vet stage reported as not run.  A dataset that
   depends on others (``depends_on``) is scheduled after those in the run, and its
   ``vet/`` tests wait until they finish; a test that reads a dataset not in the run
   is skipped (:func:`order_for_dependencies`).
5. **Report**: the text report, the performance CSV, the updated ``timings.json`` and
   its comparison with the authoritative copy, and the coverage report.  The exit
   status counts the failed steps and the failed pytest tests.

Every unit and vet test is in a dataset directory; the old engine runs neither.

pytest results are read from JUnit XML files rather than from pytest's console
output.  The engine logs through PypeIt's logger, to the console and to
``<outputdir>/pypeit_test.log``.
"""
import dataclasses
import datetime
import functools
from importlib import resources
import json
import logging
import os
import statistics
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import traceback
import xml.etree.ElementTree as ElementTree

import pypeit
from pypeit import log

from . import cloud
from . import config
from . import paths
from . import schedule
from . import steps
from . import timings
from . import transport


class SelectionError(Exception):
    """
    Raised when the ``-i``/``-s``/``--steps`` selection is invalid or matches nothing.
    """


class PlanError(Exception):
    """
    Raised when a dataset's steps can't be put in an order that satisfies their
    dependencies.
    """


def test_types():
    """
    Return the test types that can be requested, and the stages each one runs.

    Returns
    -------
    dict
        Maps each test type to its stages.  ``all`` runs every type.
    """
    return {
        'pypeit_tests': [], 'unit': ['UNIT'], 'reduce': ['PREP', 'REDUCE'],
        'afterburn': ['AFTERBURN'], 'ql': ['QL'], 'vet': ['VET']
    }


def expand_test_types(requested, selected=False):
    """
    Expand and check the requested test types.

    Parameters
    ----------
    requested : list of str
        The test types; ``all`` stands for every type, and ``after`` is accepted for
        ``afterburn``.
    selected : bool, optional
        Whether the run names instruments or setups (``-i``/``-s``).  If so, ``all``
        leaves out PypeIt's own tests (``pypeit_tests``), which belong to no dataset;
        they still run if requested by name.

    Returns
    -------
    list of str
        The test types, in the order of :func:`test_types`.

    Raises
    ------
    SelectionError
        Raised for an unknown test type, or if none is given.
    """
    known = test_types()
    names = set()
    for name in requested:
        name = 'afterburn' if name == 'after' else name
        if name == 'all':
            names.update(n for n in known if not selected or n != 'pypeit_tests')
        elif name in known:
            names.add(name)
        else:
            raise SelectionError(
                f'Unknown test type "{name}"; choose from {", ".join(known)} or all'
            )
    if len(names) == 0:
        raise SelectionError('No test type requested')
    return [name for name in known if name in names]


def select_datasets(registered, instruments=None, setups=None):
    """
    Select the datasets to run.

    The rules:

    - With no ``instruments`` or ``setups``, every dataset in the development tests is
      selected.
    - Each instrument selects its datasets in the development tests, unless bare setup
      names are also given: then it restricts them.
    - A bare setup name selects the datasets of that name in the development tests,
      among the given instruments or across all of them.
    - A setup given as ``instrument/setup`` selects that dataset, whether or not it is
      in the development tests.  This is the only way to run a dataset that isn't.
    - An unknown instrument or dataset, or an instrument or bare setup that selects
      nothing, is an error.

    Parameters
    ----------
    registered : list of pypeit_test.config.Dataset
        Every dataset, i.e. every ``tests/datasets/<instrument>/<setup>/`` with a
        ``dataset.toml``.
    instruments : list of str, optional
        The ``-i`` instruments.
    setups : list of str, optional
        The ``-s`` setups, bare or ``instrument/setup``.

    Returns
    -------
    list of pypeit_test.config.Dataset
        The selected datasets, sorted by name.

    Raises
    ------
    SelectionError
        Raised if the selection is invalid or selects nothing.
    """
    instruments = [] if instruments is None else list(instruments)
    setups = [] if setups is None else list(setups)
    by_name = {d.name: d for d in registered}
    known_instruments = sorted({d.instrument for d in registered})
    development = [d for d in registered if d.development_test]
    qualified = [s for s in setups if '/' in s]
    bare = [s for s in setups if '/' not in s]

    errors = []
    selected = {}
    if len(instruments) + len(setups) == 0:
        selected = {d.name: d for d in development}

    for instrument in instruments:
        if instrument not in known_instruments:
            errors.append(f'Unknown instrument "{instrument}"')
            continue
        datasets = [d for d in development if d.instrument == instrument]
        if len(bare) > 0:
            datasets = [d for d in datasets if d.setup in bare]
        if len(datasets) == 0:
            which = 'none of the setups ' + ', '.join(bare) if len(bare) > 0 else 'no dataset'
            errors.append(
                f'Instrument "{instrument}" has {which} in the development tests; name a '
                'dataset that isn\'t as <instrument>/<setup>'
            )
        selected.update({d.name: d for d in datasets})

    pool = [d for d in development if len(instruments) == 0 or d.instrument in instruments]
    for name in bare:
        matches = [d for d in pool if d.setup == name]
        if len(matches) == 0 and len(instruments) == 0:
            others = [d.name for d in registered if d.setup == name]
            hint = '' if len(others) == 0 else (
                f' ({", ".join(others)} not in the development tests; name it as '
                '<instrument>/<setup>)'
            )
            errors.append(f'No dataset in the development tests has setup "{name}"{hint}')
        selected.update({d.name: d for d in matches})

    for name in qualified:
        if name in by_name:
            selected[name] = by_name[name]
        else:
            errors.append(
                f'Unknown dataset "{name}": there is no '
                f'{paths.datasets_dir() / name / "dataset.toml"}'
            )

    if len(errors) > 0:
        raise SelectionError('\n'.join(errors))
    return [selected[name] for name in sorted(selected)]


def order_steps(all_steps):
    """
    Order a dataset's steps so each runs after the steps it requires.

    Parameters
    ----------
    all_steps : list of pypeit_test.steps.Step
        The steps, in the fixed order of their kinds.

    Returns
    -------
    ordered : list of pypeit_test.steps.Step
        The steps in dependency order; among the steps that are free to run, the
        earliest in the fixed order comes first, so the fixed order is kept wherever
        the dependencies allow.
    depends : dict
        Maps each step's label to the labels of the steps it requires directly.

    Raises
    ------
    PlanError
        Raised if the dependencies form a cycle.
    """
    depends = {
        s.label: [t.label for t in all_steps if t is not s and t.kind in s.requires()]
        for s in all_steps
    }
    ordered = []
    remaining = list(all_steps)
    while len(remaining) > 0:
        done = {s.label for s in ordered}
        ready = [s for s in remaining if all(d in done for d in depends[s.label])]
        if len(ready) == 0:
            labels = ', '.join(s.label for s in remaining)
            raise PlanError(f'The steps {labels} require each other in a cycle')
        ordered.append(ready[0])
        remaining.remove(ready[0])
    return ordered, depends


@dataclasses.dataclass
class TestPlan:
    """
    The testing path of one dataset in one run.

    Parameters
    ----------
    context : pypeit_test.steps.Context
        The dataset and run.
    steps : list of pypeit_test.steps.Step
        The steps to run, in order.
    requested : list of str
        The labels of the steps requested directly; the others were added because
        requested steps require them, and are the ones ``--reuse`` may skip.
    depends : dict
        Maps each step's label to the labels of the planned steps it requires.
    unit_dir, vet_dir : pathlib.Path, optional
        The dataset's ``unit/`` and ``vet/`` tests, if requested and present.
    complete : bool
        The plan runs every step the dataset has.
    kinds : list of str, optional
        The ``--steps`` kinds; only the vet tests that depend on one of them run.
    """
    context: steps.Context
    steps: list
    requested: list
    depends: dict
    unit_dir: Path | None = None
    vet_dir: Path | None = None
    complete: bool = False
    kinds: list | None = None

    @property
    def dataset(self):
        """
        The dataset.
        """
        return self.context.dataset

    @property
    def name(self):
        """
        The dataset's name, followed by ``(not in development tests)`` if it isn't.
        """
        suffix = '' if self.dataset.development_test else ' (not in development tests)'
        return self.dataset.name + suffix

    def is_empty(self):
        """
        Return True if the plan runs nothing.
        """
        return len(self.steps) == 0 and self.unit_dir is None and self.vet_dir is None

    def needs_raw(self):
        """
        Return True if the plan reads the dataset's raw data.
        """
        return self.unit_dir is not None or any(s.reads_raw for s in self.steps)

    def to_dict(self):
        """
        Describe the plan, for ``pypeit_test plan --json``.

        Returns
        -------
        dict
            The plan.
        """
        return {
            'name': self.dataset.name, 'development_test': self.dataset.development_test,
            'raw': self.dataset.raw, 'depends_on': self.dataset.depends_on,
            'needs_raw': self.needs_raw(), 'workdir': str(self.context.workdir),
            'steps': [
                {
                    'label': s.label, 'kind': s.kind, 'stage': s.stage,
                    'description': s.description(), 'requires': self.depends[s.label],
                    'requested': s.label in self.requested
                }
                for s in self.steps
            ],
            'unit': None if self.unit_dir is None else str(self.unit_dir),
            'vet': None if self.vet_dir is None else str(self.vet_dir)
        }


def expand_plan(
    dataset, types, outputdir, kinds=None, no_deps=False, coverage=False, ignore_calibs=False
):
    """
    Expand a dataset into its plan for the requested test types.

    Without ``kinds``, the plan holds the dataset's steps in the stages of the test
    types; a required step that isn't in those stages is assumed to have run before,
    as in the old engine.  With ``kinds``, it holds the steps of those kinds and,
    unless ``no_deps``, every step they require, directly or not; it then runs no unit
    tests, and only the vet tests that depend on those kinds (and none if the dataset
    has no step of those kinds).

    Parameters
    ----------
    dataset : pypeit_test.config.Dataset
        The dataset.
    types : list of str
        The test types, from :func:`expand_test_types`.
    outputdir : pathlib.Path
        The run's output directory.
    kinds : list of str, optional
        The ``--steps`` kinds.
    no_deps : bool, optional
        Don't add the steps the selected ones require.
    coverage : bool, optional
        Run the PypeIt scripts under ``coverage``.
    ignore_calibs : bool, optional
        Reduce without reusing existing calibrations.

    Returns
    -------
    TestPlan
        The plan.

    Raises
    ------
    PlanError
        Raised if the dataset's step dependencies form a cycle.
    """
    context = steps.Context(
        dataset=dataset, workdir=outputdir / dataset.instrument / dataset.setup,
        redux_out=outputdir, coverage=coverage, ignore_calibs=ignore_calibs
    )
    ordered, depends = order_steps(steps.build_steps(context))
    stages = {stage for name in types for stage in test_types()[name]}
    if kinds is None:
        requested = [s.label for s in ordered if s.stage in stages]
        selected = set(requested)
    else:
        requested = [s.label for s in ordered if s.kind in kinds]
        selected = set(requested)
        frontier = list(requested)
        while len(frontier) > 0 and not no_deps:
            label = frontier.pop()
            for dep in depends[label]:
                if dep not in selected:
                    selected.add(dep)
                    frontier.append(dep)
    planned = [s for s in ordered if s.label in selected]
    directory = dataset.directory
    unit_dir = None
    vet_dir = None
    if kinds is None and 'UNIT' in stages and (directory / 'unit').is_dir():
        unit_dir = directory / 'unit'
    if (
        (kinds is None or len(requested) > 0) and 'VET' in stages
        and (directory / 'vet').is_dir()
    ):
        vet_dir = directory / 'vet'
    return TestPlan(
        context=context, steps=planned, requested=requested,
        depends={s.label: [d for d in depends[s.label] if d in selected] for s in planned},
        unit_dir=unit_dir, vet_dir=vet_dir,
        complete=(len(planned) == len(ordered) and len(ordered) > 0), kinds=kinds
    )


def build_plans(
    datasets, types, outputdir, kinds=None, no_deps=False, coverage=False,
    ignore_calibs=False
):
    """
    Expand the selected datasets into plans, dropping those with nothing to run.

    Parameters
    ----------
    datasets : list of pypeit_test.config.Dataset
        The datasets, from :func:`select_datasets`.
    types, outputdir, kinds, no_deps, coverage, ignore_calibs
        As for :func:`expand_plan`.

    Returns
    -------
    list of TestPlan
        The plans that run something, in the order of ``datasets``.

    Raises
    ------
    SelectionError
        Raised if a ``--steps`` kind is unknown, belongs to a stage that wasn't
        requested, or isn't a step of any selected dataset.
    PlanError
        Raised if a dataset's step dependencies form a cycle.
    """
    if kinds is not None:
        classes = config.step_classes()
        stages = {stage for name in types for stage in test_types()[name]}
        errors = []
        for kind in kinds:
            if kind not in classes:
                errors.append(f'Unknown step kind "{kind}"; choose from {", ".join(classes)}')
            elif classes[kind].stage not in stages:
                errors.append(
                    f'Step kind "{kind}" is in stage {classes[kind].stage}, which the '
                    'requested test types don\'t include'
                )
        if len(errors) > 0:
            raise SelectionError('\n'.join(errors))
    plans = [
        expand_plan(
            dataset, types, outputdir, kinds=kinds, no_deps=no_deps, coverage=coverage,
            ignore_calibs=ignore_calibs
        )
        for dataset in datasets
    ]
    if kinds is not None and all(len(p.requested) == 0 for p in plans):
        raise SelectionError(f'No selected dataset has a step of kind {", ".join(kinds)}')
    return [p for p in plans if not p.is_empty()]


class State:
    """
    A dataset's ``test_state.json``: the latest result of each of its steps and
    pytest stages, kept across runs.

    Parameters
    ----------
    path : pathlib.Path
        The file.
    dataset : str
        The dataset's name.
    """

    def __init__(self, path, dataset):
        self.path = path
        self.data = {'dataset': dataset, 'steps': {}, 'pytest': {}}
        if path.is_file():
            try:
                previous = json.loads(path.read_text())
                self.data['steps'] = previous.get('steps', {})
                self.data['pytest'] = previous.get('pytest', {})
            except json.JSONDecodeError:
                log.warning(f'Ignoring unreadable {path}')

    def step(self, label):
        """
        Return the recorded result of a step.

        Parameters
        ----------
        label : str
            The step's label.

        Returns
        -------
        pypeit_test.steps.StepResult or None
            The result, or None if there is none.
        """
        data = self.data['steps'].get(label)
        return None if data is None else steps.StepResult.from_dict(data)

    def record_step(self, result):
        """
        Record a step's result, and save the file.
        """
        self.data['steps'][result.label] = result.to_dict()
        self.save()

    def record_pytest(self, name, result):
        """
        Record a pytest stage's result, and save the file.
        """
        self.data['pytest'][name] = result.to_dict()
        self.save()

    def save(self):
        """
        Write the file, atomically.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + '.tmp')
        tmp.write_text(json.dumps(self.data, indent=2) + '\n')
        tmp.replace(self.path)


@dataclasses.dataclass
class PytestResult:
    """
    The outcome of one pytest run.

    Parameters
    ----------
    name : str
        What was tested, for reports.
    returncode : int
        pytest's exit status.
    tests, failures, errors, skipped : int
        The counts read from the JUnit XML file.
    failed : list of str
        The ids of the failed tests.
    skipped_tests : list
        ``[id, reason]`` for each skipped test.
    junit, log_file : str
        The JUnit XML file and the file with pytest's console output.
    start, end : datetime.datetime
        When pytest started and finished.
    selected_only : bool, optional
        pytest ran with ``--steps``, so collecting no tests (every test deselected) is
        not a failure.
    """
    name: str
    returncode: int
    tests: int = 0
    failures: int = 0
    errors: int = 0
    skipped: int = 0
    failed: list = dataclasses.field(default_factory=list)
    skipped_tests: list = dataclasses.field(default_factory=list)
    junit: str = ''
    log_file: str = ''
    start: datetime.datetime | None = None
    end: datetime.datetime | None = None
    selected_only: bool = False

    @property
    def num_failed(self):
        """
        The number of failures this run counts toward the exit status: its failed
        and errored tests, or 1 if pytest failed without reporting any (e.g. when it
        collects no tests, unless :attr:`selected_only`).
        """
        n = self.failures + self.errors
        if n == 0 and self.returncode == 5 and self.selected_only:
            return 0
        return 1 if n == 0 and self.returncode != 0 else n

    def summary(self):
        """
        Return a one-line summary, e.g. ``12 passed, 1 failed, 2 skipped``.
        """
        passed = self.tests - self.failures - self.errors - self.skipped
        text = f'{passed} passed, {self.failures + self.errors} failed, {self.skipped} skipped'
        if self.returncode == 5:
            text += ' (no tests selected)' if self.selected_only else ' (no tests collected)'
        elif self.num_failed > 0 and self.failures + self.errors == 0:
            text += f' (pytest exit status {self.returncode})'
        return text

    def to_dict(self):
        """
        Return the result as a JSON-serializable dictionary.
        """
        data = dataclasses.asdict(self)
        for key in ['start', 'end']:
            data[key] = None if data[key] is None else data[key].isoformat()
        return data


def read_junit(path):
    """
    Read the counts and failed tests from a JUnit XML file written by pytest.

    Parameters
    ----------
    path : pathlib.Path
        The file.

    Returns
    -------
    dict
        ``tests``, ``failures``, ``errors``, ``skipped``, ``failed`` (the ids,
        ``<classname>::<name>``, of the tests with a failure or error) and
        ``skipped_tests`` (``[id, reason]`` for each skipped test).  The counts are
        zero if the file doesn't exist.
    """
    counts = {
        'tests': 0, 'failures': 0, 'errors': 0, 'skipped': 0, 'failed': [],
        'skipped_tests': []
    }
    if not path.is_file():
        return counts
    root = ElementTree.parse(path).getroot()
    suites = [root] if root.tag == 'testsuite' else root.findall('testsuite')
    for suite in suites:
        for key in ['tests', 'failures', 'errors', 'skipped']:
            counts[key] += int(suite.get(key, '0'))
        for case in suite.iter('testcase'):
            test_id = f'{case.get("classname")}::{case.get("name")}'
            if case.find('failure') is not None or case.find('error') is not None:
                counts['failed'].append(test_id)
            skipped = case.find('skipped')
            if skipped is not None:
                counts['skipped_tests'].append([test_id, skipped.get('message', '')])
    return counts


def run_pytest(
    name, test_path, junit, log_file, cwd, redux_out=None, kinds=None, run_datasets=None,
    coverage=False, show_warnings=False
):
    """
    Run pytest on a directory, writing its results to a JUnit XML file.

    Parameters
    ----------
    name : str
        What is tested, for reports.
    test_path : pathlib.Path
        The tests.
    junit : pathlib.Path
        The JUnit XML file to write.
    log_file : pathlib.Path
        The file that receives pytest's console output.
    cwd : pathlib.Path
        The directory pytest runs in; ``coverage`` writes its data file there.
    redux_out : pathlib.Path, optional
        Passed as ``--redux_out``, for tests that read reduction products.
    kinds : list of str, optional
        Passed as ``--steps``: select only the vet tests that depend on these step
        kinds.
    run_datasets : list of str, optional
        Passed as ``--run_datasets``: the datasets in the run, of those the unit or
        vet tests may read.
    coverage : bool, optional
        Run pytest under ``coverage``.
    show_warnings : bool, optional
        Don't pass ``--disable-warnings``.

    Returns
    -------
    PytestResult
        The outcome.
    """
    argv = [sys.executable, '-m']
    if coverage:
        argv += ['coverage', 'run'] + steps.coverage_options() + ['-m']
    argv += [
        'pytest', str(test_path), '-v', '-rs', '-p', 'no:cacheprovider',
        f'--junitxml={junit}'
    ]
    if not show_warnings:
        argv.append('--disable-warnings')
    if redux_out is not None:
        argv += ['--redux_out', str(redux_out)]
    if kinds is not None:
        argv += ['--steps', ','.join(kinds)]
    if run_datasets is not None:
        argv.append(f'--run_datasets={",".join(run_datasets)}')
    junit.unlink(missing_ok=True)
    log_file.parent.mkdir(parents=True, exist_ok=True)
    cwd.mkdir(parents=True, exist_ok=True)
    start = datetime.datetime.now()
    with log_file.open('w') as f:
        f.write(f'# {" ".join(argv)}\n')
        f.flush()
        process = subprocess.run(argv, stdout=f, stderr=subprocess.STDOUT, cwd=cwd)
    return PytestResult(
        name=name, returncode=process.returncode, junit=str(junit), log_file=str(log_file),
        start=start, end=datetime.datetime.now(), selected_only=kinds is not None,
        **read_junit(junit)
    )


def disk_usage(path):
    """
    Return the size of a directory, in KiB, or None if it can't be measured.
    """
    if not path.is_dir():
        return None
    result = subprocess.run(
        ['du', '-sk', str(path)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
    )
    if result.returncode != 0:
        return None
    return int(result.stdout.split()[0])


@dataclasses.dataclass
class DatasetResult:
    """
    The outcome of one dataset's job.

    Parameters
    ----------
    plan : TestPlan
        The plan.
    steps : list of pypeit_test.steps.StepResult
        The results of the planned steps, in order.
    unit, vet : PytestResult, optional
        The results of the dataset's ``unit/`` and ``vet/`` tests.
    errors : list of str
        Problems that stopped the job, e.g. missing raw data.
    notes : list of str
        What the report should state that isn't a failure, e.g. vet tests not run
        because the dataset has never run in the output directory.
    disk : int, optional
        The size of the dataset's output directory afterward, in KiB.
    """
    plan: TestPlan
    steps: list = dataclasses.field(default_factory=list)
    unit: PytestResult | None = None
    vet: PytestResult | None = None
    errors: list = dataclasses.field(default_factory=list)
    notes: list = dataclasses.field(default_factory=list)
    disk: int | None = None

    def num_failed(self):
        """
        The failures this dataset counts toward the exit status: its failed steps,
        its failed pytest tests, and 1 if its job was stopped.
        """
        n = len([r for r in self.steps if r.status == 'failed'])
        n += sum(r.num_failed for r in [self.unit, self.vet] if r is not None)
        return n + (1 if len(self.errors) > 0 else 0)

    def duration(self):
        """
        The total run time of the steps that ran, in seconds.
        """
        return sum(r.duration.total_seconds() for r in self.steps if r.duration is not None)

    def fully_measured(self):
        """
        Return True if every step of the dataset ran and passed, so its run time and
        disk use can be recorded in ``timings.json``.
        """
        return (
            self.plan.dataset.development_test and self.plan.complete
            and len(self.errors) == 0
            and all(r.status == 'passed' for r in self.steps) and self.disk is not None
        )


class Reporter:
    """
    Logs progress as the jobs run, and keeps the counts; safe to use from several
    threads.

    Parameters
    ----------
    num_steps : int
        The number of planned steps.
    """

    def __init__(self, num_steps):
        self.num_steps = num_steps
        self.counts = {'passed': 0, 'failed': 0, 'skipped': 0, 'reused': 0}
        self.lock = threading.Lock()

    def _progress(self):
        done = sum(self.counts.values())
        return (
            f'[{done}/{self.num_steps}: {self.counts["passed"]} passed, '
            f'{self.counts["failed"]} failed, {self.counts["skipped"]} skipped, '
            f'{self.counts["reused"]} reused]'
        )

    def step_started(self, plan, step):
        """
        Log that a step started.
        """
        with self.lock:
            log.info(f'{self._progress()} STARTED {plan.name} {step.description()}')

    def step_done(self, plan, result):
        """
        Count a step's result and log it, with its messages if it failed.
        """
        with self.lock:
            self.counts[result.status] += 1
            duration = (
                '' if result.duration is None else f' in {_format_duration(result.duration)}'
            )
            message = (
                f'{self._progress()} {result.status.upper()} {plan.name} '
                f'{result.description}{duration}'
            )
            if result.status == 'failed':
                log.error('\n'.join([message] + result.messages))
            elif result.status == 'skipped':
                log.warning('\n'.join([message] + result.messages))
            else:
                log.info(message)

    def pytest_done(self, result):
        """
        Log a pytest run's result.
        """
        with self.lock:
            message = f'pytest {result.name}: {result.summary()}'
            skipped = [f'    SKIPPED {t}: {reason}' for t, reason in result.skipped_tests]
            if result.num_failed > 0:
                log.error('\n'.join([message] + [f'    {t}' for t in result.failed] + skipped))
            elif len(skipped) > 0:
                log.warning('\n'.join([message] + skipped))
            else:
                log.info(message)


def _format_duration(duration):
    """
    Format a :class:`datetime.timedelta` without its microseconds.
    """
    return str(datetime.timedelta(seconds=round(duration.total_seconds())))


def _skipped_result(step, message):
    """
    Return the result of a step that was not run.
    """
    return steps.StepResult(
        label=step.label, kind=step.kind, stage=step.stage, description=step.description(),
        status='skipped', messages=[message]
    )


def run_dataset(
    plan, reporter, reuse=False, show_warnings=False, dependencies=None, selected=None
):
    """
    Run one dataset's job: its unit tests, its steps, and its vet tests.

    Parameters
    ----------
    plan : TestPlan
        The plan.
    reporter : Reporter
        Logs the progress.
    reuse : bool, optional
        Skip a required (not requested) step whose previous success is still valid
        (see :func:`_reusable`).
    show_warnings : bool, optional
        Show warnings in the pytest output.
    dependencies : dict, optional
        Maps the name of each dataset in the run that this one depends on to a
        :class:`threading.Event` set when its job finishes.  The vet tests wait for
        them.
    selected : list of str, optional
        The names of the datasets selected for the run (``-i``/``-s``), including
        those with nothing to do in it.  The unit and vet tests are told which of the
        datasets this one depends on are part of the run.  If None, those with a job
        in the run (the keys of ``dependencies``) are.

    Returns
    -------
    DatasetResult
        The outcome.
    """
    dependencies = {} if dependencies is None else dependencies
    in_run = (
        sorted(dependencies) if selected is None
        else sorted(d for d in plan.dataset.depends_on if d in selected)
    )
    run_datasets = None if len(plan.dataset.depends_on) == 0 else in_run
    context = plan.context
    result = DatasetResult(plan=plan)
    workdir = context.workdir
    state = State(workdir / 'test_state.json', plan.dataset.name)
    # A dataset that has never run in this output directory has no products for its vet
    # tests.  With no steps planned (e.g. ``pypeit_test vet``), its vet stage isn't
    # started only for every test to be skipped: it is reported as not run.
    vet_not_run = (
        plan.vet_dir is not None and len(plan.steps) == 0 and not state.path.is_file()
    )

    missing = sorted({str(p) for s in plan.steps for p in s.inputs() if not p.exists()})
    if plan.unit_dir is not None and not context.raw_dir.is_dir():
        missing = sorted(set(missing) | {str(context.raw_dir)})
    if len(missing) > 0:
        result.errors.append('Missing inputs: ' + ', '.join(missing))
        for step in plan.steps:
            step_result = _skipped_result(step, 'Not run: the dataset is missing inputs')
            result.steps.append(step_result)
            reporter.step_done(plan, step_result)
        log.error(f'{plan.name}: missing inputs:\n    ' + '\n    '.join(missing))
        return result

    if not vet_not_run or plan.unit_dir is not None:
        workdir.mkdir(parents=True, exist_ok=True)
    pytest_dir = workdir / 'pytest'
    if plan.unit_dir is not None:
        # The unit tests read only raw data, so they don't wait for the datasets this
        # one depends on; they are told which are in the run.
        result.unit = run_pytest(
            f'{plan.dataset.name} unit', plan.unit_dir, pytest_dir / 'unit.xml',
            pytest_dir / 'unit.log', workdir, run_datasets=run_datasets,
            coverage=context.coverage, show_warnings=show_warnings
        )
        state.record_pytest('unit', result.unit)
        reporter.pytest_done(result.unit)

    statuses = {}
    for step in plan.steps:
        blocked = [d for d in plan.depends[step.label] if statuses[d] not in ['passed', 'reused']]
        previous = None
        if len(blocked) == 0 and reuse and step.label not in plan.requested:
            previous = _reuse_candidate(step, state, statuses, plan.depends[step.label])
        if len(blocked) > 0:
            step_result = _skipped_result(
                step, f'Not run: it requires {", ".join(blocked)}, which did not succeed'
            )
        elif previous is not None:
            step_result = dataclasses.replace(
                previous, status='reused', description=step.description(),
                messages=[f'Reused the success of {previous.start}']
            )
        else:
            reporter.step_started(plan, step)
            step_result = step.run()
            state.record_step(step_result)
        statuses[step.label] = step_result.status
        result.steps.append(step_result)
        reporter.step_done(plan, step_result)

    if vet_not_run:
        note = (
            f'Vet tests not run: the dataset has not run in {context.redux_out} (no '
            f'{state.path.name})'
        )
        result.notes.append(note)
        log.warning(f'{plan.name}: {note}')
    elif plan.vet_dir is not None:
        waiting = [name for name, event in dependencies.items() if not event.is_set()]
        if len(waiting) > 0:
            log.info(f'{plan.name}: the vet tests wait for {", ".join(waiting)}')
        for event in dependencies.values():
            event.wait()
        result.vet = run_pytest(
            f'{plan.dataset.name} vet', plan.vet_dir, pytest_dir / 'vet.xml',
            pytest_dir / 'vet.log', workdir, redux_out=context.redux_out, kinds=plan.kinds,
            run_datasets=run_datasets, coverage=context.coverage, show_warnings=show_warnings
        )
        state.record_pytest('vet', result.vet)
        reporter.pytest_done(result.vet)

    result.disk = disk_usage(workdir)
    return result


def _reuse_candidate(step, state, statuses, depends):
    """
    Return a step's previous success if ``--reuse`` can skip it, else None.

    A previous success is reused only if it was recorded with the same PypeIt
    version and inputs hash, its outputs still exist, and every planned step it
    requires was reused too (a required step that ran again may have changed the
    products it reads).

    Parameters
    ----------
    step : pypeit_test.steps.Step
        The step.
    state : State
        The dataset's recorded results.
    statuses : dict
        The statuses of the steps already handled, by label.
    depends : list of str
        The labels of the planned steps it requires.

    Returns
    -------
    pypeit_test.steps.StepResult or None
        The previous success, or None.
    """
    previous = state.step(step.label)
    if previous is None or previous.status != 'passed':
        return None
    if previous.pypeit_version != pypeit.__version__:
        return None
    if any(statuses.get(d) != 'reused' for d in depends):
        return None
    if previous.inputs_hash != step.inputs_hash() or len(step.output_problems()) > 0:
        return None
    return previous


class _HarnessOnly(logging.Filter):
    """
    Pass only the harness's own messages below WARNING to the console.

    The engine reads some PypeIt files in-process, and PypeIt logs routine messages
    about it to the same logger; they would bury the progress messages.
    """

    def filter(self, record):
        return record.levelno >= logging.WARNING or 'pypeit_test' in Path(record.pathname).parts


def init_logging(outputdir, quiet=False, verbose=False):
    """
    Log to the console and to ``<outputdir>/pypeit_test.log``.

    Parameters
    ----------
    outputdir : pathlib.Path
        The run's output directory.
    quiet : bool, optional
        Show only warnings and errors on the console.
    verbose : bool, optional
        Show debug messages on the console.

    Returns
    -------
    pathlib.Path
        The log file.
    """
    log_file = outputdir / 'pypeit_test.log'
    level = logging.WARNING if quiet else logging.DEBUG if verbose else logging.INFO
    log.init(level=level, log_file=log_file, log_file_level=logging.DEBUG)
    log.sh.addFilter(_HarnessOnly())
    return log_file


def combine_coverage(outputdir, report_file):
    """
    Combine the coverage data files under the output directory into one report.

    Parameters
    ----------
    outputdir : pathlib.Path
        The run's output directory.
    report_file : pathlib.Path
        The report to write.
    """
    data_files = [str(p) for p in sorted(outputdir.rglob('.coverage.*'))]
    if len(data_files) == 0:
        Path(report_file).write_text('No coverage data files found.\n')
        return
    log.info(f'Combining {len(data_files)} coverage data files')
    combine = subprocess.run(
        [sys.executable, '-m', 'coverage', 'combine'] + data_files, cwd=outputdir,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    if combine.returncode != 0:
        Path(report_file).write_text(f'Failed to combine coverage data:\n{combine.stdout}')
        return
    with Path(report_file).open('w') as f:
        subprocess.run(
            [sys.executable, '-m', 'coverage', 'report', '-m'], cwd=outputdir, stdout=f,
            stderr=subprocess.STDOUT
        )


def _tail(path, n):
    """
    Return the last ``n`` lines of a text file, or an empty list if it doesn't exist.
    """
    path = Path(path)
    if not path.is_file():
        return []
    return path.read_text(errors='replace').splitlines()[-n:]


def write_csv(path, results):
    """
    Write the performance CSV: one row per step that ran, then the disk use of each
    dataset.  The format is the old engine's.

    Parameters
    ----------
    path : str or pathlib.Path
        The file.
    results : list of DatasetResult
        The datasets' results.
    """
    lines = [
        'Setup,Test Type,Start Time,End Time,Duration(s),Memory Usage (bytes),'
        'Duration (D:H:M:S), Memory Usage (MiB)'
    ]
    for result in results:
        for r in result.steps:
            if r.duration is None:
                continue
            mem = '' if r.max_mem is None else r.max_mem
            mem_mib = '' if r.max_mem is None else r.max_mem / 2**20
            lines.append(
                f'{result.plan.dataset.name},{r.description},{r.start},{r.end},'
                f'{r.duration.total_seconds()},{mem},{r.duration},{mem_mib}'
            )
    lines += ['', 'Setup,Space Usage (KiB),Space Usage (GiB)']
    for result in results:
        if result.disk is not None:
            lines.append(f'{result.plan.dataset.name},{result.disk},{result.disk / 2**20}')
    Path(path).write_text('\n'.join(lines) + '\n')


def report_lines(run, detailed=True):
    """
    Return the text report of a run.

    Parameters
    ----------
    run : RunResult
        The run.
    detailed : bool, optional
        Describe every step; otherwise only the summary and the failures.

    Returns
    -------
    list of str
        The lines.
    """
    lines = ['Datasets:'] + [f'    {r.plan.name}' for r in run.datasets] + ['']
    if run.threads > 1:
        lines += [f'Ran the datasets in {run.threads} parallel jobs', '']
    for result in run.datasets:
        failed = result.num_failed() > 0
        if not detailed and not failed:
            continue
        plan = result.plan
        lines += [
            '-' * 60, f'Dataset: {plan.name}', '-' * 60,
            f'      Raw data: {plan.context.raw_dir}',
            f'        Output: {plan.context.workdir}',
        ]
        if result.disk is not None:
            lines.append(f'    Space used: {result.disk} KiB')
        lines += [f'         Error: {error}' for error in result.errors]
        lines += [f'          Note: {note}' for note in result.notes]
        for pytest_result in [result.unit, result.vet]:
            if pytest_result is not None:
                lines.append(f'  pytest {pytest_result.name}: {pytest_result.summary()}')
                lines += [f'      FAILED {t}' for t in pytest_result.failed]
                lines += [
                    f'      SKIPPED {t}: {reason}' for t, reason in pytest_result.skipped_tests
                ]
        for r in result.steps:
            if not detailed and r.status != 'failed':
                continue
            duration = '' if r.duration is None else f' in {_format_duration(r.duration)}'
            lines.append(f'  {r.status.upper():7} {r.description}{duration}')
            if detailed or r.status == 'failed':
                if r.max_mem is not None and r.max_mem > 0:
                    lines.append(f'          Memory: {r.max_mem / 2**20:.1f} MiB')
                lines += [f'          Log: {p}' for p in r.logs]
                lines += [f'          Command: {" ".join(c)}' for c in r.commands[-1:]]
                for message in r.messages:
                    lines += [f'          {m}' for m in message.splitlines()]
                if r.status == 'failed' and len(r.logs) > 0:
                    lines.append('          End of log:')
                    lines += [f'            {m}' for m in _tail(r.logs[-1], 3)]
        lines.append('')
    lines += run.summary_lines()
    return lines


@dataclasses.dataclass
class RunResult:
    """
    The outcome of a run.

    Parameters
    ----------
    datasets : list of DatasetResult
        The datasets' results.
    pytest : list of PytestResult
        The global pytest runs.
    threads : int
        The number of parallel jobs.
    start, end : datetime.datetime
        When the run started and finished.
    timings_lines : list of str
        The comparison of the updated timings with the authoritative copy.
    coverage_file : pathlib.Path, optional
        The coverage report.
    """
    datasets: list
    pytest: list
    threads: int
    start: datetime.datetime
    end: datetime.datetime | None = None
    timings_lines: list = dataclasses.field(default_factory=list)
    coverage_file: Path | None = None

    def num_failed(self):
        """
        The number of failures: failed steps, failed pytest tests, and stopped jobs.
        """
        return (
            sum(r.num_failed() for r in self.datasets)
            + sum(r.num_failed for r in self.pytest)
        )

    def dataset_pytest_totals(self, stage):
        """
        Return the totals of the datasets' pytest runs of one stage.

        Parameters
        ----------
        stage : str
            ``unit`` or ``vet``.

        Returns
        -------
        dict or None
            ``datasets`` (the number of datasets whose tests of the stage ran),
            ``passed``, ``failed`` (failures and errors) and ``skipped``; None if no
            dataset ran tests of the stage.
        """
        runs = [getattr(r, stage) for r in self.datasets if getattr(r, stage) is not None]
        if len(runs) == 0:
            return None
        failed = sum(r.failures + r.errors for r in runs)
        skipped = sum(r.skipped for r in runs)
        return {
            'datasets': len(runs), 'passed': sum(r.tests for r in runs) - failed - skipped,
            'failed': failed, 'skipped': skipped
        }

    def summary_lines(self):
        """
        Return the run's summary.
        """
        counts = {'passed': 0, 'failed': 0, 'skipped': 0, 'reused': 0}
        for result in self.datasets:
            for r in result.steps:
                counts[r.status] += 1
        n = sum(counts.values())
        lines = ['Summary', '-' * 60]
        for r in self.pytest:
            status = 'FAILED' if r.num_failed > 0 else 'PASSED'
            lines.append(f'pytest {r.name} {status}: {r.summary()}')
        for result in self.datasets:
            for r in [result.unit, result.vet]:
                if r is not None and r.num_failed > 0:
                    lines.append(f'pytest {r.name} FAILED: {r.summary()}')
        for stage in ['unit', 'vet']:
            totals = self.dataset_pytest_totals(stage)
            if totals is not None:
                lines.append(
                    f'{stage.capitalize()} tests: {totals["datasets"]} dataset(s), '
                    f'{totals["passed"]} passed, {totals["failed"]} failed, '
                    f'{totals["skipped"]} skipped'
                )
        if n == 0:
            lines.append('Steps: none planned')
        else:
            lines.append(
                f'Steps: {n} planned, {counts["passed"]} passed, {counts["failed"]} failed, '
                f'{counts["skipped"]} skipped, {counts["reused"]} reused'
            )
        failed = [
            f'    {result.plan.name} {r.description}'
            for result in self.datasets for r in result.steps if r.status == 'failed'
        ]
        if len(failed) > 0:
            lines += ['Failed steps:'] + failed
        stopped = [f'    {r.plan.name}: {e}' for r in self.datasets for e in r.errors]
        if len(stopped) > 0:
            lines += ['Datasets not run:'] + stopped
        vet_not_run = [r.plan.name for r in self.datasets if len(r.notes) > 0]
        if len(vet_not_run) > 0:
            lines.append(
                f'Vet tests not run for {len(vet_not_run)} dataset(s) that have not run in '
                'the output directory (see the report for each)'
            )
        disk = sum(r.disk for r in self.datasets if r.disk is not None)
        lines.append(f'Total disk usage: {disk / 2**20:.3f} GiB')
        lines += [''] + self.timings_lines
        if self.coverage_file is not None:
            lines += ['', 'Coverage:'] + _tail(self.coverage_file, 1)
        lines += [
            '', f'Started:  {self.start.isoformat()}',
            f'Finished: {self.end.isoformat()}',
            f'Total time: {_format_duration(self.end - self.start)}'
        ]
        lines.append(f'Failures: {self.num_failed()}')
        return lines


def _pytest_kwargs(name, test_path, tag, outputdir, coverage, show_warnings, redux_out=None):
    """
    Return the keyword arguments of :func:`run_pytest` for a global pytest run, whose
    results go to ``<outputdir>/pytest/<tag>.xml`` and ``.log``.
    """
    pytest_dir = outputdir / 'pytest'
    return dict(
        name=name, test_path=test_path, junit=pytest_dir / f'{tag}.xml',
        log_file=pytest_dir / f'{tag}.log', cwd=outputdir, redux_out=redux_out,
        coverage=coverage, show_warnings=show_warnings
    )


def global_pytest(types, outputdir, coverage=False, show_warnings=False):
    """
    Return the global pytest runs, done before the dataset jobs.

    The only one is PypeIt's own test suite (``pypeit_tests``), which belongs to no
    dataset.  ``all`` includes it only when no instrument or setup is named
    (:func:`expand_test_types`).

    Parameters
    ----------
    types : list of str
        The test types.
    outputdir : pathlib.Path
        The run's output directory.
    coverage, show_warnings : bool, optional
        As for :func:`run_pytest`.

    Returns
    -------
    list of dict
        The keyword arguments of :func:`run_pytest` for each run.
    """
    runs = []
    if 'pypeit_tests' in types:
        runs.append(_pytest_kwargs(
            'PypeIt tests', resources.files('pypeit') / 'tests', 'pypeit_tests', outputdir,
            coverage, show_warnings
        ))
    return runs


def parse_kinds(steps_option):
    """
    Split the ``--steps`` option into step kinds.

    Parameters
    ----------
    steps_option : str or None
        The option, a comma-separated list.

    Returns
    -------
    list of str or None
        The kinds, or None if the option wasn't given.
    """
    if steps_option is None:
        return None
    return [kind.strip() for kind in steps_option.split(',') if len(kind.strip()) > 0]


def load_selection(pargs, outputdir):
    """
    Load the datasets, and select and expand them as the command line asks.

    Parameters
    ----------
    pargs : argparse.Namespace
        The parsed command line of ``pypeit_test``.
    outputdir : pathlib.Path
        The run's output directory.

    Returns
    -------
    types : list of str
        The test types.
    registered : list of pypeit_test.config.Dataset
        Every dataset.
    plans : list of TestPlan
        The plans of the selected datasets that run something.
    selected : list of str
        The names of every selected dataset, including those with nothing to do.

    Raises
    ------
    SelectionError
        Raised if a ``dataset.toml`` is invalid or the selection is.
    PlanError
        Raised if a dataset's step dependencies form a cycle.
    """
    types = expand_test_types(
        [name for name in pargs.tests if name != 'plan'],
        selected=pargs.instruments is not None or pargs.setups is not None
    )
    registered, errors = config.load_datasets()
    if len(errors) > 0:
        raise SelectionError(
            'Invalid dataset configuration (see pypeit_test validate):\n' + '\n'.join(errors)
        )
    datasets = select_datasets(registered, instruments=pargs.instruments, setups=pargs.setups)
    plans = build_plans(
        datasets, types, outputdir, kinds=parse_kinds(pargs.steps), no_deps=pargs.no_deps,
        coverage=pargs.coverage is not None, ignore_calibs=pargs.do_not_reuse_calibs
    )
    return types, registered, plans, [dataset.name for dataset in datasets]


def plan_command(pargs):
    """
    Run ``pypeit_test plan``: print the expanded plans and the raw directories they
    need, without running anything.

    Parameters
    ----------
    pargs : argparse.Namespace
        The parsed command line of ``pypeit_test``.

    Returns
    -------
    int
        0, or 1 if the selection is invalid.
    """
    outputdir = Path(pargs.outputdir).absolute()
    try:
        types, _, plans, _ = load_selection(pargs, outputdir)
    except (SelectionError, PlanError) as e:
        print(f'ERROR: {e}', file=sys.stderr)
        return 1
    global_runs = global_pytest(types, outputdir)
    raw_dirs = sorted({plan.dataset.raw for plan in plans if plan.needs_raw()})
    if pargs.json:
        data = {
            'test_types': types, 'global_pytest': [k['name'] for k in global_runs],
            'datasets': [plan.to_dict() for plan in plans], 'raw_dirs': raw_dirs
        }
        print(json.dumps(data, indent=2))
        return 0
    print(f'Test types: {", ".join(types)}')
    if len(global_runs) > 0:
        print(f'Global pytest runs: {", ".join(k["name"] for k in global_runs)}')
    for plan in plans:
        print(f'\n{plan.name}  (raw data: {plan.dataset.raw})')
        if len(plan.dataset.depends_on) > 0:
            print(f'    depends on: {", ".join(plan.dataset.depends_on)}')
        if plan.unit_dir is not None:
            print(f'    unit tests: {plan.unit_dir}')
        for step in plan.steps:
            requires = plan.depends[step.label]
            after_text = '' if len(requires) == 0 else f'  (after {", ".join(requires)})'
            added = '' if step.label in plan.requested else '  [required]'
            print(f'    {step.stage:9} {step.label:28} {step.description()}{after_text}{added}')
        if plan.vet_dir is not None:
            print(f'    vet tests: {plan.vet_dir}')
    print(f'\n{len(plans)} dataset(s); raw directories needed ({len(raw_dirs)}):')
    for raw in raw_dirs:
        print(f'    {raw}')
    return 0


def order_for_dependencies(plans):
    """
    Order plans so that each comes after the plans of the datasets it depends on.

    The order is otherwise kept: a plan moves only as far down as it must.  Because
    the pool starts the jobs in this order, every dataset a job waits for has already
    started, so the waits can't deadlock.

    Parameters
    ----------
    plans : list of TestPlan
        The plans, in their preferred order.

    Returns
    -------
    list of TestPlan
        The plans, reordered.
    """
    names = {plan.dataset.name for plan in plans}
    ordered = []
    placed = set()
    pending = list(plans)
    while len(pending) > 0:
        for i, plan in enumerate(pending):
            if all(d in placed or d not in names for d in plan.dataset.depends_on):
                ordered.append(pending.pop(i))
                placed.add(plan.dataset.name)
                break
        else:
            # A cycle; config.dependency_problems rejects these, so keep the rest as is
            ordered += pending
            break
    return ordered


def _run_job(reporter, reuse, show_warnings, selected, plan, dependencies):
    """
    Run one dataset's job, recording an unexpected exception as a job error.

    The first four arguments are bound with :func:`functools.partial`; the scheduler
    supplies ``plan`` and ``dependencies`` (see :class:`pypeit_test.schedule.Scheduler`).
    """
    try:
        return run_dataset(
            plan, reporter, reuse=reuse, show_warnings=show_warnings,
            dependencies=dependencies, selected=selected
        )
    except Exception:
        log.error(f'{plan.name}: exception in the job:\n{traceback.format_exc()}')
        return DatasetResult(plan=plan, errors=[f'Exception: {traceback.format_exc()}'])


def _stop_job(reporter, plan, errors):
    """
    Return the result of a job that couldn't run, e.g. because its FETCH failed, with
    every planned step reported as skipped.

    ``reporter`` is bound with :func:`functools.partial`; the scheduler supplies
    ``plan`` and ``errors``.
    """
    result = DatasetResult(plan=plan, errors=list(errors))
    for step in plan.steps:
        step_result = _skipped_result(step, 'Not run: the dataset\'s job could not start')
        result.steps.append(step_result)
        reporter.step_done(plan, step_result)
    log.error(f'{plan.name}: the job could not start:\n    ' + '\n    '.join(errors))
    return result


def raw_dirs_read(plan, registered):
    """
    Return the raw directories a dataset's job reads.

    These are the dataset's own, if the plan reads raw data, and, if it runs unit
    tests, those of the datasets it depends on, whose raw data its unit tests read.

    Parameters
    ----------
    plan : TestPlan
        The plan.
    registered : dict
        Maps every dataset's name to its :class:`pypeit_test.config.Dataset`.

    Returns
    -------
    list of str
        The raw directories, relative to ``RAW_DATA``, sorted.
    """
    raws = {plan.dataset.raw} if plan.needs_raw() else set()
    if plan.unit_dir is not None:
        raws |= {registered[d].raw for d in plan.dataset.depends_on if d in registered}
    return sorted(raws)


def product_footprints(names, reference):
    """
    Return each dataset's product disk use, for the disk budget.

    The values come from the authoritative ``timings.json``.  A dataset without one is
    given the median of the known values (or 1 GiB if none are known), and is logged.

    Parameters
    ----------
    names : list of str
        The datasets.
    reference : dict
        The authoritative timings (see :func:`pypeit_test.timings.load`).

    Returns
    -------
    dict
        Maps each name to its product disk use, in bytes.
    """
    known = [v['disk'] for v in reference.values() if v.get('disk') is not None]
    default = 2**30 if len(known) == 0 else int(statistics.median(known)) * 1024
    footprints = {}
    unknown = []
    for name in names:
        disk = reference.get(name, {}).get('disk')
        if disk is None:
            unknown.append(name)
            footprints[name] = default
        else:
            footprints[name] = disk * 1024
    if len(unknown) > 0:
        log.info(
            f'No measured disk use for {", ".join(unknown)}; the disk budget assumes '
            f'{default / 2**30:.2f} GiB each (the median of the measured datasets)'
        )
    return footprints


def cloud_stages(pargs, outputdir):
    """
    Set up the cloud stages the command line asks for.

    Parameters
    ----------
    pargs : argparse.Namespace
        The parsed command line of ``pypeit_test``.
    outputdir : pathlib.Path
        The run's output directory.

    Returns
    -------
    pypeit_test.schedule.CloudStages or None
        The stages, or None if none were requested.

    Raises
    ------
    pypeit_test.transport.TransportError
        Raised if FETCH was requested and the mirror's manifest can't be read.
    """
    fetch = pargs.fetch or pargs.cloud
    clean = pargs.cleanup or pargs.cloud
    if not fetch and not clean and pargs.upload is None:
        return None
    source = None
    manifest = None
    if fetch:
        source = transport.mirror_from(pargs.mirror)
        manifest = source.manifest()
        log.info(f'FETCH from {source}: its manifest lists {len(manifest["files"])} files')
    destination = None if pargs.upload is None else transport.destination_from(pargs.upload)
    return schedule.CloudStages(
        raw_root=paths.raw_data_dir(), source=source, manifest=manifest,
        destination=destination, cleanup=clean, ledger=cloud.Ledger(outputdir / 'fetched.json')
    )


def upload_run_files(destination, files, outputdir):
    """
    UPLOAD the run-level files: the report, the CSV, ``timings.json`` and the run log.

    Parameters
    ----------
    destination : pypeit_test.transport.Destination
        Where to send them.
    files : list of pathlib.Path
        The files; those that don't exist are skipped.
    outputdir : pathlib.Path
        The run's output directory; a file inside it keeps its relative path (see
        :func:`pypeit_test.cloud.run_key`).

    Returns
    -------
    list of str
        The problems; empty if every file was uploaded.
    """
    errors = []
    for path in files:
        if not Path(path).is_file():
            continue
        try:
            destination.upload(Path(path), cloud.run_key(path, outputdir))
        except transport.TransportError as e:
            errors.append(str(e))
    return errors


def run(pargs):
    """
    Run the new engine on the parsed command line of ``pypeit_test``.

    Parameters
    ----------
    pargs : argparse.Namespace
        The parsed command line.

    Returns
    -------
    int
        The number of failures (failed steps, failed pytest tests, and datasets that
        could not run), capped at 255; 1 if the run could not start.
    """
    start = datetime.datetime.now()
    outputdir = Path(pargs.outputdir).absolute()
    outputdir.mkdir(parents=True, exist_ok=True)
    log_file = init_logging(outputdir, quiet=pargs.quiet, verbose=pargs.verbose)
    try:
        types, registered, plans, selected = load_selection(pargs, outputdir)
    except (SelectionError, PlanError) as e:
        log.error(str(e))
        return 1
    try:
        stages = cloud_stages(pargs, outputdir)
    except transport.TransportError as e:
        log.error(str(e))
        return 1
    if stages is not None and stages.cleanup and stages.destination is None:
        log.warning('--cleanup without --upload deletes each dataset\'s logs and results too')
    if any(len(plan.steps) > 0 for plan in plans) and shutil.which('run_pypeit') is None:
        log.error('PypeIt is not installed: run_pypeit is not on the PATH')
        return 1
    if pargs.threads < 1:
        log.error('The number of threads must be at least 1')
        return 1
    if pargs.threads > 1:
        # Keep numpy's own threads from competing with the parallel jobs.
        os.environ['OMP_NUM_THREADS'] = '1'
    if pargs.reuse and pargs.steps is None:
        log.warning('--reuse has no effect without --steps')

    reference = timings.load(timings.authoritative_file())
    ranked = timings.order([plan.dataset.name for plan in plans], reference)
    plans = order_for_dependencies(
        sorted(plans, key=lambda plan: ranked.index(plan.dataset.name))
    )
    coverage = pargs.coverage is not None
    if coverage:
        for path in outputdir.rglob('.coverage*'):
            path.unlink(missing_ok=True)

    log.info(f'Test types: {", ".join(types)}')
    log.info(f'Running {len(plans)} dataset(s) in {pargs.threads} parallel job(s), slowest '
             'first:\n    ' + '\n    '.join(plan.name for plan in plans))
    reporter = Reporter(sum(len(plan.steps) for plan in plans))
    global_runs = global_pytest(
        types, outputdir, coverage=coverage, show_warnings=pargs.show_warnings
    )
    run_result = RunResult(datasets=[], pytest=[], threads=pargs.threads, start=start)
    for kwargs in global_runs:
        log.info(f'Running pytest on {kwargs["test_path"]}')
        run_result.pytest.append(run_pytest(**kwargs))
        reporter.pytest_done(run_result.pytest[-1])

    by_name = {dataset.name: dataset for dataset in registered}
    budget = None if pargs.disk_budget is None else int(pargs.disk_budget * 2**30)
    scheduler = schedule.Scheduler(
        plans, functools.partial(_run_job, reporter, pargs.reuse, pargs.show_warnings, selected),
        functools.partial(_stop_job, reporter), threads=pargs.threads,
        raw_dirs=(
            None if stages is None
            else {plan.dataset.name: raw_dirs_read(plan, by_name) for plan in plans}
        ),
        products=(
            None if budget is None
            else product_footprints([plan.dataset.name for plan in plans], reference)
        ),
        budget=budget, stages=stages
    )
    results = scheduler.run()
    run_result.datasets = sorted(results, key=lambda r: r.plan.dataset.name)

    if coverage:
        combine_coverage(outputdir, Path(pargs.coverage).absolute())
        run_result.coverage_file = Path(pargs.coverage).absolute()

    measured = {
        r.plan.dataset.name: {'duration': round(r.duration(), 1), 'disk': r.disk}
        for r in run_result.datasets if r.fully_measured()
    }
    updated = timings.update(
        reference, measured, [d.name for d in registered if d.development_test]
    )
    updated_file = outputdir / 'timings.json'
    timings.write(
        updated_file, updated,
        f'Written by pypeit_test on {start.date().isoformat()} with PypeIt '
        f'{pypeit.__version__}: the authoritative timings, with the {len(measured)} '
        'dataset(s) this run measured in place.'
    )
    run_result.timings_lines = (
        [f'Timings: measured {len(measured)} dataset(s); updated copy in {updated_file}']
        + timings.format_order_comparison(
            timings.compare_order(reference, updated, jobs=pargs.threads)
        )
        + [f'Per-dataset changes: pypeit_test timings {updated_file} --details']
    )
    run_result.end = datetime.datetime.now()

    report = pargs.report
    uploading = stages is not None and stages.destination is not None
    if report is None and (pargs.quiet or uploading):
        report = outputdir / 'pypeit_test_results.txt'
    if report is not None:
        Path(report).write_text('\n'.join(report_lines(run_result, detailed=True)) + '\n')
        log.info(f'Wrote the report to {report}')
    if pargs.csv is not None:
        write_csv(pargs.csv, run_result.datasets)
    summary = report_lines(run_result, detailed=pargs.verbose)
    if run_result.num_failed() > 0:
        log.warning('\n'.join(summary))
    else:
        log.info('\n'.join(summary))
    log.close_file()
    num_failed = run_result.num_failed()
    if uploading:
        files = [report, updated_file, log_file] + (
            [] if pargs.csv is None else [pargs.csv]
        )
        errors = upload_run_files(stages.destination, files, outputdir)
        if len(errors) > 0:
            print(
                'ERROR: UPLOAD of the run files failed:\n    ' + '\n    '.join(errors),
                file=sys.stderr
            )
            num_failed += 1
    return min(num_failed, 255)
