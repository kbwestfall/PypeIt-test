"""
Helpers for tests of echelle reductions.
"""
import numpy as np

from pypeit import spec2dobj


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
