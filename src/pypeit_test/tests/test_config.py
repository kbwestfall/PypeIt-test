"""
Tests of the dataset configuration (``pypeit_test.config``), on synthetic datasets.
"""
import dataclasses
import re
import tomllib

import pytest

from pypeit_test import config
from pypeit_test import paths
from pypeit_test import runner


def _flux_file_text():
    """
    The text of a minimal ``.flux`` file that PypeIt can read.
    """
    return (
        '[fluxcalib]\n  extinct_correct = False\n\n'
        'flux read\n filename | sensfile\n spec1d_a.fits | sens_a.fits\nflux end\n'
    )


def _make_dataset(root, toml_text, instrument='shane_kast_blue', setup='600_4310_d55',
                  files=None):
    """
    Write a dataset directory with a ``dataset.toml`` and input files.

    ``files`` maps file names to their text.  Returns the path to the
    ``dataset.toml``.
    """
    directory = root / instrument / setup
    directory.mkdir(parents=True)
    for name, text in ({} if files is None else files).items():
        (directory / name).write_text(text)
    toml_file = directory / 'dataset.toml'
    toml_file.write_text(toml_text)
    return toml_file


def _header(instrument='shane_kast_blue', setup='600_4310_d55'):
    return f'instrument = "{instrument}"\nsetup = "{setup}"\n'


def _errors(toml_file):
    """
    Load a dataset that should be invalid, and return its error messages.
    """
    with pytest.raises(config.ConfigError) as excinfo:
        config.load_dataset(toml_file)
    return excinfo.value.errors


def _assert_error(errors, *fragments):
    """
    Assert that one error message contains all the fragments.
    """
    assert any(all(f in e for f in fragments) for e in errors), \
        f'Expected an error mentioning {fragments}; got: {errors}'


def test_valid_dataset_loads_with_steps_in_kind_order(tmp_path):
    # Tables are written out of order; the steps must come back in the fixed kind order,
    # and steps of one kind in file order.
    text = _header() + '''
[[ql]]
name = "one"
files = ["b1.fits"]
options = { "--setup_calib_dir" = "{calib_dir}", "--boxcar_radius" = 2.0 }

[[flux]]
file = "kast.flux"

[[reduce]]
pypeit_file = "kast.pypeit"

[[reduce]]
pypeit_file = "kast.pypeit"
ignore_calibs = true

[[ql]]
name = "two"
files = ["b2.fits"]
'''
    toml_file = _make_dataset(
        tmp_path, text, files={'kast.pypeit': 'x', 'kast.flux': _flux_file_text()}
    )
    dataset = config.load_dataset(toml_file)

    assert dataset.name == 'shane_kast_blue/600_4310_d55', 'The name is <instrument>/<setup>'
    assert dataset.raw == 'shane_kast_blue/600_4310_d55', 'raw defaults to <instrument>/<setup>'
    assert [s.kind for s in dataset.steps] == ['reduce', 'reduce', 'flux', 'ql', 'ql'], \
        'Steps should be ordered by kind, then by their order in the file'
    assert [s.ignore_calibs for s in dataset.steps[:2]] == [False, True], \
        'Steps of one kind should keep their order in the file'
    assert [s.name for s in dataset.steps[3:]] == ['one', 'two'], 'QL runs keep file order'
    assert list(dataset.steps[3].options) == ['--setup_calib_dir', '--boxcar_radius'], \
        'Options should keep their order, which is the command-line order'
    assert dataset.input_files() == [
        (toml_file.parent / 'kast.pypeit', config.inputfiles.PypeItFile),
        (toml_file.parent / 'kast.flux', config.inputfiles.FluxFile)
    ], 'input_files should list each named file with its parser, in step order'


def test_raw_override_and_data_only(tmp_path):
    text = _header('p200_ngps_u', '1.5_2x3') + 'raw = "p200_ngps/1.5_2x3"\n'
    dataset = config.load_dataset(_make_dataset(tmp_path, text, 'p200_ngps_u', '1.5_2x3'))
    assert dataset.raw == 'p200_ngps/1.5_2x3', 'raw should be taken from the file'
    assert dataset.steps == [], 'A dataset with no steps is data-only, and valid'


def test_pypeit_setup_reduction_needs_no_pypeit_file(tmp_path):
    text = _header() + '[[pypeit_setup]]\n\n[[reduce]]\n'
    dataset = config.load_dataset(_make_dataset(tmp_path, text))
    assert [s.kind for s in dataset.steps] == ['pypeit_setup', 'reduce'], \
        'A reduction that uses the pypeit_setup file needs no pypeit_file'


def test_duplicate_key_is_rejected(tmp_path):
    text = _header() + '[[reduce]]\npypeit_file = "a.pypeit"\npypeit_file = "b.pypeit"\n'
    _assert_error(_errors(_make_dataset(tmp_path, text)), 'not valid TOML')


