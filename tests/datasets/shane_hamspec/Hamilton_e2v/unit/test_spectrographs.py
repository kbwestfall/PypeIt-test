"""
Spectrograph-specific behavior on the dataset's raw files: finding the raw files;
identifying the detector era and its echelle archives.
"""
from pypeit_test.helpers.spectrographs import check_file_search
from pypeit_test.helpers.spectrographs import detector_and_echelle_archives


def test_find_raw_files(dataset):
    check_file_search(dataset, 7)


def test_era_archives(dataset):
    """
    The frame is identified as the e2v4Kx4K detector, and the echelle
    wavelength-calibration archives of that era are selected for it.
    """
    detector, archives = detector_and_echelle_archives(dataset, 'd2084.fits')
    assert detector == 'e2v4Kx4K', f'The detector is {detector}, not e2v4Kx4K'
    expected = [
        'shane_hamspec_e2v_angle_fits.fits', 'shane_hamspec_e2v_composite_arc.fits'
    ]
    assert archives == expected, f'The wrong archives were selected: {archives}'
