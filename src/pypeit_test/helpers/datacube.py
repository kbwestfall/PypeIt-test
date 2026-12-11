"""
Helpers for tests of the datacube scripts: ``pypeit_setup_datacube``,
``pypeit_coadd_datacube`` and ``pypeit_extract_datacube``.

The ``datacube_setup`` step writes ``sources/<stub>/<stub>.coadd3d`` for each target,
where ``<stub>`` is the target name without spaces (:func:`target_stub`); the
``datacube_coadd`` step writes ``Science_cube/<stub>.fits`` and its white-light image
``Science_cube/<stub>_whitelight.fits``; the ``datacube_extract`` step writes
``Science_cube/spec1d_<stub>_extract.fits``.
"""
import numpy as np
from astropy import units
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy.wcs import WCS

from pypeit import inputfiles
from pypeit import specobjs
from pypeit.coadd3d import DataCube


def target_stub(target):
    """
    Return the name the datacube scripts give a target's files: its name without
    spaces.

    Parameters
    ----------
    target : str
        The target name, as in the ``.pypeit`` file.

    Returns
    -------
    str
        The name of its files.
    """
    return target.replace(' ', '')


def check_coadd3d_file(dataset, target):
    """
    Check the ``.coadd3d`` file ``pypeit_setup_datacube`` wrote for a target.

    It must list exactly the target's spec2d files, name the cube after the target,
    and turn on the combination of the frames and the white-light image.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    target : str
        The target name.
    """
    stub = target_stub(target)
    coadd3d_file = dataset.product(f'sources/{stub}/{stub}.coadd3d')
    coadd3d = inputfiles.Coadd3DFile.from_file(str(coadd3d_file))
    listed = set(coadd3d.data['filename'])
    expected = {f.name for f in dataset.find_all(f'Science/spec2d_*{stub}*.fits')}
    assert listed == expected, (
        f'{coadd3d_file.name} lists {sorted(listed)}, but the spec2d files of {target} '
        f'are {sorted(expected)}'
    )
    cube = coadd3d.config['reduce']['cube']
    assert cube['output_filename'] == stub, (
        f'{coadd3d_file.name}: output_filename is {cube["output_filename"]}, not {stub}'
    )
    for key in ['combine', 'save_whitelight']:
        assert cube[key].lower() == 'true', f'{coadd3d_file.name}: {key} should be True'


def check_datacube(dataset, target, min_good_fraction=0.05):
    """
    Check that a target's combined datacube is a well-formed, non-degenerate cube.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    target : str
        The target name.
    min_good_fraction : float, optional
        The fraction of the cube's pixels that must be unmasked.
    """
    cube_file = dataset.product(f'Science_cube/{target_stub(target)}.fits')
    cube = DataCube.from_file(str(cube_file))
    what = cube_file.name
    assert cube.flux.ndim == 3, f'{what}: the flux is {cube.flux.ndim}D, not 3D'
    assert cube.sig.shape == cube.flux.shape, f'{what}: the error and flux shapes differ'
    assert cube.bpm.shape == cube.flux.shape, f'{what}: the mask and flux shapes differ'
    assert all(n > 1 for n in cube.flux.shape), (
        f'{what}: degenerate cube shape {cube.flux.shape}'
    )
    assert cube.wave.size == cube.flux.shape[0], (
        f'{what}: the wavelength array doesn\'t match the spectral axis'
    )
    good_fraction = np.sum(cube.bpm == 0) / cube.bpm.size
    assert good_fraction > min_good_fraction, (
        f'{what}: only {good_fraction:.1%} of the pixels are unmasked'
    )
    assert np.any(np.isfinite(cube.flux) & (cube.flux != 0)), (
        f'{what}: the flux is all zero or not finite'
    )


