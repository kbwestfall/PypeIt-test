"""
``pypeit_setup_coadd2d``: selecting and excluding slits.
"""
from pypeit import inputfiles
from pypeit.scripts import setup_coadd2d

PYPEIT_FILE = 'keck_mosfire_mask1_k_with_continuum.pypeit'


def _setup_coadd2d(dataset, *options):
    """
    Run ``pypeit_setup_coadd2d`` on the reduction, and return the one ``.coadd2d`` file
    it writes, read.  The file is written to the working directory, the scratch
    directory; the spec2d files are found next to the reduction's ``.pypeit`` file.
    """
    for old in dataset.scratch.glob('*.coadd2d'):
        old.unlink()
    setup_coadd2d.SetupCoAdd2D.main(setup_coadd2d.SetupCoAdd2D.parse_args(
        ['-f', str(dataset.product(PYPEIT_FILE))] + list(options)
    ))
    coadd_file = dataset.find_one(
        'keck_mosfire_mask1_k_with_continuum*.coadd2d', directory=dataset.scratch
    )
    return inputfiles.Coadd2DFile.from_file(str(coadd_file))


def test_only_and_exclude_slits(dataset, monkeypatch):
    monkeypatch.chdir(dataset.scratch)

    coadd = _setup_coadd2d(
        dataset, '--only_slits', 'DET01:306', '--exclude_slits', 'DET01:766,DET01:877'
    )
    _, par, _ = coadd.get_pypeitpar()
    assert par['coadd2d']['only_slits'] == ['DET01:306'], 'Wrong value for only_slits'
    assert par['coadd2d']['exclude_slits'] is None, (
        'exclude_slits should be ignored when only_slits is given'
    )

    coadd = _setup_coadd2d(dataset, '--exclude_slits', 'DET01:766,DET01:877')
    _, par, _ = coadd.get_pypeitpar()
    assert par['coadd2d']['exclude_slits'] == ['DET01:766,DET01:877'], (
        'Wrong value for exclude_slits'
    )
