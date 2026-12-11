"""
The products of the ``collate1d`` step: the coadds, the report and warnings, and the
fluxed, heliocentric spec1d file.
"""
import numpy as np
import pytest
from astropy.table import Table

from pypeit.specobjs import SpecObjs

pytestmark = pytest.mark.requires_steps('collate1d')


def test_collate_1d(dataset):
    coadd_files = dataset.find_all('J*.fits')
    assert len(coadd_files) > 1, f'Expected more than one coadd, found {len(coadd_files)}'

    # Every collated spectrum's wavelength RMS is below the threshold, 0.1
    report = Table.read(dataset.product('collate_report.dat'), format='ipac')
    nbad = np.sum(report['wave_rms'] >= 0.1)
    assert nbad == 0, f'{nbad} collated spectra have a wavelength RMS of at least 0.1'

    # Two of the brighter objects are each matched across the frames, and coadded into
    # one file
    for objname in ['ero89', 'ero234']:
        rows = report[report['maskdef_objname'] == objname]
        assert len(rows) == 2, f'{objname} should be matched in 2 spectra, not {len(rows)}'
        assert rows[0]['filename'] == rows[1]['filename'], (
            f'The two spectra of {objname} should be coadded into one file'
        )

    # At least one spectrum was rejected for its wavelength RMS
    warnings = dataset.product('collate_warnings.txt').read_text()
    assert 'due to wave_rms' in warnings, (
        'collate_warnings.txt should report a spectrum rejected for its wavelength RMS'
    )

    # The flux and heliocentric corrections were applied to the spec1d file
    spec1d = dataset.find_one('spec1d_DE.20100913.22358*.fits')
    for sobj in SpecObjs.from_fitsfile(str(spec1d)):
        what = f'{spec1d.name} {sobj.NAME}'
        assert sobj['OPT_FLAM'] is not None, f'{what}: no OPT_FLAM'
        assert sobj['BOX_FLAM'] is not None, f'{what}: no BOX_FLAM'
        assert sobj['VEL_TYPE'] == 'heliocentric', (
            f'{what}: VEL_TYPE is {sobj["VEL_TYPE"]}, not heliocentric'
        )
        assert sobj['VEL_CORR'] is not None, f'{what}: no VEL_CORR'
