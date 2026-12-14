"""
Tests of :mod:`pypeit_test.helpers.setups`, with ``pypeit_setup`` replaced by a stub.
"""
from pathlib import Path
from types import SimpleNamespace

import pytest
from astropy.table import Table

from pypeit_test import config
from pypeit_test.helpers import setups
from pypeit_test.tests import synthetic


def test_setup_output_dir():
    out = Path('/out')
    assert setups.setup_output_dir(out, 'spec') == out / 'setup_files', 'no cfg'
    assert setups.setup_output_dir(out, 'spec', cfg='all') == out / 'spec_A', 'cfg all'
    assert setups.setup_output_dir(out, 'spec', cfg='B') == out / 'spec_B', 'named cfg'


def test_check_setup_files(tmp_path):
    tmp_path = tmp_path / 'setup_files'
    with pytest.raises(AssertionError, match='did not create'):
        setups.check_setup_files(tmp_path)
    tmp_path.mkdir()
    with pytest.raises(AssertionError, match='wrote nothing'):
        setups.check_setup_files(tmp_path)
    for ext in setups.expected_setup_extensions():
        synthetic.touch(tmp_path / f'spec_A{ext}')
    setups.check_setup_files(tmp_path)
    synthetic.touch(tmp_path / 'spec_A.log')
    with pytest.raises(AssertionError, match='unexpected extensions.*spec_A.log'):
        setups.check_setup_files(tmp_path)


class _FakeSetup:
    """
    Stand-in for :class:`pypeit.scripts.setup.Setup` that records its arguments and
    writes the files named by :attr:`write`.
    """
    args = None
    write = []

    @staticmethod
    def parse_args(args):
        return args

    @staticmethod
    def main(args):
        _FakeSetup.args = args
        output_path = Path(args[args.index('-d') + 1])
        for name in _FakeSetup.write:
            synthetic.touch(output_path / name)


@pytest.fixture
def fake_setup(monkeypatch):
    _FakeSetup.args = None
    _FakeSetup.write = []
    monkeypatch.setattr(setups, 'Setup', _FakeSetup)
    return _FakeSetup


def test_check_pypeit_setup(fake_dataset, fake_setup):
    fake_setup.write = ['setup_files/shane_kast_blue.sorted', 'setup_files/x.obslog']
    directory = setups.check_pypeit_setup(fake_dataset)
    assert directory == fake_dataset.scratch / 'setup_files', 'output in scratch'
    assert fake_setup.args == [
        '-r', str(fake_dataset.raw_dir), '-s', 'shane_kast_blue', '-d', str(fake_dataset.scratch)
    ], 'pypeit_setup is run on the raw data, writing to scratch'

    fake_setup.write = ['other_A/other_A.pypeit']
    setups.check_pypeit_setup(
        fake_dataset, spectrograph='other', cfg='all', subdir='sub', extension='.fits'
    )
    assert fake_setup.args == [
        '-r', str(fake_dataset.raw_dir / 'sub'), '-s', 'other', '-d', str(fake_dataset.scratch),
        '--extension', '.fits', '-c', 'all'
    ], 'the options are passed on'


def test_check_pypeit_setup_fails(fake_dataset, fake_setup):
    fake_setup.write = ['setup_files/shane_kast_blue.sorted', 'setup_files/junk.txt']
    with pytest.raises(AssertionError, match='junk.txt'):
        setups.check_pypeit_setup(fake_dataset)
    fake_setup.write = []
    with pytest.raises(AssertionError, match='did not create'):
        setups.check_pypeit_setup(fake_dataset, cfg='all')


def _pypeit(frametypes=None, setup_name='A', calib=None, file_paths=None, data=None):
    """
    A stand-in for :class:`pypeit.inputfiles.PypeItFile`.
    """
    if data is None:
        data = Table({'calib': calib if calib is not None else ['0']})
    return SimpleNamespace(
        frametypes={} if frametypes is None else frametypes, setup_name=setup_name, data=data,
        file_paths=['/raw/x'] if file_paths is None else file_paths
    )


def test_dataset_pypeit_file(fake_dataset):
    fake_dataset.config.steps = [
        config.ReduceStep(pypeit_file='a.pypeit'),
        config.ReduceStep(pypeit_file='a.pypeit', ignore_calibs=True),
        config.ReduceStep(pypeit_file='std.pypeit', std=True)
    ]
    expected = fake_dataset.config.directory / 'a.pypeit'
    assert setups.dataset_pypeit_file(fake_dataset) == expected, (
        'the PypeIt file of the main reduction should be found, the standards ignored'
    )
    fake_dataset.config.steps.append(config.ReduceStep(pypeit_file='b.pypeit'))
    with pytest.raises(AssertionError, match='more than one PypeIt file'):
        setups.dataset_pypeit_file(fake_dataset)
    fake_dataset.config.steps = []
    with pytest.raises(AssertionError, match='no reduction with its own PypeIt file'):
        setups.dataset_pypeit_file(fake_dataset)


