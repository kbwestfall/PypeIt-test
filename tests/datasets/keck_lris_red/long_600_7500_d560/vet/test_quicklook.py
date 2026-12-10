"""
The products of the ``pypeit_ql`` run.
"""
import pytest

from pypeit_test.helpers.quicklook import check_ql_products

pytestmark = pytest.mark.requires_steps('ql')


def test_ql_det(dataset):
    sobjs = check_ql_products(dataset, 'det', 'LR.20160216.40478')
    assert sobjs.nobj == 2, 'QL_det should extract two objects'
    assert sobjs.DET[0] == 'DET02', 'QL_det should reduce only the requested detector, 2'
