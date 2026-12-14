"""
Combining the dataset's five biases into a bias image.
"""
from pypeit.images import buildimage
from pypeit.spectrographs.util import load_spectrograph


def test_combine_biases(dataset):
    files = [
        str(dataset.raw_file(f))
        for f in ['LR.20170324.06731.fits.gz', 'LR.20170324.06791.fits.gz',
                  'LR.20170324.06849.fits.gz', 'LR.20170324.06908.fits.gz',
                  'LR.20170324.06967.fits.gz']
    ]
    spectrograph = load_spectrograph('keck_lris_red')
    par = spectrograph.default_pypeit_par()['calibrations']['biasframe']
    bias = buildimage.buildimage_fromlist(spectrograph, 1, par, files)
    assert isinstance(bias, buildimage.BiasImage), 'The result should be a bias image'
    assert bias.image.ndim == 2, f'The bias should be one image, not {bias.image.shape}'
