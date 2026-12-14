"""
The setup GUI, run offscreen on the dataset's raw data: running ``pypeit_setup``,
failing and canceling it, adding a second raw-data directory, saving and opening PypeIt
files, and clearing the GUI.
"""
import re

import numpy as np
import pytest
from qtpy.QtCore import QDeadlineTimer
from qtpy.QtCore import QSettings
from qtpy.QtCore import Qt

from pypeit.gui.setup_gui import controller
from pypeit.gui.setup_gui import dialog_helpers
from pypeit.gui.setup_gui import model
from pypeit.gui.setup_gui import view

OTHER = 'keck_mosfire/Y_long'


@pytest.fixture(scope='session')
def qapp_args():
    """
    Override pytest-qt's QApplication arguments, to run without a display.
    """
    return ['pytest', '-platform', 'offscreen']


class MockFileDialog:
    """
    Stand-in for the GUI's file dialogs that returns :attr:`mock_response` and counts
    how often it is shown.
    """
    mock_response = view.DialogResponses.CANCEL
    selected_path = None
    call_count = 0

    def __init__(self, *args, **kwargs):
        pass

    def show(self):
        self.__class__.call_count += 1
        return self.mock_response

    @classmethod
    def create_save_location_dialog(cls, *args, **kwargs):
        return MockFileDialog()

    @classmethod
    def create_open_file_dialog(cls, *args, **kwargs):
        return MockFileDialog()


def _mock_dialog(m, response, path):
    """
    Replace the controller's file dialog with :class:`MockFileDialog`, set to return
    ``response`` for ``path``.
    """
    m.setattr(controller, 'FileDialog', MockFileDialog)
    MockFileDialog.call_count = 0
    MockFileDialog.mock_response = response
    MockFileDialog.selected_path = str(path)


def _start_gui(scratch, monkeypatch, qapp, qtbot, verbosity=2):
    """
    Start the GUI offscreen, with its log and settings in the scratch directory and its
    error dialog suppressed.
    """
    monkeypatch.chdir(scratch)
    # Save the history to a local ini file, not the user's home directory or registry
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(
        QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(scratch / 'config_user.ini')
    )
    QSettings.setPath(
        QSettings.Format.IniFormat, QSettings.Scope.SystemScope,
        str(scratch / 'config_system.ini')
    )
    c = controller.SetupGUIController(qapp, verbosity=verbosity)
    # The controller imports display_error, so it must be replaced there; its modal
    # dialog would block the test
    monkeypatch.setattr(controller, 'display_error', lambda parent, message: None)
    # qtbot closes the window
    qtbot.addWidget(c.main_window)
    c.main_window.show()
    return c, c.main_window


def _select_spectrograph(c, qtbot, name):
    obs_log_tab = c.main_window._obs_log_tab
    with qtbot.waitSignal(c.model.obslog_model.spectrograph_changed, timeout=1000):
        qtbot.keyClicks(obs_log_tab.spectrograph, name)
        qtbot.keyClick(obs_log_tab.spectrograph, Qt.Key.Key_Enter)


def _add_raw_path(c, qtbot, path):
    paths_model = c.model.obslog_model.paths_model
    editor = c.main_window._obs_log_tab.paths_editor._path
    with qtbot.waitSignals(
        [(paths_model.rowsInserted, 'path inserted'), (paths_model.dataChanged, 'path data set')],
        order='strict', raising=True, timeout=1000
    ):
        editor.setCurrentText(str(path))
        qtbot.keyClick(editor, Qt.Key_Enter)


def _run_setup(c, qtbot):
    with qtbot.waitSignal(c.model.stateChanged, raising=True, timeout=10000):
        c.main_window.setupAction.trigger()
    assert c.operation_thread.wait(QDeadlineTimer(1000)) is True, (
        'The setup thread should finish'
    )


def _setup_mosfire(c, qtbot, path):
    """
    Select keck_mosfire, add a raw-data directory and run the setup.
    """
    _select_spectrograph(c, qtbot, 'keck_mosfire')
    _add_raw_path(c, qtbot, path)
    _run_setup(c, qtbot)


def _check_actions(main_window, enabled):
    """
    Check which of the main window's actions are enabled.
    """
    for name, expected in enabled.items():
        state = getattr(main_window, name).isEnabled()
        assert state == expected, f'{name} should be {"en" if expected else "dis"}abled'


