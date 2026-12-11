"""
A disabled test of the slit-mask matching of dithered DEIMOS data.

The other tests of this module moved to the dataset directories (see
``tests/MIGRATION.md``).  This one reads files from the ``Cooked`` directory, which no
longer exists.
"""


# def test_dith_obs():
#     instr_names = ['keck_deimos']
#     flat_files = [os.path.join(paths.raw_data_dir(), 'keck_deimos',
#                               '830G_M_9000_dither', ifile)
#                     for ifile in ['DE.20141022.12107.fits', 'DE.20141022.12185.fits',
#                                   'DE.20141022.12263.fits']]
#     for name in instr_names:
#         # Spectrograph
#         instrument = load_spectrograph(name)
#         par = instrument.default_pypeit_par()
#         # working only on detector 3 (det=3 for DEIMOS. For MOSFIRE does not matter because we have only one det)
#         det = 1
#
#         # Built trace image
#         traceImage = buildimage.buildimage_fromlist(instrument, det,
#                                                     par['calibrations']['traceframe'], flat_files)
#
#         # load specific config parameters
#         par = instrument.config_specific_par(traceImage.files[0])
#         # set the slitmask parameter to use the alignment boxes to determine the slitmask_offset
#         par['reduce']['slitmask']['bright_maskdef_id'] = 918850
#
#         # Run edge trace
#         edges = edgetrace.EdgeTraceSet(traceImage, instrument, par['calibrations']['slitedges'],
#                                        auto=True, debug=False, show_stages=False, qa_path=None)
#         slits = edges.get_slits()
#
#         # Test that the maskfile is saved properly
#         hdul = fits.open(slits.maskfile)
#         det_par = instrument.get_detector_par(det, hdu=hdul)
#
#         if name == 'keck_deimos':
#             specobjs_file = os.path.join(paths.root_dir(), 'Cooked', 'Science',
#                                          'spec1d_DE.20141021.35719-GOODSS_DEIMOS_20141021T095514.045.fits')
#
#         sobjs = specobjs.SpecObjs.from_fitsfile(specobjs_file)
#         # Init at null and remove the force extraction
#         idx_remove = []
#         for i, sobj in enumerate(sobjs):
#             if sobj.MASKDEF_EXTRACT:
#                 idx_remove.append(i)
#             else:
#                 sobj.MASKDEF_ID = None
#                 sobj.MASKDEF_OBJNAME = None
#                 sobj.RA = None
#                 sobj.DEC = None
#                 sobj.MASKDEF_EXTRACT = False
#         sobjs.remove_sobj(idx_remove)
#
#         if name == 'keck_deimos':
#             dither_off = None
#
#         # get object positions from slitmask design and slitmask offsets
#         calib_slits = slittrace.get_maskdef_objpos_offset_alldets(sobjs, [slits], [None],
#                                                                   [det_par['platescale']],
#                                                                   par['calibrations']['slitedges']['det_buffer'],
#                                                                   par['reduce']['slitmask'], dither_off=dither_off)
#         # determine if slitmask offsets exist and compute an average offsets over all the detectors
#         calib_slits = slittrace.average_maskdef_offset(calib_slits, det_par['platescale'], instrument.list_detectors())
#         # slitmask design matching and add undetected objects
#         sobjs = slittrace.assign_addobjs_alldets(sobjs, calib_slits, [None],
#                                                  [det_par['platescale']], par['reduce']['slitmask'],
#                                                  par['reduce']['findobj']['find_fwhm'])
#
#         # Test
#         if name == 'keck_deimos':
#             # Check if recover the maskdef assignment
#             assert sobjs[sobjs.SLITID == 1583].MASKDEF_OBJNAME == 'yg_21385', 'Wrong dithered DEIMOS MASKDEF_OBJNAME'
#             assert sobjs[sobjs.SLITID == 1583].RA == 53.11094583, 'Wrong object dithered DEIMOS RA'
#             assert sobjs[sobjs.SLITID == 1583].DEC == -27.72781111, 'Wrong object dithered DEIMOS DEC'
#             assert round(sobjs[sobjs.MASKDEF_OBJNAME == 'yg_21385'].SPAT_PIXPOS[0]) == 1578, \
#                 'Wrong object (yg_21385) location on the dithered DEIMOS slit'
