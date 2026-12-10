"""
Fluxing and coadding the VIS and NIR arms together, with ``pypeit_flux_setup``,
``pypeit_flux_calib`` and ``pypeit_coadd_1dspec``.

The NIR science frames and the sensitivity functions are products of other datasets,
so the test runs only when they are part of the same run (``depends_on``).
"""
from configobj import ConfigObj
import pytest

from pypeit_test.helpers.fluxing import coadd_and_check
from pypeit_test.helpers.fluxing import copy_spec1d_files
from pypeit_test.helpers.fluxing import flux_and_check
from pypeit_test.helpers.fluxing import run_flux_setup

NIR = 'vlt_xshooter/NIR'
VIS_SENS = 'vlt_xshooter/VIS_1x1_Feige110'
NIR_SENS = 'vlt_xshooter/NIR_Feige110'


@pytest.mark.requires_datasets(NIR, VIS_SENS, NIR_SENS)
def test_flux_and_coadd_vis_nir(dataset, monkeypatch):
    monkeypatch.chdir(dataset.scratch)
    # Flux copies of the spec1d files: pypeit_flux_calib rewrites them
    spec1d_files = copy_spec1d_files(
        dataset, dataset.scratch / 'VIS',
        ['Science/spec1d_*2016-08-02T08:45:46.510*.fits',
         'Science/spec1d_*2016-08-02T09:16:51.980*.fits']
    )
    spec1d_files += copy_spec1d_files(
        dataset.dependency(NIR), dataset.scratch / 'NIR',
        ['Science/spec1d_*2016-08-02T09:00:56.860*.fits',
         'Science/spec1d_*2016-08-02T09:16:54.772*.fits']
    )
    # The sensitivity functions are read where they are
    sens_dirs = [
        dataset.dependency(name).find_one('sens_*.fits').parent for name in [VIS_SENS, NIR_SENS]
    ]

    name = 'vlt_xshooter_vis_nir'
    flux_file, coadd1d_file, telluric_file = run_flux_setup(
        [dataset.scratch / 'VIS', dataset.scratch / 'NIR'] + sens_dirs, name
    )
    assert telluric_file is not None, 'pypeit_flux_setup should write a .tell file'
    nfiles = len(flux_file.data)
    assert nfiles == 4, f'The .flux file should list the 4 spec1d files, not {nfiles}'

    # Fluxing
    flux_and_check(f'{name}.flux', spec1d_files)

    # Coadding, to a given file, forgiving of the PypeIt version
    coadd_file = 'J0100p2802_XShooter_VIS_NIR_coadd.fits'
    coadd1d_file.config = ConfigObj(
        {'rdx': {'chk_version': False}, 'coadd1d': {'coaddfile': coadd_file}}
    )
    coadd1d_file.write(f'updated_{name}.coadd1d')
    coadd_and_check(f'updated_{name}.coadd1d', coadd_file)
