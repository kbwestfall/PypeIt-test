"""
Helpers for tests that flux and coadd spectra with PypeIt's scripts:
``pypeit_flux_setup``, ``pypeit_flux_calib`` and ``pypeit_coadd_1dspec``.

``pypeit_flux_calib`` writes the fluxed spectra back into the spec1d files it reads,
so the tests flux copies of them in their scratch directory
(:func:`copy_spec1d_files`).  The scripts write their outputs into the working
directory, which the tests set to the scratch directory.
"""
from pathlib import Path
import shutil

import numpy as np

from pypeit import onespec
from pypeit import specobjs
from pypeit.inputfiles import Coadd1DFile
from pypeit.inputfiles import FluxFile
from pypeit.inputfiles import TelluricFile
from pypeit.scripts import coadd_1dspec
from pypeit.scripts import flux_calib
from pypeit.scripts import flux_setup


def copy_spec1d_files(dataset, target, patterns=None):
    """
    Copy spec1d files of a dataset, with their ``.txt`` files, into a directory.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset whose files are copied.
    target : pathlib.Path
        The directory, in the scratch directory; it is created if needed.
    patterns : list of str, optional
        Patterns, relative to the products directory, each matching exactly one
        spec1d file; by default, every ``Science/spec1d*.fits`` file is copied.

    Returns
    -------
    list of pathlib.Path
        The copies of the spec1d files, in the order of ``patterns`` (or sorted).
    """
    sources = (
        dataset.find_all('Science/spec1d*.fits') if patterns is None
        else [dataset.find_one(pattern) for pattern in patterns]
    )
    target = dataset.check_path(target)
    target.mkdir(parents=True, exist_ok=True)
    copies = []
    for source in sources:
        copies.append(Path(shutil.copy2(source, target / source.name)))
        info = source.with_suffix('.txt')
        if info.is_file():
            shutil.copy2(info, target / info.name)
    return copies


def run_flux_setup(directories, name):
    """
    Run ``pypeit_flux_setup`` in the working directory, and read the files it writes.

    Parameters
    ----------
    directories : list of pathlib.Path
        The directories it searches for spec1d and sensitivity-function files.
    name : str
        The name of the files it writes, ``<name>.flux``, ``<name>.coadd1d`` and
        ``<name>.tell``.

    Returns
    -------
    tuple
        The :class:`~pypeit.inputfiles.FluxFile`,
        :class:`~pypeit.inputfiles.Coadd1DFile` and
        :class:`~pypeit.inputfiles.TelluricFile` it wrote.
    """
    flux_setup.FluxSetup.main(
        flux_setup.FluxSetup.parse_args(['--name', name] + [str(d) for d in directories])
    )
    return (
        FluxFile.from_file(f'{name}.flux'), Coadd1DFile.from_file(f'{name}.coadd1d'),
        TelluricFile.from_file(f'{name}.tell')
    )


def check_fluxed(spec1d_file):
    """
    Check that the first spectrum of a spec1d file was fluxed: its ``OPT_FLAM`` is
    present, not empty, and finite.

    Parameters
    ----------
    spec1d_file : pathlib.Path
        The spec1d file.
    """
    sobj = specobjs.SpecObjs.from_fitsfile(str(spec1d_file))[0]
    flam = sobj.OPT_FLAM if 'OPT_FLAM' in sobj.keys() else None
    assert flam is not None, f'{spec1d_file.name}: no OPT_FLAM'
    assert len(flam) > 0, f'{spec1d_file.name}: OPT_FLAM is empty'
    assert np.all(np.isfinite(flam)), f'{spec1d_file.name}: OPT_FLAM is not finite'


def flux_and_check(flux_file, spec1d_files):
    """
    Run ``pypeit_flux_calib`` on a ``.flux`` file, and check the spec1d files it
    fluxed (:func:`check_fluxed`).

    Parameters
    ----------
    flux_file : str or pathlib.Path
        The ``.flux`` file.
    spec1d_files : list of pathlib.Path
        The spec1d files to check.
    """
    status = flux_calib.FluxCalib.main(flux_calib.FluxCalib.parse_args([str(flux_file)]))
    assert status == 0, f'pypeit_flux_calib {flux_file} exited with status {status}'
    for spec1d_file in spec1d_files:
        check_fluxed(spec1d_file)


def check_coadd(coadd_file):
    """
    Check a coadded spectrum: its unmasked wavelengths and fluxes are not empty and
    finite, and it is fluxed.

    Parameters
    ----------
    coadd_file : pathlib.Path
        The ``OneSpec`` file.
    """
    coadd = onespec.OneSpec.from_file(str(coadd_file))
    gpm = coadd.mask
    for name, values in [('wavelength', coadd.wave[gpm]), ('flux', coadd.flux[gpm])]:
        assert len(values) > 0, f'{coadd_file.name}: the {name} array is empty'
        assert np.all(np.isfinite(values)), f'{coadd_file.name}: the {name} is not finite'
    assert coadd.fluxed is True, f'{coadd_file.name}: the coadd is not fluxed'


def coadd_and_check(coadd1d_file, coadd_file):
    """
    Run ``pypeit_coadd_1dspec`` on a ``.coadd1d`` file, and check the coadd it writes
    (:func:`check_coadd`).

    Parameters
    ----------
    coadd1d_file : str or pathlib.Path
        The ``.coadd1d`` file.
    coadd_file : str or pathlib.Path
        The coadd it writes.
    """
    coadd_file = Path(coadd_file)
    coadd_file.unlink(missing_ok=True)
    coadd_1dspec.CoAdd1DSpec.main(coadd_1dspec.CoAdd1DSpec.parse_args([str(coadd1d_file)]))
    assert coadd_file.is_file(), f'pypeit_coadd_1dspec did not write {coadd_file}'
    check_coadd(coadd_file)
