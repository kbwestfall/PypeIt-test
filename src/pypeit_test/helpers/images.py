"""
Helpers for tests that read raw frames.
"""
from pypeit.images.rawimage import RawImage
from pypeit.spectrographs.util import load_spectrograph


def grab_img(dataset, filename, det=1, spectrograph=None):
    """
    Read one raw frame of a dataset.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    filename : str
        The raw file, relative to the dataset's raw-data directory.
    det : int or tuple, optional
        The detector or mosaic to read.
    spectrograph : str, optional
        The PypeIt spectrograph; defaults to the dataset's instrument.  It must be
        given when the instrument directory isn't a spectrograph name, e.g.
        ``gemini_gmos_south_ham`` for ``gemini_gmos``.

    Returns
    -------
    pypeit.images.rawimage.RawImage
        The raw image.
    """
    spec = load_spectrograph(dataset.instrument if spectrograph is None else spectrograph)
    return RawImage(dataset.raw_file(filename), spec, det)
