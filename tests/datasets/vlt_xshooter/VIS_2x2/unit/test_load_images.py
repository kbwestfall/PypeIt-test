"""
Reading the dataset's raw frames.
"""
from pypeit_test.helpers.images import grab_img


def test_load_image(dataset):
    img = grab_img(
        dataset, 'XSHOO.2016-10-08T00:51:04.703.fits.gz', spectrograph='vlt_xshooter_vis'
    )
    assert img.image.ndim == 3, (
        'A raw frame should be read as a stack of detector images, not '
        f'{img.image.shape}'
    )
