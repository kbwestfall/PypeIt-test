"""
Helpers for tests that reducing with several CPUs changes nothing that matters.

PypeIt distributes the calibration build, the science-image processing and the
extraction over one worker process per detector when ``[rdx] ncpu > 1``.  The
checks here compare such a reduction with the serial one.

.. note::

    These tests deliberately do **not** require bit-identical products, even
    though detector parallelism is designed to be exact.  PypeIt is currently
    not reproducible run-to-run on multi-slit data at all: edge centroiding
    returns a value differing by one float32 ULP from bit-identical input, and
    the sigma-clipped iterative fits downstream amplify that into visibly
    different sky models.  See `Issue 2208`_.  Two *serial* runs of a multi-slit
    setup differ by as much as a serial/parallel pair does, so an exact comparison
    here would be a test of that bug rather than of the parallelism.

    What *is* asserted here is chosen by measurement rather than by guesswork.
    The structural properties are asserted exactly, because they are what the
    parallelism could plausibly break -- a dropped detector, a reordered object
    list, a missing extension -- and they do not depend on floating-point noise.
    The numerical comparisons are restricted to the quantities measured to be
    robust against `Issue 2208`_, for which the serial/parallel difference is
    the same size as the serial/serial difference:

    ========================  ==================  =================
    quantity                  serial vs. serial   serial vs. ncpu 2
    ========================  ==================  =================
    ``spec1d`` ``OPT_WAVE``   2.103e-05           2.103e-05
    ``spec2d`` ``WAVEIMG``    1.114e-10           1.318e-10
    ``spec2d`` ``TILTS``      2.129e-05           1.702e-05
    ``spec2d`` ``SCIIMG``     3.687e-07           1.192e-07
    ========================  ==================  =================

    These validate that every detector received the right calibrations and the
    right slice of the payload, which is what detector parallelism could get
    wrong; misrouting would change them by order unity, not by 1e-5.

    The flux-like arrays (``OPT_COUNTS``, ``SKYMODEL``, ``OBJMODEL``) cannot be
    compared numerically at all while `Issue 2208`_ stands: two *serial* runs of
    a multi-slit setup differ by up to **350 sigma** in ``OPT_COUNTS``, so any threshold
    loose enough to pass would be far too loose to catch a real bug.  They are
    covered by :func:`check_flux_arrays_identical`, whose tests are marked
    ``xfail``; they will start passing -- and should then be un-marked -- once
    `Issue 2208`_ is fixed.

.. _Issue 2208: https://github.com/pypeit/PypeIt/issues/2208

The serial reduction is the dataset's ``reduce`` step, and the parallel one its
``ncpu`` step, which writes into the ``ncpu`` subdirectory of the products
directory.
"""
import numpy as np
from astropy.io import fits

from pypeit import specobjs

#: Quantile of the relative-difference distribution that is compared; see
#: :func:`rel_quantile` for why this is not a maximum.
QUANTILE = 0.999

#: Tolerance on that quantile.  The largest value measured across the three datasets
#: reduced with ``--ncpu`` is 8.2e-05 (``DET07-IVARRAW`` on
#: ``keck_deimos/830G_M_8500``), and a genuine misrouting bug would show up at order
#: unity, so 1e-3 sits an order of magnitude above the noise and four below a real
#: failure.
RTOL = 1e-3

#: Permitted change in an array's non-zero count; see :func:`nonzero_delta`.  A
#: handful of slit-edge pixels may move (Issue 2208); a zeroed slit would not be
#: anywhere near this small.
MAX_NONZERO_DELTA = 64


def parallel_file(dataset, serial_file):
    """
    Return the file of the ``--ncpu`` reduction that corresponds to one of the serial
    reduction.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    serial_file : pathlib.Path
        A file in the serial reduction's ``Science`` directory.

    Returns
    -------
    pathlib.Path
        The file of the same name in ``ncpu/Science``.

    Raises
    ------
    AssertionError
        Raised if the ``--ncpu`` reduction didn't write it.
    """
    path = dataset.check_path(dataset.products_dir / 'ncpu' / 'Science' / serial_file.name)
    assert path.is_file(), f'{dataset.name}: the --ncpu reduction did not write {path.name}'
    return path


