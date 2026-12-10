"""
Scripts that read the reduction products.
"""
import json
from pathlib import Path
import sys

import matplotlib
import numpy as np
import pytest

from pypeit import PypeItError
from pypeit import calibrations
from pypeit import coadd1d
from pypeit import dataPaths
from pypeit import wavecalib
from pypeit.display import display
from pypeit.scripts import chk_flats
from pypeit.scripts import chk_wavecalib
from pypeit.scripts import collate_1d
from pypeit.scripts import compare_sky
from pypeit.scripts import identify
from pypeit.scripts import parse_slits
from pypeit.scripts import run_to_calibstep
from pypeit.scripts import show_1dspec
from pypeit.scripts import show_2dspec
from pypeit.scripts import view_fits
from pypeit.utils import jsonify

matplotlib.use('agg')

SCI_SPEC1D = 'Science/spec1d_b27-J1217p3905*.fits'
SCI_SPEC2D = 'Science/spec2d_b27-J1217p3905*.fits'
STD_SPEC1D = 'Science/spec1d_b24-Feige66*.fits'


def test_show_1dspec(dataset):
    spec_file = dataset.find_one(SCI_SPEC1D)
    show_1dspec.Show1DSpec.main(show_1dspec.Show1DSpec.parse_args([str(spec_file), '--list']))


def test_show_2dspec(dataset, monkeypatch):
    spec2d_file = str(dataset.find_one(SCI_SPEC2D))
    # Ginga needs to be open in RC mode
    display.connect_to_ginga(raise_err=True, allow_new=True)
    monkeypatch.chdir(dataset.products_dir)
    show_2dspec.Show2DSpec.main(show_2dspec.Show2DSpec.parse_args([spec2d_file, '--list']))
    show_2dspec.Show2DSpec.main(show_2dspec.Show2DSpec.parse_args([spec2d_file]))


def test_view_fits_list(dataset):
    spec_file = dataset.find_one(SCI_SPEC1D)
    view_fits.ViewFits.main(
        view_fits.ViewFits.parse_args(['shane_kast_blue', str(spec_file), '--list'])
    )


def test_view_fits_proc_fail(dataset):
    """
    ``--proc`` fails on a PypeIt output image.
    """
    spec_file = dataset.find_one(SCI_SPEC2D)
    pargs = view_fits.ViewFits.parse_args(['shane_kast_blue', str(spec_file), '--proc'])
    with pytest.raises(PypeItError):
        view_fits.ViewFits.main(pargs)


def test_chk_flat(dataset):
    # Ginga needs to be open in RC mode
    display.connect_to_ginga(raise_err=True, allow_new=True)
    flat_file = dataset.product('Calibrations/Flat_A_0_DET01.fits')
    chk_flats.ChkFlats.main(chk_flats.ChkFlats.parse_args([str(flat_file)]))


def test_chk_wavecalib(dataset):
    wavecalib_file = dataset.product('Calibrations/WaveCalib_A_0_DET01.fits')
    chk_wavecalib.ChkWaveCalib.main(chk_wavecalib.ChkWaveCalib.parse_args([str(wavecalib_file)]))