@pytest.mark.parametrize('body, fragments', [
    ('colour = "red"\n', ('unknown key or step kind "colour"',)),
    ('[[reduse]]\n', ('unknown key or step kind "reduse"',)),
    ('[[reduce]]\npypeit_file = "a.pypeit"\nncpu = 2\n', ('[[reduce]] #1', 'unknown key "ncpu"')),
    ('[[reduce]]\npypeit_file = "a.pypeit"\n[[sensfunc]]\n',
     ('[[sensfunc]] #1', 'missing required key "std_file"')),
    ('[[reduce]]\npypeit_file = "a.pypeit"\nstd = "yes"\n', ('"std" must be bool', 'not str')),
    ('[[reduce]]\npypeit_file = "a.pypeit"\n[[ncpu]]\nncpu = 2.5\n', ('"ncpu" must be int',)),
    ('[[reduce]]\npypeit_file = "a.pypeit"\n'
     '[[step_by_step]]\nfiles = ["a.fits"]\ndetectors = [1]\n',
     ('"detectors" must be list[str]',)),
    ('[reduce]\npypeit_file = "a.pypeit"\n', ('must be an array of tables', '[[reduce]]')),
    ('tags = "echelle"\n', ('"tags" must be list[str]',)),
    ('raw = "../elsewhere"\n', ('"raw" must be a path relative to RAW_DATA',)),
])
def test_structure_errors(tmp_path, body, fragments):
    toml_file = _make_dataset(tmp_path, _header() + body, files={'a.pypeit': 'x'})
    _assert_error(_errors(toml_file), *fragments)


def test_missing_instrument_and_directory_mismatch(tmp_path):
    _assert_error(_errors(_make_dataset(tmp_path, 'setup = "600_4310_d55"\n')),
                  'missing required key "instrument"')
    toml_file = _make_dataset(tmp_path / 'other', _header('shane_kast_red'))
    _assert_error(_errors(toml_file), 'must match the directory')


@pytest.mark.parametrize('body, fragments', [
    ('[[reduce]]\npypeit_file = "missing.pypeit"\n', ('"missing.pypeit" does not exist',)),
    ('[[reduce]]\npypeit_file = "sub/a.pypeit"\n', ('"sub/a.pypeit" must be a file name',)),
    ('[[reduce]]\n', ('missing "pypeit_file"', 'no [[pypeit_setup]]')),
    ('[[pypeit_setup]]\n[[reduce]]\npypeit_file = "a.pypeit"\n',
     ('"pypeit_file" is not allowed',)),
    ('[[pypeit_setup]]\n[[reduce]]\n[[reduce]]\nstd = true\n',
     ('[[reduce]] #2', 'standards reduction (std = true) needs "pypeit_file"')),
    ('[[pypeit_setup]]\n[[pypeit_setup]]\n[[reduce]]\n', ('at most one [[pypeit_setup]]',)),
    ('[[flux]]\nfile = "a.pypeit"\n', ('data-only', 'flux')),
    ('[[reduce]]\npypeit_file = "a.pypeit"\n[[ncpu]]\nncpu = 1\n', ('at least 2',)),
    ('[[reduce]]\npypeit_file = "a.pypeit"\n[[ql]]\nfiles = []\n', ('"files" is empty',)),
    ('[[reduce]]\npypeit_file = "a.pypeit"\n[[ql]]\nfiles = ["a"]\noptions = {"--x" = "{oops}"}\n',
     ('unknown placeholder {oops}',)),
    ('[[reduce]]\npypeit_file = "a.pypeit"\n[[ql]]\nfiles = ["a"]\noptions = {"--x" = false}\n',
     ('is false',)),
    ('[[reduce]]\npypeit_file = "a.pypeit"\n[[ql]]\nfiles = ["a"]\noptions = {"x" = 1}\n',
     ('must start with "-"',)),
    ('[[reduce]]\npypeit_file = "a.pypeit"\n[[ql]]\nfiles = ["a"]\n[[ql]]\nfiles = ["b"]\n',
     ('more than one [[ql]] has no "name"',)),
    ('[[reduce]]\npypeit_file = "a.pypeit"\n[[collate1d]]\nfiles = ["a"]\n'
     'options = {"--x" = "{calib_dir}"}\n',
     ('unknown placeholder {calib_dir}', 'allowed: none')),
    ('[[reduce]]\npypeit_file = "a.pypeit"\n[[datacube_setup]]\ntarget = "a"\n'
     '[[datacube_coadd]]\ntarget = "b"\n', ('target "b" has no [[datacube_setup]]',)),
    ('[[reduce]]\npypeit_file = "a.pypeit"\nafter = ["flux"]\n',
     ('"after" names "flux"',)),
])
def test_rule_errors(tmp_path, body, fragments):
    toml_file = _make_dataset(tmp_path, _header() + body, files={'a.pypeit': 'x'})
    _assert_error(_errors(toml_file), *fragments)


