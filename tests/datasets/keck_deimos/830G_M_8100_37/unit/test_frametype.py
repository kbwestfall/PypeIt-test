"""
Frame typing of the dataset's raw files: the calibration frames are typed as in
``keck_deimos_830g_m_8100_37.pypeit``, the dataset's PypeIt file (a data-only dataset, which
isn't reduced).
"""
from pypeit_test.helpers.setups import check_frame_types


def test_frame_types(dataset):
    check_frame_types(dataset, pypeit_file='keck_deimos_830g_m_8100_37.pypeit')
