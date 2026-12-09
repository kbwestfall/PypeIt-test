"""
The sensitivity function and the fluxed spectra.
"""
from pathlib import Path

import numpy as np
import pytest

from pypeit import sensfunc
from pypeit import specobjs
from pypeit.spectrographs.util import load_spectrograph


@pytest.mark.requires_steps('sensfunc')
def test_sensfunc(dataset):
    # The meta_spec data of a new SensFunc
    par = load_spectrograph('shane_kast_blue').default_pypeit_par()
    std_file = dataset.find_one('Science/spec1d_b24-Feige66*.fits')
    sens = sensfunc.UVISSensFunc(
        [str(std_file)], str(dataset.scratch / 'sensfunc.fits'), par['sensfunc']
    )
    assert sens.meta_spec['BINNING'] == '1,1', 'Wrong binning of the standard'
    assert sens.meta_spec['TARGET'] == 'Feige 66', 'Wrong standard star'

    # The sensitivity function written by the sensfunc step
    sens = sensfunc.SensFunc.from_file(dataset.find_one('sens_b24-Feige66*.fits'))
    for col in ['SENS_ZEROPOINT', 'SENS_ZEROPOINT_FIT', 'SENS_ZEROPOINT_FIT_GPM', 'SENS_WAVE']:
        assert col in sens.sens.keys(), f'Missing column "{col}".'
    assert Path(sens.std_cal).name == 'feige66_002.fits.gz', 'Wrong archived standard'
    assert len(sens.wave) > 0, 'No wavelengths'
    assert len(sens.zeropoint) > 0, 'No zeropoints'
    assert np.all(np.isfinite(sens.wave)), 'Wavelengths should be finite'
    assert np.all(np.isfinite(sens.zeropoint)), 'Zeropoints should be finite'
    assert not np.any(sens.wave < 0), 'Wavelengths should not be negative'


@pytest.mark.requires_steps('flux')
def test_flux(dataset):
    sci_file = dataset.find_one('Science/spec1d_b27-J1217p3905*.fits')
    sobj = specobjs.SpecObjs.from_fitsfile(sci_file)[0]
    assert 'OPT_FLAM' in sobj.keys(), f'OPT_FLAM missing from {sci_file}'
    assert sobj.OPT_FLAM is not None, f'OPT_FLAM from {sci_file} is None'
    assert len(sobj.OPT_FLAM) > 0, f'OPT_FLAM from {sci_file} is empty'
    assert np.all(np.isfinite(sobj.OPT_FLAM)), (
        f'OPT_FLAM from {sci_file} has infinite or NaN values'
    )
    assert 'WAVE_RMS' in sobj.keys(), f'WAVE_RMS missing from {sci_file}'
    assert sobj.WAVE_RMS is not None, f'WAVE_RMS from {sci_file} is None'
    assert sobj.WAVE_RMS < 0.08, f'WAVE_RMS from {sci_file} above threshold'
