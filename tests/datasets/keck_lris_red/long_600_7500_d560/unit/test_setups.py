"""
Building the metadata table of the dataset's raw files, some of which have incomplete
headers.
"""
import numpy as np

from pypeit import pypeitsetup


def test_run_on_bad_headers(dataset):
    files = [str(f) for f in dataset.find_all('LR*', directory=dataset.raw_dir)]
    setupc = pypeitsetup.PypeItSetup(files, spectrograph_name='keck_lris_red')
    setupc.run(setup_only=True)
    idx = np.where(setupc.fitstbl['filename'] == 'LR.20160216.05709.fits.gz')[0]
    assert setupc.fitstbl['target'][idx][0] is None, (
        'The target of LR.20160216.05709, whose header lacks it, should be None'
    )
    assert len(setupc.fitstbl) == 23, f'Should read 23 files, not {len(setupc.fitstbl)}'
