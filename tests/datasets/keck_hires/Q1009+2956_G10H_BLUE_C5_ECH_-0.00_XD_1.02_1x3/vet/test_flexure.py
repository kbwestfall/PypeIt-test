"""
The spatial flexure correction of the science frames.
"""
from pypeit_test.helpers.flexure import check_spat_flexure_science


def test_spat_flexure_science(dataset):
    check_spat_flexure_science(
        dataset, 'keck_hires_q1009+2956_g10h_blue_c5_ech_-0.00_xd_1.02_1x3.pypeit', 'MSC01', 1.,
        5, 1.3
    )
