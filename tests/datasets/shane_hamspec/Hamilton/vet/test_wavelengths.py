"""
The wavelength calibration: enough echelle orders solved, and their RMS under control.

The passing runs give 19 orders with a median RMS of 0.15 pixels.  The
original test was written by JXP and Claude.
"""
from pypeit_test.helpers.wavecalib import check_wavecalib_orders


def test_wavelength_orders(dataset):
    # 0.80 pixels is the acceptance threshold, about 0.25 FWHM, for any one order
    check_wavecalib_orders(dataset, 15, 0.25, 0.80)
