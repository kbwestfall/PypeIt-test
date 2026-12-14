# Migration ledger

Where each test from `tests/unit/` and `tests/vet/` went when it moved into the dataset
directories, `tests/datasets/<instrument>/<setup>/unit/` and `vet/`.  The migration is
complete: `tests/vet/` was deleted in Phase 6, batch C, and `tests/unit/` in Phase 7,
batch 4.  Only the new engine runs these tests.  Tests that needed no data moved to
PypeIt's `pypeit/tests/`.

Each row is one old test function (or fixture), named as `<file>::<function>` relative
to `tests/`.  The **New location** is relative to `tests/datasets/`; **split** means the
old test checked several datasets, and only the named dataset's part moved (the rest
stays in the old file until its dataset is migrated); **dropped** means it has no new
location, for the reason given.  Tests written to *scratch* used to write into the
reduction products, the working directory or PypeIt's `pypeit/tests/files/`; they now
write to the `dataset` fixture's scratch directory.  New files take the conventional
topic names listed in `tests/templates/README.rst`, so old files may be merged or
renamed.

## `shane_kast_blue/600_4310_d55` (Phase 5 pilot)

Abbreviated `kb/` below.

| Old test | New location | Notes |
|---|---|---|
| `unit/test_biasframe.py::test_process` | `kb/unit/test_buildimage.py::test_process` | |
| `unit/test_biasframe.py::test_io` | `kb/unit/test_buildimage.py::test_io` | scratch |
| `unit/test_calibrations.py::test_it_all` | `kb/unit/test_calibrations.py::test_it_all` | scratch |
| `unit/test_calibrations.py::test_reuse` | `kb/unit/test_calibrations.py::test_reuse` | scratch |
| `unit/test_dashboard_model.py::test_dashboard_model_derive` | `kb/unit/test_dashboard_model.py::test_dashboard_model_derive` | scratch; no longer skipped without raw data (it fails) |
| `unit/test_input_files.py::test_get_pypeitpar` | `kb/unit/test_input_files.py::test_get_pypeitpar` | scratch |
| `unit/test_load_images.py::test_load_kast` | `kb/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now also checks the image shape |
| `unit/test_metadata.py::test_rm_rows` | `kb/unit/test_metadata.py::test_rm_rows` | |
| `unit/test_processimage.py::test_instantiate` | `kb/unit/test_load_images.py::test_instantiate` | split; the `keck_deimos/830G_L_8400` part stays |
| `unit/test_processimage.py::test_continuum_subtraction` | `kb/unit/test_load_images.py::test_continuum_subtraction` | |
| `unit/test_pypeitsetup.py::test_init` | `kb/unit/test_setups.py::test_init` | |
| `unit/test_pypeitsetup.py::test_build_fitstbl` | `kb/unit/test_setups.py::test_build_fitstbl` | |
| `unit/test_pypeitsetup.py::test_image_type` | `kb/unit/test_setups.py::test_image_type` | |
| `unit/test_pypeitsetup.py::test_type` | `kb/unit/test_setups.py::test_type` | |
| `unit/test_pypeitsetup.py::test_run` | `kb/unit/test_setups.py::test_run` | |
| `unit/test_pypeitsetup.py::test_run_setup` | `kb/unit/test_setups.py::test_run_setup` | |
| `unit/test_ql.py::test_run_ql` | `kb/unit/test_quicklook.py::test_run_ql` | scratch |
| `unit/test_runcalibonly.py::test_run_pypeit_calib_only` | `kb/unit/test_calibrations.py::test_run_pypeit_calib_only` | scratch; its loop over three subsets of frames is now three parametrized cases |
| `unit/test_scienceimage.py::shane_kast_blue_sci_files` | dropped | a fixture no test used |
| `unit/test_scripts.py::test_trace_add_rm` | `kb/unit/test_scripts.py::test_trace_add_rm` | scratch |
| `unit/test_scripts.py::test_obslog` | `kb/unit/test_scripts.py::test_obslog` | scratch; now also checks that the log is written |
| `unit/test_setup_gui.py::test_metadata_model` | `kb/unit/test_setup_gui.py::test_metadata_model` | |
| `unit/test_setup_gui.py::test_commenting_out_files` | `kb/unit/test_setup_gui.py::test_commenting_out_files` | scratch |
| `unit/test_setup_gui.py::test_pypeit_file_model` | `kb/unit/test_setup_gui.py::test_pypeit_file_model` | scratch |
| `unit/test_setup_gui.py::test_pypeit_obslog_model` | `kb/unit/test_setup_gui.py::test_pypeit_obslog_model` | scratch |
| `unit/test_setups.py::test_setup_shane_kast_blue` | `kb/unit/test_setups.py::test_setup`, `::test_setup_all` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `vet/test_fluxspec.py::test_sensfunc` | `kb/vet/test_fluxing.py::test_sensfunc` | `requires_steps('sensfunc')`; scratch |
| `vet/test_fluxspec.py::test_flux` | `kb/vet/test_fluxing.py::test_flux` | `requires_steps('flux')` |
| `vet/test_quicklook.py::test_shane_kast_ql` | `kb/vet/test_quicklook.py::test_ql` | `requires_steps('ql')`; uses `helpers.quicklook.check_ql_products`; its loop over the five QL runs is now five parametrized cases; `quicklook = False` in a QL `.pypeit` file now fails (the old check passed on the string `'False'`) |
| `vet/test_scripts.py::test_show_1dspec` | `kb/vet/test_scripts.py::test_show_1dspec` | |
| `vet/test_scripts.py::test_show_2dspec` | `kb/vet/test_scripts.py::test_show_2dspec` | |
| `vet/test_scripts.py::test_view_fits_list` | `kb/vet/test_scripts.py::test_view_fits_list` | |
| `vet/test_scripts.py::test_view_fits_proc_fail` | `kb/vet/test_scripts.py::test_view_fits_proc_fail` | |
| `vet/test_scripts.py::test_chk_flat` | `kb/vet/test_scripts.py::test_chk_flat` | |
| `vet/test_scripts.py::test_chk_wavecalib` | `kb/vet/test_scripts.py::test_chk_wavecalib` | |
| `vet/test_scripts.py::test_identify` | `kb/vet/test_scripts.py::test_identify` | scratch; `xfail` on macOS, where `auto_id` fails (the old test too); passes on Linux |
| `vet/test_scripts.py::test_compare_sky` | `kb/vet/test_scripts.py::test_compare_sky` | |
| `vet/test_scripts.py::test_collate_1d` | `kb/vet/test_scripts.py::test_collate_1d` | split; the `keck_deimos/830G_M_8500` part stays.  The full-config-file checks now use this dataset's standard (they used the DEIMOS spectrum); scratch |
| `vet/test_scripts.py::test_parse_slits` | `kb/vet/test_scripts.py::test_parse_slits` | |
| `vet/test_scripts.py::test_run_to_calibstep` | `kb/vet/test_scripts.py::test_run_to_calibstep` | scratch, reusing copies of the calibrations |
| `vet/test_sensfunc.py::sensfunc_io_ir_test`, `::sensfunc_io_uvis_test`, `::sensfunc_io_tester` | dropped | never collected (the names don't start with `test_`), and written against an old `SensFunc` API (one `spec1d` file, `std_dict`, a two-argument `empty_sensfunc_table`), so revived it failed.  Writing a `SensFunc` with each algorithm is covered by PypeIt's `test_fluxspec.py::test_extinction_correction_*`, and the standard (Feige 66) by `kb/vet/test_fluxing.py::test_sensfunc` |
| `vet/test_skysub.py::test_skysub` | `kb/vet/test_skysub.py::test_skysub` | scratch, with copies of the calibrations |
| `vet/test_specutils.py::test_identify_as_spec1d_file` | `kb/vet/test_specutils.py::test_identify_as_spec1d_file` | split; the `gemini_gnirs_echelle/32_SB_SXD` part stays |
| `vet/test_specutils.py::test_identify_as_onespec_file` | `kb/vet/test_specutils.py::test_identify_as_onespec_file` | split, as above; `requires_steps('coadd1d')` |
| `vet/test_specutils.py::test_load_spec1d` | `kb/vet/test_specutils.py::test_load_spec1d` | split, as above |
| `vet/test_specutils.py::test_load_onespec` | `kb/vet/test_specutils.py::test_load_onespec` | split, as above; `requires_steps('coadd1d')` |
| `vet/test_step_by_step.py::test_shane_kast_blue` | `kb/vet/test_step_by_step.py::test_step_by_step` | `requires_steps('step_by_step')`; uses `helpers.step_by_step.compare_science_frames`; two parametrized cases (b24, b27) |
| `vet/test_wavetilts.py::test_instantiate_from_master` | `kb/vet/test_wavetilts.py::test_instantiate_from_calib` | |
| `vet/test_wavetilts.py::test_flexure` | `kb/vet/test_wavetilts.py::test_flexure` | now checks the shape of the result (it had no assertion) |
| `vet/test_wavetilts.py::test_run` | `kb/vet/test_wavetilts.py::test_run` | |

Not migrated: `vet/test_edgetrace.py::test_chk_kast_slits` is disabled (it is inside a
string literal) and reads the retired `Cooked` directory; it is left for Phase 6.

## Phase 6, batch H: `bok_bc`, `ldt_deveny`, `soar_goodman_blue`, `not_alfosc`, `mdm_modspec`, `subaru_focas`

| Old test | New location | Notes |
|---|---|---|
| `vet/test_extraction.py::test_bok_bc_manual` | `bok_bc/300/vet/test_extraction.py::test_manual_extraction` | the spec1d file by name (`d0034`), not by index in a sorted list; now also checks a manual extraction exists |
| `vet/test_coadd2d.py::test_offsets_with_user_obj_ids` | `ldt_deveny/DV1/vet/test_coadd2d.py::test_offsets_with_user_obj_ids` | its working directory is restored afterward (the old test left it changed) |
| `vet/test_coadd2d.py::test_default_basename_multi_spec2d` | `ldt_deveny/DV1/vet/test_coadd2d.py::test_default_basename_multi_spec2d` | |
| `vet/test_coadd2d.py::test_default_basename_single_spec2d` | `soar_goodman_blue/M1/vet/test_coadd2d.py::test_default_basename_single_spec2d` | |
| `vet/test_wavelengths.py::test_not_alfosc` | `not_alfosc/<grism>/vet/test_wavelengths.py::test_wavelength_rms`, for `grism3`, `grism4_nobin`, `grism5`, `grism7`, `grism10`, `grism11`, `grism17`, `grism18`, `grism19`, `grism20` | split, one test per dataset, each with the old threshold; uses `helpers.wavecalib.check_wavecalib_rms` |
| `vet/test_wavelengths.py::test_mdm_modspec` | `mdm_modspec/Echelle/vet/test_wavelengths.py::test_wavelength_rms` | uses `helpers.wavecalib.check_wavecalib_rms` |
| `vet/test_wavelengths.py::test_subaru_focas` | `subaru_focas/300B_None/vet/test_wavelengths.py::test_wavelength_rms` | uses `helpers.wavecalib.check_wavecalib_rms` (solution 1) |

## Phase 6, batch D: `keck_mosfire`, `keck_nires`

| Old test | New location | Notes |
|---|---|---|
| `vet/test_coadd2d.py::test_offsets_and_weights` | `keck_nires/ABBA_nostandard/vet/test_coadd2d.py::test_offsets_and_weights`, `keck_mosfire/long2pos1_H/vet/test_coadd2d.py::test_offsets_and_weights` | split into its two datasets; the working directory is restored afterward |
| `vet/test_echelles.py::test_keck_nires_orders` | `keck_nires/<setup>/vet/test_echelle.py::test_orders`, for `ABBA_wstandard`, `ABBA_nostandard`, `ABC_nostandard`, `ABpat_wstandard`, `ABBA_nostandard_faint` | split, one test per setup; uses `helpers.echelle.check_orders` |
| `vet/test_scripts.py::test_setup_coadd2d` | `keck_mosfire/mask1_K_with_continuum/vet/test_coadd2d.py::test_only_and_exclude_slits` | split; the `gemini_gnirs_echelle/32_SB_SXD` part stays.  The `.coadd2d` files are written to scratch (they were written into the products) |
| `vet/test_slitmask.py::test_assign_maskinfo_add_missing` | `keck_mosfire/J_multi/vet/test_slitmask.py::test_assign_maskinfo_add_missing` | split; the `keck_deimos/830G_M_8500` part stays.  Uses `helpers.slitmask.recover_maskdef_info`; the spectra are written to scratch (they were written to PypeIt's `pypeit/tests/files/`) |
| `vet/test_step_by_step.py::test_keck_mosfire` | `keck_mosfire/Y_long/vet/test_step_by_step.py::test_step_by_step` | `requires_steps('step_by_step')`; uses `helpers.step_by_step.compare_science_frames`; two parametrized cases |

## Phase 6, batch G: `gemini_gmos`, `shane_kast_red`, `shane_hamspec`

| Old test | New location | Notes |
|---|---|---|
| `vet/test_wavelengths.py::test_shane_kast_red` | `shane_kast_red/<setup>/vet/test_wavelengths.py::test_wavelength_rms`, for `300_7500_Ne`, `600_7500_d57`, `1200_5000_d57` | split, one test per dataset, each with the old threshold; uses `helpers.wavecalib.check_wavecalib_rms` |
| `vet/test_wavelengths.py::test_redoslits_kastr` | `shane_kast_red/600_5000_d46/vet/test_wavelengths.py::test_redo_slits` | its `.pypeit` file moved from `vet/files/` to the dataset's `vet/files/`.  Runs in scratch, on a copy of the calibrations (it used to flag a slit in the products' `Slits` file, and to rewrite the products' science frames) |
| `vet/test_flexure.py::test_spat_flexure_science` | `shane_kast_red/600_5000_d46/vet/test_flexure.py::test_spat_flexure_science` | split; the `keck_lris_blue`, `keck_hires`, `keck_esi` and `keck_deimos` parts stay.  Uses `helpers.flexure.check_spat_flexure_science` |
| `vet/test_wavelengths.py::test_gmos` | `gemini_gmos/<setup>/vet/test_wavelengths.py::test_wavelength_rms`, for `GS_HAM_B480_550`, `GS_HAM_R150_869` | split, one test per dataset; uses `helpers.wavecalib.check_wavecalib_rms` |
| `vet/test_slitmask.py::test_gmos_slitmask` | `gemini_gmos/GS_HAM_B600_MOS/vet/test_slitmask.py::test_maskdef_objects` | the spec1d file by pattern, without its time stamp |
| `vet/test_coadd2d.py::test_spat_spec_fract` | `gemini_gmos/GS_HAM_B600_MOS/vet/test_coadd2d.py::test_sampling_factors` | `requires_steps('coadd2d')`; reads the dataset's `.coadd2d` file |
| `vet/test_wavelengths.py::test_shane_hamspec` | `shane_hamspec/<setup>/vet/test_wavelengths.py::test_wavelength_orders`, for `Hamilton`, `Hamilton_e2v` | split, one test per dataset; uses `helpers.wavecalib.check_wavecalib_orders` |
| `vet/test_extraction.py::test_shane_hamspec_forced_extraction` | `shane_hamspec/<setup>/vet/test_extraction.py::test_forced_extraction`, for `Hamilton`, `Hamilton_e2v` | split, one test per dataset; uses `helpers.echelle.check_forced_center_extraction` (which replaces `_check_hamspec_sobjs`) |

## Phase 6, batch B: `keck_lris_blue`, `keck_lris_blue_orig`, `keck_lris_red`, `keck_lris_red_orig`, `keck_lris_red_mark4`

| Old test | New location | Notes |
|---|---|---|
| `vet/test_wavelengths.py::test_keck_lris_blue` | `keck_lris_blue/<setup>/vet/test_wavelengths.py::test_wavelength_rms`, for `multi_300_5000_d680`, `long_400_3400_d560`, `long_600_4000_d560` | split, one test per dataset, each with the old threshold on every slit; uses `helpers.wavecalib.check_wavecalib_rms` (`index=None`), with a calibration pattern that must match exactly one file (it used the first file of an unsorted glob) |
| `vet/test_wavelengths.py::test_keck_lris_blue_orig` | `keck_lris_blue_orig/<setup>/vet/test_wavelengths.py::test_wavelength_rms`, for `long_600_4000_d500`, `multi_1200_3400_d460` | as above |
| `vet/test_wavelengths.py::test_keck_lris_red` | `keck_lris_red/<setup>/vet/test_wavelengths.py::test_wavelength_rms`, for the ten setups it named | as above |
| `vet/test_wavelengths.py::test_keck_lris_red_orig` | `keck_lris_red_orig/<setup>/vet/test_wavelengths.py::test_wavelength_rms`, for its nine setups | as above |
| `vet/test_wavelengths.py::test_keck_lris_red_mark4` | `keck_lris_red_mark4/<setup>/vet/test_wavelengths.py::test_wavelength_rms`, for `long_400_8500_d560`, `long_600_10000_d680` | as above |
| `vet/test_edgetrace.py::test_addrm_slit` | `keck_lris_red/multi_400_8500_d560/vet/test_edgetrace.py::test_add_remove_slit` | |
| `vet/test_edgetrace.py::test_sobel_enhance` | `keck_lris_blue/long_600_4000_d560/vet/test_edgetrace.py::test_sobel_enhance` | |
| `vet/test_scripts.py::test_chk_edges` | `keck_lris_red/multi_400_8500_d560/vet/test_scripts.py::test_chk_edges` | still needs ginga |
| `vet/test_quicklook.py::test_keck_lris_red_ql` | `keck_lris_red/long_600_7500_d560/vet/test_quicklook.py::test_ql_det` | `requires_steps('ql')`; uses `helpers.quicklook.check_ql_products` |
| `vet/test_slitmask.py::test_lris_blue_slitmask` | `keck_lris_blue/multi_600_4000_slitmask/vet/test_slitmask.py::test_maskdef_objects` | uses `helpers.slitmask.check_maskdef_objects`; the spec1d file by pattern, without its time stamp |
| `vet/test_slitmask.py::test_lris_red_mark4_slitmask` | `keck_lris_red_mark4/multi_600_10000_slitmask/vet/test_slitmask.py::test_maskdef_objects` | as above |
| `vet/test_ncpu.py` (5 tests, parametrized) | `keck_lris_blue/multi_600_4000_slitmask/vet/test_ncpu.py`, the same 5 tests | split; the `keck_deimos` and `mmt_binospec` cases stay.  `requires_steps('ncpu')`; the logic moved to `helpers.ncpu`.  `test_ncpu_registration_matches_dev_suite` stays: it checks the old module's fallback list |
| `vet/test_sensfunc.py::test_sensfunc_from_onespec` | `keck_lris_red_mark4/long_600_10000_d680/vet/test_sensfunc.py::test_sensfunc_from_onespec` | parametrized by algorithm (`IR`, `UVIS`); writes to scratch (it wrote the coadd and sensitivity files into the working directory) |
| `vet/test_flexure.py::test_spat_flexure` | `keck_lris_red/multi_600_5000_d560/vet/test_flexure.py::test_spat_flexure` | the spec2d file by pattern, without its time stamp |
| `vet/test_flexure.py::test_spat_flexure_science` | `keck_lris_blue/multi_600_4000_d560_slitless/vet/test_flexure.py::test_spat_flexure_science` | split; the `keck_hires`, `keck_esi` and `keck_deimos` parts stay.  Uses `helpers.flexure.check_spat_flexure_science` |
| `vet/test_flexure.py::test_spat_flexure_tilts` | `keck_lris_red_mark4/long_600_10000_d680/vet/test_flexure.py::test_spat_flexure_tilts` | its message about the maximum lag said 10 while checking 20 |

## Phase 6, batch F: `vlt_xshooter`, `magellan_mage`, `magellan_fire`, `gemini_gnirs_echelle`

| Old test | New location | Notes |
|---|---|---|
| `vet/test_echelles.py::test_vlt_xshooter_orders` | `vlt_xshooter/<setup>/vet/test_echelle.py::test_orders`, for its 11 setups | split, one test per dataset; uses `helpers.echelle.check_orders` |
| `vet/test_echelles.py::test_magellan_mage_orders` | `magellan_mage/1x1/vet/test_echelle.py::test_orders` | as above |
| `vet/test_echelles.py::test_magellan_fire_orders` | `magellan_fire/<setup>/vet/test_echelle.py::test_orders`, for `FIRE_Echelle`, `FIRE_Long` | as above |
| `vet/test_echelles.py::test_gemini_gnirs_orders` | `gemini_gnirs_echelle/<setup>/vet/test_echelle.py::test_orders`, for `10_LB_SXD`, `32_SB_SXD` | as above |
| `vet/test_extraction.py::test_ech_manual` | `vlt_xshooter/VIS_manual/vet/test_extraction.py::test_manual_extraction` | the spec1d file by name (the second science frame), not by index in a sorted list |
| `vet/test_specutils.py::test_identify_as_pypeit_file` | `gemini_gnirs_echelle/32_SB_SXD/vet/test_specutils.py::test_identify_as_pypeit_file` | parametrized by file, each case marked with the step that writes it; files by pattern, without time stamps |
| `vet/test_specutils.py::test_identify_as_spec1d_file` | `gemini_gnirs_echelle/32_SB_SXD/vet/test_specutils.py::test_identify_as_spec1d_file` | as above |
| `vet/test_specutils.py::test_identify_as_onespec_file` | `gemini_gnirs_echelle/32_SB_SXD/vet/test_specutils.py::test_identify_as_onespec_file` | as above |
| `vet/test_specutils.py::test_load_spec1d` | `gemini_gnirs_echelle/32_SB_SXD/vet/test_specutils.py::test_load_spec1d` | |
| `vet/test_specutils.py::test_load_onespec` | `gemini_gnirs_echelle/32_SB_SXD/vet/test_specutils.py::test_load_onespec` | parametrized as above |
| `vet/test_scripts.py::test_setup_coadd2d` | `gemini_gnirs_echelle/32_SB_SXD/vet/test_coadd2d.py::test_setup_coadd2d` | the rest of the split (see batch D).  The `.coadd2d` files are written to scratch (they were written into the products) |
| `vet/test_flux_coadd1d.py::test_flux_setup_vlt_xshooter` | `vlt_xshooter/VIS_2x1/vet/test_flux_coadd1d.py::test_flux_and_coadd_vis_nir` | reads `vlt_xshooter/NIR`, `NIR_Feige110` and `VIS_1x1_Feige110` (`depends_on`, `requires_datasets`); skipped unless they are in the same run.  Uses `helpers.fluxing`.  Fluxes copies of the spec1d files in scratch and writes there (it fluxed the products in place and wrote into `REDUX_OUT/vlt_xshooter`) |
| `vet/test_flux_coadd1d.py::test_feige110_ltt3218` | `vlt_xshooter/VIS_1x1_Feige110/vet/test_flux_coadd1d.py::test_cross_flux_standards` | reads `NIR_Feige110`, `VIS_1x1_LTT3218` and `NIR_LTT3218`, as above; its two `.coadd1d` files moved from `input_files/coadd1d/` to the dataset's `vet/files/` |

## Phase 6, batch E: `keck_kcwi`, `keck_kcrm`, `mmt_binospec`, `mmt_binospec_ifu`

| Old test | New location | Notes |
|---|---|---|
| `vet/test_datacube_afterburn.py::test_coadd3d_files_reference_correct_spec2d` (parametrized) | `keck_kcwi/large_bl/vet/test_datacube.py::test_coadd3d_file`, `keck_kcrm/large_rl/vet/test_datacube.py::test_coadd3d_file` | split, one test per dataset, parametrized by target; `requires_steps('datacube_setup')`.  Uses `helpers.datacube` |
| `vet/test_datacube_afterburn.py::test_datacube_shape` (parametrized) | `<dataset>/vet/test_datacube.py::test_datacube_shape`, for the same two datasets | as above; `requires_steps('datacube_coadd')` |
| `vet/test_datacube_afterburn.py::test_whitelight_matches_cube` (parametrized) | `<dataset>/vet/test_datacube.py::test_whitelight_matches_cube`, as above | as above |
| `vet/test_datacube_afterburn.py::test_gd50_extraction_finds_single_source` (parametrized) | `<dataset>/vet/test_datacube.py::test_gd50_single_source`, as above | as above; `requires_steps('datacube_extract')` |
| `vet/test_datacube_afterburn.py::test_gd50_coordinates_match_across_datasets` | `<dataset>/vet/test_datacube.py::test_gd50_position`, as above | replaced: each dataset's gd50 position must be within 0.7 arcsec (about half a large-slicer slice) of the position stored in its test, from the 2026-12-11 reductions.  The old test required the KCWI and KCRM positions to agree within 2 arcsec (they differ by 1.58), so it needed both datasets |
| `vet/test_datacube.py::test_coadd_datacube` | `keck_kcwi/small_bh2_4200/vet/test_datacube.py::test_coadd_datacube` | runs in scratch (it wrote the cubes and the sensitivity function into the working directory, and deleted them); the `.sens` file from the dataset directory |
| `vet/test_datacube.py::test_residuals` | `keck_kcwi/small_bh2_4200/vet/test_datacube.py::test_residuals` | still disabled, now with `skip` (it returned at once) for Issue 1951; runs in scratch |
| `vet/test_scattlight.py::test_scattlight_keckkcwi` | `keck_kcwi/small_bh2_4200/vet/test_scattlight.py::test_scattlight` | the ESI test stays (batch C).  The logic moved to `helpers.scattlight` |
| `vet/test_ncpu.py` (5 tests, parametrized) | `mmt_binospec/Longslit_G1000/vet/test_ncpu.py`, the same 5 tests | split; the `keck_deimos` case stays |
| `vet/test_binospec_ifu.py::test_binospec_ifu_cube_from_spec1d` | `mmt_binospec_ifu/G270/vet/test_datacube.py::test_cube_from_spec1d` | writes the cube to scratch (it wrote into the products' `Science`, and deleted it) |
| `vet/test_binospec_ifu.py::test_binospec_ifu_extract` | `mmt_binospec_ifu/G270/vet/test_datacube.py::test_extract` | writes the spectrum to scratch, as above |
| `vet/test_binospec_ifu.py::test_binospec_ifu_sky_fiber_skymodel` | `mmt_binospec_ifu/G270_Sky/vet/test_skysub.py::test_sky_fiber_skymodel` | |
| `vet/test_binospec_ifu.py::test_binospec_ifu_joint_fit_fiber_selection` | `mmt_binospec_ifu/G270/vet/test_skysub.py::test_joint_fit_fibers`, `mmt_binospec_ifu/G270_Sky/vet/test_skysub.py::test_joint_fit_fibers` | split, one check per dataset: science fibers used with `joint_fit_use_sci = True`, none with False.  Uses `helpers.fiber_skysub`; the `run_pypeit` log by name |

## Phase 6, batch A: `keck_deimos`

| Old test | New location | Notes |
|---|---|---|
| `vet/test_wavelengths.py::test_deimos` | `keck_deimos/<setup>/vet/test_wavelengths.py::test_wavelength_rms`, for `1200B_LVM_5200`, `600ZD_M_6500`, `900ZD_LVM_5500` | split, one test per dataset, each with its old index and threshold; uses `helpers.wavecalib.check_wavecalib_rms` |
| `vet/test_collate1d.py::test_collate_1d` | `keck_deimos/830G_M_8500/vet/test_collate1d.py::test_collate_1d` | `requires_steps('collate1d')` |
| `vet/test_scripts.py::test_collate_1d` | `keck_deimos/830G_M_8500/vet/test_scripts.py::test_collate_1d` | the rest of the split (see the pilot); the `.collate1d` file and the script's outputs in scratch (it changed into `tmp_path` and didn't change back) |
| `vet/test_scripts.py::test_rectify_2dspec` | `keck_deimos/600ZD_tilted/vet/test_scripts.py::test_rectify_2dspec` | parametrized by rotation; rectifies a copy of the spec2d file in scratch (it wrote into the products' `Science`, and deleted the output); the spec2d file by pattern, without its time stamp ; the wavelength-value check is split into `test_rectify_2dspec_wavelength`, a strict `xfail` until the PypeIt `spatflex` branch merges (on `develop` the value is 8162.45, not 8158.24) |
| `vet/test_flexure.py::test_spat_flexure_science` | `keck_deimos/830G_LVM_8400/vet/test_flexure.py::test_spat_flexure_science` | split; the `keck_hires` and `keck_esi` parts stay (batch C).  Uses `helpers.flexure.check_spat_flexure_science` |
| `vet/test_flexure.py::test_flex_multi` | `keck_deimos/830G_M_8500/vet/test_flexure.py::test_flex_multi` | writes to scratch (it wrote into PypeIt's `tests/files`); the spec1d file by pattern |
| `vet/test_quicklook.py::test_keck_deimos_ql` | `keck_deimos/600ZD_M_6500/vet/test_quicklook.py::test_ql_maskid`, `test_ql_slitspatnum` | split by run; `requires_steps('ql')`; uses `helpers.quicklook.check_ql_products` |
| `vet/test_step_by_step.py::test_keck_deimos` | `keck_deimos/600ZD_tilted/vet/test_step_by_step.py::test_step_by_step` | `requires_steps('step_by_step')`; uses `helpers.step_by_step.compare_science_frames` |
| `vet/test_ncpu.py` (5 tests, parametrized) | `keck_deimos/830G_M_8500/vet/test_ncpu.py`, the same 5 tests | the last case; `vet/test_ncpu.py` is deleted, with `test_ncpu_registration_matches_dev_suite`, which only checked that module's fallback list |
| `vet/test_slitmask.py::test_assign_maskinfo_add_missing` | `keck_deimos/830G_M_8500/vet/test_slitmask.py::test_assign_maskinfo_add_missing` | the rest of the split (see batch D); uses `helpers.slitmask.recover_maskdef_info`; the spec1d file by pattern |
| `vet/test_slitmask.py::test_deimosslitmask` | `keck_deimos/830G_M_8500/unit/test_slitmask.py::test_deimos_slitmask` | reads only the raw data, so it is a unit test |
| `vet/test_slitmask.py::test_deimos_flipped_slitpa` | `keck_deimos/600ZD_M_6500/vet/test_slitmask.py::test_deimos_flipped_slitpa` | the spec1d file by pattern, without its time stamp |
| `vet/test_slitmask.py::test_dith_obs` (commented out) | not migrated | reads the `Cooked` directory, which no longer exists; dropped in batch C |

## Phase 6, batch C: `keck_hires`, `keck_esi`

| Old test | New location | Notes |
|---|---|---|
| `vet/test_wavelengths.py::test_keck_hires` | `keck_hires/<setup>/vet/test_wavelengths.py::test_wavelength_rms`, for its 9 setups | split, one test per dataset, each with its old threshold on every solution; uses `helpers.wavecalib.check_wavecalib_rms` |
| `vet/test_echelles.py::test_keck_hires_orders` (commented out) | `keck_hires/<setup>/vet/test_echelle.py::test_orders`, for all 12 setups | ported with `helpers.echelle.check_orders` (`MSC01`, `max_bad=3`), and marked `skip`: disabled since 2023 without a recorded reason, to be brought back after the cut-over |
| `vet/test_flexure.py::test_spat_flexure_science` | `keck_hires/Q1009+2956_G10H_BLUE_C5_ECH_-0.00_XD_1.02_1x3/vet/test_flexure.py`, `keck_esi/Ech_2x1/vet/test_flexure.py` (`test_spat_flexure_science`) | the last parts of the split; uses `helpers.flexure.check_spat_flexure_science` |
| `vet/test_flux_coadd1d.py::test_keck_hires` | `keck_hires/J0100+2802_H204Hr_RED_C1_ECH_-0.82_XD_1.62_1x2/vet/test_flux_coadd1d.py::test_flux_and_coadd` | reads `ECH_0.75_XD_1.69_1x2` (`depends_on`, `requires_datasets`); skipped unless it is in the same run.  Uses `helpers.fluxing`; fluxes copies in scratch and writes there (it fluxed the products in place and wrote into `REDUX_OUT/keck_hires`) |
| `vet/test_flux_coadd1d.py` helpers (`flux_and_validate`, `coadd`, `run_flux_setup`) | `helpers.fluxing` (batch F) | |
| `vet/test_scattlight.py::test_scattlight_keckesi` | `keck_esi/Ech_1x1/vet/test_scattlight.py::test_scattlight` | uses `helpers.scattlight` (batch E) |
| `vet/test_findobj.py::esi_data` (fixture) | `keck_esi/Ech_1x1/vet/test_findobj.py::esi_data` | the files by pattern, without their time stamps |
| `vet/test_findobj.py::test_fill_in_orders_plate_scale_conversion` | `keck_esi/Ech_1x1/vet/test_findobj.py::test_fill_in_orders_plate_scale_conversion` | |
| `vet/test_findobj.py::test_ech_findobj_ineach_order_maxshift` | `keck_esi/Ech_1x1/vet/test_findobj.py::test_ech_findobj_ineach_order_maxshift` | |
| `vet/test_edgetrace.py` (4 tests, commented out) | dropped | read the `Cooked` directory, which no longer exists |
| `vet/test_slitmask.py::test_dith_obs` (commented out) | dropped | as above |
| `vet/conftest.py::redux_out` (fixture) | dropped | `tests/vet/` is deleted; the old engine no longer runs vet tests |

## Phase 7, batch 1: data-only datasets and unit-test dependencies

No tests move in this batch.  It registers the 11 raw directories that only unit tests
read as data-only datasets (no steps; the registry's `_data_only_setups`):
`bok_bc/600`, `keck_deimos/1200G_Cooper`, `keck_deimos/1200G_alignslit`,
`keck_deimos/600ZD_M_7500`, `keck_deimos/830G_L_8400`, `keck_deimos/830G_M_8600`,
`keck_esi/1arc_1x1`, `keck_kcrm/low_rl`, `keck_nirspec_high/Hband`, `magellan_fire/FIRE`
and `wht_isis_blue/long_R300B_d5300`.  It also lets a unit test read the raw data of the
datasets in its dataset's `depends_on` (`requires_datasets`), for the tests that combine
several setups and can't be split.

## Phase 7, batch 2: the generic sweeps

`unit/test_load_images.py`, `unit/test_construct_basename.py` and
`unit/test_spectrographs.py` moved whole; `unit/test_setups.py` keeps only its tests that
combine several setups (batch 3).  Each case became a short test in its dataset's
`unit/test_load_images.py`, `unit/test_spectrographs.py` (file search, raw-image and
bad-pixel-mask shapes, output basenames, the Hamspec detector eras) or
`unit/test_setups.py`, calling `helpers.images`, `helpers.spectrographs` or
`helpers.setups`.  The loops over independent setups (the X-Shooter VIS frames, the
Hamspec eras, DeVeny DV1-DV9) were split, one test per setup.

| Old test | New location | Notes |
|---|---|---|
| `unit/test_load_images.py::test_load_deimos` | `keck_deimos/830G_L_8400/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_lris` | `keck_lris_blue/long_400_3400_d560/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_nires` | `keck_nires/ABBA_wstandard/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_nirspec` | `keck_nirspec_low/LOW_NIRSPEC-1/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_vlt_xshooter_uvb` | `vlt_xshooter/UVB_1x1/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_vlt_xshooter_vis` | `vlt_xshooter/VIS_1x1/unit/test_load_images.py::test_load_image` | split; uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_vlt_xshooter_vis` | `vlt_xshooter/VIS_2x1/unit/test_load_images.py::test_load_image` | split; uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_vlt_xshooter_vis` | `vlt_xshooter/VIS_2x2/unit/test_load_images.py::test_load_image` | split; uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_vlt_xshooter_nir` | `vlt_xshooter/NIR/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_gnirs` | `gemini_gnirs_echelle/32_SB_SXD/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_mage` | `magellan_mage/1x1/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_gmos` | `gemini_gmos/GS_HAM_R400_700/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_osiris` | `gtc_osiris/R2500R/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_int_ids` | `int_ids_eev10/INT_20201218/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_bok` | `bok_bc/600/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_efosc2` | `ntt_efosc2/gr6/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_goodman` | `soar_goodman_red/M2/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_deveny` | `ldt_deveny/DV2/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_fire` | `magellan_fire/FIRE/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_modspec` | `mdm_modspec/Echelle/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_apf_levy` | `apf_levy/W_decker/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_load_images.py::test_load_mmt_binospec` | `mmt_binospec/Multislit_G270/unit/test_load_images.py::test_load_image` | uses `helpers.images.grab_img`; now checks the image dimensions |
| `unit/test_spectrographs.py::test_filesearch` | `aat_uhrf/3875/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `bok_bc/300/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `gemini_flamingos2/HK_HK/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `gemini_gnirs_echelle/32_SB_SXD/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `gemini_gnirs_ifu/LR_IFU_32mm/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `gtc_osiris/R1000B/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_deimos/1200B_LVM_5200/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_esi/1arc_1x1/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_hires/HS1700+6416_H45aH_RED_B2_ECH_0.00_XD_-0.00_1x2/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_kcrm/low_rl/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_kcwi/medium_bl/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_lris_blue/long_400_3400_d560/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_lris_blue_orig/long_600_4000_d500/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_lris_red/long_150_7500_d560/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_lris_red_mark4/long_400_8500_d560/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_lris_red_orig/long_1200_7500_d560/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_mosfire/J2_long/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_nires/ABBA_wstandard/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `keck_nirspec_high/Hband/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `ldt_deveny/DV6/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `magellan_fire/FIRE/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `magellan_mage/1x1/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `mdm_modspec/Echelle/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `mmt_binospec/Longslit_G600/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `mmt_bluechannel/300l/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `mmt_mmirs/HK_zJ/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `not_alfosc/grism10/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `ntt_efosc2/gr4/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `p200_dbsp_blue/1200_5000_d55/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `p200_dbsp_red/1200_7100_d68/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `p200_tspec/TSPEC/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `shane_hamspec/Hamilton/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `shane_hamspec/Hamilton_e2v/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `shane_kast_blue/452_3306_d57/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `shane_kast_red/1200_5000_d57/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `soar_goodman_blue/M1/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `tng_dolores/LRB/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `vlt_fors2/300I/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `vlt_sinfoni/K_0.8/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `vlt_uves_blue/346/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `vlt_uves_red/760/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_filesearch` | `wht_isis_blue/long_R300B_d5300/unit/test_spectrographs.py::test_find_raw_files` | split, one test per row of the table; uses `helpers.spectrographs.check_file_search` |
| `unit/test_spectrographs.py::test_mdm_osmos` | `mdm_osmos/MDM4K/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_gemini_flamingos` | `gemini_flamingos2/HK_HK/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_gemini_gnirs` | `gemini_gnirs_echelle/32_SB_SXD/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm`; the spectrograph is `gemini_gnirs_echelle`, not the GNIRS base class, which has no name |
| `unit/test_spectrographs.py::test_lbt_luci_ii` | `lbt_luci/LUCI-II/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_lbt_luci_i` | `lbt_luci/LUCI-I/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_gemini_gmos_gmossham` | `gemini_gmos/GS_HAM_R400_700/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_gemini_gmos_gmossham_mosaic` | `gemini_gmos/GS_HAM_R400_700/unit/test_spectrographs.py::test_read_raw_and_bpm_mosaic` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_magellanfire_echelle` | `magellan_fire/FIRE_Echelle/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_magellanfire_long` | `magellan_fire/FIRE_Long/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_keckdeimos` | `keck_deimos/830G_L_8400/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_kecklrisblue` | `keck_lris_blue/long_400_3400_d560/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_kecklrisred` | `keck_lris_red/long_600_7500_d560/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_kecknirspec` | `keck_nirspec_low/LOW_NIRSPEC-1/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_shanekastredret` | `shane_kast_red/600_7500_d55_ret/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_vltxshooteruvb` | `vlt_xshooter/UVB_1x1/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_vltxshootervis` | `vlt_xshooter/VIS_1x1/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_spectrographs.py::test_vltxshooternir` | `vlt_xshooter/NIR/unit/test_spectrographs.py::test_read_raw_and_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_construct_basename.py::test_construct_basename_aat_uhrf` | `aat_uhrf/3875/unit/test_spectrographs.py::test_construct_basename` | uses `helpers.spectrographs.construct_basename`; the separate checks that the extension is stripped are implied by the equality |
| `unit/test_construct_basename.py::test_construct_basename_wht_isis_blue` | `wht_isis_blue/long_R300B_d5300/unit/test_spectrographs.py::test_construct_basename` | uses `helpers.spectrographs.construct_basename`; the separate checks that the extension is stripped are implied by the equality |
| `unit/test_construct_basename.py::test_construct_basename_gemini_gnirs` | `gemini_gnirs_echelle/10_LB_SXD/unit/test_spectrographs.py::test_construct_basename` | uses `helpers.spectrographs.construct_basename`; the separate checks that the extension is stripped are implied by the equality |
| `unit/test_construct_basename.py::test_construct_basename_gemini_gmos_fitsgz` | `gemini_gmos/GS_HAM_R400_700/unit/test_spectrographs.py::test_construct_basename` | uses `helpers.spectrographs.construct_basename`; the separate checks that the extension is stripped are implied by the equality |
| `unit/test_construct_basename.py::test_construct_basename_gemini_gmos_fitsbz2` | `gemini_gmos/GS_HAM_R400_795_SENS/unit/test_spectrographs.py::test_construct_basename` | uses `helpers.spectrographs.construct_basename`; the separate checks that the extension is stripped are implied by the equality |
| `unit/test_construct_basename.py::test_construct_basename_soar_goodman` | `soar_goodman_red/M2/unit/test_spectrographs.py::test_construct_basename` | uses `helpers.spectrographs.construct_basename`; the separate checks that the extension is stripped are implied by the equality |
| `unit/test_construct_basename.py::test_construct_basename_mdm_modspec` | `mdm_modspec/Echelle/unit/test_spectrographs.py::test_construct_basename` | uses `helpers.spectrographs.construct_basename`; the separate checks that the extension is stripped are implied by the equality |
| `unit/test_spectrographs.py::test_shane_hamspec_era_archives` | `shane_hamspec/Hamilton/unit/test_spectrographs.py::test_era_archives` | split: the two eras were independent cases; uses `helpers.spectrographs.detector_and_echelle_archives` |
| `unit/test_spectrographs.py::test_shane_hamspec_era_archives` | `shane_hamspec/Hamilton_e2v/unit/test_spectrographs.py::test_era_archives` | split: the two eras were independent cases; uses `helpers.spectrographs.detector_and_echelle_archives` |
| `unit/test_setups.py::test_setup_keck_lris_red_mark4` | `keck_lris_red_mark4/long_400_8500_d560/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_keck_lris_red` | `keck_lris_red/multi_400_8500_d560/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_keck_lris_red_orig` | `keck_lris_red_orig/long_300_5000/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_keck_lris_blue` | `keck_lris_blue/multi_600_4000_d560/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_keck_lris_blue_orig` | `keck_lris_blue_orig/long_600_4000_d500/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_shane_kast_red` | `shane_kast_red/600_7500_d55_ret/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_keck_deimos` | `keck_deimos/830G_M_8600/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_keck_mosfire` | `keck_mosfire/J_multi/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_keck_nires` | `keck_nires/ABBA_wstandard/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_keck_nirspec` | `keck_nirspec_low/LOW_NIRSPEC-1/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_magellan_mage` | `magellan_mage/1x1/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_magellan_fire` | `magellan_fire/FIRE/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_wht_isis_blue` | `wht_isis_blue/long_R300B_d5300/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_vlt_xshooter_uvb` | `vlt_xshooter/UVB_1x1/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_vlt_xshooter_vis` | `vlt_xshooter/VIS_1x1/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_vlt_xshooter_nir` | `vlt_xshooter/NIR/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_gemini_gnirs` | `gemini_gnirs_echelle/32_SB_SXD/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_not_alfosc` | `not_alfosc/grism4/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_not_alfosc` | `not_alfosc/grism4/unit/test_setups.py::test_setup_cfg_A` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_vlt_fors2` | `vlt_fors2/300I/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_apf_levy` | `apf_levy/W_decker/unit/test_setups.py::test_setup` | uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV1/unit/test_setups.py::test_setup` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV1/unit/test_setups.py::test_setup_cfg_A` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV2/unit/test_setups.py::test_setup` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV2/unit/test_setups.py::test_setup_cfg_A` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV3/unit/test_setups.py::test_setup` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV3/unit/test_setups.py::test_setup_cfg_A` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV4/unit/test_setups.py::test_setup` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV4/unit/test_setups.py::test_setup_cfg_A` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV5/unit/test_setups.py::test_setup` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV5/unit/test_setups.py::test_setup_cfg_A` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV6/unit/test_setups.py::test_setup` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV6/unit/test_setups.py::test_setup_cfg_A` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV7/unit/test_setups.py::test_setup` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV7/unit/test_setups.py::test_setup_cfg_A` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV8/unit/test_setups.py::test_setup` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV8/unit/test_setups.py::test_setup_cfg_A` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV9/unit/test_setups.py::test_setup` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_ldt_deveny` | `ldt_deveny/DV9/unit/test_setups.py::test_setup_cfg_A` | split; uses `helpers.setups.check_pypeit_setup`; scratch |
| `unit/test_setups.py::test_setup_param_block` | `ldt_deveny/DV8/unit/test_setups.py::test_setup_param_block` | scratch |
| `unit/test_spectrographs.py::test_kecknires` | dropped | only instantiated the spectrograph, which PypeIt's `test_spectrographs.py::test_load_spectrograph` covers (decision 6) |
| `unit/test_spectrographs.py::test_shanekastred` | dropped | as above |
| `unit/test_spectrographs.py::test_tngdolores` | dropped | as above |

