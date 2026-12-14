"""
Tests of the pytest plugin for the PypeIt tests in the dataset directories.

Each test builds a fake test-suite checkout in the ``pytester`` directory, with one
dataset, ``shane_kast_blue/fake``, writes PypeIt tests into its ``unit/`` and ``vet/``
directories, and runs pytest on them.
"""
import json
import textwrap

import pytest

from pypeit_test import plugin

DATASET_TOML = '''\
instrument = "shane_kast_blue"
setup = "fake"
development_test = true

[[pypeit_setup]]

[[reduce]]

[[sensfunc]]
std_file = "Science/spec1d_*.fits"
'''

INSTRUMENT = 'shane_kast_blue'
SETUP = 'fake'


@pytest.fixture
def checkout(pytester, monkeypatch):
    """
    Build the fake checkout, point ``PYPEIT_TST`` at it, and return its paths.

    Returns
    -------
    dict
        ``root``, ``dataset`` (the dataset directory), ``raw`` (its raw-data directory)
        and ``redux_out`` (an output directory, created empty).
    """
    root = pytester.path
    monkeypatch.setenv('PYPEIT_TST', str(root))
    (root / 'pytest.ini').write_text('[pytest]\naddopts = --import-mode=importlib\n')
    tests = root / 'tests'
    tests.mkdir()
    (tests / 'conftest.py').write_text("pytest_plugins = ['pypeit_test.plugin']\n")
    dataset = tests / 'datasets' / INSTRUMENT / SETUP
    dataset.mkdir(parents=True)
    (dataset / 'dataset.toml').write_text(DATASET_TOML)
    raw = root / 'RAW_DATA' / INSTRUMENT / SETUP
    raw.mkdir(parents=True)
    (raw / 'b1.fits.gz').write_text('raw')
    redux_out = root / 'REDUX_OUT'
    redux_out.mkdir()
    plugin._loaded.clear()
    return {'root': root, 'dataset': dataset, 'raw': raw, 'redux_out': redux_out}


def _write_test(checkout, kind, name, body):
    """
    Write a test file into the dataset's ``unit/`` or ``vet/`` directory.
    """
    path = checkout['dataset'] / kind / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(body))
    return path


def _workdir(checkout):
    """
    Return the dataset's output directory, creating it.
    """
    workdir = checkout['redux_out'] / INSTRUMENT / SETUP
    workdir.mkdir(parents=True, exist_ok=True)
    return workdir


def _write_state(checkout, statuses):
    """
    Write the dataset's ``test_state.json``, with one step per ``(label, kind, status)``.
    """
    data = {
        'dataset': f'{INSTRUMENT}/{SETUP}',
        'steps': {
            label: {'label': label, 'kind': kind, 'status': status}
            for label, kind, status in statuses
        },
        'pytest': {}
    }
    (_workdir(checkout) / 'test_state.json').write_text(json.dumps(data))


def _touch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('product')
    return path


def test_unit_dataset_fixture(checkout, pytester):
    _write_test(checkout, 'unit', 'test_context.py', '''
        import pytest
        from pypeit_test.plugin import DatasetPathError

        def test_context(dataset):
            assert dataset.name == 'shane_kast_blue/fake', 'name'
            assert dataset.instrument == 'shane_kast_blue', 'instrument'
            assert dataset.raw_file('b1.fits.gz').name == 'b1.fits.gz', 'raw file'
            assert dataset.scratch.is_dir(), 'scratch'
            assert len(list(dataset.scratch.iterdir())) == 0, 'scratch should start empty'
            with pytest.raises(DatasetPathError, match='no raw file'):
                dataset.raw_file('b2.fits.gz')
            with pytest.raises(DatasetPathError, match='outside the dataset'):
                dataset.raw_file('../other/b1.fits.gz')
            with pytest.raises(DatasetPathError, match='need --redux_out'):
                dataset.workdir
            raw = dataset.find_one('b*.fits.gz', directory=dataset.raw_dir)
            assert raw.name == 'b1.fits.gz', 'an absolute directory needs no --redux_out'
    ''')
    result = pytester.runpytest('tests')
    result.assert_outcomes(passed=1)


