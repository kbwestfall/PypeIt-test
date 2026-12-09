"""
Module to run tests on PypeItSetup class
Requires files in Development suite and an Environmental variable
"""
import os
import glob

from IPython import embed

import numpy as np


from pypeit import pypeitsetup
from pypeit_test import paths


def get_lrisr_files():
    # Check for files
    file_root = os.path.join(paths.raw_data_dir(), 'keck_lris_red/long_600_7500_d560/LR')
    files = glob.glob(file_root+'*')
    files.sort()
    assert len(files) > 0
    return files


def test_run_on_bad_headers():
    files = get_lrisr_files()
    # Init
    setupc = pypeitsetup.PypeItSetup(files, spectrograph_name='keck_lris_red')
    # Run
    par, spectrograph, fitstbl = setupc.run(setup_only=True)
    # Test
    idx = np.where(setupc.fitstbl['filename'] == 'LR.20160216.05709.fits.gz')[0]
    assert setupc.fitstbl['target'][idx][0] is None
    assert len(setupc.fitstbl) == 23
