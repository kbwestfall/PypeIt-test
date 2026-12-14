"""
Combining the dataset's two flats (d0914_0014 and d0914_0015) into a pixel flat and a
trace image, without a bias.
"""
import numpy as np

from pypeit.images import buildimage
from pypeit.spectrographs.util import load_spectrograph

FLATS = ['d0914_0014.fits.gz', 'd0914_0015.fits.gz']


def test_combine_flats(dataset):
    spectrograph = load_spectrograph('keck_deimos')
    par = spectrograph.default_pypeit_par()['calibrations']['pixelflatframe']
    par['process']['use_biasimage'] = False
    flat = buildimage.buildimage_fromlist(
        spectrograph, 3, par, [str(dataset.raw_file(f)) for f in FLATS]
    )
    assert flat.image.shape == (4096, 2048), (
        f'The combined flat of detector 3 should be (4096, 2048), not {flat.image.shape}'
    )


def test_trace_image(dataset):
    spectrograph = load_spectrograph('keck_deimos')
    par = spectrograph.default_pypeit_par()['calibrations']['traceframe']
    par['process']['use_biasimage'] = False
    trace_image = buildimage.buildimage_fromlist(
        spectrograph, 1, par, [str(dataset.raw_file(f)) for f in FLATS]
    )
    assert isinstance(trace_image.image, np.ndarray), 'The trace image should be an array'
    for step in ['subtract_overscan', 'apply_gain']:
        assert step in trace_image.process_steps, f'The trace image should record {step}'
