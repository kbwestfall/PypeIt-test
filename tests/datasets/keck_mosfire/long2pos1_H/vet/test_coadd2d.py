"""
2D coadds of multi-slit data: the offsets and weights.
"""
import numpy as np

from pypeit import coadd2d
from pypeit.spectrographs.util import load_spectrograph


def test_offsets_and_weights(dataset, monkeypatch):
    monkeypatch.chdir(dataset.workdir)
    spectrograph = load_spectrograph('keck_mosfire')
    par = spectrograph.default_pypeit_par()
    spec2d_files = [str(f) for f in dataset.find_all('Science/spec2d*.fits', count=2)]

    # offsets='maskdef_offsets' and weights='auto'
    par['coadd2d']['offsets'] = 'maskdef_offsets'
    par['coadd2d']['weights'] = 'auto'
    coadd = coadd2d.CoAdd2D.get_instance(spec2d_files, spectrograph, par)
    assert np.all(np.round(coadd.offsets) == [0., 78.]), 'Wrong offsets'
    assert len(coadd.use_weights) == len(spec2d_files), 'Wrong size for the weights'

    # offsets='auto' and weights given as a list
    par['coadd2d']['offsets'] = 'auto'
    par['coadd2d']['weights'] = [1., 1.]
    coadd = coadd2d.CoAdd2D.get_instance(spec2d_files, spectrograph, par)
    assert np.all(np.round(coadd.offsets) == [0., 77.]), 'Wrong offsets'
    assert np.all(coadd.use_weights == [1.0, 1.0]), 'Wrong weights'
    assert isinstance(coadd.use_weights, list), 'weights should be a list'
