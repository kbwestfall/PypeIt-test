"""
Spectrograph-specific behavior on the dataset's raw files: finding the raw files.
"""
from pypeit_test.helpers.spectrographs import check_file_search


def test_find_raw_files(dataset):
    check_file_search(dataset, 12)
