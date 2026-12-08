"""
Locations of the files and directories used by the test suite.

Every path the harness and the tests need is derived here from the top-level
directory of the test-suite checkout, so the layout of the repository is defined
in one place.
"""
import os
from pathlib import Path


def root_dir():
    """
    Return the top-level directory of the test-suite checkout.

    The directory is given by the ``PYPEIT_TST`` environment variable.  It holds
    (or links to) ``RAW_DATA``, and it contains the ``tests`` and ``tools``
    directories.

    Returns
    -------
    pathlib.Path
        The top-level directory.

    Raises
    ------
    EnvironmentError
        Raised if ``PYPEIT_TST`` is not set.
    """
    root = os.environ.get('PYPEIT_TST')
    if root is None:
        raise EnvironmentError(
            'Environment must include PYPEIT_TST, which points to the top-level directory of '
            'the test suite.'
        )
    return Path(root)


def raw_data_dir():
    """
    Return the directory with the raw data, ``RAW_DATA``.

    Returns
    -------
    pathlib.Path
        The raw-data directory, organized as ``RAW_DATA/<instrument>/<setup>``.
    """
    return root_dir() / 'RAW_DATA'


def tests_dir():
    """
    Return the directory with the PypeIt tests and their inputs, ``tests``.

    Returns
    -------
    pathlib.Path
        The tests directory.
    """
    return root_dir() / 'tests'


def datasets_dir():
    """
    Return the directory that holds one subdirectory per dataset.

    Returns
    -------
    pathlib.Path
        The directory, ``tests/datasets``, organized as
        ``tests/datasets/<instrument>/<setup>``.
    """
    return tests_dir() / 'datasets'


def dataset_dir(instrument, setup):
    """
    Return the directory of one dataset.

    The directory holds the dataset's ``dataset.toml``, its input files, and its
    ``unit/`` and ``vet/`` tests.

    Parameters
    ----------
    instrument : str
        The instrument name, as in the registry (e.g. ``shane_kast_blue``).
    setup : str
        The setup name (e.g. ``600_4310_d55``).

    Returns
    -------
    pathlib.Path
        The directory, ``tests/datasets/<instrument>/<setup>``.
    """
    return datasets_dir() / instrument / setup


def input_file_dir(kind):
    """
    Return the directory with one kind of input file.

    Parameters
    ----------
    kind : str
        The kind of input file: ``pypeit``, ``coadd1d``, ``coadd2d``, ``flux``,
        ``sensfunc``, ``tellfit`` or ``flexure``.

    Returns
    -------
    pathlib.Path
        The directory, ``tests/input_files/<kind>``.
    """
    return tests_dir() / 'input_files' / kind


def priority_list_file():
    """
    Return the file that orders the test setups from slowest to fastest.

    Returns
    -------
    pathlib.Path
        The file, ``test_priority_list``.
    """
    return root_dir() / 'test_priority_list'


def tool_path(name):
    """
    Return the path to one of the scripts in the ``tools`` directory.

    Parameters
    ----------
    name : str
        The name of the script.

    Returns
    -------
    pathlib.Path
        The script's path, ``tools/<name>``.
    """
    return root_dir() / 'tools' / name
