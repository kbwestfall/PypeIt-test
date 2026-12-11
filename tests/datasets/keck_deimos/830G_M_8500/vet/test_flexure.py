"""
The multi-slit flexure correction measured from the sky lines of a spec1d file.
"""
import numpy as np

from pypeit import multislit_flexure
from pypeit.spectrographs.util import load_spectrograph


def test_flex_multi(dataset):
    spec1d = dataset.find_one('Science/spec1d_DE.20100913.22358*.fits')
    flexure = multislit_flexure.MultiSlitFlexure(s1dfile=str(spec1d))
    spectrograph = load_spectrograph('keck_deimos')
    flexure.init(spectrograph, spectrograph.default_pypeit_par()['flexure'])
    flexure.measure_sky_lines()
    flexure.fit_mask_surfaces()
    flexure.update_fit()

    # Write it, read it back, and overwrite it
    outfile = dataset.scratch / 'tst_multi_flex.fits'
    flexure.to_file(str(outfile), overwrite=True)
    flexure2 = multislit_flexure.MultiSlitFlexure.from_file(str(outfile))
    assert np.array_equal(flexure2.fit_b, flexure.fit_b), (
        'The fitted surfaces should survive the write and read'
    )
    flexure2.to_file(str(outfile), overwrite=True)
    assert outfile.is_file(), 'Overwriting the file should leave it in place'
