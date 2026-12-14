"""
``pypeit_setup`` on the dataset's raw data with that of three other MOSFIRE setups:
separating the four configurations, and the combination and background groups of each
dither pattern.
"""
import numpy as np
import pytest

from pypeit_test.helpers.setups import metadata_from_pypeit_file
from pypeit_test.helpers.setups import raw_fits_files
from pypeit_test.helpers.setups import write_setup_pypeit_files

OTHERS = [
    'keck_mosfire/long2pos1_H', 'keck_mosfire/mask1_K_with_continuum', 'keck_mosfire/Y_multi'
]


@pytest.mark.requires_datasets(*OTHERS)
def test_multiconfig(dataset):
    files = raw_fits_files(dataset, *[dataset.dependency(name) for name in OTHERS])
    pypeit_files = write_setup_pypeit_files(files, 'keck_mosfire', dataset.scratch / 'output')
    assert len(pypeit_files) == 4, f'Should write 4 PypeIt files, not {len(pypeit_files)}'

    # The combination and background groups of the science and standard frames of each
    # configuration: ABBA, long2pos, ABA'B' and mask nodding
    groups = [
        ([1, 2, 2, 1], [2, 1, 1, 2]), ([5, 6, 7, 8], [6, 5, 8, 7]),
        ([9, 10, 11, 12], [10, 9, 12, 11]), ([13, 14, 15, 16], [14, 13, 16, 15])
    ]
    for pypeit_file, setup, calib_id, (comb, bkg) in zip(
        pypeit_files, ['A', 'B', 'C', 'D'], ['0', '1', '2', '3'], groups
    ):
        fitstbl = metadata_from_pypeit_file(pypeit_file)
        assert np.all(fitstbl['setup'] == setup), f'Every frame should be in setup {setup}'
        assert np.all(fitstbl['calib'].astype(str) == calib_id), (
            f'Every frame of setup {setup} should be in calibration group {calib_id}'
        )
        sci_std = np.array(
            ['science' in t or 'standard' in t for t in fitstbl['frametype']]
        ) & (fitstbl['setup'] == setup)
        assert np.all(fitstbl['comb_id'][sci_std] == comb), (
            f'Setup {setup}: the combination groups should be {comb}'
        )
        assert np.all(fitstbl['bkg_id'][sci_std] == bkg), (
            f'Setup {setup}: the background groups should be {bkg}'
        )
