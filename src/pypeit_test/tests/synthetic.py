"""
Builders of synthetic PypeIt products and datasets, for the harness tests of the
helpers in :mod:`pypeit_test.helpers`.

The products are made with PypeIt's own classes and written in PypeIt's formats, so a
helper reads real files of the right format without a reduction.  The values are made
up.
"""
from pathlib import Path

import numpy as np

from pypeit import specobj
from pypeit import specobjs

from pypeit_test import config
from pypeit_test import plugin


def make_specobj(det='DET01', slitid=175, counts=None, wave=None, npix=10):
    """
    Return a synthetic extracted spectrum.

    Parameters
    ----------
    det : str, optional
        The detector name.
    slitid : int, optional
        The slit identifier, which (with ``det``) sets the object's name.
    counts, wave : array-like, optional
        The counts and wavelengths, used for both the boxcar and the optimal
        extraction; default to a ramp and a linear wavelength grid.
    npix : int, optional
        The number of pixels, when ``counts`` or ``wave`` isn't given.

    Returns
    -------
    pypeit.specobj.SpecObj
        The spectrum.
    """
    counts = np.arange(npix, dtype=float) if counts is None else np.asarray(counts, float)
    wave = np.linspace(4000., 5000., len(counts)) if wave is None else np.asarray(wave, float)
    sobj = specobj.SpecObj(PYPELINE='MultiSlit', DET=det, SLITID=slitid)
    sobj.BOX_COUNTS = counts.copy()
    sobj.BOX_WAVE = wave.copy()
    sobj.OPT_COUNTS = counts.copy()
    sobj.OPT_WAVE = wave.copy()
    sobj.SPAT_PIXPOS = 100.
    sobj.SPAT_FRACPOS = 0.5
    sobj.TRACE_SPAT = np.full(len(counts), 100.)
    sobj.set_name()
    return sobj


def make_specobjs(*sobjs):
    """
    Return synthetic spectra as a :class:`pypeit.specobjs.SpecObjs`.

    Parameters
    ----------
    *sobjs : pypeit.specobj.SpecObj
        The spectra, e.g. from :func:`make_specobj`.

    Returns
    -------
    pypeit.specobjs.SpecObjs
        The spectra.
    """
    return specobjs.SpecObjs(list(sobjs))


def write_spec1d(path, *sobjs):
    """
    Write synthetic spectra to a ``spec1d`` file.

    Parameters
    ----------
    path : pathlib.Path
        The file to write; its directory is created.
    *sobjs : pypeit.specobj.SpecObj
        The spectra; defaults to one :func:`make_specobj`.

    Returns
    -------
    pathlib.Path
        The file.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sobjs = sobjs if len(sobjs) > 0 else (make_specobj(),)
    make_specobjs(*sobjs).write_to_fits({}, str(path), overwrite=True)
    return path


def write_pypeit_file(path, spectrograph='shane_kast_blue', quicklook=None):
    """
    Write a minimal ``.pypeit`` file.

    Parameters
    ----------
    path : pathlib.Path
        The file to write; its directory is created.
    spectrograph : str, optional
        The spectrograph.
    quicklook : bool, optional
        The value of ``[rdx] quicklook``; None leaves it out.

    Returns
    -------
    pathlib.Path
        The file.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rdx = f'[rdx]\n    spectrograph = {spectrograph}\n'
    if quicklook is not None:
        rdx += f'    quicklook = {quicklook}\n'
    path.write_text(
        rdx + '\nsetup read\nSetup A:\nsetup end\n\ndata read\n path /somewhere/\n'
        '|  filename |  frametype |\n| b27.fits.gz | science |\ndata end\n'
    )
    return path


def touch(path, text='product'):
    """
    Write a small placeholder file, creating its directory.

    Returns
    -------
    pathlib.Path
        The file.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def make_dataset_context(root, instrument='shane_kast_blue', setup='fake', pypeit_setup=False):
    """
    Return a :class:`pypeit_test.plugin.DatasetContext` for a synthetic dataset.

    The caller must point ``PYPEIT_TST`` at ``root``.  The dataset's raw-data
    directory, output directory and scratch directory are created, empty.

    Parameters
    ----------
    root : pathlib.Path
        The top-level directory of the synthetic checkout.
    instrument, setup : str, optional
        The dataset's name.
    pypeit_setup : bool, optional
        The dataset runs ``pypeit_setup``, so its products are in
        ``<workdir>/<instrument>_A``.

    Returns
    -------
    pypeit_test.plugin.DatasetContext
        The context.
    """
    dataset_steps = [config.PypeItSetupStep()] if pypeit_setup else []
    dataset = config.Dataset(
        instrument=instrument, setup=setup,
        directory=root / 'tests' / 'datasets' / instrument / setup,
        raw=f'{instrument}/{setup}', tags=[], steps=dataset_steps, development_test=True
    )
    dataset.raw_dir.mkdir(parents=True, exist_ok=True)
    context = plugin.DatasetContext(
        config=dataset, redux_out=root / 'REDUX_OUT', scratch=root / 'scratch'
    )
    context.workdir.mkdir(parents=True, exist_ok=True)
    context.scratch.mkdir(parents=True, exist_ok=True)
    return context
