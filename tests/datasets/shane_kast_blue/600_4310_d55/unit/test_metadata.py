"""
Removing rows from the metadata table built by
:class:`~pypeit.pypeitsetup.PypeItSetup`.
"""
import numpy as np

from pypeit.pypeitsetup import PypeItSetup


def _run_setup(files):
    ps = PypeItSetup(files, spectrograph_name='shane_kast_blue')
    ps.run()
    return ps


def test_rm_rows(dataset):
    files = dataset.find_all('b*', directory=dataset.raw_dir)
    ps = _run_setup(files)
    assert len(ps.fitstbl) == 25, 'Missing files'

    # Find the biases and remove them
    is_bias = ps.fitstbl.find_frames('bias', index=True)
    assert len(is_bias) == 10, 'Should find 10 bias frames'
    ps.fitstbl.remove_rows(is_bias)
    assert len(ps.fitstbl) == 15, 'Should have removed 10 frames'
    assert not any(ps.fitstbl.find_frames('bias')), 'Should not find any bias frames'

    # TODO: Leaving this inconsistency for now.  BEWARE!!
    assert len(ps.file_list) == 25, (
        'Direct manipulation of fitstbl means PypeItSetup is not self-consistent'
    )

    # Remove the standard, but don't regroup
    ps = _run_setup(files)
    is_std = ps.fitstbl.find_frames('standard', index=True)
    assert is_std.size == 1, 'Should find one standard frame'
    is_sci = ps.fitstbl.find_frames('science', index=True)
    assert is_sci.size == 2, 'Should find two science frames'
    assert np.array_equal(ps.fitstbl['comb_id'][is_std].data, [1]), 'Combination groups changed'
    assert np.array_equal(ps.fitstbl['comb_id'][is_sci].data, [2,3]), (
        'Combination groups changed'
    )
    ps.fitstbl.remove_rows(is_std)
    assert len(ps.fitstbl) == 24, 'Should have removed one standard'
    is_sci = ps.fitstbl.find_frames('science', index=True)
    assert np.array_equal(ps.fitstbl['comb_id'][is_sci].data, [2,3]), (
        'Combination groups changed'
    )

    # Remove the standard and regroup
    ps = _run_setup(files)
    is_std = ps.fitstbl.find_frames('standard', index=True)
    ps.fitstbl.remove_rows(is_std, regroup=True)
    is_sci = ps.fitstbl.find_frames('science', index=True)
    assert np.array_equal(ps.fitstbl['comb_id'][is_sci].data, [1,2]), (
        'Combination group numbers not updated'
    )

    # Use the PypeItSetup wrapper
    ps = _run_setup(files)
    is_std = ps.fitstbl.find_frames('standard', index=True)
    ps.remove_table_rows(is_std, regroup=True)
    assert len(ps.fitstbl) == 24, 'Should have removed one standard'
    assert len(ps.fitstbl) == len(ps.file_list), 'Length of file list should match metadata table'
    # TODO: Need tests that test propagation of removed rows to frametype and usrdata
