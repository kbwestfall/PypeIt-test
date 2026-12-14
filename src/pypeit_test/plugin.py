"""
The pytest plugin for the PypeIt tests in the dataset directories.

Each dataset directory, ``tests/datasets/<instrument>/<setup>/``, can hold two
directories of PypeIt tests:

- ``unit/``, tests that need only the dataset's raw data;
- ``vet/``, tests that check the dataset's reduction products.

``tests/conftest.py`` loads this plugin, which provides:

- the ``dataset`` fixture, a :class:`DatasetContext` for the dataset whose directory
  holds the requesting test, found by searching upward for the nearest
  ``dataset.toml``;
- the ``--redux_out`` option, the output directory of the run whose products the vet
  tests check;
- the collection rule for top-level runs: a directory named ``vet`` is collected only
  with ``--redux_out``, so plain ``pytest`` runs the unit tests only;
- the ``requires_steps`` marker, with which a vet file names the steps whose products
  it checks (a vet file without it checks the reduction, ``reduce``).  A vet test is
  skipped when one of those steps did not succeed, according to the dataset's
  ``test_state.json``; with ``--steps``, only the vet tests that depend on one of the
  named step kinds are selected;
- the ``requires_datasets`` marker, with which a vet test names the other datasets
  whose products it reads, or a unit test the other datasets whose raw data it reads
  (:meth:`DatasetContext.dependency`).  They must be in its dataset's
  ``depends_on``.  The test is skipped, with the reason, if one of them is not part
  of the run (``--run_datasets``, which ``pypeit_test`` passes) or, for a vet test,
  did not succeed in it.  A unit test fails if the raw data of one of them is
  missing.
"""
import dataclasses
import json
import shutil
from pathlib import Path

import pytest

from . import config
from . import paths
from . import steps


class DatasetPathError(Exception):
    """
    Raised when a test asks for a file outside its dataset, or for files that don't
    exist in the expected number.
    """


