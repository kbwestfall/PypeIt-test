"""
Helpers for tests of the slit-mask design matching: assigning the mask-design objects
to the extracted spectra, and adding the objects that weren't detected.
"""
from astropy.io import fits

from pypeit import edgetrace
from pypeit import slittrace
from pypeit import specobjs
from pypeit.images import buildimage
from pypeit.spectrographs.util import load_spectrograph


def strip_maskdef_info(sobjs):
    """
    Remove what the slit-mask matching added to a set of spectra.

    The spectra extracted only because the mask design predicted them
    (``MASKDEF_EXTRACT``) are removed, and the design information of the others
    (``MASKDEF_ID``, ``MASKDEF_OBJNAME``, ``RA``, ``DEC``, ``MASKDEF_EXTRACT``) is set to
    None.

    Parameters
    ----------
    sobjs : pypeit.specobjs.SpecObjs
        The spectra; changed in place.

    Returns
    -------
    pypeit.specobjs.SpecObjs
        The same spectra.
    """
    remove = []
    for i, sobj in enumerate(sobjs):
        if sobj.MASKDEF_EXTRACT:
            remove.append(i)
            continue
        sobj.MASKDEF_ID = None
        sobj.MASKDEF_OBJNAME = None
        sobj.RA = None
        sobj.DEC = None
        sobj.MASKDEF_EXTRACT = None
    sobjs.remove_sobj(remove)
    return sobjs


def detector_platescale(instrument, det, raw_file):
    """
    Return a detector's plate scale, read for one raw file.

    Parameters
    ----------
    instrument : pypeit.spectrographs.spectrograph.Spectrograph
        The spectrograph.
    det : int
        The detector.
    raw_file : str
        The raw file.

    Returns
    -------
    float
        The plate scale, in arcsec per pixel.
    """
    with fits.open(raw_file) as hdul:
        return instrument.get_detector_par(det, hdu=hdul)['platescale']


def recover_maskdef_info(dataset, spectrograph, det, flat_files, spec1d, dither_off=None):
    """
    Match a reduction's spectra to the slit-mask design again, from scratch.

    The slits are traced anew from the flats, the design information is stripped from
    the spectra of ``spec1d`` (:func:`strip_maskdef_info`), and PypeIt's matching then
    assigns the design objects and adds the undetected ones.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    spectrograph : str
        The spectrograph.
    det : int
        The detector.
    flat_files : list of str
        The raw trace flats, relative to the dataset's raw-data directory.
    spec1d : str
        The ``spec1d`` file, or a pattern matching one, relative to the products.
    dither_off : float, optional
        The dither offset of the exposure, in arcsec.

    Returns
    -------
    pypeit.specobjs.SpecObjs
        The spectra with the recovered design information.
    """
    instrument = load_spectrograph(spectrograph)
    par = instrument.default_pypeit_par()
    trace_image = buildimage.buildimage_fromlist(
        instrument, det, par['calibrations']['traceframe'],
        [str(dataset.raw_file(f)) for f in flat_files]
    )
    par = instrument.config_specific_par(trace_image.files[0])
    edges = edgetrace.EdgeTraceSet(
        trace_image, instrument, par['calibrations']['slitedges'], auto=True
    )
    slits = edges.get_slits()
    platescale = detector_platescale(instrument, det, slits.maskfile)

    sobjs = strip_maskdef_info(
        specobjs.SpecObjs.from_fitsfile(dataset.find_one(spec1d))
    )
    calib_slits = slittrace.get_maskdef_objpos_offset_alldets(
        sobjs, [slits], [None], [platescale], par['calibrations']['slitedges']['det_buffer'],
        par['reduce']['slitmask'], dither_off=dither_off
    )
    calib_slits = slittrace.average_maskdef_offset(
        calib_slits, platescale, instrument.list_detectors()
    )
    return slittrace.assign_addobjs_alldets(
        sobjs, calib_slits, [None], [platescale], par['reduce']['slitmask'],
        par['reduce']['findobj']['find_fwhm']
    )
