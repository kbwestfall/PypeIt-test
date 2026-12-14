"""
``pypeit_view_fits`` on one of the dataset's raw frames, processed.
"""
import matplotlib

from pypeit.scripts import view_fits

matplotlib.use('agg')


def test_view_fits_proc(dataset):
    raw_file = str(dataset.raw_file('b100.fits.gz'))
    pargs = view_fits.ViewFits.parse_args(['shane_kast_blue', raw_file, '--proc'])
    view_fits.ViewFits.main(pargs)
