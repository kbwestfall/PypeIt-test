"""
The joint sky model built from the sky fibers alone.

This reduces the same data as ``mmt_binospec_ifu/G270``, but with
``[reduce][skysub] joint_fit_use_sci = False``, so only the dedicated sky fibers enter
the joint sky fit.
"""
import numpy as np

from pypeit import spec2dobj
from pypeit.spectrographs.util import load_spectrograph

from pypeit_test.helpers import fiber_skysub


def test_sky_fiber_skymodel(dataset):
    """
    The reduction writes a sky model of the right shape, finite and with positive
    counts.
    """
    spec2d_file = dataset.find_all('Science/spec2d_*.fits')[0]
    detname = load_spectrograph('mmt_binospec_ifu').get_det_name(1)
    spec2d = spec2dobj.Spec2DObj.from_file(str(spec2d_file), detname, chk_version=True)
    skymodel = spec2d.skymodel
    assert skymodel is not None, f'{spec2d_file.name} has no sky model'
    assert skymodel.shape == spec2d.sciimg.shape, (
        'The sky model and the science image have different shapes'
    )
    assert np.all(np.isfinite(skymodel)), 'The sky model is not all finite'
    assert np.any(skymodel > 0), 'The sky model has no positive counts'


def test_joint_fit_fibers(dataset):
    """
    With ``joint_fit_use_sci = False``, the joint sky fit uses the sky fibers only.
    """
    fiber_skysub.check_joint_fit_fibers(
        dataset, 'mmt_binospec_ifu_g270_sky.log', use_sci=False
    )
