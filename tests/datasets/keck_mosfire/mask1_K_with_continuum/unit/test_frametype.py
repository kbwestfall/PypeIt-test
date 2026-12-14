"""
Frame typing of the dataset's raw files: every frame, science and standard frames
included, is typed as in the dataset's PypeIt file.
"""
from pypeit_test.helpers.setups import check_frame_types


def test_frame_types(dataset):
    check_frame_types(dataset, ignore_types=())