def test_unit_missing_raw_data(checkout, pytester):
    _write_test(checkout, 'unit', 'test_raw.py', '''
        def test_raw(dataset):
            pass
    ''')
    for path in checkout['raw'].iterdir():
        path.unlink()
    checkout['raw'].rmdir()

    result = pytester.runpytest('tests', '--collect-only')
    assert result.ret == 0, 'collection should work without raw data'

    result = pytester.runpytest('tests')
    result.assert_outcomes(errors=1)
    result.stdout.fnmatch_lines([f'*the raw data is missing: no directory {checkout["raw"]}*'])


def test_vet_collected_only_with_redux_out(checkout, pytester):
    _write_test(checkout, 'unit', 'test_u.py', 'def test_u():\n    pass\n')
    _write_test(checkout, 'vet', 'test_v.py', 'def test_v():\n    pass\n')
    _write_state(checkout, [('reduce', 'reduce', 'passed')])

    result = pytester.runpytest('tests', '-v')
    result.assert_outcomes(passed=1)
    assert 'test_v.py' not in result.stdout.str(), 'vet tests need --redux_out'

    result = pytester.runpytest('tests', '-v', '--redux_out', str(checkout['redux_out']))
    result.assert_outcomes(passed=2)


def test_vet_named_without_redux_out(checkout, pytester):
    vet = _write_test(checkout, 'vet', 'test_v.py', 'def test_v():\n    pass\n')
    result = pytester.runpytest(str(vet.parent))
    result.assert_outcomes(errors=1)
    result.stdout.fnmatch_lines(['*vet tests need --redux_out*'])


def test_vet_dataset_not_run(checkout, pytester):
    _write_test(checkout, 'vet', 'test_v.py', 'def test_v(dataset):\n    pass\n')
    result = pytester.runpytest('tests', '-rs', '--redux_out', str(checkout['redux_out']))
    result.assert_outcomes(skipped=1)
    result.stdout.fnmatch_lines(['*the dataset has not run in this output directory*'])


def test_vet_find_files(checkout, pytester):
    workdir = _workdir(checkout)
    _write_state(checkout, [('reduce', 'reduce', 'passed')])
    products = workdir / f'{INSTRUMENT}_A'
    _touch(products / 'Science' / 'spec1d_a.fits')
    _touch(products / 'Science' / 'spec1d_b.fits')
    _touch(products / 'Science' / 'spec2d_a.fits')
    _touch(checkout['root'] / 'elsewhere' / 'secret.fits')
    (products / 'link').symlink_to(checkout['root'] / 'elsewhere')
    _write_test(checkout, 'vet', 'test_find.py', '''
        import pytest
        from pypeit_test.plugin import DatasetPathError

        def test_find(dataset):
            assert dataset.products_dir == dataset.workdir / 'shane_kast_blue_A', (
                'pypeit_setup datasets keep their products in <workdir>/<instrument>_A'
            )
            assert dataset.find_one('spec2d_*.fits', directory='Science').name == (
                'spec2d_a.fits'
            ), 'find_one'
            names = [f.name for f in dataset.find_all('Science/spec1d_*.fits')]
            assert names == ['spec1d_a.fits', 'spec1d_b.fits'], 'find_all, sorted'
            with pytest.raises(DatasetPathError, match='expected 1 file.*found 2'):
                dataset.find_one('Science/spec1d_*.fits')
            with pytest.raises(DatasetPathError, match='expected at least one.*found 0'):
                dataset.find_all('Science/missing_*.fits')
            with pytest.raises(DatasetPathError, match='expected 3 file'):
                dataset.find_all('Science/spec1d_*.fits', count=3)
            with pytest.raises(DatasetPathError, match='outside the dataset'):
                dataset.find_all('*.fits', directory='../../..')
            with pytest.raises(DatasetPathError, match='outside the dataset'):
                dataset.find_one('link/secret.fits')
            with pytest.raises(DatasetPathError, match='outside the dataset'):
                dataset.check_path('/')
            assert dataset.product('Science/spec2d_a.fits').is_file(), 'product'
            with pytest.raises(DatasetPathError, match='no product'):
                dataset.product('Science/spec2d_z.fits')
    ''')
    result = pytester.runpytest('tests', '--redux_out', str(checkout['redux_out']))
    result.assert_outcomes(passed=1)