def test_all_errors_in_a_file_are_reported(tmp_path):
    text = _header() + '[[reduce]]\npypeit_file = "a.pypeit"\nbogus = 1\n[[flux]]\nfile = 3\n'
    errors = _errors(_make_dataset(tmp_path, text, files={'a.pypeit': 'x'}))
    assert len(errors) == 2, f'Both problems should be reported, not just the first: {errors}'


def test_load_datasets_sorts_and_ignores_directories_without_toml(tmp_path):
    root = tmp_path / 'datasets'
    _make_dataset(root, _header('shane_kast_red', 'b'), 'shane_kast_red', 'b')
    _make_dataset(root, _header('shane_kast_blue', 'a'), 'shane_kast_blue', 'a')
    (root / 'shane_kast_red' / 'no_toml').mkdir()
    _make_dataset(root, 'instrument = 1\n', 'keck_deimos', 'broken')

    datasets, errors = config.load_datasets(root)

    assert [d.name for d in datasets] == ['shane_kast_blue/a', 'shane_kast_red/b'], (
        'Valid datasets should load, sorted by name'
    )
    assert not any('no_toml' in e for e in errors), (
        'A directory without a dataset.toml should not be an error'
    )
    _assert_error(errors, 'broken', '"instrument" must be str')
    ignored = config.directories_without_config(root)
    assert ignored == [root / 'shane_kast_red' / 'no_toml'], (
        'The directory without a dataset.toml should be listed as ignored'
    )


def test_development_test_flag(tmp_path):
    dataset = config.load_dataset(_make_dataset(tmp_path / 'off', _header()))
    assert dataset.development_test is False, 'development_test should default to false'
    dataset = config.load_dataset(
        _make_dataset(tmp_path / 'on', _header() + 'development_test = true\n')
    )
    assert dataset.development_test is True, 'development_test = true should be read'
    with pytest.raises(config.ConfigError, match='"development_test" must be bool'):
        config.load_dataset(
            _make_dataset(tmp_path / 'bad', _header() + 'development_test = "yes"\n')
        )


def test_validate_parses_input_files(tmp_path):
    text = _header() + '[[reduce]]\npypeit_file = "a.pypeit"\n[[flux]]\nfile = "a.flux"\n'
    good = config.load_dataset(_make_dataset(
        tmp_path / 'good', text, files={'a.pypeit': 'x', 'a.flux': _flux_file_text()}
    ))
    good.steps = good.steps[1:]   # only the flux file; the .pypeit text is not a real file
    assert config.validate([good]) == ([], []), 'A readable .flux file should pass'

    bad = config.load_dataset(_make_dataset(
        tmp_path / 'bad', text, files={'a.pypeit': 'x', 'a.flux': 'nonsense\n'}
    ))
    bad.steps = bad.steps[1:]
    errors, _ = config.validate([bad])
    _assert_error(errors, 'a.flux', 'PypeIt could not read it')


class _WarningParser:
    """
    Stands in for a PypeIt input-file class whose reader logs a warning.
    """

    @staticmethod
    def from_file(path):
        config.log.warning('old format')


def test_validate_collects_warnings(tmp_path, monkeypatch, capsys):
    root = tmp_path / 'datasets'
    toml_file = _make_dataset(root, _header())
    dataset = config.load_dataset(toml_file)
    input_file = toml_file.parent / 'a.flux'
    monkeypatch.setattr(dataset, 'input_files', lambda: [(input_file, _WarningParser)])
    n_handlers = len(config.log.handlers)

    errors, warnings = config.validate([dataset])

    assert errors == [], 'A warning is not an error'
    assert warnings == [f'{input_file}: old format'], 'The warning should be kept, with its file'
    assert len(config.log.handlers) == n_handlers, 'The collecting handler should be removed'
    assert 'old format' not in capsys.readouterr().err, 'The warning should not be printed'

    monkeypatch.setattr(paths, 'datasets_dir', lambda: root)
    monkeypatch.setattr(config, 'validate', lambda datasets: ([], ['f.pypeit: old format']))
    assert runner.run_validation() == 0, 'Warnings should not fail validation'
    out = capsys.readouterr().out
    assert '1 warning(s)' in out and 'use -v' in out, 'Warnings should be counted'
    runner.run_validation(verbose=True)
    assert 'WARNING: f.pypeit: old format' in capsys.readouterr().out, \
        'With verbose, each warning should be listed'


