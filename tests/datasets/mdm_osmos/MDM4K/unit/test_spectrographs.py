"""
Spectrograph-specific behavior on the dataset's raw files: reading a raw image and
building its bad-pixel mask.
"""
from pypeit_test.helpers.spectrographs import read_raw_and_bpm


def test_read_raw_and_bpm(dataset):
    data, bpm = read_raw_and_bpm(
        dataset, 'MDM_science.fits', det=1, spectrograph='mdm_osmos_mdm4k'
    )
    assert data.shape == (1016, 4128), (
        f'The raw image should be (1016, 4128), not {data.shape}'
    )
    assert bpm.shape == (4060, 1008), (
        f'The bad-pixel mask should be (4060, 1008), not {bpm.shape}'
    )
