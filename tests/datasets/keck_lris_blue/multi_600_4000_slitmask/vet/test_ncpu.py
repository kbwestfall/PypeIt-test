"""
Reducing with several CPUs (``--ncpu 2``) changes nothing that matters.

See :mod:`pypeit_test.helpers.ncpu` for what is compared, and why not every array is
required to be identical.
"""
import pytest

from pypeit_test.helpers import ncpu

pytestmark = pytest.mark.requires_steps('ncpu')


def test_ncpu_same_detectors(dataset):
    ncpu.check_same_detectors(dataset)


def test_ncpu_same_structure(dataset):
    ncpu.check_same_structure(dataset)


def test_ncpu_wavelengths_agree(dataset):
    ncpu.check_wavelengths_agree(dataset)


def test_ncpu_spec2d_geometry_agrees(dataset):
    ncpu.check_spec2d_geometry_agrees(dataset)


@pytest.mark.xfail(
    reason='PypeIt is not reproducible run-to-run on multi-slit data; see '
           'https://github.com/pypeit/PypeIt/issues/2208',
    strict=False
)
def test_ncpu_flux_arrays_identical(dataset):
    ncpu.check_flux_arrays_identical(dataset)
