"""
Helpers for tests of ``pypeit_setup``, frame typing and configuration identification.
"""
from pathlib import Path

import numpy as np
from configobj import ConfigObj

from pypeit.inputfiles import PypeItFile
from pypeit.metadata import PypeItMetaData
from pypeit.par import PypeItPar
from pypeit.pypeitsetup import PypeItSetup
from pypeit.scripts.setup import Setup
from pypeit.spectrographs.util import load_spectrograph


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


def dataset_pypeit_file(dataset):
    """
    Return the PypeIt file of a dataset's main reduction, written by hand.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.

    Returns
    -------
    pathlib.Path
        The file, in the dataset's directory.

    Raises
    ------
    AssertionError
        Raised if the dataset has no reduction with a PypeIt file of its own (e.g. a
        data-only dataset, or one whose PypeIt file ``pypeit_setup`` writes).
    """
    names = sorted({
        step.pypeit_file for step in dataset.config.steps
        if step.kind == 'reduce' and not step.std and step.pypeit_file is not None
    })
    assert len(names) > 0, f'{dataset.name} has no reduction with its own PypeIt file'
    assert len(names) == 1, f'{dataset.name} has more than one PypeIt file: {names}'
    return dataset.config.directory / names[0]


def frame_type_problems(byhand, auto, ignore_types=('science', 'standard')):
    """
    Compare the frame types of two PypeIt files.

    Parameters
    ----------
    byhand : pypeit.inputfiles.PypeItFile
        The reference, written by hand.
    auto : pypeit.inputfiles.PypeItFile
        The file ``pypeit_setup`` wrote.
    ignore_types : tuple of str, optional
        Ignore the frames the reference gives any of these types; by default, the
        science and standard frames.  An empty tuple checks every frame.

    Returns
    -------
    list of str
        One line per frame of the reference that the other file lacks or types
        differently (the order of the types doesn't matter); empty if they agree.
    """
    problems = []
    for name, types in byhand.frametypes.items():
        expected = sorted(types.split(','))
        if any(t in expected for t in ignore_types):
            continue
        if name not in auto.frametypes:
            problems.append(f'{name}: not typed automatically')
            continue
        found = sorted(auto.frametypes[name].split(','))
        if found != expected:
            problems.append(
                f'{name}: typed {",".join(found)}, not {",".join(expected)} (by hand)'
            )
    return problems


def check_frame_types(
    dataset, spectrograph=None, ignore_types=('science', 'standard'), pypeit_file=None
):
    """
    Check the frame types PypeIt assigns to a dataset's raw files against those of the
    dataset's own PypeIt file.

    ``pypeit_setup``'s typing is run on the raw-data directory, and the PypeIt file of
    its first configuration is written to the scratch directory.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    spectrograph : str, optional
        The PypeIt spectrograph; defaults to the dataset's instrument.
    ignore_types : tuple of str, optional
        Don't check the frames the dataset's PypeIt file gives any of these types; by
        default, the science and standard frames.  An empty tuple checks every frame.
    pypeit_file : str, optional
        The PypeIt file to compare with, in the dataset's directory; by default, that of
        the dataset's main reduction (:func:`dataset_pypeit_file`).  A data-only dataset
        names its file.

    Raises
    ------
    AssertionError
        Raised if a frame is typed differently.
    """
    reference = (
        dataset_pypeit_file(dataset) if pypeit_file is None
        else dataset.config.directory / pypeit_file
    )
    byhand = PypeItFile.from_file(str(reference))
    spectrograph = dataset.instrument if spectrograph is None else spectrograph
    ps = PypeItSetup.from_file_root(str(dataset.raw_dir), spectrograph)
    ps.run(setup_only=True)
    pypeit_files = ps.fitstbl.write_pypeit(dataset.scratch / 'output', cfg_lines=ps.user_cfg)
    problems = frame_type_problems(
        byhand, PypeItFile.from_file(pypeit_files[0]), ignore_types=ignore_types
    )
    assert len(problems) == 0, (
        f'{dataset.name}: the automatic frame types differ from those of '
        f'{reference.name}:\n    ' + '\n    '.join(problems)
    )


def raw_fits_files(*datasets):
    """
    Return the raw FITS files of one or more datasets.

    Parameters
    ----------
    *datasets : pypeit_test.plugin.DatasetContext
        The datasets.

    Returns
    -------
    list of str
        The files whose names contain ``fits``, sorted within each dataset, the
        datasets in the order given.
    """
    return [str(f) for d in datasets for f in sorted(d.raw_dir.glob('*fits*'))]


def write_setup_pypeit_files(files, spectrograph, output_path, write_bkg_pairs=True):
    """
    Identify the configurations of a set of raw files and write one PypeIt file per
    configuration.

    Parameters
    ----------
    files : list of str
        The raw files.
    spectrograph : str
        The PypeIt spectrograph.
    output_path : pathlib.Path
        The directory to write to.
    write_bkg_pairs : bool, optional
        Write the combination and background groups.

    Returns
    -------
    list of str
        The PypeIt files, in the order of their configurations.
    """
    ps = PypeItSetup(files, spectrograph_name=spectrograph)
    ps.run(setup_only=True)
    return ps.fitstbl.write_pypeit(
        output_path, cfg_lines=ps.user_cfg, write_bkg_pairs=write_bkg_pairs
    )


