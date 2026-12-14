"""
Matching the slits traced in the dataset's flats to the slit-mask design: the design
IDs assigned to the slits, and the slit edges recovered after some are removed.
"""
import numpy as np

from pypeit_test.helpers.slitmask import refine_slit_edges
from pypeit_test.helpers.slitmask import trace_slit_edges

FLATS = ['m191015_0002.fits', 'm191015_0003.fits', 'm191015_0004.fits']


def test_maskdef_id(dataset):
    """
    The design IDs (the ``Slit_Number`` of the MOSFIRE design) assigned to the first and
    last slits, determined by visual inspection.
    """
    slits = trace_slit_edges(dataset, 'keck_mosfire', 1, FLATS).get_slits()
    assert slits.maskdef_id[0] == 11, (
        f'The first slit should have design ID 11, not {slits.maskdef_id[0]}'
    )
    assert slits.maskdef_id[-1] == 1, (
        f'The last slit should have design ID 1, not {slits.maskdef_id[-1]}'
    )


def test_add_missing_slits(dataset):
    """
    Edges removed before the mask-design matching are added back by it, within a pixel
    of their original positions.
    """
    edges = refine_slit_edges(trace_slit_edges(dataset, 'keck_mosfire', 1, FLATS, auto=False))
    row = edges.pca.reference_row
    # Two edges of different slits, and the two edges of one slit
    for index, position in [(0, 349), (-1, 2032), (9, 973), (10, 1100)]:
        found = round(edges.edge_fit[row,:][index])
        assert found == position, f'Edge {index} should be at {position}, not {found}'
    remove = np.zeros(edges.ntrace, dtype=bool)
    remove[[0, -1, 9, 10]] = True
    edges.remove_traces(edges.synced_selection(remove, mode='ignore'), rebuild_pca=True)

    edges.maskdesign_matching()
    edges.sync()
    for index, position in [(1, 348), (-1, 2032), (10, 973), (11, 1101)]:
        found = round(edges.edge_fit[row,:][index])
        assert found == position, (
            f'Edge {index} should be recovered at {position}, not {found}'
        )
