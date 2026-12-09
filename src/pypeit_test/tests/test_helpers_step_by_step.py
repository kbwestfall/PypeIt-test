"""
Tests of :mod:`pypeit_test.helpers.step_by_step`, on synthetic spectra.
"""
from types import SimpleNamespace

import numpy as np
import pytest

from pypeit_test.helpers import step_by_step
from pypeit_test.tests import synthetic


def test_float_tolerance():
    a = np.linspace(1., 2., 10)
    assert step_by_step.float_tolerance(a, a.copy()) == 1e-16, 'identical arrays'
    assert step_by_step.float_tolerance(a, a * (1 + 1e-6)) == 1e-6, 'a small difference'
    assert step_by_step.float_tolerance(a, a * 0.1) == np.inf, 'a large difference'
    assert step_by_step.float_tolerance(None, None) == 0., 'both missing'
    assert step_by_step.float_tolerance(a, None) == np.inf, 'one missing'
    assert step_by_step.float_tolerance(a, a[:5]) == np.inf, 'different shapes'
    b = a.copy()
    b[3] = np.nan
    assert step_by_step.float_tolerance(b, b.copy()) == 1e-16, 'NaN in both is equal'
    assert step_by_step.float_tolerance(a, b) == np.inf, 'NaN in one is a difference'


def test_check_arrays_agree():
    a = np.linspace(1., 2., 10)
    step_by_step.check_arrays_agree(a, a * (1 + 1e-6), 'sciimg')
    with pytest.raises(AssertionError, match='sciimg differs.*tolerance inf'):
        step_by_step.check_arrays_agree(a, a * 0.1, 'sciimg')
    with pytest.raises(AssertionError, match='allowed 1e-08'):
        step_by_step.check_arrays_agree(a, a * (1 + 1e-6), 'sciimg', max_tolerance=1e-8)


def test_check_spec1d_agree():
    full = synthetic.make_specobjs(
        synthetic.make_specobj(), synthetic.make_specobj(det='DET02')
    )
    same = synthetic.make_specobjs(
        synthetic.make_specobj(), synthetic.make_specobj(det='DET02')
    )
    step_by_step.check_spec1d_agree(full, same, 'DET01', 'b24')

    different = synthetic.make_specobjs(
        synthetic.make_specobj(counts=np.arange(10.) * 5), synthetic.make_specobj(det='DET02')
    )
    with pytest.raises(AssertionError, match='SLIT0175-DET01 BOX_COUNTS differs'):
        step_by_step.check_spec1d_agree(full, different, 'DET01', 'b24')
    step_by_step.check_spec1d_agree(full, different, 'DET02', 'b24')

    extra = synthetic.make_specobjs(
        synthetic.make_specobj(), synthetic.make_specobj(slitid=300)
    )
    with pytest.raises(AssertionError, match='extracted 1 object.*step-by-step reduction 2'):
        step_by_step.check_spec1d_agree(full, extra, 'DET01', 'b24')


def test_check_spec1d_agree_skips_unmatched(capsys):
    full = synthetic.make_specobjs(synthetic.make_specobj())
    renamed = synthetic.make_specobjs(synthetic.make_specobj(slitid=999, counts=np.ones(10)))
    step_by_step.check_spec1d_agree(full, renamed, 'DET01', 'b24')
    assert 'is in the step-by-step reduction 0 times' in capsys.readouterr().out, (
        'an object not found by name is reported, not compared'
    )


def _spec2d_stub(sciimgs):
    """
    Return a stand-in for ``Spec2DObj.from_file`` that gives each file the processed
    image in ``sciimgs``, keyed by its name.
    """
    return lambda path, detname: SimpleNamespace(sciimg=sciimgs[path.name])


def test_compare_science_frames(fake_dataset, monkeypatch):
    full_dir = fake_dataset.products_dir / 'Science'
    by_steps_dir = fake_dataset.products_dir / 'step_by_step' / 'Science'
    for directory in [full_dir, by_steps_dir]:
        synthetic.touch(directory / f'spec2d_b24-{directory.parent.name}.fits')
        synthetic.write_spec1d(directory / f'spec1d_b24-{directory.parent.name}.fits')
    image = np.ones((5, 5))
    monkeypatch.setattr(
        step_by_step.spec2dobj.Spec2DObj, 'from_file', _spec2d_stub({
            f'spec2d_b24-{fake_dataset.workdir.name}.fits': image,
            'spec2d_b24-step_by_step.fits': image.copy()
        })
    )
    step_by_step.compare_science_frames(fake_dataset, 'b24', 'DET01')

    monkeypatch.setattr(
        step_by_step.spec2dobj.Spec2DObj, 'from_file', _spec2d_stub({
            f'spec2d_b24-{fake_dataset.workdir.name}.fits': image,
            'spec2d_b24-step_by_step.fits': image * 0.1
        })
    )
    with pytest.raises(AssertionError, match='b24 DET01 sciimg differs'):
        step_by_step.compare_science_frames(fake_dataset, 'b24', 'DET01')
