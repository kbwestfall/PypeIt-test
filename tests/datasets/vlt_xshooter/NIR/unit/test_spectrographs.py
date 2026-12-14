"""
Spectrograph-specific behavior on the dataset's raw files: reading a raw image and
building its bad-pixel mask.
"""
from pypeit_test.helpers.spectrographs import read_raw_and_bpm


def test_read_raw_and_bpm(dataset):
    data, bpm = read_raw_and_bpm(
        dataset, 'XSHOO.2016-08-02T08:45:49.494.fits.gz', det=1, spectrograph='vlt_xshooter_nir'
    )
    assert data.shape == (1100, 2048), (
        f'The raw image should be (1100, 2048), not {data.shape}'
    )
    assert bpm.shape == (2045, 1097), (
        f'The bad-pixel mask should be (2045, 1097), not {bpm.shape}'
    )
