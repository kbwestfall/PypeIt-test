"""
The spatial flexure correction of the science frames.
"""
from pypeit_test.helpers.flexure import check_spat_flexure_science


def test_spat_flexure_science(dataset):
    check_spat_flexure_science(
        dataset, 'keck_lris_blue_multi_600_4000_d560_slitless.pypeit', 'DET01', 5., 10, 3.3
    )
