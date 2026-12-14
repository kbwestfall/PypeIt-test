"""
Spectrograph-specific behavior on the dataset's raw files: the basename of the output
files.
"""
from pypeit_test.helpers.spectrographs import construct_basename


def test_construct_basename(dataset):
    basename = construct_basename(
        dataset, 'S20221207S0183.fits.bz2', spectrograph='gemini_gmos_south_ham'
    )
    expected = 'S20221207S0183-LTT3218_GMOS-S_20221207T073027.350'
    assert basename == expected, f'The basename is {basename}, not {expected}'
