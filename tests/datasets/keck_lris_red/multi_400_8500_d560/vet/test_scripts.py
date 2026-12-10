"""
Scripts run on the reduction products.
"""
from pypeit.display import display
from pypeit.scripts import chk_edges


def test_chk_edges(dataset):
    # Ginga must be running in RC mode
    display.connect_to_ginga(raise_err=True, allow_new=True)
    edges_file = dataset.find_one('Calibrations/Edges_A_0_DET01.fits.gz')
    chk_edges.ChkEdges.main(chk_edges.ChkEdges.parse_args([str(edges_file)]))
