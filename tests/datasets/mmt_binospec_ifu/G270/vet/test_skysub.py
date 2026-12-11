"""
The fibers used by the joint sky fit.

This reduction uses the default ``[reduce][skysub] joint_fit_use_sci = True``; see
``mmt_binospec_ifu/G270_Sky`` for the same data with False.
"""
from pypeit_test.helpers import fiber_skysub


def test_joint_fit_fibers(dataset):
    """
    With ``joint_fit_use_sci = True``, the joint sky fit uses the sky and the science
    fibers.
    """
    fiber_skysub.check_joint_fit_fibers(dataset, 'mmt_binospec_ifu_g270.log', use_sci=True)
