"""
``pypeit_setup`` on the dataset's raw data.
"""
from pypeit_test.helpers.setups import check_pypeit_setup


def test_setup(dataset):
    check_pypeit_setup(dataset, subdir='ALD')


def test_setup_cfg_A(dataset):
    check_pypeit_setup(dataset, subdir='ALD', cfg='A')