@pytest.mark.xfail(
    sys.platform == 'darwin', strict=False,
    reason='On macOS, auto_id accepts only the 4 identified lines (more than 10 on Linux); '
           'the cause is not yet known'
)
def test_identify(dataset, monkeypatch):
    # identify writes its outputs to the working directory
    monkeypatch.chdir(dataset.scratch)
    arc_file = dataset.product('Calibrations/Arc_A_0_DET01.fits')
    slits_file = dataset.product('Calibrations/Slits_A_0_DET01.fits.gz')
    pargs = identify.Identify.parse_args([str(arc_file), str(slits_file), '--test'])
    arcfitter, msarc = identify.Identify.main(pargs)

    # Load line list
    arcfitter.load_IDs(fname=str(dataPaths.tests.get_file_path('waveid_tests.ascii')))
    assert arcfitter._detns.size == 31, 'Bad load'

    # Fit
    arcfitter._fitdict['polyorder'] = 3
    arcfitter.fitsol_fit()
    assert arcfitter._fitdict['fitc'].size == 4, 'Bad fit'

    # Auto
    arcfitter.auto_id()
    assert np.sum(arcfitter._lineflg < 3) > 10, 'Bad auto ID'
    arcfitter.fitsol_fit()

    # Write
    final_fit = arcfitter.get_results()
    wave_calib = wavecalib.WaveCalib(
        nslits=1, wv_fits=np.atleast_1d(arcfitter._fitdict['WaveFit']),
        arc_spectra=np.atleast_2d(arcfitter.specdata).T,
        spat_ids=np.atleast_1d(int(arcfitter._spatid)), PYP_SPEC='shane_kast_blue'
    )
    # need to add strpar to wave_calib
    wave_calib.strpar = json.dumps(jsonify(arcfitter.par.data.copy()))
    # copy internals
    wave_calib.copy_calib_internals(msarc)

    # If you touch the following line, you probably need to update the call in
    # scripts/identify.py
    wvarxiv_fn = arcfitter.store_solution(
        final_fit, 1, rmstol=0.1, force_save=True, wvcalib=wave_calib
    )

    # Test we can read it
    wavecalib.WaveCalib.from_file('wvcalib.fits')
    assert Path('waveid.ascii').is_file(), 'store_solution should write waveid.ascii'
    assert Path(wvarxiv_fn).is_file(), 'store_solution should write the wvarxiv file'


def test_compare_sky(dataset):
    spec_file = str(dataset.find_one(SCI_SPEC1D))
    sky_file = 'sky_kastb_600.fits'
    # Boxcar extraction, in test mode
    compare_sky.CompareSky.main(compare_sky.CompareSky.parse_args([spec_file, sky_file, '--test']))
    # Optimal extraction, in test mode
    compare_sky.CompareSky.main(
        compare_sky.CompareSky.parse_args([spec_file, sky_file, '--test', '--optimal'])
    )


def _write_lines(path, lines):
    path.write_text('\n'.join(lines) + '\n')
    return str(path)


class _MockCoadd:
    """
    Stand-in for the object :meth:`pypeit.coadd1d.CoAdd1D.get_instance` returns.
    """

    def run(self, *args, **kwargs):
        pass

    def save(self, file):
        pass


def _mock_get_instance(*args, **kwargs):
    return _MockCoadd()


