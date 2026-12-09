"""
The tilts: reading them, rebuilding them with a flexure offset, and fitting them again.
"""
import numpy as np

from pypeit import slittrace
from pypeit import wavetilts
from pypeit.images import buildimage
from pypeit.par import pypeitpar
from pypeit.spectrographs.util import load_spectrograph


def _slits(dataset):
    return slittrace.SlitTraceSet.from_file(
        dataset.product('Calibrations/Slits_A_0_DET01.fits.gz')
    )


def _tilts(dataset):
    return wavetilts.WaveTilts.from_file(dataset.product('Calibrations/Tilts_A_0_DET01.fits'))


def test_instantiate_from_calib(dataset):
    slits = _slits(dataset)
    tilts = _tilts(dataset).fit2tiltimg(slits.slit_img())
    assert isinstance(tilts, np.ndarray), 'The tilt image should be an array'


def test_flexure(dataset):
    """
    Rebuild the tilts with a flexure offset.
    """
    flexure = 1.
    slitmask = _slits(dataset).slit_img(flexure=flexure)
    new_tilts = _tilts(dataset).fit2tiltimg(slitmask, flexure=flexure)
    assert new_tilts.shape == slitmask.shape, (
        'The shifted tilt image should match the slit image'
    )


def test_run(dataset):
    mstilt = buildimage.TiltImage.from_file(
        dataset.product('Calibrations/Tiltimg_A_0_DET01.fits')
    )
    slits = _slits(dataset)
    build = wavetilts.BuildWaveTilts(
        mstilt, slits, load_spectrograph('shane_kast_blue'), pypeitpar.WaveTiltsPar(),
        pypeitpar.WavelengthSolutionPar(), det=1
    )
    wave_tilts = build.run(doqa=False)
    assert isinstance(wave_tilts.fit2tiltimg(slits.slit_img()), np.ndarray), (
        'The refit tilts should give a tilt image'
    )
