"""
Manual extraction of echelle data.
"""
from pypeit import specobjs


def test_manual_extraction(dataset):
    # The second science frame; the .pypeit file requests a manual extraction in each
    sobjs = specobjs.SpecObjs.from_fitsfile(
        dataset.find_one('Science/spec1d_XSHOO.2019-08-21T08:04:15.565-*.fits')
    )
    nhand = len(sobjs[sobjs.hand_extract_flag])
    assert nhand == 15, (
        f'There should be a manual extraction in each of the 15 orders, not {nhand}'
    )
