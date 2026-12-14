"""
Spectrograph-specific behavior on the dataset's raw files: finding the raw files; the
basename of the output files.
"""
from pypeit_test.helpers.spectrographs import check_file_search
from pypeit_test.helpers.spectrographs import construct_basename


def test_find_raw_files(dataset):
    check_file_search(dataset, 5)


def test_construct_basename(dataset):
    basename = construct_basename(dataset, 'RUN0034.FTS')
    expected = 'RUN0034-ZETAOPHCN_UHRF_19930511T152129.000'
    assert basename == expected, f'The basename is {basename}, not {expected}'
