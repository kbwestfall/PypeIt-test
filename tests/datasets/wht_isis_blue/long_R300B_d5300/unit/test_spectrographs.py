"""
Spectrograph-specific behavior on the dataset's raw files: finding the raw files; the
basename of the output files.
"""
from pypeit_test.helpers.spectrographs import check_file_search
from pypeit_test.helpers.spectrographs import construct_basename


def test_find_raw_files(dataset):
    check_file_search(dataset, 16)


def test_construct_basename(dataset):
    basename = construct_basename(dataset, 'r2324653.fit.gz')
    expected = 'r2324653-MMT0155-0821_ISISb_20160209T201715.544'
    assert basename == expected, f'The basename is {basename}, not {expected}'
