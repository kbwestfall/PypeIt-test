"""
Spectrograph-specific behavior on the dataset's raw files: the basename of the output
files.
"""
from pypeit_test.helpers.spectrographs import construct_basename


def test_construct_basename(dataset):
    basename = construct_basename(dataset, '0320_FRB210320_host_05-04-2021.fits.fz')
    expected = '0320_FRB210320_host_05-04-2021-FRB210320_host_red_20210405T050429.443'
    assert basename == expected, f'The basename is {basename}, not {expected}'
