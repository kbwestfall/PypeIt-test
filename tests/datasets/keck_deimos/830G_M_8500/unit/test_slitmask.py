"""
Reading the slit-mask design from a raw file.
"""
from pypeit.spectrographs.keck_deimos import KeckDEIMOSSpectrograph


def test_deimos_slitmask(dataset):
    spectrograph = KeckDEIMOSSpectrograph()
    spectrograph.get_slitmask(str(dataset.raw_file('DE.20100913.22358.fits.gz')))
    nslits = spectrograph.slitmask.nslits
    assert nslits == 106, f'Read {nslits} slits, not 106'
