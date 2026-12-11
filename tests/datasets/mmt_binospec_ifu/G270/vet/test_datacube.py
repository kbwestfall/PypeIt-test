"""
The Binospec IFU tools: building a datacube from a spec1d file, and extracting a
spectrum from its fibers.
"""
import numpy as np
from astropy.io import fits

from pypeit.core.datacube import load_fibers
from pypeit.core.datacube import project_to_sky
from pypeit.core.datacube import resample_and_combine
from pypeit.core.datacube import write_onespec
from pypeit.onespec import OneSpec
from pypeit.scripts.binospec_ifu_cube import BinospecIFUCube
from pypeit.specobjs import SpecObjs
from pypeit.spectrographs.util import load_spectrograph


def test_cube_from_spec1d(dataset):
    """
    Build a datacube from a spec1d file with ``binospec_ifu_cube``.
    """
    spec1d_file = dataset.find_all('Science/spec1d_*.fits')[0]
    output_file = dataset.scratch / 'test_cube_spec1d.fits'
    BinospecIFUCube.main(
        BinospecIFUCube.parse_args([str(spec1d_file), '-o', str(output_file)])
    )
    assert output_file.is_file(), f'binospec_ifu_cube did not write {output_file.name}'

    with fits.open(output_file) as hdu:
        for ext in ['FLUX', 'VAR']:
            assert ext in hdu, f'The cube has no {ext} extension'
        flux = hdu['FLUX'].data
        var = hdu['VAR'].data
        assert flux.ndim == 3, f'The flux is {flux.ndim}D, not 3D'
        assert var.shape == flux.shape, 'The variance and flux shapes differ'
        assert np.any(flux != 0), 'The flux is all zero'
        assert np.any(var > 0), 'The variance has no positive values'
        hdr = hdu['FLUX'].header
        for key, value in [('CTYPE1', 'RA---TAN'), ('CTYPE2', 'DEC--TAN'), ('CTYPE3', 'WAVE')]:
            assert hdr[key] == value, f'{key} is {hdr[key]}, not {value}'


def test_extract(dataset):
    """
    Run the fiber extraction of ``binospec_ifu_extract`` up to its GUI.

    ``binospec_ifu_extract`` is interactive, so its ``main()`` can't run here.  This
    drives the helpers ``main()`` uses before it launches the GUI: load the science
    fibers, project them onto the sky, combine a few of them, and write a ``OneSpec``
    file.
    """
    spec1d_file = dataset.find_all('Science/spec1d_*.fits')[0]
    sobjs = SpecObjs.from_fitsfile(str(spec1d_file))
    assert sobjs.nobj > 0, f'{spec1d_file.name} has no objects'
    with fits.open(spec1d_file) as hdu:
        raw_hdr = hdu[0].header.copy()

    spectrograph = load_spectrograph(raw_hdr['PYP_SPEC'])
    assert spectrograph.name == 'mmt_binospec_ifu', (
        f'{spec1d_file.name} is from {spectrograph.name}, not mmt_binospec_ifu'
    )
    targetx, targety = spectrograph.load_sky_layout()
    fibers = load_fibers(sobjs, spectrograph, targetx, targety, prefix='OPT')
    assert len(fibers) > 0, 'No science fibers were loaded'

    # Project the fibers onto the sky
    x = np.array([f['x'] for f in fibers])
    y = np.array([f['y'] for f in fibers])
    ra, dec = project_to_sky(x, y, raw_hdr, spectrograph)
    for name, values in [('RA', ra), ('Dec', dec)]:
        assert values.shape == (len(fibers),), f'There should be one {name} per fiber'
        assert np.all(np.isfinite(values)), f'The fiber {name} values are not all finite'

    # Combine a few fibers into one spectrum
    subset = fibers[:min(5, len(fibers))]
    out_wave, out_flux, out_ivar = resample_and_combine(
        [f['wave'] for f in subset], [f['flux'] for f in subset],
        [f['ivar'] for f in subset]
    )
    assert out_wave.size > 0, 'The combined spectrum is empty'
    assert out_flux.shape == out_wave.shape, 'The flux and wavelength shapes differ'
    assert out_ivar.shape == out_wave.shape, 'The inverse variance and wavelength shapes differ'
    assert np.any(np.isfinite(out_flux)), 'The combined flux is all non-finite'

    # Write it, and read it back
    output_file = dataset.scratch / 'test_extract1d.fits'
    write_onespec(out_wave, out_flux, out_ivar, raw_hdr, spectrograph.name, str(output_file))
    assert output_file.is_file(), f'write_onespec did not write {output_file.name}'
    one = OneSpec.from_file(str(output_file))
    np.testing.assert_allclose(one.wave, out_wave, err_msg='The wavelengths changed')
    np.testing.assert_allclose(one.flux, out_flux, err_msg='The flux changed')
    np.testing.assert_allclose(one.ivar, out_ivar, err_msg='The inverse variance changed')
    assert one.PYP_SPEC == 'mmt_binospec_ifu', f'PYP_SPEC is {one.PYP_SPEC}'

