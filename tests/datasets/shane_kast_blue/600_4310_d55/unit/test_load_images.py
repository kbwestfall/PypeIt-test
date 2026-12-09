"""
Reading and processing raw frames.
"""
from pypeit.images import rawimage
from pypeit.spectrographs.util import load_spectrograph

from pypeit_test.helpers.images import grab_img


def test_load_image(dataset):
    img = grab_img(dataset, 'b1.fits.gz')
    assert img.image.shape == (1, 350, 2112), (
        'A raw Kast blue frame should be one 350 x 2112 image'
    )


def test_instantiate(dataset):
    one_file = dataset.find_all('b1?.fits*', directory=dataset.raw_dir)[0]
    raw_image = rawimage.RawImage(one_file, load_spectrograph('shane_kast_blue'), 1)
    assert raw_image.image.shape == (1, 350, 2112), 'Wrong shape'


def test_continuum_subtraction(dataset):
    spectrograph = load_spectrograph('shane_kast_blue')
    raw_image = rawimage.RawImage(dataset.raw_file('b1.fits.gz'), spectrograph, 1)
    defpar = spectrograph.default_pypeit_par()['calibrations']['arcframe']['process']
    defpar['subtract_continuum'] = True
    raw_image.par = defpar
    raw_image.subtract_continuum(force=True)
    assert raw_image.steps['subtract_continuum'], 'The continuum should have been subtracted'
