"""
The datacube scripts: the ``.coadd3d`` files ``pypeit_setup_datacube`` writes, the
cubes and white-light images ``pypeit_coadd_datacube`` writes, and the spectrum of gd50
``pypeit_extract_datacube`` extracts.
"""
import pytest

from pypeit_test.helpers import datacube

TARGETS = ['SDSSJ2222 2745', 'gd50']

#: The position of gd50 extracted from the reduction of 2026-12-11, in degrees.  The
#: KCRM position (``keck_kcrm/large_rl``) of the same night's data is 1.58 arcsec away.
GD50_RA = 57.208542055166355
GD50_DEC = -0.9745117915969842

#: The largest allowed offset from that position, in arcseconds: about half of a
#: large-slicer slice (~1.4 arcsec), across which a point source is barely resolved.
GD50_TOL = 0.7

GD50_SPEC1D = 'Science_cube/spec1d_gd50_extract.fits'


@pytest.mark.requires_steps('datacube_setup')
@pytest.mark.parametrize('target', TARGETS)
def test_coadd3d_file(dataset, target):
    datacube.check_coadd3d_file(dataset, target)


@pytest.mark.requires_steps('datacube_coadd')
@pytest.mark.parametrize('target', TARGETS)
def test_datacube_shape(dataset, target):
    datacube.check_datacube(dataset, target)


@pytest.mark.requires_steps('datacube_coadd')
@pytest.mark.parametrize('target', TARGETS)
def test_whitelight_matches_cube(dataset, target):
    datacube.check_whitelight(dataset, target)


@pytest.mark.requires_steps('datacube_extract')
def test_gd50_single_source(dataset):
    datacube.check_single_source(dataset.product(GD50_SPEC1D))


@pytest.mark.requires_steps('datacube_extract')
def test_gd50_position(dataset):
    datacube.check_source_position(dataset.product(GD50_SPEC1D), GD50_RA, GD50_DEC, GD50_TOL)
