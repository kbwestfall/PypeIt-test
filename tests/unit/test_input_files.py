""" Tests Reading of PypeIt Input files """
import os
import glob

from IPython import embed

from pypeit import inputfiles
from pypeit_test import paths


def _all_input_files(kind, pattern):
    """
    Return the input files of one kind: those in the dataset directories, and those
    still in tests/input_files/<kind>/.
    """
    return (
        sorted(str(f) for f in paths.datasets_dir().glob(f'*/*/{pattern}'))
        + glob.glob(os.path.join(paths.input_file_dir(kind), pattern))
    )


def test_read_fluxing_files():
    """ Test reading fluxing files """
    # Grab em
    fluxing_files = _all_input_files('flux', '*.flux')
    # Loop
    for ifile in fluxing_files:
        fluxFile = inputfiles.FluxFile.from_file(ifile)
        assert len(fluxFile.data['filename']) > 0

def test_read_coadd1d_files():
    """ Test reading coadd1d files """
    # Grab em
    coadd1d_files = _all_input_files('coadd1d', '*.coadd1d')
    # Loop
    for ifile in coadd1d_files:
        coadd1dFile = inputfiles.Coadd1DFile.from_file(ifile)
        assert len(coadd1dFile.data['filename']) > 0

def test_read_coadd2d_files():
    """ Test reading coadd2d files """
    # Grab em
    coadd2d_files = _all_input_files('coadd2d', '*.coadd2d')
    # Loop
    for ifile in coadd2d_files:
        coadd2dFile = inputfiles.Coadd2DFile.from_file(ifile)
        assert len(coadd2dFile.data['filename']) > 0

def test_read_flexure_files():
    """ Test reading flexure files """
    # Grab em
    flexure_files = _all_input_files('flexure', '*.flex')
    # Loop
    for ifile in flexure_files:
        flexureFile = inputfiles.FlexureFile.from_file(ifile)
        assert len(flexureFile.data['filename']) > 0

def test_read_pypeit_files():
    """ Test reading PypeIt files """
    # Grab em
    pypeit_files = _all_input_files('pypeit', '*.pypeit')
    # Loop
    for ifile in pypeit_files:
        pypeitFile = inputfiles.PypeItFile.from_file(ifile)


def test_get_spectrograph():
    pypeit_file = paths.input_file('pypeit', 'shane_kast_blue_452_3306_d57.pypeit')
    assert pypeit_file.exists(), 'Missing test pypeit file'

    pypeitFile = inputfiles.PypeItFile.from_file(pypeit_file)
    spec = pypeitFile.get_spectrograph()
    assert spec.name == 'shane_kast_blue', 'Wrong spectrograph'
