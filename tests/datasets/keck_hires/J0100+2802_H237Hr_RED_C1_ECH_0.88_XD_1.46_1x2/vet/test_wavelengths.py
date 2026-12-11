"""
The wavelength calibration: every order's solution.
"""
from pypeit_test.helpers.wavecalib import check_wavecalib_rms


def test_wavelength_rms(dataset):
    check_wavecalib_rms(dataset, 0.25, index=None, calib='WaveCalib_*.fits')
