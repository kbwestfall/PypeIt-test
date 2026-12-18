"""
The transport of a cloud run: where FETCH downloads raw data from, and where UPLOAD
sends a run's logs and results.

FETCH reads from a mirror of ``RAW_DATA`` that has a manifest (see
:mod:`pypeit_test.mirror`), and UPLOAD writes to a destination.  Each has two
implementations, chosen by the form of the location given on the command line:

- :class:`HttpMirror`, for a URL (the public S3 mirror), and :class:`LocalMirror`, for a
  directory;
- :class:`S3Destination`, for an ``s3://`` prefix, and :class:`LocalDestination`, for a
  directory.

The local implementations need no credentials or network, so the harness tests use them
to exercise the cloud stages.
"""
import hashlib
import http.client
import os
from pathlib import Path
from pathlib import PurePosixPath
import shutil
import subprocess
import urllib.parse
import urllib.request

from . import mirror


class TransportError(Exception):
    """
    Raised when a file can't be fetched or uploaded.
    """
    pass


class Mirror:
    """
    A mirror of ``RAW_DATA``, with its manifest at the top.

    Subclasses provide :meth:`open`; this class reads the manifest and fetches files
    through it.
    """

    def open(self, path):
        """
        Open a file of the mirror for reading.

        Parameters
        ----------
        path : str
            The file's path, relative to the top of the mirror.

        Returns
        -------
        file-like
            The open file, in binary mode; it is a context manager.
        """
        raise NotImplementedError

    def manifest(self):
        """
        Read the mirror's manifest.

        Returns
        -------
        dict
            The manifest (see :func:`pypeit_test.mirror.parse_manifest`).

        Raises
        ------
        TransportError
            Raised if the manifest can't be read or isn't a manifest.
        """
        try:
            with self.open(mirror.MANIFEST_NAME) as f:
                text = f.read().decode('utf-8')
            return mirror.parse_manifest(text)
        except (OSError, ValueError) as e:
            raise TransportError(f'Could not read the manifest of {self}: {e}') from e

    def fetch(self, path, dest, size, md5):
        """
        Download one file, checking it against its manifest entry.

        The file is written to ``<dest>.part`` while its MD5 is computed from the
        stream, and it is renamed to ``dest`` only if its size and MD5 match.  An
        interrupted or bad download therefore never leaves a file under the real name.

        Parameters
        ----------
        path : str
            The file's path, relative to the top of the mirror.
        dest : pathlib.Path
            Where to write it.  Its directory must exist.
        size : int
            The file's size in bytes, from the manifest.
        md5 : str or None
            The file's MD5 checksum, from the manifest; if None, only the size is
            checked.

        Raises
        ------
        TransportError
            Raised if the download fails, or the file doesn't match the manifest.
        """
        part = dest.with_name(dest.name + '.part')
        checksum = hashlib.md5()
        received = 0
        try:
            with self.open(path) as source, part.open('wb') as out:
                while True:
                    chunk = source.read(1024*1024)
                    if len(chunk) == 0:
                        break
                    checksum.update(chunk)
                    received += len(chunk)
                    out.write(chunk)
        except (OSError, http.client.HTTPException) as e:
            part.unlink(missing_ok=True)
            raise TransportError(f'Could not fetch {path} from {self}: {e}') from e
        if received != size or (md5 is not None and checksum.hexdigest() != md5):
            part.unlink(missing_ok=True)
            raise TransportError(
                f'{path} from {self} doesn\'t match the manifest: {received} bytes with MD5 '
                f'{checksum.hexdigest()}, expected {size} bytes with MD5 {md5}'
            )
        part.replace(dest)


class HttpMirror(Mirror):
    """
    A mirror read over HTTP(S), without credentials.

    Parameters
    ----------
    url : str
        The URL of the top of the mirror, e.g.
        ``https://s3-west.nrp-nautilus.io/pypeit/RAW_DATA``.
    timeout : float, optional
        The timeout of each request, in seconds.
    """

    def __init__(self, url, timeout=60.):
        self.url = url.rstrip('/')
        self.timeout = timeout

    def __str__(self):
        return self.url

    def open(self, path):
        """
        Open a file of the mirror for reading (see :meth:`Mirror.open`).
        """
        return urllib.request.urlopen(
            f'{self.url}/{urllib.parse.quote(path)}', timeout=self.timeout
        )


class LocalMirror(Mirror):
    """
    A mirror in a local directory.

    Parameters
    ----------
    directory : str or pathlib.Path
        The top of the mirror.
    """

    def __init__(self, directory):
        self.directory = Path(directory)

    def __str__(self):
        return str(self.directory)

    def open(self, path):
        """
        Open a file of the mirror for reading (see :meth:`Mirror.open`).
        """
        return (self.directory / path).open('rb')


def mirror_from(location):
    """
    Return the mirror at a location.

    Parameters
    ----------
    location : str
        A URL (``http://`` or ``https://``), or a directory.

    Returns
    -------
    Mirror
        :class:`HttpMirror` for a URL, :class:`LocalMirror` otherwise.
    """
    if location.startswith('http://') or location.startswith('https://'):
        return HttpMirror(location)
    return LocalMirror(location)


