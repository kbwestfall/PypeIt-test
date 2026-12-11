"""
Tests of :mod:`pypeit_test.helpers.datacube`, on synthetic products, with the readers
of ``.coadd3d`` files and datacubes replaced by stand-ins.
"""
from types import SimpleNamespace

import numpy as np
import pytest
from astropy.io import fits
from astropy.wcs import WCS

from pypeit_test.helpers import datacube
from pypeit_test.tests import synthetic


def test_target_stub():
    assert datacube.target_stub('SDSSJ2222 2745') == 'SDSSJ22222745', (
        'the spaces should be removed'
    )


def _coadd3d(filenames, output_filename='gd50', combine='True', save_whitelight='True'):
    cube = {
        'output_filename': output_filename, 'combine': combine,
        'save_whitelight': save_whitelight
    }
    return SimpleNamespace(data={'filename': filenames}, config={'reduce': {'cube': cube}})


def test_check_coadd3d_file(fake_dataset, monkeypatch):
    products = fake_dataset.products_dir
    synthetic.touch(products / 'sources' / 'gd50' / 'gd50.coadd3d')
    for name in ['spec2d_a-gd50_X.fits', 'spec2d_b-gd50_X.fits', 'spec2d_c-other_X.fits']:
        synthetic.touch(products / 'Science' / name)
    coadd3d = {'file': _coadd3d(['spec2d_a-gd50_X.fits', 'spec2d_b-gd50_X.fits'])}
    monkeypatch.setattr(
        datacube.inputfiles.Coadd3DFile, 'from_file', lambda path: coadd3d['file']
    )
    datacube.check_coadd3d_file(fake_dataset, 'gd50')

    coadd3d['file'] = _coadd3d(['spec2d_a-gd50_X.fits'])
    with pytest.raises(AssertionError, match='but the spec2d files of gd50'):
        datacube.check_coadd3d_file(fake_dataset, 'gd50')
    coadd3d['file'] = _coadd3d(
        ['spec2d_a-gd50_X.fits', 'spec2d_b-gd50_X.fits'], output_filename='other'
    )
    with pytest.raises(AssertionError, match='output_filename is other'):
        datacube.check_coadd3d_file(fake_dataset, 'gd50')
    coadd3d['file'] = _coadd3d(
        ['spec2d_a-gd50_X.fits', 'spec2d_b-gd50_X.fits'], save_whitelight='False'
    )
    with pytest.raises(AssertionError, match='save_whitelight should be True'):
        datacube.check_coadd3d_file(fake_dataset, 'gd50')


def _cube(shape=(5, 4, 3), bpm=0, flux=1.):
    return SimpleNamespace(
        flux=np.full(shape, flux), sig=np.ones(shape), bpm=np.full(shape, bpm),
        wave=np.arange(float(shape[0]))
    )


def test_check_datacube(fake_dataset, monkeypatch):
    synthetic.touch(fake_dataset.products_dir / 'Science_cube' / 'gd50.fits')
    cube = {'cube': _cube()}
    monkeypatch.setattr(datacube.DataCube, 'from_file', lambda path: cube['cube'])
    datacube.check_datacube(fake_dataset, 'gd50')

    cube['cube'] = _cube(shape=(5, 1, 3))
    with pytest.raises(AssertionError, match='degenerate cube shape'):
        datacube.check_datacube(fake_dataset, 'gd50')
    cube['cube'] = _cube(bpm=1)
    with pytest.raises(AssertionError, match='only 0.0% of the pixels are unmasked'):
        datacube.check_datacube(fake_dataset, 'gd50')
    cube['cube'] = _cube(flux=0.)
    with pytest.raises(AssertionError, match='all zero or not finite'):
        datacube.check_datacube(fake_dataset, 'gd50')


def _celestial_wcs(crval=(57.2, -0.97)):
    wcs = WCS(naxis=2)
    wcs.wcs.ctype = ['RA---TAN', 'DEC--TAN']
    wcs.wcs.crval = list(crval)
    wcs.wcs.cdelt = [-1e-4, 1e-4]
    wcs.wcs.crpix = [2., 3.]
    return wcs


def _write_cube_and_whitelight(science_cube, wl_shape=(4, 3), crval=(57.2, -0.97)):
    """
    Write a cube with a 3D WCS of spatial shape (4, 3), and a white-light image.
    """
    cube_wcs = WCS(naxis=3)
    cube_wcs.wcs.ctype = ['RA---TAN', 'DEC--TAN', 'WAVE']
    cube_wcs.wcs.crval = [57.2, -0.97, 4000.]
    cube_wcs.wcs.cdelt = [-1e-4, 1e-4, 1.]
    cube_wcs.wcs.crpix = [2., 3., 1.]
    science_cube.mkdir(parents=True, exist_ok=True)
    fits.HDUList([
        fits.PrimaryHDU(),
        fits.ImageHDU(data=np.ones((5, 4, 3)), header=cube_wcs.to_header(), name='FLUX')
    ]).writeto(science_cube / 'gd50.fits', overwrite=True)
    fits.PrimaryHDU(
        data=np.ones(wl_shape), header=_celestial_wcs(crval=crval).to_header()
    ).writeto(science_cube / 'gd50_whitelight.fits', overwrite=True)


def test_check_whitelight(fake_dataset):
    science_cube = fake_dataset.products_dir / 'Science_cube'
    _write_cube_and_whitelight(science_cube)
    datacube.check_whitelight(fake_dataset, 'gd50')

    _write_cube_and_whitelight(science_cube, wl_shape=(3, 3))
    with pytest.raises(AssertionError, match='doesn\'t match the cube\'s spatial shape'):
        datacube.check_whitelight(fake_dataset, 'gd50')
    _write_cube_and_whitelight(science_cube, crval=(57.3, -0.97))
    with pytest.raises(AssertionError, match='CRVAL differs'):
        datacube.check_whitelight(fake_dataset, 'gd50')


def _source(ra=57.2085, dec=-0.9745, sig=1.):
    sobj = synthetic.make_specobj()
    sobj.OPT_COUNTS_SIG = np.full(len(sobj.OPT_COUNTS), sig)
    sobj.RA = ra
    sobj.DEC = dec
    return sobj


def test_check_single_source(tmp_path):
    good = synthetic.write_spec1d(tmp_path / 'spec1d_good.fits', _source())
    datacube.check_single_source(good)
    masked = synthetic.write_spec1d(tmp_path / 'spec1d_masked.fits', _source(sig=0.))
    with pytest.raises(AssertionError, match='only 0.0% of the spectrum\'s pixels are good'):
        datacube.check_single_source(masked)
    two = synthetic.write_spec1d(
        tmp_path / 'spec1d_two.fits', _source(), synthetic.make_specobj(slitid=300)
    )
    with pytest.raises(AssertionError, match='expected exactly 1 extracted source, found 2'):
        datacube.check_single_source(two)


def test_check_source_position(tmp_path):
    spec1d = synthetic.write_spec1d(tmp_path / 'spec1d.fits', _source())
    # 0.5 arcsec in Dec
    datacube.check_source_position(spec1d, 57.2085, -0.9745 + 0.5 / 3600, 0.7)
    with pytest.raises(AssertionError, match='0.90 arcsec from the expected'):
        datacube.check_source_position(spec1d, 57.2085, -0.9745 + 0.9 / 3600, 0.7)
