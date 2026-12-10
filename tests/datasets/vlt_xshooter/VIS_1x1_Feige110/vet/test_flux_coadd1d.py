"""
Fluxing each of two standard stars, Feige110 and LTT3218, with the other's
sensitivity functions, and coadding its VIS and NIR spectra.

The LTT3218 datasets and the NIR Feige110 dataset are other datasets, so the test runs
only when they are part of the same run (``depends_on``).
"""
from pathlib import Path

import pytest

from pypeit.inputfiles import Coadd1DFile

from pypeit_test.helpers.fluxing import coadd_and_check
from pypeit_test.helpers.fluxing import copy_spec1d_files
from pypeit_test.helpers.fluxing import flux_and_check
from pypeit_test.helpers.fluxing import run_flux_setup

FILES = Path(__file__).parent / 'files'
NIR_FEIGE110 = 'vlt_xshooter/NIR_Feige110'
VIS_LTT3218 = 'vlt_xshooter/VIS_1x1_LTT3218'
NIR_LTT3218 = 'vlt_xshooter/NIR_LTT3218'


def _copy_science(datasets, scratch):
    """
    Copy every spec1d file of the datasets into ``<scratch>/<setup>``, and return those
    directories.
    """
    directories = []
    for dataset in datasets:
        directories.append(scratch / dataset.setup)
        copy_spec1d_files(dataset, directories[-1])
    return directories


@pytest.mark.requires_steps('sensfunc')
@pytest.mark.requires_datasets(NIR_FEIGE110, VIS_LTT3218, NIR_LTT3218)
def test_cross_flux_standards(dataset, monkeypatch):
    monkeypatch.chdir(dataset.scratch)
    feige110 = [dataset, dataset.dependency(NIR_FEIGE110)]
    ltt3218 = [dataset.dependency(VIS_LTT3218), dataset.dependency(NIR_LTT3218)]

    for star, spectra, sens, patterns in [
        ('Feige110', feige110, ltt3218,
         ['VIS_1x1_Feige110/spec1d_*58.946*.fits', 'NIR_Feige110/spec1d_*01.793*.fits',
          'NIR_Feige110/spec1d_*01.304*.fits']),
        ('LTT3218', ltt3218, feige110,
         ['VIS_1x1_LTT3218/spec1d_*11.182*.fits', 'NIR_LTT3218/spec1d_*13.970*.fits',
          'NIR_LTT3218/spec1d_*04.807*.fits'])
    ]:
        # Flux copies of the standards' spec1d files: pypeit_flux_calib rewrites them
        science_dirs = _copy_science(spectra, dataset.scratch)
        sens_dirs = [d.find_one('sens_*.fits').parent for d in sens]
        name = f'vlt_xshooter_{star.lower()}_cross_fluxed'
        _, coadd1d_file, _ = run_flux_setup(science_dirs + sens_dirs, name)
        spec1d_files = [dataset.find_one(p, directory=dataset.scratch) for p in patterns]
        flux_and_check(f'{name}.flux', spec1d_files)

        # Coadd with the configuration of the stored .coadd1d file
        stored = Coadd1DFile.from_file(str(FILES / f'vlt_xshooter_nir-vis_{star}.coadd1d'))
        coadd1d_file.config = stored.config
        coadd1d_file.write(f'updated_{name}.coadd1d')
        coadd_and_check(f'updated_{name}.coadd1d', stored.config['coadd1d']['coaddfile'])
