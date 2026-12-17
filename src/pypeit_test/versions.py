"""
Collect the software environments recorded by the PypeIt scripts a run used.

Each PypeIt script records its environment when it starts (see PypeIt's
``pypeit/pkg/environment.py`` and its documentation page, "Recording the software
environment"):

- one log line that starts with ``PYPEIT_DEPENDENCIES v1`` and ends with the explicit
  dependencies as JSON (the Python, platform and PypeIt versions, and the installed
  version of each dependency PypeIt declares); the harness's step logs capture it from
  each script's console output;
- with a log file, the full environment (every installed package) in
  ``<log file stem>.env.json``.

This module reads them back, without importing PypeIt's own module (so it works with any
PypeIt version), and writes two summaries:

- ``versions.json``: each distinct set of explicit dependencies, once, with the sources
  (datasets) that ran with it, and the sources whose logs hold no dependency line
  (``unknown``: logs from a PypeIt version that doesn't record it);
- ``environment.json``: each distinct full environment, once, with its sources.

A source is a dataset (``<instrument>/<setup>``): the nearest directory above a file
that holds a ``test_state.json`` or ``result.json``, relative to the directory scanned;
otherwise the file's own directory.  Each summary is::

    {"format": 1, "environments": [{"dependencies": {...}, "sources": [...]}, ...],
     "unknown": [...]}

with ``environment`` in place of ``dependencies`` (and no ``unknown``) in
``environment.json``.  The time an environment file was written is left out, so that
identical environments compare equal.
"""
import argparse
import json
from pathlib import Path

MARKER = 'PYPEIT_DEPENDENCIES v'
"""
The start of PypeIt's dependency line, up to its format version.
"""


def parse_dependencies_line(line):
    """
    Read the explicit dependencies from a log line.

    Parameters
    ----------
    line : str
        The line; the marker may be preceded by anything (the logger's prefix).

    Returns
    -------
    dict or None
        The dependencies, or None if the line doesn't hold them.
    """
    start = line.find(MARKER)
    if start < 0:
        return None
    rest = line[start + len(MARKER):]
    brace = rest.find('{')
    if brace < 0:
        return None
    try:
        return json.loads(rest[brace:])
    except json.JSONDecodeError:
        return None


def read_log(path):
    """
    Return the explicit dependencies recorded in a log file, in the order found.
    """
    found = []
    with Path(path).open(errors='replace') as f:
        for line in f:
            if MARKER in line:
                deps = parse_dependencies_line(line)
                if deps is not None:
                    found.append(deps)
    return found


def read_environment_file(path):
    """
    Return the full environment in a ``.env.json`` file, without the time it was
    written, or None if the file can't be read.
    """
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError):
        return None
    data.pop('created', None)
    return data


def _key(data):
    """
    Return a key that is equal for equal JSON objects.
    """
    return json.dumps(data, sort_keys=True)


def _source(path, directory, name):
    """
    Return the source a file is credited to (see the module docstring).
    """
    if name is not None:
        return name
    parent = path.parent
    while parent != directory and directory in parent.parents:
        if (parent / 'test_state.json').is_file() or (parent / 'result.json').is_file():
            return parent.relative_to(directory).as_posix()
        parent = parent.parent
    return path.parent.relative_to(directory).as_posix()


def _is_script_log(path, directory):
    """
    Return True if a ``.log`` file can hold a PypeIt script's output: not a pytest log,
    and not the harness's own run log.
    """
    relative = path.relative_to(directory)
    return 'pytest' not in relative.parts[:-1] and path.name != 'pypeit_test.log'


def _record(groups, field, unknown=None):
    """
    Build a summary from ``{key: (data, set of sources)}``.
    """
    environments = [
        {field: data, 'sources': sorted(sources)}
        for data, sources in sorted(groups.values(), key=lambda v: sorted(v[1]))
    ]
    record = {'format': 1, 'environments': environments}
    if unknown is not None:
        record['unknown'] = sorted(unknown)
    return record


def _add(groups, data, sources):
    """
    Add an environment and its sources to ``{key: (data, set of sources)}``.
    """
    key = _key(data)
    if key not in groups:
        groups[key] = (data, set())
    groups[key][1].update(sources)


def merge(records):
    """
    Merge summaries of the same kind.

    Parameters
    ----------
    records : list of dict
        Summaries, all ``versions.json`` or all ``environment.json`` records.

    Returns
    -------
    dict
        The merged summary: each distinct environment once, with every source that
        recorded it.  A source is ``unknown`` only if no summary has an environment for
        it.
    """
    groups = {}
    unknown = set()
    field = 'dependencies'
    has_unknown = False
    for record in records:
        if 'unknown' in record:
            has_unknown = True
            unknown.update(record['unknown'])
        for entry in record.get('environments', []):
            field = 'dependencies' if 'dependencies' in entry else 'environment'
            _add(groups, entry[field], entry['sources'])
    known = {s for _, sources in groups.values() for s in sources}
    return _record(groups, field, unknown=(unknown - known) if has_unknown else None)


