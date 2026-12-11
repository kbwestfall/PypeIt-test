"""
Tests of :mod:`pypeit_test.helpers.fiber_skysub`, on synthetic ``run_pypeit`` logs.
"""
import pytest

from pypeit_test.helpers import fiber_skysub


def _write_log(path, counts):
    """
    Write a log with a joint sky-fit line for each ``(n_sky, n_sci)``, among others.
    """
    lines = ['[INFO] - reduce.py:run:100 - Reducing']
    lines += [
        f'[INFO] - findobj.py:_fit_fiber_sky_bspline:512 - pass {i}: 1470817 pts from '
        f'{n_sky} sky + {n_sci} sci fibers'
        for i, (n_sky, n_sci) in enumerate(counts)
    ]
    lines += ['[INFO] - other.py:f:1 - 3 sky + 4 sci fibers, from another function']
    path.write_text('\n'.join(lines) + '\n')
    return path


def test_joint_sky_fiber_counts(tmp_path):
    log_file = _write_log(tmp_path / 'a.log', [(40, 320), (40, 0)])
    assert fiber_skysub.joint_sky_fiber_counts(log_file) == [(40, 320), (40, 0)], (
        'only the lines of the joint sky fit should be read, in order'
    )


def test_check_joint_fit_fibers(fake_dataset):
    log_file = fake_dataset.products_dir / 'a.log'
    _write_log(log_file, [(40, 320), (40, 320)])
    fiber_skysub.check_joint_fit_fibers(fake_dataset, 'a.log', use_sci=True)
    with pytest.raises(AssertionError, match='used science fibers, although'):
        fiber_skysub.check_joint_fit_fibers(fake_dataset, 'a.log', use_sci=False)

    _write_log(log_file, [(40, 0)])
    fiber_skysub.check_joint_fit_fibers(fake_dataset, 'a.log', use_sci=False)
    with pytest.raises(AssertionError, match='used no science fibers, although'):
        fiber_skysub.check_joint_fit_fibers(fake_dataset, 'a.log', use_sci=True)

    _write_log(log_file, [(0, 320)])
    with pytest.raises(AssertionError, match='used no sky fibers'):
        fiber_skysub.check_joint_fit_fibers(fake_dataset, 'a.log', use_sci=True)

    _write_log(log_file, [])
    with pytest.raises(AssertionError, match='no joint sky-fit fiber counts logged'):
        fiber_skysub.check_joint_fit_fibers(fake_dataset, 'a.log', use_sci=True)
