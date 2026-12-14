"""
``pypeit_setup`` on the dataset's raw data with that of ``keck_deimos/830G_L_8400``:
separating the two configurations, assigning the bias to one, and removing frames of
invalid configurations.
"""
import numpy as np
import pytest

from pypeit import pypeitsetup

from pypeit_test.helpers.setups import check_setup_groups
from pypeit_test.helpers.setups import raw_fits_files
from pypeit_test.helpers.setups import write_setup_pypeit_files

OTHER = 'keck_deimos/830G_L_8400'


@pytest.mark.requires_datasets(OTHER)
def test_multiconfig(dataset):
    files = raw_fits_files(dataset, dataset.dependency(OTHER))
    pypeit_files = write_setup_pypeit_files(files, 'keck_deimos', dataset.scratch / 'output')
    check_setup_groups(pypeit_files, ['A', 'B'], ['0', '1'])


@pytest.mark.requires_datasets(OTHER)
def test_multiconfig_clean(dataset):
    files = raw_fits_files(dataset, dataset.dependency(OTHER))
    ps = pypeitsetup.PypeItSetup(files, spectrograph_name='keck_deimos')
    ps.build_fitstbl(strict=False)
    ps.get_frame_types(flag_unknown=True)

    cfgs = ps.fitstbl.unique_configurations()
    assert len(cfgs) == 2, f'Should find 2 configurations, not {len(cfgs)}'

    ps.fitstbl.set_configurations(cfgs)
    biases = np.where(ps.fitstbl.find_frames('bias'))[0]
    assert biases.size == 1, f'Should find 1 bias, not {biases.size}'
    assert ps.fitstbl['setup'][biases[0]] == 'B', 'The bias should be in configuration B'
    assert len(ps.fitstbl) == 25, f'The table should have 25 rows, not {len(ps.fitstbl)}'

    # All frames are from valid configurations
    ps.fitstbl.clean_configurations()
    assert len(ps.fitstbl) == 25, 'Cleaning should remove no frame'

    # Make the amplifier of one frame and the mode of another invalid
    ps.fitstbl['amp'][0] = 'DUAL:A+B'
    ps.fitstbl['mode'][1] = 'Direct'
    ps.fitstbl.clean_configurations()
    assert len(ps.fitstbl) == 23, 'Cleaning should remove the two invalid frames'
