"""
Tests of the registry converter and the equivalence check (``pypeit_test.convert``),
on a small synthetic registry in a fake checkout.
"""
import subprocess
from types import SimpleNamespace

import pytest

from pypeit_test import config
from pypeit_test import convert
from pypeit_test import paths
from pypeit_test import pypeit_tests
from pypeit_test import registry


def _registry():
    """
    A synthetic registry with three datasets, covering pypeit_setup, a standards
    reduction, a shared raw directory, an input file named in the registry, and QL
    options with a placeholder and a flag.
    """
    all_setups = {
        'shane_kast_blue': ['600_A'], 'keck_deimos': ['830G_B'], 'p200_ngps_u': ['1.5_2x3']
    }
    ql = {'files': ['b1.fits'], 'test_name': 'cooked', '--setup_calib_dir': 'USE_CALIB_DIR',
          '--flag': None}
    all_tests = [
        {'factory': pypeit_tests.PypeItSetupTest, 'setups': {'p200_ngps_u': {'1.5_2x3': [{}]}}},
        {'factory': pypeit_tests.PypeItReduceTest,
         'setups': {i: {s: [{}] for s in ss} for i, ss in all_setups.items()}},
        {'factory': pypeit_tests.PypeItReduceTest,
         'setups': {'keck_deimos': {'830G_B': [{'std': True}]}}},
        {'factory': pypeit_tests.PypeItSensFuncTest,
         'setups': {'shane_kast_blue': {'600_A': [{'std_file': 'spec1d_*std*.fits',
                                                   'sens_file': 'kast.sens'}]}}},
        {'factory': pypeit_tests.PypeItFluxTest, 'setups': {'shane_kast_blue': {'600_A': [{}]}}},
        {'factory': pypeit_tests.PypeItQuickLookTest,
         'setups': {'shane_kast_blue': {'600_A': [ql]}}},
    ]
    return SimpleNamespace(
        all_setups=all_setups, all_tests=all_tests,
        raw_dir_name=lambda i: 'p200_ngps' if i.startswith('p200_ngps') else i,
        dataset_dependencies=lambda i, s: [], data_only_setups=lambda: {}
    )


def _git(root, *args):
    return subprocess.run(
        ['git', '-C', str(root), *args], capture_output=True, text=True, check=True
    ).stdout


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    """
    A fake PypeIt-test checkout, under git, with input files in the Phase 2 layout and
    one in the dev suite's old directory; PYPEIT_TST points to it.
    """
    root = tmp_path / 'checkout'
    files = {
        'tests/input_files/pypeit/shane_kast_blue_600_a.pypeit': 'kast',
        'tests/input_files/pypeit/keck_deimos_830g_b.pypeit': 'deimos',
        'pypeit_files/keck_deimos_830g_b_std.pypeit': 'deimos std, new from the dev suite',
        'tests/input_files/pypeit/p200_ngps_u_1.5_2x3.pypeit': 'unused, named for a dataset',
        'tests/input_files/pypeit/wht_isis_blue_x.pypeit': 'no registered dataset',
        'tests/input_files/sensfunc/kast.sens': 'sens',
        'tests/input_files/flux/shane_kast_blue_600_a.flux': 'flux',
    }
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    _git(root, 'init', '-q')
    _git(root, 'config', 'user.name', 'Test')
    _git(root, 'config', 'user.email', 'test@example.com')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', 'seed')
    monkeypatch.setenv('PYPEIT_TST', str(root))
    return root