def check_whitelight(dataset, target):
    """
    Check that a target's white-light image matches its datacube's spatial shape and
    celestial WCS.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    target : str
        The target name.
    """
    stub = target_stub(target)
    cube_file = dataset.product(f'Science_cube/{stub}.fits')
    wl_file = dataset.product(f'Science_cube/{stub}_whitelight.fits')
    what = wl_file.name
    cube_hdr = fits.getheader(cube_file, 'FLUX')
    wl_data, wl_hdr = fits.getdata(wl_file, 0, header=True)
    assert wl_data.ndim == 2, f'{what}: the image is {wl_data.ndim}D, not 2D'
    expected = (cube_hdr['NAXIS2'], cube_hdr['NAXIS1'])
    assert wl_data.shape == expected, (
        f'{what}: shape {wl_data.shape} doesn\'t match the cube\'s spatial shape {expected}'
    )
    assert np.any(np.isfinite(wl_data) & (wl_data != 0)), (
        f'{what}: the image is all zero or not finite'
    )
    cube_wcs = WCS(cube_hdr).celestial
    wl_wcs = WCS(wl_hdr)
    assert wl_wcs.has_celestial, f'{what}: no celestial WCS'
    assert np.allclose(cube_wcs.wcs.crval, wl_wcs.wcs.crval), (
        f'{what}: CRVAL differs from the cube\'s'
    )
    assert np.allclose(cube_wcs.wcs.cdelt, wl_wcs.wcs.cdelt), (
        f'{what}: CDELT differs from the cube\'s'
    )
    assert list(cube_wcs.wcs.ctype) == list(wl_wcs.wcs.ctype), (
        f'{what}: CTYPE differs from the cube\'s'
    )


def read_single_source(spec1d_file):
    """
    Read the spectrum ``pypeit_extract_datacube`` extracted, checking that there is
    exactly one.

    Parameters
    ----------
    spec1d_file : pathlib.Path
        The spec1d file.

    Returns
    -------
    pypeit.specobj.SpecObj
        The spectrum.
    """
    sobjs = specobjs.SpecObjs.from_fitsfile(str(spec1d_file))
    assert len(sobjs) == 1, (
        f'{spec1d_file.name}: expected exactly 1 extracted source, found {len(sobjs)}'
    )
    return sobjs[0]


def check_single_source(spec1d_file, min_good_fraction=0.5):
    """
    Check that ``pypeit_extract_datacube`` extracted exactly one source, with a
    non-degenerate spectrum.

    The datasets aren't flux-calibrated, so the spectrum is in counts.  Pixels outside
    the covered wavelengths have a zero error, so a good pixel needs a positive,
    finite error as well as finite counts.

    Parameters
    ----------
    spec1d_file : pathlib.Path
        The spec1d file.
    min_good_fraction : float, optional
        The fraction of the spectrum's pixels that must be good.
    """
    sobj = read_single_source(spec1d_file)
    good = (
        np.isfinite(sobj.OPT_COUNTS) & np.isfinite(sobj.OPT_COUNTS_SIG)
        & (sobj.OPT_COUNTS_SIG > 0)
    )
    assert np.mean(good) > min_good_fraction, (
        f'{spec1d_file.name}: only {np.mean(good):.1%} of the spectrum\'s pixels are good'
    )


def check_source_position(spec1d_file, ra, dec, tol):
    """
    Check the sky position of the source ``pypeit_extract_datacube`` extracted.

    The position is the fitted (or given) extraction position, not the cube's WCS
    reference point, so this is a real check of the extraction and astrometry.

    Parameters
    ----------
    spec1d_file : pathlib.Path
        The spec1d file.
    ra, dec : float
        The expected position, in degrees.
    tol : float
        The largest allowed separation from it, in arcseconds.
    """
    sobj = read_single_source(spec1d_file)
    found = SkyCoord(ra=sobj.RA * units.deg, dec=sobj.DEC * units.deg)
    separation = found.separation(SkyCoord(ra=ra * units.deg, dec=dec * units.deg))
    assert separation.arcsec < tol, (
        f'{spec1d_file.name}: the source is at RA {sobj.RA:.6f}, Dec {sobj.DEC:.6f}, '
        f'{separation.arcsec:.2f} arcsec from the expected RA {ra:.6f}, Dec {dec:.6f} '
        f'(limit {tol} arcsec)'
    )
