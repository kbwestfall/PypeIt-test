"""
Spectrograph-specific behavior on the dataset's raw files: reading a raw image and
building its bad-pixel mask.
"""
from pypeit_test.helpers.spectrographs import read_raw_and_bpm


def test_read_raw_and_bpm(dataset):
    data, bpm = read_raw_and_bpm(dataset, 'LR.20160216.05529.fits.gz', det=1)
    assert data.shape == (2068, 1110), (
        f'The raw image should be (2068, 1110), not {data.shape}'
    )
    assert bpm.shape == (2048, 1024), (
        f'The bad-pixel mask should be (2048, 1024), not {bpm.shape}'
    )


def test_bpm(dataset):
    _, bpm = read_raw_and_bpm(dataset, 'LR.20160216.05529.fits.gz', det=2)
    assert bpm.sum() > 0, 'The bad-pixel mask of detector 2 should flag some pixels'
