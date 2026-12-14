"""
``pypeit_chk_for_calibs`` on the dataset's raw files, with and without saving the
setup files.
"""
import matplotlib
import numpy as np

from pypeit.scripts.chk_for_calibs import ChkForCalibs

matplotlib.use('agg')


def test_chk_calibs(dataset, monkeypatch):
    monkeypatch.chdir(dataset.scratch)
    pargs = ChkForCalibs.parse_args([str(dataset.raw_dir) + '/', '-s', 'keck_deimos'])
    answers, _ = ChkForCalibs.main(pargs)
    # The last configuration isn't checked
    assert np.all(answers['pass'][:-1]), 'The calibrations of every configuration should pass'


def test_chk_calibs_save_setups(dataset, monkeypatch):
    monkeypatch.chdir(dataset.scratch)
    pargs = ChkForCalibs.parse_args(
        [str(dataset.raw_dir) + '/', '-s', 'keck_deimos', '--save_setups']
    )
    answers, _ = ChkForCalibs.main(pargs)
    assert np.all(answers['pass'][:-1]), 'The calibrations of every configuration should pass'
