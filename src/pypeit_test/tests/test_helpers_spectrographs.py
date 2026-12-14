"""
Tests of :mod:`pypeit_test.helpers.spectrographs`, with PypeIt's spectrograph replaced
by a stub.
"""
import numpy as np
import pytest

from pypeit_test.helpers import spectrographs
from pypeit_test.plugin import DatasetPathError
from pypeit_test.tests import synthetic


class _Spectrograph:
    """
    Stand-in for a PypeIt spectrograph that records the calls made to it.
    """
    name = 'stub_spec'
    camera = 'CAM'
    allowed_extensions = ['.fits', '.fits.gz']

    def __init__(self, loaded):
        self.loaded = loaded
        self.calls = []

    def find_raw_files(self, root):
        self.calls.append(('find_raw_files', root))
        return sorted(root.glob('*.fits*'))

    def get_rawimage(self, raw_file, det):
        self.calls.append(('get_rawimage', raw_file, det))
        return None, np.zeros((4, 6)), None, None, None, None

    def bpm(self, raw_file, det):
        self.calls.append(('bpm', raw_file, det))
        return np.zeros((6, 4), dtype=int)

    def get_headarr(self, raw_file):
        return [{'OBJECT': 'star'}]

    def get_meta_value(self, inp, key):
        return {'target': 'star', 'mjd': 58000.5, 'detector': 'det_a'}[key]

    def config_specific_par(self, raw_file):
        return {'calibrations': {'wavelengths': {
            'ech_angle_fits_file': 'angle.fits', 'ech_composite_arc_file': 'arc.fits'
        }}}


@pytest.fixture
def stub(monkeypatch):
    """
    Replace ``load_spectrograph`` with one returning a :class:`_Spectrograph`; returns
    the list of spectrographs loaded.
    """
    loaded = []

    def _load(name):
        loaded.append(_Spectrograph(name))
        return loaded[-1]

    monkeypatch.setattr(spectrographs, 'load_spectrograph', _load)
    return loaded


def test_check_file_search(fake_dataset, stub):
    for name in ['a.fits', 'b.fits.gz', 'notes.txt']:
        synthetic.touch(fake_dataset.raw_dir / name)
    spectrographs.check_file_search(fake_dataset, 2)
    assert stub[-1].loaded == 'shane_kast_blue', 'the dataset instrument is the default'
    assert stub[-1].calls == [('find_raw_files', fake_dataset.raw_dir)], (
        'the search should be in the dataset raw-data directory'
    )
    spectrographs.check_file_search(fake_dataset, 2, spectrograph='other')
    assert stub[-1].loaded == 'other', 'the spectrograph can be given'
    with pytest.raises(AssertionError, match='found 2 raw files .* not 3'):
        spectrographs.check_file_search(fake_dataset, 3)


def test_read_raw_and_bpm(fake_dataset, stub):
    raw = synthetic.touch(fake_dataset.raw_dir / 'a.fits')
    data, bpm = spectrographs.read_raw_and_bpm(fake_dataset, 'a.fits', det=(1, 2))
    assert data.shape == (4, 6) and bpm.shape == (6, 4), (
        'the raw image and the bad-pixel mask should be returned'
    )
    assert stub[-1].calls == [('get_rawimage', str(raw), (1, 2)), ('bpm', str(raw), (1, 2))], (
        'both should be read for the given detector of the dataset raw file'
    )
    with pytest.raises(DatasetPathError, match='no raw file'):
        spectrographs.read_raw_and_bpm(fake_dataset, 'missing.fits')


def test_construct_basename(fake_dataset, stub):
    synthetic.touch(fake_dataset.raw_dir / 'a.fits.gz')
    basename = spectrographs.construct_basename(fake_dataset, 'a.fits.gz')
    assert basename.startswith('a-star_CAM_'), (
        f'the basename should combine the file root, target and camera, not {basename}'
    )
    assert not basename.endswith('.gz') and '.fits' not in basename, (
        f'the allowed extension should be stripped: {basename}'
    )


def test_detector_and_echelle_archives(fake_dataset, stub):
    synthetic.touch(fake_dataset.raw_dir / 'a.fits')
    detector, archives = spectrographs.detector_and_echelle_archives(fake_dataset, 'a.fits')
    assert detector == 'det_a', 'the detector metadata should be returned'
    assert archives == ['angle.fits', 'arc.fits'], (
        'the echelle angle-fits and composite-arc archives should be returned, in order'
    )
