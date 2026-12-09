
from pathlib import Path

from IPython import embed


import pytest

try:
    from pypeit.specutils import pypeit_loaders
except ModuleNotFoundError:
    pypeit_loaders = None
from pypeit.specutils import Spectrum, SpectrumList


specutils_required = pytest.mark.skipif(Spectrum is None or SpectrumList is None 
                                            or pypeit_loaders is None,
                                        reason='specutils not installed')


@specutils_required
def test_identify_as_pypeit_file(redux_out):
    rdx = Path(redux_out).absolute()

    # Spec2D file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'Science' \
                    / 'spec2d_cN20170331S0206-HIP62745_GNIRS_20170331T083351.681.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders._identify_pypeit(test_file), \
                'Did not identify spec2d file as a pypeit file'

    # Spec1D file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'Science' \
                    / 'spec1d_cN20170331S0206-HIP62745_GNIRS_20170331T083351.681.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders._identify_pypeit(test_file), \
                'Did not identify spec1d file as a pypeit file'
    
    # sensfunc file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' \
                    / 'sens_cN20170331S0206-HIP62745_GNIRS_20170331T083351.681.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders._identify_pypeit(test_file), \
                'Did not identify sensfunc file as a pypeit file'

    # coadd2d Spec2D file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'Science_coadd' \
                    / 'spec2d_cN20170331S0216-cN20170331S0221-pisco.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders._identify_pypeit(test_file), \
                'Did not identify coadd spec2d file as a pypeit file'

    # coadd2d Spec1D file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'Science_coadd' \
                    / 'spec1d_cN20170331S0216-cN20170331S0221-pisco.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders._identify_pypeit(test_file), \
                'Did not identify coadd spec1d file as a pypeit file'

    # coadd1d file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'pisco_coadd.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders._identify_pypeit(test_file), \
                'Did not identify coadd file as a pypeit file'

    # telluric-corrected coadd1d file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'pisco_coadd_tellcorr.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders._identify_pypeit(test_file), \
                'Did not identify telluric-corrected coadd file as a pypeit file'

    # coadd1d telluric model file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'pisco_coadd_tellmodel.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders._identify_pypeit(test_file), \
                'Did not identify telluric-corrected coadd file as a pypeit file'


@specutils_required
def test_identify_as_spec1d_file(redux_out):
    rdx = Path(redux_out).absolute()

    # Spec1D file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'Science' \
                    / 'spec1d_cN20170331S0206-HIP62745_GNIRS_20170331T083351.681.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders.identify_pypeit_spec1d(None, test_file), \
                'Did not identify spec1d file as a pypeit file'

    # coadd2d Spec1D file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'Science_coadd' \
                    / 'spec1d_cN20170331S0216-cN20170331S0221-pisco.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders.identify_pypeit_spec1d(None, test_file), \
                'Did not identify coadd spec1d file as a pypeit file'


@specutils_required
def test_identify_as_onespec_file(redux_out):
    rdx = Path(redux_out).absolute()

    # coadd1d file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'pisco_coadd.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders.identify_pypeit_onespec(None, test_file), \
                'Did not identify coadd file as a pypeit file'

    # telluric-corrected coadd1d file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'pisco_coadd_tellcorr.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    assert pypeit_loaders.identify_pypeit_onespec(None, test_file), \
                'Did not identify telluric-corrected coadd file as a pypeit file'


# TODO: Break some of these out into separate tests?
@specutils_required
def test_load_spec1d(redux_out):
    rdx = Path(redux_out).absolute()

    # Try reading a file with multiple spectra
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'Science' \
                    / 'spec1d_cN20170331S0206-HIP62745_GNIRS_20170331T083351.681.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    spec = SpectrumList.read(str(test_file))
    assert len(spec) == 6, 'Expected 1 spectrum per order'


@specutils_required
def test_load_onespec(redux_out):
    rdx = Path(redux_out).absolute()

    # coadd1d file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'pisco_coadd.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    spec = Spectrum.read(str(test_file))
    assert spec.meta['extract'] == 'OPT', 'Expected optimal extraction'

    # telluric-corrected coadd1d file
    test_file = rdx / 'gemini_gnirs_echelle' / '32_SB_SXD' / 'pisco_coadd_tellcorr.fits'
    assert test_file.exists(), 'Output file does not exist or the name changed'
    spec = Spectrum.read(str(test_file))
    assert spec.meta['extract'] == 'OPT', 'Expected optimal extraction'