def _check_tab(tab_widget, index, name, nrows, changed=True):
    tab = tab_widget.widget(index)
    assert tab.name == name, f'Tab {index} should be {name}, not {tab.name}'
    label = f'*{name}' if changed else name
    assert tab_widget.tabText(index) == label, f'Tab {index} should be labeled {label}'
    state = model.ModelState.CHANGED if changed else model.ModelState.UNCHANGED
    assert tab.state == state, f'Tab {name} should be {state}'
    rows = tab.file_metadata_table.model().rowCount()
    assert rows == nrows, f'Tab {name} should list {nrows} files, not {rows}'
    return tab


def test_run_setup(dataset, qapp, qtbot, monkeypatch):
    c, main_window = _start_gui(dataset.scratch, monkeypatch, qapp, qtbot)
    obs_log_tab = main_window._obs_log_tab

    # The initial state
    assert obs_log_tab.spectrograph.currentIndex() == -1, 'No spectrograph should be selected'
    assert obs_log_tab.spectrograph.isEnabled(), 'The spectrograph should be selectable'
    assert obs_log_tab._paths_viewer.model().rowCount() == 0, 'There should be no raw path'
    assert obs_log_tab.paths_editor.history().rowCount() == 0, 'There should be no history'
    assert not obs_log_tab.paths_editor.isEnabled(), (
        'The paths editor should wait for a spectrograph'
    )
    _check_actions(main_window, {
        'openAction': True, 'viewLogAction': True, 'clearAction': False, 'setupAction': False,
        'saveTabAction': False, 'saveAllAction': False
    })
    assert obs_log_tab.state == model.ModelState.UNCHANGED, 'The obslog should be unchanged'
    assert main_window._current_tab is obs_log_tab, 'The obslog tab should be current'
    assert main_window.tab_widget.currentWidget().name == 'ObsLog', 'The obslog tab is shown'
    assert obs_log_tab.closeable is False, 'The obslog tab should not be closeable'
    assert c.model.state == model.ModelState.NEW, 'The model should be new'

    _select_spectrograph(c, qtbot, 'keck_mosfire')
    assert c.model.obslog_model.spectrograph.name == 'keck_mosfire', (
        'keck_mosfire should be selected'
    )
    assert obs_log_tab._paths_viewer.model().rowCount() == 0, 'There should be no raw path'
    assert obs_log_tab.paths_editor.history().rowCount() == 0, 'There should be no history'
    assert obs_log_tab.paths_editor.isEnabled(), 'The paths editor should now be enabled'

    j_multi = dataset.raw_dir.absolute()
    _add_raw_path(c, qtbot, j_multi)
    assert obs_log_tab._paths_viewer.model().stringList() == [str(j_multi)], (
        'The raw path should be listed'
    )
    assert obs_log_tab.paths_editor.isEnabled(), 'The paths editor should stay enabled'
    assert obs_log_tab.spectrograph.isEnabled(), 'The spectrograph should still be selectable'
    _check_actions(main_window, {
        'openAction': True, 'clearAction': False, 'setupAction': True, 'saveTabAction': False,
        'saveAllAction': False
    })
    assert c.model.state == model.ModelState.NEW, 'The model should still be new'
    assert obs_log_tab.state == model.ModelState.UNCHANGED, 'The obslog should be unchanged'
    assert main_window._current_tab is obs_log_tab, 'The obslog tab should be current'
    assert main_window.tab_widget.currentWidget().name == 'ObsLog', 'The obslog tab is shown'

    _run_setup(c, qtbot)
    _check_actions(
        main_window, {'saveAllAction': True, 'saveTabAction': False, 'clearAction': True}
    )
    assert c.model.state == model.ModelState.CHANGED, 'The model should be changed'
    assert obs_log_tab.state == model.ModelState.UNCHANGED, 'The obslog should be unchanged'
    assert main_window._current_tab is obs_log_tab, 'The obslog tab should be current'
    assert main_window.tab_widget.currentWidget().name == 'ObsLog', 'The obslog tab is shown'
    assert not obs_log_tab.spectrograph.isEnabled(), (
        'The spectrograph should be fixed after the setup'
    )
    tab_a = _check_tab(main_window.tab_widget, 1, 'A', 69)
    assert tab_a.closeable is True, 'Tab A should be closeable'
    tab_b = _check_tab(main_window.tab_widget, 2, 'B', 4)
    assert tab_b.closeable is True, 'Tab B should be closeable'

    # The history
    assert obs_log_tab.paths_editor.history().stringList() == [str(j_multi)], (
        'The raw path should be in the editor history'
    )
    settings = QSettings()
    settings.beginGroup('RawDataDirectory')
    assert settings.value('History') == [str(j_multi)], (
        'The raw path should be in the saved history'
    )


