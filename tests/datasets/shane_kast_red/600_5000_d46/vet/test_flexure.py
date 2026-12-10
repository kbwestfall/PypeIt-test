"""
The spatial flexure correction of the science frames.
"""
from pypeit_test.helpers.flexure import check_spat_flexure_science


def test_spat_flexure_science(dataset):
    check_spat_flexure_science(
        dataset, 'shane_kast_red_600_5000_d46.pypeit', 'DET01', 5., 20, 0.
    )
