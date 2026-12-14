"""
Helpers for tests of spectrograph-specific behavior on a dataset's raw files.
"""
from pypeit import outputfiles
from pypeit.spectrographs.util import load_spectrograph


def _spectrograph(dataset, spectrograph):
    """
    Load the named spectrograph, or the dataset's instrument if it is None.
    """
    return load_spectrograph(dataset.instrument if spectrograph is None else spectrograph)


def check_file_search(dataset, nfiles, spectrograph=None):
    """
    Check the number of raw files the spectrograph finds in the dataset's raw-data
    directory.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    nfiles : int
        The expected number of files.
    spectrograph : str, optional
        The PypeIt spectrograph; defaults to the dataset's instrument.

    Raises
    ------
    AssertionError
        Raised if the spectrograph finds a different number of files.
    """
    spec = _spectrograph(dataset, spectrograph)
    files = spec.find_raw_files(dataset.raw_dir)
    assert len(files) == nfiles, (
        f'{spec.name} found {len(files)} raw files in {dataset.raw_dir}, not {nfiles}'
    )


def read_raw_and_bpm(dataset, filename, det=1, spectrograph=None):
    """
    Read the raw image and build the bad-pixel mask of one detector of a raw file.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    filename : str
        The raw file, relative to the dataset's raw-data directory.
    det : int or tuple, optional
        The detector, or the detectors of a mosaic.
    spectrograph : str, optional
        The PypeIt spectrograph; defaults to the dataset's instrument.

    Returns
    -------
    data : `numpy.ndarray`_
        The raw image, as returned by the spectrograph's ``get_rawimage``.
    bpm : `numpy.ndarray`_
        The bad-pixel mask, from the spectrograph's ``bpm``.
    """
    spec = _spectrograph(dataset, spectrograph)
    raw_file = str(dataset.raw_file(filename))
    data = spec.get_rawimage(raw_file, det)[1]
    return data, spec.bpm(raw_file, det)


def construct_basename(dataset, filename, spectrograph=None):
    """
    Construct the basename of PypeIt's output files for a raw file, from its target,
    camera and MJD.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    filename : str
        The raw file, relative to the dataset's raw-data directory.
    spectrograph : str, optional
        The PypeIt spectrograph; defaults to the dataset's instrument.

    Returns
    -------
    str
        The basename, from :func:`pypeit.outputfiles.construct_basename`.
    """
    spec = _spectrograph(dataset, spectrograph)
    raw_file = str(dataset.raw_file(filename))
    headarr = spec.get_headarr(raw_file)
    target = spec.get_meta_value(headarr, 'target')
    mjd = spec.get_meta_value(headarr, 'mjd')
    return outputfiles.construct_basename(
        raw_file, target, spec.camera, mjd, spec.allowed_extensions
    )


def detector_and_echelle_archives(dataset, filename, spectrograph=None):
    """
    Return the detector a raw file is identified with, and the echelle
    wavelength-calibration archives selected for it.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    filename : str
        The raw file, relative to the dataset's raw-data directory.
    spectrograph : str, optional
        The PypeIt spectrograph; defaults to the dataset's instrument.

    Returns
    -------
    detector : str
        The file's ``detector`` metadata.
    archives : list of str
        The ``ech_angle_fits_file`` and ``ech_composite_arc_file`` wavelength parameters
        of the file's configuration-specific parameters.
    """
    spec = _spectrograph(dataset, spectrograph)
    raw_file = str(dataset.raw_file(filename))
    wavelengths = spec.config_specific_par(raw_file)['calibrations']['wavelengths']
    archives = [wavelengths['ech_angle_fits_file'], wavelengths['ech_composite_arc_file']]
    return spec.get_meta_value(raw_file, 'detector'), archives
