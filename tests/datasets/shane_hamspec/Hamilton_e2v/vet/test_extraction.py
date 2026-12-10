"""
The forced extraction at the center of each order (``force_center_obj``).

The standard star, HD188209, fills the orders, so the reduction must extract one object
per good order, with valid boxcar and optimal extractions and no sky model.  The
passing runs extract 64 orders.  The original test was written by JXP and
Claude.
"""
from pypeit_test.helpers.echelle import check_forced_center_extraction


def test_forced_extraction(dataset):
    check_forced_center_extraction(dataset, 'spec1d_d2100-*.fits', 50)
