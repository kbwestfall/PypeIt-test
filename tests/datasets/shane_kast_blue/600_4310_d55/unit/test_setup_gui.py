"""
The setup GUI's models, on the dataset's raw data.
"""
from collections import namedtuple
import shutil

import numpy as np
import pytest
from qtpy.QtCore import Qt

from pypeit.gui.setup_gui import model
from pypeit.inputfiles import PypeItFile
from pypeit.metadata import PypeItMetaData
from pypeit.spectrographs.util import load_spectrograph

MockSetup = namedtuple('MockSetup', ['par', 'user_cfg', 'fitstbl', 'spectrograph'])


@pytest.fixture(scope='session')
def qapp_args():
    """
    Override pytest-qt's QApplication arguments, to run without a display.
    """
    return ['pytest', '-platform', 'offscreen']


def _metadata(dataset):
    """
    Return the metadata of every raw frame of the dataset.
    """
    files = [f.absolute() for f in dataset.find_all('*.fits.gz', directory=dataset.raw_dir)]
    spec = load_spectrograph('shane_kast_blue')
    return PypeItMetaData(spec, spec.default_pypeit_par(), files)


def _mock_setup(metadata):
    """
    Return a stand-in for :class:`~pypeit.pypeitsetup.PypeItSetup` with a user
    configuration that has nested sections.
    """
    user_cfg = [
        '[rdx]', 'spectrograph = shane_kast_blue', '[reduce]', '[[findobj]]', 'snr_thresh = 5.0',
        '[calibrations]', 'bpm_usebias = True', '[[biasframe]]', 'frametype = bias',
        '[[[process]]]', 'combine = median'
    ]
    return MockSetup(metadata.par, user_cfg, metadata, metadata.spectrograph)


def _saved_b(name, state):
    """
    Check a ``stateChanged`` signal: file B is now unchanged.
    """
    return name == 'B' and state == model.ModelState.UNCHANGED


def test_metadata_model(dataset, qtbot, qtmodeltester):
    metadata = _metadata(dataset)
    metadata_model = model.PypeItMetadataModel(metadata=None)

    # Sort by dec so we get a consistent order
    dec_column = metadata.set_pypeit_cols(write_bkg_pairs=True).index('dec')
    metadata.sort('dec')

    with qtbot.waitSignals(
        [metadata_model.modelAboutToBeReset, metadata_model.modelReset], raising=True,
        order='strict', timeout=5000
    ):
        metadata_model.setMetadata(metadata)

    # Qt's tester covers the basics of what Qt expects a table model to do
    qtmodeltester.check(metadata_model)

    # Floating point rounding
    indx = metadata_model.createIndex(0, dec_column)
    assert metadata_model.data(indx, Qt.DisplayRole) == '24.996', 'dec should be rounded'

    # Column names and sort order
    assert metadata_model.headerData(
        dec_column, Qt.Orientation.Horizontal, Qt.DisplayRole
    ) == 'dec', 'Wrong column name'
    assert metadata_model.headerData(
        dec_column, Qt.Orientation.Vertical, Qt.DecorationRole
    ) is None, 'There should be no row decoration'

    # Removing metadata rows
    removed = ['b22.fits.gz', 'b23.fits.gz', 'b24.fits.gz']
    rows_to_remove = np.where(np.isin(metadata_model.metadata['filename'], removed))[0]
    orig_count = metadata_model.rowCount()
    with qtbot.waitSignals(
        [metadata_model.rowsAboutToBeRemoved, metadata_model.rowsRemoved] * len(rows_to_remove),
        raising=True, order='strict', timeout=5000
    ):
        metadata_model.removeMetadataRows(rows_to_remove)
    assert orig_count - len(rows_to_remove) == metadata_model.rowCount(), (
        'The rows should be removed'
    )
    assert not np.any(np.isin(metadata_model.metadata['filename'], removed)), (
        'The removed files should be gone from the metadata'
    )


