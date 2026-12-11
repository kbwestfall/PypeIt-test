"""
The step-by-step reduction agrees with the full reduction.
"""
import pytest

from pypeit_test.helpers.step_by_step import compare_science_frames

pytestmark = pytest.mark.requires_steps('step_by_step')


def test_step_by_step(dataset):
    compare_science_frames(dataset, 'd0225_0054', 'MSC01')
