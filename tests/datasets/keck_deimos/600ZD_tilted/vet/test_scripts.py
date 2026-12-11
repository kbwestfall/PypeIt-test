"""
``pypeit_rectify_2dspec``, which writes the rectified 2D spectra of a spec2d file.

The script writes its output next to the spec2d file, so the tests rectify a copy in
their scratch directory.
"""
import numpy as np
import pytest
from astropy.io import fits

from pypeit.scripts import rectify_2dspec


def _rectify(dataset, rotated):
    """
    Rectify a copy of the spec2d file of d0225_0054, with or without the rotation, and
    return the header of the MSC01 extension of the result, and the file name.
    """
    spec2d = dataset.copy_to_scratch(dataset.find_one('Science/spec2d_d0225_0054-16045h_*.fits'))
    args = [str(spec2d)] if rotated else [str(spec2d), '--no_rot']
    rectify_2dspec.Rectify2DSpec.main(rectify_2dspec.Rectify2DSpec.parse_args(args))
    out_file = spec2d.with_name(spec2d.name.replace('spec2d', 'rectified_spec2d'))
    assert out_file.is_file(), f'pypeit_rectify_2dspec did not write {out_file.name}'
    with fits.open(out_file) as hdul:
        assert len(hdul) > 1, f'{out_file.name} should have more than one extension'
        assert 'MSC01' in [hdu.name for hdu in hdul], f'{out_file.name} has no MSC01 extension'
        return hdul['MSC01'].header, out_file.name


@pytest.mark.parametrize('rotated', [True, False])
def test_rectify_2dspec(dataset, rotated):
    """
    The WCS of the rectified spectra: the wavelength axis is the first with the rotation
    (the default) and the second without.
    """
    hdr, name = _rectify(dataset, rotated)
    for key in ['CRPIX1', 'CRPIX2', 'CDELT1', 'CDELT2', 'CTYPE1', 'CTYPE2']:
        assert key in hdr, f'{name}: no {key} in the MSC01 header'
    wave_axis, spat_axis = (1, 2) if rotated else (2, 1)
    assert hdr[f'CTYPE{wave_axis}'] == 'LAMBDA', f'{name}: CTYPE{wave_axis} should be LAMBDA'
    assert hdr[f'CTYPE{spat_axis}'] == 'LINEAR', f'{name}: CTYPE{spat_axis} should be LINEAR'


# TODO: Check the reference value again once the spatflex branches of PypeIt and the
# development suite merge (PypeIt 0c29ab229, dev suite 06f6625e).  They fix CRPIX (1,
# not 0) and change the tweaked slit edges, and move the value to 8158.93, which is
# within the tolerance of 8158.24; the strict xfail then fails as an unexpected pass.
@pytest.mark.xfail(
    strict=True,
    reason='On PypeIt develop the value is 8162.45, not 8158.24: the wavelength grid '
           'depends on the tweaked slit edges, and CRPIX is 0, not 1.  To be checked '
           'again once the spatflex branch merges.'
)
@pytest.mark.parametrize('rotated', [True, False])
def test_rectify_2dspec_wavelength(dataset, rotated):
    """
    The wavelength of the 4613th pixel of the rectified spectra is 8158.24 angstroms.

    The wavelength grid starts at the minimum wavelength over all the slit pixels, and
    its spacing is the median dispersion of the extracted objects, so the value
    depends on the tweaked slit edges.
    """
    hdr, name = _rectify(dataset, rotated)
    wave_axis = 1 if rotated else 2
    pix = np.arange(hdr[f'NAXIS{wave_axis}']) - (hdr[f'CRPIX{wave_axis}'] - 1)
    wave = hdr[f'CRVAL{wave_axis}'] + pix * hdr[f'CDELT{wave_axis}']
    assert np.isclose(wave[4612], 8158.24, rtol=1e-4), (
        f'{name}: the wavelength of pixel 4612 is {wave[4612]}, not 8158.24'
    )
