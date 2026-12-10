"""
Module to run tests on scripts
"""
from pathlib import Path
import os
import numpy as np
from astropy.io import fits

import matplotlib
from IPython import embed
matplotlib.use('agg')  # For Travis

from pypeit import coadd1d
from pypeit.scripts import collate_1d
from pypeit.scripts import rectify_2dspec


def test_collate_1d(tmp_path, monkeypatch, redux_out):
    # The shane_kast_blue/600_4310_d55 part of this test is in that dataset's
    # vet/test_scripts.py
    deimos_dir = os.path.join(redux_out, 'keck_deimos','830G_M_8500', 'Science')
    alt_spec1d = os.path.join(deimos_dir, 'spec1d_DE.20100913.22358*fits')
    expanded_alt_spec1d = os.path.join(
        deimos_dir, 'spec1d_DE.20100913.22358-CFHQS1_DEIMOS_20100913T061231.334.fits'
    )

    # Create config files for testing config file parsing
    config_file_full = str(tmp_path / "test_collate1d_full.collate1d")

    with open(config_file_full, "w") as f:
        print("[rdx]", file=f)
        print("chk_version = False", file=f)
        print("[coadd1d]", file=f)
        print("ex_value = BOX", file=f)
        print("[collate1d]", file=f)
        print("dry_run = False", file=f)
        print("flux = False", file=f)
        print("outdir = /outdir", file=f)
        print("ignore_flux = False", file=f)
        print("tolerance = 4.0", file=f)
        print("match_using = 'pixel'", file=f)
        print("exclude_slit_trace_bm = BADSKYSUB,BADEXTRACT", file=f)
        print("exclude_serendip = False", file=f)
        print("wv_rms_thresh = 0.1", file=f)
        print("refframe = 'observed'", file=f)
        print("spec1d read", file=f)
        print("filename", file=f)
        print(alt_spec1d, file=f)
        print("spec1d end", file=f)

    # Full config file, should work
    parsed_args = collate_1d.Collate1D.parse_args([config_file_full])
    params, spectrograph, expanded_spec1d_files = collate_1d.build_parameters(parsed_args)
    assert params['collate1d']['dry_run'] is False
    assert params['rdx']['chk_version'] is False
    assert params['collate1d']['outdir'] == '/outdir'
    assert params['collate1d']['ignore_flux'] == False
    assert params['collate1d']['flux'] == False
    assert params['collate1d']['tolerance'] == 4.0
    assert params['collate1d']['match_using'] == 'pixel'
    assert params['collate1d']['exclude_slit_trace_bm'] == ['BADSKYSUB','BADEXTRACT']
    assert params['collate1d']['exclude_serendip'] is False
    assert params['collate1d']['wv_rms_thresh'] == 0.1
    assert params['coadd1d']['ex_value'] == 'BOX'
    assert params['collate1d']['refframe'] == 'observed'
    assert spectrograph.name == 'keck_deimos'
    assert len(expanded_spec1d_files) == 1 and expanded_spec1d_files[0] == expanded_alt_spec1d

    # Mocks for testing main
    class MockCoadd:
        def run(*args, **kwargs):
            pass

        def save(self, file):
            if os.path.basename(file) == "J232856.20-030325.90_DEIMOS_20100913.fits":
                raise ValueError("test exception")

    def mock_get_instance(*args, **kwargs):
        return MockCoadd()

    with monkeypatch.context() as m:
        monkeypatch.setattr(coadd1d.CoAdd1D, "get_instance", mock_get_instance)

        os.chdir(tmp_path)
        par_file = str(tmp_path / 'collate1d.par')

        # Test:
        # * default units of arcsec for tolerance when match is ra/dec
        # * that a spec2d file isn't needed if exclude_slit_flags is empty.
        # * test exception handling when one file fails
        # The 240 arsec tolerance is to ensure there's only two outputs, one of which the mock 
        # coadd object will fail
        parsed_args = collate_1d.Collate1D.parse_args([
            '--par_outfile', par_file, '--match', 'ra/dec', '--tolerance', '240',
            '--spec1d_files', expanded_alt_spec1d
        ])
        assert collate_1d.Collate1D.main(parsed_args) == 0

        # Remove par_file to avoid a warning
        os.unlink(par_file)

        # Test parsing of units in ra/dec tolerance
        parsed_args = collate_1d.Collate1D.parse_args([
            '--par_outfile', par_file, '--match', 'ra/dec', '--tolerance', '3d', '--spec1d_files',
            expanded_alt_spec1d
        ])
        assert collate_1d.Collate1D.main(parsed_args) == 0
        

