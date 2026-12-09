"""
Reading the parameters from a ``.pypeit`` file written by ``pypeit_setup``.
"""
from pathlib import Path

from pypeit import inputfiles
from pypeit.scripts.setup import Setup


def test_get_pypeitpar(dataset):
    spec = 'shane_kast_blue'
    Setup.main(Setup.parse_args([
        '-r', str(dataset.raw_dir), '-s', spec, '-c', 'all', '-d', str(dataset.scratch)
    ]))
    setup_path = dataset.scratch / f'{spec}_A'
    assert setup_path.exists(), 'No setup_files directory created'
    pypeit_file = setup_path / f'{spec}_A.pypeit'
    assert pypeit_file.exists(), 'PypeIt file not written'

    pypeit_file = inputfiles.PypeItFile.from_file(pypeit_file)
    spectrograph, par, file = pypeit_file.get_pypeitpar()
    assert spectrograph.name == spec, 'Wrong spectrograph'
    assert par['rdx']['spectrograph'] == spec, 'Wrong spectrograph'
    assert par['rdx']['scidir'] == 'Science', 'Wrong default science directory'
    assert Path(file).name == 'b27.fits.gz', 'File name changed'
