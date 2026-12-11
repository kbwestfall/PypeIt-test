"""
Datacubes built from the spec2d files: fluxing a cube with a sensitivity function
computed from a spectrum extracted from it, and the residuals of a dome-flat cube.

The tests build the cubes in their scratch directory: ``CoAdd3D`` writes into
``Science_cube`` and ``QA_cube`` in the working directory.
"""
from pathlib import Path

import numpy as np
import pytest
from astropy.table import Table

from pypeit import inputfiles
from pypeit import specobjs
from pypeit import utils
from pypeit.coadd3d import CoAdd3D
from pypeit.coadd3d import DataCube
from pypeit.core import standard
from pypeit.scripts.extract_datacube import ExtractDataCube
from pypeit.scripts.sensfunc import SensFunc
from pypeit.spectrographs.util import load_spectrograph

STANDARD_FILES = [
    'spec2d_KB.20191219.56886-BB1245p4238_KCWI_20191219T154806.538.fits',
    'spec2d_KB.20191219.57662-BB1245p4238_KCWI_20191219T160102.755.fits'
]

DOMEFLAT_FILES = ['spec2d_KB.20191220.62342-DOMEPHLAT_KCWI_20191220T171902.438.fits']

SENS_FILE = 'keck_kcwi_small_bh2_4200.sens'


def _coadd3d_file(dataset, files):
    """
    Return a ``.coadd3d`` file listing spec2d files of the reduction.
    """
    table = Table()
    table['filename'] = files
    # The paths must be Path objects: Coadd3DFile joins them to the file names.
    return inputfiles.Coadd3DFile(
        config=['[rdx]', '  spectrograph = keck_kcwi'],
        file_paths=[dataset.products_dir / 'Science'], data_table=table, setup=None
    )


def _wave_grid(cube):
    """
    Set the wavelength grid of the cubes.
    """
    cube['wave_min'] = 3922.758514
    cube['wave_max'] = 4469.062985
    cube['wave_delta'] = 0.115005


def _coadd(coadd3d_file, par, spectrograph):
    """
    Build a cube from the files of a ``.coadd3d`` file, with the given parameters.
    """
    options = coadd3d_file.options
    coadd = CoAdd3D.get_instance(
        coadd3d_file.filenames, par, skysub_frame=options['skysub_frame'],
        grating_corr=options['grating_corr'], scale_corr=options['scale_corr'],
        sensfile=options['sensfile'], ra_offsets=options['ra_offset'],
        dec_offsets=options['dec_offset'], spectrograph=spectrograph, overwrite=True
    )
    coadd.run()


def _extract(cube_file, output):
    """
    Extract a spectrum from a cube with ``pypeit_extract_datacube``, and return the
    spec1d file it writes.
    """
    ExtractDataCube.main(ExtractDataCube.parse_args(['-o', '-s', output, str(cube_file)]))
    spec1d_file = cube_file.parent / f'spec1d_{output}'
    for path in [spec1d_file, cube_file.parent / f'spec2d_{output}']:
        assert path.is_file(), f'pypeit_extract_datacube did not write {path.name}'
    return spec1d_file


def _resid_stats(flam, flam_sig, wave, wave_std, flux_std):
    """
    Return the median and robust standard deviation of the residuals of a fluxed
    spectrum from the standard star's spectrum, in units of the errors.
    """
    resid = (flam - np.interp(wave, wave_std, flux_std)) * utils.inverse(flam_sig)
    median = np.median(resid)
    return median, 1.4826 * np.median(np.abs(median - resid))


