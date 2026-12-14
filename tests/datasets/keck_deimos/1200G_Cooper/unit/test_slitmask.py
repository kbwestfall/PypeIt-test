"""
Matching the slits traced in the dataset's flats to the slit-mask design: the design
IDs assigned to the slits, and the slit edges recovered after some are removed.
"""
import numpy as np

from pypeit_test.helpers.slitmask import refine_slit_edges
from pypeit_test.helpers.slitmask import trace_slit_edges

FLATS = ['d0115_0023.fits.gz', 'd0115_0024.fits.gz', 'd0115_0025.fits.gz']


def test_maskdef_id(dataset):
    """
    The design IDs (the ``dSlitId`` of the DEIMOS design) assigned to the first and
    last slits of detector 1 are those of a reduction with the DEEP2 IDL pipeline.
    """
    slits = trace_slit_edges(dataset, 'keck_deimos', 1, FLATS).get_slits()
    assert slits.maskdef_id[0] == 1098247, (
        f'The first slit should have design ID 1098247, not {slits.maskdef_id[0]}'
    )
    assert slits.maskdef_id[-1] == 1098226, (
        f'The last slit should have design ID 1098226, not {slits.maskdef_id[-1]}'
    )


def test_add_missing_slits(dataset):
    """
    Edges removed before the mask-design matching are added back by it, within a pixel
    of their original positions (checked by visual inspection).
    """
    edges = refine_slit_edges(trace_slit_edges(dataset, 'keck_deimos', 1, FLATS, auto=False))
    row = edges.pca.reference_row
    # Two edges of different slits, and the two edges of one slit
    for index, position in [(7, 458), (-11, 1736), (9, 496), (10, 561)]:
        found = round(edges.edge_fit[row,:][index])
        assert found == position, f'Edge {index} should be at {position}, not {found}'
    remove = np.zeros(edges.ntrace, dtype=bool)
    remove[[7, -11, 9, 10]] = True
    edges.remove_traces(edges.synced_selection(remove, mode='ignore'), rebuild_pca=True)

    edges.maskdesign_matching()
    edges.sync()
    for index, position in [(8, 459), (-11, 1737), (10, 497), (11, 561)]:
        found = round(edges.edge_fit[row,:][index])
        assert found == position, (
            f'Edge {index} should be recovered at {position}, not {found}'
        )
