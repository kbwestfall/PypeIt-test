"""
Building and grouping the metadata table of the dataset's raw files, alone and with
those of the other LRIS red multi-slit setups, and writing the calibration association.
"""
import numpy as np
import pytest
import yaml

from pypeit.calibrations import Calibrations
from pypeit.pypeitsetup import PypeItSetup

# The other multi-slit setups whose raw files are read with this dataset's
OTHERS = [
    'keck_lris_red/multi_1200_9000_d680', 'keck_lris_red/multi_1200_9000_d680_1x2',
    'keck_lris_red/multi_600_5000_d560', 'keck_lris_red/multi_900_5500_d560'
]


def _grouped_setup(files):
    """
    Build, type, configure and group the metadata of a set of raw files.
    """
    ps = PypeItSetup(files, cfg_lines=['[rdx]', 'spectrograph = keck_lris_red'])
    ps.build_fitstbl()
    ps.get_frame_types(flag_unknown=True)
    ps.fitstbl.set_configurations(ps.fitstbl.unique_configurations())
    ps.fitstbl.set_calibration_groups()
    return ps


def _files(*datasets):
    return [str(f) for d in datasets for f in d.find_all('*.fits*', directory=d.raw_dir)]


def test_lris_red_multi_400(dataset):
    ps = _grouped_setup(_files(dataset))
    assert np.all(ps.fitstbl['setup'] == 'A'), 'All frames should be in configuration A'


def test_lris_red_multi_calib(dataset):
    ps = _grouped_setup(_files(dataset))
    calib_file = dataset.scratch / 'test.calib'
    caldir = dataset.scratch / ps.par['calibrations']['calib_dir']
    Calibrations.association_summary(
        str(calib_file), ps.fitstbl, ps.spectrograph, caldir, overwrite=True
    )
    with open(calib_file, 'r') as f:
        calib = yaml.load(f, Loader=yaml.FullLoader)
    assert list(calib['A'].keys()) == ['--', 0], (
        f'Configuration A should list its header and calibration group 0, not '
        f'{list(calib["A"].keys())}'
    )


@pytest.mark.requires_datasets(*OTHERS)
def test_lris_red_multi(dataset):
    others = [dataset.dependency(name) for name in OTHERS]
    ps = _grouped_setup(_files(dataset, *others))
    assert np.all(ps.fitstbl['setup'] != 'None'), (
        'Every frame of the multi-slit setups should be assigned a configuration'
    )


@pytest.mark.requires_datasets(*OTHERS)
def test_lris_red_multi_run(dataset):
    others = [dataset.dependency(name) for name in OTHERS]
    ps = PypeItSetup(
        _files(dataset, *others), cfg_lines=['[rdx]', 'spectrograph = keck_lris_red']
    )
    ps.run(setup_only=True)
    assert len(ps.fitstbl) >= 40, f'Should find 40 or more files, not {len(ps.fitstbl)}'
    arcs = ps.fitstbl['filename'][ps.fitstbl.find_frames('arc')]
    assert len(arcs) >= 2, f'Should find two or more arcs, not {len(arcs)}'
    assert 'r170320_2017.fits.gz' in arcs, 'r170320_2017.fits.gz should be typed as an arc'
    science = ps.fitstbl['filename'][ps.fitstbl.find_frames('science')]
    assert 'r170816_0057.fits' in science, 'r170816_0057.fits should be typed as science'
