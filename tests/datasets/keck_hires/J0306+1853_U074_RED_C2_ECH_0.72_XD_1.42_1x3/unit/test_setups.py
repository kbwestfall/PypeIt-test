"""
``pypeit_setup`` on the dataset's raw data with that of
``keck_hires/J1218+2951_U116Hr_RED_C5_ECH_-0.22_XD_0.21_1x2``, from which it must be
separated.
"""
import pytest

from pypeit_test.helpers.setups import check_setup_groups
from pypeit_test.helpers.setups import raw_fits_files
from pypeit_test.helpers.setups import write_setup_pypeit_files

OTHER = 'keck_hires/J1218+2951_U116Hr_RED_C5_ECH_-0.22_XD_0.21_1x2'


@pytest.mark.requires_datasets(OTHER)
def test_multiconfig(dataset):
    files = raw_fits_files(dataset, dataset.dependency(OTHER))
    pypeit_files = write_setup_pypeit_files(files, 'keck_hires', dataset.scratch / 'output')
    check_setup_groups(pypeit_files, ['A', 'B'], ['0', '1'])
