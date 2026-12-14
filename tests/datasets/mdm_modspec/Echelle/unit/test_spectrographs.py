"""
Spectrograph-specific behavior on the dataset's raw files: finding the raw files; the
basename of the output files.
"""
from pypeit_test.helpers.spectrographs import check_file_search
from pypeit_test.helpers.spectrographs import construct_basename


def test_find_raw_files(dataset):
    check_file_search(dataset, 13)


def test_construct_basename(dataset):
    basename = construct_basename(dataset, 'MDM_Science_Test.fit')
    expected = 'MDM_Science_Test-KIC9653110_Echelle_20170611T051040.800'
    assert basename == expected, f'The basename is {basename}, not {expected}'
