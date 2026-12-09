"""
Writing and reading a sensitivity function.
"""
from astropy.io import fits
from astropy import table
import numpy as np
import pytest

from pypeit import sensfunc
from pypeit.spectrographs.util import load_spectrograph


@pytest.mark.parametrize('algorithm', ['IR', 'UVIS'])
def test_sensfunc_io(dataset, algorithm):
    test_file = dataset.scratch / 'test_sens.fits'
    spec1dfile = dataset.find_one('Science/spec1d_b24-Feige66*.fits')

    spectrograph = load_spectrograph(fits.getheader(spec1dfile)['PYP_SPEC'])
    par = spectrograph.default_pypeit_par()
    par['sensfunc']['algorithm'] = algorithm
    sensobj = sensfunc.SensFunc.get_instance(str(spec1dfile), str(test_file), par['sensfunc'])
    assert sensobj.std_dict['name'] == 'FEIGE66', 'incorrect standard star found'

    # Assign junk values just to test that I/O works
    sensobj.sens = sensobj.empty_sensfunc_table(*sensobj.wave_cnts.T.shape)
    sensobj.wave = sensobj.wave_cnts.copy()
    sensobj.zeropoint = sensobj.counts.copy()
    sensobj.throughput = np.ones(sensobj.counts.shape, dtype=float)
    assert sensobj.sens['SENS_WAVE'].shape == sensobj.wave_cnts.T.shape, 'shape is wrong'

    sensobj.to_file(str(test_file), overwrite=True)
    with fits.open(test_file) as hdu:
        ext = [h.name for h in hdu]
    assert ext == ['PRIMARY', 'SENS', 'WAVE', 'ZEROPOINT', 'THROUGHPUT'], (
        'incorrect extensions written'
    )

    # Read it back in and check that the data are the same
    _sensobj = sensfunc.SensFunc.from_file(str(test_file))
    assert np.array_equal(_sensobj.wave, sensobj.wave), 'I/O error'
    assert np.array_equal(_sensobj.zeropoint, sensobj.zeropoint), 'I/O error'
    assert isinstance(_sensobj.sens, table.Table), 'sens table has wrong type'
    assert _sensobj.algorithm == sensobj.algorithm, (
        'algorithm mismatch after writing to and reading from disk'
    )