def rel_quantile(a, b, q=QUANTILE):
    """
    A high quantile of the relative difference between two arrays.

    A *maximum* is the wrong statistic for these comparisons.  Issue 2208 can shift
    a slit edge by a fraction of a pixel, which moves a single pixel in or out of the
    illuminated region; that pixel is then zero in one reduction and finite in the
    other, giving a relative difference of exactly 1.0 and dominating the maximum no
    matter how well the other eight million pixels agree.  Measured on
    ``keck_deimos/830G_M_8500``, DET07 has exactly one such pixel in ``WAVEIMG`` and
    ``TILTS``, while DET03 has none.

    A high quantile ignores that handful of boundary pixels and still catches
    anything real: a detector reduced with the wrong calibrations, or a payload
    delivered to the wrong worker, disagrees across essentially the whole array, so
    its quantile is of order unity rather than the 1e-4 seen here.
    :func:`nonzero_delta` covers the complementary case of a region being zeroed
    wholesale.

    Parameters
    ----------
    a, b : numpy.ndarray
        The arrays to compare.
    q : float, optional
        The quantile.

    Returns
    -------
    float
        The quantile of the relative difference, or ``inf`` if the shapes differ.
    """
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if a.shape != b.shape:
        return np.inf
    scale = np.maximum(np.abs(a), np.abs(b))
    good = np.isfinite(a) & np.isfinite(b) & (scale > 0)
    if not np.any(good):
        return 0.
    return float(np.quantile(np.abs(a[good] - b[good]) / scale[good], q))


def nonzero_delta(a, b):
    """
    Difference in the number of non-zero elements between two arrays.

    Guards the blind spot of :func:`rel_quantile`: if a whole slit or detector were
    zeroed out, most pixels would agree trivially (zero against zero) and the
    quantile would stay small, but the non-zero count would move sharply.

    Parameters
    ----------
    a, b : numpy.ndarray
        The arrays to compare.

    Returns
    -------
    int
        The absolute difference in the non-zero counts.
    """
    return int(abs(np.count_nonzero(np.asarray(a)) - np.count_nonzero(np.asarray(b))))


def check_same_detectors(dataset):
    """
    Check that both reductions cover the same detectors, and more than one.

    This is the regression for the bug where a detector whose calibrations failed
    was removed from the detector list *while that list was being iterated*, so the
    following detector was silently skipped; that bug would leave one missing here.
    Asserted exactly: it does not depend on floating-point noise.

    It also guards against the test itself going vacuous.  A dataset whose
    ``.pypeit`` file selects a single detector or a single mosaic -- note that
    ``detnum = (3,7)`` is one *mosaic* while ``detnum = 3,7`` is two detectors --
    gives the reduction nothing to distribute, so ``--ncpu 2`` would quietly be a
    no-op and every other check here would pass without testing anything.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    """
    serial_file = dataset.find_all('Science/spec2d_*.fits')[0]
    dets = {}
    for label, path in [('serial', serial_file), ('--ncpu', parallel_file(dataset, serial_file))]:
        with fits.open(path) as hdu:
            dets[label] = sorted({h.name.split('-')[0] for h in hdu if '-' in h.name})
        assert len(dets[label]) > 1, (
            f'{dataset.name}: the {label} reduction covered only {dets[label]}; with a '
            f'single detector, --ncpu has nothing to distribute and the comparison is '
            f'vacuous'
        )
    assert dets['serial'] == dets['--ncpu'], (
        f'{dataset.name}: the reductions cover different detectors: serial '
        f'{dets["serial"]}, --ncpu {dets["--ncpu"]}'
    )