class Destination:
    """
    Where UPLOAD sends files.  Subclasses provide :meth:`upload` and
    :meth:`download_results`.
    """

    def upload(self, local, key):
        """
        Upload one file.

        Parameters
        ----------
        local : pathlib.Path
            The file.
        key : str
            Its path at the destination, relative to the destination's prefix, with
            ``/`` separators.

        Raises
        ------
        TransportError
            Raised if the upload fails.
        """
        raise NotImplementedError

    def download_results(self, scratch):
        """
        Make the result records at the destination readable locally.

        These are the run's ``run.json``, each dataset's ``result.json`` and each
        global pytest run's ``<name>.result.json`` (see :mod:`pypeit_test.results`).

        Parameters
        ----------
        scratch : pathlib.Path
            An empty directory the records can be downloaded into.

        Returns
        -------
        pathlib.Path
            The directory holding the records, with the destination's layout.

        Raises
        ------
        TransportError
            Raised if the records can't be read.
        """
        raise NotImplementedError


class S3Destination(Destination):
    """
    A prefix in an S3 bucket, written with ``aws s3 cp`` and the credentials that
    ``aws`` finds (in a Nautilus pod, the mounted ``prp-s3-credentials``).

    If the environment sets ``ENDPOINT_URL``, as the Nautilus pods do, it is passed to
    ``aws`` as ``--endpoint-url``; if it doesn't, a failure's message says how to set it.

    Parameters
    ----------
    prefix : str
        The prefix, e.g. ``s3://pypeit/Reports/<run>``.
    """

    def __init__(self, prefix):
        self.prefix = prefix.rstrip('/')

    def __str__(self):
        return self.prefix

    @staticmethod
    def _aws():
        """
        Return the start of every ``aws`` command, with the endpoint if one is set.
        """
        endpoint = os.environ.get('ENDPOINT_URL')
        return ['aws'] + ([] if endpoint is None else ['--endpoint-url', endpoint])

    @staticmethod
    def _failure(message, output):
        """
        Return the message of a failed ``aws`` command.

        If no endpoint is set in the environment (``ENDPOINT_URL``, or ``aws``'s own
        ``AWS_ENDPOINT_URL``), ``aws`` uses Amazon's, unless an ``aws`` profile sets
        one, and rejects credentials for the Nautilus bucket; the message then says how
        to set the endpoint.

        Parameters
        ----------
        message : str
            What failed.
        output : str
            The command's output.

        Returns
        -------
        str
            The message.
        """
        text = f'{message}: {output.strip()}'
        if os.environ.get('ENDPOINT_URL') is None and os.environ.get('AWS_ENDPOINT_URL') is None:
            text += (
                '\nENDPOINT_URL is not set, so aws used its default endpoint (unless an aws '
                'profile sets one).  For the Nautilus bucket, run:\n'
                '    export ENDPOINT_URL=https://s3-west.nrp-nautilus.io'
            )
        return text

    def command(self, local, key):
        """
        Return the ``aws`` command that uploads one file.

        Parameters
        ----------
        local, key
            As for :meth:`Destination.upload`.

        Returns
        -------
        list of str
            The command.
        """
        return self._aws() + [
            's3', 'cp', str(local), f'{self.prefix}/{key}', '--no-progress', '--only-show-errors'
        ]

    def download_command(self, scratch):
        """
        Return the ``aws`` command that downloads the result records.

        Parameters
        ----------
        scratch : pathlib.Path
            As for :meth:`Destination.download_results`.

        Returns
        -------
        list of str
            The command.
        """
        return self._aws() + [
            's3', 'cp', f'{self.prefix}/', str(scratch), '--recursive', '--exclude', '*',
            '--include', 'run.json', '--include', '*result.json', '--no-progress',
            '--only-show-errors'
        ]

    def download_results(self, scratch):
        """
        Download the result records (see :meth:`Destination.download_results`).  A
        prefix with nothing under it gives an empty directory.
        """
        try:
            result = subprocess.run(
                self.download_command(scratch), stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True
            )
        except OSError as e:
            raise TransportError(f'Could not run aws to read {self.prefix}: {e}') from e
        if result.returncode != 0:
            raise TransportError(
                self._failure(f'Could not read the results in {self.prefix}', result.stdout)
            )
        return scratch

    def upload(self, local, key):
        """
        Upload one file (see :meth:`Destination.upload`).
        """
        try:
            result = subprocess.run(
                self.command(local, key), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True
            )
        except OSError as e:
            raise TransportError(f'Could not run aws to upload {local}: {e}') from e
        if result.returncode != 0:
            raise TransportError(
                self._failure(f'Could not upload {local} to {self.prefix}/{key}', result.stdout)
            )


class LocalDestination(Destination):
    """
    A local directory.

    Parameters
    ----------
    directory : str or pathlib.Path
        The directory; it is created as needed.
    """

    def __init__(self, directory):
        self.directory = Path(directory)

    def __str__(self):
        return str(self.directory)

    def upload(self, local, key):
        """
        Copy one file into the directory (see :meth:`Destination.upload`).
        """
        dest = self.directory / PurePosixPath(key)
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(local, dest)
        except OSError as e:
            raise TransportError(f'Could not copy {local} to {dest}: {e}') from e

    def download_results(self, scratch):
        """
        Return the directory itself, which already holds the records (see
        :meth:`Destination.download_results`).
        """
        return self.directory


def destination_from(location):
    """
    Return the upload destination at a location.

    Parameters
    ----------
    location : str
        An ``s3://`` prefix, or a directory.

    Returns
    -------
    Destination
        :class:`S3Destination` for an ``s3://`` prefix, :class:`LocalDestination`
        otherwise.
    """
    if location.startswith('s3://'):
        return S3Destination(location)
    return LocalDestination(location)
