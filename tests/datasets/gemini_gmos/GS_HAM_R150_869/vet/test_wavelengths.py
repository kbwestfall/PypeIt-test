"""
The wavelength calibration.
"""
from pypeit_test.helpers.wavecalib import check_wavecalib_rms


def test_wavelength_rms(dataset):
    check_wavecalib_rms(dataset, 0.25, calib='WaveCalib_LTT7379_0_MSC01.fits')
