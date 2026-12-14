"""
``pypeit_setup`` on the dataset's raw data: the calibration, combination and background
groups of the science frames are those of the dataset's PypeIt file.
"""
from pypeit_test.helpers.setups import check_science_groups


def test_science_groups(dataset):
    check_science_groups(dataset)
