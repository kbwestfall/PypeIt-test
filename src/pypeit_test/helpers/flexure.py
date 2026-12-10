"""
Helpers for tests of the flexure corrections.
"""
import numpy as np

from pypeit import inputfiles
from pypeit import spec2dobj


def check_spat_flexure_par(par, sigdetect, maxlag, what):
    """
    Check that a reduction's parameters turn on the spatial flexure correction of the
    science frames, with the given detection threshold and maximum lag.

    Parameters
    ----------
    par : pypeit.par.pypeitpar.PypeItPar
        The reduction's parameters.
    sigdetect : float
        The expected ``spat_flexure_sigdetect``.
    maxlag : int
        The expected ``spat_flexure_maxlag``.
    what : str
        What is checked, for the assertion messages.
    """
    process = par['scienceframe']['process']
    assert process['spat_flexure_correct'] is True, (
        f'{what}: the spatial flexure correction should be on'
    )
    assert process['spat_flexure_sigdetect'] == sigdetect, (
        f'{what}: spat_flexure_sigdetect is {process["spat_flexure_sigdetect"]}, not '
        f'{sigdetect}'
    )
    assert process['spat_flexure_maxlag'] == maxlag, (
        f'{what}: spat_flexure_maxlag is {process["spat_flexure_maxlag"]}, not {maxlag}'
    )


def check_spat_flexure_shifts(shifts, maxlag, expected, what, atol=1.5):
    """
    Check the spatial flexure shifts measured for a set of science frames.

    Each shift must have been measured, must be below the maximum lag, and must be
    within ``atol`` pixels of the expected shift.

    Parameters
    ----------
    shifts : list
        The shift measured for each frame, in pixels; None if none was measured.
    maxlag : int
        The maximum lag of the flexure search, in pixels.
    expected : float
        The expected shift, in pixels.
    what : str
        What is checked, for the assertion messages.
    atol : float, optional
        The tolerance on the expected shift, in pixels.
    """
    assert len(shifts) > 0, f'{what}: no science frames'
    missing = sum(shift is None for shift in shifts)
    assert missing == 0, f'{what}: {missing} frame(s) have no spatial flexure shift'
    shifts = np.array(shifts, dtype=float)
    assert np.all(shifts < maxlag), (
        f'{what}: spatial flexure shifts {shifts} are not all below the maximum lag {maxlag}'
    )
    assert np.all(np.isclose(shifts, expected, atol=atol)), (
        f'{what}: spatial flexure shifts {shifts} are not all within {atol} pixels of '
        f'{expected}'
    )


def check_spat_flexure_science(
    dataset, pypeit_file, det, sigdetect, maxlag, expected, atol=1.5
):
    """
    Check the spatial flexure correction of a dataset's science frames.

    The reduction's ``.pypeit`` file must turn on the correction with the given
    parameters (:func:`check_spat_flexure_par`), and the shift recorded in every spec2d
    file must agree with the expected one (:func:`check_spat_flexure_shifts`).

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    pypeit_file : str
        The name of the reduction's ``.pypeit`` file, in the products directory.
    det : str
        The detector or mosaic whose shift is read, e.g. ``'DET01'``.
    sigdetect : float
        The expected ``spat_flexure_sigdetect``.
    maxlag : int
        The expected ``spat_flexure_maxlag``.
    expected : float
        The expected shift, in pixels.
    atol : float, optional
        The tolerance on the expected shift, in pixels.
    """
    pypeit_file = dataset.product(pypeit_file)
    _, par, _ = inputfiles.PypeItFile.from_file(str(pypeit_file)).get_pypeitpar()
    check_spat_flexure_par(par, sigdetect, maxlag, f'{dataset.name} {pypeit_file.name}')
    shifts = [
        spec2dobj.Spec2DObj.from_file(spec2d_file, det).sci_spat_flexure
        for spec2d_file in dataset.find_all('spec2d*.fits', directory='Science')
    ]
    check_spat_flexure_shifts(shifts, maxlag, expected, f'{dataset.name} {det}', atol=atol)
