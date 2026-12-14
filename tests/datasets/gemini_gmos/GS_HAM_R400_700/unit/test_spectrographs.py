"""
Spectrograph-specific behavior on the dataset's raw files: reading a raw image and
building its bad-pixel mask; the basename of the output files.
"""
from pypeit_test.helpers.spectrographs import read_raw_and_bpm
from pypeit_test.helpers.spectrographs import construct_basename


def test_read_raw_and_bpm(dataset):
    data, bpm = read_raw_and_bpm(
        dataset, 'S20181005S0085.fits.gz', det=1, spectrograph='gemini_gmos_south_ham'
    )
    assert data.shape == (512, 1152), (
        f'The raw image should be (512, 1152), not {data.shape}'
    )
    assert bpm.shape == (1024, 512), (
        f'The bad-pixel mask should be (1024, 512), not {bpm.shape}'
    )


def test_read_raw_and_bpm_mosaic(dataset):
    data, bpm = read_raw_and_bpm(
        dataset, 'S20181005S0085.fits.gz', det=(1, 2, 3), spectrograph='gemini_gmos_south_ham'
    )
    assert data.shape == (3, 512, 1152), (
        f'The raw image should be (3, 512, 1152), not {data.shape}'
    )
    assert bpm.shape == (3, 1024, 512), (
        f'The bad-pixel mask should be (3, 1024, 512), not {bpm.shape}'
    )


def test_construct_basename(dataset):
    basename = construct_basename(
        dataset, 'S20181005S0079.fits.gz', spectrograph='gemini_gmos_south_ham'
    )
    expected = 'S20181005S0079-FRB180924_GMOS-S_20181005T023228.667'
    assert basename == expected, f'The basename is {basename}, not {expected}'
