"""
Building the calibrations in memory with
:class:`~pypeit.calibrations.MultiSlitCalibrations`, and reusing them; and
calibration-only reductions (``run_pypeit -c``) with subsets of the calibration frames.
"""
import shutil

import pytest

from pypeit import calibrations
from pypeit import pypeitsetup
from pypeit import wavecalib
from pypeit.scripts.run_pypeit import RunPypeIt
from pypeit.scripts.setup import Setup
from pypeit.spectrographs.util import load_spectrograph

CALIB_KEY = 'A_0_DET01'
FRAMES = {
    'arcs': ['b1.fits.gz'],
    'flats': ['b11.fits.gz', 'b12.fits.gz', 'b13.fits.gz'],
    'bias': ['b21.fits.gz', 'b22.fits.gz', 'b23.fits.gz']
}


@pytest.fixture
def fitstbl(dataset):
    files = [
        dataset.raw_file('b1.fits.gz'),    # arc
        dataset.raw_file('b11.fits.gz'),   # trace
        dataset.raw_file('b21.fits.gz'),   # bias
        dataset.raw_file('b24.fits.gz'),   # standard
        dataset.raw_file('b27.fits.gz')    # science
    ]
    setupc = pypeitsetup.PypeItSetup(files, spectrograph_name='shane_kast_blue')
    setupc.build_fitstbl(files)
    setupc.fitstbl.finalize_usr_build(None, 'A')
    return setupc.fitstbl


def _reset_calib(calib):
    """
    Point a calibrations object at the first science frame and detector 1.
    """
    calib.frame = calib.fitstbl.find_frames('science', index=True)[0]
    calib.det = 1
    return calib


@pytest.fixture
def multi_calibrate(fitstbl, dataset):
    indx = fitstbl.find_frames('science', index=True)[0]
    sci_file = fitstbl.frame_paths(indx)
    spectrograph = load_spectrograph('shane_kast_blue')
    par = spectrograph.config_specific_par(sci_file)
    par.reset_all_processimages_par(use_biasimage=False)
    calib_par = par['calibrations']
    calib_par['bpm_usebias'] = False
    calib_par['slitedges']['sync_predict'] = 'nearest'
    calib = calibrations.MultiSlitCalibrations(
        fitstbl, calib_par, spectrograph, str(dataset.scratch / 'Calibrations'), 0, indx, 1
    )
    calib.success = True
    return _reset_calib(calib)


def test_it_all(multi_calibrate):
    multi_calibrate.shape = (2048,350)
    multi_calibrate.get_bpm()
    multi_calibrate.get_arc()
    multi_calibrate.get_tiltimg()
    slits = multi_calibrate.get_slits()
    assert slits.PYP_SPEC == 'shane_kast_blue', 'Wrong spectrograph'
    assert (slits.nspec, slits.nspat) == multi_calibrate.shape, 'Wrong image shape'
    assert slits.nslits == 1, 'Incorrect number of slits'
    assert slits.left_init.shape == (2048,1), 'Incorrect shape for left'
    assert slits.left_tweak is None, 'Tweaks should not exist'

    wv_calib = multi_calibrate.get_wv_calib()
    assert isinstance(wv_calib, wavecalib.WaveCalib), 'Should build a WaveCalib'
    assert 175 in wv_calib.spat_ids, 'The slit should be at spatial ID 175'
    assert wv_calib.wv_fits[0]['rms'] < 0.2, 'The wavelength RMS should be below 0.2 pixels'

    wave_tilts = multi_calibrate.get_tilts()
    assert wave_tilts.nslit == 1, 'The tilts should be fit for one slit'

    flat_images = multi_calibrate.get_flats()
    assert flat_images.pixelflat_norm.shape == (2048,350), 'Wrong pixel-flat shape'
    assert flat_images.fit2illumflat(slits).shape == (2048,350), 'Wrong illumination-flat shape'

    tilts = wave_tilts.fit2tiltimg(slits.slit_img())
    mswave = wv_calib.build_waveimg(tilts, slits)
    assert mswave.shape == (2048,350), 'Wrong wavelength-image shape'


def test_reuse(multi_calibrate, fitstbl):
    """
    Test that Calibrations appropriately reuses existing calibrations frames.
    """
    # Make them all
    multi_calibrate.shape = (2048,350)
    multi_calibrate.get_bpm()
    multi_calibrate.get_arc()
    multi_calibrate.get_tiltimg()
    multi_calibrate.get_slits()
    multi_calibrate.get_wv_calib()
    multi_calibrate.get_tilts()
    multi_calibrate.get_flats()

    # A new object, reusing them
    spectrograph = load_spectrograph('shane_kast_blue')
    par = spectrograph.default_pypeit_par()
    reuse = calibrations.MultiSlitCalibrations(
        fitstbl, par['calibrations'], spectrograph, multi_calibrate.calib_dir, 0,
        multi_calibrate.frame, 1
    )
    reuse.reuse_calibs = True
    _reset_calib(reuse)

    reuse.shape = (2048,350)
    reuse.get_bpm()
    reuse.get_arc()
    assert reuse.msarc is not None, 'Should find cached data.'
    reuse.get_tiltimg()
    assert reuse.mstilt is not None, 'Should find cached data.'
    reuse.get_slits()
    reuse.get_wv_calib()
    reuse.get_tilts()
    reuse.get_flats()

@pytest.mark.parametrize('frame_types,calibs', [
    (
        ['arcs', 'flats', 'bias'],
        [f'Arc_{CALIB_KEY}.fits', f'Tiltimg_{CALIB_KEY}.fits', f'Bias_{CALIB_KEY}.fits',
         f'Tilts_{CALIB_KEY}.fits', f'Edges_{CALIB_KEY}.fits.gz', f'Flat_{CALIB_KEY}.fits',
         f'WaveCalib_{CALIB_KEY}.fits']
    ),
    (['arcs', 'bias'], [f'Arc_{CALIB_KEY}.fits', f'Tiltimg_{CALIB_KEY}.fits']),
    (['flats', 'bias'], [f'Edges_{CALIB_KEY}.fits.gz'])
])
def test_run_pypeit_calib_only(dataset, frame_types, calibs):
    testrawdir = dataset.scratch / 'TEST'
    testrawdir.mkdir()
    for frame_type in frame_types:
        for f in FRAMES[frame_type]:
            shutil.copy(dataset.raw_file(f), testrawdir / f)

    outdir = dataset.scratch / 'REDUX_OUT_TEST'
    Setup.main(Setup.parse_args([
        '-r', str(testrawdir), '-s', 'shane_kast_blue', '-c all', '-o', '--output_path',
        str(outdir)
    ]))
    configdir = outdir / 'shane_kast_blue_A'
    pyp_file = configdir / 'shane_kast_blue_A.pypeit'
    assert pyp_file.is_file(), 'PypeIt file not written.'

    RunPypeIt.main(RunPypeIt.parse_args([str(pyp_file), '-c', '-r', str(configdir)]))
    for calib_file in calibs:
        assert (configdir / 'Calibrations' / calib_file).is_file(), (
            f'Calibration file {calib_file} missing!'
        )
