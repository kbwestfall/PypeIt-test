"""
Spectrograph-specific behavior on the dataset's raw files: the basename of the output
files.
"""
from pypeit_test.helpers.spectrographs import construct_basename


def test_construct_basename(dataset):
    basename = construct_basename(dataset, 'N20160717S0114.fits')
    expected = 'N20160717S0114-SDSS-J212329.47-005052.9_GNIRS_20160717T092320.135'
    assert basename == expected, f'The basename is {basename}, not {expected}'
