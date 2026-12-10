"""
The slit-mask design matching.
"""
from pypeit_test.helpers.slitmask import check_maskdef_objects


def test_maskdef_objects(dataset):
    # The left-most and right-most slits, and the forced extraction of a faint source
    check_maskdef_objects(
        dataset, 'Science/spec1d_r230417_01033-frb22022_LRISr_*.fits',
        ['gal172', 'gal124', 'FRBCoord']
    )