def test_frame_type_problems():
    byhand = _pypeit({'a.fits': 'arc,tilt', 'b.fits': 'science', 'c.fits': 'pixelflat'})
    same = _pypeit({'a.fits': 'tilt,arc', 'b.fits': 'standard', 'c.fits': 'pixelflat'})
    assert setups.frame_type_problems(byhand, same) == [], (
        'the type order and the science frames should not matter by default'
    )
    assert setups.frame_type_problems(byhand, same, ignore_types=()) == [
        'b.fits: typed standard, not science (by hand)'
    ], 'with no ignored types, the science frames should be checked'
    differ = _pypeit({'a.fits': 'arc', 'b.fits': 'science'})
    assert setups.frame_type_problems(byhand, differ) == [
        'a.fits: typed arc, not arc,tilt (by hand)', 'c.fits: not typed automatically'
    ], 'differing and missing frames should be reported'
    assert setups.frame_type_problems(
        byhand, differ, ignore_types=('science', 'pixelflat', 'arc')
    ) == [], 'frames with any ignored type should be skipped'


class _FakePypeItSetup:
    """
    Stand-in for :class:`pypeit.pypeitsetup.PypeItSetup` that records how it was made
    and run, and whose metadata writes :attr:`written` PypeIt files.
    """
    made = None
    written = ['auto.pypeit']
    fitstbl = None

    def __init__(self, files, spectrograph_name=None):
        _FakePypeItSetup.made = (files, spectrograph_name)
        self.user_cfg = ['cfg']
        self.fitstbl = _FakePypeItSetup.fitstbl
        if self.fitstbl is None:
            self.fitstbl = SimpleNamespace(write_pypeit=self._write)

    @classmethod
    def from_file_root(cls, root, spectrograph):
        return cls(root, spectrograph_name=spectrograph)

    def run(self, setup_only=False):
        assert setup_only, 'only the setup should be run'

    def _write(self, output_path, cfg_lines=None, write_bkg_pairs=False):
        _FakePypeItSetup.wrote = (output_path, cfg_lines, write_bkg_pairs)
        return list(_FakePypeItSetup.written)


@pytest.fixture
def fake_pypeitsetup(monkeypatch):
    _FakePypeItSetup.made = None
    _FakePypeItSetup.fitstbl = None
    monkeypatch.setattr(setups, 'PypeItSetup', _FakePypeItSetup)
    return _FakePypeItSetup


def test_check_frame_types(fake_dataset, fake_pypeitsetup, monkeypatch):
    fake_dataset.config.steps = [config.ReduceStep(pypeit_file='kb.pypeit')]
    files = {
        str(fake_dataset.config.directory / 'kb.pypeit'): _pypeit({'a.fits': 'arc,tilt'}),
        'auto.pypeit': _pypeit({'a.fits': 'tilt,arc'})
    }
    monkeypatch.setattr(setups, 'PypeItFile', SimpleNamespace(from_file=lambda f: files[f]))
    setups.check_frame_types(fake_dataset)
    assert fake_pypeitsetup.made == (str(fake_dataset.raw_dir), 'shane_kast_blue'), (
        'the typing should run on the raw-data directory, with the dataset instrument'
    )
    assert fake_pypeitsetup.wrote[0] == fake_dataset.scratch / 'output', (
        'the PypeIt files should be written to scratch'
    )
    files['auto.pypeit'] = _pypeit({'a.fits': 'arc'})
    with pytest.raises(AssertionError, match='differ from those of kb.pypeit'):
        setups.check_frame_types(fake_dataset)


def test_raw_fits_files(tmp_path, monkeypatch):
    monkeypatch.setenv('PYPEIT_TST', str(tmp_path))
    first = synthetic.make_dataset_context(tmp_path, setup='one')
    second = synthetic.make_dataset_context(tmp_path, setup='two')
    for name in ['b2.fits', 'b1.fits.gz', 'notes.txt']:
        synthetic.touch(first.raw_dir / name)
    synthetic.touch(second.raw_dir / 'a.fits')
    assert setups.raw_fits_files(first, second) == [
        str(first.raw_dir / 'b1.fits.gz'), str(first.raw_dir / 'b2.fits'),
        str(second.raw_dir / 'a.fits')
    ], 'the FITS files should be sorted within each dataset, the datasets in order'


def test_write_setup_pypeit_files(fake_pypeitsetup, tmp_path):
    fake_pypeitsetup.written = ['a.pypeit', 'b.pypeit']
    files = setups.write_setup_pypeit_files(['f1', 'f2'], 'spec', tmp_path)
    assert files == ['a.pypeit', 'b.pypeit'], 'the written PypeIt files should be returned'
    assert fake_pypeitsetup.made == (['f1', 'f2'], 'spec'), 'the files and spectrograph'
    assert fake_pypeitsetup.wrote == (tmp_path, ['cfg'], True), (
        'the background pairs should be written by default, with the user configuration'
    )
    fake_pypeitsetup.written = ['auto.pypeit']


