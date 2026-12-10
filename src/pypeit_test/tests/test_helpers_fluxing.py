"""
Tests of :mod:`pypeit_test.helpers.fluxing`, on synthetic spectra, with PypeIt's
scripts and the ``OneSpec`` reader replaced by stand-ins.
"""
from types import SimpleNamespace

import numpy as np
import pytest

from pypeit_test.helpers import fluxing
from pypeit_test.plugin import DatasetPathError
from pypeit_test.tests import synthetic


def _fluxed_specobj(flam):
    sobj = synthetic.make_specobj()
    sobj.OPT_FLAM = None if flam is None else np.asarray(flam, dtype=float)
    return sobj


def test_copy_spec1d_files(fake_dataset):
    science = fake_dataset.products_dir / 'Science'
    for name in ['spec1d_a-x.fits', 'spec1d_b-y.fits']:
        synthetic.touch(science / name)
    synthetic.touch(science / 'spec1d_a-x.txt')
    synthetic.touch(science / 'spec2d_a-x.fits')

    target = fake_dataset.scratch / 'copies'
    copies = fluxing.copy_spec1d_files(fake_dataset, target)
    assert [c.name for c in copies] == ['spec1d_a-x.fits', 'spec1d_b-y.fits'], (
        'every spec1d file should be copied, sorted'
    )
    assert (target / 'spec1d_a-x.txt').is_file(), 'the .txt file should be copied too'
    assert not (target / 'spec2d_a-x.fits').exists(), 'spec2d files should not be copied'

    copies = fluxing.copy_spec1d_files(
        fake_dataset, fake_dataset.scratch / 'one', ['Science/spec1d_b-*.fits']
    )
    assert [c.name for c in copies] == ['spec1d_b-y.fits'], 'only the matching file'
    with pytest.raises(DatasetPathError, match='outside the dataset'):
        fluxing.copy_spec1d_files(fake_dataset, fake_dataset.raw_dir.parent / 'elsewhere')


def test_check_fluxed(tmp_path):
    good = synthetic.write_spec1d(tmp_path / 'spec1d_good.fits', _fluxed_specobj([1., 2.]))
    fluxing.check_fluxed(good)
    unfluxed = synthetic.write_spec1d(tmp_path / 'spec1d_none.fits', _fluxed_specobj(None))
    with pytest.raises(AssertionError, match='spec1d_none.fits: no OPT_FLAM'):
        fluxing.check_fluxed(unfluxed)
    bad = synthetic.write_spec1d(tmp_path / 'spec1d_bad.fits', _fluxed_specobj([1., np.inf]))
    with pytest.raises(AssertionError, match='spec1d_bad.fits: OPT_FLAM is not finite'):
        fluxing.check_fluxed(bad)


def test_flux_and_check(tmp_path, monkeypatch):
    spec1d = synthetic.write_spec1d(tmp_path / 'spec1d_a.fits', _fluxed_specobj([1.]))
    calls = []
    monkeypatch.setattr(
        fluxing.flux_calib.FluxCalib, 'main', lambda args: calls.append(args.flux_file) or 0
    )
    fluxing.flux_and_check('a.flux', [spec1d])
    assert calls == ['a.flux'], 'pypeit_flux_calib should run on the .flux file'
    monkeypatch.setattr(fluxing.flux_calib.FluxCalib, 'main', lambda args: 1)
    with pytest.raises(AssertionError, match='exited with status 1'):
        fluxing.flux_and_check('a.flux', [spec1d])


def _onespec(wave, flux, fluxed=True):
    wave = np.asarray(wave, dtype=float)
    return SimpleNamespace(
        wave=wave, flux=np.asarray(flux, dtype=float), mask=np.ones(wave.size, dtype=bool),
        fluxed=fluxed
    )


def test_coadd_and_check(tmp_path, monkeypatch):
    coadd_file = tmp_path / 'coadd.fits'
    spectra = {'spec': _onespec([1., 2.], [3., 4.])}
    monkeypatch.setattr(
        fluxing.coadd_1dspec.CoAdd1DSpec, 'main', lambda args: coadd_file.write_text('coadd')
    )
    monkeypatch.setattr(fluxing.onespec.OneSpec, 'from_file', lambda path: spectra['spec'])
    fluxing.coadd_and_check('a.coadd1d', coadd_file)

    spectra['spec'] = _onespec([1., 2.], [3., np.inf])
    with pytest.raises(AssertionError, match='coadd.fits: the flux is not finite'):
        fluxing.coadd_and_check('a.coadd1d', coadd_file)
    spectra['spec'] = _onespec([1., 2.], [3., 4.], fluxed=False)
    with pytest.raises(AssertionError, match='coadd.fits: the coadd is not fluxed'):
        fluxing.coadd_and_check('a.coadd1d', coadd_file)

    monkeypatch.setattr(fluxing.coadd_1dspec.CoAdd1DSpec, 'main', lambda args: None)
    with pytest.raises(AssertionError, match='did not write'):
        fluxing.coadd_and_check('a.coadd1d', coadd_file)
