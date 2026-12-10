"""
Slit-edge tracing: adding and removing user-defined slits.
"""
import numpy as np

from pypeit import edgetrace


def test_add_remove_slit(dataset):
    edges = edgetrace.EdgeTraceSet.from_file(
        dataset.find_one('Calibrations/Edges_A_0_DET01.fits.gz')
    )
    assert edges.is_synced, 'The edges read should be synchronized'
    nslits = edges.ntrace//2

    # Add a slit: spectral row, left and right edges on the image
    edges.add_user_traces([[1024, 140, 200]])
    assert edges.is_synced, 'Adding a slit should keep the edges synchronized'
    assert edges.ntrace//2 == nslits + 1, 'Adding a slit should add one slit'
    xcen0 = np.median(np.mean(edges.edge_fit[:,:2], axis=0))
    assert np.absolute(xcen0-170) < 3, f'The added slit should be centered at 170, not {xcen0}'

    # Remove it: spectral row, and spatial position
    edges.rm_user_traces([[1024, 170]])
    assert edges.ntrace//2 == nslits, 'Removing the added slit should restore the slits'