def check_same_structure(dataset):
    """
    Check that the two reductions produce the same files, objects and extensions.

    All asserted exactly.  These are the properties detector parallelism could
    plausibly break: results assembled in completion order rather than detector
    order would reorder the objects, and a payload routed to the wrong worker would
    put objects on the wrong detector.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    """
    for serial_file in dataset.find_all('Science/spec1d_*.fits'):
        path = parallel_file(dataset, serial_file)
        serial = specobjs.SpecObjs.from_fitsfile(str(serial_file), chk_version=False)
        parallel = specobjs.SpecObjs.from_fitsfile(str(path), chk_version=False)

        # Catch stale accumulation before reporting a count mismatch.  save_exposure
        # merges detectors into an existing spec1d rather than replacing it, so
        # reducing into a directory that already holds products duplicates every
        # object.  That is leftover state, not a parallelism defect.
        for label, sobjs in [('serial', serial), ('--ncpu', parallel)]:
            names = list(sobjs.NAME) if sobjs.nobj > 0 else []
            assert len(names) == len(set(names)), (
                f'{serial_file.name}: the {label} reduction has {len(names)} objects but '
                f'only {len(set(names))} distinct names.  This is stale state, not a '
                f'parallelism failure: the reduction was run into a directory that '
                f'already held products.'
            )

        assert serial.nobj == parallel.nobj, (
            f'{serial_file.name}: serial found {serial.nobj} objects, --ncpu found '
            f'{parallel.nobj}'
        )
        if serial.nobj == 0:
            continue
        assert list(serial.DET) == list(parallel.DET), (
            f'{serial_file.name}: the objects are on different detectors, or in a '
            f'different order'
        )
        assert list(serial.NAME) == list(parallel.NAME), (
            f'{serial_file.name}: the object names differ, or are in a different order'
        )

    for serial_file in dataset.find_all('Science/spec2d_*.fits'):
        path = parallel_file(dataset, serial_file)
        with fits.open(serial_file) as shdu, fits.open(path) as phdu:
            assert [h.name for h in shdu] == [h.name for h in phdu], (
                f'{serial_file.name}: the two reductions wrote different extensions'
            )


def check_wavelengths_agree(dataset, rtol=RTOL, q=QUANTILE):
    """
    Check that the wavelengths of the extracted spectra agree between the two
    reductions.

    This is the sharpest available check that each detector was reduced with its
    own calibrations: the wavelengths are robust against Issue 2208 (the
    serial/parallel difference equals the serial/serial difference to three
    significant figures), while a payload routed to the wrong worker would change
    them by order unity.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    rtol : float, optional
        The tolerance on the quantile of the relative difference.
    q : float, optional
        The quantile (see :func:`rel_quantile`).
    """
    bad = []
    ncompared = 0
    for serial_file in dataset.find_all('Science/spec1d_*.fits'):
        serial = specobjs.SpecObjs.from_fitsfile(str(serial_file), chk_version=False)
        parallel = specobjs.SpecObjs.from_fitsfile(
            str(parallel_file(dataset, serial_file)), chk_version=False
        )
        for i in range(serial.nobj):
            for key in ['OPT_WAVE', 'BOX_WAVE']:
                a = getattr(serial[i], key, None)
                b = getattr(parallel[i], key, None)
                if a is None or b is None:
                    assert a is None and b is None, (
                        f'{serial_file.name} object {i}: {key} is in only one reduction'
                    )
                    continue
                ncompared += 1
                rel = rel_quantile(a, b, q=q)
                if rel > rtol:
                    bad.append(
                        f'{serial_file.name} object {i} {key}: {q:.1%} quantile of the '
                        f'relative difference is {rel:.3e} (> {rtol:.0e})'
                    )
    assert ncompared > 0, f'{dataset.name}: no spec1d wavelengths were compared'
    assert len(bad) == 0, (
        f'{dataset.name}: the serial and --ncpu wavelengths disagree:\n  '
        + '\n  '.join(bad[:20])
    )


