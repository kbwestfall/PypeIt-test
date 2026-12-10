"""
Tests of :mod:`pypeit_test.helpers.flexure`, with the PypeIt readers replaced by stubs.
"""
from types import SimpleNamespace

import pytest

from pypeit.spectrographs.util import load_spectrograph

from pypeit_test.helpers import flexure
from pypeit_test.plugin import DatasetPathError
from pypeit_test.tests import synthetic


def _par(correct=True, sigdetect=5., maxlag=20):
    """
    Return the parameters of a reduction with the given spatial flexure settings.
    """
    par = load_spectrograph('shane_kast_red').default_pypeit_par()
    par['scienceframe']['process']['spat_flexure_correct'] = correct
    par['scienceframe']['process']['spat_flexure_sigdetect'] = sigdetect
    par['scienceframe']['process']['spat_flexure_maxlag'] = maxlag
    return par


def test_check_spat_flexure_par():
    flexure.check_spat_flexure_par(_par(), 5., 20, 'test')
    with pytest.raises(AssertionError, match='test: the spatial flexure correction'):
        flexure.check_spat_flexure_par(_par(correct=False), 5., 20, 'test')
    with pytest.raises(AssertionError, match='spat_flexure_sigdetect is 1.0, not 5.0'):
        flexure.check_spat_flexure_par(_par(sigdetect=1.), 5., 20, 'test')
    with pytest.raises(AssertionError, match='spat_flexure_maxlag is 10, not 20'):
        flexure.check_spat_flexure_par(_par(maxlag=10), 5., 20, 'test')


def test_check_spat_flexure_shifts():
    flexure.check_spat_flexure_shifts([0.2, -0.4], 20, 0., 'test')
    with pytest.raises(AssertionError, match='test: no science frames'):
        flexure.check_spat_flexure_shifts([], 20, 0., 'test')
    with pytest.raises(AssertionError, match='1 frame\\(s\\) have no spatial flexure'):
        flexure.check_spat_flexure_shifts([0.2, None], 20, 0., 'test')
    with pytest.raises(AssertionError, match='not all below the maximum lag 3'):
        flexure.check_spat_flexure_shifts([3.3], 3, 3.3, 'test')
    with pytest.raises(AssertionError, match='not all within 1.5 pixels of 0.0'):
        flexure.check_spat_flexure_shifts([0.2, 2.], 20, 0., 'test')


def test_check_spat_flexure_science(fake_dataset, monkeypatch):
    synthetic.touch(fake_dataset.products_dir / 'fake.pypeit')
    for name in ['spec2d_b.fits', 'spec2d_a.fits']:
        synthetic.touch(fake_dataset.products_dir / 'Science' / name)
    shifts = {'spec2d_a.fits': 0.1, 'spec2d_b.fits': 2.}
    read = []
    monkeypatch.setattr(
        flexure.inputfiles.PypeItFile, 'from_file',
        lambda path: SimpleNamespace(get_pypeitpar=lambda: (None, _par(), None))
    )
    monkeypatch.setattr(
        flexure.spec2dobj.Spec2DObj, 'from_file',
        lambda path, det: read.append((path.name, det))
                          or SimpleNamespace(sci_spat_flexure=shifts[path.name])
    )
    flexure.check_spat_flexure_science(fake_dataset, 'fake.pypeit', 'DET01', 5., 20, 1.)
    assert read == [('spec2d_a.fits', 'DET01'), ('spec2d_b.fits', 'DET01')], (
        'every spec2d file should be read, in order, for the given detector'
    )
    with pytest.raises(AssertionError, match='shane_kast_blue/fake DET01: spatial flexure'):
        flexure.check_spat_flexure_science(fake_dataset, 'fake.pypeit', 'DET01', 5., 20, 0.)
    with pytest.raises(AssertionError, match='shane_kast_blue/fake fake.pypeit: spat_flex'):
        flexure.check_spat_flexure_science(fake_dataset, 'fake.pypeit', 'DET01', 1., 20, 1.)
    with pytest.raises(DatasetPathError, match='other.pypeit'):
        flexure.check_spat_flexure_science(fake_dataset, 'other.pypeit', 'DET01', 5., 20, 1.)
