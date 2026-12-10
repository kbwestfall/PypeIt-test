import os
from pathlib import Path
from IPython import embed

import numpy as np

from pypeit.scripts import flux_calib, coadd_1dspec, flux_setup
from pypeit import specobjs, onespec
from pypeit.inputfiles import FluxFile, Coadd1DFile, TelluricFile 

def flux_and_validate(flux_file, output_files):

    # Run pypeit_flux_calib on a fluxing file and validate the output files
    parser = flux_calib.FluxCalib.get_parser()
    args = parser.parse_args([str(flux_file)])
    assert flux_calib.FluxCalib.main(args) == 0

    for file in output_files:
        sobjs = specobjs.SpecObjs.from_fitsfile(str(file))
        sobj = sobjs[0]
        assert 'OPT_FLAM' in sobj.keys(), f'OPT_FLAM missing from {file}'
        assert sobj.OPT_FLAM is not None, f'OPT_FLAM from {file} is None'
        assert len(sobj.OPT_FLAM) > 0, f'OPT_FLAM from {file} is empty'
        assert np.all(np.isfinite(sobj.OPT_FLAM)), f'OPT_FLAM from {file} has infinite or NaN values'


def coadd(coadd_file, output_file):
    # 1d coadd the vlt_xshooter NIR and VIS data

    if not isinstance(output_file, Path):
        output_file = Path(output_file)

    if output_file.exists():
        # Remove results from previous run
        os.unlink(output_file)

    parser = coadd_1dspec.CoAdd1DSpec.get_parser()
    args = parser.parse_args([str(coadd_file)])
    coadd_1dspec.CoAdd1DSpec.main(args)

    assert output_file.exists(), f"coadd1d output {output_file} does not exist"

    coadd_spec = onespec.OneSpec.from_file(str(output_file))
    mask = coadd_spec.mask
    assert len(coadd_spec.wave[mask]) > 0, f"coadd1d output {output_file} has empty wavelength array."
    assert np.all(np.isfinite(coadd_spec.wave[mask])), f"coadd1d output {output_file} has infinite or NaN values in it's wavelength array."

    assert len(coadd_spec.flux[mask]) > 0, f"coadd1d output {output_file} has empty flux array."
    assert np.all(np.isfinite(coadd_spec.flux[mask])), f"coadd1d output {output_file} has infinite or NaN values in it's flux array."

    assert coadd_spec.fluxed is True, f"coadd1d output {output_file} was not fluxed."


def run_flux_setup(input_paths, output_name):
        
    parser = flux_setup.FluxSetup.get_parser()
    args = parser.parse_args(['--name', output_name] + [str(path) for path in input_paths])
    flux_setup.FluxSetup.main(args)

    flux_filename = f"{output_name}.flux"
    coadd1d_filename = f"{output_name}.coadd1d"
    telluric_filename = f"{output_name}.tell"

    # Validate the flux_setup output files  can be read
    flux_file = FluxFile.from_file(flux_filename)
    coadd1d_file =  Coadd1DFile.from_file(coadd1d_filename)
    telluric_file = TelluricFile.from_file(telluric_filename)

    return flux_file, coadd1d_file, telluric_file

def test_keck_hires(redux_out):
    # keck_hires redux directory
    this_rdx = Path(redux_out) / 'keck_hires'
    # setups to work with
    setups = ['J0100+2802_H204Hr_RED_C1_ECH_-0.82_XD_1.62_1x2', 'J0100+2802_H204Hr_RED_C1_ECH_0.75_XD_1.69_1x2']
    # get science and sensfunc paths
    sci_paths = [this_rdx / s / 'Science' for s in setups]
    sens_paths = [this_rdx / s for s in setups]

    # new directory for this test
    coadd_dir = this_rdx / 'J0100+2802_H204Hr_coadd'
    # move to the new directory
    if not coadd_dir.exists():
        os.makedirs(coadd_dir)
    cdir = os.getcwd()
    os.chdir(coadd_dir)

    # Run flux setup
    cfg_basename = "keck_hires"
    flux_file, coadd1d_file, telluric_file = run_flux_setup(sci_paths + sens_paths, cfg_basename)
    # Now test the fluxing
    flux_and_validate(cfg_basename + ".flux", flux_file.filenames)

    # remove standard files from the coadd1d file datablock
    nostd_coaddfiles = np.array(['Feige110' not in f for f in coadd1d_file.data['filename'].data])
    coadd1d_file.data = coadd1d_file.data[nostd_coaddfiles]

    # update the coadd1d file config
    coadd1d_file.config['coadd1d']['coaddfile'] = 'J0100+2802_H204Hr_coadd.fits'

    # write the updated files
    coadd1d_cfg_new = cfg_basename + "_updated.coadd1d"
    coadd1d_file.write(coadd1d_cfg_new)

    # Now test the coadding
    coadd(coadd1d_cfg_new, coadd1d_file.config['coadd1d']['coaddfile'])

    # no running the telluric but small test on the telluric file
    assert telluric_file is not None, "Telluric file was not created"
    assert telluric_file.config['telluric']['objmodel'] == 'qso', "Telluric objmodel should be qso"

    # Go back
    os.chdir(cdir)


    
