"""
Spectrograph-specific behavior on the dataset's raw files: reading a raw image and
building its bad-pixel mask.
"""
from pypeit_test.helpers.spectrographs import read_raw_and_bpm


def test_read_raw_and_bpm(dataset):
    data, bpm = read_raw_and_bpm(
        dataset, 'XSHOO.2010-04-28T05:34:32.723.fits.gz', det=1, spectrograph='vlt_xshooter_uvb'
    )
    assert data.shape == (3000, 2144), (
        f'The raw image should be (3000, 2144), not {data.shape}'
    )
    assert bpm.shape == (3000, 2048), (
        f'The bad-pixel mask should be (3000, 2048), not {bpm.shape}'
    )
