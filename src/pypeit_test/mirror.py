"""
The S3 mirror of ``RAW_DATA``, its manifest, and the ``rclone`` commands that fill the
mirror and a developer's ``RAW_DATA``.

Google Drive holds the authoritative ``RAW_DATA``.  ``tools/mirror_raw_data`` copies it
in one of two ways:

- **mirror mode** syncs it to the S3 mirror, whose files are publicly readable, and then
  writes the mirror's manifest, :data:`MANIFEST_NAME`, at the top of the mirror;
- **local mode** copies it, or only chosen raw directories, to a developer's
  ``RAW_DATA``, through the developer's own ``rclone`` remote.

The bucket serves a public file to anyone, but it refuses to list its contents without
credentials.  The manifest is therefore what tells a download without credentials which
files a raw directory holds.  It lists every file in the mirror, by its path relative to
the top of the mirror, with its size in bytes and its MD5 checksum.  The same manifest
gives the size of each raw directory, for the disk budget of a cloud run, and shows
whether a raw directory has been mirrored at all.

This module needs only the standard library, so the mirror can run in a bare Python
container without PypeIt.
"""
import datetime
import json
from pathlib import Path
from pathlib import PurePosixPath
import subprocess
import urllib.error
import urllib.parse
import urllib.request

MANIFEST_NAME = 'manifest.json'
"""
The name of the manifest file, at the top of the mirror.  Used by the mirror tool, by
the cloud stages that download from the mirror, and by the job generators that check
the mirror before submitting a job.
"""


def build_manifest(listing, source, written=None):
    """
    Build the manifest of the mirror from a listing of its files.

    Parameters
    ----------
    listing : list of dict
        The output of ``rclone lsjson --recursive --files-only --hash`` on the top of
        the mirror: one dictionary per file, with at least ``Path`` and ``Size``, and
        ``Hashes`` when the storage provides them.  Directories (``IsDir``) and the
        manifest itself are left out.
    source : str
        The ``rclone`` path the mirror was synced from, recorded in the manifest.
    written : datetime.datetime, optional
        When the manifest was written.  If None, now, in UTC.

    Returns
    -------
    dict
        The manifest: ``comment``, ``written`` (ISO 8601), ``source``, and ``files``,
        which maps each file's path to its ``size`` in bytes and its ``md5`` (None if the
        storage gave no MD5), sorted by path.

    Raises
    ------
    ValueError
        Raised if an entry of the listing has no ``Path`` or ``Size``, or if a path is
        not a relative path inside the mirror.
    """
    written = datetime.datetime.now(datetime.timezone.utc) if written is None else written
    files = {}
    for entry in listing:
        if entry.get('IsDir', False):
            continue
        if 'Path' not in entry or 'Size' not in entry:
            raise ValueError(f'A listing entry has no Path or Size: {entry}')
        path = entry['Path']
        _check_relative(path)
        if path == MANIFEST_NAME:
            continue
        hashes = entry.get('Hashes', {})
        # rclone names its hashes in lower case; accept upper case as well.
        md5 = hashes.get('md5', hashes.get('MD5'))
        files[path] = {'size': int(entry['Size']), 'md5': md5}
    return {
        'comment': 'Written by tools/mirror_raw_data: every file in the S3 mirror of '
                   'RAW_DATA, by its path relative to the top of the mirror, with its size '
                   'in bytes and its MD5 checksum.',
        'written': written.isoformat(timespec='seconds'),
        'source': source,
        'files': dict(sorted(files.items()))
    }


def _check_relative(path):
    """
    Raise a :class:`ValueError` unless ``path`` is a relative path inside the mirror.
    """
    parts = PurePosixPath(path).parts
    if len(parts) == 0 or PurePosixPath(path).is_absolute() or '..' in parts:
        raise ValueError(f'Not a relative path inside the mirror: "{path}"')


def write_manifest(path, manifest):
    """
    Write a manifest to a file.

    Parameters
    ----------
    path : str or pathlib.Path
        The file to write.
    manifest : dict
        The manifest, as returned by :func:`build_manifest`.
    """
    Path(path).write_text(json.dumps(manifest, indent=1) + '\n')


def parse_manifest(text):
    """
    Parse and check the text of a manifest.

    Parameters
    ----------
    text : str
        The manifest, as JSON.

    Returns
    -------
    dict
        The manifest.

    Raises
    ------
    ValueError
        Raised if the text is not a manifest: invalid JSON, no ``files``, or a file
        without an integer ``size`` or with a path outside the mirror.
    """
    try:
        manifest = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f'The manifest is not valid JSON: {e}') from e
    if not isinstance(manifest, dict) or not isinstance(manifest.get('files'), dict):
        raise ValueError('The manifest has no "files" table')
    for path, info in manifest['files'].items():
        _check_relative(path)
        if not isinstance(info, dict) or not isinstance(info.get('size'), int):
            raise ValueError(f'The manifest gives no size for "{path}"')
    return manifest


