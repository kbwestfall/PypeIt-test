"""
Dataset run times and disk use: ``timings.json``.

The authoritative copy, ``timings.json`` at the top level of the repository, records
the run time and disk use of each dataset in the development tests, as measured on
Nautilus.  Every run of the new engine uses it to start the slowest datasets first,
and writes an updated copy, ``<outputdir>/timings.json``, with the values it measured.

The run times matter only through the order they give, so the authoritative copy needs
updating only when its order would make a run take longer.  ``pypeit_test timings``
(and each run's report) compares the two orders: their rank correlation, and the wall
time of a simulated run of every dataset, with the updated run times, started in each
order (:func:`compare_order`).  It recommends an update when the authoritative order
costs more than a threshold (2% by default).  Run times measured on Nautilus vary by
tens of percent between runs, mostly by a factor common to the whole run, which
changes no ranks.  ``--details`` also lists the datasets whose values changed
significantly (:func:`compare`).  Whether to replace the authoritative copy is the
developer's decision, made in a pull request.  (The disk use is recorded for the disk
budget of cloud runs; when it needs updating is decided with that budget.)

The file is a JSON object:

.. code-block:: json

    {
        "comment": "What the values are and where they came from",
        "datasets": {
            "keck_deimos/830G_M_8500": {"duration": 1834.2, "disk": 5523412}
        }
    }

``duration`` is the sum of the run times of the dataset's steps, in seconds, and
``disk`` is the size of its output directory, in KiB.
"""
import argparse
import dataclasses
import heapq
import json
from pathlib import Path

from scipy import stats

from . import paths


def authoritative_file():
    """
    Return the authoritative ``timings.json``.

    Returns
    -------
    pathlib.Path
        The file, at the top level of the repository.
    """
    return paths.root_dir() / 'timings.json'


