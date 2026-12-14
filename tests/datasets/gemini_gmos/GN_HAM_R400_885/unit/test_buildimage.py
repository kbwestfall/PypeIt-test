"""
Combining the dataset's biases (N20190205S024*) detector by detector and as a mosaic,
and writing and reading the mosaic bias.
"""
import numpy as np

from pypeit.images import buildimage
from pypeit.images.mosaic import Mosaic
from pypeit.spectrographs.util import load_spectrograph


def _biases(dataset):
    return [str(f) for f in dataset.find_all('N20190205S024*.fits', directory=dataset.raw_dir)]


def test_process_multidet(dataset):
    spec = load_spectrograph('gemini_gmos_north_ham')
    frame_par = spec.default_pypeit_par()['calibrations']['biasframe']
    bias_det1 = buildimage.buildimage_fromlist(spec, 1, frame_par, _biases(dataset))
    bias = buildimage.buildimage_fromlist(spec, (1, 2, 3), frame_par, _biases(dataset))
    assert np.array_equal(bias_det1.image, bias.image[0]), (
        'The first detector of the mosaic bias should be the bias of detector 1'
    )
    assert not np.array_equal(bias_det1.image, bias.image[1]), (
        'The second detector of the mosaic bias should differ from detector 1'
    )
    assert not np.array_equal(bias_det1.image, bias.image[2]), (
        'The third detector of the mosaic bias should differ from detector 1'
    )


def test_mosaic_io(dataset):
    spec = load_spectrograph('gemini_gmos_north_ham')
    frame_par = spec.default_pypeit_par()['calibrations']['biasframe']
    bias = buildimage.buildimage_fromlist(
        spec, (1, 2, 3), frame_par, _biases(dataset), calib_dir=str(dataset.scratch),
        setup='A', calib_id='1'
    )
    bias.to_file()
    _bias = buildimage.BiasImage.from_file(bias.get_path())
    assert isinstance(_bias.detector, Mosaic), 'The bias read should have a mosaic detector'
    assert _bias.detector.ndet == bias.detector.ndet, 'The number of detectors should survive'
    assert np.array_equal(_bias.detector.tform, bias.detector.tform), (
        'The mosaic transforms should survive'
    )