## Phase 7, batch 3: the Keck instrument tests and the multi-setup tests

Every remaining test file in `tests/unit/` moved, except `test_setup_gui.py`, `test_input_files.py`
and `test_wmko_flux_std.py` (batch 4).  The tests that combine several setups of one
instrument read the other setups' raw data through `requires_datasets` (Phase 7 decision 1),
declared in the registry's `_dataset_dependencies`.  The tests that need no data moved to
PypeIt (decision 5).

| Old test | New location | Notes |
|---|---|---|
| `unit/test_frametype.py::test_deimos` | `keck_deimos/1200B_LVM_5200/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/1200B_M_5200/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/1200G_M_5500/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/1200G_M_7750/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/600ZD_M_6500/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/600ZD_tilted/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/830G_LVM_8400/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/830G_L_8100/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/830G_M_8100_26/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/830G_M_8500/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/830G_M_9000_dither/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/900ZD_LVM_5500/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/900ZD_M_6000/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch; now compares the frame types too (it checked only that each calibration frame was typed; decision 4) |
| `unit/test_frametype.py::test_mosfire` | `keck_mosfire/Y_multi/unit/test_frametype.py::test_frame_types` | split; checks every frame, science and standard included, as the old test did; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_mosfire` | `keck_mosfire/mask1_K_with_continuum/unit/test_frametype.py::test_frame_types` | split; checks every frame, science and standard included, as the old test did; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_mosfire` | `keck_mosfire/mask1_J_with_continuum/unit/test_frametype.py::test_frame_types` | split; checks every frame, science and standard included, as the old test did; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_nires` | `keck_nires/ABBA_nostandard/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_nires` | `keck_nires/ABBA_nostandard_faint/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_nires` | `keck_nires/ABBA_wstandard/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_nires` | `keck_nires/ABC_nostandard/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_nires` | `keck_nires/ABpat_wstandard/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red` | `keck_lris_red/long_600_7500_d560/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red` | `keck_lris_red/multi_1200_9000_d680/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red` | `keck_lris_red/multi_1200_9000_d680_1x2/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red` | `keck_lris_red/long_400_8500_longread/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red` | `keck_lris_red/long_600_10000_d680/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red` | `keck_lris_red/long_150_7500_d560/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red` | `keck_lris_red/long_300_5000_d560/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red` | `keck_lris_red/long_1200_7500_d560/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red` | `keck_lris_red/mulit_831_8200_d560/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red` | `keck_lris_red/multi_900_5500_d560/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red_orig` | `keck_lris_red_orig/long_1200_7500_d560/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red_orig` | `keck_lris_red_orig/long_150_7500_d500/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red_orig` | `keck_lris_red_orig/long_300_5000/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red_orig` | `keck_lris_red_orig/long_400_8500_d560/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red_orig` | `keck_lris_red_orig/long_600_10000_d460/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red_orig` | `keck_lris_red_orig/long_600_7500_d680/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red_orig` | `keck_lris_red_orig/long_831_8200_d460/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red_orig` | `keck_lris_red_orig/long_900_5500_d560/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red_orig` | `keck_lris_red_orig/multi_600_5000_d500/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_red_mark4` | `keck_lris_red_mark4/multi_600_10000_slitmask/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_blue` | `keck_lris_blue/multi_300_5000_d680/unit/test_frametype.py::test_frame_types` | split; ignores the pixel flats, as the old loop did; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_blue` | `keck_lris_blue/multi_600_4000_slitmask/unit/test_frametype.py::test_frame_types` | split; ignores the pixel flats, as the old loop did; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_blue_orig` | `keck_lris_blue_orig/long_600_4000_d500/unit/test_frametype.py::test_frame_types` | split; ignores the pixel flats, as the old loop did; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_lris_blue_orig` | `keck_lris_blue_orig/multi_1200_3400_d460/unit/test_frametype.py::test_frame_types` | split; ignores the pixel flats, as the old loop did; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_hires` | `keck_hires/J0306+1853_U074_RED_C2_ECH_0.72_XD_1.42_1x3/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_hires` | `keck_hires/J1218+2951_U116Hr_RED_C5_ECH_-0.22_XD_0.21_1x2/unit/test_frametype.py::test_frame_types` | split; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_shane_hamspec` | `shane_hamspec/Hamilton/unit/test_frametype.py::test_frame_types` | split; checks every frame, science and standard included, as the old test did; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_frametype.py::test_shane_hamspec` | `shane_hamspec/Hamilton_e2v/unit/test_frametype.py::test_frame_types` | split; checks every frame, science and standard included, as the old test did; uses `helpers.setups.check_frame_types`; scratch |
| `unit/test_bpmimage.py::test_keck_lris_red` | `keck_lris_red/long_600_7500_d560/unit/test_spectrographs.py::test_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_bpmimage.py::test_keck_deimos` | `keck_deimos/830G_L_8400/unit/test_spectrographs.py::test_bpm` | uses `helpers.spectrographs.read_raw_and_bpm` |
| `unit/test_buildimage.py::test_combine_deimos_flats` | `keck_deimos/830G_L_8400/unit/test_buildimage.py::test_combine_flats` |  |
| `unit/test_buildimage.py::test_lris_red_biases` | `keck_lris_red/multi_600_5000_d560/unit/test_buildimage.py::test_combine_biases` | now asserts the result is a 2D bias image (it had no assertion) |
| `unit/test_processimage.py::test_instantiate` | `keck_deimos/830G_L_8400/unit/test_load_images.py::test_instantiate` | the rest of the split (the Kast part moved in Phase 5) |
| `unit/test_processimage.py::test_overscan_subtract` | `keck_deimos/830G_L_8400/unit/test_load_images.py::test_overscan_subtract` |  |
| `unit/test_processimage.py::test_lacosmic` | `keck_deimos/1200G_M_5500/unit/test_load_images.py::test_lacosmic` |  |
| `unit/test_traceimage.py::test_process` | `keck_deimos/830G_L_8400/unit/test_buildimage.py::test_trace_image` |  |
| `unit/test_biasframe.py::test_process_multidet` | `gemini_gmos/GN_HAM_R400_885/unit/test_buildimage.py::test_process_multidet` |  |
| `unit/test_biasframe.py::test_mosaic_io` | `gemini_gmos/GN_HAM_R400_885/unit/test_buildimage.py::test_mosaic_io` | scratch (it wrote into PypeIt's `pypeit/tests/files/`) |
| `unit/test_mosaic.py::test_transform` | PypeIt `pypeit/tests/test_mosaic.py::test_transform` | needs no data (decision 5); PypeIt `dev-suite-restructure` branch, commit 7cba9d91d |
| `unit/test_mosaic.py::test_io` | `gemini_gmos/GN_HAM_R400_885/unit/test_mosaic.py::test_io` | scratch |
| `unit/test_mosaic.py::test_copy` | `gemini_gmos/GN_HAM_R400_885/unit/test_mosaic.py::test_copy` |  |
| `unit/test_mosaic.py::test_gemini_gmos` | `gemini_gmos/GN_HAM_R400_885/unit/test_mosaic.py::test_gemini_gmos` |  |
| `unit/test_opticalmodel.py::test_detectormap` | PypeIt `pypeit/tests/test_opticalmodel.py::test_detectormap` | needs no data (decision 5); PypeIt commit 7cba9d91d |
| `unit/test_opticalmodel.py::test_deimos_distortion` | PypeIt `pypeit/tests/test_opticalmodel.py::test_deimos_distortion` | as above |
| `unit/test_opticalmodel.py::test_deimos_mask_coordinates` | `keck_deimos/830G_M_8500/unit/test_slitmask.py::test_deimos_mask_coordinates` |  |
| `unit/test_opticalmodel.py::test_deimos_ccd_slits` | `keck_deimos/830G_M_8500/unit/test_slitmask.py::test_deimos_ccd_slits` |  |
| `unit/test_telluric.py::test_telluric_init` | PypeIt `pypeit/tests/test_telluric.py::test_telluric_init` | needs no data (decision 5); `remote_data`, for the telluric grid; PypeIt commit 7cba9d91d |
| `unit/test_telluric.py::test_telluric_io` | PypeIt `pypeit/tests/test_telluric.py::test_telluric_io` | as above; writes to `tmp_path` |
| `unit/test_scripts.py::test_view_fits_proc` | `shane_kast_blue/830_3460_d46/unit/test_scripts.py::test_view_fits_proc` |  |
| `unit/test_scripts.py::test_view_fits_mosaic` | `gemini_gmos/GN_HAM_R400_885/unit/test_scripts.py::test_view_fits_mosaic` |  |
| `unit/test_scripts.py::test_show_arxiv` | PypeIt `pypeit/tests/test_show_arxiv.py::test_show_arxiv` | needs no data (decision 5); `remote_data`; PypeIt commit 7cba9d91d |
| `unit/test_metadata.py::test_lris_red_multi_400` | `keck_lris_red/multi_400_8500_d560/unit/test_metadata.py::test_lris_red_multi_400` |  |
| `unit/test_metadata.py::test_lris_red_multi` | `keck_lris_red/multi_400_8500_d560/unit/test_metadata.py::test_lris_red_multi` | reads the other four multi-slit setups (`requires_datasets`); now asserts every frame gets a configuration (it had no assertion) |
| `unit/test_metadata.py::test_lris_red_multi_calib` | `keck_lris_red/multi_400_8500_d560/unit/test_metadata.py::test_lris_red_multi_calib` | scratch |
| `unit/test_metadata.py::test_lris_red_multi_run` | `keck_lris_red/multi_400_8500_d560/unit/test_metadata.py::test_lris_red_multi_run` | reads the other four multi-slit setups (`requires_datasets`) |
| `unit/test_metadata.py::test_lris_blue_pypeit_overwrite` | `keck_lris_blue/long_400_3400_d560/unit/test_metadata.py::test_lris_blue_pypeit_overwrite` | the raw path is the dataset's raw-data directory (it was rebuilt from the `RAW_DATA` position in the file's path) |
| `unit/test_pypeitsetup.py::test_run_on_bad_headers` | `keck_lris_red/long_600_7500_d560/unit/test_setups.py::test_run_on_bad_headers` |  |
| `unit/test_ql.py::test_dither_parse` | `keck_nires/ABBA_nostandard/unit/test_quicklook.py::test_dither_parse`, `::test_dither_parse_offset` | split into its two cases |
| `unit/test_scienceimage.py::test_proc_diff` | `keck_nires/ABBA_wstandard/unit/test_buildimage.py::test_proc_diff` |  |
| `unit/test_slitmask.py::test_get_slitmask_mmt_binospec` | `mmt_binospec/Multislit_G270/unit/test_slitmask.py::test_get_slitmask` | split (independent cases); uses `helpers.slitmask.check_slitmask_design` |
| `unit/test_slitmask.py::test_get_slitmask_mmt_binospec` | `mmt_binospec/Longslit_G600/unit/test_slitmask.py::test_get_slitmask` | split; now also checks the slit ID and corner shape of the single slit |
| `unit/test_slitmask.py::test_get_slitmask_mmt_binospec` | `mmt_binospec/Longslit_G1000/unit/test_slitmask.py::test_get_slitmask` | as above |
| `unit/test_chk_calibs.py::test_chk_calibs_not` | `not_alfosc/grism4/unit/test_scripts.py::test_chk_calibs` | scratch |
| `unit/test_chk_calibs.py::test_chk_calibs_deimos` | `keck_deimos/830G_M_8600/unit/test_scripts.py::test_chk_calibs` | split (independent cases); scratch |
| `unit/test_chk_calibs.py::test_chk_calibs_deimos` | `keck_deimos/600ZD_M_7500/unit/test_scripts.py::test_chk_calibs` | as above |
| `unit/test_chk_calibs.py::test_chk_calibs_save_setups` | `keck_deimos/830G_M_8600/unit/test_scripts.py::test_chk_calibs_save_setups` | scratch |
| `unit/test_maskdesign_matching.py::test_maskdef_id` | `keck_deimos/1200G_Cooper/unit/test_slitmask.py::test_maskdef_id` | split by instrument; uses `helpers.slitmask.trace_slit_edges` |
| `unit/test_maskdesign_matching.py::test_maskdef_id` | `keck_mosfire/J_multi/unit/test_slitmask.py::test_maskdef_id` | as above |
| `unit/test_maskdesign_matching.py::test_add_missing_slits` | `keck_deimos/1200G_Cooper/unit/test_slitmask.py::test_add_missing_slits` | split by instrument; uses `helpers.slitmask.refine_slit_edges` |
| `unit/test_maskdesign_matching.py::test_add_missing_slits` | `keck_mosfire/J_multi/unit/test_slitmask.py::test_add_missing_slits` | as above |
| `unit/test_maskdesign_matching.py::test_overlapped_slits` | `keck_deimos/1200G_alignslit/unit/test_slitmask.py::test_overlapped_slits` |  |
| `unit/test_frametype.py::test_vet_assigned_ftypes` | `keck_lris_blue/long_600_4000_d560_slitless/unit/test_frametype.py::test_vet_assigned_ftypes` |  |
| `unit/test_setups.py::test_setup_keck_lris_red_mark4_multiconfig` | `keck_lris_red_mark4/long_400_8500_d560/unit/test_setups.py::test_multiconfig` | one dataset with two configurations; uses `helpers.setups.check_pypeit_file_groups` |
| `unit/test_setups.py::test_setup_keck_lris_red_multiconfig` | `keck_lris_red/long_150_7500_d560/unit/test_setups.py::test_multiconfig` | reads `long_1200_7500_d560` (`requires_datasets`); uses `helpers.setups.check_pypeit_file_groups` |
| `unit/test_setups.py::test_setup_keck_lris_red_orig_multiconfig` | `keck_lris_red_orig/long_900_5500_d560/unit/test_setups.py::test_multiconfig` | reads `long_831_8200_d460` (`requires_datasets`) |
| `unit/test_setups.py::test_setup_keck_lris_blue_multiconfig` | `keck_lris_blue/multi_300_5000_d680/unit/test_setups.py::test_multiconfig` | reads `multi_600_4000_slitmask` (`requires_datasets`) |
| `unit/test_setups.py::test_setup_keck_lris_blue_orig_multiconfig` | `keck_lris_blue_orig/long_600_4000_d500/unit/test_setups.py::test_multiconfig` | reads `multi_1200_3400_d460` (`requires_datasets`) |
| `unit/test_setups.py::test_setup_keck_deimos_multiconfig` | `keck_deimos/830G_L_8100/unit/test_setups.py::test_multiconfig` | reads `830G_L_8400` (`requires_datasets`); uses `helpers.setups.check_setup_groups`; scratch |
| `unit/test_setups.py::test_setup_keck_deimos_multiconfig_clean` | `keck_deimos/830G_L_8100/unit/test_setups.py::test_multiconfig_clean` | reads `830G_L_8400` (`requires_datasets`) |
| `unit/test_setups.py::test_setup_keck_mosfire_multiconfig` | `keck_mosfire/K_long/unit/test_setups.py::test_multiconfig` | reads three other setups (`requires_datasets`); the configuration-specific parameters are read for the first science or standard frame (they were read for the last); scratch |
| `unit/test_setups.py::test_setup_keck_hires_multiconfig` | `keck_hires/J0306+1853_U074_RED_C2_ECH_0.72_XD_1.42_1x3/unit/test_setups.py::test_multiconfig` | reads `J1218+2951_U116Hr_RED_C5_ECH_-0.22_XD_0.21_1x2` (`requires_datasets`); scratch |
| `unit/test_setups.py::test_setup_keck_nires_comb` | `keck_nires/ABpat_wstandard/unit/test_setups.py::test_science_groups` | split (the setups were independent cases); uses `helpers.setups.check_science_groups` |
| `unit/test_setups.py::test_setup_keck_nires_comb` | `keck_nires/ABC_nostandard/unit/test_setups.py::test_science_groups` | split (the setups were independent cases); uses `helpers.setups.check_science_groups` |
| `unit/test_setups.py::test_setup_keck_nires_comb` | `keck_nires/ABBA_nostandard/unit/test_setups.py::test_science_groups` | split (the setups were independent cases); uses `helpers.setups.check_science_groups` |

