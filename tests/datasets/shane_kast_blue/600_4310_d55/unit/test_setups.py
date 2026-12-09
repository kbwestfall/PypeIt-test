"""
``pypeit_setup``, and building and typing the metadata table with
:class:`~pypeit.pypeitsetup.PypeItSetup`.
"""
import numpy as np

from astropy.table import Table

from pypeit import pypeitsetup
from pypeit.par import pypeitpar
from pypeit.metadata import PypeItMetaData

from pypeit_test.helpers.setups import check_pypeit_setup


def test_setup(dataset):
    check_pypeit_setup(dataset)


def test_setup_all(dataset):
    check_pypeit_setup(dataset, cfg='all')


def _files(dataset):
    return [str(f) for f in dataset.find_all('b*', directory=dataset.raw_dir)]


def test_init(dataset):
    setupc = pypeitsetup.PypeItSetup(_files(dataset), spectrograph_name='shane_kast_blue')
    assert setupc.nfiles == 0, 'No files are read before the table is built'


def test_build_fitstbl(dataset):
    files = _files(dataset)
    setupc = pypeitsetup.PypeItSetup(files, spectrograph_name='shane_kast_blue')
    fitstbl = setupc.build_fitstbl(files)
    assert isinstance(fitstbl, Table), 'The metadata should be a Table'
    assert setupc.nfiles == 25, 'Should read all 25 files'


def test_image_type(dataset):
    files = _files(dataset)
    setupc = pypeitsetup.PypeItSetup(files, spectrograph_name='shane_kast_blue')
    setupc.build_fitstbl(files)
    setupc.get_frame_types(flag_unknown=True)
    assert 'framebit' in setupc.fitstbl.keys(), 'The frames should be typed'
    assert np.sum(setupc.fitstbl.find_frames('arc')) == 1, 'Should find one arc'
    assert np.sum(setupc.fitstbl.find_frames('None')) == 0, 'Every frame should be typed'
    assert np.sum(
        setupc.fitstbl.find_frames('pixelflat') & setupc.fitstbl.find_frames('trace')
    ) == 11, 'Should find 11 pixel-flat and trace frames'


def test_type(dataset):
    files = _files(dataset)
    cfg_lines = [
        '[rdx]', 'spectrograph = shane_kast_blue', '[calibrations]', '[[standardframe]]',
        'exprng = None,60', '[scienceframe]', 'exprng = 60,None'
    ]
    setupc = pypeitsetup.PypeItSetup(
        files, spectrograph_name='shane_kast_blue', cfg_lines=cfg_lines
    )
    setupc.build_fitstbl(files)
    setupc.get_frame_types(flag_unknown=True)
    assert np.sum(setupc.fitstbl.find_frames('science')) == 2, (
        'The exposure-time ranges should select two science frames'
    )


def test_run(dataset):
    setupc = pypeitsetup.PypeItSetup(_files(dataset), spectrograph_name='shane_kast_blue')
    par, spectrograph, fitstbl = setupc.run()
    assert isinstance(par, pypeitpar.PypeItPar), 'Should return the parameters'
    assert isinstance(fitstbl, PypeItMetaData), 'Should return the metadata'
    assert all(fitstbl['setup'] == 'A'), 'All files should be in the same setup'
    assert all(fitstbl['calib'] == '0'), 'All files should be in the same calibration group'
    assert all(fitstbl['bkg_id'] == -1), 'Background frames should be undefined'


def test_run_setup(dataset):
    setupc = pypeitsetup.PypeItSetup(_files(dataset), spectrograph_name='shane_kast_blue')
    # Only checks that a setup-only run completes
    setupc.run(setup_only=True)