@dataclasses.dataclass
class DatasetContext:
    """
    What a PypeIt test needs to know about its dataset.

    Parameters
    ----------
    config : pypeit_test.config.Dataset
        The dataset, as configured by its ``dataset.toml``.
    redux_out : pathlib.Path, optional
        The run's output directory; required for the reduction products.
    scratch : pathlib.Path
        An empty directory for the test's own outputs.  Tests that run part of the
        pipeline themselves write here, never into :attr:`workdir`.
    dependencies : tuple of str, optional
        The other datasets the test may read, named by its ``requires_datasets``
        marker.
    """
    config: config.Dataset
    redux_out: Path | None
    scratch: Path
    dependencies: tuple = ()

    @property
    def name(self):
        """
        The dataset's name, ``<instrument>/<setup>``.
        """
        return self.config.name

    @property
    def instrument(self):
        """
        The instrument (the name of PypeIt's spectrograph class).
        """
        return self.config.instrument

    @property
    def setup(self):
        """
        The setup.
        """
        return self.config.setup

    @property
    def raw_dir(self):
        """
        The dataset's raw-data directory.
        """
        return self.config.raw_dir

    @property
    def workdir(self):
        """
        The dataset's output directory, ``<redux_out>/<instrument>/<setup>``.

        Raises
        ------
        DatasetPathError
            Raised if there is no ``--redux_out``.
        """
        if self.redux_out is None:
            raise DatasetPathError(f'{self.name}: the reduction products need --redux_out')
        return self.redux_out / self.instrument / self.setup

    @property
    def products_dir(self):
        """
        The directory holding the reduction products.

        This is :attr:`workdir`, except for a dataset whose ``.pypeit`` file is written
        by ``pypeit_setup``: its products are in ``<workdir>/<instrument>_A``.  The
        quick-look outputs are always directly under :attr:`workdir`.
        """
        return steps.Context(
            dataset=self.config, workdir=self.workdir, redux_out=self.redux_out
        ).products_dir

    def dependency(self, name):
        """
        Return the context of another dataset whose products (vet tests) or raw data
        (unit tests) the test reads.

        The other dataset shares this test's scratch directory, so files the test
        writes there are visible through both contexts.

        Parameters
        ----------
        name : str
            The dataset, ``<instrument>/<setup>``, which the test's
            ``requires_datasets`` marker must name.

        Returns
        -------
        DatasetContext
            Its context.

        Raises
        ------
        DatasetPathError
            Raised if the test's marker doesn't name the dataset.
        """
        if name not in self.dependencies:
            raise DatasetPathError(
                f'{self.name}: the test reads {name}, but its requires_datasets marker '
                'doesn\'t name it'
            )
        return DatasetContext(
            config=load_dataset(paths.datasets_dir() / name / 'dataset.toml'),
            redux_out=self.redux_out, scratch=self.scratch
        )

    def _allowed_roots(self):
        """
        Return the directories a test may read from or write to.
        """
        roots = [self.raw_dir, self.scratch]
        if self.redux_out is not None:
            roots.append(self.workdir)
        return [r.resolve() for r in roots]

    def check_path(self, path):
        """
        Check that a path is inside the dataset.

        A test may use only its dataset's raw-data directory, its output directory and
        its scratch directory.

        Parameters
        ----------
        path : str or pathlib.Path
            The path.

        Returns
        -------
        pathlib.Path
            The path, absolute.

        Raises
        ------
        DatasetPathError
            Raised if the path is outside those directories.
        """
        path = Path(path).absolute()
        resolved = path.resolve()
        if not any(resolved.is_relative_to(r) for r in self._allowed_roots()):
            raise DatasetPathError(
                f'{self.name}: {path} is outside the dataset\'s raw-data, output and '
                'scratch directories'
            )
        return path

    def raw_file(self, name):
        """
        Return a raw file of the dataset.

        Parameters
        ----------
        name : str
            The file name, relative to :attr:`raw_dir`.

        Returns
        -------
        pathlib.Path
            The file.

        Raises
        ------
        DatasetPathError
            Raised if the file is outside the dataset or doesn't exist.
        """
        path = self.check_path(self.raw_dir / name)
        if not path.is_file():
            raise DatasetPathError(f'{self.name}: no raw file {path}')
        return path

    def product(self, name):
        """
        Return a reduction product of the dataset.

        Parameters
        ----------
        name : str
            The file name, relative to :attr:`products_dir`.

        Returns
        -------
        pathlib.Path
            The file.

        Raises
        ------
        DatasetPathError
            Raised if the file is outside the dataset or doesn't exist.
        """
        path = self.check_path(self.products_dir / name)
        if not path.is_file():
            raise DatasetPathError(f'{self.name}: no product {path}')
        return path

    def find_all(self, pattern, directory=None, count=None):
        """
        Return the files matching a glob pattern.

        Parameters
        ----------
        pattern : str
            The pattern, relative to ``directory``; ``**`` matches any depth.
        directory : str or pathlib.Path, optional
            The directory searched, e.g. :attr:`raw_dir`; defaults to
            :attr:`products_dir`.  A relative path is relative to :attr:`products_dir`.
        count : int, optional
            The number of files that must match.

        Returns
        -------
        list of pathlib.Path
            The matching files, sorted.

        Raises
        ------
        DatasetPathError
            Raised if the directory is outside the dataset, if no file matches, or if
            the number of matches isn't ``count``.
        """
        if directory is None:
            directory = self.products_dir
        elif not Path(directory).is_absolute():
            directory = self.products_dir / directory
        directory = self.check_path(directory)
        found = [self.check_path(f) for f in steps.find_files(directory, pattern)]
        if len(found) == 0 or (count is not None and len(found) != count):
            expected = 'at least one file' if count is None else f'{count} file(s)'
            listing = ''.join(f'\n    {f}' for f in found)
            raise DatasetPathError(
                f'{self.name}: expected {expected} matching {pattern} in {directory}, '
                f'found {len(found)}{listing}'
            )
        return found

    def find_one(self, pattern, directory=None):
        """
        Return the one file matching a glob pattern.

        Parameters
        ----------
        pattern : str
            The pattern, relative to ``directory``; ``**`` matches any depth.
        directory : str or pathlib.Path, optional
            The directory searched; defaults to :attr:`products_dir`.  A relative path
            is relative to :attr:`products_dir`.

        Returns
        -------
        pathlib.Path
            The file.

        Raises
        ------
        DatasetPathError
            Raised if the directory is outside the dataset, or if no file or more than
            one file matches.
        """
        return self.find_all(pattern, directory=directory, count=1)[0]

    def copy_to_scratch(self, path, name=None):
        """
        Copy a file or directory of the dataset into :attr:`scratch`.

        Parameters
        ----------
        path : str or pathlib.Path
            The file or directory; a relative path is relative to
            :attr:`products_dir`.
        name : str, optional
            The name of the copy; defaults to the name of ``path``.

        Returns
        -------
        pathlib.Path
            The copy.

        Raises
        ------
        DatasetPathError
            Raised if the path is outside the dataset or doesn't exist.
        """
        path = Path(path)
        source = self.check_path(path if path.is_absolute() else self.products_dir / path)
        if not source.exists():
            raise DatasetPathError(f'{self.name}: no file or directory {source}')
        target = self.scratch / (source.name if name is None else name)
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
        return target


