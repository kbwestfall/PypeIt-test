"""
Sensitivity functions computed from a coadded standard-star spectrum (a ``OneSpec``
file) rather than from a spec1d file.
"""
from pathlib import Path

import numpy as np
import pytest
from astropy import table

from pypeit import coadd1d
from pypeit import inputfiles
from pypeit import sensfunc


def _coadd_standard(dataset, coadd_file):
    """
    Coadd the spec1d files of the standard, GD153, into ``coadd_file``, and return the
    parameters used.  The object of the i-th file is the i-th one listed in its ``.txt``
    file, as in the original test.
    """
    spec1d_files = [str(f) for f in dataset.find_all('Science/spec1d*GD153*.fits')]
    objids = [
        table.Table.read(f.replace('.fits', '.txt'), format='ascii.fixed_width')['name'][i]
        for i, f in enumerate(spec1d_files)
    ]
    cfg_lines = [
        '[rdx]', '  spectrograph = keck_lris_red_mark4', '[coadd1d]',
        f'  coaddfile = {coadd_file}', '  wave_method = linear', '  flux_value = False'
    ]
    data = table.Table()
    data['filename'] = spec1d_files
    data['obj_id'] = objids
    coadd1d_file = inputfiles.Coadd1DFile(
        config=cfg_lines, file_paths=[str(dataset.products_dir / 'Science')], data_table=data
    )
    spectrograph, par, _ = coadd1d_file.get_pypeitpar()
    coadd = coadd1d.CoAdd1D.get_instance(
        coadd1d_file.filenames, coadd1d_file.objids, spectrograph=spectrograph,
        par=par['coadd1d'], chk_version=par['rdx']['chk_version']
    )
    coadd.run()
    coadd.save(coadd_file)
    assert coadd.coaddfile == coadd_file, 'The coadd should be written to the file requested'
    assert Path(coadd_file).exists(), 'The coadd file should be written'
    return par


@pytest.mark.parametrize('algorithm', ['IR', 'UVIS'])
def test_sensfunc_from_onespec(dataset, monkeypatch, algorithm):
    monkeypatch.chdir(dataset.scratch)
    coadd_file = str(dataset.scratch / 'GD153_coadd1d.fits')
    par = _coadd_standard(dataset, coadd_file)

    sens_file = str(dataset.scratch / 'GD153_sensfunc.fits')
    par['sensfunc']['algorithm'] = algorithm
    sensobj = sensfunc.SensFunc.get_instance([coadd_file], sens_file, par['sensfunc'],
                                             write_qa=False)
    sensobj.run()
    sensobj.to_file(sens_file, overwrite=True)

    # Read it back
    sens = sensfunc.SensFunc.from_file(sens_file)
    assert sens.algorithm == algorithm, 'The algorithm should survive the write and read'
    assert Path(sens.std_cal).name == 'fGD153.dat', 'The archived spectrum of GD153 is used'
    assert sens.sens is not None, 'The sensitivity table should be written'
    assert len(sens.sens) == 1, 'The sensitivity table should have one row'
    for column in ['SENS_WAVE', 'SENS_ZEROPOINT', 'SENS_FLUXED_STD_FLAM']:
        assert np.any(sens.sens[column] > 0), f'{column} should have positive values'
    assert not np.any(sens.sens['SENS_LOG10_BLAZE_FUNCTION'] > 0), (
        'SENS_LOG10_BLAZE_FUNCTION should be all zero'
    )
    for name in ['wave', 'zeropoint', 'throughput']:
        assert np.any(getattr(sens, name) > 0), f'{name} should have positive values'
