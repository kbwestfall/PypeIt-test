"""
Processing a near-IR science frame and its background frame, and differencing them.
"""
import numpy as np

from pypeit import flatfield
from pypeit.images import buildimage
from pypeit.images import pypeitimage
from pypeit.spectrographs.util import load_spectrograph


def test_proc_diff(dataset):
    spectrograph = load_spectrograph('keck_nires')
    bpm = np.zeros((2048, 1024), dtype=int)
    flat_images = flatfield.FlatImages(pixelflat_norm=np.ones(bpm.shape, dtype=float))
    par = spectrograph.default_pypeit_par()['scienceframe']
    par['process']['use_illumflat'] = False
    par['process']['use_specillum'] = False
    sci_img = buildimage.buildimage_fromlist(
        spectrograph, 1, par, [str(dataset.raw_file('s190519_0060.fits'))], bias=None, bpm=bpm,
        flatimages=flat_images
    )
    bg_img = buildimage.buildimage_fromlist(
        spectrograph, 1, par, [str(dataset.raw_file('s190519_0059.fits'))], bias=None, bpm=bpm,
        flatimages=flat_images
    )
    diff = sci_img.sub(bg_img)
    assert isinstance(diff, pypeitimage.PypeItImage), (
        'The difference of two processed images should be an image'
    )