def find_dataset_file(path):
    """
    Find the ``dataset.toml`` of the dataset directory holding a path.

    Parameters
    ----------
    path : str or pathlib.Path
        A file or directory.

    Returns
    -------
    pathlib.Path or None
        The nearest ``dataset.toml`` in the path or one of its parents, or None if
        there is none.
    """
    path = Path(path).absolute()
    for directory in [path] + list(path.parents):
        candidate = directory / 'dataset.toml'
        if candidate.is_file():
            return candidate
    return None


def dataset_test_kind(path, dataset_file):
    """
    Return whether a test file is a unit or a vet test of its dataset.

    Parameters
    ----------
    path : str or pathlib.Path
        The test file.
    dataset_file : pathlib.Path
        The dataset's ``dataset.toml``.

    Returns
    -------
    str or None
        ``'unit'`` or ``'vet'``, the first directory below the dataset directory, or
        None if it is neither.
    """
    parts = Path(path).absolute().relative_to(dataset_file.parent).parts
    if len(parts) > 1 and parts[0] in ['unit', 'vet']:
        return parts[0]
    return None


# The datasets loaded in this pytest session, keyed by their dataset.toml.
_loaded = {}


def load_dataset(dataset_file):
    """
    Load a dataset, once per pytest session.

    Parameters
    ----------
    dataset_file : pathlib.Path
        The dataset's ``dataset.toml``.

    Returns
    -------
    pypeit_test.config.Dataset
        The dataset.
    """
    if dataset_file not in _loaded:
        _loaded[dataset_file] = config.load_dataset(dataset_file)
    return _loaded[dataset_file]


def required_kinds(item):
    """
    Return the step kinds a vet test depends on.

    Parameters
    ----------
    item : pytest.Item
        The test.

    Returns
    -------
    list of str
        The kinds named by its ``requires_steps`` marker, or ``['reduce']`` without one.
    """
    marker = item.get_closest_marker('requires_steps')
    return ['reduce'] if marker is None else list(marker.args)


def step_problems(dataset, kinds, workdir):
    """
    Check whether the steps a vet test depends on succeeded.

    Parameters
    ----------
    dataset : pypeit_test.config.Dataset
        The dataset.
    kinds : list of str
        The step kinds.
    workdir : pathlib.Path
        The dataset's output directory, which holds ``test_state.json``.

    Returns
    -------
    list of str
        One line per step that has no record of success; empty if all succeeded.
    """
    state_file = workdir / 'test_state.json'
    if not state_file.is_file():
        return [f'no {state_file}: the dataset has not run in this output directory']
    recorded = json.loads(state_file.read_text()).get('steps', {})
    problems = []
    for kind in kinds:
        results = [r for r in recorded.values() if r.get('kind') == kind]
        if len(results) == 0:
            problems.append(f'no record of a {kind} step in {state_file}')
            continue
        failed = sorted(r['label'] for r in results if r.get('status') != 'passed')
        if len(failed) > 0:
            problems.append(f'step(s) {", ".join(failed)} did not succeed')
    return problems


def pytest_addoption(parser):
    """
    Add the plugin's command-line options.
    """
    group = parser.getgroup('pypeit_test')
    group.addoption(
        '--redux_out', action='store', default=None,
        help='The output directory of the run whose reduction products the vet tests '
             'check.  Without it, vet directories are not collected.'
    )
    group.addoption(
        '--steps', action='store', default=None,
        help='Comma-separated step kinds: select only the vet tests that depend on one '
             'of them.'
    )
    group.addoption(
        '--run_datasets', action='store', default=None,
        help='Comma-separated datasets, <instrument>/<setup>, that are part of this run.  '
             'A unit or vet test that reads another dataset (requires_datasets) is '
             'skipped if that dataset isn\'t listed.  Without it, every dataset counts '
             'as part of the run.'
    )


