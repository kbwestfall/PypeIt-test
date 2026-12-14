"""
Spectrograph-specific behavior on the dataset's raw files: reading a raw image and
building its bad-pixel mask.
"""
from pypeit_test.helpers.spectrographs import read_raw_and_bpm


def test_read_raw_and_bpm(dataset):
    data, bpm = read_raw_and_bpm(dataset, 'NS.20160414.02637.fits.gz', det=1)
    assert data.shape == bpm.shape, (
        f'The image, {data.shape}, and the bad-pixel mask, {bpm.shape}, '
        'should have the same shape'
    )
