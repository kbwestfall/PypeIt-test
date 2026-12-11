"""
The spatial flexure correction of the science frames.
"""
from pypeit_test.helpers.flexure import check_spat_flexure_science


def test_spat_flexure_science(dataset):
    check_spat_flexure_science(dataset, 'keck_esi_ech_2x1.pypeit', 'DET01', 0.1, 10, 0.1)
