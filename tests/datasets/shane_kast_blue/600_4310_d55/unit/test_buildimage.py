"""
Processing and writing a bias frame, from the dataset's raw biases.
"""
from pathlib import Path

import numpy as np
import pytest

from pypeit import PypeItError
from pypeit.calibframe import CalibFrame
from pypeit.images import buildimage
from pypeit.images import pypeitimage
from pypeit.spectrographs.util import load_spectrograph


def _bias_files(dataset):
    """
    Return the raw frames combined into the bias: b15-b19.
    """
    return [str(f) for f in dataset.find_all('b1?.fits*', directory=dataset.raw_dir)[5:]]


def _bias_par():
    return load_spectrograph('shane_kast_blue').default_pypeit_par()['calibrations']['biasframe']


def test_process(dataset):
    spec = load_spectrograph('shane_kast_blue')
    bias_img = buildimage.buildimage_fromlist(spec, 1, _bias_par(), _bias_files(dataset))
    assert isinstance(bias_img, CalibFrame), 'Class hierarchy error, CalibFrame'
    assert isinstance(bias_img, pypeitimage.PypeItImage), 'Class hierarchy error, PypeItImage'
    assert isinstance(bias_img, pypeitimage.PypeItCalibrationImage), (
        'Class hierarchy error, PypeItCalibrationImage'
    )
    assert isinstance(bias_img, buildimage.BiasImage), 'Class hierarchy error, BiasImage'
    assert isinstance(bias_img.image, np.ndarray), 'The bias image should be an array'

    # It can't be written without the attributes that set the output path
    with pytest.raises(PypeItError):
        bias_img.to_file()


def test_io(dataset):
    spec = load_spectrograph('shane_kast_blue')
    bias_img = buildimage.buildimage_fromlist(
        spec, 1, _bias_par(), _bias_files(dataset), calib_dir=str(dataset.scratch), setup='A',
        calib_id='1'
    )
    ofile = Path(bias_img.get_path()).absolute()
    bias_img.to_file(overwrite=True)
    assert ofile.exists(), 'Error writing Bias file'

    _bias_img = buildimage.BiasImage.from_file(str(ofile))
    assert np.array_equal(bias_img.image, _bias_img.image), 'Image changed'
    assert np.array_equal(bias_img.ivar, _bias_img.ivar), 'Inverse-variance changed'
