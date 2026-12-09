"""
The products of the ``pypeit_ql`` runs.
"""
import numpy as np
import pytest

from pypeit_test.helpers.quicklook import check_ql_products

pytestmark = pytest.mark.requires_steps('ql')

# The boxcar radius of the boxcar run, 2 arcsec, in pixels
BOXCAR_RADIUS_PIX = 4.651162790697675


@pytest.mark.parametrize('name,folder', [
    ('std', 'b27'), ('cooked', 'b27'), ('match', 'b27'), ('multi', 'b27-b28'),
    ('boxcar', 'b27')
])
def test_ql(dataset, name, folder):
    sobjs = check_ql_products(dataset, name, folder)
    assert sobjs.nobj == 1, f'QL_{name} should extract one object'
    if name == 'boxcar':
        assert np.isclose(sobjs.BOX_R_PIX[0], BOXCAR_RADIUS_PIX), (
            'The boxcar run should use the requested radius'
        )
    else:
        assert not np.isclose(sobjs.BOX_R_PIX[0], BOXCAR_RADIUS_PIX), (
            f'QL_{name} should use the default boxcar radius'
        )
