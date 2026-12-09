"""
Example vet tests: copy into ``tests/datasets/<instrument>/<setup>/vet/``, renamed to
``test_<topic>.py``.

Vet tests check the dataset's reduction products.  The marker names the steps whose
products this file checks; its tests are skipped if one of them did not succeed.
"""
import numpy as np
import pytest

from pypeit import specobjs

pytestmark = pytest.mark.requires_steps('flux')


def test_flux(dataset):
    spec1d = dataset.find_one('Science/spec1d_b27-*.fits')
    sobj = specobjs.SpecObjs.from_fitsfile(spec1d)[0]
    assert sobj.OPT_FLAM is not None, f'{spec1d} should be flux-calibrated'
    assert np.all(np.isfinite(sobj.OPT_FLAM)), f'The fluxes in {spec1d} should be finite'