def test_check_pypeit_file_groups(monkeypatch):
    files = {
        'a.pypeit': _pypeit(setup_name='A', calib=['0', '0'], file_paths=['/raw/one']),
        'b.pypeit': _pypeit(setup_name='B', calib=['1'], file_paths=['/raw/two'])
    }
    monkeypatch.setattr(setups, 'PypeItFile', SimpleNamespace(from_file=lambda f: files[f]))
    names = ['a.pypeit', 'b.pypeit']
    setups.check_pypeit_file_groups(
        names, ['A', 'B'], ['0', '1'], raw_dirs=[Path('/x/one'), Path('/y/two')]
    )
    with pytest.raises(AssertionError, match='should write 3 PypeIt files, not 2'):
        setups.check_pypeit_file_groups(names, ['A', 'B', 'C'], ['0', '1', '2'])
    with pytest.raises(AssertionError, match='configuration is B, not C'):
        setups.check_pypeit_file_groups(names, ['A', 'C'], ['0', '1'])
    with pytest.raises(AssertionError, match='calibration group 2'):
        setups.check_pypeit_file_groups(names, ['A', 'B'], ['0', '2'])
    with pytest.raises(AssertionError, match='should read the frames of three'):
        setups.check_pypeit_file_groups(
            names, ['A', 'B'], ['0', '1'], raw_dirs=[Path('/x/one'), Path('/y/three')]
        )


def test_check_setup_groups(monkeypatch):
    tables = {
        'a.pypeit': Table({'setup': ['A', 'A'], 'calib': [0, 0]}),
        'b.pypeit': Table({'setup': ['B'], 'calib': [1]})
    }
    monkeypatch.setattr(setups, 'metadata_from_pypeit_file', lambda f: tables[f])
    setups.check_setup_groups(['a.pypeit', 'b.pypeit'], ['A', 'B'], ['0', '1'])
    with pytest.raises(AssertionError, match='should write 1 PypeIt files, not 2'):
        setups.check_setup_groups(['a.pypeit', 'b.pypeit'], ['A'], ['0'])
    with pytest.raises(AssertionError, match='every frame should be in configuration C'):
        setups.check_setup_groups(['a.pypeit', 'b.pypeit'], ['A', 'C'], ['0', '1'])
    with pytest.raises(AssertionError, match='every frame should be in calibration group 3'):
        setups.check_setup_groups(['a.pypeit', 'b.pypeit'], ['A', 'B'], ['0', '3'])


def test_metadata_from_pypeit_file_needs_science(monkeypatch):
    calib = Table({'frametype': ['arc,tilt'], 'filename': ['a.fits']})
    pypeit = SimpleNamespace(
        cfg_lines=['[rdx]', 'spectrograph = shane_kast_blue'], data=calib, filenames=['a.fits']
    )
    monkeypatch.setattr(setups, 'PypeItFile', SimpleNamespace(from_file=lambda f: pypeit))
    with pytest.raises(AssertionError, match='has no science or standard frame'):
        setups.metadata_from_pypeit_file('a.pypeit')


def test_check_science_groups(fake_dataset, fake_pypeitsetup, monkeypatch):
    fake_dataset.config.steps = [config.ReduceStep(pypeit_file='n.pypeit')]
    synthetic.touch(fake_dataset.raw_dir / 's1.fits')
    byhand = Table({
        'filename': ['s1.fits', 'f.fits'], 'frametype': ['arc,science,tilt', 'pixelflat'],
        'calib': ['0', '0'], 'comb_id': ['1', '-1'], 'bkg_id': ['2', '-1']
    })
    monkeypatch.setattr(
        setups, 'PypeItFile', SimpleNamespace(from_file=lambda f: _pypeit(data=byhand))
    )
    fake_pypeitsetup.fitstbl = Table({
        'setup': ['A', 'A'], 'filename': ['s1.fits', 'f.fits'], 'calib': ['0', '0'],
        'comb_id': [1, -1], 'bkg_id': [2, -1]
    })
    setups.check_science_groups(fake_dataset)
    assert fake_pypeitsetup.made == ([str(fake_dataset.raw_dir / 's1.fits')], 'shane_kast_blue'), (
        'pypeit_setup should run on the raw FITS files, with the dataset instrument'
    )
    fake_pypeitsetup.fitstbl['bkg_id'][0] = 3
    with pytest.raises(AssertionError, match='s1.fits: bkg_id is 3, not 2'):
        setups.check_science_groups(fake_dataset)
    fake_pypeitsetup.fitstbl['setup'][1] = 'B'
    with pytest.raises(AssertionError, match='single configuration'):
        setups.check_science_groups(fake_dataset)
