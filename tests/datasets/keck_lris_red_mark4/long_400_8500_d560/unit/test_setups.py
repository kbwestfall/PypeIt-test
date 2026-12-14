"""
``pypeit_setup`` on the dataset's raw data, which has two configurations.
"""
from pypeit_test.helpers.setups import check_pypeit_file_groups
from pypeit_test.helpers.setups import check_pypeit_setup
from pypeit_test.helpers.setups import raw_fits_files
from pypeit_test.helpers.setups import write_setup_pypeit_files


def test_setup(dataset):
    check_pypeit_setup(dataset)


def test_multiconfig(dataset):
    pypeit_files = write_setup_pypeit_files(
        raw_fits_files(dataset), 'keck_lris_red_mark4', dataset.scratch / 'output',
        write_bkg_pairs=False
    )
    check_pypeit_file_groups(pypeit_files, ['A', 'B'], ['0', '1'])
