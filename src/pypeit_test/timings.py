"""
Dataset run times and disk use: ``timings.json``.

The authoritative copy, ``timings.json`` at the top level of the repository, records
the run time and disk use of each dataset in the development tests, as measured on
Nautilus.  Every run of the new engine uses it to start the slowest datasets first,
and writes an updated copy, ``<outputdir>/timings.json``, with the values it measured.
``pypeit_test timings`` compares an updated copy with the authoritative one and
reports the significant differences; the run's report includes the same comparison.  Whether to
replace the authoritative copy with an updated one is the developer's decision, made in
a pull request.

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
import json
from pathlib import Path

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
                    'timings.json, and report the significant differences.'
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
        '--relative', type=float, default=0.25,
        help='Smallest significant change, as a fraction of the reference value.'
    )
    p.add_argument(
        '--min-duration', type=float, default=120.,
        help='Smallest significant change in a run time, in seconds.'
    )
    p.add_argument(
        '--min-disk', type=float, default=100.,
        help='Smallest significant change in disk use, in MiB.'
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
    comparison = compare(
        load(reference_file), load(updated_file), relative=args.relative,
        min_duration=args.min_duration, min_disk=args.min_disk * 1024
    )
    print(f'Comparing {updated_file} with {reference_file}')
    for line in format_comparison(comparison):
        print(line)
    return 0
