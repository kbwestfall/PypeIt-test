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
