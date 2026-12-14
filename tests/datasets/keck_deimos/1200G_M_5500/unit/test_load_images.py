"""
Cosmic-ray detection with L.A.Cosmic on a processed raw frame.
"""
import numpy as np

from pypeit import utils
from pypeit.core import procimg
from pypeit.images import rawimage
from pypeit.par.pypeitpar import ProcessImagesPar
from pypeit.spectrographs.util import load_spectrograph


def test_lacosmic(dataset):
    spec = load_spectrograph('keck_deimos')
    par = ProcessImagesPar(use_biasimage=False, use_pixelflat=False, use_illumflat=False)
    img = rawimage.RawImage(dataset.raw_file('d0315_45929.fits'), spec, 1)
    pimg = img.process(par)
    test_img = pimg.image[:500,:500]
    test_var = utils.inverse(pimg.ivar[:500,:500])
    crmask = procimg.lacosmic(test_img, varframe=test_var, maxiter=1)
    assert np.sum(crmask) == 1240, f'L.A.Cosmic flagged {np.sum(crmask)} pixels, not 1240'

    _crmask = procimg.lacosmic(test_img, varframe=test_var, maxiter=2)
    assert np.sum(_crmask) > np.sum(crmask), 'A second iteration should find more cosmics'

    _crmask = procimg.lacosmic(test_img, saturation=6000., varframe=test_var, maxiter=1)
    assert np.sum(_crmask) < np.sum(crmask), 'Some pixels should be flagged as saturated'

    __crmask = procimg.lacosmic(
        test_img, saturation=np.full(test_img.shape, 6000.), varframe=test_var, maxiter=1
    )
    assert np.array_equal(__crmask, _crmask), (
        'A saturation array should give the same result as the same scalar'
    )
