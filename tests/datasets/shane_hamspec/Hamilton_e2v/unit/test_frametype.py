"""
Frame typing of the dataset's raw files: every frame, science and standard frames
included, is typed as in the dataset's PypeIt file.

The Hamilton frames are typed from the aperture plate (``PLATENAM``): wide plates are
pixel flats and narrow plates are trace and illumination flats (see
``shane_hamspec.check_frame_type``).
"""
from pypeit_test.helpers.setups import check_frame_types


def test_frame_types(dataset):
    check_frame_types(dataset, ignore_types=())