def pytest_configure(config):
    """
    Register the ``requires_steps`` and ``requires_datasets`` markers.
    """
    config.addinivalue_line(
        'markers',
        'requires_steps(*kinds): the step kinds whose products a vet test checks; '
        'without it, a vet test checks the reduction (reduce).'
    )
    config.addinivalue_line(
        'markers',
        'requires_datasets(*names): other datasets, <instrument>/<setup>, whose products '
        'a vet test reads, or whose raw data a unit test reads; they must be in its '
        'dataset\'s depends_on.'
    )


def pytest_ignore_collect(collection_path, config):
    """
    Don't collect directories named ``vet`` without ``--redux_out``.
    """
    if (
        collection_path.is_dir() and collection_path.name == 'vet'
        and config.getoption('redux_out') is None
    ):
        return True
    return None


def _selected_kinds(config):
    """
    Return the step kinds given with ``--steps``, or None.
    """
    option = config.getoption('steps')
    return None if option is None else [k.strip() for k in option.split(',') if k != '']


def pytest_collection_modifyitems(config, items):
    """
    With ``--steps``, deselect the vet tests that depend on none of the named kinds.
    """
    selected = _selected_kinds(config)
    if selected is None:
        return
    keep = []
    deselected = []
    for item in items:
        dataset_file = find_dataset_file(item.path)
        if dataset_file is None or dataset_test_kind(item.path, dataset_file) != 'vet':
            keep.append(item)
        elif len(set(required_kinds(item)) & set(selected)) > 0:
            keep.append(item)
        else:
            deselected.append(item)
    if len(deselected) > 0:
        config.hook.pytest_deselected(items=deselected)
        items[:] = keep


def required_datasets(item):
    """
    Return the other datasets a vet test reads.

    Parameters
    ----------
    item : pytest.Item
        The test.

    Returns
    -------
    list of str
        The datasets named by its ``requires_datasets`` marker; empty without one.
    """
    marker = item.get_closest_marker('requires_datasets')
    return [] if marker is None else list(marker.args)


def unavailable_datasets(dataset, names, redux_out, run_datasets):
    """
    Check whether the other datasets a vet test reads are available.

    Each must be part of the run and have succeeded in it: every step kind it runs
    has a record of success in its ``test_state.json``.

    Parameters
    ----------
    dataset : pypeit_test.config.Dataset
        The test's dataset.
    names : list of str
        The other datasets.
    redux_out : pathlib.Path
        The run's output directory.
    run_datasets : list of str or None
        The datasets in the run; None if every dataset counts as part of it.

    Returns
    -------
    list of str
        One line per dataset that isn't available; empty if all are.
    """
    problems = []
    for name in names:
        if run_datasets is not None and name not in run_datasets:
            problems.append(f'{name} is not part of this pypeit_test run')
            continue
        other = load_dataset(paths.datasets_dir() / name / 'dataset.toml')
        kinds = sorted({step.kind for step in other.steps})
        failed = step_problems(other, kinds, redux_out / other.instrument / other.setup)
        if len(failed) > 0:
            problems.append(f'{name} did not succeed: ' + '; '.join(failed))
    return problems


def _run_datasets(item):
    """
    Return the datasets in the run, from ``--run_datasets``, or None if every dataset
    counts as part of it.
    """
    option = item.config.getoption('run_datasets')
    return None if option is None else [n for n in option.split(',') if n != '']


def _undeclared_datasets(item, dataset):
    """
    Fail a test whose ``requires_datasets`` marker names a dataset its own dataset
    doesn't list in ``depends_on``, and return the datasets the marker names.
    """
    names = required_datasets(item)
    undeclared = [name for name in names if name not in dataset.depends_on]
    if len(undeclared) > 0:
        pytest.fail(
            f'{item.nodeid}: requires_datasets names {", ".join(undeclared)}, which '
            f'{dataset.name} does not list in depends_on'
        )
    return names


