"""
Reading the spectra with ``specutils``.
"""
import numpy as np
import pytest

from pypeit import PypeItError
from pypeit.specutils import Spectrum, SpectrumList

try:
    from pypeit.specutils import pypeit_loaders
except ModuleNotFoundError:
    pypeit_loaders = None

pytestmark = pytest.mark.skipif(
    Spectrum is None or SpectrumList is None or pypeit_loaders is None,
    reason='specutils not installed'
)

SCI_SPEC1D = 'Science/spec1d_b27-J1217p3905*.fits'
COADD = 'J1217p3905_coadd.fits'


def test_identify_as_spec1d_file(dataset):
    spec_file = dataset.find_one(SCI_SPEC1D)
    assert pypeit_loaders.identify_pypeit_spec1d(None, spec_file), (
        'Did not identify spec1d file as a pypeit file'
    )


@pytest.mark.requires_steps('coadd1d')
def test_identify_as_onespec_file(dataset):
    assert pypeit_loaders.identify_pypeit_onespec(None, dataset.product(COADD)), (
        'Did not identify coadd file as a pypeit file'
    )


def test_load_spec1d(dataset):
    spec_file = str(dataset.find_one(SCI_SPEC1D))

    # A Spectrum read fails
    with pytest.raises(PypeItError):
        Spectrum.read(spec_file)

    # Correctly use SpectrumList to read the file
    spec = SpectrumList.read(spec_file)
    assert len(spec) == 1, 'Should only be one spectrum'
    assert spec[0].meta['extract'] == 'OPT', 'Optimal extraction should have been performed'

    # Whether the spectrum is flux-calibrated depends on whether the flux step ran.  If the
    # default read is fluxed, try reading the unfluxed version.
    if spec[0].meta['fluxed']:
        unfluxed_spec = SpectrumList.read(spec_file, fluxed=False)
        assert not unfluxed_spec[0].meta['fluxed'], 'Attempt to read unfluxed data failed'
        assert not np.array_equal(spec[0].flux.data, unfluxed_spec[0].flux.data), (
            'Fluxed spectrum should be different from unfluxed spectrum'
        )

    # The unfluxed, boxcar-extracted spectrum
    unfluxed_box_spec = SpectrumList.read(spec_file, extract='BOX', fluxed=False)
    assert unfluxed_box_spec[0].meta['extract'] == 'BOX', 'Should have read boxcar extraction'


@pytest.mark.requires_steps('coadd1d')
def test_load_onespec(dataset):
    coadd_file = str(dataset.product(COADD))

    # Read it as a list.  BEWARE: This works without bespoke pypeit code, so there must be
    # something within specutils that enables this.
    spec = SpectrumList.read(coadd_file)
    assert len(spec) == 1, 'Should have only read one spectrum'

    # Read as a single Spectrum
    spec = Spectrum.read(coadd_file)
    assert not spec.meta['grid'], 'Default read should use the contribution-weighted wavelengths'

    # The grid wavelength vector
    grid_spec = Spectrum.read(coadd_file, grid=True)
    assert grid_spec.meta['grid'], 'Did not set grid flag correctly.'
    assert not np.array_equal(spec.spectral_axis.data, grid_spec.spectral_axis.data), (
        'Wavelength vector did not change between grid and contribution-weighted read'
    )
