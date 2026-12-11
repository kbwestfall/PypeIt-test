"""
``pypeit_collate_1d`` on the reduction's spec1d file: reading a ``.collate1d`` file,
and running the script with the coadds replaced by a stand-in.
"""
from pathlib import Path

from pypeit import coadd1d
from pypeit.scripts import collate_1d

SPEC1D = 'Science/spec1d_DE.20100913.22358*.fits'


class _MockCoadd:
    """
    A stand-in for a coadd, which fails to save one of the two coadds.
    """
    def run(self, *args, **kwargs):
        pass

    def save(self, file):
        if Path(file).name == 'J232856.20-030325.90_DEIMOS_20100913.fits':
            raise ValueError('test exception')


def _mock_get_instance(*args, **kwargs):
    return _MockCoadd()


def _write_collate1d_file(path, spec1d_pattern):
    """
    Write a ``.collate1d`` file setting every parameter the test checks.
    """
    path.write_text('\n'.join([
        '[rdx]', 'chk_version = False', '[coadd1d]', 'ex_value = BOX', '[collate1d]',
        'dry_run = False', 'flux = False', 'outdir = /outdir', 'ignore_flux = False',
        'tolerance = 4.0', "match_using = 'pixel'",
        'exclude_slit_trace_bm = BADSKYSUB,BADEXTRACT', 'exclude_serendip = False',
        'wv_rms_thresh = 0.1', "refframe = 'observed'", 'spec1d read', 'filename',
        spec1d_pattern, 'spec1d end'
    ]) + '\n')


def test_collate_1d(dataset, monkeypatch):
    # The shane_kast_blue/600_4310_d55 part of this test is in that dataset's
    # vet/test_scripts.py
    spec1d = dataset.find_one(SPEC1D)

    # A .collate1d file, with the spec1d file given by a pattern
    config_file = dataset.scratch / 'test_collate1d_full.collate1d'
    _write_collate1d_file(config_file, str(spec1d.parent / 'spec1d_DE.20100913.22358*fits'))
    params, spectrograph, spec1d_files = collate_1d.build_parameters(
        collate_1d.Collate1D.parse_args([str(config_file)])
    )
    collate = params['collate1d']
    expected = {
        'dry_run': False, 'outdir': '/outdir', 'ignore_flux': False, 'flux': False,
        'tolerance': 4.0, 'match_using': 'pixel',
        'exclude_slit_trace_bm': ['BADSKYSUB', 'BADEXTRACT'], 'exclude_serendip': False,
        'wv_rms_thresh': 0.1, 'refframe': 'observed'
    }
    for key, value in expected.items():
        assert collate[key] == value, f'[collate1d] {key} is {collate[key]}, not {value}'
    assert params['rdx']['chk_version'] is False, '[rdx] chk_version should be False'
    assert params['coadd1d']['ex_value'] == 'BOX', '[coadd1d] ex_value should be BOX'
    assert spectrograph.name == 'keck_deimos', f'The spectrograph is {spectrograph.name}'
    assert spec1d_files == [str(spec1d)], (
        f'The pattern should expand to {spec1d.name}, not {spec1d_files}'
    )

    # The script, with the coadds replaced
    monkeypatch.setattr(coadd1d.CoAdd1D, 'get_instance', _mock_get_instance)
    monkeypatch.chdir(dataset.scratch)
    par_file = dataset.scratch / 'collate1d.par'
    # The default unit of the tolerance is arcsec when matching by RA and Dec; no spec2d
    # file is needed when no slit flags are excluded; and a failure to save one coadd is
    # handled.  The tolerance of 240 arcsec gives two coadds, one of which fails.
    status = collate_1d.Collate1D.main(collate_1d.Collate1D.parse_args([
        '--par_outfile', str(par_file), '--match', 'ra/dec', '--tolerance', '240',
        '--spec1d_files', str(spec1d)
    ]))
    assert status == 0, f'pypeit_collate_1d exited with status {status}'

    # A tolerance with units; the .par file is removed first, to avoid a warning
    par_file.unlink()
    status = collate_1d.Collate1D.main(collate_1d.Collate1D.parse_args([
        '--par_outfile', str(par_file), '--match', 'ra/dec', '--tolerance', '3d',
        '--spec1d_files', str(spec1d)
    ]))
    assert status == 0, f'pypeit_collate_1d with a tolerance in degrees exited with {status}'
