"""
2D coadds: offsets with user-selected objects, and the default output name.
"""
import numpy as np

from pypeit import coadd2d
from pypeit.spectrographs.util import load_spectrograph


def _spec2d_files(dataset):
    return [str(f) for f in dataset.find_all('Science/spec2d*.fits', count=3)]


def test_offsets_with_user_obj_ids(dataset, monkeypatch):
    monkeypatch.chdir(dataset.workdir)
    spectrograph = load_spectrograph('ldt_deveny')
    par = spectrograph.default_pypeit_par()
    spec2d_files = _spec2d_files(dataset)

    # offsets='auto', weights='auto', and user_obj_ids
    par['coadd2d']['offsets'] = 'auto'
    par['coadd2d']['weights'] = 'auto'
    par['coadd2d']['user_obj_ids'] = [244, 243, 241]
    coadd = coadd2d.CoAdd2D.get_instance(spec2d_files, spectrograph, par)
    assert np.allclose(coadd.offsets, [0.0, 1.29, 3.91], atol=0.1), (
        'The offsets should be measured from the selected objects'
    )

    # Without user_obj_ids, other bright sources are detected
    par['coadd2d']['user_obj_ids'] = None
    coadd = coadd2d.CoAdd2D.get_instance(spec2d_files, spectrograph, par)
    assert not np.allclose(coadd.offsets, [0.0, 1.29, 3.91], atol=0.02), (
        'Without user_obj_ids, the offsets should come from brighter sources'
    )


def test_default_basename_multi_spec2d(dataset):
    """
    The default name of a coadd of several spec2d files uses the first and last.
    """
    basename = coadd2d.CoAdd2D.default_basename(_spec2d_files(dataset))
    assert basename == '20251027.0210-20251027.0212-2009HC', 'Wrong basename for ldt_deveny/DV1'
