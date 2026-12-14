"""
Reading the slit-mask design of both detectors from a raw file.
"""
from pypeit_test.helpers.slitmask import check_slitmask_design


def test_get_slitmask(dataset):
    check_slitmask_design(dataset, 'BOSS1441_350.Science.6785.fits', 1, 72)
    check_slitmask_design(dataset, 'BOSS1441_350.Science.6785.fits', 2, 73)
