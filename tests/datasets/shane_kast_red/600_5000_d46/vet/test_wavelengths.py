"""
Redoing the wavelength calibration of selected slits (``redo_slits``).
"""
from pathlib import Path

from astropy.io import fits

from pypeit.scripts.run_pypeit import RunPypeIt
from pypeit.slittrace import SlitTraceSet

from pypeit_test.steps import write_pypeit_file

# The reduction's .pypeit file, with redo_slits set for its one slit
REDO_FILE = Path(__file__).parent / 'files' / 'shane_kast_red_redoslit_600_5000_d46.pypeit'


def _relocate_calibrations(calib_dir):
    """
    Point the calibration files in a directory at that directory.

    PypeIt records each calibration file's directory in its headers (``CALIBDIR``) and
    writes the file back there when it updates it, wherever the file was read from.
    Without this, a reduction reusing copied calibrations would update the originals.
    """
    for path in sorted(calib_dir.glob('*.fits*')):
        with fits.open(path) as hdul:
            if not any('CALIBDIR' in hdu.header for hdu in hdul):
                continue
            hdus = fits.HDUList([hdu.copy() for hdu in hdul])
        for hdu in hdus:
            if 'CALIBDIR' in hdu.header:
                hdu.header['CALIBDIR'] = str(calib_dir)
        hdus.writeto(path, overwrite=True)


def test_redo_slits(dataset, monkeypatch):
    # A copy of the calibrations, with the slit's wavelength calibration flagged as bad
    calib_dir = dataset.copy_to_scratch('Calibrations')
    _relocate_calibrations(calib_dir)
    slit_file = calib_dir / 'Slits_A_0_DET01.fits.gz'
    slits = SlitTraceSet.from_file(slit_file)
    slits.mask[0] = slits.bitmask.turn_on(slits.mask[0], 'BADWVCALIB')
    slits.to_file(slit_file, overwrite=True)

    # Reduce again in scratch, reusing the copied calibrations
    pypeit_file = dataset.scratch / REDO_FILE.name
    write_pypeit_file(REDO_FILE, dataset.raw_dir, pypeit_file)
    monkeypatch.chdir(dataset.scratch)
    RunPypeIt.main(
        RunPypeIt.parse_args([str(pypeit_file), '-o', '-r', str(dataset.scratch)])
    )

    slits = SlitTraceSet.from_file(slit_file)
    assert slits.mask[0] == 0, 'redo_slits should have recalibrated the flagged slit'
