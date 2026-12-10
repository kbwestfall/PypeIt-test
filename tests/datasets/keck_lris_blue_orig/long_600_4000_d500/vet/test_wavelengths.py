"""
The wavelength calibration.
"""
from pypeit_test.helpers.wavecalib import check_wavecalib_rms


def test_wavelength_rms(dataset):
    # Every slit's solution
    check_wavecalib_rms(dataset, 0.25, index=None, calib='WaveCalib_*_DET01.fits')
