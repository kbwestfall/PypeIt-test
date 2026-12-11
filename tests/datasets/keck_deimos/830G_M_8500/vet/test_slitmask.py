"""
The slit-mask design matching: assigning the design objects to the spectra, and adding
the undetected ones.
"""
from pypeit import specobjs

from pypeit_test.helpers.slitmask import recover_maskdef_info

SPEC1D = 'Science/spec1d_DE.20100913.22358*.fits'


def test_assign_maskinfo_add_missing(dataset):
    # The keck_mosfire/J_multi part of this test is in that dataset's vet/test_slitmask.py

    # The reduction's own matching, which the new one must reproduce
    reduced = specobjs.SpecObjs.from_fitsfile(dataset.find_one(SPEC1D))
    slitid = reduced[reduced.MASKDEF_OBJNAME == 'ero89'].SLITID[0]
    on_slit = reduced[reduced.SLITID == slitid]
    true_objname = on_slit.MASKDEF_OBJNAME[0]
    true_ra = round(on_slit.RA[0], 6)
    true_dec = round(on_slit.DEC[0], 6)
    # ero884 and ero191 are not detected; their locations were verified by visual
    # inspection
    true_pixpos = {
        name: round(reduced[reduced.MASKDEF_OBJNAME == name].SPAT_PIXPOS[0])
        for name in ['ero884', 'ero191']
    }

    # Only detector 3, from the trace image of two flats
    flats = ['DE.20100913.57161.fits.gz', 'DE.20100913.57006.fits.gz']
    sobjs = recover_maskdef_info(dataset, 'keck_deimos', 3, flats, SPEC1D)

    on_slit = sobjs[sobjs.SLITID == slitid]
    assert on_slit.MASKDEF_OBJNAME[0] == true_objname, 'Wrong DEIMOS MASKDEF_OBJNAME'
    assert round(on_slit.RA[0], 6) == true_ra, 'Wrong object DEIMOS RA'
    assert round(on_slit.DEC[0], 6) == true_dec, 'Wrong object DEIMOS DEC'
    for name, pixpos in true_pixpos.items():
        assert round(sobjs[sobjs.MASKDEF_OBJNAME == name].SPAT_PIXPOS[0]) == pixpos, (
            f'Wrong object ({name}) location on the DEIMOS slit'
        )

    # The result can be written
    outfile = dataset.scratch / 'tst_sobjs.fits'
    sobjs.write_to_fits({}, str(outfile))
    assert outfile.is_file(), 'The spectra should be written'
