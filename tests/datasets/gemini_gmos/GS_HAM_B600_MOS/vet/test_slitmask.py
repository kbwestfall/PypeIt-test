"""
The slit-mask design matching: the objects' names, IDs and coordinates.
"""
import numpy as np

from pypeit import specobjs


def test_maskdef_objects(dataset):
    sobjs = specobjs.SpecObjs.from_fitsfile(
        dataset.find_one('Science/spec1d_S20221128S0038-FRB190711_GMOS-S_*.fits')
    )
    assert len(sobjs.MASKDEF_ID) > 0, 'The objects should have slit-mask IDs'
    assert '10050' in sobjs.MASKDEF_OBJNAME, 'MASKDEF_OBJNAME 10050 not found'
    indx = sobjs.MASKDEF_OBJNAME == '10050'
    assert np.isclose(sobjs.RA[indx][0], 329.2278), 'Wrong RA for MASKDEF_OBJNAME 10050'
    assert 10126 in sobjs.MASKDEF_ID, 'MASKDEF_ID 10126 not found'
    indx = sobjs.MASKDEF_ID == 10126
    assert sobjs.MASKDEF_OBJNAME[indx][0] == '10126', (
        'Wrong MASKDEF_OBJNAME for MASKDEF_ID 10126'
    )
