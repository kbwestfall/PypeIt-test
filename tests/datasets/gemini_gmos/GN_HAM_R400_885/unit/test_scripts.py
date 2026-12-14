"""
``pypeit_view_fits`` on the dataset's raw frame, as a processed mosaic.
"""
import matplotlib

from pypeit.scripts import view_fits

matplotlib.use('agg')


def test_view_fits_mosaic(dataset):
    raw_file = str(dataset.raw_file('N20190205S0035.fits'))
    pargs = view_fits.ViewFits.parse_args(
        ['gemini_gmos_north_ham', raw_file, '--det', 'mosaic', '--proc']
    )
    view_fits.ViewFits.main(pargs)