def test_run_setup_failure(dataset, qapp, qtbot, monkeypatch):
    """
    A setup with the wrong spectrograph comments out every file.
    """
    c, main_window = _start_gui(dataset.scratch, monkeypatch, qapp, qtbot)
    _select_spectrograph(c, qtbot, 'shane_kast_blue')
    _add_raw_path(c, qtbot, dataset.raw_dir.absolute())
    _run_setup(c, qtbot)
    filenames = c.model.obslog_model.metadata_model.metadata['filename']
    assert np.all([f.startswith('#') for f in filenames]), (
        'Every file should be commented out'
    )


def test_run_setup_cancel(dataset, qapp, qtbot, monkeypatch):
    c, main_window = _start_gui(dataset.scratch, monkeypatch, qapp, qtbot)
    _select_spectrograph(c, qtbot, 'keck_mosfire')
    _add_raw_path(c, qtbot, dataset.raw_dir.absolute())

    def verify_canceled_setup(canceled, exc_info):
        return canceled is True and (exc_info is None or all(v is None for v in exc_info))

    def raise_cancel_exception(*args):
        raise controller.OpCanceledError()

    with qtbot.waitSignal(
        c.operation_thread.completed, check_params_cb=verify_canceled_setup, raising=True,
        timeout=10000
    ):
        # Cancel through the GUI's log watcher
        c.model.log_buffer.watch(
            'test_cancel', re.compile('Adding metadata for .*$'), raise_cancel_exception
        )
        main_window.setupAction.trigger()
    assert c.operation_thread.wait(QDeadlineTimer(1000)) is True, (
        'The setup thread should finish'
    )
    assert c.model.state == model.ModelState.NEW, 'A canceled setup should leave the model new'
    c.model.log_buffer.unwatch('test_cancel')


@pytest.mark.requires_datasets(OTHER)
def test_multi_paths(dataset, qapp, qtbot, monkeypatch):
    """
    Adding the raw-data directory of another setup, ``Y_long``, and running the setup
    again.
    """
    c, main_window = _start_gui(dataset.scratch, monkeypatch, qapp, qtbot)
    obs_log_tab = main_window._obs_log_tab
    y_long = str(dataset.dependency(OTHER).raw_dir.absolute())
    j_multi = str(dataset.raw_dir.absolute())
    _setup_mosfire(c, qtbot, y_long)

    _add_raw_path(c, qtbot, j_multi)
    paths = obs_log_tab._paths_viewer.model().stringList()
    assert sorted(paths) == sorted([j_multi, y_long]), 'Both raw paths should be listed'
    assert obs_log_tab.paths_editor.isEnabled(), 'The paths editor should stay enabled'
    assert not obs_log_tab.spectrograph.isEnabled(), 'The spectrograph should stay fixed'
    _check_actions(main_window, {
        'openAction': True, 'clearAction': True, 'setupAction': True, 'saveTabAction': False,
        'saveAllAction': True
    })
    assert c.model.state == model.ModelState.CHANGED, 'The model should be changed'

    # Running the setup again asks to discard the changes; accept
    with monkeypatch.context() as m:
        m.setattr(controller, 'prompt_to_save', lambda x: dialog_helpers.DialogResponses.ACCEPT)
        _run_setup(c, qtbot)

    _check_actions(
        main_window, {'saveAllAction': True, 'saveTabAction': False, 'clearAction': True}
    )
    assert c.model.state == model.ModelState.CHANGED, 'The model should be changed'
    assert main_window.tab_widget.currentWidget().state == model.ModelState.UNCHANGED, (
        'The current tab should be unchanged'
    )
    assert main_window.tab_widget.currentWidget() is obs_log_tab, 'The obslog tab is shown'
    assert not obs_log_tab.spectrograph.isEnabled(), 'The spectrograph should stay fixed'
    for index, name, nrows in [(1, 'A', 69), (2, 'B', 4), (3, 'C', 16)]:
        _check_tab(main_window.tab_widget, index, name, nrows)

    settings = QSettings()
    settings.beginGroup('RawDataDirectory')
    history = settings.value('History')
    assert sorted(history) == sorted([j_multi, y_long]), (
        'Both raw paths should be in the saved history'
    )


