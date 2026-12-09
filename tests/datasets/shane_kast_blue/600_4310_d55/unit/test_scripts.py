"""
Scripts that run on the raw data: ``pypeit_trace_edges`` and ``pypeit_obslog``.
"""
import matplotlib

from pypeit import edgetrace
from pypeit.pypeitsetup import PypeItSetup
from pypeit.scripts import obslog
from pypeit.scripts import trace_edges

matplotlib.use('agg')


def test_trace_add_rm(dataset, monkeypatch):
    # The .pypeit file and the calibrations are written to the working directory
    monkeypatch.chdir(dataset.scratch)

    ps = PypeItSetup.from_file_root(str(dataset.raw_dir), 'shane_kast_blue')
    ps.run(setup_only=True)

    # Add lines to remove and add slits. This removes the one slit that is found and adds
    # another.
    ps.user_cfg += [
        '[calibrations]', '[[slitedges]]', 'rm_slits = 1:1028:170', 'add_slits = 1:1028:30:300',
        'add_predict = straight'
    ]
    pypeit_file = ps.fitstbl.write_pypeit(
        output_path=dataset.scratch, cfg_lines=ps.user_cfg, configs=['all']
    )[0]

    trace_edges.TraceEdges.main(trace_edges.TraceEdges.parse_args(['-f', pypeit_file]))

    edges = edgetrace.EdgeTraceSet.from_file(
        dataset.scratch / 'Calibrations' / 'Edges_A_0_DET01.fits.gz'
    )
    assert edges.ntrace == 2, 'Did not find the expected number of traces.'


def test_obslog(dataset):
    setupdir = dataset.scratch / 'setup_files'
    obslog.ObsLog.main(obslog.ObsLog.parse_args([
        'shane_kast_blue', '-r', str(dataset.raw_dir), '-f', 'shane_kast_blue.obslog', '-d',
        str(setupdir)
    ]))
    assert (setupdir / 'shane_kast_blue.obslog').is_file(), 'The observing log should be written'