def test_rectify_2dspec(redux_out):
    """Test the rectify_2dspec script."""
    # Get the spec2d file path
    _redux_out = Path(redux_out).absolute() / 'keck_deimos' / '600ZD_tilted' / 'Science'
    spec2d_fname = 'spec2d_d0225_0054-16045h_DEIMOS_20190225T145727.158.fits'

    # Test basic execution
    pargs = rectify_2dspec.Rectify2DSpec.parse_args([str(_redux_out / spec2d_fname)])
    rectify_2dspec.Rectify2DSpec.main(pargs)

    # Check that the output file was created
    out_file = spec2d_fname.replace('spec2d', 'rectified_spec2d')
    assert (_redux_out / out_file).exists(), 'Rectified spec2d file was not created'

    # Verify the output file has the proper structure
    with fits.open(_redux_out / out_file) as hdul:
        assert len(hdul) > 1, 'Output file should have multiple HDUs'
        # Check that the detector extension exists
        assert 'MSC01' in [hdu.name for hdu in hdul], 'MSC01 extension missing'

        # Verify WCS headers are present
        det_hdu = hdul['MSC01']
        hdr = det_hdu.header
        assert 'CRPIX1' in hdr, 'Missing CRPIX1 in header'
        assert 'CRPIX2' in hdr, 'Missing CRPIX2 in header'
        assert 'CDELT1' in hdr, 'Missing CDELT1 in header'
        assert 'CDELT2' in hdr, 'Missing CDELT2 in header'
        assert 'CTYPE1' in hdr, 'Missing CTYPE1 in header'
        assert 'CTYPE2' in hdr, 'Missing CTYPE2 in header'
        assert hdr['CTYPE1'] == 'LAMBDA', 'Wrong CTYPE1 value'
        assert hdr['CTYPE2'] == 'LINEAR', 'Wrong CTYPE2 value'

        # get wavelength array
        pix_arr = np.arange(hdr['NAXIS1']) - (hdr['CRPIX1'] - 1)
        wave_arr = hdr['CRVAL1'] + pix_arr * hdr['CDELT1']
        assert np.isclose(wave_arr[4612], 8158.24, rtol=1e-4), 'Wavelength array derivation seems wrong'

    # Clean up
    os.remove(_redux_out / out_file)

    # Test with the -- no_rot flag
    pargs = rectify_2dspec.Rectify2DSpec.parse_args([str(_redux_out / spec2d_fname), '--no_rot'])
    rectify_2dspec.Rectify2DSpec.main(pargs)

    # Verify the output with no rotation has wavelength on y-axis
    with fits.open(_redux_out / out_file) as hdul:
        det_hdu = hdul['MSC01']
        hdr = det_hdu.header
        assert 'CRPIX1' in hdr, 'Missing CRPIX1 in header'
        assert 'CRPIX2' in hdr, 'Missing CRPIX2 in header'
        assert 'CDELT1' in hdr, 'Missing CDELT1 in header'
        assert 'CDELT2' in hdr, 'Missing CDELT2 in header'
        assert 'CTYPE1' in hdr, 'Missing CTYPE1 in header'
        assert 'CTYPE2' in hdr, 'Missing CTYPE2 in header'
        assert hdr['CTYPE2'] == 'LAMBDA', 'CTYPE2 should be LAMBDA when not rotated'
        assert hdr['CTYPE1'] == 'LINEAR', 'CTYPE1 should be LINEAR when not rotated'

        # get wavelength array
        pix_arr = np.arange(hdr['NAXIS2']) - (hdr['CRPIX2'] - 1)
        wave_arr = hdr['CRVAL2'] + pix_arr * hdr['CDELT2']
        assert np.isclose(wave_arr[4612], 8158.24, rtol=1e-4), 'Wavelength array derivation seems wrong'

    # Clean up
    os.remove(_redux_out / out_file)


# TODO: Include tests for coadd2d, sensfunc
