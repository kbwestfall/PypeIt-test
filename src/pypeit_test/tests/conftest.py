"""
Shared fixtures for the harness tests.

The harness tests exercise the harness without real data.  Each test runs in a fake
test-suite checkout, built in its temporary directory, with ``PYPEIT_TST`` pointing to
it, so the tests need neither ``RAW_DATA`` nor reduction products.
"""
from pathlib import Path

import psutil
import pytest

from pypeit_test import registry
from pypeit_test import setups
from pypeit_test.tests import synthetic

pytest_plugins = ['pytester']


def _repo_root():
    """
    Return the top-level directory of the repository these tests belong to.

    This file is ``src/pypeit_test/tests/conftest.py`` in an editable install or
    source checkout, so the repository is three directories above its parent.

    Returns
    -------
    pathlib.Path
        The repository's top-level directory.
    """
    return Path(__file__).resolve().parents[3]


class FakeProcess:
    """
    Stand-in for :class:`psutil.Process`, for child processes that don't exist.

    The tests replace ``subprocess.Popen`` with mocks whose process ids are made up,
    so the real :class:`psutil.Process` would fail to find them.

    Parameters
    ----------
    pid : int
        The (made-up) process id.
    """

    def __init__(self, pid):
        self.pid = pid

    def memory_full_info(self):
        """
        Return a memory reading with a fixed unique set size.

        Returns
        -------
        _MemoryInfo
            An object with a ``uss`` attribute, in bytes.
        """
        return _MemoryInfo()


class _MemoryInfo:
    """
    Memory reading returned by :meth:`FakeProcess.memory_full_info`.
    """
    uss = 1024


@pytest.fixture(autouse=True)
def fake_test_root(tmp_path, monkeypatch):
    """
    Build a fake test-suite checkout in ``tmp_path`` and point ``PYPEIT_TST`` at it.

    The fake checkout has:

    - ``RAW_DATA/<raw dir>/<setup>/``: an empty directory for every registered setup,
      where ``<raw dir>`` is the instrument's raw-data directory;
    - ``tests`` and ``tools``: links to the repository's own directories, so the real
      input files and scripts are found.

    It also replaces :class:`psutil.Process` with :class:`FakeProcess`.

    Returns
    -------
    pathlib.Path
        The top-level directory of the fake checkout, which is ``tmp_path``.
    """
    raw_data = tmp_path / 'RAW_DATA'
    for instr, setup_names in setups.all_setups.items():
        instr_dir = registry._raw_data_dirs.get(instr, instr)
        for name in setup_names:
            (raw_data / instr_dir / name).mkdir(parents=True, exist_ok=True)

    repo = _repo_root()
    for name in ['tests', 'tools']:
        (tmp_path / name).symlink_to(repo / name, target_is_directory=True)

    monkeypatch.setenv('PYPEIT_TST', str(tmp_path))
    monkeypatch.setattr(psutil, 'Process', FakeProcess)
    return tmp_path


@pytest.fixture
def fake_dataset(tmp_path, monkeypatch):
    """
    A synthetic dataset, ``shane_kast_blue/fake``, with ``PYPEIT_TST`` pointing to its
    checkout in ``tmp_path``.

    Returns
    -------
    pypeit_test.plugin.DatasetContext
        The dataset's context, with empty raw-data, output and scratch directories
        (see :func:`pypeit_test.tests.synthetic.make_dataset_context`).
    """
    monkeypatch.setenv('PYPEIT_TST', str(tmp_path))
    return synthetic.make_dataset_context(tmp_path)
