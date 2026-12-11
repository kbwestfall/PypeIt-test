"""
The echelle orders.
"""
import pytest

from pypeit_test.helpers.echelle import check_orders


@pytest.mark.skip(
    reason='Disabled since 2023 without a recorded reason; to be brought back after the '
           'cut-over to PypeIt-test'
)
def test_orders(dataset):
    # Some orders are rightly rejected
    check_orders(dataset, det='MSC01', max_bad=3)
