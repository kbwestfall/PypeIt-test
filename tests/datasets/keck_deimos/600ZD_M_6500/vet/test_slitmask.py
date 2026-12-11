"""
Slit position angles more than 90 degrees from the mask's are flipped.

The mask's position angle is -90 degrees, and the slits' are -90 or 90 degrees.  Those
at 90 degrees must be flipped.
"""
import numpy as np
from astropy.io import fits

from pypeit import specobjs
from pypeit.spectrographs import slitmask
from pypeit.utils import index_of_x_eq_y


def test_deimos_flipped_slitpa(dataset):
    raw_file = str(dataset.raw_file('d1010_0019.fits.gz'))
    with fits.open(raw_file) as hdu:
        maskpa = hdu['MaskDesign'].data['PA_PNT'][-1]
        indx = index_of_x_eq_y(
            hdu['DesiSlits'].data['dSlitId'], hdu['BluSlits'].data['dSlitId'], strict=True
        )
        orig_slitpas = hdu['DesiSlits'].data['slitLPA'][indx]
    assert np.any(np.abs(orig_slitpas - maskpa) > 90), (
        'Some slits should have position angles more than 90 degrees from the mask\'s'
    )

    smask = slitmask.load_keck_deimoslris(raw_file, 'keck_deimos')
    new_slitpas = smask.onsky.T[-1]
    assert np.all(np.abs(new_slitpas - maskpa) <= 90), (
        'The slit position angles have not all been flipped'
    )

    # With the mask at -90 degrees and every slit flipped to the same orientation, the
    # extracted objects' RAs decrease
    sobjs = specobjs.SpecObjs.from_fitsfile(
        dataset.find_one('Science/spec1d_d1010_0056-HIT2015-mask03_DEIMOS_*.fits')
    )
    # Leave out an edge case, whose rounded RA conflicts with another object's
    keep = sobjs.MASKDEF_OBJNAME != 'T1pr1_6712'
    ra = sobjs.RA[keep]
    assert np.all(ra == np.sort(ra)[::-1]), 'The extracted objects\' RAs should decrease'
