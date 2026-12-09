"""
Tests of :mod:`pypeit_test.helpers.quicklook`, on synthetic quick-look products.
"""
import pytest

from pypeit_test.helpers import quicklook
from pypeit_test.plugin import DatasetPathError
from pypeit_test.tests import synthetic


def _ql_products(dataset, name='std', folder='b27', quicklook_set=True, nspec1d=1):
    rdx_dir = quicklook.ql_reduction_dir(dataset, name, folder)
    synthetic.write_pypeit_file(rdx_dir / 'shane_kast_blue_A.pypeit', quicklook=quicklook_set)
    synthetic.touch(rdx_dir / 'Science' / 'spec2d_b27.fits')
    for i in range(nspec1d):
        synthetic.write_spec1d(
            rdx_dir / 'Science' / f'spec1d_b27_{i}.fits', synthetic.make_specobj(),
            synthetic.make_specobj(slitid=200)
        )
    return rdx_dir


def test_ql_reduction_dir(fake_dataset):
    assert quicklook.ql_reduction_dir(fake_dataset, 'std', 'b27') == (
        fake_dataset.workdir / 'QL_std' / 'b27'
    ), 'the QL outputs are under the workdir'


def test_check_ql_products(fake_dataset):
    _ql_products(fake_dataset)
    sobjs = quicklook.check_ql_products(fake_dataset, 'std', 'b27')
    assert sobjs.nobj == 2, 'the spectra of the spec1d file are returned'


def test_check_ql_products_in_setup_dataset(tmp_path, monkeypatch):
    monkeypatch.setenv('PYPEIT_TST', str(tmp_path))
    dataset = synthetic.make_dataset_context(tmp_path, pypeit_setup=True)
    _ql_products(dataset)
    sobjs = quicklook.check_ql_products(dataset, 'std', 'b27')
    assert sobjs.nobj == 2, 'QL outputs are under the workdir even with pypeit_setup'


def test_check_ql_products_fails(fake_dataset):
    _ql_products(fake_dataset, name='noql', quicklook_set=False)
    with pytest.raises(AssertionError, match='should set quicklook'):
        quicklook.check_ql_products(fake_dataset, 'noql', 'b27')
    _ql_products(fake_dataset, name='unset', quicklook_set=None)
    with pytest.raises(AssertionError, match='should set quicklook'):
        quicklook.check_ql_products(fake_dataset, 'unset', 'b27')
    _ql_products(fake_dataset, name='two', nspec1d=2)
    with pytest.raises(DatasetPathError, match='expected 1 file.*spec1d'):
        quicklook.check_ql_products(fake_dataset, 'two', 'b27')
    with pytest.raises(DatasetPathError, match='expected 1 file.*pypeit'):
        quicklook.check_ql_products(fake_dataset, 'std', 'b27-b28')