def test_commenting_out_files(dataset, qtbot):
    metadata = _metadata(dataset)
    metadata.get_frame_types()  # Needed so the metadata can be saved later
    metadata_model = model.PypeItMetadataModel(metadata=metadata)

    # Comment out 3 known files, and check that the signal is sent
    files_to_comment = ['b22.fits.gz', 'b23.fits.gz', 'b24.fits.gz']
    rows_to_comment = [np.where(metadata['filename'] == f)[0][0] for f in files_to_comment]
    with qtbot.waitSignal(metadata_model.dataChanged, raising=True, timeout=1000):
        metadata_model.commentMetadataRows(rows_to_comment)

    filename_col = metadata_model.colnames.index('filename')
    for row, file in zip(rows_to_comment, files_to_comment):
        assert metadata_model.metadata[row]['filename'] == '# ' + file, (
            f'{file} should be commented out'
        )
        indx = metadata_model.createIndex(row, filename_col)
        assert metadata_model.data(indx, Qt.DisplayRole) == file, (
            'The comment character should not appear in the GUI'
        )
        assert metadata_model.isCommentedOut(indx) is True, (
            f'The model should report {file} as commented out'
        )

    # Commenting out again doesn't add a second comment character
    metadata_model.commentMetadataRows(rows_to_comment)
    for row in rows_to_comment:
        assert metadata_model.metadata[row]['filename'].count('#') == 1, (
            'A file should not be commented out twice'
        )

    # Save and reopen the file, to check that the comments are saved
    mock_setup = _mock_setup(metadata)
    params_model = model.PypeItParamsProxy(mock_setup.par, mock_setup.user_cfg)
    config_dict = {'A': {'dispname': '600/4310', 'dichroic': 'd55'}}
    file_model = model.PypeItFileModel(
        metadata_model=metadata_model, name_stem='A', config_dict=config_dict,
        state=model.ModelState.CHANGED, params_model=params_model
    )
    file_model.save_location = str(dataset.scratch)
    file_model.save()
    assert file_model.state == model.ModelState.UNCHANGED, 'A saved file should be unchanged'
    pypeit_file_path = dataset.scratch / 'shane_kast_blue_A.pypeit'
    assert pypeit_file_path.exists(), 'The .pypeit file should be saved'

    gui_model = model.PypeItSetupGUIModel()
    with qtbot.waitSignals(
        [gui_model.filesAdded, gui_model.stateChanged], order='strict', raising=True,
        timeout=5000
    ):
        gui_model.open_pypeit_file(pypeit_file_path)
    opened_metadata_model = gui_model.pypeit_files['A'].metadata_model

    # The files are still commented out; don't assume the same order
    commented_files = ['# ' + f for f in files_to_comment]
    # Concatenate, because np.where returns an empty result for a file that isn't there
    commented_rows = np.concatenate([
        np.where(opened_metadata_model.metadata['filename'] == f)[0] for f in commented_files
    ])
    assert len(commented_rows) == len(commented_files), (
        'The reopened file should have the commented-out files'
    )

    # Uncomment them
    with qtbot.waitSignal(opened_metadata_model.dataChanged, raising=True, timeout=1000):
        opened_metadata_model.uncommentMetadataRows(commented_rows)
    for row, file in zip(commented_rows, files_to_comment):
        assert opened_metadata_model.metadata[row]['filename'] == file, (
            f'{file} should be uncommented'
        )
        indx = metadata_model.createIndex(row, filename_col)
        assert opened_metadata_model.isCommentedOut(indx) is False, (
            f'The model should report {file} as uncommented'
        )


def test_pypeit_file_model(dataset, qtbot):
    metadata = _metadata(dataset)
    # Set "setup" to B for every file except b1.fits.gz
    metadata.get_frame_types()
    metadata.table['setup'] = 'A'
    metadata.table['setup'][metadata.table['decker'] == '2.0 arcsec'] = 'B'
    metadata_model = model.PypeItMetadataModel(metadata=metadata)
    mock_setup = _mock_setup(metadata)
    params_model = model.PypeItParamsProxy(mock_setup.par, mock_setup.user_cfg)
    config_dict = {'B': {'dispname': '600/4310', 'dichroic': 'd55'}}
    file_model = model.PypeItFileModel(
        metadata_model=metadata_model, name_stem='B', config_dict=config_dict,
        state=model.ModelState.CHANGED, params_model=params_model
    )
    file_model.save_location = str(dataset.scratch)
    with qtbot.waitSignal(
        file_model.stateChanged, raising=True, check_params_cb=_saved_b, timeout=5000
    ):
        file_model.save()
    assert file_model.state == model.ModelState.UNCHANGED, 'A saved file should be unchanged'

    # The saved file can be opened, and has one setup A and one setup B file.  This would
    # probably be invalid, but the GUI trusts the user to know what they're doing.
    filenames = PypeItFile.from_file(str(dataset.scratch / 'shane_kast_blue_B.pypeit')).filenames
    raw_dir = dataset.raw_dir.absolute()
    assert str(raw_dir / 'b11.fits.gz') in filenames, 'b11 (setup B) should be saved'
    assert str(raw_dir / 'b1.fits.gz') in filenames, 'b1 (setup A) should be saved'

    # TODO
    # test removed files not being saved
    # test comments in configuration section being saved


