"""
Helpers for tests of the scattered-light model.

The model is checked off the slits, where all the light is scattered: there, the
relative residual between the measured scattered light and the model must be centered
on zero and small.
"""
import numpy as np

from pypeit import edgetrace
from pypeit import scattlight
from pypeit.core import scattlight as core_scattlight


def residual_stats(raw, model, offslit):
    """
    Return the median and the robust standard deviation of the relative residual of a
    scattered-light model, off the slits.

    Parameters
    ----------
    raw : numpy.ndarray
        The measured scattered light.
    model : numpy.ndarray
        The model.
    offslit : numpy.ndarray
        Boolean array selecting the pixels off the slits.

    Returns
    -------
    tuple
        The median and the standard deviation estimated from the median absolute
        deviation (1.4826 times the MAD).
    """
    resid = ((raw - model) / model)[offslit]
    median = np.median(resid)
    return median, 1.4826 * np.median(np.abs(resid - median))


def check_residual_stats(median, std, tol, what):
    """
    Check the statistics of a scattered-light model's residuals: the median must be
    within one standard deviation of zero, and the standard deviation below ``tol``.

    Parameters
    ----------
    median, std : float
        The median and robust standard deviation, from :func:`residual_stats`.
    tol : float
        The largest allowed standard deviation, as a fraction of the model.
    what : str
        What is checked, for the assertion messages.
    """
    assert np.abs(median) < std, (
        f'{what}: the median residual {median:.4f} is not within one standard deviation '
        f'({std:.4f}) of zero'
    )
    assert std < tol, (
        f'{what}: the residuals\' standard deviation {std:.4f} is not below {tol}'
    )


def check_scattlight(
    dataset, par, tol=0.1, scattlight_file='Calibrations/ScatteredLight_A_0_DET01.fits.gz',
    edges_file='Calibrations/Edges_A_0_DET01.fits.gz'
):
    """
    Check a dataset's scattered-light model against the light measured off the slits.

    The pixels off the slits are those outside the slits padded by the fine-correction
    pad, excluding the inter-slit regions the parameters mask
    (``[scienceframe][process][scattlight]``, ``finecorr_pad`` and ``finecorr_mask``).

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    par : pypeit.par.pypeitpar.PypeItPar
        The parameters that set the off-slit pixels.
    tol : float, optional
        The largest allowed standard deviation of the relative residuals.
    scattlight_file, edges_file : str, optional
        The scattered-light and edge-trace calibration files, in the products
        directory.
    """
    frame = scattlight.ScatteredLight.from_file(str(dataset.product(scattlight_file)))
    slits = edgetrace.EdgeTraceSet.from_file(str(dataset.product(edges_file))).get_slits()

    left, right, _ = slits.select_edges(flexure=None)
    centrace = 0.5 * (left + right)
    finecorr = par['scienceframe']['process']['scattlight']
    pad = finecorr['finecorr_pad'] // slits.binspat
    offslit = slits.slit_img(pad=pad, flexure=None) == -1
    offslit = core_scattlight.mask_slit_regions(
        offslit, centrace, mask_regions=finecorr['finecorr_mask']
    )
    median, std = residual_stats(frame.scattlight_raw, frame.scattlight_model, offslit)
    check_residual_stats(median, std, tol, f'{dataset.name} scattered light')