## Phase 7, batch 4: the setup GUI, and the close-out

`tests/unit/` is deleted.  This batch also completes the split of
`unit/test_frametype.py::test_deimos` (batch 3): through `paths.input_file`, which fell
back to `tests/input_files/pypeit/`, the old loop also checked seven unregistered DEIMOS
setups.  They are now data-only datasets (four newly registered), with their PypeIt
files moved into their directories.

| Old test | New location | Notes |
|---|---|---|
| `unit/test_frametype.py::test_deimos` | `keck_deimos/830G_L_8400/unit/test_frametype.py::test_frame_types` | the rest of the split (see batch 3): a data-only dataset, compared with its own PypeIt file (moved from `tests/input_files/pypeit/`); full comparison (decision 4) |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/600ZD_M_7500/unit/test_frametype.py::test_frame_types` | as above |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/830G_M_8600/unit/test_frametype.py::test_frame_types` | as above |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/830G_L_8400A/unit/test_frametype.py::test_frame_types` | as above; newly registered data-only dataset |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/830G_L_8400B/unit/test_frametype.py::test_frame_types` | as above |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/830G_L_8410/unit/test_frametype.py::test_frame_types` | as above |
| `unit/test_frametype.py::test_deimos` | `keck_deimos/830G_M_8100_37/unit/test_frametype.py::test_frame_types` | as above |
| `unit/test_setup_gui.py::test_run_setup` | `keck_mosfire/J_multi/unit/test_setup_gui.py::test_run_setup` | scratch (log and settings) |
| `unit/test_setup_gui.py::test_run_setup_failure` | `keck_mosfire/J_multi/unit/test_setup_gui.py::test_run_setup_failure` | scratch |
| `unit/test_setup_gui.py::test_run_setup_cancel` | `keck_mosfire/J_multi/unit/test_setup_gui.py::test_run_setup_cancel` | scratch |
| `unit/test_setup_gui.py::test_multi_paths` | `keck_mosfire/J_multi/unit/test_setup_gui.py::test_multi_paths` | reads `keck_mosfire/Y_long` (`requires_datasets`); scratch |
| `unit/test_setup_gui.py::test_save_and_open` | `keck_mosfire/J_multi/unit/test_setup_gui.py::test_save_and_open` | scratch |
| `unit/test_setup_gui.py::test_save_all` | `keck_mosfire/J_multi/unit/test_setup_gui.py::test_save_all` | scratch |
| `unit/test_setup_gui.py::test_clear` | `keck_mosfire/J_multi/unit/test_setup_gui.py::test_clear` | scratch |
| `unit/test_setup_gui.py::test_pypeit_params_proxy` | PypeIt `pypeit/tests/test_setup_gui.py::test_pypeit_params_proxy` | needs no data (decision 7); PypeIt commit b39f80b04 |
| `unit/test_setup_gui.py::test_log_window` | PypeIt `pypeit/tests/test_setup_gui.py::test_log_window` | as above |
| `unit/test_input_files.py::test_read_fluxing_files` | dropped | `pypeit_test validate` parses every input file of every dataset (decision 6) |
| `unit/test_input_files.py::test_read_coadd1d_files` | dropped | as above |
| `unit/test_input_files.py::test_read_coadd2d_files` | dropped | as above |
| `unit/test_input_files.py::test_read_flexure_files` | dropped | as above |
| `unit/test_input_files.py::test_read_pypeit_files` | dropped | as above |
| `unit/test_input_files.py::test_get_spectrograph` | `shane_kast_blue/452_3306_d57/unit/test_input_files.py::test_get_spectrograph` | not covered by `validate`, so kept |
| `unit/test_wmko_flux_std.py` (no tests; all commented out) | dropped | decision 6 |
