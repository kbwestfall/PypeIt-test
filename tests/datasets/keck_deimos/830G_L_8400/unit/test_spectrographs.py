"""
Spectrograph-specific behavior on the dataset's raw files: reading a raw image and
building its bad-pixel mask.
"""
from pypeit_test.helpers.spectrographs import read_raw_and_bpm


def test_read_raw_and_bpm(dataset):
    data, bpm = read_raw_and_bpm(dataset, 'd0914_0002.fits.gz', det=2)
    assert data.shape == (4096, 2128), (
        f'The raw image should be (4096, 2128), not {data.shape}'
    )
    assert bpm.shape == (4096, 2048), (
        f'The bad-pixel mask should be (4096, 2048), not {bpm.shape}'
    )


def test_bpm(dataset):
    _, bpm = read_raw_and_bpm(dataset, 'd0914_0002.fits.gz', det=4)
    assert bpm[0,0] == 1, 'The first pixel of detector 4 should be flagged as bad'
