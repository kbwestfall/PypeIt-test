"""
The result records of a run, which let an interrupted run be resumed (``--resume``) and
its report be rebuilt from what it uploaded (``pypeit_test report --from``).

A run writes three kinds of record, as JSON, in its output directory:

- ``run.json``, when it starts: the command line, the test types, the datasets planned
  (in the order they run), the global pytest runs, the number of parallel jobs, the
  PypeIt version, the PypeIt-test commit (see :func:`source_revision`), and the start of
  the run and of each attempt;
- ``<instrument>/<setup>/result.json``, when a dataset's job finishes: its full result
  (see :meth:`pypeit_test.engine.DatasetResult.to_dict`);
- ``<name>.result.json``, when a global pytest run (e.g. ``pypeit_tests``) finishes.

With ``--upload``, each record is uploaded as soon as it is written, and a dataset's
``result.json`` is uploaded last, only once every other file of the dataset has been.
So a ``result.json`` at the destination means the dataset finished and its upload is
complete.  A dataset without one, or with only some of its files, is rerun by
``--resume``.
"""
import datetime
import json
from pathlib import Path
import subprocess

import pypeit
from pypeit import log


def write_record(path, data):
    """
    Write a record, atomically.

    Parameters
    ----------
    path : pathlib.Path
        The file.
    data : dict
        The record.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data, indent=2) + '\n')
    tmp.replace(path)


def _read(path):
    """
    Read one record, or return None (with a warning) if it can't be read.
    """
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as e:
        log.warning(f'Ignoring the unreadable record {path}: {e}')
        return None


def read_records(directory):
    """
    Read the records of a run.

    Parameters
    ----------
    directory : pathlib.Path
        The directory holding them, with the layout of the run's output directory or
        its upload destination.

    Returns
    -------
    run : dict or None
        ``run.json``, or None if there is none.
    datasets : dict
        Each dataset's ``result.json``, keyed by the dataset's name.
    global_runs : dict
        Each global pytest run's record, keyed by its name (``pypeit_tests``).
    """
    directory = Path(directory)
    run = None
    if (directory / 'run.json').is_file():
        run = _read(directory / 'run.json')
    datasets = {}
    for path in sorted(directory.glob('*/*/result.json')):
        data = _read(path)
        if data is not None:
            datasets[data['name']] = data
    global_runs = {}
    for path in sorted(directory.glob('*.result.json')):
        data = _read(path)
        if data is not None:
            global_runs[path.name.removesuffix('.result.json')] = data
    return run, datasets, global_runs


def source_revision(directory):
    """
    Return the git commit of a PypeIt-test checkout.

    Parameters
    ----------
    directory : str or pathlib.Path
        The checkout (normally ``PYPEIT_TST``).

    Returns
    -------
    dict or None
        ``commit``, the full hash of ``HEAD``, and ``modified``, whether tracked files
        have uncommitted changes (None if that can't be determined); None if the
        directory isn't in a git checkout or ``git`` can't be run.
    """
    try:
        head = subprocess.run(
            ['git', '-C', str(directory), 'rev-parse', 'HEAD'], stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True
        )
        if head.returncode != 0:
            return None
        status = subprocess.run(
            ['git', '-C', str(directory), 'status', '--porcelain', '--untracked-files=no'],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
        )
    except OSError:
        return None
    return {
        'commit': head.stdout.strip(),
        'modified': None if status.returncode != 0 else len(status.stdout.strip()) > 0
    }


def run_record(
    command, types, datasets, global_runs, threads, start, previous=None, revision=None
):
    """
    Return the record of a run, ``run.json``.

    Parameters
    ----------
    command : list of str
        The command line.
    types : list of str
        The test types.
    datasets : list of str
        The names of the datasets planned, in the order they run.
    global_runs : list of str
        The names of the global pytest runs.
    threads : int
        The number of parallel jobs.
    start : datetime.datetime
        When this attempt started.
    previous : dict, optional
        The record of an earlier attempt of the same run.  The run keeps its start, and
        this attempt is added to its attempts.
    revision : dict, optional
        This attempt's PypeIt-test commit (see :func:`source_revision`).

    Returns
    -------
    dict
        The record.
    """
    attempts = [] if previous is None else list(previous.get('attempts', []))
    attempts.append(start.isoformat())
    return {
        'command': list(command), 'test_types': list(types), 'datasets': list(datasets),
        'global_pytest': list(global_runs), 'threads': threads,
        'pypeit_version': pypeit.__version__, 'pypeit_test': revision,
        'start': attempts[0] if previous is None else previous.get('start', attempts[0]),
        'attempts': attempts
    }


def record_differences(previous, types, datasets, revision=None):
    """
    Compare the record of an earlier attempt with the run being resumed.

    Parameters
    ----------
    previous : dict
        The earlier attempt's ``run.json``.
    types : list of str
        This attempt's test types.
    datasets : list of str
        The names of the datasets this attempt plans.
    revision : dict, optional
        This attempt's PypeIt-test commit (see :func:`source_revision`).

    Returns
    -------
    list of str
        What differs; empty if nothing does.  The commits are compared only if both
        are known.
    """
    differences = []
    if previous.get('test_types') != list(types):
        differences.append(
            f'the test types were {", ".join(previous.get("test_types", []))}; now '
            f'{", ".join(types)}'
        )
    before = set(previous.get('datasets', []))
    now = set(datasets)
    if len(now - before) > 0:
        differences.append(f'datasets added: {", ".join(sorted(now - before))}')
    if len(before - now) > 0:
        differences.append(f'datasets dropped: {", ".join(sorted(before - now))}')
    earlier = previous.get('pypeit_test')
    if earlier is not None and revision is not None and earlier['commit'] != revision['commit']:
        differences.append(
            f'PypeIt-test was at commit {earlier["commit"]}; now {revision["commit"]}'
        )
    return differences


def datasets_to_rerun(depends_on, finished):
    """
    Choose the datasets a resumed run reruns.

    A dataset reruns if it hasn't finished, or if a dataset that depends on it reruns:
    its products, which that dataset's vet tests read, were deleted by CLEANUP or lost
    with the pod.  The rule is applied until nothing changes, so a chain of
    dependencies reruns as far as it must.

    Parameters
    ----------
    depends_on : dict
        Maps the name of each dataset planned to the names of the datasets it depends
        on.
    finished : set of str
        The datasets with a ``result.json``.

    Returns
    -------
    set of str
        The datasets to rerun.
    """
    rerun = {name for name in depends_on if name not in finished}
    frontier = list(rerun)
    while len(frontier) > 0:
        name = frontier.pop()
        for dep in depends_on[name]:
            if dep in depends_on and dep not in rerun:
                rerun.add(dep)
                frontier.append(dep)
    return rerun


def parse_time(text):
    """
    Return the :class:`datetime.datetime` of an ISO time, or None for None.
    """
    return None if text is None else datetime.datetime.fromisoformat(text)