def load(path):
    """
    Read a timings file.

    Parameters
    ----------
    path : str or pathlib.Path
        The file.

    Returns
    -------
    dict
        Maps each dataset name to a dictionary with ``duration`` (seconds) and ``disk``
        (KiB).  Empty if the file doesn't exist.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    return json.loads(path.read_text())['datasets']


def write(path, timings, comment):
    """
    Write a timings file.

    Parameters
    ----------
    path : str or pathlib.Path
        The file.
    timings : dict
        The timings, as returned by :func:`load`.
    comment : str
        What the values are and where they came from.
    """
    data = {'comment': comment, 'datasets': dict(sorted(timings.items()))}
    Path(path).write_text(json.dumps(data, indent=4) + '\n')


def update(reference, measured, registered):
    """
    Return a copy of the reference timings with a run's measurements in place.

    Parameters
    ----------
    reference : dict
        The authoritative timings.
    measured : dict
        The timings the run measured, for the datasets it ran in full.
    registered : list of str
        The names of the datasets in the development tests; reference entries for
        other datasets are dropped.

    Returns
    -------
    dict
        The updated timings.
    """
    updated = {name: dict(reference[name]) for name in registered if name in reference}
    updated.update({name: dict(values) for name, values in measured.items()})
    return updated


@dataclasses.dataclass
class Comparison:
    """
    The significant differences between two sets of timings.

    Parameters
    ----------
    changed : list of tuple
        ``(name, quantity, reference, updated)`` for each ``duration`` or ``disk`` that
        changed significantly.
    added : list of str
        Datasets in the updated timings only.
    removed : list of str
        Datasets in the reference timings only.
    """
    changed: list
    added: list
    removed: list

    def is_empty(self):
        """
        Return True if there are no significant differences.
        """
        return len(self.changed) + len(self.added) + len(self.removed) == 0


def significant(old, new, relative, minimum):
    """
    Check whether a change in a duration or disk use is significant.

    Parameters
    ----------
    old, new : float
        The reference and updated values.
    relative : float
        The smallest significant change, as a fraction of the reference value.
    minimum : float
        The smallest significant change, in the values' units.

    Returns
    -------
    bool
        True if the change exceeds both thresholds.
    """
    change = abs(new - old)
    return change > minimum and change > relative * abs(old)


def compare(reference, updated, relative=0.25, min_duration=120., min_disk=102400.):
    """
    Find the significant differences between two sets of timings.

    A run time or disk use changed significantly if it changed by more than
    ``relative`` times the reference value *and* by more than the minimum; the
    minimum keeps short or small datasets from being reported for changes that are
    large in proportion but small in absolute terms.

    Parameters
    ----------
    reference, updated : dict
        The timings, as returned by :func:`load`.
    relative : float, optional
        The relative threshold.
    min_duration : float, optional
        The absolute threshold for run times, in seconds.
    min_disk : float, optional
        The absolute threshold for disk use, in KiB (the default is 100 MiB).

    Returns
    -------
    Comparison
        The differences.
    """
    changed = []
    for name in sorted(set(reference) & set(updated)):
        for quantity, minimum in [('duration', min_duration), ('disk', min_disk)]:
            old, new = reference[name].get(quantity), updated[name].get(quantity)
            if old is None or new is None:
                continue
            if significant(old, new, relative, minimum):
                changed.append((name, quantity, old, new))
    return Comparison(
        changed=changed, added=sorted(set(updated) - set(reference)),
        removed=sorted(set(reference) - set(updated))
    )


def _format_value(quantity, value):
    """
    Format a duration (seconds) as minutes, or a disk use (KiB) as MiB.
    """
    if quantity == 'duration':
        return f'{value / 60:.1f} min'
    return f'{value / 1024:.1f} MiB'


def format_comparison(comparison):
    """
    Describe a comparison, for reports.

    Parameters
    ----------
    comparison : Comparison
        The comparison.

    Returns
    -------
    list of str
        The lines of the description.
    """
    if comparison.is_empty():
        return ['No significant differences from the authoritative timings.']
    lines = []
    if len(comparison.changed) > 0:
        lines.append('Significant changes:')
        for name, quantity, old, new in comparison.changed:
            percent = 100 * (new - old) / old if old != 0 else float('inf')
            lines.append(
                f'    {name} {quantity}: {_format_value(quantity, old)} -> '
                f'{_format_value(quantity, new)} ({percent:+.0f}%)'
            )
    if len(comparison.added) > 0:
        lines.append('Datasets not in the authoritative timings:')
        lines += [f'    {name}' for name in comparison.added]
    if len(comparison.removed) > 0:
        lines.append('Datasets no longer registered:')
        lines += [f'    {name}' for name in comparison.removed]
    return lines


def order(names, timings):
    """
    Order datasets so the slowest start first.

    Parameters
    ----------
    names : list of str
        The dataset names.
    timings : dict
        The timings, as returned by :func:`load`.

    Returns
    -------
    list of str
        The names, by decreasing duration; datasets with no timing come last, in
        alphabetical order.
    """
    known = sorted(
        [n for n in names if n in timings], key=lambda n: (-timings[n]['duration'], n)
    )
    return known + sorted(n for n in names if n not in timings)


def simulate_wall_time(names, durations, jobs):
    """
    Return the wall time of a simulated run of datasets started in a given order.

    Each dataset starts, in turn, on the first of ``jobs`` workers to become free, as in
    the new engine.

    Parameters
    ----------
    names : list of str
        The datasets, in the order they start.
    durations : dict
        Maps each dataset to its run time, in seconds.
    jobs : int
        The number of parallel jobs.

    Returns
    -------
    float
        The time the last dataset finishes, in seconds.
    """
    free = [0.] * jobs
    for name in names:
        heapq.heappush(free, heapq.heappop(free) + durations[name])
    return max(free)


@dataclasses.dataclass
class OrderComparison:
    """
    How the order given by updated timings differs from the reference order, and what
    the difference costs.

    Parameters
    ----------
    tau : float or None
        Kendall's rank correlation between the reference and updated run times of the
        datasets in both; None if fewer than two are.
    top : int
        The number of slowest datasets compared.
    top_overlap : int
        How many of the ``top`` first datasets of the two orders are the same.
    jobs : int
        The number of parallel jobs simulated.
    wall_reference, wall_updated : float
        The simulated wall time, in seconds, of a run of every dataset with the updated
        run times, started in the reference and the updated order.
    threshold : float
        The relative cost of the reference order above which an update is recommended.
    """
    tau: float | None
    top: int
    top_overlap: int
    jobs: int
    wall_reference: float
    wall_updated: float
    threshold: float

    @property
    def cost(self):
        """
        The extra wall time of the reference order, as a fraction of the updated
        order's.
        """
        if self.wall_updated == 0:
            return 0.
        return (self.wall_reference - self.wall_updated) / self.wall_updated

    def update_recommended(self):
        """
        Return True if the reference order costs more than :attr:`threshold`.
        """
        return self.cost > self.threshold


def compare_order(reference, updated, jobs=8, threshold=0.02, top=20):
    """
    Compare the order the updated timings give with the reference order.

    Every dataset in ``updated`` is simulated (:func:`simulate_wall_time`) with its
    updated run time, started once in the reference order (datasets the reference
    lacks start last, as in a run) and once in the updated order.

    Parameters
    ----------
    reference, updated : dict
        The timings, as returned by :func:`load`.
    jobs : int, optional
        The number of parallel jobs simulated.
    threshold : float, optional
        The relative cost of the reference order above which an update is recommended.
    top : int, optional
        The number of slowest datasets whose overlap is reported.

    Returns
    -------
    OrderComparison
        The comparison.
    """
    names = sorted(updated)
    durations = {name: updated[name]['duration'] for name in names}
    reference_order = order(names, reference)
    updated_order = order(names, updated)
    common = [name for name in names if name in reference]
    tau = None
    if len(common) > 1:
        tau = float(stats.kendalltau(
            [reference[name]['duration'] for name in common],
            [updated[name]['duration'] for name in common]
        ).statistic)
    top = min(top, len(names))
    return OrderComparison(
        tau=tau, top=top, top_overlap=len(set(reference_order[:top]) & set(updated_order[:top])),
        jobs=jobs, wall_reference=simulate_wall_time(reference_order, durations, jobs),
        wall_updated=simulate_wall_time(updated_order, durations, jobs), threshold=threshold
    )


def format_order_comparison(comparison):
    """
    Describe an order comparison, for reports.

    Parameters
    ----------
    comparison : OrderComparison
        The comparison.

    Returns
    -------
    list of str
        The lines of the description.
    """
    tau = 'n/a' if comparison.tau is None else f'{comparison.tau:.3f}'
    lines = [
        f'Run order: Kendall tau {tau} between the authoritative and updated run times; '
        f'{comparison.top_overlap} of the {comparison.top} slowest datasets in common.',
        f'Simulated wall time with {comparison.jobs} job(s): '
        f'{comparison.wall_reference / 3600:.2f} h in the authoritative order, '
        f'{comparison.wall_updated / 3600:.2f} h in the updated order '
        f'({100 * comparison.cost:+.1f}%).'
    ]
    if comparison.update_recommended():
        lines.append(
            f'Updating timings.json is recommended: the authoritative order costs more '
            f'than {100 * comparison.threshold:.0f}% in wall time.'
        )
    else:
        lines.append(
            f'Updating timings.json is not needed: the authoritative order costs at most '
            f'{100 * comparison.threshold:.0f}% in wall time.'
        )
    return lines


def parser(options=None):
    """
    Parse the arguments of ``pypeit_test timings``.

    Parameters
    ----------
    options : list of str, optional
        The arguments; defaults to the command line.

    Returns
    -------
    argparse.Namespace
        The parsed arguments.
    """
    p = argparse.ArgumentParser(
        prog='pypeit_test timings', formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        description='Compare the timings a run measured with the authoritative '
                    'timings.json: whether the run order they give differs enough to '
                    'recommend an update, and (with --details) the datasets whose run '
                    'time or disk use changed significantly.'
    )
    p.add_argument(
        'updated', type=str, nargs='?', default='REDUX_OUT/timings.json',
        help='The updated timings written by a run.'
    )
    p.add_argument(
        '--reference', type=str, default=None,
        help='The reference timings; defaults to timings.json at the top level of the '
             'repository ($PYPEIT_TST).'
    )
    p.add_argument(
        '--jobs', type=int, default=8,
        help='The number of parallel jobs of the simulated run.'
    )
    p.add_argument(
        '--threshold', type=float, default=0.02,
        help='Recommend an update when the authoritative order makes the simulated run '
             'longer by more than this fraction.'
    )
    p.add_argument(
        '--details', default=False, action='store_true',
        help='Also list the datasets whose run time or disk use changed significantly, '
             'by the thresholds below.'
    )
    p.add_argument(
        '--relative', type=float, default=0.25,
        help='With --details: smallest significant change, as a fraction of the '
             'reference value.'
    )
    p.add_argument(
        '--min-duration', type=float, default=120.,
        help='With --details: smallest significant change in a run time, in seconds.'
    )
    p.add_argument(
        '--min-disk', type=float, default=100.,
        help='With --details: smallest significant change in disk use, in MiB.'
    )
    return p.parse_args(options)


def main(options=None):
    """
    Run ``pypeit_test timings``.

    Parameters
    ----------
    options : list of str, optional
        The arguments; defaults to the command line.

    Returns
    -------
    int
        0, or 1 if the updated timings file doesn't exist.
    """
    args = parser(options)
    updated_file = Path(args.updated)
    if not updated_file.is_file():
        print(f'No timings file: {updated_file}')
        return 1
    reference_file = authoritative_file() if args.reference is None else Path(args.reference)
    reference, updated = load(reference_file), load(updated_file)
    print(f'Comparing {updated_file} with {reference_file}')
    comparison = compare_order(reference, updated, jobs=args.jobs, threshold=args.threshold)
    for line in format_order_comparison(comparison):
        print(line)
    if args.details:
        details = compare(
            reference, updated, relative=args.relative, min_duration=args.min_duration,
            min_disk=args.min_disk * 1024
        )
        for line in format_comparison(details):
            print(line)
    return 0