def test_collate_1d(dataset, monkeypatch):
    sci_spec1d = str(dataset.find_one(SCI_SPEC1D))
    std_spec1d = str(dataset.find_one(STD_SPEC1D))
    sci_pattern = str(dataset.products_dir / 'Science' / 'spec1d_b27*fits')

    # Arguments for testing command line parsing
    args = [
        '--dry_run', '--chk_version', '--ignore_flux', '--flux', '--outdir', '/outdir2',
        '--match', 'ra/dec', '--exclude_slit_trace_bm', 'BOXSLIT', '--exclude_serendip',
        '--wv_rms_thresh', '0.2', '--refframe', 'heliocentric'
    ]
    spec1d_args = ['--spec1d_files', sci_spec1d]
    tol_args = ['--tolerance', '0.03d']

    # Config files for testing config file parsing
    config_file_full = _write_lines(dataset.scratch / 'test_collate1d_full.collate1d', [
        '[rdx]', 'chk_version = False', '[coadd1d]', 'ex_value = BOX', '[collate1d]',
        'dry_run = False', 'flux = False', 'outdir = /outdir', 'ignore_flux = False',
        'tolerance = 4.0', "match_using = 'pixel'",
        'exclude_slit_trace_bm = BADSKYSUB,BADEXTRACT', 'exclude_serendip = False',
        'wv_rms_thresh = 0.1', "refframe = 'observed'", 'spec1d read', 'filename', std_spec1d,
        'spec1d end'
    ])
    config_file_spec1d = _write_lines(
        dataset.scratch / 'test_collate1d_spec1d_only.collate1d',
        ['[collate1d]', 'spec1d read', 'filename', sci_pattern, 'spec1d end']
    )
    # An external coadd1d file with the same name
    _write_lines(dataset.scratch / 'test_collate1d_spec1d_only.coadd1d', [
        '[coadd1d]', 'ex_value = BOX', ' ', 'coadd1d read', 'filename | obj_id',
        std_spec1d + ' | DUMMY', 'coadd1d end'
    ])

    # Arguments only, with no spec1d files, should exit with an error
    with pytest.raises(SystemExit):
        collate_1d.build_parameters(collate_1d.Collate1D.parse_args(args + tol_args))

    # Everything passed via command line
    parsed_args = collate_1d.Collate1D.parse_args(args + tol_args + spec1d_args)
    params, spectrograph, files = collate_1d.build_parameters(parsed_args)
    assert params['collate1d']['dry_run'] is True, 'dry_run from the command line'
    assert params['rdx']['chk_version'] is True, 'chk_version from the command line'
    assert params['collate1d']['outdir'] == '/outdir2', 'outdir from the command line'
    assert params['collate1d']['match_using'] == 'ra/dec', 'match from the command line'
    assert params['collate1d']['tolerance'] == '0.03d', 'tolerance from the command line'
    assert params['collate1d']['exclude_slit_trace_bm'] == ['BOXSLIT'], (
        'exclude_slit_trace_bm from the command line'
    )
    assert params['collate1d']['exclude_serendip'] is True, (
        'exclude_serendip from the command line'
    )
    assert params['collate1d']['wv_rms_thresh'] == 0.2, 'wv_rms_thresh from the command line'
    assert params['coadd1d']['ex_value'] == 'OPT', 'the default ex_value'
    assert params['collate1d']['refframe'] == 'heliocentric', 'refframe from the command line'
    assert spectrograph.name == 'shane_kast_blue', 'the spectrograph of the spec1d file'
    assert files == [sci_spec1d], 'the spec1d file from the command line'

    # Full config file
    params, spectrograph, files = collate_1d.build_parameters(
        collate_1d.Collate1D.parse_args([config_file_full])
    )
    assert params['collate1d']['dry_run'] is False, 'dry_run from the config file'
    assert params['rdx']['chk_version'] is False, 'chk_version from the config file'
    assert params['collate1d']['outdir'] == '/outdir', 'outdir from the config file'
    assert params['collate1d']['ignore_flux'] is False, 'ignore_flux from the config file'
    assert params['collate1d']['flux'] is False, 'flux from the config file'
    assert params['collate1d']['tolerance'] == 4.0, 'tolerance from the config file'
    assert params['collate1d']['match_using'] == 'pixel', 'match_using from the config file'
    assert params['collate1d']['exclude_slit_trace_bm'] == ['BADSKYSUB','BADEXTRACT'], (
        'exclude_slit_trace_bm from the config file'
    )
    assert params['collate1d']['exclude_serendip'] is False, (
        'exclude_serendip from the config file'
    )
    assert params['collate1d']['wv_rms_thresh'] == 0.1, 'wv_rms_thresh from the config file'
    assert params['coadd1d']['ex_value'] == 'BOX', 'ex_value from the config file'
    assert params['collate1d']['refframe'] == 'observed', 'refframe from the config file'
    assert spectrograph.name == 'shane_kast_blue', 'the spectrograph of the spec1d file'
    assert files == [std_spec1d], 'the spec1d file from the config file'

    # A full command line overrides a config file
    params, spectrograph, files = collate_1d.build_parameters(
        collate_1d.Collate1D.parse_args(args + spec1d_args + tol_args + [config_file_full])
    )
    assert params['collate1d']['dry_run'] is True, 'dry_run from the command line'
    assert params['collate1d']['outdir'] == '/outdir2', 'outdir from the command line'
    assert params['collate1d']['ignore_flux'] is True, 'ignore_flux from the command line'
    assert params['collate1d']['flux'] is True, 'flux from the command line'
    assert params['collate1d']['tolerance'] == '0.03d', 'tolerance from the command line'
    assert params['collate1d']['match_using'] == 'ra/dec', 'match from the command line'
    assert params['collate1d']['exclude_slit_trace_bm'] == ['BOXSLIT'], (
        'exclude_slit_trace_bm from the command line'
    )
    assert params['collate1d']['exclude_serendip'] is True, (
        'exclude_serendip from the command line'
    )
    assert params['collate1d']['wv_rms_thresh'] == 0.2, 'wv_rms_thresh from the command line'
    assert params['collate1d']['refframe'] == 'heliocentric', 'refframe from the command line'
    assert spectrograph.name == 'shane_kast_blue', 'the spectrograph of the spec1d file'
    assert files == [sci_spec1d], 'the spec1d file from the command line'

    # A config file with spec1d files: the default tolerance and match_using, and an
    # external coadd1d file with the same name
    params, spectrograph, files = collate_1d.build_parameters(
        collate_1d.Collate1D.parse_args([config_file_spec1d])
    )
    assert params['collate1d']['tolerance'] == 1.0, 'the default tolerance'
    assert params['collate1d']['match_using'] == 'ra/dec', 'the default match_using'
    assert params['coadd1d']['ex_value'] == 'BOX', 'ex_value from the coadd1d file'
    assert spectrograph.name == 'shane_kast_blue', 'the spectrograph of the spec1d file'
    assert files == [sci_spec1d], 'the pattern in the config file'

    # main, with the coadd replaced by a stub: the creation of collate1d.par, a pixel
    # tolerance, the detection of spec2d files and exclusion by slit bitmask, and the copy
    # of the spec1d file with a reference-frame correction and spec1d_outdir
    monkeypatch.setattr(coadd1d.CoAdd1D, 'get_instance', _mock_get_instance)
    monkeypatch.chdir(dataset.scratch)
    par_file = dataset.scratch / 'collate1d.par'
    spec1d_outdir = dataset.scratch / 'spec1d_out'
    spec1d_outdir.mkdir()
    parsed_args = collate_1d.Collate1D.parse_args([
        '--par_outfile', str(par_file), '--match', 'pixel', '--tolerance', '3', '--spec1d_files',
        sci_spec1d, '--spec1d_outdir', str(spec1d_outdir), '--refframe', 'heliocentric',
        '--exclude_slit_trace_bm', 'BADSKYSUB,BADEXTRACT'
    ])
    assert collate_1d.Collate1D.main(parsed_args) == 0, 'collate_1d should succeed'
    assert par_file.exists(), 'collate_1d should write its parameters'
    assert (spec1d_outdir / Path(sci_spec1d).name).exists(), (
        'collate_1d should copy the corrected spec1d file'
    )


def test_parse_slits(dataset):
    slits_file = dataset.product('Calibrations/Slits_A_0_DET01.fits.gz')
    spec2d_file = dataset.find_one(SCI_SPEC2D)
    parse_slits.ParseSlits.main(parse_slits.ParseSlits.parse_args([str(slits_file)]))
    parse_slits.ParseSlits.main(parse_slits.ParseSlits.parse_args([str(spec2d_file)]))


def test_run_to_calibstep(dataset):
    """
    Run each calibration step for b28, reusing copies of the reduction's calibrations.
    """
    calib_dir = dataset.copy_to_scratch('Calibrations')
    pypeit_file = dataset.copy_to_scratch('shane_kast_blue_A.pypeit')
    for step in calibrations.MultiSlitCalibrations.default_steps():
        run_to_calibstep.RunToCalibStep.main(run_to_calibstep.RunToCalibStep.parse_args([
            str(pypeit_file), step, '--science_frame', 'b28.fits.gz', '-r', str(dataset.scratch)
        ]))
    assert calib_dir.is_dir(), 'The calibrations should be in the scratch directory'
