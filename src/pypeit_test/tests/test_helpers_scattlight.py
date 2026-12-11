"""
Tests of :mod:`pypeit_test.helpers.scattlight`, on synthetic residuals, with PypeIt's
calibration readers replaced by stand-ins.
"""
from types import SimpleNamespace

import numpy as np
import pytest

from pypeit_test.helpers import scattlight
from pypeit_test.tests import synthetic


def _frame(scale, seed=1):
    """
    Return a model of 100 and a measurement scattered around it by ``scale``, as a
    fraction of the model.
    """
    rng = np.random.default_rng(seed=seed)
    model = np.full((20, 30), 100.)
    return SimpleNamespace(
        scattlight_raw=model * (1 + scale * rng.standard_normal(model.shape)),
        scattlight_model=model
    )


def test_residual_stats():
    frame = _frame(0.02)
    offslit = np.zeros(frame.scattlight_model.shape, dtype=bool)
    offslit[:, :5] = True
    frame.scattlight_raw[:, 5:] = 1e4
    median, std = scattlight.residual_stats(
        frame.scattlight_raw, frame.scattlight_model, offslit
    )
    assert abs(median) < 0.01, 'the pixels on the slits should be ignored'
    assert std == pytest.approx(0.02, rel=0.3), 'the robust deviation should be about 2%'


def test_check_residual_stats():
    scattlight.check_residual_stats(0.01, 0.05, 0.1, 'test')
    with pytest.raises(AssertionError, match='test: the median residual 0.0600'):
        scattlight.check_residual_stats(0.06, 0.05, 0.1, 'test')
    with pytest.raises(AssertionError, match='standard deviation 0.2000 is not below 0.1'):
        scattlight.check_residual_stats(0.01, 0.2, 0.1, 'test')


def _par(pad=2):
    return {
        'scienceframe': {
            'process': {'scattlight': {'finecorr_pad': pad, 'finecorr_mask': None}}
        }
    }


def _slits(offslit_columns):
    """
    Return stand-in slits: one slit, with everything outside it in the given columns.
    """
    img = np.zeros((20, 30), dtype=int)
    img[:, offslit_columns] = -1
    return SimpleNamespace(
        select_edges=lambda flexure: (np.full(20, 10.), np.full(20, 20.), None), binspat=1,
        slit_img=lambda pad, flexure: img
    )


def test_check_scattlight(fake_dataset, monkeypatch):
    calibrations = fake_dataset.products_dir / 'Calibrations'
    for name in ['ScatteredLight_A_0_DET01.fits.gz', 'Edges_A_0_DET01.fits.gz']:
        synthetic.touch(calibrations / name)
    frames = {'frame': _frame(0.02)}
    monkeypatch.setattr(
        scattlight.scattlight.ScatteredLight, 'from_file', lambda path: frames['frame']
    )
    monkeypatch.setattr(
        scattlight.edgetrace.EdgeTraceSet, 'from_file',
        lambda path: SimpleNamespace(get_slits=lambda: _slits(slice(0, 5)))
    )
    monkeypatch.setattr(
        scattlight.core_scattlight, 'mask_slit_regions',
        lambda offslit, centrace, mask_regions=None: offslit
    )
    scattlight.check_scattlight(fake_dataset, _par())

    frames['frame'] = _frame(0.3)
    with pytest.raises(AssertionError, match='scattered light: the residuals'):
        scattlight.check_scattlight(fake_dataset, _par())
