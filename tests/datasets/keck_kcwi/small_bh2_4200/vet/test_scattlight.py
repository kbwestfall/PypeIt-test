"""
The scattered-light model, checked against the light measured off the slits.
"""
from pypeit.spectrographs.util import load_spectrograph

from pypeit_test.helpers import scattlight


def test_scattlight(dataset):
    par = load_spectrograph('keck_kcwi').default_pypeit_par()
    scattlight.check_scattlight(dataset, par, tol=0.1)
