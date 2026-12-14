"""
Reading the slit-mask design from a raw file, and mapping the slits onto the detectors
with the DEIMOS optical model.
"""
import numpy as np

from pypeit.spectrographs.keck_deimos import KeckDEIMOSSpectrograph

RAW_FILE = 'DE.20100913.22358.fits.gz'


def test_deimos_slitmask(dataset):
    spectrograph = KeckDEIMOSSpectrograph()
    spectrograph.get_slitmask(str(dataset.raw_file(RAW_FILE)))
    nslits = spectrograph.slitmask.nslits
    assert nslits == 106, f'Read {nslits} slits, not 106'


def test_deimos_mask_coordinates(dataset):
    raw_file = str(dataset.raw_file(RAW_FILE))
    spec = KeckDEIMOSSpectrograph()
    spec.get_grating(raw_file)
    spec.get_amapbmap(raw_file)
    spec.get_slitmask(raw_file)
    assert np.isclose(spec.grating.central_wave, 8500.0078125), (
        f'The central wavelength should be 8500.0078125, not {spec.grating.central_wave}'
    )
    # The chip and pixel coordinates (1-indexed) at the central wavelength
    _, _, ccd, xpix, ypix = spec.mask_to_pixel_coordinates(
        x=spec.slitmask.center[:,0], y=spec.slitmask.center[:,1],
        wave=spec.grating.central_wave
    )
    assert ccd[0] == 6, f'The first slit should be on chip 6, not {ccd[0]}'
    assert np.isclose(xpix[0], 604.5558558898638), f'Incorrect x coordinate: {xpix[0]}'
    assert np.isclose(ypix[0], 362.1307486284081), f'Incorrect y coordinate: {ypix[0]}'


def test_deimos_ccd_slits(dataset):
    raw_file = str(dataset.raw_file(RAW_FILE))
    spec = KeckDEIMOSSpectrograph()
    spec.get_grating(raw_file)
    _, _, ccd, _, _ = spec.mask_to_pixel_coordinates(
        filename=raw_file, wave=spec.grating.central_wave
    )
    assert np.sum(ccd < 1) == 4, 'Should find 4 slits off all chips at the central wavelength'
    ccds_with_slits, n_per_ccd = np.unique(ccd, return_counts=True)
    assert len(set(np.arange(8) + 1) - set(ccds_with_slits)) == 0, (
        'Should find slits on all chips'
    )
    assert np.sum(n_per_ccd) == 106, 'Should return coordinates for all 106 slits'
    assert n_per_ccd[1] == 14, f'Chip 1 should have 14 slits, not {n_per_ccd[1]}'
