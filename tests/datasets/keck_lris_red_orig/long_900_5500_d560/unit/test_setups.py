"""
``pypeit_setup`` on the dataset's raw data with that of
``keck_lris_red_orig/long_831_8200_d460``, from which it must be separated.
"""
import pytest

from pypeit_test.helpers.setups import check_pypeit_file_groups
from pypeit_test.helpers.setups import raw_fits_files
from pypeit_test.helpers.setups import write_setup_pypeit_files

OTHER = 'keck_lris_red_orig/long_831_8200_d460'


@pytest.mark.requires_datasets(OTHER)
def test_multiconfig(dataset):
    other = dataset.dependency(OTHER)
    pypeit_files = write_setup_pypeit_files(
        raw_fits_files(dataset, other), 'keck_lris_red_orig', dataset.scratch / 'output',
        write_bkg_pairs=False
    )
    check_pypeit_file_groups(
        pypeit_files, ['A', 'B'], ['0', '1'], raw_dirs=[dataset.raw_dir, other.raw_dir]
    )