def test_conversion(checkout):
    reg = _registry()
    report = convert.convert(registry=reg)

    kast = paths.dataset_dir('shane_kast_blue', '600_A')
    assert (kast / 'dataset.toml').read_text() == (
        convert.generated_marker() + '\n\n'
        'instrument = "shane_kast_blue"\nsetup = "600_A"\ndevelopment_test = true\n\n'
        '[[reduce]]\npypeit_file = "shane_kast_blue_600_a.pypeit"\n\n'
        '[[sensfunc]]\nstd_file = "Science/spec1d_*std*.fits"\nsens_file = "kast.sens"\n\n'
        '[[flux]]\nfile = "shane_kast_blue_600_a.flux"\n\n'
        '[[ql]]\nname = "cooked"\nfiles = ["b1.fits"]\n'
        'options = { "--setup_calib_dir" = "{calib_dir}", "--flag" = true }\n'
    ), 'The generated dataset.toml should express the registry entries exactly'

    ngps = config.load_dataset(paths.dataset_dir('p200_ngps_u', '1.5_2x3') / 'dataset.toml')
    assert ngps.raw == 'p200_ngps/1.5_2x3', 'The shared raw directory should be kept'
    assert [s.kind for s in ngps.steps] == ['pypeit_setup', 'reduce'], \
        'A pypeit_setup dataset reduces the generated file'
    assert ngps.steps[1].pypeit_file is None, 'It should name no pypeit_file'
    deimos = config.load_dataset(paths.dataset_dir('keck_deimos', '830G_B') / 'dataset.toml')
    assert [(s.std, s.pypeit_file) for s in deimos.steps] == [
        (False, 'keck_deimos_830g_b.pypeit'), (True, 'keck_deimos_830g_b_std.pypeit')
    ], 'The standards reduction should follow the default one, with its own file'

    assert len(report.moved) == 6, f'Six input files should move: {report.moved}'
    ngps_file = paths.dataset_dir('p200_ngps_u', '1.5_2x3') / 'p200_ngps_u_1.5_2x3.pypeit'
    assert ngps_file.is_file(), \
        'An unused file named for a registered dataset should move into it'
    std_file = paths.dataset_dir('keck_deimos', '830G_B') / 'keck_deimos_830g_b_std.pypeit'
    assert std_file.is_file(), \
        'A file in the dev suite\'s old directory should move into its dataset'
    assert (checkout / 'tests/input_files/pypeit/wht_isis_blue_x.pypeit').is_file(), \
        'A file for no registered dataset should stay where it is'
    assert not (checkout / 'pypeit_files').exists(), 'An emptied old directory is removed'
    assert not (checkout / 'tests/input_files/sensfunc').exists(), \
        'An emptied input directory is removed'
    renames = [line for line in _git(checkout, 'status', '--porcelain').splitlines()
               if line.startswith('R')]
    assert len(renames) == 6, f'Each move should be a git rename, so history follows: {renames}'
    assert report.missing == [] and report.conflicts == [] and report.stale == [], \
        f'Nothing should be missing, conflicting or stale: {report}'

    assert convert.check_equivalence(registry=reg) == [], \
        'The generated files should agree with the registry'


def test_conversion_without_git(checkout):
    subprocess.run(['rm', '-rf', str(checkout / '.git')], check=True)
    report = convert.convert(registry=_registry())
    assert len(report.moved) == 6, 'Files should also move outside a git checkout'


def test_conversion_is_idempotent(checkout):
    reg = _registry()
    convert.convert(registry=reg)
    report = convert.convert(registry=reg)
    assert report.moved == [] and report.written == [], \
        f'A second run should change nothing: {report}'


def test_registry_change_is_detected_and_reconverted(checkout):
    reg = _registry()
    convert.convert(registry=reg)
    # Add flux_setup where the real registry has it: after sensfunc, before flux.
    reg.all_tests.insert(4, {'factory': pypeit_tests.PypeItFluxSetupTest,
                             'setups': {'shane_kast_blue': {'600_A': [{}]}}})

    differences = convert.check_equivalence(registry=reg)
    assert len(differences) == 1 and 'shane_kast_blue/600_A: steps differ' in differences[0], \
        f'An unconverted registry change should be reported: {differences}'
    convert.convert(registry=reg)
    assert convert.check_equivalence(registry=reg) == [], 'Converting again should fix it'


def test_registry_dataset_must_be_a_development_test(checkout):
    reg = _registry()
    convert.convert(registry=reg)
    toml_file = paths.dataset_dir('shane_kast_blue', '600_A') / 'dataset.toml'
    toml_file.write_text(toml_file.read_text().replace('development_test = true\n', ''))
    differences = convert.check_equivalence(registry=reg)
    assert differences == ['shane_kast_blue/600_A: development_test is not true, but the '
                           'registry runs it'], (
        f'A registry dataset left out of the development tests should be reported: {differences}'
    )


def test_registry_order_that_kinds_cannot_express(checkout):
    reg = _registry()
    # flux_setup after QL: the old runner would run it last, but its kind runs before flux.
    reg.all_tests.append({'factory': pypeit_tests.PypeItFluxSetupTest,
                          'setups': {'shane_kast_blue': {'600_A': [{}]}}})
    convert.convert(registry=reg)
    differences = convert.check_equivalence(registry=reg)
    assert len(differences) == 1 and 'in a different order' in differences[0], \
        f'A registry order the kind order cannot express should be named as such: {differences}'


def test_hand_written_and_stale_files(checkout):
    reg = _registry()
    kast = paths.dataset_dir('shane_kast_blue', '600_A')
    kast.mkdir(parents=True)
    (kast / 'dataset.toml').write_text('instrument = "shane_kast_blue"\nsetup = "600_A"\n')
    stale = paths.dataset_dir('shane_kast_red', 'gone')
    stale.mkdir(parents=True)
    (stale / 'dataset.toml').write_text(
        convert.generated_marker() + '\ninstrument = "shane_kast_red"\nsetup = "gone"\n'
    )

    report = convert.convert(registry=reg)

    assert report.hand_written == [kast / 'dataset.toml'], \
        'A hand-written dataset.toml should be left alone'
    assert report.stale == [stale / 'dataset.toml'], \
        'A generated file whose dataset left the registry should be reported'
    differences = convert.check_equivalence(registry=reg)
    assert any('shane_kast_blue/600_A: steps differ' in d for d in differences), \
        f'A hand-written file that disagrees with the registry should be reported: {differences}'
    assert any('shane_kast_red/gone: generated, but no longer' in d for d in differences), \
        'The stale file should also fail the check'


