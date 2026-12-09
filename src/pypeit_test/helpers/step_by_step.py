"""
Helpers for tests comparing a step-by-step reduction with the full reduction.

The ``step_by_step`` step reduces science frames one stage at a time
(``pypeit_reduce_by_step``) into ``<products>/step_by_step``; the tests check that the
result agrees with the full reduction.
"""
import numpy as np

from pypeit import spec2dobj
from pypeit import specobjs


def float_tolerance(array1, array2, min_tolerance=16):
    r"""
    Return the smallest relative tolerance within which two arrays agree.

    Parameters
    ----------
    array1, array2 : array-like or None
        The arrays.  NaN values (computational errors in either reduction) are equal
        only where both arrays have them.
    min_tolerance : int, optional
        The smallest tolerance tried is ``10**-min_tolerance``.

    Returns
    -------
    float
        The first of :math:`10^{-16}, 10^{-15}, \ldots, 1` within which the arrays are
        :func:`numpy.allclose`; 0 if both are None; infinity if only one is None, if
        their shapes differ, or if they differ by more than a relative tolerance of 1.
    """
    if array1 is None and array2 is None:
        return 0.
    if array1 is None or array2 is None:
        return np.inf
    array1 = np.asarray(array1, dtype=float)
    array2 = np.asarray(array2, dtype=float)
    if array1.shape != array2.shape:
        return np.inf
    for i in range(min_tolerance, -1, -1):
        rtol = 10.**(-i)
        if np.allclose(array1, array2, rtol=rtol, equal_nan=True):
            return rtol
    return np.inf


def check_arrays_agree(full, by_steps, what, max_tolerance=0.1):
    """
    Check that an array from the step-by-step reduction agrees with the full one.

    Parameters
    ----------
    full, by_steps : array-like or None
        The arrays from the full and the step-by-step reduction.
    what : str
        What the arrays are, for the failure message.
    max_tolerance : float, optional
        The largest acceptable relative tolerance (see :func:`float_tolerance`).

    Raises
    ------
    AssertionError
        Raised if the arrays don't agree within ``max_tolerance``.
    """
    tol = float_tolerance(full, by_steps)
    assert tol <= max_tolerance, (
        f'{what} differs between the full and the step-by-step reduction (relative '
        f'tolerance {tol}, allowed {max_tolerance})'
    )


def check_spec1d_agree(full, by_steps, det, what, max_tolerance=0.1):
    """
    Check that the spectra extracted on one detector agree between the full and the
    step-by-step reduction.

    The two must extract the same number of objects.  For each object of the full
    reduction found once (by name) in the step-by-step one, the boxcar and optimal
    counts and wavelengths must agree; an object found zero or more than once is
    reported and skipped.

    Parameters
    ----------
    full, by_steps : pypeit.specobjs.SpecObjs
        The spectra from the full and the step-by-step reduction.
    det : str
        The detector or mosaic name, e.g. ``DET01``.
    what : str
        What is compared, for the failure messages.
    max_tolerance : float, optional
        The largest acceptable relative tolerance (see :func:`float_tolerance`).

    Raises
    ------
    AssertionError
        Raised if the number of objects or any compared array differs.
    """
    full_det = full[full.DET == det]
    by_steps_det = by_steps[by_steps.DET == det]
    assert len(full_det) == len(by_steps_det), (
        f'{what}: the full reduction extracted {len(full_det)} object(s) on {det}, the '
        f'step-by-step reduction {len(by_steps_det)}'
    )
    for full_sobj in full_det:
        match = by_steps_det.NAME == full_sobj.NAME
        if np.sum(match) != 1:
            print(
                f'{what}: {full_sobj.NAME} is in the step-by-step reduction '
                f'{np.sum(match)} times; not compared'
            )
            continue
        by_steps_sobj = by_steps_det[match][0]
        for field in ['BOX_COUNTS', 'BOX_WAVE', 'OPT_COUNTS', 'OPT_WAVE']:
            check_arrays_agree(
                full_sobj[field], by_steps_sobj[field], f'{what}: {full_sobj.NAME} {field}',
                max_tolerance=max_tolerance
            )


def compare_science_frames(dataset, frame, det, max_tolerance=0.1):
    """
    Check that the step-by-step reduction of a science frame agrees with the full one.

    Compares the processed science image (``sciimg``) of the ``spec2d`` files and the
    extracted spectra of the ``spec1d`` files.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    frame : str
        The start of the science frame's file name, e.g. ``b24``.
    det : str
        The detector or mosaic name, e.g. ``DET01``.
    max_tolerance : float, optional
        The largest acceptable relative tolerance (see :func:`float_tolerance`).
    """
    full_dir = dataset.products_dir / 'Science'
    by_steps_dir = dataset.products_dir / 'step_by_step' / 'Science'
    what = f'{dataset.name} {frame} {det}'

    full_spec2d = dataset.find_one(f'spec2d_{frame}*', directory=full_dir)
    by_steps_spec2d = dataset.find_one(f'spec2d_{frame}*', directory=by_steps_dir)
    check_arrays_agree(
        spec2dobj.Spec2DObj.from_file(full_spec2d, detname=det).sciimg,
        spec2dobj.Spec2DObj.from_file(by_steps_spec2d, detname=det).sciimg,
        f'{what} sciimg', max_tolerance=max_tolerance
    )

    full_spec1d = dataset.find_one(f'spec1d_{frame}*.fits', directory=full_dir)
    by_steps_spec1d = dataset.find_one(f'spec1d_{frame}*.fits', directory=by_steps_dir)
    check_spec1d_agree(
        specobjs.SpecObjs.from_fitsfile(full_spec1d),
        specobjs.SpecObjs.from_fitsfile(by_steps_spec1d), det, what,
        max_tolerance=max_tolerance
    )
