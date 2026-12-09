"""
Helpers for tests of ``pypeit_setup``.
"""
from pathlib import Path

from pypeit.scripts.setup import Setup


def expected_setup_extensions():
    """
    Return the file extensions ``pypeit_setup`` may write.

    Returns
    -------
    list of str
        The extensions, with their leading dots.
    """
    return ['.sorted', '.obslog', '.pypeit', '.calib']


def setup_output_dir(output_path, spectrograph, cfg=None):
    """
    Return the directory ``pypeit_setup`` writes to.

    Parameters
    ----------
    output_path : pathlib.Path
        The ``--output_path`` directory.
    spectrograph : str
        The spectrograph.
    cfg : str, optional
        The ``--cfg_split`` argument.

    Returns
    -------
    pathlib.Path
        ``setup_files`` without ``cfg``; ``<spectrograph>_A`` for ``all``; otherwise
        ``<spectrograph>_<cfg>``.
    """
    if cfg is None:
        return output_path / 'setup_files'
    if cfg == 'all':
        return output_path / f'{spectrograph}_A'
    return output_path / f'{spectrograph}_{cfg}'


def check_setup_files(directory):
    """
    Check that a directory holds only files ``pypeit_setup`` is expected to write.

    Parameters
    ----------
    directory : pathlib.Path
        The directory.

    Raises
    ------
    AssertionError
        Raised if the directory doesn't exist or is empty, or if it holds a file with an
        unexpected extension.
    """
    assert directory.is_dir(), f'pypeit_setup did not create {directory}'
    files = sorted(directory.iterdir())
    assert len(files) > 0, f'pypeit_setup wrote nothing to {directory}'
    unexpected = [f.name for f in files if f.suffix not in expected_setup_extensions()]
    assert len(unexpected) == 0, (
        f'pypeit_setup wrote files with unexpected extensions to {directory}: '
        f'{", ".join(unexpected)}'
    )


def check_pypeit_setup(dataset, spectrograph=None, cfg=None, subdir=None, extension=None):
    """
    Run ``pypeit_setup`` on a dataset's raw data, writing to its scratch directory, and
    check the files it writes.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    spectrograph : str, optional
        The spectrograph; defaults to the dataset's instrument.
    cfg : str, optional
        The ``--cfg_split`` argument, e.g. ``all``.
    subdir : str, optional
        A subdirectory of the raw-data directory to use as the root, with its file
        prefix, e.g. ``'b'`` for files ``b*``.
    extension : str, optional
        The ``--extension`` argument.

    Returns
    -------
    pathlib.Path
        The directory ``pypeit_setup`` wrote to.
    """
    spectrograph = dataset.instrument if spectrograph is None else spectrograph
    root = dataset.raw_dir if subdir is None else dataset.raw_dir / subdir
    args = ['-r', str(root), '-s', spectrograph, '-d', str(dataset.scratch)]
    if extension is not None:
        args += ['--extension', extension]
    if cfg is not None:
        args += ['-c', cfg]
    Setup.main(Setup.parse_args(args))
    directory = setup_output_dir(Path(dataset.scratch), spectrograph, cfg=cfg)
    check_setup_files(directory)
    return directory