def test_run_validation(tmp_path, monkeypatch, capsys):
    root = tmp_path / 'datasets'
    monkeypatch.setattr(paths, 'datasets_dir', lambda: root)
    root.mkdir()
    assert runner.run_validation() == 1, 'No datasets at all should fail validation'

    _make_dataset(root, _header())
    (root / 'shane_kast_blue' / 'no_toml').mkdir()
    assert runner.run_validation() == 0, 'A valid (data-only) dataset should pass'
    out = capsys.readouterr().out
    assert '1 dataset(s)' in out, 'The summary should count the datasets'
    assert '1 dataset(s) are not in the development tests' in out, (
        'Datasets outside the development tests should be counted'
    )
    assert 'Ignored 1 directory(ies) with no dataset.toml' in out, (
        'Directories without a dataset.toml should be listed, without failing'
    )

    _make_dataset(root, _header('shane_kast_red', 'x') + 'bogus = 1\n', 'shane_kast_red', 'x')
    assert runner.run_validation() == 1, 'An invalid dataset should fail validation'
    assert 'unknown key or step kind "bogus"' in capsys.readouterr().out, \
        'Each problem should be printed'


def test_template_covers_the_schema():
    # The template shows every step kind and key, commented out.  Uncommenting the lines
    # that start a table or set a key must give TOML whose kinds and keys are exactly the
    # schema's, so the template can't drift from config.py.
    template = paths.tests_dir() / 'templates' / 'dataset.toml'
    lines = template.read_text().splitlines()
    example = re.compile(r'^# (\[\[[a-z0-9_]+\]\]|[a-z_]+ = )')
    text = '\n'.join(line[2:] if example.match(line) else line for line in lines)
    data = tomllib.loads(text)

    classes = config.step_classes()
    top_level = {'instrument', 'setup', 'raw', 'tags', 'development_test', 'depends_on'}
    assert set(data) - top_level == set(classes), \
        'The template should show every step kind, and no others'
    assert top_level <= set(data), 'The template should show every top-level key'
    for kind, cls in classes.items():
        shown = set().union(*(set(table) for table in data[kind]))
        expected = {f.name for f in dataclasses.fields(cls)} - {'after'}
        assert shown == expected, \
            f'The template should show exactly the keys of [[{kind}]]: {sorted(expected)}'
    assert 'after = [' in template.read_text(), 'The template should describe "after"'


def _dependent(root, instrument, setup, depends_on):
    """
    Write a dataset with a reduction that depends on the given datasets.
    """
    names = ', '.join(f'"{n}"' for n in depends_on)
    text = (
        _header(instrument, setup) + f'depends_on = [{names}]\n'
        '[[reduce]]\npypeit_file = "a.pypeit"\n'
    )
    return _make_dataset(root, text, instrument, setup, files={'a.pypeit': 'x'})


def test_depends_on(tmp_path):
    root = tmp_path / 'datasets'
    _dependent(root, 'shane_kast_blue', 'a', ['shane_kast_red/b'])
    _dependent(root, 'shane_kast_red', 'b', [])
    datasets, errors = config.load_datasets(root)
    assert errors == [], f'Valid dependencies should load without errors: {errors}'
    assert datasets[0].depends_on == ['shane_kast_red/b'], 'depends_on should be read'
    assert datasets[1].depends_on == [], 'depends_on should default to empty'


@pytest.mark.parametrize('depends_on, fragments', [
    (['shane_kast_red'], ('"shane_kast_red" must be <instrument>/<setup>',)),
    (['shane_kast_blue/a'], ("can't depend on itself",)),
    (['shane_kast_red/b', 'shane_kast_red/b'], ('more than once',)),
])
def test_depends_on_errors(tmp_path, depends_on, fragments):
    toml_file = _dependent(tmp_path, 'shane_kast_blue', 'a', depends_on)
    _assert_error(_errors(toml_file), *fragments)


def test_depends_on_needs_a_reduction(tmp_path):
    toml_file = _make_dataset(tmp_path, _header() + 'depends_on = ["shane_kast_red/b"]\n')
    _assert_error(_errors(toml_file), 'depends_on needs a [[reduce]]')


def test_dependency_problems(tmp_path):
    root = tmp_path / 'datasets'
    _dependent(root, 'shane_kast_blue', 'a', ['shane_kast_red/b', 'keck_deimos/missing'])
    _dependent(root, 'shane_kast_red', 'b', ['shane_kast_red/c'])
    _dependent(root, 'shane_kast_red', 'c', ['shane_kast_red/b'])
    _, errors = config.load_datasets(root)
    _assert_error(errors, 'shane_kast_blue/a', 'unknown dataset(s) keck_deimos/missing')
    cycles = [e for e in errors if 'cycle' in e]
    assert cycles == [
        'depends_on forms a cycle: shane_kast_red/b -> shane_kast_red/c -> shane_kast_red/b'
    ], f'The cycle should be reported once: {cycles}'

