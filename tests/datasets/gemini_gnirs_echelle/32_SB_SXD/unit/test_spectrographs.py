"""
Spectrograph-specific behavior on the dataset's raw files: finding the raw files;
reading a raw image and building its bad-pixel mask.
"""
from pypeit_test.helpers.spectrographs import check_file_search
from pypeit_test.helpers.spectrographs import read_raw_and_bpm


def test_find_raw_files(dataset):
    check_file_search(dataset, 28)


def test_read_raw_and_bpm(dataset):
    data, bpm = read_raw_and_bpm(dataset, 'cN20170331S0246.fits', det=1)
    assert data.shape == (1022, 1024), (
        f'The raw image should be (1022, 1024), not {data.shape}'
    )
    assert bpm.shape == (1022, 1024), (
        f'The bad-pixel mask should be (1022, 1024), not {bpm.shape}'
    )