def test_pypeit_obslog_model(dataset, qtbot):
    obslog_model = model.PypeItObsLogModel()
    assert obslog_model.state == model.ModelState.NEW, 'A new model'

    # Copy only the files to run on
    tmp_path = dataset.scratch
    shutil.copy2(dataset.raw_file('b1.fits.gz'), tmp_path)
    shutil.copy2(dataset.raw_file('b27.fits.gz'), tmp_path)

    # Set the spectrograph, scan the raw data directories, then set the metadata, as when
    # running setup
    with qtbot.waitSignal(obslog_model.spectrograph_changed, raising=True, timeout=5000):
        obslog_model.set_spectrograph('shane_kast_blue')
    assert obslog_model.spec_name == 'shane_kast_blue', 'Wrong spectrograph name'
    assert obslog_model.spectrograph.name == 'shane_kast_blue', 'Wrong spectrograph'
    with qtbot.waitSignals(
        [(obslog_model.paths_model.rowsInserted, 'add_row'),
         (obslog_model.paths_model.dataChanged, 'data_changed')],
        raising=True, order='strict', timeout=5000
    ):
        obslog_model.add_raw_data_directory(str(tmp_path))
    raw_data_dirs = obslog_model.raw_data_directories
    assert len(raw_data_dirs) == 1, 'One raw data directory'
    assert raw_data_dirs[0] == str(tmp_path), 'Wrong raw data directory'

    raw_data_files = obslog_model.scan_raw_data_directories()
    assert len(raw_data_files) == 2, 'The scan should find the two copied files'
    assert str(tmp_path / 'b1.fits.gz') in raw_data_files, 'The scan should find b1'
    assert str(tmp_path / 'b27.fits.gz') in raw_data_files, 'The scan should find b27'

    # Reset, and use a path with a pattern
    with qtbot.waitSignals(
        [(obslog_model.paths_model.modelReset, 'paths_reset'),
         (obslog_model.spectrograph_changed, 'spec_changed')],
        raising=True, timeout=5000
    ):
        obslog_model.reset()
    assert obslog_model.state == model.ModelState.NEW, 'The reset model should be new'
    assert len(obslog_model.raw_data_directories) == 0, 'The reset model has no directories'
    assert obslog_model.spec_name is None, 'The reset model has no spectrograph name'
    assert obslog_model.spectrograph is None, 'The reset model has no spectrograph'

    obslog_model.set_spectrograph('shane_kast_blue')
    obslog_model.add_raw_data_directory(str(tmp_path / 'b1*'))
    raw_data_dirs = obslog_model.raw_data_directories
    assert len(raw_data_dirs) == 1, 'One raw data directory, with a pattern'
    assert raw_data_dirs[0] == str(tmp_path / 'b1*'), 'Wrong raw data pattern'
    raw_data_files = obslog_model.scan_raw_data_directories()
    assert len(raw_data_files) == 1, 'The pattern should select one file'
    assert str(tmp_path / 'b1.fits.gz') in raw_data_files, 'The pattern should select b1'

    # Set the metadata
    metadata = _metadata(dataset)
    with qtbot.waitSignals(
        [(obslog_model.paths_model.modelReset, 'paths_reset'),
         (obslog_model.spectrograph_changed, 'spec_changed')],
        raising=True, timeout=5000
    ):
        obslog_model.setMetadata(metadata)
    raw_data_dirs = obslog_model.raw_data_directories
    assert len(raw_data_dirs) == 1, 'The metadata has one raw data directory'
    assert raw_data_dirs[0] == str(dataset.raw_dir.absolute()), (
        'The raw data directory should come from the metadata'
    )
    assert obslog_model.spec_name == 'shane_kast_blue', 'Wrong spectrograph name'
    assert obslog_model.spectrograph.name == 'shane_kast_blue', 'Wrong spectrograph'
    assert obslog_model.state == model.ModelState.UNCHANGED, (
        'A model set from metadata should be unchanged'
    )