def test_save_and_open(dataset, qapp, qtbot, monkeypatch):
    c, main_window = _start_gui(dataset.scratch, monkeypatch, qapp, qtbot)
    _setup_mosfire(c, qtbot, dataset.raw_dir.absolute())
    tab_widget = main_window.tab_widget

    with qtbot.waitSignal(tab_widget.currentChanged, raising=True, timeout=1000):
        tab_widget.setCurrentIndex(2)
    tab_b = tab_widget.currentWidget()
    assert tab_widget.tabText(2) == '*B', 'Tab B should be marked as changed'
    assert tab_b.model.filename == 'keck_mosfire_B.pypeit', (
        'Before a location is set, the file name should have no directory'
    )
    assert main_window.saveTabAction.isEnabled(), 'Tab B should be savable'

    # Save tab B
    with monkeypatch.context() as m:
        _mock_dialog(m, dialog_helpers.DialogResponses.ACCEPT, dataset.scratch)
        with qtbot.waitSignal(tab_b.model.stateChanged, raising=True, timeout=10000):
            main_window.saveTabAction.trigger()
    assert MockFileDialog.call_count == 1, 'The save dialog should be shown once'
    assert tab_b.state == model.ModelState.UNCHANGED, 'Tab B should be saved'
    assert tab_widget.tabText(2) == 'B', 'Tab B should no longer be marked as changed'
    tab_a = tab_widget.widget(1)
    assert tab_a.state == model.ModelState.CHANGED, 'Tab A should still be changed'
    assert main_window.model.state == model.ModelState.CHANGED, 'The model should be changed'
    _check_actions(main_window, {'saveTabAction': False, 'saveAllAction': True})
    tab_b_file = dataset.scratch / 'keck_mosfire_B.pypeit'
    assert tab_b_file.is_file(), 'The PypeIt file of tab B should be written'
    assert tab_b.model.filename == str(tab_b_file), 'Tab B should report its file'

    # Open the file, discarding tab A
    with monkeypatch.context() as m:
        m.setattr(controller, 'prompt_to_save', lambda x: view.DialogResponses.ACCEPT)
        _mock_dialog(m, view.DialogResponses.ACCEPT, tab_b_file)
        with qtbot.waitSignal(c.model.stateChanged, raising=True, timeout=10000):
            main_window.openAction.trigger()
        assert c.operation_thread.wait(QDeadlineTimer(1000)) is True, (
            'The open thread should finish'
        )
    assert MockFileDialog.call_count == 1, 'The open dialog should be shown once'
    _check_actions(main_window, {
        'openAction': True, 'clearAction': True, 'setupAction': True, 'saveTabAction': False,
        'saveAllAction': False
    })
    assert main_window.model.state == model.ModelState.UNCHANGED, 'The model is unchanged'
    # The obslog tab, the opened file's tab, and the "new tab" tab
    assert tab_widget.count() == 3, f'There should be 3 tabs, not {tab_widget.count()}'
    assert tab_widget.currentIndex() == 0, 'The obslog tab should be current'
    assert tab_widget.widget(0).name == 'ObsLog', 'The first tab should be the obslog'
    _check_tab(tab_widget, 1, 'B', 4, changed=False)


