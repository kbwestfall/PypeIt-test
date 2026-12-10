"""
Manual extraction.
"""
import numpy as np

from pypeit import specobjs


def test_manual_extraction(dataset):
    """
    The manual extraction of d0034 uses the boxcar radius given in the .pypeit file.
    """
    spec1d = dataset.find_one('Science/spec1d_d0034-*.fits')
    sobjs = specobjs.SpecObjs.from_fitsfile(spec1d)
    hand_sobj = sobjs[sobjs.hand_extract_flag]
    assert len(hand_sobj) > 0, f'{spec1d} should have a manual extraction'
    assert np.isclose(hand_sobj.BOX_R_PIX[0], 4.), (
        'The manual extraction should use the boxcar radius of the .pypeit file (4 pixels)'
    )
