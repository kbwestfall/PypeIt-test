"""
Matching the slits traced in the dataset's flats, which have overlapping alignment
slits, to the slit-mask design.
"""
import numpy as np

from pypeit_test.helpers.slitmask import trace_slit_edges


def test_overlapped_slits(dataset):
    """
    Detector 2 has 22 slits, 3 of them alignment slits (verified by visual inspection).
    """
    flats = ['DE.20110529.11732.fits', 'DE.20110529.11813.fits', 'DE.20110529.11895.fits']
    slits = trace_slit_edges(dataset, 'keck_deimos', 2, flats).get_slits()
    nslits = len(slits.maskdef_designtab['MASKDEF_ID'].data)
    assert nslits == 22, f'Detector 2 should have 22 slits, not {nslits}'
    nalign = np.sum(slits.maskdef_designtab['ALIGN'].data)
    assert nalign == 3, f'Detector 2 should have 3 alignment slits, not {nalign}'
