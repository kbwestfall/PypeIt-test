"""
The ``redux_out`` fixture of the vet tests not yet migrated to the dataset directories.

The ``--redux_out`` option itself is defined by :mod:`pypeit_test.plugin`, loaded by
``tests/conftest.py``; this directory is collected only when it is given.
"""
from pathlib import Path

import pytest


@pytest.fixture
def redux_out(request):
    """
    The run's output directory, given with ``--redux_out``, as an absolute path, so it
    stays valid in tests that change the working directory.
    """
    return str(Path(request.config.getoption('redux_out')).absolute())
