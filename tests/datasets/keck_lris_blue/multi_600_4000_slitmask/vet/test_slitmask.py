"""
The slit-mask design matching.
"""
from pypeit_test.helpers.slitmask import check_maskdef_objects


def test_maskdef_objects(dataset):
    # gal49 is extracted only because the mask design predicts it
    check_maskdef_objects(
        dataset, 'Science/spec1d_LB.20200129.48812-frb19071_LRISb_*.fits', ['gal21', 'gal49']
    )