def collect(directory, name=None):
    """
    Collect the environments recorded in a directory tree.

    A directory below the top that already holds a ``versions.json`` or
    ``environment.json`` (e.g. a dataset's directory in an upload) contributes that
    summary, and its own logs and environment files aren't read again.

    Parameters
    ----------
    directory : pathlib.Path
        The top of the tree.
    name : str, optional
        Credit everything to this source (e.g. a dataset's name, for its output
        directory), instead of finding each file's source.

    Returns
    -------
    versions : dict
        The ``versions.json`` summary.
    environment : dict
        The ``environment.json`` summary.
    """
    directory = Path(directory).absolute()
    summarized = {
        p.parent for p in directory.rglob('*.json')
        if p.name in ['versions.json', 'environment.json'] and p.parent != directory
    }
    versions_records = [
        json.loads(p.read_text()) for d in sorted(summarized) for p in [d / 'versions.json']
        if p.is_file()
    ]
    environment_records = [
        json.loads(p.read_text()) for d in sorted(summarized) for p in [d / 'environment.json']
        if p.is_file()
    ]

    deps = {}
    envs = {}
    logged = set()
    for path in sorted(directory.rglob('*.log')):
        if any(d == path.parent or d in path.parents for d in summarized):
            continue
        if not path.is_file() or not _is_script_log(path, directory):
            continue
        source = _source(path, directory, name)
        logged.add(source)
        for found in read_log(path):
            _add(deps, found, [source])
    for path in sorted(directory.rglob('*.env.json')):
        if any(d == path.parent or d in path.parents for d in summarized):
            continue
        data = read_environment_file(path)
        if data is not None:
            _add(envs, data, [_source(path, directory, name)])
    known = {s for _, sources in deps.values() for s in sources}
    versions = merge(versions_records + [_record(deps, 'dependencies', unknown=logged - known)])
    environment = merge(environment_records + [_record(envs, 'environment')])
    return versions, environment


def write(directory, versions, environment):
    """
    Write ``versions.json`` and ``environment.json`` to a directory.

    Parameters
    ----------
    directory : pathlib.Path
        The directory; created if needed.
    versions, environment : dict
        The summaries.

    Returns
    -------
    list of pathlib.Path
        The two files.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    files = [directory / 'versions.json', directory / 'environment.json']
    for path, data in zip(files, [versions, environment]):
        path.write_text(json.dumps(data, indent=2) + '\n')
    return files


def _flatten(dependencies):
    """
    Return every version in a set of explicit dependencies, keyed by package (with
    Python, the platform and PypeIt), for comparing environments.
    """
    flat = {
        'Python': dependencies.get('python'), 'platform': dependencies.get('platform'),
        'PypeIt': dependencies.get('pypeit')
    }
    flat.update(dependencies.get('dependencies', {}))
    flat.update({k: v.get('version') for k, v in dependencies.get('optional', {}).items()})
    return flat


def summary_lines(versions):
    """
    Describe a ``versions.json`` summary for a report.

    Parameters
    ----------
    versions : dict
        The summary.

    Returns
    -------
    list of str
        One line for a single environment; for several, a warning naming each package
        whose version differs and the sources with each version; a line for the
        sources with no record.
    """
    environments = versions.get('environments', [])
    unknown = versions.get('unknown', [])
    lines = []
    if len(environments) == 0:
        lines.append('Software environments: none recorded')
    elif len(environments) == 1:
        deps = environments[0]['dependencies']
        lines.append(
            f'Software environments: 1 (PypeIt {deps.get("pypeit")}, Python '
            f'{deps.get("python")}, {deps.get("platform")})'
        )
    else:
        lines.append(
            f'WARNING: Software environments: {len(environments)}; the datasets did not all '
            'run with the same software.  Differences:'
        )
        flats = [(_flatten(e['dependencies']), e['sources']) for e in environments]
        names = sorted({n for flat, _ in flats for n in flat}, key=str.lower)
        for package in names:
            values = {}
            for flat, sources in flats:
                values.setdefault(str(flat.get(package)), []).extend(sources)
            if len(values) > 1:
                described = '; '.join(
                    f'{value} ({", ".join(sorted(sources))})'
                    for value, sources in sorted(values.items())
                )
                lines.append(f'    {package}: {described}')
    if len(unknown) > 0:
        lines.append(
            f'No dependencies recorded (an older PypeIt?) for {len(unknown)} source(s): '
            + ', '.join(unknown)
        )
    return lines


def parser(options=None):
    """
    Parse the command line of ``pypeit_test versions``.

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
        prog='pypeit_test versions',
        description='Collect the software environments recorded by the PypeIt scripts in '
                    'a directory tree (a run\'s output directory, or its uploaded or '
                    'downloaded results) into versions.json and environment.json, and '
                    'report whether every dataset ran with the same software.'
    )
    p.add_argument('directory', help='The top of the tree.')
    p.add_argument(
        '-o', '--outputdir', default=None,
        help='Where to write versions.json and environment.json; the directory itself by '
             'default.'
    )
    return p.parse_args(options)


def main(options=None):
    """
    Run ``pypeit_test versions``.

    Parameters
    ----------
    options : list of str, optional
        The arguments; defaults to the command line.

    Returns
    -------
    int
        0, 1 if the directory doesn't exist, or 2 if the datasets ran with more than
        one environment.
    """
    args = parser(options)
    directory = Path(args.directory)
    if not directory.is_dir():
        print(f'ERROR: No directory: {directory}')
        return 1
    versions, environment = collect(directory)
    outputdir = directory if args.outputdir is None else Path(args.outputdir)
    files = write(outputdir, versions, environment)
    print('\n'.join(summary_lines(versions)))
    print(f'Wrote {files[0]} and {files[1]}')
    return 2 if len(versions['environments']) > 1 else 0
