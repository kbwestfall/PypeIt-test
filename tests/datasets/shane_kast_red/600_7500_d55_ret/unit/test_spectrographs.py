"""
Spectrograph-specific behavior on the dataset's raw files: reading a raw image and
building its bad-pixel mask.
"""
from pypeit_test.helpers.spectrographs import read_raw_and_bpm


def test_read_raw_and_bpm(dataset):
    data, bpm = read_raw_and_bpm(dataset, 'r112.fits.gz', det=1, spectrograph='shane_kast_red_ret')
    assert data.shape == (250, 1232), (
        f'The raw image should be (250, 1232), not {data.shape}'
    )
    assert bpm.shape == (1200, 250), (
        f'The bad-pixel mask should be (1200, 250), not {bpm.shape}'
    )