def test_vet_copy_to_scratch(checkout, pytester):
    workdir = _workdir(checkout)
    _write_state(checkout, [('reduce', 'reduce', 'passed')])
    products = workdir / f'{INSTRUMENT}_A'
    _touch(products / 'Calibrations' / 'Arc.fits')
    _touch(products / 'fake.pypeit')
    _write_test(checkout, 'vet', 'test_copy.py', '''
        def test_copy(dataset):
            calibs = dataset.copy_to_scratch('Calibrations')
            assert (calibs / 'Arc.fits').is_file(), 'a directory is copied whole'
            assert calibs.parent == dataset.scratch, 'into scratch'
            copy = dataset.copy_to_scratch('fake.pypeit', name='other.pypeit')
            assert copy == dataset.scratch / 'other.pypeit', 'renamed copy'
            assert (dataset.products_dir / 'fake.pypeit').is_file(), 'original kept'
    ''')
    result = pytester.runpytest('tests', '--redux_out', str(checkout['redux_out']))
    result.assert_outcomes(passed=1)


def test_requires_steps(checkout, pytester):
    _write_state(checkout, [
        ('pypeit_setup', 'pypeit_setup', 'passed'), ('reduce', 'reduce', 'passed'),
        ('sensfunc', 'sensfunc', 'failed')
    ])
    _write_test(checkout, 'vet', 'test_reduce.py', 'def test_reduce():\n    pass\n')
    _write_test(checkout, 'vet', 'test_sens.py', '''
        import pytest
        pytestmark = pytest.mark.requires_steps('sensfunc')

        def test_sens():
            pass
    ''')
    _write_test(checkout, 'vet', 'test_bad_marks.py', '''
        import pytest

        @pytest.mark.requires_steps('flux')
        def test_not_run_by_dataset():
            pass

        @pytest.mark.requires_steps('nonsense')
        def test_unknown_kind():
            pass
    ''')
    _write_test(checkout, 'unit', 'test_unit_mark.py', '''
        import pytest

        @pytest.mark.requires_steps('reduce')
        def test_unit_mark():
            pass
    ''')
    result = pytester.runpytest('tests', '-rs', '--redux_out', str(checkout['redux_out']))
    result.assert_outcomes(passed=1, skipped=1, errors=3)
    result.stdout.fnmatch_lines([
        '*shane_kast_blue/fake: step(s) sensfunc did not succeed*'
    ])
    result.stdout.fnmatch_lines(['*names step kind(s) flux, which shane_kast_blue/fake*'])
    result.stdout.fnmatch_lines(['*names unknown step kind(s) nonsense*'])
    result.stdout.fnmatch_lines(['*requires_steps applies only to vet tests*'])


def test_requires_steps_no_record(checkout, pytester):
    _write_state(checkout, [('pypeit_setup', 'pypeit_setup', 'passed')])
    _write_test(checkout, 'vet', 'test_reduce.py', 'def test_reduce():\n    pass\n')
    result = pytester.runpytest('tests', '-rs', '--redux_out', str(checkout['redux_out']))
    result.assert_outcomes(skipped=1)
    result.stdout.fnmatch_lines(['*no record of a reduce step*'])


def test_steps_option_selects_vet_tests(checkout, pytester):
    _write_state(checkout, [('reduce', 'reduce', 'passed'), ('sensfunc', 'sensfunc', 'passed')])
    _write_test(checkout, 'unit', 'test_u.py', 'def test_u():\n    pass\n')
    _write_test(checkout, 'vet', 'test_reduce.py', 'def test_reduce():\n    pass\n')
    _write_test(checkout, 'vet', 'test_sens.py', '''
        import pytest
        pytestmark = pytest.mark.requires_steps('sensfunc')

        def test_sens():
            pass
    ''')
    args = ['tests', '-v', '--redux_out', str(checkout['redux_out'])]
    result = pytester.runpytest(*args, '--steps', 'sensfunc')
    result.assert_outcomes(passed=2, deselected=1)
    assert 'test_sens' in result.stdout.str(), 'the sensfunc vet test should run'

    result = pytester.runpytest(*args, '--steps', 'flux')
    result.assert_outcomes(passed=1, deselected=2)
    assert result.ret == 0, 'the unit test still runs'


