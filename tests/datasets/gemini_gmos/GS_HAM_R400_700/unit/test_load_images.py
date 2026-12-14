"""
Reading the dataset's raw frames.
"""
from pypeit_test.helpers.images import grab_img


def test_load_image(dataset):
    img = grab_img(dataset, 'S20181005S0086.fits.gz', spectrograph='gemini_gmos_south_ham')
    assert img.image.ndim == 3, (
        'A raw frame should be read as a stack of detector images, not '
        f'{img.image.shape}'
    )
