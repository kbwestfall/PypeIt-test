"""
``pypeit_setup_coadd2d``: the files it writes, and its options.
"""
from pypeit import inputfiles
from pypeit.scripts import setup_coadd2d

PYPEIT_FILE = 'gemini_gnirs_echelle_32_sb_sxd.pypeit'


def _setup_coadd2d(dataset, *options):
    """
    Run ``pypeit_setup_coadd2d`` and return the ``.coadd2d`` files it writes, sorted.
    The files are written to the working directory, the scratch directory, which is
    emptied of earlier ones first.
    """
    for old in dataset.scratch.glob('*.coadd2d'):
        old.unlink()
    setup_coadd2d.SetupCoAdd2D.main(setup_coadd2d.SetupCoAdd2D.parse_args(list(options)))
    return dataset.find_all('gemini_gnirs_*.coadd2d', directory=dataset.scratch)


def test_setup_coadd2d(dataset, monkeypatch):
    monkeypatch.chdir(dataset.scratch)
    pypeit_file = str(dataset.product(PYPEIT_FILE))

    # From the .pypeit file: one file per object
    coadd_files = _setup_coadd2d(dataset, '-f', pypeit_file)
    names = sorted(f.name.split('.')[0].split('_')[-1] for f in coadd_files)
    assert names == ['HIP62745', 'pisco'], f'There should be a file per object, not {names}'
    coadd = inputfiles.Coadd2DFile.from_file(str(coadd_files[0]))
    assert len(coadd.filenames) == 2, 'The file should list the two spec2d files'
    assert coadd.config['coadd2d']['offsets'] == 'auto', 'The default offsets should be auto'

    # With the offsets and weights given
    coadd_files = _setup_coadd2d(
        dataset, '-f', pypeit_file, '--offsets', 'maskdef_offsets', '--weights', 'uniform'
    )
    coadd = inputfiles.Coadd2DFile.from_file(str(coadd_files[0]))
    assert coadd.config['coadd2d']['offsets'] == 'maskdef_offsets', 'Offsets do not match input'
    assert coadd.config['coadd2d']['weights'] == 'uniform', 'Weights do not match input'

    # From the spec2d files, without the .pypeit file
    coadd_files = _setup_coadd2d(
        dataset, '-d', str(dataset.products_dir / 'Science'), '--spat_toler', '10'
    )
    assert len(coadd_files) == 2, f'There should be two files, not {len(coadd_files)}'
    coadd = inputfiles.Coadd2DFile.from_file(str(coadd_files[0]))
    assert coadd.config['coadd2d']['spat_toler'] == '10', 'Wrong value for spat_toler'
