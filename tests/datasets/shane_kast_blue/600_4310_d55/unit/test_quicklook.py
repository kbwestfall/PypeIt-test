"""
A basic run of ``pypeit_ql`` that needs only raw files.
"""
from pypeit.scripts import ql


def test_run_ql(dataset):
    rdxpath = dataset.scratch / 'test_ql'
    ql.QL.main(ql.QL.parse_args([
        'shane_kast_blue', '--skip_display', '--redux_path', str(rdxpath), '--raw_path',
        str(dataset.raw_dir), '--raw_files', 'b1.fits.gz', 'b10.fits.gz', 'b27.fits.gz'
    ]))
    assert rdxpath.is_dir(), 'pypeit_ql should write to its reduction path'