def test_missing_input_file(checkout):
    (checkout / 'tests/input_files/flux/shane_kast_blue_600_a.flux').unlink()
    report = convert.convert(registry=_registry())
    assert report.missing == ['shane_kast_blue/600_A: shane_kast_blue_600_a.flux'], \
        'An input file found nowhere should be reported'


def test_unconvertible_entries():
    reg = _registry()
    reg.all_tests.append({'factory': pypeit_tests.PypeItReduceTest,
                          'setups': {'keck_deimos': {'830G_B': [{'colour': 'red'}]}}})
    with pytest.raises(convert.ConversionError, match='keck_deimos/830G_B.*colour'):
        convert.registry_datasets(reg)

    reg = _registry()
    reg.all_tests.append({'factory': SimpleNamespace, 'setups': {'keck_deimos': {'830G_B': [{}]}}})
    with pytest.raises(convert.ConversionError, match='No step kind for test class'):
        convert.registry_datasets(reg)


def test_entries_for_unknown_setups_are_ignored():
    reg = _registry()
    reg.all_tests.append({'factory': pypeit_tests.PypeItFluxTest,
                          'setups': {'keck_deimos': {'830G_TYPO': [{}]}}})
    datasets, ignored = convert.registry_datasets(reg)
    assert ('keck_deimos', '830G_TYPO') not in datasets, 'The old runner never runs it'
    assert ignored == ['PypeItFluxTest: keck_deimos/830G_TYPO'], 'It should be reported'


def test_main(checkout, monkeypatch, capsys):
    monkeypatch.setattr(convert, 'default_registry', _registry())
    assert convert.main(['--check']) == 1, 'Before conversion, the check should fail'
    assert convert.main([]) == 0, 'Conversion should succeed and agree with the registry'
    assert 'agrees with the registry' in capsys.readouterr().out, 'It should say so'
    assert convert.main(['--check']) == 0, 'Afterward, the check should pass'


def test_real_registry_converts():
    # Data-free: every entry of the real registry maps to a step.
    datasets, ignored = convert.registry_datasets()
    n_setups = sum(len(setups) for setups in registry.all_setups.values())
    n_data_only = sum(len(setups) for setups in registry.data_only_setups().values())
    assert len(datasets) == n_setups + n_data_only, (
        'Every setup in all_setups, and every data-only setup, should become a dataset'
    )
    assert ignored == [], f'Every registry entry should be for a setup in all_setups: {ignored}'


def test_data_only_setups(checkout):
    reg = _registry()
    reg.data_only_setups = lambda: {'keck_deimos': ['830G_L'], 'p200_ngps_u': ['raw_only']}
    datasets, _ = convert.registry_datasets(reg)
    assert datasets[('keck_deimos', '830G_L')] == ('keck_deimos/830G_L', []), (
        'A data-only setup should become a dataset with no steps'
    )
    assert datasets[('p200_ngps_u', 'raw_only')] == ('p200_ngps/raw_only', []), (
        'A data-only setup should use the instrument\'s raw-data directory'
    )
    convert.convert(registry=reg)
    toml_file = paths.dataset_dir('keck_deimos', '830G_L') / 'dataset.toml'
    dataset = config.load_dataset(toml_file)
    assert dataset.steps == [] and dataset.development_test, (
        'The data-only dataset.toml should have no steps and be a development test'
    )
    assert convert.check_equivalence(registry=reg) == [], 'The files should agree'

    reg.data_only_setups = lambda: {'keck_deimos': ['830G_B']}
    with pytest.raises(convert.ConversionError, match='both a data-only setup'):
        convert.registry_datasets(reg)


def test_registry_dependencies(checkout):
    reg = _registry()
    reg.dataset_dependencies = (
        lambda i, s: ['keck_deimos/830G_B'] if (i, s) == ('shane_kast_blue', '600_A') else []
    )
    convert.convert(registry=reg)
    kast = config.load_dataset(paths.dataset_dir('shane_kast_blue', '600_A') / 'dataset.toml')
    assert kast.depends_on == ['keck_deimos/830G_B'], 'depends_on should be written'
    assert convert.check_equivalence(registry=reg) == [], 'The files should agree'

    reg.dataset_dependencies = lambda i, s: []
    differences = convert.check_equivalence(registry=reg)
    assert differences == [
        "shane_kast_blue/600_A: depends_on is ['keck_deimos/830G_B'], the registry gives []"
    ], f'A changed dependency should be reported: {differences}'
