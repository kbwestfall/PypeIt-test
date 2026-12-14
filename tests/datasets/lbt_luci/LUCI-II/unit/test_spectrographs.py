"""
Spectrograph-specific behavior on the dataset's raw files: reading a raw image and
building its bad-pixel mask.
"""
from pypeit_test.helpers.spectrographs import read_raw_and_bpm


def test_read_raw_and_bpm(dataset):
    data, bpm = read_raw_and_bpm(
        dataset, 'luci2.20181122.0110.fits', det=1, spectrograph='lbt_luci2'
    )
    assert data.shape == (2048, 2048), (
        f'The raw image should be (2048, 2048), not {data.shape}'
    )
    assert bpm.shape == (2040, 2040), (
        f'The bad-pixel mask should be (2040, 2040), not {bpm.shape}'
    )
