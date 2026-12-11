"""
``pypeit_rectify_2dspec``, which writes the rectified 2D spectra of a spec2d file.

The script writes its output next to the spec2d file, so the test rectifies a copy in
its scratch directory.
"""
import numpy as np
import pytest
from astropy.io import fits

from pypeit.scripts import rectify_2dspec


def _check_rectified(path, rotated):
    """
    Check the WCS of a rectified spec2d file: the wavelength axis is the first with
    the rotation (the default) and the second without, and its 4613th pixel is at
    8158.24 angstroms.
    """
    with fits.open(path) as hdul:
        assert len(hdul) > 1, f'{path.name} should have more than one extension'
        assert 'MSC01' in [hdu.name for hdu in hdul], f'{path.name} has no MSC01 extension'
        hdr = hdul['MSC01'].header
    for key in ['CRPIX1', 'CRPIX2', 'CDELT1', 'CDELT2', 'CTYPE1', 'CTYPE2']:
        assert key in hdr, f'{path.name}: no {key} in the MSC01 header'
    wave_axis, spat_axis = (1, 2) if rotated else (2, 1)
    assert hdr[f'CTYPE{wave_axis}'] == 'LAMBDA', f'{path.name}: CTYPE{wave_axis} should be LAMBDA'
    assert hdr[f'CTYPE{spat_axis}'] == 'LINEAR', f'{path.name}: CTYPE{spat_axis} should be LINEAR'
    pix = np.arange(hdr[f'NAXIS{wave_axis}']) - (hdr[f'CRPIX{wave_axis}'] - 1)
    wave = hdr[f'CRVAL{wave_axis}'] + pix * hdr[f'CDELT{wave_axis}']
    assert np.isclose(wave[4612], 8158.24, rtol=1e-4), (
        f'{path.name}: the wavelength of pixel 4612 is {wave[4612]}, not 8158.24'
    )


@pytest.mark.parametrize('rotated', [True, False])
def test_rectify_2dspec(dataset, rotated):
    spec2d = dataset.copy_to_scratch(dataset.find_one('Science/spec2d_d0225_0054-16045h_*.fits'))
    args = [str(spec2d)] if rotated else [str(spec2d), '--no_rot']
    rectify_2dspec.Rectify2DSpec.main(rectify_2dspec.Rectify2DSpec.parse_args(args))
    out_file = spec2d.with_name(spec2d.name.replace('spec2d', 'rectified_spec2d'))
    assert out_file.is_file(), f'pypeit_rectify_2dspec did not write {out_file.name}'
    _check_rectified(out_file, rotated)
