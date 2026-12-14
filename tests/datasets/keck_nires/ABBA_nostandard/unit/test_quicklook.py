"""
Regrouping the dithered science frames and standards of the dataset for ``pypeit_ql``.
"""
import numpy as np
import pytest

from pypeit import PypeItError
from pypeit import pypeitsetup
from pypeit.scripts import ql


def _setup(dataset):
    """
    Return the dataset's metadata after ``pypeit_setup``, without the observations of
    ``eris_28 0620`` (the quick-look regrouping needs a single science target).
    """
    files = [str(f) for f in dataset.find_all('*fits*', directory=dataset.raw_dir)]
    ps = pypeitsetup.PypeItSetup(files, spectrograph_name='keck_nires')
    ps.run(setup_only=True)
    with pytest.raises(PypeItError):
        # More than one science target
        ql.quicklook_regroup(ps.fitstbl)
    ps.remove_table_rows(ps.fitstbl['target'] == 'eris_28 0620', regroup=True)
    return ps.fitstbl


def _check_groups(fitstbl, science_ids, standard_id):
    is_sci = fitstbl.find_frames('science')
    comb_ids = np.unique(fitstbl['comb_id'].data[is_sci])
    assert np.array_equal(comb_ids, np.array(science_ids)), (
        f'The science combination groups should be {science_ids}, not {comb_ids}'
    )
    is_std = fitstbl.find_frames('standard')
    assert all(fitstbl['bkg_id'].data[is_std] == -1), (
        'No background frames were taken for the standard'
    )
    assert all(fitstbl['comb_id'].data[is_std] == standard_id), (
        f'All standards should be combined, in group {standard_id}'
    )


def test_dither_parse(dataset):
    fitstbl = _setup(dataset)
    ql.quicklook_regroup(fitstbl)
    _check_groups(fitstbl, [0, 1], 2)


def test_dither_parse_offset(dataset):
    fitstbl = _setup(dataset)
    # Put the last ABBA sequence at a different offset
    last_dither = fitstbl.find_frames('science', index=True)[-4:]
    fitstbl['dithoff'].data[last_dither] = [3.0, -3.0, -3.0, 3.0]
    ql.quicklook_regroup(fitstbl)
    _check_groups(fitstbl, [0, 1, 2, 3], 4)
