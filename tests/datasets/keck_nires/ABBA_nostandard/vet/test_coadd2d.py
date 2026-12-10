"""
2D coadds of echelle data: the offsets and weights.
"""
import numpy as np

from pypeit import coadd2d
from pypeit.spectrographs.util import load_spectrograph


def test_offsets_and_weights(dataset, monkeypatch):
    monkeypatch.chdir(dataset.workdir)
    spectrograph = load_spectrograph('keck_nires')
    par = spectrograph.default_pypeit_par()
    spec2d_files = [str(f) for f in dataset.find_all('Science/spec2d*.fits', count=4)]

    # offsets='auto' and weights='auto'
    par['coadd2d']['offsets'] = 'auto'
    par['coadd2d']['weights'] = 'auto'
    coadd = coadd2d.CoAdd2D.get_instance(spec2d_files, spectrograph, par)
    assert coadd.offsets is None, 'Wrong offsets'
    assert len(coadd.use_weights) == 5, (
        'The size of the weights should be equal to the number of orders'
    )

    # offsets and weights given as lists
    par['coadd2d']['offsets'] = [0.5, 0.5, 0.5, 0.5]
    par['coadd2d']['weights'] = [1., 1., 1., 1.]
    coadd = coadd2d.CoAdd2D.get_instance(spec2d_files, spectrograph, par)
    assert np.all(coadd.offsets == [0.5, 0.5, 0.5, 0.5]), 'Wrong offsets'
    assert isinstance(coadd.offsets, np.ndarray), 'Offsets should be a numpy array'
    assert np.all(coadd.use_weights == [1.0, 1.0, 1.0, 1.0]), 'Wrong weights'
    assert isinstance(coadd.use_weights, list), 'Weights should be a list'

    # offsets='header' and weights='uniform'
    par['coadd2d']['offsets'] = 'header'
    par['coadd2d']['weights'] = 'uniform'
    coadd = coadd2d.CoAdd2D.get_instance(spec2d_files, spectrograph, par)
    assert np.all(np.round(coadd.offsets) == [0., -67., 0., -67.]), 'Wrong offsets'
    assert isinstance(coadd.offsets, np.ndarray), 'Offsets should be a numpy array'
    assert np.all(coadd.use_weights == [0.25, 0.25, 0.25, 0.25]), 'Wrong weights'
    assert isinstance(coadd.use_weights, list), 'Weights should be a list'
