"""
The slit-mask design matching: assigning the design objects to the spectra, and adding
the undetected ones.
"""
from pypeit import specobjs
from pypeit.spectrographs.util import load_spectrograph

from pypeit_test.helpers.slitmask import recover_maskdef_info

SPEC1D = 'Science/spec1d_m191014_0170-*.fits'


def test_assign_maskinfo_add_missing(dataset):
    # The reduction's own matching, which the new one must reproduce
    reduced = specobjs.SpecObjs.from_fitsfile(dataset.find_one(SPEC1D))
    slitid = reduced[reduced.MASKDEF_OBJNAME == '18'].SLITID[0]
    on_slit = reduced[reduced.SLITID == slitid]
    true_objname = on_slit.MASKDEF_OBJNAME[0]
    true_ra = round(on_slit.RA[0], 6)
    true_dec = round(on_slit.DEC[0], 6)
    # Object 7 is not detected; its location was verified by visual inspection
    true_spat_pixpos = round(reduced[reduced.MASKDEF_OBJNAME == '7'].SPAT_PIXPOS[0])

    dither_off = load_spectrograph('keck_mosfire').parse_dither_pattern(
        [str(dataset.raw_file('m191014_0170.fits'))]
    )[2][0]
    flats = ['m191015_0002.fits', 'm191015_0003.fits', 'm191015_0004.fits']
    sobjs = recover_maskdef_info(
        dataset, 'keck_mosfire', 1, flats, SPEC1D, dither_off=dither_off
    )

    on_slit = sobjs[sobjs.SLITID == slitid]
    assert on_slit.MASKDEF_OBJNAME[0] == true_objname, 'Wrong MOSFIRE MASKDEF_OBJNAME'
    assert round(on_slit.RA[0], 6) == true_ra, 'Wrong object MOSFIRE RA'
    assert round(on_slit.DEC[0], 6) == true_dec, 'Wrong object MOSFIRE DEC'
    assert round(sobjs[sobjs.MASKDEF_OBJNAME == '7'].SPAT_PIXPOS[0]) == true_spat_pixpos, (
        'Wrong object (7) location on the MOSFIRE slit'
    )

    # The result can be written
    outfile = dataset.scratch / 'tst_sobjs.fits'
    sobjs.write_to_fits({}, str(outfile))
    assert outfile.is_file(), 'The spectra should be written'
