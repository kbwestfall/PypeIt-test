"""
Helpers for tests of the joint sky fit of fiber-fed data.

``FiberFindObjects._fit_fiber_sky_bspline`` logs, for each pass on each detector, how
many sky and science fibers entered the joint fit, e.g.
``... 1470817 pts from 40 sky + 320 sci fibers ...``.  The tests read these lines from
the log ``run_pypeit`` writes next to the ``.pypeit`` file.
"""
import re


def joint_sky_fiber_counts(log_file):
    """
    Read the numbers of sky and science fibers in each pass of the joint sky fit.

    Parameters
    ----------
    log_file : pathlib.Path
        The ``run_pypeit`` log.

    Returns
    -------
    list of tuple
        The ``(n_sky, n_sci)`` of each pass, in the order logged.
    """
    pattern = re.compile(r'(\d+)\s+sky\s+\+\s+(\d+)\s+sci\s+fibers')
    counts = []
    for line in log_file.read_text().splitlines():
        if '_fit_fiber_sky_bspline' not in line:
            continue
        match = pattern.search(line)
        if match is not None:
            counts.append((int(match.group(1)), int(match.group(2))))
    return counts


def check_joint_fit_fibers(dataset, log_name, use_sci):
    """
    Check which fibers entered a reduction's joint sky fit.

    Every pass must use sky fibers.  With ``[reduce][skysub] joint_fit_use_sci = True``
    every pass must also use science fibers, and with False none may.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    log_name : str
        The name of the ``run_pypeit`` log, in the products directory.
    use_sci : bool
        The reduction's ``joint_fit_use_sci``.
    """
    counts = joint_sky_fiber_counts(dataset.product(log_name))
    what = f'{dataset.name} {log_name}'
    assert len(counts) > 0, f'{what}: no joint sky-fit fiber counts logged'
    assert all(n_sky > 0 for n_sky, _ in counts), (
        f'{what}: a pass of the joint sky fit used no sky fibers: {counts}'
    )
    if use_sci:
        assert all(n_sci > 0 for _, n_sci in counts), (
            f'{what}: a pass of the joint sky fit used no science fibers, although '
            f'joint_fit_use_sci is True: {counts}'
        )
    else:
        assert all(n_sci == 0 for _, n_sci in counts), (
            f'{what}: a pass of the joint sky fit used science fibers, although '
            f'joint_fit_use_sci is False: {counts}'
        )
