"""
Helpers for tests of the slit-mask design matching: tracing the slits of a dataset's
flats, assigning the mask-design objects to the extracted spectra, and adding the
objects that weren't detected.
"""
import numpy as np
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


def check_maskdef_objects(dataset, spec1d, objnames):
    """
    Check that the slit-mask design was read and used in a reduction: its spectra
    carry slit-mask IDs, and the named design objects are among them.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    spec1d : str
        The spec1d file, or a pattern matching exactly one, relative to the products
        directory.
    objnames : list of str
        The design object names (``MASKDEF_OBJNAME``) that must be found.

    Returns
    -------
    pypeit.specobjs.SpecObjs
        The spectra, for further checks.
    """
    spec1d_file = dataset.find_one(spec1d)
    sobjs = specobjs.SpecObjs.from_fitsfile(spec1d_file)
    what = f'{dataset.name} {spec1d_file.name}'
    assert len(sobjs.MASKDEF_ID) > 0, f'{what}: no spectrum has a slit-mask ID'
    missing = [name for name in objnames if name not in sobjs.MASKDEF_OBJNAME]
    assert len(missing) == 0, f'{what}: slit-mask object(s) {missing} not found'
    return sobjs


def trace_slit_edges(dataset, spectrograph, det, flat_files, auto=True):
    """
    Combine a dataset's raw flats into a trace image and trace the slit edges.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    spectrograph : str
        The spectrograph.
    det : int
        The detector.
    flat_files : list of str
        The raw flats, relative to the dataset's raw-data directory.
    auto : bool, optional
        Run the whole edge tracing, including the slit-mask matching.  If False, the
        edges are only initialized; see :func:`refine_slit_edges`.

    Returns
    -------
    pypeit.edgetrace.EdgeTraceSet
        The edges, traced with the spectrograph's configuration-specific parameters.
    """
    instrument = load_spectrograph(spectrograph)
    par = instrument.default_pypeit_par()
    trace_image = buildimage.buildimage_fromlist(
        instrument, det, par['calibrations']['traceframe'],
        [str(dataset.raw_file(f)) for f in flat_files]
    )
    par = instrument.config_specific_par(trace_image.files[0])
    return edgetrace.EdgeTraceSet(
        trace_image, instrument, par['calibrations']['slitedges'], auto=auto
    )


def refine_slit_edges(edges):
    """
    Run the steps of the automatic edge tracing that precede the slit-mask matching.

    The steps are those of :class:`~pypeit.edgetrace.EdgeTraceSet` with ``auto=True``,
    up to the PCA refinement: the initial trace, the centroid and fit refinements, the
    merging of traces, and, if the PCA decomposition is possible, the PCA and peak
    refinements.

    Parameters
    ----------
    edges : pypeit.edgetrace.EdgeTraceSet
        The edges, initialized with ``auto=False``; changed in place.

    Returns
    -------
    pypeit.edgetrace.EdgeTraceSet
        The same edges.
    """
    edges.initial_trace()
    if not edges.is_empty:
        edges.centroid_refine()
    if not edges.is_empty:
        edges.fit_refine()
        edges.merge_traces()
    if edges.par['auto_pca'] and edges.can_pca():
        edges.pca_refine()
        edges.peak_refine(rebuild_pca=True)
    return edges


def check_slitmask_design(dataset, filename, det, nslits, spectrograph=None):
    """
    Check the slit-mask design read from a raw file: the number of slits, their IDs
    (1 to the number of slits), and the shape of their corner coordinates.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    filename : str
        The raw file, relative to the dataset's raw-data directory.
    det : int
        The detector.
    nslits : int
        The expected number of slits.
    spectrograph : str, optional
        The PypeIt spectrograph; defaults to the dataset's instrument.

    Raises
    ------
    AssertionError
        Raised if the design differs.
    """
    spec = load_spectrograph(dataset.instrument if spectrograph is None else spectrograph)
    slits = spec.get_slitmask(dataset.raw_file(filename), det=det)
    what = f'{filename}, detector {det}'
    assert slits.nslits == nslits, f'{what}: read {slits.nslits} slits, not {nslits}'
    assert np.array_equal(slits.slitid, np.arange(nslits) + 1), (
        f'{what}: the slit IDs should run from 1 to {nslits}'
    )
    assert slits.corners.shape == (nslits, 4, 2), (
        f'{what}: the slit corners should be ({nslits}, 4, 2), not {slits.corners.shape}'
    )
