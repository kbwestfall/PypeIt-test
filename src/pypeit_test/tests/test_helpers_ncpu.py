"""
Tests of :mod:`pypeit_test.helpers.ncpu`, on synthetic serial and ``--ncpu``
reductions.
"""
import numpy as np
import pytest
from astropy.io import fits

from pypeit_test.helpers import ncpu
from pypeit_test.tests import synthetic


def _science(dataset, parallel):
    """
    Return the Science directory of the serial or the parallel reduction.
    """
    root = dataset.products_dir / 'ncpu' if parallel else dataset.products_dir
    return root / 'Science'


def _write_spec2d(path, dets=('DET01', 'DET02'), scale=1., zero=0, sky=1.):
    """
    Write a synthetic spec2d file with image extensions for each detector.  The
    images are multiplied by ``scale``, the first ``zero`` rows of ``SCIIMG`` set to
    zero, and ``SKYMODEL`` set to ``sky``.
    """
    rng = np.random.default_rng(seed=1)
    image = 1. + rng.random((50, 40))
    hdus = [fits.PrimaryHDU()]
    for det in dets:
        sciimg = image * scale
        sciimg[:zero] = 0.
        hdus += [
            fits.ImageHDU(data=sciimg, name=f'{det}-SCIIMG'),
            fits.ImageHDU(data=image * scale, name=f'{det}-WAVEIMG'),
            fits.ImageHDU(data=np.full((50, 40), sky), name=f'{det}-SKYMODEL'),
            fits.BinTableHDU.from_columns(
                [fits.Column(name='x', format='D', array=np.arange(3.))],
                name=f'{det}-MASKDEF_DESIGNTAB'
            )
        ]
    path.parent.mkdir(parents=True, exist_ok=True)
    fits.HDUList(hdus).writeto(path)


def _write_pair(dataset, parallel_spec1d=None, **parallel_spec2d):
    """
    Write identical serial and parallel reductions, except for the given parallel
    spectra and spec2d options.
    """
    sobjs = [synthetic.make_specobj(det='DET01'), synthetic.make_specobj(det='DET02')]
    synthetic.write_spec1d(_science(dataset, False) / 'spec1d_a-obj.fits', *sobjs)
    synthetic.write_spec1d(
        _science(dataset, True) / 'spec1d_a-obj.fits',
        *(sobjs if parallel_spec1d is None else parallel_spec1d)
    )
    _write_spec2d(_science(dataset, False) / 'spec2d_a-obj.fits')
    _write_spec2d(_science(dataset, True) / 'spec2d_a-obj.fits', **parallel_spec2d)


def test_rel_quantile_and_nonzero_delta():
    a = np.arange(1., 10001.)
    b = a.copy()
    b[0] = 0.
    assert ncpu.rel_quantile(a, b) == 0., 'one boundary pixel should not reach the quantile'
    assert ncpu.rel_quantile(a, 2 * a) == pytest.approx(0.5), (
        'a scaled array should differ everywhere'
    )
    assert ncpu.rel_quantile(a, a[:-1]) == np.inf, 'different shapes should give inf'
    assert ncpu.nonzero_delta(a, b) == 1, 'one element was zeroed'


def test_identical_reductions_agree(fake_dataset):
    _write_pair(fake_dataset)
    ncpu.check_same_detectors(fake_dataset)
    ncpu.check_same_structure(fake_dataset)
    ncpu.check_wavelengths_agree(fake_dataset)
    ncpu.check_spec2d_geometry_agrees(fake_dataset)
    ncpu.check_flux_arrays_identical(fake_dataset)


def test_check_same_detectors(fake_dataset):
    _write_pair(fake_dataset, dets=('DET01', 'DET03'))
    with pytest.raises(AssertionError, match='different detectors: serial'):
        ncpu.check_same_detectors(fake_dataset)


def test_check_same_detectors_vacuous(fake_dataset):
    _write_spec2d(_science(fake_dataset, False) / 'spec2d_a-obj.fits', dets=('DET01',))
    _write_spec2d(_science(fake_dataset, True) / 'spec2d_a-obj.fits', dets=('DET01',))
    with pytest.raises(AssertionError, match="covered only \\['DET01'\\]"):
        ncpu.check_same_detectors(fake_dataset)


def test_check_same_structure_missing_file(fake_dataset):
    _write_pair(fake_dataset)
    (_science(fake_dataset, True) / 'spec1d_a-obj.fits').unlink()
    with pytest.raises(AssertionError, match='the --ncpu reduction did not write spec1d_a'):
        ncpu.check_same_structure(fake_dataset)


def test_check_same_structure_objects(fake_dataset):
    _write_pair(fake_dataset, parallel_spec1d=[synthetic.make_specobj(det='DET02')])
    with pytest.raises(AssertionError, match='serial found 2 objects, --ncpu found 1'):
        ncpu.check_same_structure(fake_dataset)


def test_check_same_structure_order(fake_dataset):
    _write_pair(
        fake_dataset,
        parallel_spec1d=[synthetic.make_specobj(det='DET02'), synthetic.make_specobj()]
    )
    with pytest.raises(AssertionError, match='different detectors, or in a different order'):
        ncpu.check_same_structure(fake_dataset)


def test_check_same_structure_stale(fake_dataset):
    sobj = synthetic.make_specobj()
    _write_pair(fake_dataset, parallel_spec1d=[sobj, sobj])
    with pytest.raises(AssertionError, match='--ncpu reduction has 2 objects but only 1'):
        ncpu.check_same_structure(fake_dataset)


def test_check_same_structure_extensions(fake_dataset):
    _write_pair(fake_dataset)
    path = _science(fake_dataset, True) / 'spec2d_a-obj.fits'
    with fits.open(path) as hdu:
        fits.HDUList(list(hdu)[:-1]).writeto(path, overwrite=True)
    with pytest.raises(AssertionError, match='wrote different extensions'):
        ncpu.check_same_structure(fake_dataset)


def test_check_wavelengths_agree(fake_dataset):
    shifted = synthetic.make_specobj(det='DET02', wave=np.linspace(6000., 7000., 10))
    _write_pair(fake_dataset, parallel_spec1d=[synthetic.make_specobj(), shifted])
    with pytest.raises(AssertionError, match='object 1 OPT_WAVE: 99.9% quantile'):
        ncpu.check_wavelengths_agree(fake_dataset)


def test_check_spec2d_geometry_agrees(fake_dataset):
    _write_pair(fake_dataset, scale=1.5)
    with pytest.raises(AssertionError, match='DET01-SCIIMG: 99.9% quantile'):
        ncpu.check_spec2d_geometry_agrees(fake_dataset)


def test_check_spec2d_geometry_zeroed(fake_dataset):
    _write_pair(fake_dataset, zero=5)
    with pytest.raises(AssertionError, match='non-zero element count differs by 200'):
        ncpu.check_spec2d_geometry_agrees(fake_dataset)


def test_check_flux_arrays_identical(fake_dataset):
    _write_pair(fake_dataset, sky=1.0001)
    with pytest.raises(AssertionError, match='DET01-SKYMODEL differs'):
        ncpu.check_flux_arrays_identical(fake_dataset)
