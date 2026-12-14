"""
``pypeit_chk_for_calibs`` on the dataset's raw files.
"""
import matplotlib

from pypeit.scripts.chk_for_calibs import ChkForCalibs

matplotlib.use('agg')


def test_chk_calibs(dataset, monkeypatch):
    monkeypatch.chdir(dataset.scratch)
    pargs = ChkForCalibs.parse_args([str(dataset.raw_dir / 'ALD'), '-s', 'not_alfosc'])
    answers, _ = ChkForCalibs.main(pargs)
    assert answers['pass'][0], 'The calibrations of the configuration should pass the check'
