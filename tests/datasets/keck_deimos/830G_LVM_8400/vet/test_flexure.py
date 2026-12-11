"""
The spatial flexure correction of the science frames.
"""
from pypeit_test.helpers.flexure import check_spat_flexure_science


def test_spat_flexure_science(dataset):
    check_spat_flexure_science(dataset, 'keck_deimos_830g_lvm_8400.pypeit', 'MSC03', 5., 10, 0.2)
