"""
Reading the products with ``specutils``.
"""
import pytest

from pypeit.specutils import Spectrum, SpectrumList

try:
    from pypeit.specutils import pypeit_loaders
except ModuleNotFoundError:
    pypeit_loaders = None

pytestmark = pytest.mark.skipif(
    Spectrum is None or SpectrumList is None or pypeit_loaders is None,
    reason='specutils not installed'
)

STD_SPEC1D = 'Science/spec1d_cN20170331S0206-HIP62745_GNIRS_*.fits'
COADD2D_SPEC1D = 'Science_coadd/spec1d_cN20170331S0216-cN20170331S0221-pisco.fits'
COADD = 'pisco_coadd.fits'
TELLCORR = 'pisco_coadd_tellcorr.fits'


@pytest.mark.parametrize('pattern', [
    'Science/spec2d_cN20170331S0206-HIP62745_GNIRS_*.fits',
    STD_SPEC1D,
    pytest.param(
        'sens_cN20170331S0206-HIP62745_GNIRS_*.fits',
        marks=pytest.mark.requires_steps('sensfunc')
    ),
    pytest.param(
        'Science_coadd/spec2d_cN20170331S0216-cN20170331S0221-pisco.fits',
        marks=pytest.mark.requires_steps('coadd2d')
    ),
    pytest.param(COADD2D_SPEC1D, marks=pytest.mark.requires_steps('coadd2d')),
    pytest.param(COADD, marks=pytest.mark.requires_steps('coadd1d')),
    pytest.param(TELLCORR, marks=pytest.mark.requires_steps('tellfit')),
    pytest.param('pisco_coadd_tellmodel.fits', marks=pytest.mark.requires_steps('tellfit'))
])
def test_identify_as_pypeit_file(dataset, pattern):
    assert pypeit_loaders._identify_pypeit(dataset.find_one(pattern)), (
        f'Did not identify {pattern} as a pypeit file'
    )


@pytest.mark.parametrize('pattern', [
    STD_SPEC1D,
    pytest.param(COADD2D_SPEC1D, marks=pytest.mark.requires_steps('coadd2d'))
])
def test_identify_as_spec1d_file(dataset, pattern):
    assert pypeit_loaders.identify_pypeit_spec1d(None, dataset.find_one(pattern)), (
        f'Did not identify {pattern} as a spec1d file'
    )


@pytest.mark.parametrize('pattern', [
    pytest.param(COADD, marks=pytest.mark.requires_steps('coadd1d')),
    pytest.param(TELLCORR, marks=pytest.mark.requires_steps('tellfit'))
])
def test_identify_as_onespec_file(dataset, pattern):
    assert pypeit_loaders.identify_pypeit_onespec(None, dataset.find_one(pattern)), (
        f'Did not identify {pattern} as a OneSpec file'
    )


def test_load_spec1d(dataset):
    # A file with one spectrum per order
    spec = SpectrumList.read(str(dataset.find_one(STD_SPEC1D)))
    assert len(spec) == 6, f'Expected 6 spectra, one per order, not {len(spec)}'


@pytest.mark.parametrize('pattern', [
    pytest.param(COADD, marks=pytest.mark.requires_steps('coadd1d')),
    pytest.param(TELLCORR, marks=pytest.mark.requires_steps('tellfit'))
])
def test_load_onespec(dataset, pattern):
    spec = Spectrum.read(str(dataset.find_one(pattern)))
    assert spec.meta['extract'] == 'OPT', f'{pattern}: expected the optimal extraction'
