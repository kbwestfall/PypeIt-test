"""
The spectrograph's correction of conflicting frame types (``vet_assigned_ftypes``) on
the dataset's frames, which include a standard (GD71), science frames and slitless
pixel flats.
"""
import numpy as np

from pypeit.pypeitsetup import PypeItSetup


def _flagged(fitstbl, rows, flag):
    """
    Return whether the frame type ``flag`` is set for each of the rows.
    """
    return fitstbl.type_bitmask.flagged(fitstbl['framebit'][rows], flag=flag)


def _turn_on(fitstbl, rows, flag):
    fitstbl['framebit'][rows] = fitstbl.type_bitmask.turn_on(fitstbl['framebit'][rows], flag=flag)


def test_vet_assigned_ftypes(dataset):
    ps = PypeItSetup.from_file_root(str(dataset.raw_dir), 'keck_lris_blue')
    ps.run(setup_only=True)
    fitstbl = ps.fitstbl
    vet = ps.spectrograph.vet_assigned_ftypes

    # 1. A frame typed both standard and science keeps only the standard type
    std = np.where(fitstbl['target'] == 'GD71')[0]
    assert _flagged(fitstbl, std, 'standard') and not _flagged(fitstbl, std, 'science'), (
        'GD71 should be typed as a standard, not as science'
    )
    _turn_on(fitstbl, std, 'science')
    assert _flagged(fitstbl, std, 'standard') and _flagged(fitstbl, std, 'science'), (
        'The science type should have been added to GD71'
    )
    vet(fitstbl['framebit'], fitstbl)
    assert _flagged(fitstbl, std, 'standard') and not _flagged(fitstbl, std, 'science'), (
        'After the correction, GD71 should again be only a standard'
    )

    # 2. The reverse, for a science frame
    sci = np.where(fitstbl['target'] == 'DLA_J1054_off')[0]
    assert _flagged(fitstbl, sci, 'science') and not _flagged(fitstbl, sci, 'standard'), (
        'DLA_J1054_off should be typed as science, not as a standard'
    )
    _turn_on(fitstbl, sci, 'standard')
    assert _flagged(fitstbl, sci, 'science') and _flagged(fitstbl, sci, 'standard'), (
        'The standard type should have been added to DLA_J1054_off'
    )
    vet(fitstbl['framebit'], fitstbl)
    assert _flagged(fitstbl, sci, 'science') and not _flagged(fitstbl, sci, 'standard'), (
        'After the correction, DLA_J1054_off should again be only science'
    )

    # 3. With slitless pixel flats, the pixel-flat type is removed from other flats
    assert np.any(fitstbl.find_frames('slitless_pixflat')), (
        'The dataset should have slitless pixel flats'
    )
    ill = np.where(fitstbl.find_frames('illumflat'))[0]
    _turn_on(fitstbl, ill, 'pixelflat')
    assert np.all(_flagged(fitstbl, ill, 'pixelflat')), (
        'The pixel-flat type should have been added to the illumination flats'
    )
    vet(fitstbl['framebit'], fitstbl)
    assert not np.all(_flagged(fitstbl, ill, 'pixelflat')), (
        'After the correction, the illumination flats should not all be pixel flats'
    )

    # 4. Without coordinates, a frame typed standard and science is taken as science
    std = np.where(fitstbl.find_frames('standard'))[0]
    assert np.all(fitstbl['ra'][std] != None) and np.all(fitstbl['dec'][std] != None), (
        'The standards should have coordinates'
    )
    _turn_on(fitstbl, std, 'science')
    fitstbl['ra'][std] = None
    fitstbl['dec'][std] = None
    vet(fitstbl['framebit'], fitstbl)
    assert np.all(_flagged(fitstbl, std, 'science')), (
        'A standard without coordinates should be taken as science'
    )

    # 5. As 4, without coordinate columns at all
    _turn_on(fitstbl, std, 'standard')
    fitstbl.table.remove_columns(['ra', 'dec'])
    vet(fitstbl['framebit'], fitstbl)
    assert np.all(_flagged(fitstbl, std, 'science')), (
        'Without coordinate columns, a frame typed standard should be taken as science'
    )