def _image_extensions(serial_hdu, parallel_hdu, suffixes):
    """
    Return the pairs of image extensions of two spec2d files whose names end with one
    of the given suffixes.
    """
    return [
        (sext, pext) for sext, pext in zip(serial_hdu, parallel_hdu)
        if isinstance(sext.data, np.ndarray) and sext.data.dtype.kind in 'fiu'
        and any(sext.name.endswith(s) for s in suffixes)
    ]


def check_spec2d_geometry_agrees(
    dataset, rtol=RTOL, q=QUANTILE, max_nonzero_delta=MAX_NONZERO_DELTA
):
    """
    Check that the spec2d calibration and input images agree between the two
    reductions.

    ``WAVEIMG`` and ``TILTS`` come from the calibrations and ``SCIIMG`` and
    ``IVARRAW`` from the image processing, i.e., from stages 1 and 2 of the
    parallelized reduction.  All four are robust against Issue 2208, so this checks
    those two stages directly.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    rtol : float, optional
        The tolerance on the quantile of the relative difference.
    q : float, optional
        The quantile (see :func:`rel_quantile`).
    max_nonzero_delta : int, optional
        The permitted change in an image's non-zero count (see
        :func:`nonzero_delta`).
    """
    bad = []
    ncompared = 0
    for serial_file in dataset.find_all('Science/spec2d_*.fits'):
        path = parallel_file(dataset, serial_file)
        with fits.open(serial_file) as shdu, fits.open(path) as phdu:
            pairs = _image_extensions(shdu, phdu, ['WAVEIMG', 'TILTS', 'SCIIMG', 'IVARRAW'])
            for sext, pext in pairs:
                ncompared += 1
                rel = rel_quantile(sext.data, pext.data, q=q)
                if rel > rtol:
                    bad.append(
                        f'{serial_file.name} {sext.name}: {q:.1%} quantile of the '
                        f'relative difference is {rel:.3e} (> {rtol:.0e})'
                    )
                delta = nonzero_delta(sext.data, pext.data)
                if delta > max_nonzero_delta:
                    bad.append(
                        f'{serial_file.name} {sext.name}: the non-zero element count '
                        f'differs by {delta} (> {max_nonzero_delta}), suggesting a region '
                        f'was zeroed rather than merely perturbed'
                    )
    assert ncompared > 0, f'{dataset.name}: no spec2d geometry extensions were compared'
    assert len(bad) == 0, (
        f'{dataset.name}: the serial and --ncpu spec2d calibration and input images '
        f'disagree:\n  ' + '\n  '.join(bad[:20])
    )


def check_flux_arrays_identical(dataset):
    """
    Check that the extracted fluxes and the sky and object models are identical
    between the two reductions.

    This is what detector parallelism is *designed* to deliver, and it holds on
    deterministic data (``shane_kast_blue`` is bit-identical between ``--ncpu 1``
    and ``--ncpu 2``).  It cannot hold on multi-slit data while Issue 2208 stands,
    so tests calling it are marked ``xfail``.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    """
    for serial_file in dataset.find_all('Science/spec1d_*.fits'):
        serial = specobjs.SpecObjs.from_fitsfile(str(serial_file), chk_version=False)
        parallel = specobjs.SpecObjs.from_fitsfile(
            str(parallel_file(dataset, serial_file)), chk_version=False
        )
        for i in range(serial.nobj):
            for key in ['OPT_COUNTS', 'BOX_COUNTS']:
                a = getattr(serial[i], key, None)
                b = getattr(parallel[i], key, None)
                if a is None or b is None:
                    continue
                np.testing.assert_array_equal(
                    np.asarray(a), np.asarray(b),
                    err_msg=f'{serial_file.name} object {i}: {key} differs'
                )
    for serial_file in dataset.find_all('Science/spec2d_*.fits'):
        path = parallel_file(dataset, serial_file)
        with fits.open(serial_file) as shdu, fits.open(path) as phdu:
            for sext, pext in _image_extensions(shdu, phdu, ['SKYMODEL', 'OBJMODEL']):
                np.testing.assert_array_equal(
                    sext.data, pext.data, err_msg=f'{serial_file.name} {sext.name} differs'
                )