def load_manifest(path):
    """
    Read and check a manifest file.

    Parameters
    ----------
    path : str or pathlib.Path
        The file.

    Returns
    -------
    dict
        The manifest.

    Raises
    ------
    ValueError
        Raised if the file is not a manifest (see :func:`parse_manifest`).
    """
    return parse_manifest(Path(path).read_text())


def directory_files(manifest, raw):
    """
    Return the files of one raw directory.

    Parameters
    ----------
    manifest : dict
        The manifest.
    raw : str
        The raw directory, relative to the top of the mirror (e.g.
        ``shane_kast_blue/600_4310_d55``).

    Returns
    -------
    dict
        Maps the path of each file in the directory, or in any directory below it,
        relative to the top of the mirror, to its entry in the manifest.  Empty if the
        directory has not been mirrored.
    """
    prefix = str(PurePosixPath(raw)) + '/'
    return {path: info for path, info in manifest['files'].items() if path.startswith(prefix)}


def directory_size(manifest, raw):
    """
    Return the total size of one raw directory.

    Parameters
    ----------
    manifest : dict
        The manifest.
    raw : str
        The raw directory, relative to the top of the mirror.

    Returns
    -------
    int
        The total size of its files, in bytes; 0 if it has not been mirrored.
    """
    return sum(info['size'] for info in directory_files(manifest, raw).values())


def missing_directories(manifest, raw_dirs):
    """
    Return the raw directories that have no files in the mirror.

    Parameters
    ----------
    manifest : dict
        The manifest.
    raw_dirs : list of str
        The raw directories, relative to the top of the mirror.

    Returns
    -------
    list of str
        Those of ``raw_dirs`` with no files in the manifest, sorted.
    """
    return sorted(raw for raw in set(raw_dirs) if len(directory_files(manifest, raw)) == 0)


def join_remote(remote, path):
    """
    Append a relative path to an ``rclone`` path.

    Parameters
    ----------
    remote : str
        An ``rclone`` path: a local directory, ``remote:``, or ``remote:path``.
    path : str
        The path to append, relative to ``remote``.

    Returns
    -------
    str
        The joined path, e.g. ``gdrive:RAW_DATA/shane_kast_blue`` or
        ``gdrive:shane_kast_blue`` for ``remote = 'gdrive:'``.
    """
    if remote.endswith(':') or remote.endswith('/'):
        return remote + path
    return f'{remote}/{path}'


def public_url(endpoint, dest, path):
    """
    Return the public URL of a file in the mirror.

    Parameters
    ----------
    endpoint : str
        The URL of the S3 service, e.g. ``https://s3-west.nrp-nautilus.io``.
    dest : str
        The ``rclone`` path of the top of the mirror, ``remote:bucket/prefix``; the part
        after the colon is the bucket and prefix.
    path : str
        The file's path, relative to the top of the mirror.

    Returns
    -------
    str
        The URL, with the bucket, prefix and path quoted as needed.

    Raises
    ------
    ValueError
        Raised if ``dest`` has no bucket.
    """
    location = dest.split(':', 1)[-1].strip('/')
    if len(location) == 0:
        raise ValueError(f'The mirror destination "{dest}" names no bucket')
    return f'{endpoint.rstrip("/")}/{urllib.parse.quote(location)}/{urllib.parse.quote(path)}'


def _is_public(url, timeout):
    """
    Return whether a URL answers a request without credentials.
    """
    request = urllib.request.Request(url, method='HEAD')
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError):
        return False


def private_files(manifest, endpoint, dest, timeout=30.):
    """
    Return the files of the mirror that can't be read without credentials.

    A file the mirror uploaded is public, because the ``rclone`` remote sets a
    public-read ACL.  A file that was already in the bucket before the mirror, and that
    the sync left alone because it was unchanged, keeps whatever ACL it had.

    Parameters
    ----------
    manifest : dict
        The manifest.
    endpoint : str
        The URL of the S3 service.
    dest : str
        The ``rclone`` path of the top of the mirror.
    timeout : float, optional
        The time to wait for each answer, in seconds.

    Returns
    -------
    list of str
        The paths, relative to the top of the mirror, of the files that did not answer a
        request without credentials, including the manifest itself if it doesn't.
    """
    return [
        path for path in [MANIFEST_NAME] + list(manifest['files'])
        if not _is_public(public_url(endpoint, dest, path), timeout)
    ]


