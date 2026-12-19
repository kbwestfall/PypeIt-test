"""
Tests of the new engine, its steps, and the timings, without PypeIt or raw data.

The engine runs in a synthetic test-suite checkout built in ``tmp_path``.  The PypeIt
scripts it calls are replaced by stand-ins on the ``PATH`` (:data:`FAKE_SCRIPT`): each
records its command line, writes the products the real script would, and fails or
writes nothing when told to by an environment variable.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import textwrap
from types import SimpleNamespace

import pytest

from pypeit_test import cloud
from pypeit_test import config
from pypeit_test import engine
from pypeit_test import results
from pypeit_test import runner
from pypeit_test import steps
from pypeit_test import timings

FAKE_SCRIPT = '''\
import json
import os
import sys
from pathlib import Path

name = Path(sys.argv[0]).name
args = sys.argv[1:]
with open(os.environ['FAKE_RECORD'], 'a') as f:
    f.write(json.dumps([name] + args) + '\\n')
# As PypeIt's scripts do when they start; numpy's version is FAKE_NUMPY for the
# datasets whose output directory contains FAKE_NUMPY_FOR
numpy = '2.4.1'
if os.environ.get('FAKE_NUMPY_FOR', '') != '' and os.environ['FAKE_NUMPY_FOR'] in os.getcwd():
    numpy = os.environ['FAKE_NUMPY']
deps = {'python': '3.13.1', 'platform': 'fake', 'pypeit': '3.1.0',
        'dependencies': {'numpy': numpy}, 'optional': {}}
print('[INFO]    :: scriptbase.py 270 record_environment() - PYPEIT_DEPENDENCIES v1 '
      + json.dumps(deps))
if name in os.environ.get('FAKE_FAIL', '').split(','):
    sys.exit(1)
if name in os.environ.get('FAKE_NO_OUTPUT', '').split(','):
    sys.exit(0)

def touch(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('fake')

if name == 'run_pypeit':
    out = Path(args[args.index('-r') + 1]) if '-r' in args else Path('.')
    env = dict(deps, format=1, created='now', packages=[{'name': 'numpy', 'version': numpy}])
    out.mkdir(parents=True, exist_ok=True)
    (out / 'run.env.json').write_text(json.dumps(env))
    touch(out / 'Calibrations' / 'calib.fits')
    touch(out / 'Science' / 'spec2d_frame.fits')
    touch(out / 'Science' / 'spec1d_frame.fits')
elif name == 'pypeit_setup':
    instr = args[args.index('-s') + 1]
    out = Path(args[args.index('--output_path') + 1])
    touch(out / f'{instr}_A' / f'{instr}_A.pypeit')
elif name == 'pypeit_sensfunc':
    touch('sens_frame.fits')
elif name == 'pypeit_flux_setup':
    touch('fake.flux')
elif name == 'pypeit_ql':
    touch(Path(args[args.index('--redux_path') + 1]) / 'ql.fits')
'''

FAKE_SCRIPTS = [
    'run_pypeit', 'pypeit_setup', 'pypeit_sensfunc', 'pypeit_flux_setup',
    'pypeit_flux_calib', 'pypeit_ql', 'pypeit_reduce_by_step'
]

PYPEIT_FILE = '''\
[rdx]
    spectrograph = shane_kast_blue

data read
 path /somewhere/else/
|  filename |  frametype |
| f1.fits.gz | science |
data end
'''

VET_CONFTEST = '''\
def pytest_addoption(parser):
    parser.addoption('--redux_out', default=None)
'''


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def _dataset_toml(instrument, setup, body, development_test=True):
    flag = 'development_test = true\n' if development_test else ''
    return f'instrument = "{instrument}"\nsetup = "{setup}"\n{flag}\n' + textwrap.dedent(body)


@pytest.fixture
def suite(tmp_path, monkeypatch, fake_test_root):
    """
    Build a synthetic test-suite checkout and put the stand-in scripts on the PATH.

    The datasets:

    - ``inst_a/setup1``: reduce, step_by_step, sensfunc, flux and two QL runs, one
      using the reduction's calibrations;
    - ``inst_a/setup2`` and ``inst_b/setup1``: reduce only;
    - ``inst_a/setup3`` and ``inst_c/example``: reduce only, but not in the development
      tests;
    - ``inst_a/no_toml``: a directory with input files but no ``dataset.toml``.

    Returns
    -------
    dict
        ``root`` (the checkout), ``record`` (the file the stand-ins append their
        command lines to) and ``out`` (the output directory to use).
    """
    root = tmp_path / 'suite'
    datasets = root / 'tests' / 'datasets'
    names = [
        'inst_a/setup1', 'inst_a/setup2', 'inst_b/setup1', 'inst_a/setup3', 'inst_c/example',
        'inst_a/no_toml'
    ]
    for name in names:
        instrument, setup = name.split('/')
        _write(root / 'RAW_DATA' / instrument / setup / 'f1.fits.gz', 'raw')
        _write(datasets / instrument / setup / f'{instrument}_{setup}.pypeit', PYPEIT_FILE)
    body = '''
        [[reduce]]
        pypeit_file = "inst_a_setup1.pypeit"

        [[step_by_step]]
        files = ["f1.fits.gz"]
        detectors = ["1"]

        [[sensfunc]]
        std_file = "Science/spec1d_*.fits"

        [[flux]]
        file = "inst_a_setup1.flux"

        [[ql]]
        name = "raw"
        files = ["f1.fits.gz"]

        [[ql]]
        name = "calib"
        files = ["f1.fits.gz"]
        options = { "--setup_calib_dir" = "{calib_dir}", "--det" = 1, "--flag" = true }
    '''
    toml = datasets / 'inst_a' / 'setup1' / 'dataset.toml'
    _write(toml, _dataset_toml('inst_a', 'setup1', body))
    _write(datasets / 'inst_a' / 'setup1' / 'inst_a_setup1.flux', 'flux file')
    for name in ['inst_a/setup2', 'inst_b/setup1', 'inst_a/setup3', 'inst_c/example']:
        instrument, setup = name.split('/')
        body = f'[[reduce]]\npypeit_file = "{instrument}_{setup}.pypeit"\n'
        toml = datasets / instrument / setup / 'dataset.toml'
        development_test = name in ['inst_a/setup2', 'inst_b/setup1']
        _write(toml, _dataset_toml(instrument, setup, body, development_test=development_test))

    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    for name in FAKE_SCRIPTS:
        script = bin_dir / name
        script.write_text(f'#!{sys.executable}\n{FAKE_SCRIPT}')
        script.chmod(0o755)
    record = tmp_path / 'record.jsonl'
    monkeypatch.setenv('PATH', f'{bin_dir}{os.pathsep}{os.environ["PATH"]}')
    monkeypatch.setenv('FAKE_RECORD', str(record))
    monkeypatch.setenv('PYPEIT_TST', str(root))
    monkeypatch.delenv('FAKE_FAIL', raising=False)
    monkeypatch.delenv('FAKE_NO_OUTPUT', raising=False)
    monkeypatch.delenv('FAKE_NUMPY_FOR', raising=False)
    return {'root': root, 'record': record, 'out': tmp_path / 'out'}


def _run(monkeypatch, *args):
    """
    Run ``pypeit_test`` with the given arguments and return its exit status.
    """
    monkeypatch.setattr(sys, 'argv', ['pypeit_test'] + [str(a) for a in args])
    return runner.main()


def _recorded(suite):
    """
    Return the command lines the stand-in scripts recorded, as lists.
    """
    if not suite['record'].is_file():
        return []
    return [json.loads(line) for line in suite['record'].read_text().splitlines()]


def _state(suite, name):
    """
    Return the statuses recorded in a dataset's ``test_state.json``.
    """
    data = json.loads((suite['out'] / name / 'test_state.json').read_text())
    return {label: step['status'] for label, step in data['steps'].items()}


def _registered():
    datasets, errors = config.load_datasets()
    assert len(errors) == 0, f'the synthetic datasets should load: {errors}'
    return datasets


# ---------------------------------------------------------------------------------------
# Test types and selection


def test_expand_test_types_with_selection():
    types = engine.expand_test_types(['all'], selected=True)
    assert 'pypeit_tests' not in types, 'with -i/-s, all should leave out pypeit_tests'
    assert types == [t for t in engine.test_types() if t != 'pypeit_tests'], (
        'with -i/-s, all should keep every other test type'
    )
    assert 'pypeit_tests' in engine.expand_test_types(['all', 'pypeit_tests'], selected=True), (
        'pypeit_tests should still run with -i/-s when requested by name'
    )


def test_expand_test_types():
    assert engine.expand_test_types(['all']) == list(engine.test_types()), (
        'all should expand to every test type'
    )
    types = engine.expand_test_types(['vet', 'after', 'reduce'])
    assert types == ['reduce', 'afterburn', 'vet'], (
        'test types should be returned in the fixed order, with after meaning afterburn'
    )
    with pytest.raises(engine.SelectionError, match='Unknown test type'):
        engine.expand_test_types(['reduction'])


def test_select_development_tests_by_default(suite):
    selected = engine.select_datasets(_registered())
    assert [d.name for d in selected] == ['inst_a/setup1', 'inst_a/setup2', 'inst_b/setup1'], (
        'with no filters, every dataset in the development tests should be selected, '
        'sorted by name'
    )


@pytest.mark.parametrize('instruments, setups, expected', [
    (['inst_a'], None, ['inst_a/setup1', 'inst_a/setup2']),
    (None, ['setup1'], ['inst_a/setup1', 'inst_b/setup1']),
    (['inst_b'], ['setup1'], ['inst_b/setup1']),
    (None, ['inst_a/setup2'], ['inst_a/setup2']),
    (['inst_b'], ['inst_a/setup2'], ['inst_a/setup2', 'inst_b/setup1']),
    (None, ['inst_a/setup3'], ['inst_a/setup3']),
    (['inst_a'], ['inst_c/example'], ['inst_a/setup1', 'inst_a/setup2', 'inst_c/example']),
])
def test_selection_rules(suite, instruments, setups, expected):
    selected = engine.select_datasets(_registered(), instruments=instruments, setups=setups)
    assert [d.name for d in selected] == expected, (
        f'-i {instruments} -s {setups} should select {expected}; a dataset outside the '
        'development tests only when named as instrument/setup'
    )


@pytest.mark.parametrize('instruments, setups, message', [
    (['inst_d'], None, 'Unknown instrument "inst_d"'),
    (['inst_c'], None, 'Instrument "inst_c" has no dataset in the development tests'),
    (None, ['setup9'], 'No dataset in the development tests has setup "setup9"$'),
    (None, ['example'], r'setup "example" \(inst_c/example not in the development tests'),
    (['inst_b'], ['setup2'], 'Instrument "inst_b" has none of the setups setup2'),
    (None, ['inst_a/setup9'], 'Unknown dataset "inst_a/setup9": there is no .*dataset.toml'),
    (None, ['inst_a/no_toml'], 'Unknown dataset "inst_a/no_toml"'),
])
def test_selection_errors(suite, instruments, setups, message):
    with pytest.raises(engine.SelectionError, match=message):
        engine.select_datasets(_registered(), instruments=instruments, setups=setups)


# ---------------------------------------------------------------------------------------
# Plans


def _dataset(*cfgs):
    return config.Dataset(
        instrument='inst_a', setup='setup1', directory=Path('/nowhere'), raw='inst_a/setup1',
        tags=[], steps=list(cfgs)
    )


def test_build_steps_labels():
    dataset = _dataset(
        config.ReduceStep(pypeit_file='a.pypeit'),
        config.ReduceStep(pypeit_file='b.pypeit', std=True),
        config.FluxStep(file='a.flux'), config.FluxStep(file='b.flux'),
        config.QuickLookStep(files=['f'], name='x'), config.QuickLookStep(files=['f']),
        config.DatacubeSetupStep(target='Feige 110')
    )
    context = steps.Context(dataset=dataset, workdir=Path('/out/a'), redux_out=Path('/out'))
    labels = [s.label for s in steps.build_steps(context)]
    assert labels == ['reduce', 'reduce_std', 'flux', 'flux_2', 'ql_x', 'ql',
                      'datacube_setup_Feige110'], 'each step should get a unique label'


def test_order_follows_after():
    dataset = _dataset(
        config.ReduceStep(pypeit_file='a.pypeit'),
        config.SensfuncStep(std_file='x', after=['ql']),
        config.QuickLookStep(files=['f'])
    )
    context = steps.Context(dataset=dataset, workdir=Path('/out/a'), redux_out=Path('/out'))
    ordered, depends = engine.order_steps(steps.build_steps(context))
    assert [s.label for s in ordered] == ['reduce', 'ql', 'sensfunc'], (
        '"after" should move a step after the kinds it names'
    )
    assert depends['sensfunc'] == ['reduce', 'ql'], (
        'sensfunc should depend on the reduction and, by "after", on the QL run'
    )


def test_order_rejects_a_cycle():
    dataset = _dataset(
        config.ReduceStep(pypeit_file='a.pypeit', after=['sensfunc']),
        config.SensfuncStep(std_file='x')
    )
    context = steps.Context(dataset=dataset, workdir=Path('/out/a'), redux_out=Path('/out'))
    with pytest.raises(engine.PlanError, match='cycle'):
        engine.order_steps(steps.build_steps(context))


def _plan(suite, types, kinds=None, no_deps=False):
    dataset = [d for d in _registered() if d.name == 'inst_a/setup1'][0]
    return engine.expand_plan(
        dataset, types, suite['out'], kinds=kinds, no_deps=no_deps
    )


def test_plan_by_stage(suite):
    plan = _plan(suite, ['afterburn'])
    assert [s.label for s in plan.steps] == ['sensfunc', 'flux'], (
        'a stage should select its steps only, without adding the reduction'
    )
    assert plan.depends == {'sensfunc': [], 'flux': ['sensfunc']}, (
        'only dependencies within the plan should be kept'
    )
    assert not plan.complete, 'the plan should not be marked complete'
    assert _plan(suite, ['reduce', 'afterburn', 'ql']).complete, (
        'a plan with every step should be marked complete'
    )


def test_plan_steps_adds_requirements(suite):
    plan = _plan(suite, ['afterburn'], kinds=['flux'])
    assert [s.label for s in plan.steps] == ['reduce', 'sensfunc', 'flux'], (
        '--steps flux should add the steps flux requires, directly or not'
    )
    assert plan.requested == ['flux'], 'only flux should be marked as requested'

    plan = _plan(suite, ['afterburn'], kinds=['flux'], no_deps=True)
    assert [s.label for s in plan.steps] == ['flux'], '--no-deps should run flux alone'


def test_build_plans_checks_kinds(suite):
    datasets = _registered()
    with pytest.raises(engine.SelectionError, match='Unknown step kind "fluxing"'):
        engine.build_plans(datasets, ['afterburn'], suite['out'], kinds=['fluxing'])
    with pytest.raises(engine.SelectionError, match='which the requested test types'):
        engine.build_plans(datasets, ['reduce'], suite['out'], kinds=['flux'])
    with pytest.raises(engine.SelectionError, match='No selected dataset has a step'):
        engine.build_plans(datasets, ['afterburn'], suite['out'], kinds=['coadd2d'])
    plans = engine.build_plans(datasets, ['afterburn'], suite['out'])
    assert [p.dataset.name for p in plans] == ['inst_a/setup1'], (
        'datasets with nothing to run should be dropped'
    )


def test_plan_json(suite, monkeypatch, capsys):
    assert _run(monkeypatch, 'plan', '--json', 'reduce', '-s', 'setup1') == 0, (
        'plan should succeed'
    )
    data = json.loads(capsys.readouterr().out)
    assert [d['name'] for d in data['datasets']] == ['inst_a/setup1', 'inst_b/setup1'], (
        'plan should list the selected datasets'
    )
    assert data['raw_dirs'] == ['inst_a/setup1', 'inst_b/setup1'], (
        'plan should list the raw directories the datasets need'
    )
    assert [s['label'] for s in data['datasets'][0]['steps']] == ['reduce', 'step_by_step'], (
        'the reduce test type should plan the REDUCE steps'
    )
    assert not suite['out'].exists(), 'plan should not create the output directory'


def test_plan_rejects_bad_selection(suite, monkeypatch, capsys):
    assert _run(monkeypatch, 'plan', 'reduce', '-s', 'inst_a/nope') == 1, (
        'plan should fail for an unknown dataset'
    )
    assert 'Unknown dataset' in capsys.readouterr().err, 'the error should be printed'


# ---------------------------------------------------------------------------------------
# Running


def test_run_everything(suite, monkeypatch):
    report = suite['out'] / 'report.txt'
    csv = suite['out'] / 'perf.csv'
    status = _run(
        monkeypatch, 'reduce', 'afterburn', 'ql', '--engine', 'new', '-o', suite['out'],
        '-r', report, '-c', csv, '-t', '2'
    )
    assert status == 0, 'every step should pass'
    assert _state(suite, 'inst_a/setup1') == {
        'reduce': 'passed', 'step_by_step': 'passed', 'sensfunc': 'passed',
        'flux': 'passed', 'ql_raw': 'passed', 'ql_calib': 'passed'
    }, 'test_state.json should record every step of inst_a/setup1'

    workdir = suite['out'] / 'inst_a' / 'setup1'
    pypeit_file = (workdir / 'inst_a_setup1.pypeit').read_text()
    assert f'path {suite["root"]}/RAW_DATA/inst_a/setup1/' in pypeit_file, (
        'the copied .pypeit file should read the dataset\'s raw directory'
    )
    commands = _recorded(suite)
    ql = [c for c in commands if c[0] == 'pypeit_ql' and '--setup_calib_dir' in c][0]
    assert ql[ql.index('--setup_calib_dir') + 1] == str(workdir / 'Calibrations'), (
        '{calib_dir} should be replaced by the reduction\'s calibrations'
    )
    assert ql[ql.index('--det') + 1] == '1' and ql[-1] == '--flag', (
        'options should be passed in order, with true giving a flag'
    )
    by_step = [c for c in commands if c[0] == 'pypeit_reduce_by_step']
    assert [c[3] for c in by_step] == ['process', 'findobj', 'extract'], (
        'step_by_step should run each reduction step'
    )
    assert (workdir / 'logs' / 'reduce.log').is_file(), 'each step should write its log'

    text = report.read_text()
    assert 'Steps: 8 planned, 8 passed, 0 failed' in text, 'the report should count the steps'
    assert csv.read_text().startswith('Setup,Test Type'), 'the CSV should be written'
    updated = timings.load(suite['out'] / 'timings.json')
    assert sorted(updated) == ['inst_a/setup1', 'inst_a/setup2', 'inst_b/setup1'], (
        'the updated timings should record every fully run dataset'
    )
    assert 'Simulated wall time with 2 job(s)' in text, (
        'the report should include the order comparison, simulated with the run\'s jobs'
    )
    assert 'pypeit_test timings' in text and '--details' in text, (
        'the report should say how to see the per-dataset changes'
    )


def test_failure_skips_dependents(suite, monkeypatch):
    monkeypatch.setenv('FAKE_FAIL', 'pypeit_sensfunc')
    status = _run(monkeypatch, 'reduce', 'afterburn', 'ql', '--engine', 'new',
                  '-o', suite['out'], '-i', 'inst_a')
    assert status == 1, 'the exit status should count the one failed step'
    assert _state(suite, 'inst_a/setup1') == {
        'reduce': 'passed', 'step_by_step': 'passed', 'sensfunc': 'failed',
        'ql_raw': 'passed', 'ql_calib': 'passed'
    }, 'flux should be skipped (not recorded), and the independent steps should still run'
    assert sorted(timings.load(suite['out'] / 'timings.json')) == ['inst_a/setup2'], (
        'only the dataset that ran fully and passed should be measured'
    )


def test_missing_output_fails_the_step(suite, monkeypatch):
    monkeypatch.setenv('FAKE_NO_OUTPUT', 'pypeit_sensfunc')
    report = suite['out'] / 'report.txt'
    status = _run(monkeypatch, 'reduce', 'afterburn', '--engine', 'new', '-o', suite['out'],
                  '-s', 'inst_a/setup1', '-r', report)
    assert status == 1, 'a step that writes no products should fail'
    assert 'Expected output not found' in report.read_text(), (
        'the report should name the missing product'
    )


def test_missing_raw_data_stops_the_dataset(suite, monkeypatch):
    (suite['root'] / 'RAW_DATA' / 'inst_a' / 'setup2' / 'f1.fits.gz').unlink()
    (suite['root'] / 'RAW_DATA' / 'inst_a' / 'setup2').rmdir()
    status = _run(monkeypatch, 'reduce', '--engine', 'new', '-o', suite['out'], '-i', 'inst_a')
    assert status == 1, 'a dataset with no raw data should count as one failure'
    assert not (suite['out'] / 'inst_a' / 'setup2' / 'test_state.json').exists(), (
        'none of its steps should run'
    )
    assert _state(suite, 'inst_a/setup1')['reduce'] == 'passed', (
        'the other datasets should still run'
    )


def test_reuse(suite, monkeypatch):
    args = ['--engine', 'new', '-o', suite['out'], '-s', 'inst_a/setup1']
    assert _run(monkeypatch, 'reduce', 'afterburn', *args) == 0, 'the first run should pass'
    suite['record'].unlink()

    assert _run(monkeypatch, 'afterburn', '--steps', 'flux', '--reuse', *args) == 0, (
        'the reuse run should pass'
    )
    assert [c[0] for c in _recorded(suite)] == ['pypeit_flux_calib'], (
        'only the requested step should run; reduce and sensfunc should be reused'
    )
    suite['record'].unlink()

    template = suite['root'] / 'tests' / 'datasets' / 'inst_a' / 'setup1' / 'inst_a_setup1.pypeit'
    template.write_text(template.read_text() + '# changed\n')
    assert _run(monkeypatch, 'afterburn', '--steps', 'flux', '--reuse', *args) == 0, (
        'the run after the change should pass'
    )
    expected = ['run_pypeit', 'pypeit_sensfunc', 'pypeit_flux_calib']
    assert [c[0] for c in _recorded(suite)] == expected, (
        'a changed input should rerun its step and every step after it'
    )


def test_no_deps(suite, monkeypatch):
    status = _run(monkeypatch, 'afterburn', '--engine', 'new', '-o', suite['out'],
                  '-s', 'inst_a/setup1', '--steps', 'flux', '--no-deps')
    assert status == 0, 'flux should run on its own'
    assert [c[0] for c in _recorded(suite)] == ['pypeit_flux_calib'], (
        '--no-deps should run only the named step'
    )


def test_dataset_pytest_stages(suite, monkeypatch):
    dataset_dir = suite['root'] / 'tests' / 'datasets' / 'inst_a' / 'setup2'
    _write(dataset_dir / 'unit' / 'test_raw.py', 'def test_ok():\n    assert True\n')
    _write(dataset_dir / 'vet' / 'conftest.py', VET_CONFTEST)
    _write(dataset_dir / 'vet' / 'test_products.py',
           'def test_ok():\n    assert True\n\ndef test_bad():\n    assert False\n')
    report = suite['out'] / 'report.txt'
    status = _run(monkeypatch, 'unit', 'reduce', 'vet', '--engine', 'new', '-o', suite['out'],
                  '-s', 'inst_a/setup2', '-r', report)
    assert status == 1, 'the one failed vet test should count as one failure'
    state = json.loads((suite['out'] / 'inst_a' / 'setup2' / 'test_state.json').read_text())
    assert state['pytest']['unit']['tests'] == 1 and state['pytest']['unit']['failures'] == 0, (
        'the unit result should be read from the JUnit file'
    )
    failed = state['pytest']['vet']['failed']
    assert len(failed) == 1 and failed[0].endswith('test_products::test_bad'), (
        'the failed vet test should be named'
    )
    assert f'FAILED {failed[0]}' in report.read_text(), 'the report should list the failed test'


def test_vet_only_run(suite, monkeypatch):
    datasets = suite['root'] / 'tests' / 'datasets'
    for name in ['inst_a/setup2', 'inst_b/setup1']:
        _write(datasets / name / 'vet' / 'conftest.py', VET_CONFTEST)
        _write(datasets / name / 'vet' / 'test_products.py', 'def test_ok():\n    assert True\n')
    args = ['--engine', 'new', '-o', suite['out']]
    assert _run(monkeypatch, 'reduce', *args, '-s', 'inst_a/setup2') == 0, (
        'the reduction should pass'
    )

    report = suite['out'] / 'report.txt'
    status = _run(
        monkeypatch, 'vet', *args, '-s', 'inst_a/setup2', 'inst_b/setup1', '-r', report
    )
    assert status == 0, 'a dataset that never ran should not count as a failure'
    state = json.loads((suite['out'] / 'inst_a' / 'setup2' / 'test_state.json').read_text())
    assert state['pytest']['vet']['tests'] == 1, (
        'the vet tests of the reduced dataset should run on its products'
    )
    assert not (suite['out'] / 'inst_b' / 'setup1').exists(), (
        'nothing should be written for a dataset that never ran'
    )
    text = report.read_text()
    assert 'Note: Vet tests not run: the dataset has not run in' in text, (
        'the report should say why the vet tests of the other dataset did not run'
    )
    assert 'Vet tests not run for 1 dataset(s)' in text, 'the summary should count them'


def test_steps_select_vet_tests(suite, monkeypatch):
    # The real plugin, as loaded by tests/conftest.py of a checkout
    _write(suite['root'] / 'pytest.ini', '[pytest]\naddopts = --import-mode=importlib\n')
    _write(suite['root'] / 'tests' / 'conftest.py', "pytest_plugins = ['pypeit_test.plugin']\n")
    dataset_dir = suite['root'] / 'tests' / 'datasets' / 'inst_a' / 'setup1'
    _write(dataset_dir / 'unit' / 'test_raw.py', 'def test_raw(dataset):\n    pass\n')
    _write(dataset_dir / 'vet' / 'test_reduce.py', 'def test_reduce(dataset):\n    pass\n')
    _write(dataset_dir / 'vet' / 'test_flux.py',
           'import pytest\n\npytestmark = pytest.mark.requires_steps("flux")\n\n'
           'def test_flux(dataset):\n    pass\n')
    args = ['--engine', 'new', '-o', suite['out'], '-s', 'inst_a/setup1']
    state_file = suite['out'] / 'inst_a' / 'setup1' / 'test_state.json'

    stages = ['unit', 'reduce', 'afterburn', 'ql', 'vet']
    assert _run(monkeypatch, *stages, *args) == 0, 'the full run should pass'
    state = json.loads(state_file.read_text())
    assert state['pytest']['unit']['tests'] == 1, 'the unit test should run'
    assert state['pytest']['vet']['tests'] == 2, 'both vet tests should run'

    assert _run(monkeypatch, 'afterburn', 'vet', *args, '--steps', 'flux', '--reuse') == 0, (
        'rerunning the flux step and its vet tests should pass'
    )
    state = json.loads(state_file.read_text())
    assert state['pytest']['vet']['tests'] == 1, 'only the vet test of flux should run'
    assert state['pytest']['vet']['skipped'] == 0, 'the flux step succeeded'
    assert state['pytest']['vet']['start'] > state['pytest']['unit']['start'], (
        'with --steps, the unit tests should not run again'
    )

    assert _run(monkeypatch, 'afterburn', 'vet', *args, '--steps', 'sensfunc', '--reuse') == 0, (
        'no vet test depending on the selected steps is not a failure'
    )
    state = json.loads(state_file.read_text())
    assert state['pytest']['vet']['tests'] == 0, 'every vet test should be deselected'

    monkeypatch.setenv('FAKE_FAIL', 'pypeit_flux_calib')
    assert _run(monkeypatch, 'afterburn', 'vet', *args, '--steps', 'flux', '--reuse') == 1, (
        'the failed flux step should be the one failure'
    )
    state = json.loads(state_file.read_text())
    assert state['pytest']['vet']['skipped'] == 1, (
        'the vet test of a failed step should be skipped, not failed'
    )


def _plan_stub(name, depends_on=()):
    """
    A stand-in for a TestPlan, with only what order_for_dependencies reads.
    """
    return SimpleNamespace(dataset=SimpleNamespace(name=name, depends_on=list(depends_on)))


def test_order_for_dependencies():
    plans = [
        _plan_stub('a', ['c']), _plan_stub('b'), _plan_stub('c', ['d']), _plan_stub('d'),
        _plan_stub('e', ['not/in/run'])
    ]
    ordered = [p.dataset.name for p in engine.order_for_dependencies(plans)]
    assert ordered == ['b', 'd', 'c', 'a', 'e'], (
        'each plan should follow the plans it depends on, and otherwise keep its place'
    )


def test_dependent_vet_tests(suite, monkeypatch):
    # The real plugin, as loaded by tests/conftest.py of a checkout
    _write(suite['root'] / 'pytest.ini', '[pytest]\naddopts = --import-mode=importlib\n')
    _write(suite['root'] / 'tests' / 'conftest.py', "pytest_plugins = ['pypeit_test.plugin']\n")
    dataset_dir = suite['root'] / 'tests' / 'datasets' / 'inst_a' / 'setup2'
    toml = dataset_dir / 'dataset.toml'
    toml.write_text(toml.read_text().replace(
        'development_test = true\n', 'development_test = true\ndepends_on = ["inst_b/setup1"]\n'
    ))
    _write(dataset_dir / 'vet' / 'test_other.py', textwrap.dedent('''\
        import pytest

        @pytest.mark.requires_datasets('inst_b/setup1')
        def test_reads_other(dataset):
            dataset.dependency('inst_b/setup1').find_one('inst_b_setup1.pypeit')

        def test_own(dataset):
            pass
    '''))
    report = suite['out'] / 'report.txt'
    args = ['reduce', 'vet', '--engine', 'new', '-o', suite['out'], '-r', report, '-t', 2]

    # With the dataset it depends on, which is scheduled first
    assert _run(monkeypatch, *args, '-s', 'inst_a/setup2', 'inst_b/setup1') == 0, (
        'the run with both datasets should pass'
    )
    state = json.loads((suite['out'] / 'inst_a' / 'setup2' / 'test_state.json').read_text())
    other = json.loads((suite['out'] / 'inst_b' / 'setup1' / 'test_state.json').read_text())
    assert state['pytest']['vet']['tests'] == 2 and state['pytest']['vet']['skipped'] == 0, (
        'both vet tests should run'
    )
    assert state['pytest']['vet']['start'] > other['steps']['reduce']['end'], (
        'the vet tests should wait for the dataset they read'
    )

    # Without it
    assert _run(monkeypatch, *args, '-s', 'inst_a/setup2') == 0, (
        'a skipped test is not a failure'
    )
    state = json.loads((suite['out'] / 'inst_a' / 'setup2' / 'test_state.json').read_text())
    assert state['pytest']['vet']['skipped'] == 1, 'the test reading inst_b/setup1 is skipped'
    text = report.read_text()
    assert 'SKIPPED' in text and 'inst_b/setup1 is not part of this pypeit_test run' in text, (
        'the report should give the reason for the skipped test'
    )


def test_dependent_unit_tests(suite, monkeypatch):
    # The real plugin, as loaded by tests/conftest.py of a checkout
    _write(suite['root'] / 'pytest.ini', '[pytest]\naddopts = --import-mode=importlib\n')
    _write(suite['root'] / 'tests' / 'conftest.py', "pytest_plugins = ['pypeit_test.plugin']\n")
    dataset_dir = suite['root'] / 'tests' / 'datasets' / 'inst_a' / 'setup2'
    toml = dataset_dir / 'dataset.toml'
    toml.write_text(toml.read_text().replace(
        'development_test = true\n', 'development_test = true\ndepends_on = ["inst_b/setup1"]\n'
    ))
    _write(dataset_dir / 'unit' / 'test_other_raw.py', textwrap.dedent('''\
        import pytest

        @pytest.mark.requires_datasets('inst_b/setup1')
        def test_reads_other_raw(dataset):
            dataset.dependency('inst_b/setup1').raw_file('f1.fits.gz')

        def test_own(dataset):
            dataset.raw_file('f1.fits.gz')
    '''))
    report = suite['out'] / 'report.txt'
    args = ['unit', '--engine', 'new', '-o', suite['out'], '-r', report]

    assert _run(monkeypatch, *args, '-s', 'inst_a/setup2', 'inst_b/setup1') == 0, (
        'the run with both datasets should pass'
    )
    state = json.loads((suite['out'] / 'inst_a' / 'setup2' / 'test_state.json').read_text())
    assert state['pytest']['unit']['tests'] == 2 and state['pytest']['unit']['skipped'] == 0, (
        'both unit tests should run'
    )
    text = report.read_text()
    assert 'Unit tests: 1 dataset(s), 2 passed, 0 failed, 0 skipped' in text, (
        'the summary should total the unit tests of the datasets'
    )
    assert 'Steps: none planned' in text and 'Vet tests:' not in text, (
        'a unit-only run should say it planned no steps, and give no vet totals'
    )

    assert _run(monkeypatch, *args, '-s', 'inst_a/setup2') == 0, (
        'a skipped test is not a failure'
    )
    state = json.loads((suite['out'] / 'inst_a' / 'setup2' / 'test_state.json').read_text())
    assert state['pytest']['unit']['skipped'] == 1, (
        'the unit test reading the raw data of inst_b/setup1 is skipped'
    )
    text = report.read_text()
    assert 'inst_b/setup1 is not part of this pypeit_test run' in text, (
        'the report should give the reason for the skipped test'
    )
    assert 'Unit tests: 1 dataset(s), 1 passed, 0 failed, 1 skipped' in text, (
        'the unit totals should count the skipped test'
    )


def test_data_only_dataset(suite, monkeypatch):
    _write(suite['root'] / 'pytest.ini', '[pytest]\naddopts = --import-mode=importlib\n')
    _write(suite['root'] / 'tests' / 'conftest.py', "pytest_plugins = ['pypeit_test.plugin']\n")
    _write(suite['root'] / 'RAW_DATA' / 'inst_d' / 'raw_only' / 'f1.fits.gz', 'raw')
    dataset_dir = suite['root'] / 'tests' / 'datasets' / 'inst_d' / 'raw_only'
    _write(dataset_dir / 'dataset.toml', _dataset_toml('inst_d', 'raw_only', ''))
    _write(dataset_dir / 'unit' / 'test_raw.py', textwrap.dedent('''\
        def test_raw(dataset):
            dataset.raw_file('f1.fits.gz')
    '''))
    args = ['--engine', 'new', '-o', suite['out']]

    assert _run(monkeypatch, 'reduce', *args) == 0, 'the reduce run should pass'
    assert not (suite['out'] / 'inst_d').exists(), (
        'a data-only dataset has nothing to do in a reduce run'
    )
    assert _run(monkeypatch, 'unit', *args) == 0, 'the unit run should pass'
    state = json.loads((suite['out'] / 'inst_d' / 'raw_only' / 'test_state.json').read_text())
    assert state['pytest']['unit']['tests'] == 1, (
        'a data-only dataset should run its unit tests'
    )


def test_plan_with_steps_has_no_unit_tests(suite):
    dataset_dir = suite['root'] / 'tests' / 'datasets' / 'inst_a' / 'setup1'
    (dataset_dir / 'unit').mkdir()
    (dataset_dir / 'vet').mkdir()
    dataset = config.load_dataset(dataset_dir / 'dataset.toml')
    plan = engine.expand_plan(dataset, ['unit', 'afterburn', 'vet'], suite['out'])
    assert plan.unit_dir is not None and plan.vet_dir is not None, (
        'without --steps, the unit and vet tests run with their stages'
    )
    plan = engine.expand_plan(
        dataset, ['unit', 'afterburn', 'vet'], suite['out'], kinds=['flux']
    )
    assert plan.unit_dir is None, 'with --steps, the unit tests do not run'
    assert plan.vet_dir is not None and plan.kinds == ['flux'], (
        'with --steps, the vet tests run, selected by kind'
    )
    plan = engine.expand_plan(
        dataset, ['unit', 'afterburn', 'vet'], suite['out'], kinds=['coadd2d']
    )
    assert plan.vet_dir is None, 'no vet tests for a dataset without the selected kinds'


def test_pytest_result_with_steps():
    result = engine.PytestResult(name='vet', returncode=5)
    assert result.num_failed == 1, 'collecting no tests is a failure'
    result = engine.PytestResult(name='vet', returncode=5, selected_only=True)
    assert result.num_failed == 0, 'with --steps, every test deselected is not a failure'
    assert 'no tests selected' in result.summary(), 'the summary says why nothing ran'


def test_dataset_outside_development_tests(suite, monkeypatch):
    args = ['--engine', 'new', '-o', suite['out']]
    assert _run(monkeypatch, 'reduce', *args) == 0, 'the full run should pass'
    assert not (suite['out'] / 'inst_a' / 'setup3').exists(), (
        'a full run should not include a dataset outside the development tests'
    )
    assert not (suite['out'] / 'inst_a' / 'no_toml').exists(), (
        'a directory without a dataset.toml should be ignored'
    )

    report = suite['out'] / 'report.txt'
    assert _run(monkeypatch, 'reduce', *args, '-s', 'inst_a/setup3', '-r', report) == 0, (
        'a dataset outside the development tests should run when named'
    )
    assert _state(suite, 'inst_a/setup3') == {'reduce': 'passed'}, 'its reduction should run'
    assert 'inst_a/setup3 (not in development tests)' in report.read_text(), (
        'the report should mark it'
    )
    assert 'inst_a/setup3' not in timings.load(suite['out'] / 'timings.json'), (
        'it should not be measured'
    )


@pytest.mark.parametrize('args, message', [
    (['reduce', '--engine', 'old', '--steps', 'reduce'], '--steps requires --engine new'),
    (['reduce', '-p'], '--prep_only is not supported by the new engine'),
    (['reduce', '--debug'], 'or --engine old'),
    (['reduce', '--engine', 'old', '--fetch'], '--fetch requires --engine new'),
    (['reduce', '--engine', 'old', '--upload', 'up'], '--upload requires --engine new'),
    (['reduce', '--engine', 'new', '--cloud'], '--cloud requires --upload'),
    (['reduce', '--engine', 'new', '--disk-budget', '0'], '--disk-budget must be positive'),
    (['reduce', '--engine', 'old', '--resume'], '--resume requires --engine new'),
    (['reduce', '--engine', 'new', '--resume'], '--resume requires --upload'),
])
def test_engine_options(suite, monkeypatch, capsys, args, message):
    assert _run(monkeypatch, *args) == 1, 'the wrong options for the engine should fail'
    assert message in capsys.readouterr().err, 'the error should name the option'


def test_default_engine(suite):
    assert runner.parser(['reduce']).engine == 'new', 'the new engine should be the default'
    assert runner.parser(['reduce', '--engine', 'old']).engine == 'old', (
        'the old engine should still be selectable'
    )


# ---------------------------------------------------------------------------------------
# Steps


def test_write_pypeit_file(tmp_path):
    template = _write(tmp_path / 'a.pypeit', PYPEIT_FILE)
    out = tmp_path / 'out' / 'a.pypeit'
    steps.write_pypeit_file(template, Path('/raw/inst/setup'), out)
    assert ' path /raw/inst/setup/\n' in out.read_text(), (
        'the data block\'s path should point to the raw directory'
    )
    restored = out.read_text().replace(' path /raw/inst/setup/\n', ' path /somewhere/else/\n')
    assert restored == PYPEIT_FILE, 'nothing else should change'


def test_merge_coadd1d_file(tmp_path):
    coadd = _write(tmp_path / 'a.coadd1d', textwrap.dedent('''\
        [coadd1d]
        coaddfile = coadd.fits

        coadd1d read
         filename | obj_id
         Science/spec1d_a.fits | SPAT0100-SLIT0100-DET01
         Science/spec1d_a.fits | SPAT0300-SLIT0300-DET01
         Science/spec1d_a.fits | SPAT0200-SLIT0200-DET01
        coadd1d end
    '''))
    _write(tmp_path / 'Science' / 'spec1d_a.txt', textwrap.dedent('''\
        | name                    |
        | SPAT0101-SLIT0100-DET01 |
        | SPAT0200-SLIT0200-DET01 |
        | SPAT0310-SLIT0300-DET01 |
    '''))
    out = tmp_path / 'merged.coadd1d'
    notes = steps.merge_coadd1d_file(coadd, tmp_path, out)
    text = out.read_text()
    assert 'SPAT0101-SLIT0100-DET01' in text, 'an object 1 pixel away should be corrected'
    assert 'SPAT0200-SLIT0200-DET01' in text, 'a listed object should be kept'
    assert 'SPAT0300-SLIT0300-DET01' in text and len(notes) == 1, (
        'an object more than 2 pixels away should be kept, with a note'
    )


def test_find_files(tmp_path):
    _write(tmp_path / 'a[1]' / 'Science' / 'spec2d_x.fits', 'x')
    directory = tmp_path / 'a[1]'
    assert len(steps.find_files(directory, 'Science/spec2d_*.fits')) == 1, (
        'wildcard characters in the directory should be taken literally'
    )
    assert len(steps.find_files(directory, '**/*')) == 1, '** should match files at any depth'
    assert steps.find_files(directory, 'Science') == [], (
        'a directory should not count as an output file'
    )


def test_read_junit(tmp_path):
    junit = _write(tmp_path / 'r.xml', textwrap.dedent('''\
        <?xml version="1.0" encoding="utf-8"?>
        <testsuites><testsuite name="pytest" errors="1" failures="1" skipped="1" tests="4">
        <testcase classname="m" name="ok"/>
        <testcase classname="m" name="bad"><failure message="x"/></testcase>
        <testcase classname="m" name="err"><error message="x"/></testcase>
        <testcase classname="m" name="skip"><skipped message="x"/></testcase>
        </testsuite></testsuites>
    '''))
    counts = engine.read_junit(junit)
    assert counts == {
        'tests': 4, 'failures': 1, 'errors': 1, 'skipped': 1, 'failed': ['m::bad', 'm::err'],
        'skipped_tests': [['m::skip', 'x']]
    }, 'the counts, the failed ids, and the skipped ids and reasons should be read'
    result = engine.PytestResult(name='x', returncode=1, **counts)
    assert result.num_failed == 2, 'failures and errors should both count'
    assert engine.PytestResult(name='x', returncode=5).num_failed == 1, (
        'a pytest run that collects nothing should count as one failure'
    )


# ---------------------------------------------------------------------------------------
# Timings


def test_timings_compare():
    reference = {
        'a/1': {'duration': 1000., 'disk': 1000000}, 'b/1': {'duration': 100., 'disk': 1000},
        'c/1': {'duration': 10., 'disk': 10}
    }
    updated = {
        'a/1': {'duration': 1500., 'disk': 1100000}, 'b/1': {'duration': 190., 'disk': 1000},
        'd/1': {'duration': 1., 'disk': 1}
    }
    comparison = timings.compare(reference, updated)
    assert comparison.changed == [('a/1', 'duration', 1000., 1500.)], (
        'only changes above both the relative and absolute thresholds should count'
    )
    assert comparison.added == ['d/1'] and comparison.removed == ['c/1'], (
        'added and removed datasets should be reported'
    )
    lines = timings.format_comparison(comparison)
    assert '    a/1 duration: 16.7 min -> 25.0 min (+50%)' in lines, (
        'a change should be described with its size'
    )
    assert timings.compare(reference, reference).is_empty(), (
        'identical timings should have no differences'
    )


def test_timings_update_and_order():
    reference = {'a/1': {'duration': 10., 'disk': 1}, 'b/1': {'duration': 30., 'disk': 1},
                 'gone/1': {'duration': 5., 'disk': 1}}
    updated = timings.update(reference, {'a/1': {'duration': 50., 'disk': 2}},
                             ['a/1', 'b/1', 'new/1'])
    assert updated == {'a/1': {'duration': 50., 'disk': 2}, 'b/1': {'duration': 30., 'disk': 1}}, (
        'measured datasets should replace the reference values, and datasets not listed go'
    )
    assert timings.order(['new/1', 'a/1', 'b/1'], reference) == ['b/1', 'a/1', 'new/1'], (
        'the slowest datasets should come first, and unknown ones last'
    )


def test_timings_command(tmp_path, capsys):
    reference = tmp_path / 'ref.json'
    updated = tmp_path / 'new.json'
    timings.write(reference, {'a/1': {'duration': 1000., 'disk': 1}}, 'reference')
    timings.write(updated, {'a/1': {'duration': 1000., 'disk': 1}}, 'updated')
    assert timings.main([str(updated), '--reference', str(reference)]) == 0, (
        'the comparison should succeed'
    )
    out = capsys.readouterr().out
    assert 'Updating timings.json is not needed' in out, (
        'identical timings should not call for an update'
    )
    assert 'No significant differences' not in out, 'the details need --details'
    assert timings.main([str(updated), '--reference', str(reference), '--details']) == 0, (
        'the comparison with details should succeed'
    )
    assert 'No significant differences' in capsys.readouterr().out, (
        'identical timings should have no per-dataset differences'
    )
    assert timings.main([str(tmp_path / 'missing.json')]) == 1, (
        'a missing timings file should fail'
    )


def test_simulate_wall_time():
    durations = {'a': 10., 'b': 6., 'c': 5., 'd': 4.}
    # Slowest first: a (0-10) | b (0-6), c (6-11) | d (10-14)
    assert timings.simulate_wall_time(['a', 'b', 'c', 'd'], durations, 2) == 14., (
        'each dataset should start on the first worker to become free'
    )
    # Fastest first: d (0-4), b (4-10) | c (0-5), a (5-15)
    assert timings.simulate_wall_time(['d', 'c', 'b', 'a'], durations, 2) == 15., (
        'starting the slowest dataset last should lengthen the run'
    )
    assert timings.simulate_wall_time(['a', 'b'], durations, 4) == 10., (
        'with more workers than datasets, the slowest one sets the wall time'
    )


def _timings(durations):
    return {name: {'duration': d, 'disk': 1} for name, d in durations.items()}


def test_compare_order():
    reference = _timings({'a/1': 100., 'b/1': 60., 'c/1': 50., 'd/1': 40.})

    # Every run time twice as long: no rank changes, nothing to gain
    comparison = timings.compare_order(
        reference, _timings({k: 2 * v['duration'] for k, v in reference.items()}), jobs=2
    )
    assert comparison.tau == 1., 'a common factor changes no ranks'
    assert comparison.top_overlap == 4, 'the same slowest datasets'
    assert comparison.cost == 0. and not comparison.update_recommended(), (
        'a common factor should not call for an update'
    )

    # The fastest dataset became the slowest: the reference order starts it last
    updated = _timings({'a/1': 100., 'b/1': 60., 'c/1': 50., 'd/1': 300.})
    comparison = timings.compare_order(reference, updated, jobs=2)
    # Reference order: a (0-100), d (100-400) | b (0-60), c (60-110)
    assert comparison.wall_reference == 400. and comparison.wall_updated == 300., (
        'the wall times of the two orders'
    )
    assert comparison.update_recommended(), 'a costly order should call for an update'
    lines = timings.format_order_comparison(comparison)
    assert any('Updating timings.json is recommended' in line for line in lines), (
        'the report should recommend the update'
    )

    # A new dataset, slow, without a reference timing, starts last
    updated = _timings({'a/1': 100., 'b/1': 60., 'c/1': 50., 'd/1': 40., 'new/1': 200.})
    comparison = timings.compare_order(reference, updated, jobs=2)
    assert comparison.update_recommended(), (
        'a slow dataset missing from the reference should call for an update'
    )
    assert timings.compare_order(reference, updated, jobs=2, threshold=10.).cost > 0, (
        'the cost is reported whatever the threshold'
    )


def test_authoritative_timings_are_well_formed():
    root = Path(__file__).resolve().parents[3]
    reference = timings.load(root / 'timings.json')
    assert len(reference) > 0, 'the authoritative timings.json should not be empty'
    for name, values in reference.items():
        assert len(name.split('/')) == 2, f'{name} should be an instrument/setup name'
        assert sorted(values) == ['disk', 'duration'], f'{name} should have duration and disk'
        assert values['duration'] >= 0 and values['disk'] >= 0, (
            f'{name} should have non-negative values'
        )


# ---------------------------------------------------------------------------------------
# Cloud stages


def _mirror_raw_data(suite):
    """
    Move the synthetic RAW_DATA into a mirror with a manifest, leaving none locally.
    """
    raw = suite['root'] / 'RAW_DATA'
    mirror_dir = suite['out'].parent / 'mirror'
    shutil.copytree(raw, mirror_dir)
    files = {}
    for path in sorted(p for p in mirror_dir.rglob('*') if p.is_file()):
        data = path.read_bytes()
        files[path.relative_to(mirror_dir).as_posix()] = {
            'size': len(data), 'md5': hashlib.md5(data).hexdigest()
        }
    (mirror_dir / 'manifest.json').write_text(json.dumps({'files': files}))
    return mirror_dir


def test_cloud_run(suite, monkeypatch):
    mirror_dir = _mirror_raw_data(suite)
    shutil.rmtree(suite['root'] / 'RAW_DATA')
    up = suite['out'].parent / 'up'
    status = _run(
        monkeypatch, 'reduce', '--engine', 'new', '-o', suite['out'], '-i', 'inst_a', 'inst_b',
        '-t', 2, '--cloud', '--mirror', mirror_dir, '--upload', up, '--disk-budget', 100
    )
    assert status == 0, 'the cloud run should pass'
    for name in ['inst_a/setup1', 'inst_a/setup2', 'inst_b/setup1']:
        assert (up / name / 'logs' / 'reduce.log').is_file(), f'{name}: its logs are uploaded'
        state = json.loads((up / name / 'test_state.json').read_text())
        assert state['steps']['reduce']['status'] == 'passed', (
            f'{name}: its uploaded test_state.json should record the passed reduction'
        )
        assert not (up / name / 'Science').exists(), f'{name}: products are never uploaded'
        assert not (suite['out'] / name).exists(), f'{name}: its output directory is cleaned up'
    for name in ['pypeit_test_results.txt', 'timings.json', 'pypeit_test.log']:
        assert (up / name).is_file(), f'the run\'s {name} should be uploaded'
    run_info = json.loads((up / 'run.json').read_text())
    assert sorted(run_info['datasets']) == ['inst_a/setup1', 'inst_a/setup2', 'inst_b/setup1'], (
        'the uploaded run.json should list the datasets planned'
    )
    for name in ['inst_a/setup1', 'inst_a/setup2', 'inst_b/setup1']:
        record = json.loads((up / name / 'result.json').read_text())
        assert record['name'] == name and record['errors'] == [], (
            f'{name}: its result.json should be uploaded'
        )
        dataset_versions = json.loads((up / name / 'versions.json').read_text())
        assert dataset_versions['environments'][0]['sources'] == [name], (
            f'{name}: its versions.json should be uploaded'
        )
        assert (up / name / 'environment.json').is_file(), (
            f'{name}: its environment.json should be uploaded'
        )
        assert list(up.joinpath(name).rglob('*.env.json')) == [], (
            f'{name}: PypeIt\'s environment files should be summarized, not uploaded'
        )
    run_versions = json.loads((up / 'versions.json').read_text())
    assert len(run_versions['environments']) == 1 and run_versions['unknown'] == [], (
        'the run\'s versions.json should hold the one environment every dataset used'
    )
    assert len(run_versions['environments'][0]['sources']) == 3, (
        'the run\'s versions.json should name every dataset'
    )
    assert (up / 'environment.json').is_file(), 'the run\'s environment.json is uploaded'
    report = (up / 'pypeit_test_results.txt').read_text()
    assert 'Software environments: 1 (PypeIt 3.1.0, Python 3.13.1, fake)' in report, (
        'the report should describe the software the run used'
    )
    raw = suite['root'] / 'RAW_DATA'
    assert not any(p.is_file() for p in raw.rglob('*')), 'the fetched raw data is cleaned up'
    assert json.loads((suite['out'] / 'fetched.json').read_text()) == {}, (
        'the ledger should be empty once everything is cleaned up'
    )


def test_fetch_keeps_local_raw_data(suite, monkeypatch):
    mirror_dir = _mirror_raw_data(suite)
    raw_file = suite['root'] / 'RAW_DATA' / 'inst_a' / 'setup2' / 'f1.fits.gz'
    other = suite['root'] / 'RAW_DATA' / 'inst_b' / 'setup1' / 'f1.fits.gz'
    other.unlink()
    status = _run(
        monkeypatch, 'reduce', '--engine', 'new', '-o', suite['out'], '-s', 'inst_a/setup2',
        'inst_b/setup1', '--fetch', '--cleanup', '--mirror', mirror_dir
    )
    assert status == 0, 'the run should pass'
    assert raw_file.read_text() == 'raw', 'a local raw file should never be deleted'
    assert not other.exists(), 'the file FETCH downloaded should be deleted by CLEANUP'
    assert other.parent.is_dir(), 'a directory that was already there should be kept'


def test_fetch_mismatch_fails_the_dataset(suite, monkeypatch):
    mirror_dir = _mirror_raw_data(suite)
    raw_file = suite['root'] / 'RAW_DATA' / 'inst_a' / 'setup2' / 'f1.fits.gz'
    raw_file.write_text('a different file')
    report = suite['out'] / 'report.txt'
    status = _run(
        monkeypatch, 'reduce', '--engine', 'new', '-o', suite['out'], '-s', 'inst_a/setup2',
        'inst_b/setup1', '--fetch', '--mirror', mirror_dir, '-r', report
    )
    assert status == 1, 'the dataset whose local raw data differs should fail'
    assert raw_file.read_text() == 'a different file', 'the local file should be left alone'
    assert 'differs from the mirror' in report.read_text(), 'the report should give the reason'
    assert _state(suite, 'inst_b/setup1')['reduce'] == 'passed', 'the other dataset should run'


def test_fetch_without_a_manifest(suite, monkeypatch):
    status = _run(
        monkeypatch, 'reduce', '--engine', 'new', '-o', suite['out'], '-i', 'inst_a',
        '--fetch', '--mirror', suite['out'].parent / 'no_mirror'
    )
    assert status == 1, 'a run whose mirror has no manifest should not start'
    assert _recorded(suite) == [], 'nothing should run'


def test_revision_recorded(suite, monkeypatch):
    revision = {'commit': 'a' * 40, 'modified': False}
    monkeypatch.setattr(results, 'source_revision', lambda directory: revision)
    up = suite['out'].parent / 'up'
    status = _run(
        monkeypatch, 'reduce', '--engine', 'new', '-o', suite['out'], '-s', 'inst_a/setup1',
        '--upload', up
    )
    assert status == 0, 'the run should pass'
    assert json.loads((up / 'run.json').read_text())['pypeit_test'] == revision, (
        'run.json should record the PypeIt-test commit'
    )
    record = json.loads((up / 'inst_a' / 'setup1' / 'result.json').read_text())
    assert record['pypeit_test'] == revision, 'result.json should record the commit'
    report = (up / 'pypeit_test_results.txt').read_text()
    assert f'PypeIt-test: commit {"a" * 40}\n' in report, 'the report should give the commit'
    rebuilt = suite['out'].parent / 'rebuilt.txt'
    assert _run(monkeypatch, 'report', '--from', up, '-r', rebuilt) == 0, (
        'the report should be rebuilt'
    )
    assert f'PypeIt-test: commit {"a" * 40}\n' in rebuilt.read_text(), (
        'the rebuilt report should give the commit'
    )


def test_revision_lines():
    def result(name, revision):
        return engine.DatasetResult(name=name, pypeit_test=revision)

    clean = {'commit': 'aaa', 'modified': False}
    changed = {'commit': 'bbb', 'modified': True}
    assert engine.revision_lines([result('x', clean), result('y', clean)]) == [
        'PypeIt-test: commit aaa'
    ], 'one commit should be one line'
    assert engine.revision_lines([result('x', changed)]) == [
        'PypeIt-test: commit bbb (with uncommitted changes)'
    ], 'uncommitted changes should be stated'
    assert engine.revision_lines([result('x', clean), result('y', changed),
                                  result('z', clean)]) == [
        'PypeIt-test: 2 commits; the datasets ran with different versions:',
        '    commit aaa: 2 dataset(s)',
        '    commit bbb (with uncommitted changes): 1 dataset(s)'
    ], 'different commits should each be listed with their datasets'
    assert engine.revision_lines([result('x', None)], run_revision=clean) == [
        'PypeIt-test: commit aaa'
    ], 'without dataset commits, the run\'s commit should be used'
    assert engine.revision_lines([]) == [
        'PypeIt-test: commit unknown (not a git checkout)'
    ], 'an unknown commit should be stated'


def test_cloud_run_uploads_coverage(suite, monkeypatch):
    mirror_dir = _mirror_raw_data(suite)
    shutil.rmtree(suite['root'] / 'RAW_DATA')
    up = suite['out'].parent / 'up'
    status = _run(
        monkeypatch, 'reduce', '--engine', 'new', '-o', suite['out'], '-s', 'inst_a/setup1',
        '--cloud', '--mirror', mirror_dir, '--upload', up, '--coverage',
        suite['out'] / 'coverage.report'
    )
    assert status == 0, 'the cloud run should pass'
    assert (up / 'coverage.report').is_file(), (
        'the coverage report should be uploaded with the run\'s files'
    )


# ---------------------------------------------------------------------------------------
# Result records, --resume and report --from


def _cloud_run(suite, monkeypatch, *extra, types=('reduce',)):
    """
    Run the three development datasets as a cloud job, uploading to ``<out>/../up``;
    return the exit status and the upload directory.
    """
    up = suite['out'].parent / 'up'
    status = _run(
        monkeypatch, *types, '--engine', 'new', '-o', suite['out'], '-i', 'inst_a', 'inst_b',
        '--cloud', '--mirror', suite['mirror'], '--upload', up, *extra
    )
    return status, up


@pytest.fixture
def cloud_suite(suite):
    """
    The synthetic suite, with its raw data moved into a mirror.
    """
    suite['mirror'] = _mirror_raw_data(suite)
    shutil.rmtree(suite['root'] / 'RAW_DATA')
    return suite


def test_dataset_result_round_trip(suite, monkeypatch):
    assert _run(monkeypatch, 'reduce', '--engine', 'new', '-o', suite['out'], '-s',
                'inst_a/setup1') == 0, 'the reduction should pass'
    record = json.loads((suite['out'] / 'inst_a' / 'setup1' / 'result.json').read_text())
    rebuilt = engine.DatasetResult.from_dict(record)
    assert rebuilt.to_dict() == record, 'a result should survive its record unchanged'
    assert [r.status for r in rebuilt.steps] == ['passed'] * len(rebuilt.steps), (
        'the rebuilt steps should keep their statuses'
    )
    assert rebuilt.unit is None or rebuilt.unit.start is not None, (
        'the pytest times should be rebuilt as datetimes'
    )
    assert engine.DatasetResult.from_dict(record, earlier=True).label == (
        'inst_a/setup1 (from an earlier attempt)'
    ), 'a result from an earlier attempt should say so'


def test_resume(cloud_suite, monkeypatch):
    suite = cloud_suite
    status, up = _cloud_run(suite, monkeypatch)
    assert status == 0, 'the first attempt should pass'
    # As if the pod were lost before the last dataset's upload finished
    (up / 'inst_a' / 'setup2' / 'result.json').unlink()
    kept = (up / 'inst_b' / 'setup1' / 'result.json').read_text()
    suite['record'].unlink()

    status, up = _cloud_run(suite, monkeypatch, '--resume')
    assert status == 0, 'the resumed run should pass'
    commands = [' '.join(c) for c in _recorded(suite)]
    assert len(commands) > 0, 'the unfinished dataset should run'
    assert all('setup1' not in c for c in commands), (
        'the datasets that finished in the first attempt should not run again'
    )
    assert (up / 'inst_a' / 'setup2' / 'result.json').is_file(), (
        'the rerun dataset\'s result should be uploaded'
    )
    assert (up / 'inst_b' / 'setup1' / 'result.json').read_text() == kept, (
        'a finished dataset\'s result should be left as it is'
    )
    report = (up / 'pypeit_test_results.txt').read_text()
    assert 'inst_a/setup1 (from an earlier attempt)' in report, (
        'the report should include the earlier results, marked as such'
    )
    assert 'Results from an earlier attempt: 2 dataset(s)' in report, (
        'the summary should count the earlier results'
    )
    assert 'Resumed:' in report, 'the report should give the start of the resumed attempt'
    assert len(json.loads((up / 'run.json').read_text())['attempts']) == 2, (
        'run.json should record both attempts'
    )

    suite['record'].unlink()
    status, up = _cloud_run(suite, monkeypatch, '--resume')
    assert status == 0 and _recorded(suite) == [], (
        'resuming a finished run should run nothing and pass'
    )


def test_resume_without_an_earlier_attempt(cloud_suite, monkeypatch):
    status, up = _cloud_run(cloud_suite, monkeypatch, '--resume')
    assert status == 0, 'the run should pass'
    for name in ['inst_a/setup1', 'inst_a/setup2', 'inst_b/setup1']:
        assert (up / name / 'result.json').is_file(), f'{name}: every dataset should run'


def test_resume_counts_earlier_failures(cloud_suite, monkeypatch):
    suite = cloud_suite
    # Only inst_a/setup1 runs a step by step
    monkeypatch.setenv('FAKE_FAIL', 'pypeit_reduce_by_step')
    status, up = _cloud_run(suite, monkeypatch)
    assert status > 0, 'the first attempt should fail'
    monkeypatch.delenv('FAKE_FAIL')
    (up / 'inst_b' / 'setup1' / 'result.json').unlink()
    status, up = _cloud_run(suite, monkeypatch, '--resume')
    assert status > 0, 'a failure in an earlier attempt should still count'
    report = (up / 'pypeit_test_results.txt').read_text()
    assert 'FAILED  reduce step-by-step' in report, 'the report should show the earlier failure'


def test_report_from(cloud_suite, monkeypatch, capsys):
    suite = cloud_suite
    datasets = suite['root'] / 'tests' / 'datasets'
    for name in ['inst_a/setup1', 'inst_a/setup2', 'inst_b/setup1']:
        _write(datasets / name / 'vet' / 'conftest.py', VET_CONFTEST)
        _write(datasets / name / 'vet' / 'test_products.py', 'def test_ok():\n    assert True\n')
    status, up = _cloud_run(suite, monkeypatch, types=('reduce', 'vet'))
    assert status == 0, 'the run should pass'
    capsys.readouterr()
    report = suite['out'].parent / 'rebuilt.txt'
    csv = suite['out'].parent / 'rebuilt.csv'
    updated = suite['out'].parent / 'timings.json'
    args = ['report', '--from', up, '-r', report, '--csv', csv, '--timings', updated]
    assert _run(monkeypatch, *args) == 0, 'the report of a passed run should pass'
    text = report.read_text()
    for name in ['inst_a/setup1', 'inst_a/setup2', 'inst_b/setup1']:
        assert f'Dataset: {name}' in text, f'{name}: the rebuilt report should describe it'
    assert 'Failures: 0' in text, 'the rebuilt report should count no failures'
    finished = text.split('Finished: ')[1].split()[0]
    last = max(
        json.loads((up / name / 'result.json').read_text())['vet']['end']
        for name in ['inst_a/setup1', 'inst_a/setup2', 'inst_b/setup1']
    )
    assert finished == last, 'the run should end with its last recorded time, a vet run here'
    assert csv.read_text().startswith('Setup,Test Type'), 'the CSV should be written'
    assert updated.is_file(), 'the updated timings should be written when asked for'

    # As if the pod were lost while inst_a/setup2 ran
    (up / 'inst_a' / 'setup2' / 'result.json').unlink()
    assert _run(monkeypatch, 'report', '--from', up) == 1, (
        'an unfinished dataset should count as a failure'
    )
    out = capsys.readouterr().out
    assert 'Not finished:\n    inst_a/setup2' in out, 'the unfinished dataset should be listed'


def test_report_from_the_output_directory(suite, monkeypatch, capsys):
    assert _run(monkeypatch, 'reduce', '--engine', 'new', '-o', suite['out'], '-s',
                'inst_b/setup1') == 0, 'the reduction should pass'
    capsys.readouterr()
    assert _run(monkeypatch, 'report', '--from', suite['out']) == 0, (
        'a local run\'s report should be rebuilt from its output directory'
    )
    assert 'Steps: 1 planned, 1 passed' in capsys.readouterr().out, (
        'the rebuilt summary should count the run\'s steps'
    )


def test_report_from_nothing(tmp_path, monkeypatch, capsys, fake_test_root):
    assert _run(monkeypatch, 'report', '--from', tmp_path / 'empty') == 1, (
        'a location without records should fail'
    )
    assert 'No result records found' in capsys.readouterr().err, 'the error should say why'


def test_cleanup_removes_leftovers(suite, monkeypatch):
    raw = suite['root'] / 'RAW_DATA'
    ledger = cloud.Ledger(suite['out'] / 'fetched.json')
    ledger.add('inst_b/setup1', files=['inst_b/setup1/f1.fits.gz'])
    status = _run(
        monkeypatch, 'reduce', '--engine', 'new', '-o', suite['out'], '-s', 'inst_a/setup2',
        '--cleanup'
    )
    assert status == 0, 'the run should pass'
    assert not (raw / 'inst_b' / 'setup1' / 'f1.fits.gz').exists(), (
        'a file an earlier run fetched, and this run doesn\'t read, should be deleted'
    )
    assert (raw / 'inst_a' / 'setup2' / 'f1.fits.gz').is_file(), (
        'raw data that was never fetched should be kept'
    )


# ---------------------------------------------------------------------------------------
# Software environments


def test_different_environments(suite, monkeypatch, capsys):
    monkeypatch.setenv('FAKE_NUMPY_FOR', 'inst_b')
    monkeypatch.setenv('FAKE_NUMPY', '2.5.0')
    report = suite['out'] / 'report.txt'
    status = _run(
        monkeypatch, 'reduce', '--engine', 'new', '-o', suite['out'], '-i', 'inst_a', 'inst_b',
        '-r', report
    )
    assert status == 0, 'different software is reported, not counted as a failure'
    text = report.read_text()
    assert 'WARNING: Software environments: 2' in text, (
        'the report should warn that the datasets ran with different software'
    )
    assert 'numpy: 2.4.1 (inst_a/setup1, inst_a/setup2); 2.5.0 (inst_b/setup1)' in text, (
        'the report should name the package that differs, and where'
    )
    dataset = json.loads((suite['out'] / 'inst_b' / 'setup1' / 'versions.json').read_text())
    assert dataset['environments'][0]['dependencies']['dependencies']['numpy'] == '2.5.0', (
        'each dataset\'s versions.json should hold its own environment'
    )
    record = json.loads((suite['out'] / 'inst_b' / 'setup1' / 'result.json').read_text())
    assert record['versions'] == dataset, 'the result record should keep the summary'

    capsys.readouterr()
    assert _run(monkeypatch, 'report', '--from', suite['out']) == 0, (
        'the rebuilt report should pass'
    )
    assert 'WARNING: Software environments: 2' in capsys.readouterr().out, (
        'the rebuilt report should give the same warning'
    )
    assert _run(monkeypatch, 'versions', suite['out']) == 2, (
        'pypeit_test versions should find the two environments in the output directory'
    )
