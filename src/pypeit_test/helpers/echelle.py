"""
Helpers for tests of echelle reductions.
"""
import numpy as np

from pypeit import spec2dobj
from pypeit import specobjs


def check_orders(dataset, det='DET01', max_bad=0):
    """
    Check that the orders of a reduction were processed: at most ``max_bad`` of them
    are flagged in the slit mask of a ``spec2d`` file.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    det : str, optional
        The detector or mosaic name.
    max_bad : int, optional
        The number of orders that may be flagged.

    Raises
    ------
    AssertionError
        Raised if more orders are flagged.
    """
    # Any spec2d file will do; take the first
    spec2d_file = dataset.find_all('Science/spec2d*.fits')[0]
    spec2d = spec2dobj.Spec2DObj.from_file(spec2d_file, det)
    nbad = int(np.sum(spec2d.slits.mask != 0))
    assert nbad <= max_bad, (
        f'{dataset.name}: {nbad} order(s) flagged in {spec2d_file.name} ({det}); at most '
        f'{max_bad} allowed'
    )


def check_forced_center_objects(sobjs, min_orders, what, snr_min=5.):
    """
    Check the objects of an echelle reduction that forces one extraction at the center
    of each order (``force_center_obj``).

    There must be at least ``min_orders`` objects, each traced at the order center, and
    each with boxcar and optimal extractions whose median S/N exceeds ``snr_min``.

    Parameters
    ----------
    sobjs : pypeit.specobjs.SpecObjs
        The objects.
    min_orders : int
        The minimum number of objects, one per good order.
    what : str
        What is checked, for the failure messages.
    snr_min : float, optional
        The threshold on the median S/N of each extraction.

    Raises
    ------
    AssertionError
        Raised if a check fails.
    """
    assert sobjs.nobj >= min_orders, (
        f'{what}: only {sobjs.nobj} order(s) extracted; expected at least {min_orders}'
    )
    for sobj in sobjs:
        order = f'{what}, order {sobj.ECH_ORDER}'
        assert np.isclose(sobj.SPAT_FRACPOS, 0.5), (
            f'{order}: object at {sobj.SPAT_FRACPOS}, not at the order center'
        )
        for label, counts, ivar in [
            ('boxcar', sobj.BOX_COUNTS, sobj.BOX_COUNTS_IVAR),
            ('optimal', sobj.OPT_COUNTS, sobj.OPT_COUNTS_IVAR)
        ]:
            assert counts is not None, f'{order}: no {label} extraction'
            gpm = ivar > 0
            snr = np.median(counts[gpm] * np.sqrt(ivar[gpm]))
            assert snr > snr_min, (
                f'{order}: median S/N of the {label} extraction is {snr:.1f}, not above '
                f'{snr_min}'
            )


def check_forced_center_extraction(dataset, spec1d, min_orders, snr_min=5.):
    """
    Check the forced order-center extraction of one frame of a dataset (see
    :func:`check_forced_center_objects`).

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    spec1d : str
        The spec1d file in the ``Science`` directory, or a pattern matching exactly one.
    min_orders : int
        The minimum number of objects, one per good order.
    snr_min : float, optional
        The threshold on the median S/N of each extraction.
    """
    spec1d_file = dataset.find_one(spec1d, directory='Science')
    check_forced_center_objects(
        specobjs.SpecObjs.from_fitsfile(spec1d_file), min_orders,
        f'{dataset.name} {spec1d_file.name}', snr_min=snr_min
    )
