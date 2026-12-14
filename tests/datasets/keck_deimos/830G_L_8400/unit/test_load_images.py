"""
Reading the dataset's raw frames, and subtracting the overscan and trimming one.
"""
import numpy as np

from pypeit.images import rawimage
from pypeit.spectrographs.util import load_spectrograph

from pypeit_test.helpers.images import grab_img


def test_load_image(dataset):
    img = grab_img(dataset, 'd0914_0014.fits.gz')
    assert img.image.ndim == 3, (
        'A raw frame should be read as a stack of detector images, not '
        f'{img.image.shape}'
    )


def test_instantiate(dataset):
    raw_image = grab_img(dataset, 'd0914_0014.fits.gz', det=3)
    assert raw_image.datasec_img.shape == (1, 4096, 2128), (
        f'The data-section image of detector 3 should be (1, 4096, 2128), not '
        f'{raw_image.datasec_img.shape}'
    )


def test_overscan_subtract(dataset):
    spectrograph = load_spectrograph('keck_deimos')
    raw_image = rawimage.RawImage(dataset.raw_file('d0914_0014.fits.gz'), spectrograph, 3)
    raw_image.par = spectrograph.default_pypeit_par()['scienceframe']['process']
    pre_sub = raw_image.image.copy()
    raw_image.subtract_overscan()
    oscan = np.median(pre_sub - raw_image.image)
    assert np.isclose(oscan, 1001.2, rtol=0.01), (
        f'The median overscan of detector 3 should be about 1001.2, not {oscan}'
    )
    raw_image.trim()
    assert raw_image.steps['subtract_overscan'], 'The overscan subtraction should be recorded'
    assert raw_image.steps['trim'], 'The trimming should be recorded'
    assert raw_image.image.shape == (1, 4096, 2048), (
        f'The trimmed image should be (1, 4096, 2048), not {raw_image.image.shape}'
    )
