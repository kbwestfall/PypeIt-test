r"""
The detector mosaic of the dataset's raw frame N20190205S0035: its parameters, written,
read and copied, and the mosaic image compared with the one DRAGONS builds.
"""
import numpy as np
from astropy.io import fits

from pypeit import dataPaths
from pypeit.core import mosaic
from pypeit.images.mosaic import Mosaic
from pypeit.images.rawimage import RawImage
from pypeit.spectrographs.util import load_spectrograph

RAW_FILE = 'N20190205S0035.fits'


def _mosaic_par(dataset):
    """
    Return the spectrograph and the parameters of the mosaic of detectors 1-3.
    """
    spec = load_spectrograph('gemini_gmos_north_ham')
    with fits.open(dataset.raw_file(RAW_FILE)) as hdu:
        return spec, spec.get_mosaic_par((1, 2, 3), hdu=hdu)


def test_io(dataset):
    _, msc = _mosaic_par(dataset)
    test_file = dataset.scratch / 'tmp_mosaic.fits'
    msc.to_file(str(test_file), overwrite=True)
    _msc = Mosaic.from_file(str(test_file))

    assert np.array_equal(msc.tform, _msc.tform), 'The transforms should survive'
    assert _msc.shape == msc.shape, 'The shape should survive'
    assert _msc.name == msc.name, 'The name should survive'
    assert len(_msc.detectors) == len(msc.detectors), 'The number of detectors should survive'
    assert _msc.detectors[0]['dataext'] == msc.detectors[0]['dataext'], (
        'The data extension should survive'
    )
    assert np.array_equal(_msc.detectors[1]['gain'], msc.detectors[1]['gain']), (
        'The gain should survive'
    )
    assert _msc.detectors[2]['binning'] == msc.detectors[2]['binning'], (
        'The binning should survive'
    )
    assert np.array_equal(_msc.detectors[1]['datasec'], msc.detectors[1]['datasec']), (
        'The data section should survive'
    )


def test_copy(dataset):
    _, msc = _mosaic_par(dataset)
    msc_copy = msc.copy()
    assert msc_copy is not msc, 'The copy should be a different object'
    assert msc_copy.shift is not msc.shift, 'The shifts should be copied'
    assert np.array_equal(msc_copy.shift, msc.shift), 'The copied shifts should be equal'
    assert len(msc_copy.detectors) == len(msc.detectors), (
        'The copy should have the same number of detectors'
    )
    for det_copy, det_orig in zip(msc_copy.detectors, msc.detectors):
        assert det_copy.det == det_orig.det, 'The detector numbers should match'
        assert det_copy is not det_orig, 'Each detector should be copied'
        assert det_copy.gain is not det_orig.gain, 'Each detector gain should be copied'


def test_gemini_gmos(dataset):
    """
    The mosaic image matches the one built by DRAGONS.

    The DRAGONS output was constructed as follows:

    .. code-block:: python

        from astropy.io import fits

        import astrodata
        from geminidr.gmos.lookups import geometry_conf
        from geminidr.gemini.lookups.keyword_comments import keyword_comments
        from gempy.gemini import gemini_tools
        from gempy.library import transform

        # Read in the data
        ad = astrodata.open(file)

        # There must be a better way to do this, but this converts the type
        # to float
        ad = ad * 1.

        # Trim it
        gemini_tools.trim_to_data_section(adinput=ad, keyword_comments=keyword_comments)

        # Add the transformation information
        transform.add_mosaic_wcs(ad, geometry_conf)

        # And perform the transformations to create the mosaic image.
        mosaic_dragons = transform.resample_from_wcs(ad, 'mosaic', order=0)[0].data

        fits.HDUList([fits.PrimaryHDU(data=mosaic_dragons.astype(np.uint16))]
                     ).writeto(dragons_file, overwrite=True)

    This reproduces the DRAGONS result exactly *for this case*, but not for some of the
    other setups: e.g., the red chip in the Gemini South datasets is slightly off; the
    mosaic images agree to ~1e-10 when the order is >0, but the nearest-grid-point
    results differ significantly, although the transformations are the same.
    """
    dragons_file = dataPaths.tests.get_file_path(
        'GN_HAM_R400_885_N20190205S0035_dragons_mosaic.fits'
    )
    spec, msc_par = _mosaic_par(dataset)
    imgs = []
    for det in (1, 2, 3):
        img = RawImage(dataset.raw_file(RAW_FILE), spec, det)
        img.trim()
        img.orient()
        imgs.append(img.image[0])
    mosaic_pypeit, _, _, _ = mosaic.build_image_mosaic(imgs, msc_par.tform)
    _mosaic_pypeit = np.fliplr(mosaic_pypeit.T).astype(np.uint16)
    with fits.open(dragons_file) as hdu:
        mosaic_dragons = hdu[0].data
    assert np.array_equal(mosaic_dragons, _mosaic_pypeit[1:,:-2]), (
        'The mosaic image should match the DRAGONS mosaic'
    )