def rclone_command(
    action, source, dest, config=None, endpoint=None, dry_run=False, options=None
):
    """
    Build an ``rclone`` command line.

    Parameters
    ----------
    action : str
        The ``rclone`` command: ``sync``, ``copy``, ``copyto``, ``lsjson``, ...
    source : str
        The first path.
    dest : str or None
        The second path; None for a command that takes one (e.g. ``lsjson``).
    config : str or pathlib.Path, optional
        The ``rclone`` configuration file; if None, ``rclone``'s default.
    endpoint : str, optional
        The URL of the S3 service, overriding the S3 remote's own (``--s3-endpoint``).
    dry_run : bool, optional
        Only report what would change (``--dry-run``).
    options : list of str, optional
        More options, appended in order.

    Returns
    -------
    list of str
        The command.
    """
    command = ['rclone', action, source] + ([] if dest is None else [dest])
    if config is not None:
        command += ['--config', str(config)]
    if endpoint is not None:
        command += ['--s3-endpoint', endpoint]
    if dry_run:
        command += ['--dry-run']
    return command + ([] if options is None else list(options))


def mirror_commands(source, dest, config=None, endpoint=None, dry_run=False):
    """
    Build the ``rclone`` command that syncs ``RAW_DATA`` to the mirror.

    The sync compares the files by their MD5 checksums, which Google Drive and S3 both
    provide, so a file is copied only if its contents changed.  It never deletes the
    manifest.  Every other file is mirrored as it is on Google Drive, including
    hidden ones (e.g. macOS ``.DS_Store``), so any difference between the two
    stands out.

    Parameters
    ----------
    source : str
        The ``rclone`` path of the authoritative ``RAW_DATA``, e.g. ``gdrive:RAW_DATA``.
    dest : str
        The ``rclone`` path of the top of the mirror, e.g. ``s3:pypeit/RAW_DATA``.
    config, endpoint, dry_run
        As for :func:`rclone_command`.

    Returns
    -------
    list of str
        The command.
    """
    return rclone_command(
        'sync', source, dest, config=config, endpoint=endpoint, dry_run=dry_run,
        options=['--checksum', '--fast-list', '--exclude', f'/{MANIFEST_NAME}',
                 '--stats-one-line', '--stats', '60s', '-v']
    )


def local_commands(remote, dest, raw_dirs=None, sync=False, config=None, dry_run=False):
    """
    Build the ``rclone`` commands that copy ``RAW_DATA`` to a developer's machine.

    Parameters
    ----------
    remote : str
        The ``rclone`` path of ``RAW_DATA`` on the developer's remote, e.g.
        ``mydrive:PypeIt-development-suite/RAW_DATA``.
    dest : str or pathlib.Path
        The local ``RAW_DATA``.
    raw_dirs : list of str, optional
        Copy only these raw directories, relative to ``RAW_DATA``.  If None, copy all of
        it.
    sync : bool, optional
        Use ``rclone sync``, which also deletes the local files that are not on the
        remote, instead of ``rclone copy``, which never deletes anything.  With
        ``raw_dirs``, only files inside those directories can be deleted.
    config : str or pathlib.Path, optional
        The ``rclone`` configuration file; if None, ``rclone``'s default.
    dry_run : bool, optional
        Only report what would change.

    Returns
    -------
    list of list of str
        The commands, one per raw directory (or one for all of ``RAW_DATA``).

    Notes
    -----
    Every command passes ``--modify-window 1s``.  Some local file systems (e.g.
    HFS+) store modification times only to the second, while Google Drive keeps
    milliseconds.  Without the tolerance, ``rclone`` finds every unchanged file
    out of date and resets its modification time on every run.
    """
    action = 'sync' if sync else 'copy'
    common = ['--modify-window', '1s', '-v']
    options = ['--exclude', f'/{MANIFEST_NAME}'] + common
    dest = Path(dest)
    if raw_dirs is None:
        return [
            rclone_command(
                action, remote, str(dest), config=config, dry_run=dry_run, options=options
            )
        ]
    return [
        rclone_command(
            action, join_remote(remote, raw), str(dest / raw), config=config, dry_run=dry_run,
            options=common
        )
        for raw in sorted(set(raw_dirs))
    ]


def list_files(dest, config=None, endpoint=None):
    """
    List the files of the mirror with ``rclone lsjson``.

    Parameters
    ----------
    dest : str
        The ``rclone`` path of the top of the mirror.
    config, endpoint
        As for :func:`rclone_command`.

    Returns
    -------
    list of dict
        The listing, as :func:`build_manifest` takes it.

    Raises
    ------
    subprocess.CalledProcessError
        Raised if ``rclone`` fails.
    """
    command = rclone_command(
        'lsjson', dest, None, config=config, endpoint=endpoint,
        options=['--recursive', '--files-only', '--hash', '--fast-list']
    )
    return json.loads(subprocess.run(command, check=True, capture_output=True, text=True).stdout)