def test_save_all(dataset, qapp, qtbot, monkeypatch):
    c, main_window = _start_gui(dataset.scratch, monkeypatch, qapp, qtbot)
    _setup_mosfire(c, qtbot, dataset.raw_dir.absolute())
    tab_widget = main_window.tab_widget
    assert main_window.saveAllAction.isEnabled(), 'Save All should be enabled'

    with qtbot.waitSignal(tab_widget.currentChanged, raising=True, timeout=1000):
        tab_widget.setCurrentIndex(2)
    tab_b = tab_widget.currentWidget()
    assert tab_b.name == 'B' and tab_widget.tabText(2) == '*B', 'Tab B should be changed'
    _check_actions(main_window, {'saveTabAction': True, 'saveAllAction': True})

    # Save all, choosing the location for each tab
    with monkeypatch.context() as m:
        _mock_dialog(m, dialog_helpers.DialogResponses.ACCEPT, dataset.scratch)
        with qtbot.waitSignal(tab_b.model.stateChanged, raising=True, timeout=10000):
            main_window.saveAllAction.trigger()
    assert MockFileDialog.call_count == 2, 'The save dialog should be shown for each tab'
    tab_a = tab_widget.widget(1)
    for tab in [tab_a, tab_b]:
        assert tab.state == model.ModelState.UNCHANGED, f'Tab {tab.name} should be saved'
    assert c.model.state == model.ModelState.UNCHANGED, 'The model should be unchanged'
    _check_actions(main_window, {'saveTabAction': False, 'saveAllAction': False})
    tab_a_file = dataset.scratch / 'keck_mosfire_A.pypeit'
    tab_b_file = dataset.scratch / 'keck_mosfire_B.pypeit'
    assert tab_a_file.is_file() and tab_b_file.is_file(), 'Both files should be written'

    def raise_on_prompt():
        raise RuntimeError('The GUI should not ask to save')

    # Running the setup again doesn't ask to save, because everything is saved
    with monkeypatch.context() as m:
        m.setattr(controller, 'prompt_to_save', raise_on_prompt)
        with qtbot.waitSignal(c.model.stateChanged, raising=True, timeout=10000):
            main_window.setupAction.trigger()
    tab_a_file.unlink()
    tab_b_file.unlink()

    # Save all, with ACCEPT_FOR_ALL: one dialog
    tab_a = tab_widget.widget(1)
    tab_b = tab_widget.widget(2)
    with monkeypatch.context() as m:
        _mock_dialog(m, view.DialogResponses.ACCEPT_FOR_ALL, dataset.scratch)
        with qtbot.waitSignal(tab_b.model.stateChanged, raising=True, timeout=10000):
            main_window.saveAllAction.trigger()
    assert MockFileDialog.call_count == 1, (
        'With ACCEPT_FOR_ALL, the save dialog should be shown only once'
    )
    for tab in [tab_a, tab_b]:
        assert tab.state == model.ModelState.UNCHANGED, f'Tab {tab.name} should be saved'
    assert c.model.state == model.ModelState.UNCHANGED, 'The model should be unchanged'
    _check_actions(main_window, {'saveTabAction': False, 'saveAllAction': False})
    assert tab_a_file.is_file() and tab_b_file.is_file(), 'Both files should be written'

    with monkeypatch.context() as m:
        m.setattr(controller, 'prompt_to_save', raise_on_prompt)
        with qtbot.waitSignal(c.model.stateChanged, raising=True, timeout=10000):
            main_window.setupAction.trigger()
        assert c.operation_thread.wait(QDeadlineTimer(1000)) is True, (
            'The setup thread should finish'
        )
    tab_a_file.unlink()
    tab_b_file.unlink()

    # Save all, with a location for tab A only and CANCEL: only tab A is saved, and the
    # dialog is shown only for tab B
    tab_a = tab_widget.widget(1)
    tab_a.model.save_location = str(dataset.scratch)
    with monkeypatch.context() as m:
        _mock_dialog(m, view.DialogResponses.CANCEL, dataset.scratch)
        main_window.saveAllAction.trigger()
        qtbot.waitUntil(lambda: MockFileDialog.call_count > 0, timeout=10000)
    assert MockFileDialog.call_count == 1, 'The save dialog should be shown only for tab B'
    tab_b = tab_widget.widget(2)
    assert tab_a.state == model.ModelState.UNCHANGED, 'Tab A should be saved'
    assert tab_b.state == model.ModelState.CHANGED, 'Tab B should not be saved'
    assert c.model.state == model.ModelState.CHANGED, 'The model should be changed'
    _check_actions(main_window, {'saveTabAction': False, 'saveAllAction': True})
    assert tab_a_file.is_file(), 'The file of tab A should be written'
    assert not tab_b_file.is_file(), 'The file of tab B should not be written'


def test_clear(dataset, qapp, qtbot, monkeypatch):
    """
    The Clear button resets the GUI to its initial state, after asking to save.
    """
    c, main_window = _start_gui(dataset.scratch, monkeypatch, qapp, qtbot)
    _setup_mosfire(c, qtbot, dataset.raw_dir.absolute())
    obs_log_tab = main_window._obs_log_tab
    prompts = []

    def mock_prompt_to_save(*args, **kwargs):
        prompts.append(args)
        return dialog_helpers.DialogResponses.ACCEPT

    with monkeypatch.context() as m:
        m.setattr(controller, 'prompt_to_save', mock_prompt_to_save)
        with qtbot.waitSignal(c.model.filesDeleted, raising=True, timeout=10000):
            main_window.clearAction.trigger()
    assert len(prompts) == 1, 'The GUI should ask to save once'

    assert obs_log_tab.spectrograph.currentIndex() == -1, 'No spectrograph should be selected'
    assert obs_log_tab.spectrograph.isEnabled(), 'The spectrograph should be selectable'
    assert obs_log_tab._paths_viewer.model().rowCount() == 0, 'There should be no raw path'
    assert not obs_log_tab.paths_editor.isEnabled(), 'The paths editor should be disabled'
    _check_actions(main_window, {
        'openAction': True, 'clearAction': False, 'setupAction': False, 'saveTabAction': False,
        'saveAllAction': False
    })
    assert c.model.state == model.ModelState.NEW, 'The model should be new'
    assert main_window.tab_widget.widget(0).name == 'ObsLog', 'Only the obslog tab remains'
    assert main_window.tab_widget.widget(0).state == model.ModelState.UNCHANGED, (
        'The obslog should be unchanged'
    )
    assert main_window.tab_widget.count() == 2, 'The obslog and "new tab" tabs should remain'
