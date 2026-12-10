"""
Tests of :mod:`pypeit_test.helpers.echelle`, with the spec2d reader replaced by a stub.
"""
from types import SimpleNamespace

import numpy as np
import pytest

from pypeit_test.helpers import echelle
from pypeit_test.plugin import DatasetPathError
from pypeit_test.tests import synthetic


def _stub(read, mask):
    """
    Return a stand-in for ``Spec2DObj.from_file`` that records the file and detector
    read and gives a slit mask.
    """
    return lambda path, det: read.append((path.name, det)) or SimpleNamespace(
        slits=SimpleNamespace(mask=np.array(mask))
    )


def test_check_orders(fake_dataset, monkeypatch):
    for name in ['spec2d_b.fits', 'spec2d_a.fits']:
        synthetic.touch(fake_dataset.products_dir / 'Science' / name)
    read = []
    monkeypatch.setattr(echelle.spec2dobj.Spec2DObj, 'from_file', _stub(read, [0, 0, 0]))
    echelle.check_orders(fake_dataset)
    assert read == [('spec2d_a.fits', 'DET01')], 'the first spec2d file, detector 1'

    monkeypatch.setattr(echelle.spec2dobj.Spec2DObj, 'from_file', _stub(read, [0, 2, 4]))
    message = '2 order\\(s\\) flagged in spec2d_a.fits \\(MSC01\\)'
    with pytest.raises(AssertionError, match=message):
        echelle.check_orders(fake_dataset, det='MSC01')
    echelle.check_orders(fake_dataset, max_bad=2)


def test_check_orders_without_spec2d(fake_dataset):
    with pytest.raises(DatasetPathError, match='spec2d'):
        echelle.check_orders(fake_dataset)


class _Objects(list):
    """
    A stand-in for :class:`~pypeit.specobjs.SpecObjs`: a list of objects with ``nobj``.
    """
    @property
    def nobj(self):
        return len(self)


def _forced_object(order, fracpos=0.5, counts=10., ivar=1.):
    """
    Return a stand-in for a forced object, with boxcar and optimal extractions of
    constant counts and inverse variance.
    """
    spec = np.full(20, counts)
    spec_ivar = np.full(20, ivar)
    return SimpleNamespace(
        ECH_ORDER=order, SPAT_FRACPOS=fracpos, BOX_COUNTS=spec, BOX_COUNTS_IVAR=spec_ivar,
        OPT_COUNTS=spec, OPT_COUNTS_IVAR=spec_ivar
    )


def test_check_forced_center_objects():
    sobjs = _Objects([_forced_object(60), _forced_object(61)])
    echelle.check_forced_center_objects(sobjs, 2, 'test')
    with pytest.raises(AssertionError, match='test: only 2 order\\(s\\) extracted'):
        echelle.check_forced_center_objects(sobjs, 3, 'test')
    with pytest.raises(AssertionError, match='order 61: object at 0.4'):
        echelle.check_forced_center_objects(
            _Objects([_forced_object(60), _forced_object(61, fracpos=0.4)]), 2, 'test'
        )
    with pytest.raises(AssertionError, match='order 60: median S/N of the boxcar'):
        echelle.check_forced_center_objects(_Objects([_forced_object(60, counts=4.)]), 1, 'test')
    weak = _forced_object(60)
    weak.OPT_COUNTS = None
    with pytest.raises(AssertionError, match='order 60: no optimal extraction'):
        echelle.check_forced_center_objects(_Objects([weak]), 1, 'test')


def test_check_forced_center_extraction(fake_dataset, monkeypatch):
    synthetic.touch(fake_dataset.products_dir / 'Science' / 'spec1d_d144-star.fits')
    read = []
    monkeypatch.setattr(
        echelle.specobjs.SpecObjs, 'from_fitsfile',
        lambda path: read.append(path.name) or _Objects([_forced_object(60)])
    )
    echelle.check_forced_center_extraction(fake_dataset, 'spec1d_d144-*.fits', 1)
    assert read == ['spec1d_d144-star.fits'], 'the matching spec1d file should be read'
    with pytest.raises(AssertionError, match='shane_kast_blue/fake spec1d_d144-star.fits'):
        echelle.check_forced_center_extraction(fake_dataset, 'spec1d_d144-*.fits', 2)
    with pytest.raises(DatasetPathError, match='spec1d_d2100'):
        echelle.check_forced_center_extraction(fake_dataset, 'spec1d_d2100-*.fits', 1)
