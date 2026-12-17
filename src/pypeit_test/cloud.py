"""
The cloud stages of a dataset's job: FETCH its raw data from a mirror of ``RAW_DATA``,
UPLOAD its logs and results, and CLEANUP its raw data and products.

The stages run only when ``pypeit_test`` is asked for them (``--fetch``, ``--upload``,
``--cleanup``, or ``--cloud``), and they never remove data they didn't create:

- FETCH downloads only the files of a raw directory that aren't already on disk, and it
  never overwrites a file; a file whose size differs from the manifest fails the dataset
  instead.
- Every file and directory FETCH creates is recorded in the run's :class:`Ledger`, and
  CLEANUP deletes only what the ledger lists.  A developer's own ``RAW_DATA`` is
  therefore never reduced.
- UPLOAD sends only logs and results (see :func:`upload_files`), never reduction
  products.

When the stages run, and how shared raw directories and the disk budget are handled, is
decided by :class:`pypeit_test.schedule.Scheduler`.
"""
import concurrent.futures
import json
from pathlib import Path
from pathlib import PurePosixPath
import shutil
import threading

from pypeit import log

from . import mirror
from . import transport


class Ledger:
    """
    The record of what FETCH downloaded in an output directory, kept in
    ``fetched.json`` so that CLEANUP, in this run or a later one, deletes only that.

    The file maps each raw directory to the files and directories FETCH created for
    it, relative to the top of ``RAW_DATA``.  It is safe to use from several threads.

    Parameters
    ----------
    path : pathlib.Path
        The file.
    """

    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        # Held while directories are created or removed, so that one raw directory's
        # CLEANUP can't remove a parent that another's FETCH is filling
        self.dirs_lock = threading.Lock()
        self.data = {}
        if path.is_file():
            try:
                self.data = json.loads(path.read_text())
            except json.JSONDecodeError:
                log.warning(f'Ignoring unreadable {path}')

    def entry(self, raw):
        """
        Return what was fetched for a raw directory.

        Parameters
        ----------
        raw : str
            The raw directory, relative to the top of ``RAW_DATA``.

        Returns
        -------
        dict
            ``{'files': [...], 'dirs': [...]}``, empty lists if nothing was fetched.
        """
        with self.lock:
            entry = self.data.get(raw, {})
            return {'files': list(entry.get('files', [])), 'dirs': list(entry.get('dirs', []))}

    def add(self, raw, files=None, dirs=None):
        """
        Record files and directories created for a raw directory, and save the file.

        Parameters
        ----------
        raw : str
            The raw directory.
        files, dirs : list of str, optional
            The files and directories, relative to the top of ``RAW_DATA``.
        """
        with self.lock:
            entry = self.data.setdefault(raw, {'files': [], 'dirs': []})
            entry['files'] = sorted(set(entry['files']) | set([] if files is None else files))
            entry['dirs'] = sorted(set(entry['dirs']) | set([] if dirs is None else dirs))
            self._save()

    def raw_dirs(self):
        """
        Return the raw directories with something recorded, sorted.
        """
        with self.lock:
            return sorted(self.data)

    def remove(self, raw):
        """
        Forget a raw directory, and save the file.
        """
        with self.lock:
            self.data.pop(raw, None)
            self._save()

    def _save(self):
        """
        Write the file atomically; the caller holds the lock.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + '.tmp')
        tmp.write_text(json.dumps(self.data, indent=2, sort_keys=True) + '\n')
        tmp.replace(self.path)


def missing_bytes(manifest, raw, raw_root):
    """
    Return how many bytes FETCH would download for a raw directory.

    Parameters
    ----------
    manifest : dict
        The mirror's manifest.
    raw : str
        The raw directory, relative to the top of ``RAW_DATA``.
    raw_root : pathlib.Path
        The local ``RAW_DATA``.

    Returns
    -------
    int
        The total size of the directory's files that aren't on disk.
    """
    return sum(
        info['size'] for path, info in mirror.directory_files(manifest, raw).items()
        if not (raw_root / path).exists()
    )


def _created_dirs(raw_root, path):
    """
    Return the directories that must be created, from the top down, to hold a file.

    Parameters
    ----------
    raw_root : pathlib.Path
        The local ``RAW_DATA``, which isn't counted.
    path : str
        The file, relative to ``raw_root``.

    Returns
    -------
    list of str
        The missing directories, relative to ``raw_root``.
    """
    parents = list(PurePosixPath(path).parents)[:-1]
    return [str(p) for p in reversed(parents) if not (raw_root / p).is_dir()]


def fetch_raw(source, manifest, raw, raw_root, ledger, workers=4):
    """
    FETCH a raw directory: download its files that aren't on disk.

    A file already on disk is kept if its size matches the manifest; if it doesn't,
    the file is left alone and reported, and the directory counts as not fetched.
    Each downloaded file is checked against its size and MD5 (see
    :meth:`pypeit_test.transport.Mirror.fetch`), and recorded in the ledger with the
    directories created for it.

    Parameters
    ----------
    source : pypeit_test.transport.Mirror
        The mirror.
    manifest : dict
        The mirror's manifest.
    raw : str
        The raw directory, relative to the top of ``RAW_DATA``.
    raw_root : pathlib.Path
        The local ``RAW_DATA``; it is created if needed.
    ledger : Ledger
        Records what is downloaded.
    workers : int, optional
        The number of files downloaded at once.

    Returns
    -------
    fetched : dict
        The size in bytes of each file downloaded, keyed by its path relative to the
        top of ``RAW_DATA``.
    errors : list of str
        The problems; empty if the directory is complete.
    """
    files = mirror.directory_files(manifest, raw)
    if len(files) == 0:
        return {}, [
            f'The raw directory {raw} is not in the mirror {source}; run tools/mirror_raw_data '
            'mirror to update the mirror'
        ]
    errors = []
    needed = {}
    for path, info in sorted(files.items()):
        local = raw_root / path
        if local.exists():
            if local.stat().st_size != info['size']:
                errors.append(
                    f'{local} differs from the mirror ({local.stat().st_size} bytes, '
                    f'expected {info["size"]}); it was left as it is'
                )
        else:
            needed[path] = info
    if len(errors) > 0 or len(needed) == 0:
        return {}, errors

    raw_root.mkdir(parents=True, exist_ok=True)
    dirs = []
    with ledger.dirs_lock:
        for path in needed:
            for d in _created_dirs(raw_root, path):
                (raw_root / d).mkdir(exist_ok=True)
                dirs.append(d)
        ledger.add(raw, dirs=dirs)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(
                source.fetch, path, raw_root / path, info['size'], info.get('md5')
            ): path
            for path, info in needed.items()
        }
        fetched = []
        for future in concurrent.futures.as_completed(futures):
            try:
                future.result()
                fetched.append(futures[future])
            except transport.TransportError as e:
                errors.append(str(e))
    ledger.add(raw, files=fetched)
    return {path: needed[path]['size'] for path in sorted(fetched)}, errors


def fetch_summary(manifest, raw, fetched):
    """
    Describe what FETCH did for a raw directory, for the log.

    Parameters
    ----------
    manifest : dict
        The mirror's manifest.
    raw : str
        The raw directory, relative to the top of ``RAW_DATA``.
    fetched : dict
        The files downloaded, as returned by :func:`fetch_raw`.

    Returns
    -------
    str
        E.g. ``all 26 file(s) already present`` or
        ``downloaded 24 of 26 file(s) (21.1 MiB)``.
    """
    num_files = len(mirror.directory_files(manifest, raw))
    if len(fetched) == 0:
        return f'all {num_files} file(s) already present'
    nbytes = sum(fetched.values())
    size = f'{nbytes / 2**30:.2f} GiB' if nbytes >= 2**30 else f'{nbytes / 2**20:.1f} MiB'
    return f'downloaded {len(fetched)} of {num_files} file(s) ({size})'


def cleanup_raw(raw, raw_root, ledger):
    """
    CLEANUP a raw directory: delete what FETCH downloaded for it, and nothing else.

    The files in the ledger are deleted, then the directories FETCH created, deepest
    first, if they are empty.  A directory that still holds other files is kept.

    Parameters
    ----------
    raw : str
        The raw directory, relative to the top of ``RAW_DATA``.
    raw_root : pathlib.Path
        The local ``RAW_DATA``.
    ledger : Ledger
        The record of what was downloaded.

    Returns
    -------
    int
        The number of files deleted.
    """
    entry = ledger.entry(raw)
    for path in entry['files']:
        (raw_root / path).unlink(missing_ok=True)
    with ledger.dirs_lock:
        for d in sorted(
            entry['dirs'], key=lambda d: len(PurePosixPath(d).parts), reverse=True
        ):
            directory = raw_root / d
            if directory.is_dir() and not any(directory.iterdir()):
                directory.rmdir()
        ledger.remove(raw)
    return len(entry['files'])


def cleanup_leftovers(needed, raw_root, ledger):
    """
    CLEANUP what an earlier, interrupted run fetched and this run doesn't need.

    Parameters
    ----------
    needed : set of str
        The raw directories this run's jobs read.
    raw_root : pathlib.Path
        The local ``RAW_DATA``.
    ledger : Ledger
        The record of what was downloaded.

    Returns
    -------
    dict
        The number of files deleted for each raw directory cleaned up.
    """
    deleted = {}
    for raw in ledger.raw_dirs():
        if raw not in needed:
            deleted[raw] = cleanup_raw(raw, raw_root, ledger)
    return deleted


def upload_files(workdir):
    """
    Select the files of a dataset's output directory that UPLOAD sends.

    These are the logs and results: the step logs (``logs/``), the pytest logs and
    JUnit files (``pytest/``), ``test_state.json``, the summaries of the software
    environments (``versions.json`` and ``environment.json``; see
    :mod:`pypeit_test.versions`), and every ``*.log`` (the logs PypeIt writes) anywhere
    in the directory.  PypeIt's environment files (``*.env.json``) are summarized in
    ``environment.json`` rather than uploaded one by one.  Reduction products are never
    uploaded.

    Parameters
    ----------
    workdir : pathlib.Path
        The dataset's output directory.

    Returns
    -------
    list of pathlib.Path
        The files, sorted.
    """
    if not workdir.is_dir():
        return []
    files = set()
    for sub in ['logs', 'pytest']:
        if (workdir / sub).is_dir():
            files |= {p for p in (workdir / sub).rglob('*') if p.is_file()}
    for name in ['test_state.json', 'versions.json', 'environment.json']:
        if (workdir / name).is_file():
            files.add(workdir / name)
    files |= {p for p in workdir.rglob('*.log') if p.is_file()}
    return sorted(files)


def upload_dataset(destination, workdir, key):
    """
    UPLOAD a dataset's logs and results.

    Parameters
    ----------
    destination : pypeit_test.transport.Destination
        Where to send them.
    workdir : pathlib.Path
        The dataset's output directory.
    key : str
        The dataset's prefix at the destination, ``<instrument>/<setup>``.

    Returns
    -------
    uploaded : int
        The number of files uploaded.
    errors : list of str
        The files that couldn't be uploaded, with the reasons.

    Notes
    -----
    The dataset's ``result.json`` is uploaded last, and only if every other file was,
    so that its presence at the destination means the upload is complete (see
    :mod:`pypeit_test.results`).
    """
    errors = []
    uploaded = 0
    for path in upload_files(workdir):
        try:
            destination.upload(path, f'{key}/{path.relative_to(workdir).as_posix()}')
            uploaded += 1
        except transport.TransportError as e:
            errors.append(str(e))
    record = workdir / 'result.json'
    if len(errors) == 0 and record.is_file():
        try:
            destination.upload(record, f'{key}/result.json')
            uploaded += 1
        except transport.TransportError as e:
            errors.append(str(e))
    return uploaded, errors


def cleanup_workdir(workdir):
    """
    CLEANUP a dataset's products: delete its output directory.

    Parameters
    ----------
    workdir : pathlib.Path
        The dataset's output directory.
    """
    shutil.rmtree(workdir, ignore_errors=True)


def run_key(path, outputdir):
    """
    Return the key under which a run-level file is uploaded.

    Parameters
    ----------
    path : pathlib.Path
        The file.
    outputdir : pathlib.Path
        The run's output directory.

    Returns
    -------
    str
        The file's path relative to ``outputdir`` if it is inside it, else its name.
    """
    path = Path(path).absolute()
    try:
        return path.relative_to(outputdir).as_posix()
    except ValueError:
        return path.name