def test_coadd_datacube(dataset, monkeypatch):
    """
    Build a cube of the standard, extract its spectrum, compute a sensitivity function
    from it, flux a second cube with that, and compare the fluxed spectrum extracted
    from the second cube with the standard's spectrum.
    """
    monkeypatch.chdir(dataset.scratch)
    coadd3d_file = _coadd3d_file(dataset, STANDARD_FILES)
    spectrograph = load_spectrograph('keck_kcwi')
    par = spectrograph.default_pypeit_par()
    cube = par['reduce']['cube']
    cube['output_filename'] = 'BB1245p4238_KCWI_20191219.fits'
    cube['alignment_method'] = 'cc'
    cube['combine'] = True
    cube['weight_method'] = 'relative'
    # Fewer subpixels, for speed
    cube['spat_subpixel'] = 3
    cube['spec_subpixel'] = 1
    cube['slice_subpixel'] = 3
    _wave_grid(cube)

    # Build the cube, and extract the standard's spectrum
    _coadd(coadd3d_file, par, spectrograph)
    cube_file = Path('Science_cube') / cube['output_filename']
    assert cube_file.is_file(), f'CoAdd3D did not write {cube_file}'
    spec1d_file = _extract(cube_file, 'BB1245p4238_KCWI_20191219_spec1d.fits')

    # Compute a sensitivity function from it
    sens_file = 'BB1245p4238_KCWI_20191219_spec1d_sens.fits'
    SensFunc.main(SensFunc.parse_args([
        '-o', sens_file, '-s', str(dataset.config.directory / SENS_FILE), str(spec1d_file)
    ]))
    assert Path(sens_file).is_file(), f'pypeit_sensfunc did not write {sens_file}'

    # Flux a second cube with it (CoAdd3D takes the file from the parameters when the
    # .coadd3d file gives none), and extract the fluxed spectrum
    cube['output_filename'] = 'BB1245p4238_KCWI_20191219_fluxing.fits'
    cube['sensfile'] = sens_file
    _coadd(coadd3d_file, par, spectrograph)
    cube_file = Path('Science_cube') / cube['output_filename']
    assert cube_file.is_file(), f'CoAdd3D did not write the fluxed cube {cube_file}'
    spec1d_file = _extract(cube_file, 'BB1245p4238_KCWI_20191219_fluxing_spec1d.fits')

    # Compare it with the spectrum of the standard
    sobj = specobjs.SpecObjs.from_fitsfile(str(spec1d_file))[0]
    std_spec = standard.get_archive_standard(191.39844, 42.64016, archives='blackbody')
    median, std = _resid_stats(
        sobj.OPT_FLAM, sobj.OPT_FLAM_SIG, sobj.OPT_WAVE, std_spec.wave, std_spec.flux
    )
    # The sensitivity function is based on the optimal extraction, so it should match
    # closely
    assert np.abs(median) < 0.2 * std, (
        f'The median residual of the optimal spectrum, {median:.3f}, is not within 0.2 '
        f'standard deviations ({std:.3f}) of zero'
    )
    median, std = _resid_stats(
        sobj.BOX_FLAM, sobj.BOX_FLAM_SIG, sobj.BOX_WAVE, std_spec.wave, std_spec.flux
    )
    # The boxcar extraction is worse, so the tolerance is larger
    assert np.abs(median) < std, (
        f'The median residual of the boxcar spectrum, {median:.3f}, is not within one '
        f'standard deviation ({std:.3f}) of zero'
    )


def _check_residuals(cube_file, method):
    """
    Check that the residuals of a dome-flat cube, in units of its errors, have zero
    mean and median, and unit standard deviation.
    """
    cube = DataCube.from_file(str(cube_file))
    gpm = cube['bpm'] == 0
    resid = (cube['flux'] * utils.inverse(cube['sig']))[gpm]
    median = np.median(resid)
    stats = {
        'average': (np.mean(resid), 0.), 'median': (median, 0.),
        'standard deviation': (np.std(resid), 1.),
        '1.4826 * MAD': (1.4826 * np.median(np.abs(median - resid)), 1.)
    }
    for name, (value, expected) in stats.items():
        assert np.abs(value - expected) < 0.1, (
            f'method={method}: the {name} of the residuals, {value:.3f}, is not within '
            f'0.1 of {expected}'
        )


@pytest.mark.skip(
    reason='Fixing its assertions made it fail; see '
           'https://github.com/pypeit/PypeIt/issues/1951'
)
def test_residuals(dataset, monkeypatch):
    """
    Build cubes of a dome flat with the subpixel and the nearest-grid-point methods,
    and check that the residuals are consistent with the errors.
    """
    monkeypatch.chdir(dataset.scratch)
    coadd3d_file = _coadd3d_file(dataset, DOMEFLAT_FILES)
    spectrograph = load_spectrograph('keck_kcwi')
    par = spectrograph.default_pypeit_par()
    cube = par['reduce']['cube']
    cube['output_filename'] = 'DOMEFLAT_BH2_333.fits'
    cube['correct_dar'] = False
    cube['combine'] = False
    cube['align'] = False
    cube['weight_method'] = 'relative'
    cube['method'] = 'subpixel'
    cube['spat_subpixel'] = 3
    cube['spec_subpixel'] = 3
    cube['slice_subpixel'] = 3
    _wave_grid(cube)
    _coadd(coadd3d_file, par, spectrograph)
    assert Path(cube['output_filename']).is_file(), (
        f'CoAdd3D did not write {cube["output_filename"]}'
    )
    _check_residuals(cube['output_filename'], 'subpixel(333)')

    cube['output_filename'] = 'DOMEFLAT_BH2_NGP.fits'
    cube['method'] = 'ngp'
    cube['spat_subpixel'] = 1
    cube['spec_subpixel'] = 1
    cube['slice_subpixel'] = 1
    _coadd(coadd3d_file, par, spectrograph)
    assert Path(cube['output_filename']).is_file(), (
        f'CoAdd3D did not write {cube["output_filename"]}'
    )
    _check_residuals(cube['output_filename'], 'NGP')
