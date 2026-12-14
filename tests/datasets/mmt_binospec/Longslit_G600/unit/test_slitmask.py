"""
Reading the slit-mask design of long-slit data from a raw file: a single slit.
"""
from pypeit_test.helpers.slitmask import check_slitmask_design


def test_get_slitmask(dataset):
    check_slitmask_design(dataset, 'sci_img_2018.0209.035515.fits', 1, 1)
