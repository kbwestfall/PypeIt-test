"""
The products of the ``pypeit_ql`` runs, one selecting a slit by its slit-mask ID and
one selecting two slits by their spatial positions.
"""
import numpy as np
import pytest

from pypeit_test.helpers.quicklook import check_ql_products

pytestmark = pytest.mark.requires_steps('ql')


def test_ql_maskid(dataset):
    sobjs = check_ql_products(dataset, 'maskID', 'd1010_0056')
    # pypeit_ql allows only one slit-mask ID
    assert sobjs.nobj == 1, f'QL_maskID should extract one object, not {sobjs.nobj}'
    assert sobjs.SLITID == 452, f'QL_maskID extracted slit {sobjs.SLITID}, not 452'
    assert sobjs.MASKDEF_ID == 958454, (
        f'QL_maskID extracted slit-mask ID {sobjs.MASKDEF_ID}, not 958454'
    )


def test_ql_slitspatnum(dataset):
    sobjs = check_ql_products(dataset, 'slitspatnum', 'd1010_0056')
    assert sobjs.nobj == 2, f'QL_slitspatnum should extract two objects, not {sobjs.nobj}'
    assert np.all(sobjs.SLITID == [368, 452]), (
        f'QL_slitspatnum extracted slits {sobjs.SLITID}, not [368, 452]'
    )
    assert np.all(sobjs.MASKDEF_ID == [958474, 958454]), (
        f'QL_slitspatnum extracted slit-mask IDs {sobjs.MASKDEF_ID}, not [958474, 958454]'
    )
