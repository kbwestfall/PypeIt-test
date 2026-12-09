"""
Module to run tests on scripts
"""
import os

from IPython import embed

import matplotlib
from pypeit_test import paths
matplotlib.use('agg')  # For Travis

from pypeit.scripts import show_arxiv
from pypeit.scripts import view_fits



def test_view_fits_proc():
    """ Test that it works on a raw image
    """
    spec_file = paths.root_dir().absolute() / 'RAW_DATA' / 'shane_kast_blue' \
                    / '830_3460_d46' / 'b100.fits.gz'
    pargs = view_fits.ViewFits.parse_args(['shane_kast_blue', str(spec_file), '--proc'])
    view_fits.ViewFits.main(pargs)


def test_view_fits_mosaic():
    """ Test the list option
    """
    file = os.path.join(paths.raw_data_dir(), 'gemini_gmos', 'GN_HAM_R400_885',
                        'N20190205S0035.fits')
    pargs = view_fits.ViewFits.parse_args(['gemini_gmos_north_ham', file,
                                                   '--det', 'mosaic',
                                                   '--proc'])
    view_fits.ViewFits.main(pargs)


def test_show_arxiv():
    # Pargs
    pargs = show_arxiv.ShowArxiv.parse_args(['gemini_gmos_r831_ham.fits', '--det', '1', '--test'])
    show_arxiv.ShowArxiv.main(pargs)
