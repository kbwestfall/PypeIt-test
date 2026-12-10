"""
The echelle orders.
"""
from pypeit_test.helpers.echelle import check_orders


def test_orders(dataset):
    check_orders(dataset)