def test_dataset_fixture_outside_dataset(checkout, pytester):
    path = checkout['root'] / 'tests' / 'other' / 'test_x.py'
    path.parent.mkdir(parents=True)
    path.write_text('def test_x(dataset):\n    pass\n')
    result = pytester.runpytest('tests')
    result.assert_outcomes(errors=1)
    result.stdout.fnmatch_lines(['*is not in a dataset directory*'])


def test_find_dataset_file(tmp_path):
    dataset = tmp_path / 'datasets' / 'inst' / 'setup'
    (dataset / 'vet' / 'sub').mkdir(parents=True)
    (dataset / 'dataset.toml').write_text('')
    test_file = dataset / 'vet' / 'sub' / 'test_x.py'
    assert plugin.find_dataset_file(test_file) == dataset / 'dataset.toml', (
        'the nearest dataset.toml above a test file is its dataset'
    )
    assert plugin.dataset_test_kind(test_file, dataset / 'dataset.toml') == 'vet', (
        'a file below vet/ is a vet test'
    )
    assert plugin.dataset_test_kind(dataset / 'test_x.py', dataset / 'dataset.toml') is None, (
        'a file directly in the dataset directory is neither unit nor vet'
    )
    assert plugin.find_dataset_file(tmp_path) is None, 'no dataset.toml above'


def _add_dependency(checkout, statuses):
    """
    Add a second dataset, ``shane_kast_red/other``, that the fake dataset depends on,
    with a ``test_state.json`` of the given ``(label, kind, status)`` steps (none if
    None), and a product.
    """
    other = checkout['root'] / 'tests' / 'datasets' / 'shane_kast_red' / 'other'
    other.mkdir(parents=True)
    (other / 'a.pypeit').write_text('x')
    (other / 'dataset.toml').write_text(
        'instrument = "shane_kast_red"\nsetup = "other"\n\n'
        '[[reduce]]\npypeit_file = "a.pypeit"\n'
    )
    toml_file = checkout['dataset'] / 'dataset.toml'
    toml_file.write_text(
        toml_file.read_text().replace(
            'development_test = true\n',
            'development_test = true\ndepends_on = ["shane_kast_red/other"]\n'
        )
    )
    workdir = checkout['redux_out'] / 'shane_kast_red' / 'other'
    _touch(workdir / 'Science' / 'spec1d_r1.fits')
    if statuses is not None:
        data = {
            'dataset': 'shane_kast_red/other',
            'steps': {
                label: {'label': label, 'kind': kind, 'status': status}
                for label, kind, status in statuses
            }
        }
        (workdir / 'test_state.json').write_text(json.dumps(data))


DEPENDENT_TESTS = '''
    import pytest
    from pypeit_test.plugin import DatasetPathError

    @pytest.mark.requires_datasets('shane_kast_red/other')
    def test_reads_other(dataset):
        other = dataset.dependency('shane_kast_red/other')
        assert other.find_one('Science/spec1d_*.fits').name == 'spec1d_r1.fits', 'product'
        assert other.scratch == dataset.scratch, 'the scratch directory is shared'

    def test_own_only(dataset):
        with pytest.raises(DatasetPathError, match="marker doesn't name it"):
            dataset.dependency('shane_kast_red/other')
'''


def test_requires_datasets(checkout, pytester):
    _write_state(
        checkout, [('pypeit_setup', 'pypeit_setup', 'passed'), ('reduce', 'reduce', 'passed')]
    )
    _add_dependency(checkout, [('reduce', 'reduce', 'passed')])
    _write_test(checkout, 'vet', 'test_dependent.py', DEPENDENT_TESTS)
    args = ['tests', '-rs', '--redux_out', str(checkout['redux_out'])]

    # Without --run_datasets, every dataset counts as part of the run
    pytester.runpytest(*args).assert_outcomes(passed=2)
    # Part of the run
    pytester.runpytest(*args, '--run_datasets=shane_kast_red/other').assert_outcomes(passed=2)
    # Not part of the run
    result = pytester.runpytest(*args, '--run_datasets=')
    result.assert_outcomes(passed=1, skipped=1)
    result.stdout.fnmatch_lines([
        '*shane_kast_blue/fake: the test reads other datasets: shane_kast_red/other is not '
        'part of this pypeit_test run*'
    ])