def _setup_unit_test(item, dataset_file):
    """
    Check a unit test that reads the raw data of other datasets.

    It is skipped if one of them isn't part of the run, and it fails if one's raw data
    is missing; a test with no ``requires_datasets`` marker isn't checked here (the
    ``dataset`` fixture checks its own dataset's raw data).
    """
    if item.get_closest_marker('requires_steps') is not None:
        pytest.fail(f'{item.nodeid}: requires_steps applies only to vet tests')
    if item.get_closest_marker('requires_datasets') is None:
        return
    names = _undeclared_datasets(item, load_dataset(dataset_file))
    run_datasets = _run_datasets(item)
    absent = [] if run_datasets is None else [n for n in names if n not in run_datasets]
    if len(absent) > 0:
        pytest.skip(
            f'{item.nodeid}: the test reads the raw data of other datasets: '
            + '; '.join(f'{name} is not part of this pypeit_test run' for name in absent)
        )
    for name in names:
        raw_dir = load_dataset(paths.datasets_dir() / name / 'dataset.toml').raw_dir
        if not raw_dir.is_dir():
            pytest.fail(f'{name}: the raw data is missing: no directory {raw_dir}')


def pytest_runtest_setup(item):
    """
    Fail a vet test without ``--redux_out``, and skip one whose required steps did not
    succeed, or that reads another dataset that isn't part of the run or didn't
    succeed.  Skip a unit test that reads the raw data of another dataset that isn't
    part of the run, and fail it if that raw data is missing.
    """
    dataset_file = find_dataset_file(item.path)
    if dataset_file is None:
        return
    kind = dataset_test_kind(item.path, dataset_file)
    if kind == 'unit':
        _setup_unit_test(item, dataset_file)
        return
    if kind != 'vet':
        if item.get_closest_marker('requires_steps') is not None:
            pytest.fail(f'{item.nodeid}: requires_steps applies only to vet tests')
        if item.get_closest_marker('requires_datasets') is not None:
            pytest.fail(
                f'{item.nodeid}: requires_datasets applies only to unit and vet tests'
            )
        return
    if item.config.getoption('redux_out') is None:
        pytest.fail(f'{item.nodeid}: vet tests need --redux_out')
    dataset = load_dataset(dataset_file)
    kinds = required_kinds(item)
    unknown = sorted(set(kinds) - set(config.step_classes()))
    if len(unknown) > 0:
        pytest.fail(
            f'{item.nodeid}: requires_steps names unknown step kind(s) {", ".join(unknown)}'
        )
    missing = sorted(k for k in kinds if not any(s.kind == k for s in dataset.steps))
    if len(missing) > 0:
        pytest.fail(
            f'{item.nodeid}: requires_steps names step kind(s) {", ".join(missing)}, '
            f'which {dataset.name} does not run'
        )
    names = _undeclared_datasets(item, dataset)
    redux_out = Path(item.config.getoption('redux_out')).absolute()
    problems = step_problems(dataset, kinds, redux_out / dataset.instrument / dataset.setup)
    if len(problems) > 0:
        pytest.skip(f'{dataset.name}: ' + '; '.join(problems))
    problems = unavailable_datasets(dataset, names, redux_out, _run_datasets(item))
    if len(problems) > 0:
        pytest.skip(f'{dataset.name}: the test reads other datasets: ' + '; '.join(problems))


@pytest.fixture
def dataset(request, tmp_path):
    """
    The :class:`DatasetContext` of the dataset whose directory holds the test.

    A unit test fails if the dataset's raw data is missing, when the test runs rather
    than when it is collected, so ``pytest --collect-only`` works without data.  (A vet
    test whose dataset hasn't run in ``--redux_out`` is skipped before it gets here:
    its ``test_state.json`` is missing.)
    """
    dataset_file = find_dataset_file(request.path)
    if dataset_file is None:
        pytest.fail(
            f'{request.path} is not in a dataset directory (no dataset.toml above it)'
        )
    redux_out = request.config.getoption('redux_out')
    marker = request.node.get_closest_marker('requires_datasets')
    context = DatasetContext(
        config=load_dataset(dataset_file),
        redux_out=None if redux_out is None else Path(redux_out).absolute(),
        scratch=tmp_path, dependencies=() if marker is None else tuple(marker.args)
    )
    kind = dataset_test_kind(request.path, dataset_file)
    if kind == 'unit' and not context.raw_dir.is_dir():
        pytest.fail(
            f'{context.name}: the raw data is missing: no directory {context.raw_dir}'
        )
    if kind == 'vet' and not context.workdir.is_dir():
        pytest.fail(
            f'{context.name}: the reduction products are missing: no directory '
            f'{context.workdir}'
        )
    return context
