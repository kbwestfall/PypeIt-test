"""
Spectrograph-specific behavior on the dataset's raw files: finding the raw files;
reading a raw image and building its bad-pixel mask.
"""
from pypeit_test.helpers.spectrographs import check_file_search
from pypeit_test.helpers.spectrographs import read_raw_and_bpm


def test_find_raw_files(dataset):
    check_file_search(dataset, 6)


def test_read_raw_and_bpm(dataset):
    data, bpm = read_raw_and_bpm(dataset, 'LB.20160109.14149.fits.gz', det=2)
    assert data.shape == (2048, 1154), (
        f'The raw image should be (2048, 1154), not {data.shape}'
    )
    assert bpm.shape == (2048, 1024), (
        f'The bad-pixel mask should be (2048, 1024), not {bpm.shape}'
    )
