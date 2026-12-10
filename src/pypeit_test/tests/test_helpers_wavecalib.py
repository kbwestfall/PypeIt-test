"""
Tests of :mod:`pypeit_test.helpers.wavecalib`, on synthetic wavelength calibrations.
"""
import numpy as np
import pytest

from pypeit import wavecalib as pypeit_wavecalib
from pypeit.core.wavecal import wv_fitting

from pypeit_test.helpers import wavecalib
from pypeit_test.plugin import DatasetPathError
from pypeit_test.tests import synthetic


def _wave_calib(*rms):
    """
    Return a synthetic WaveCalib whose solutions have the given RMS values (None for a
    slit without a solution).
    """
    fits = np.array([wv_fitting.WaveFit(100 * (i + 1), rms=r) for i, r in enumerate(rms)])
    return pypeit_wavecalib.WaveCalib(
        nslits=len(rms), wv_fits=fits, spat_ids=np.array([100 * (i + 1) for i in range(len(rms))]),
        PYP_SPEC='shane_kast_blue'
    )


def test_check_rms_one_solution():
    wave_calib = _wave_calib(0.1, 0.3, None)
    wavecalib.check_rms(wave_calib, 0.2, 'test')
    wavecalib.check_rms(wave_calib, 0.4, 'test', index=1)
    with pytest.raises(AssertionError, match='test: wavelength RMS of solution 1 is 0.300'):
        wavecalib.check_rms(wave_calib, 0.2, 'test', index=1)
    with pytest.raises(AssertionError, match='not below 0.1'):
        wavecalib.check_rms(wave_calib, 0.1, 'test')
    with pytest.raises(AssertionError, match='solution 2 has no RMS'):
        wavecalib.check_rms(wave_calib, 1., 'test', index=2)


def test_check_rms_all_solutions():
    wave_calib = _wave_calib(0.1, 0.3, None)
    wavecalib.check_rms(wave_calib, 0.3, 'test', index=None)
    with pytest.raises(AssertionError, match='1 solution\\(s\\) above 0.2 \\(max 0.300\\)'):
        wavecalib.check_rms(wave_calib, 0.2, 'test', index=None)
    with pytest.raises(AssertionError, match='no wavelength solution has an RMS'):
        wavecalib.check_rms(_wave_calib(None), 0.2, 'test', index=None)


def test_check_wavecalib_rms(fake_dataset, monkeypatch):
    calib = synthetic.touch(
        fake_dataset.products_dir / 'Calibrations' / 'WaveCalib_A_0_DET01.fits'
    )
    read = []
    monkeypatch.setattr(
        wavecalib.WaveCalib, 'from_file',
        lambda path: read.append(path) or _wave_calib(0.1)
    )
    wavecalib.check_wavecalib_rms(fake_dataset, 0.2)
    assert read == [calib], 'the default calibration file should be read'
    with pytest.raises(AssertionError, match='shane_kast_blue/fake WaveCalib_A_0_DET01.fits'):
        wavecalib.check_wavecalib_rms(fake_dataset, 0.05)
    with pytest.raises(DatasetPathError, match='WaveCalib_B_0_DET01.fits'):
        wavecalib.check_wavecalib_rms(fake_dataset, 0.2, calib='WaveCalib_B_0_DET01.fits')


def test_check_order_rms():
    wave_calib = _wave_calib(0.1, 0.2, 0.6, None)
    wavecalib.check_order_rms(wave_calib, 3, 0.2, 0.6, 'test')
    with pytest.raises(AssertionError, match='test: only 3 order\\(s\\) have a wavelength'):
        wavecalib.check_order_rms(wave_calib, 4, 0.2, 0.6, 'test')
    with pytest.raises(AssertionError, match='median wavelength RMS is 0.200, above 0.15'):
        wavecalib.check_order_rms(wave_calib, 3, 0.15, 0.6, 'test')
    with pytest.raises(AssertionError, match='1 order\\(s\\) above 0.5 \\(max 0.600\\)'):
        wavecalib.check_order_rms(wave_calib, 3, 0.2, 0.5, 'test')


def test_check_wavecalib_orders(fake_dataset, monkeypatch):
    calib = synthetic.touch(
        fake_dataset.products_dir / 'Calibrations' / 'WaveCalib_A_0_DET01.fits'
    )
    read = []
    monkeypatch.setattr(
        wavecalib.WaveCalib, 'from_file',
        lambda path: read.append(path) or _wave_calib(0.1, 0.2)
    )
    wavecalib.check_wavecalib_orders(fake_dataset, 2, 0.2, 0.3)
    assert read == [calib], 'the default calibration file should be read'
    with pytest.raises(AssertionError, match='shane_kast_blue/fake WaveCalib_A_0_DET01.fits'):
        wavecalib.check_wavecalib_orders(fake_dataset, 3, 0.2, 0.3)