def metadata_from_pypeit_file(pypeit_file):
    """
    Build the metadata table a reduction of a PypeIt file starts from.

    The parameters are the spectrograph's configuration-specific ones, read for the
    file's first science or standard frame, merged with those of the PypeIt file.

    Parameters
    ----------
    pypeit_file : str
        The PypeIt file.

    Returns
    -------
    pypeit.metadata.PypeItMetaData
        The metadata, with the frame types and setup of the PypeIt file.

    Raises
    ------
    AssertionError
        Raised if the PypeIt file has no science or standard frame.
    """
    pypeit = PypeItFile.from_file(pypeit_file)
    spectrograph = load_spectrograph(ConfigObj(pypeit.cfg_lines)['rdx']['spectrograph'])
    rows = [
        i for i, row in enumerate(pypeit.data)
        if 'science' in row['frametype'] or 'standard' in row['frametype']
    ]
    assert len(rows) > 0, f'{pypeit_file} has no science or standard frame'
    config_lines = spectrograph.config_specific_par(pypeit.filenames[rows[0]]).to_config()
    par = PypeItPar.from_cfg_lines(cfg_lines=config_lines, merge_with=pypeit.cfg_lines)
    fitstbl = PypeItMetaData(
        spectrograph, par, files=pypeit.filenames, usrdata=pypeit.data, strict=True
    )
    fitstbl.finalize_usr_build(pypeit.frametypes, pypeit.setup_name)
    return fitstbl


def check_setup_groups(pypeit_files, setups, calib_ids):
    """
    Check the configuration and calibration group of every frame of a set of PypeIt
    files.

    Parameters
    ----------
    pypeit_files : list of str
        The PypeIt files, one per configuration.
    setups : list of str
        The expected configuration of each file.
    calib_ids : list of str
        The expected calibration group of each file.

    Raises
    ------
    AssertionError
        Raised if the number of files, or a frame's configuration or calibration group,
        is wrong.
    """
    assert len(pypeit_files) == len(setups), (
        f'pypeit_setup should write {len(setups)} PypeIt files, not {len(pypeit_files)}'
    )
    for pypeit_file, setup, calib_id in zip(pypeit_files, setups, calib_ids):
        fitstbl = metadata_from_pypeit_file(pypeit_file)
        assert np.all(fitstbl['setup'] == setup), (
            f'{Path(pypeit_file).name}: every frame should be in configuration {setup}'
        )
        assert np.all(fitstbl['calib'].astype(str) == calib_id), (
            f'{Path(pypeit_file).name}: every frame should be in calibration group {calib_id}'
        )


def check_pypeit_file_groups(pypeit_files, setups, calib_ids, raw_dirs=None):
    """
    Check the configuration name and calibration groups written in a set of PypeIt
    files, without building their metadata.

    Parameters
    ----------
    pypeit_files : list of str
        The PypeIt files, one per configuration.
    setups : list of str
        The expected configuration of each file.
    calib_ids : list of str
        The expected calibration group of each file's frames.
    raw_dirs : list of pathlib.Path, optional
        The raw-data directory each file should read its frames from (its first
        ``path``); not checked if None.

    Raises
    ------
    AssertionError
        Raised if the number of files, or a file's configuration, calibration group or
        raw-data directory, is wrong.
    """
    assert len(pypeit_files) == len(setups), (
        f'pypeit_setup should write {len(setups)} PypeIt files, not {len(pypeit_files)}'
    )
    raw_dirs = [None] * len(setups) if raw_dirs is None else raw_dirs
    for pypeit_file, setup, calib_id, raw_dir in zip(pypeit_files, setups, calib_ids, raw_dirs):
        pypeit = PypeItFile.from_file(pypeit_file)
        if raw_dir is not None:
            assert Path(pypeit.file_paths[0]).name == raw_dir.name, (
                f'{Path(pypeit_file).name} should read the frames of {raw_dir.name}, not '
                f'{pypeit.file_paths[0]}'
            )
        assert pypeit.setup_name == setup, (
            f'{Path(pypeit_file).name}: the configuration is {pypeit.setup_name}, not {setup}'
        )
        assert np.all(pypeit.data['calib'].astype(str) == calib_id), (
            f'{Path(pypeit_file).name}: every frame should be in calibration group {calib_id}'
        )


def check_science_groups(dataset, spectrograph=None, science_type='arc,science,tilt'):
    """
    Check the groups ``pypeit_setup`` assigns to a dataset's science frames against those
    of the dataset's own PypeIt file.

    ``pypeit_setup`` must find a single configuration, and give each science frame of the
    PypeIt file the same calibration, combination and background groups.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    spectrograph : str, optional
        The PypeIt spectrograph; defaults to the dataset's instrument.
    science_type : str, optional
        The frame type of the science frames, as written in the PypeIt files.

    Raises
    ------
    AssertionError
        Raised if more than one configuration is found, or a science frame is missing or
        has different groups.
    """
    spectrograph = dataset.instrument if spectrograph is None else spectrograph
    ps = PypeItSetup(raw_fits_files(dataset), spectrograph_name=spectrograph)
    ps.run(setup_only=True)
    assert np.all(ps.fitstbl['setup'] == 'A'), (
        f'{dataset.name}: pypeit_setup should find a single configuration'
    )
    byhand = PypeItFile.from_file(str(dataset_pypeit_file(dataset)))
    science = byhand.data[byhand.data['frametype'] == science_type]
    assert len(science) > 0, f'{dataset.name}: the PypeIt file has no {science_type} frame'
    for row in science:
        match = ps.fitstbl['filename'] == row['filename']
        assert np.any(match), f'{row["filename"]} is not among the frames pypeit_setup found'
        for key, cast in [('calib', str), ('comb_id', int), ('bkg_id', int)]:
            found = ps.fitstbl[key][match].data[0]
            assert cast(found) == cast(row[key]), (
                f'{row["filename"]}: {key} is {found}, not {row[key]} (the PypeIt file)'
            )
