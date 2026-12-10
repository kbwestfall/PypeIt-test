"""
The step-by-step reduction agrees with the full reduction.
"""
import pytest

from pypeit_test.helpers.step_by_step import compare_science_frames

pytestmark = pytest.mark.requires_steps('step_by_step')


@pytest.mark.parametrize('frame', ['m191118_0064', 'm191120_0043'])
def test_step_by_step(dataset, frame):
    compare_science_frames(dataset, frame, 'DET01')
