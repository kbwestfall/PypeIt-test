"""
Module to run tests on BiasFrame class
Requires files in Development suite and an Environmental variable
"""
from pathlib import Path
import os

from IPython import embed

import glob
import numpy as np

from pypeit.images import buildimage
from pypeit.images.mosaic import Mosaic
from pypeit.tests.tstutils import data_output_path
from pypeit.spectrographs.util import load_spectrograph
from pypeit_test import paths


# Init a few things
setup = 'A'
calib_id = '1'
calib_dir = data_output_path('')


def test_process_multidet():
    files = glob.glob(os.path.join(paths.raw_data_dir(), 'gemini_gmos',
                                   'GN_HAM_R400_885', 'N20190205S024*.fits'))
    files.sort()
    spec = load_spectrograph('gemini_gmos_north_ham')
    frame_par = spec.default_pypeit_par()['calibrations']['biasframe']

    det = 1
    bias_img_det1 = buildimage.buildimage_fromlist(spec, det, frame_par, files)

    det = (1,2,3)
    bias_img = buildimage.buildimage_fromlist(spec, det, frame_par, files)

    assert np.array_equal(bias_img_det1.image, bias_img.image[0]) \
            and not np.array_equal(bias_img_det1.image, bias_img.image[1]) \
            and not np.array_equal(bias_img_det1.image, bias_img.image[2]), \
                'Bad multi-detector processing'


def test_mosaic_io():
    files = glob.glob(os.path.join(paths.raw_data_dir(), 'gemini_gmos',
                                   'GN_HAM_R400_885', 'N20190205S024*.fits'))
    files.sort()
    spec = load_spectrograph('gemini_gmos_north_ham')
    frame_par = spec.default_pypeit_par()['calibrations']['biasframe']

    det = (1,2,3)
    bias = buildimage.buildimage_fromlist(spec, det, frame_par, files, calib_dir=calib_dir,
                                          setup=setup, calib_id=calib_id)
    bias.to_file()
    outfile = bias.get_path()

    _bias = buildimage.BiasImage.from_file(outfile)
    assert isinstance(_bias.detector, Mosaic), 'Bad detector type'
    assert _bias.detector.ndet == bias.detector.ndet, 'Bad number of detectors'
    assert np.array_equal(_bias.detector.tform, bias.detector.tform), 'Bad number of detectors'

    # Clean up
    Path(outfile).unlink()
