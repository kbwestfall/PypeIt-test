"""
The spatial flexure correction of the tilt calibration.
"""
import numpy as np

from pypeit import inputfiles
from pypeit.images.buildimage import TiltImage
from pypeit.wavetilts import WaveTilts

MAXLAG = 20
# The expected shift and its tolerance, in pixels
SHIFT = 6.
ATOL = 1.5


def test_spat_flexure_tilts(dataset):
    pypeit_file = dataset.product('keck_lris_red_mark4_long_600_10000_d680.pypeit')
    _, par, _ = inputfiles.PypeItFile.from_file(str(pypeit_file)).get_pypeitpar()
    process = par['calibrations']['tiltframe']['process']
    assert process['spat_flexure_correct'] is True, (
        'The spatial flexure correction of the tilt frames should be on'
    )
    assert process['spat_flexure_maxlag'] == MAXLAG, (
        f'spat_flexure_maxlag should be {MAXLAG}, not {process["spat_flexure_maxlag"]}'
    )

    for label, calib in [
        ('tilt image', TiltImage.from_file(
            dataset.find_one('Calibrations/Tiltimg_A_0_DET01.fits')
        )),
        ('tilts', WaveTilts.from_file(dataset.find_one('Calibrations/Tilts_A_0_DET01.fits')))
    ]:
        shift = calib.spat_flexure
        assert shift is not None, f'The {label} should have a spatial flexure shift'
        assert shift < MAXLAG, (
            f'The spatial flexure shift of the {label}, {shift}, should be below {MAXLAG}'
        )
        assert np.isclose(shift, SHIFT, atol=ATOL), (
            f'The spatial flexure shift of the {label}, {shift}, should be within {ATOL} '
            f'pixels of {SHIFT}'
        )
