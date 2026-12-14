"""
``pypeit_setup`` on the dataset's raw data, alone and with that of
``keck_lris_blue_orig/multi_1200_3400_d460``, from which it must be separated.
"""
import pytest

from pypeit_test.helpers.setups import check_pypeit_file_groups
from pypeit_test.helpers.setups import check_pypeit_setup
from pypeit_test.helpers.setups import raw_fits_files
from pypeit_test.helpers.setups import write_setup_pypeit_files

OTHER = 'keck_lris_blue_orig/multi_1200_3400_d460'


def test_setup(dataset):
    check_pypeit_setup(dataset)


@pytest.mark.requires_datasets(OTHER)
def test_multiconfig(dataset):
    other = dataset.dependency(OTHER)
    pypeit_files = write_setup_pypeit_files(
        raw_fits_files(dataset, other), 'keck_lris_blue_orig', dataset.scratch / 'output',
        write_bkg_pairs=False
    )
    check_pypeit_file_groups(
        pypeit_files, ['A', 'B'], ['0', '1'], raw_dirs=[dataset.raw_dir, other.raw_dir]
    )
