"""
Fluxing and coadding the two echelle angles of J0100+2802 (H204Hr), with
``pypeit_flux_setup``, ``pypeit_flux_calib`` and ``pypeit_coadd_1dspec``.

The spectra and sensitivity function of the other angle are products of another
dataset, so the test runs only when it is part of the same run (``depends_on``).
"""
from pathlib import Path

import numpy as np
import pytest

from pypeit_test.helpers.fluxing import coadd_and_check
from pypeit_test.helpers.fluxing import copy_spec1d_files
from pypeit_test.helpers.fluxing import flux_and_check
from pypeit_test.helpers.fluxing import run_flux_setup

OTHER = 'keck_hires/J0100+2802_H204Hr_RED_C1_ECH_0.75_XD_1.69_1x2'


@pytest.mark.requires_steps('sensfunc')
@pytest.mark.requires_datasets(OTHER)
def test_flux_and_coadd(dataset, monkeypatch):
    monkeypatch.chdir(dataset.scratch)
    other = dataset.dependency(OTHER)
    # Flux copies of every spec1d file, the standard's included: pypeit_flux_calib
    # rewrites them
    copy_spec1d_files(dataset, dataset.scratch / 'ECH_-0.82')
    copy_spec1d_files(other, dataset.scratch / 'ECH_0.75')
    # The sensitivity functions are read where they are
    sens_dirs = [d.find_one('sens_*.fits').parent for d in [dataset, other]]

    name = 'keck_hires'
    flux_file, coadd1d_file, telluric_file = run_flux_setup(
        [dataset.scratch / 'ECH_-0.82', dataset.scratch / 'ECH_0.75'] + sens_dirs, name
    )

    # Fluxing
    flux_and_check(f'{name}.flux', [Path(f) for f in flux_file.filenames])

    # Coadding the science spectra, without the standard's
    science = np.array(['Feige110' not in f for f in coadd1d_file.data['filename'].data])
    assert np.any(science), 'The .coadd1d file should list science spectra'
    coadd1d_file.data = coadd1d_file.data[science]
    coadd_file = 'J0100+2802_H204Hr_coadd.fits'
    coadd1d_file.config['coadd1d']['coaddfile'] = coadd_file
    coadd1d_file.write(f'{name}_updated.coadd1d')
    coadd_and_check(f'{name}_updated.coadd1d', coadd_file)

    # The telluric correction isn't run; only its file is checked
    objmodel = telluric_file.config['telluric']['objmodel']
    assert objmodel == 'qso', f'The .tell file\'s objmodel is {objmodel}, not qso'
