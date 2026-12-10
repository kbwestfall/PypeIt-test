"""
Slit-edge tracing: the Sobel-filter enhancement of the edge detection.
"""
import numpy as np

from pypeit import edgetrace
from pypeit.core import trace
from pypeit.spectrographs.util import load_spectrograph


def _max_edge_significance(edges, par):
    """
    Return the largest significance of the edges detected in the trace image.
    """
    sobelsig, _ = trace.detect_slit_edges(
        edges.traceimg.image, bpm=edges.tracebpm, median_iterations=par['filt_iter'],
        sobel_mode=par['sobel_mode'], sigdetect=par['edge_thresh'],
        sobel_enhance=par['sobel_enhance']
    )
    return np.max(sobelsig)


def test_sobel_enhance(dataset):
    edges = edgetrace.EdgeTraceSet.from_file(
        dataset.find_one('Calibrations/Edges_A_0_DET01.fits.gz')
    )
    par = load_spectrograph(edges.PYP_SPEC).default_pypeit_par()['calibrations']['slitedges']
    par['sobel_enhance'] = 0
    without = _max_edge_significance(edges, par)
    par['sobel_enhance'] = 3
    with_enhance = _max_edge_significance(edges, par)
    assert with_enhance > 2*without, (
        f'The Sobel enhancement should at least double the edge significance; it goes from '
        f'{without:.1f} to {with_enhance:.1f}'
    )