def test_requires_datasets_failed(checkout, pytester):
    _write_state(
        checkout, [('pypeit_setup', 'pypeit_setup', 'passed'), ('reduce', 'reduce', 'passed')]
    )
    _add_dependency(checkout, [('reduce', 'reduce', 'failed')])
    _write_test(checkout, 'vet', 'test_dependent.py', DEPENDENT_TESTS)
    result = pytester.runpytest('tests', '-rs', '--redux_out', str(checkout['redux_out']))
    result.assert_outcomes(passed=1, skipped=1)
    result.stdout.fnmatch_lines([
        '*shane_kast_red/other did not succeed: step(s) reduce did not succeed*'
    ])


def test_requires_datasets_not_run(checkout, pytester):
    _write_state(
        checkout, [('pypeit_setup', 'pypeit_setup', 'passed'), ('reduce', 'reduce', 'passed')]
    )
    _add_dependency(checkout, None)
    _write_test(checkout, 'vet', 'test_dependent.py', DEPENDENT_TESTS)
    result = pytester.runpytest('tests', '-rs', '--redux_out', str(checkout['redux_out']))
    result.assert_outcomes(passed=1, skipped=1)
    result.stdout.fnmatch_lines(['*shane_kast_red/other did not succeed: no *test_state.json*'])


def test_requires_datasets_misuse(checkout, pytester):
    _write_state(
        checkout, [('pypeit_setup', 'pypeit_setup', 'passed'), ('reduce', 'reduce', 'passed')]
    )
    _write_test(checkout, 'vet', 'test_undeclared.py', '''
        import pytest

        @pytest.mark.requires_datasets('shane_kast_red/other')
        def test_undeclared():
            pass
    ''')
    _write_test(checkout, 'unit', 'test_unit_mark.py', '''
        import pytest

        @pytest.mark.requires_datasets('shane_kast_red/other')
        def test_unit_mark():
            pass
    ''')
    result = pytester.runpytest('tests', '--redux_out', str(checkout['redux_out']))
    result.assert_outcomes(errors=2)
    result.stdout.fnmatch_lines([
        '*test_undeclared.py::test_undeclared: requires_datasets names shane_kast_red/other, '
        'which shane_kast_blue/fake does not list in depends_on*'
    ])
    result.stdout.fnmatch_lines([
        '*test_unit_mark.py::test_unit_mark: requires_datasets names shane_kast_red/other, '
        'which shane_kast_blue/fake does not list in depends_on*'
    ])


UNIT_DEPENDENT_TESTS = '''
    import pytest

    @pytest.mark.requires_datasets('shane_kast_red/other')
    def test_reads_other_raw(dataset):
        other = dataset.dependency('shane_kast_red/other')
        assert other.raw_file('r1.fits.gz').name == 'r1.fits.gz', 'the other raw file'

    def test_own_only(dataset):
        assert dataset.raw_file('b1.fits.gz').name == 'b1.fits.gz', 'its own raw file'
'''


def test_unit_requires_datasets(checkout, pytester):
    _add_dependency(checkout, None)
    _write_test(checkout, 'unit', 'test_dependent.py', UNIT_DEPENDENT_TESTS)

    # The other dataset's raw data is missing: the test that reads it fails, without
    # --redux_out (unit tests need none)
    result = pytester.runpytest('tests')
    result.assert_outcomes(passed=1, errors=1)
    result.stdout.fnmatch_lines([
        '*shane_kast_red/other: the raw data is missing: no directory*RAW_DATA*other*'
    ])

    raw = checkout['root'] / 'RAW_DATA' / 'shane_kast_red' / 'other'
    raw.mkdir(parents=True)
    (raw / 'r1.fits.gz').write_text('raw')
    # Without --run_datasets, every dataset counts as part of the run
    pytester.runpytest('tests').assert_outcomes(passed=2)
    pytester.runpytest('tests', '--run_datasets=shane_kast_red/other').assert_outcomes(
        passed=2
    )
    # Not part of the run: skipped, with the reason
    result = pytester.runpytest('tests', '-rs', '--run_datasets=')
    result.assert_outcomes(passed=1, skipped=1)
    result.stdout.fnmatch_lines([
        '*the test reads the raw data of other datasets: shane_kast_red/other is not part '
        'of this pypeit_test run*'
    ])
