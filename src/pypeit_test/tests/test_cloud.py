"""
Harness tests for the cloud stages: the transports (:mod:`pypeit_test.transport`),
FETCH, UPLOAD and CLEANUP (:mod:`pypeit_test.cloud`), and the scheduler
(:mod:`pypeit_test.schedule`).

They use a local directory, or an HTTP server on localhost, in place of the S3 mirror,
and a stub ``aws`` in place of the real one, so they need no credentials or network.
"""
import datetime
import functools
import hashlib
import http.server
import json
import os
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from pypeit_test import cloud
from pypeit_test import results
from pypeit_test import schedule
from pypeit_test import transport

GIB = 2**30


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def _make_mirror(root, files):
    """
    Write a mirror with the given files (path to text) and its manifest.
    """
    manifest = {'files': {}}
    for path, text in sorted(files.items()):
        _write(root / path, text)
        data = text.encode()
        manifest['files'][path] = {'size': len(data), 'md5': hashlib.md5(data).hexdigest()}
    _write(root / 'manifest.json', json.dumps(manifest))
    return manifest


class CountingMirror(transport.LocalMirror):
    """
    A local mirror that counts the files fetched.
    """

    def __init__(self, directory):
        super().__init__(directory)
        self.fetched = []
        self.count_lock = threading.Lock()

    def fetch(self, path, dest, size, md5):
        with self.count_lock:
            self.fetched.append(path)
        super().fetch(path, dest, size, md5)


# ---------------------------------------------------------------------------------------
# Transports


def test_local_mirror_fetch(tmp_path):
    manifest = _make_mirror(tmp_path / 'mirror', {'inst/setup/a.fits': 'abc'})
    source = transport.LocalMirror(tmp_path / 'mirror')
    assert source.manifest() == manifest, 'the manifest should be read from the mirror'
    dest = tmp_path / 'a.fits'
    info = manifest['files']['inst/setup/a.fits']
    source.fetch('inst/setup/a.fits', dest, info['size'], info['md5'])
    assert dest.read_text() == 'abc', 'the file should be downloaded'
    assert not dest.with_name('a.fits.part').exists(), 'no partial file should be left'


@pytest.mark.parametrize('size, md5', [(3, '0' * 32), (4, None)])
def test_fetch_rejects_a_mismatch(tmp_path, size, md5):
    _make_mirror(tmp_path / 'mirror', {'a.fits': 'abc'})
    source = transport.LocalMirror(tmp_path / 'mirror')
    dest = tmp_path / 'a.fits'
    with pytest.raises(transport.TransportError, match='doesn\'t match the manifest'):
        source.fetch('a.fits', dest, size, md5)
    assert not dest.exists() and not dest.with_name('a.fits.part').exists(), (
        'a file that doesn\'t match the manifest should leave nothing behind'
    )


def test_fetch_failure_leaves_nothing(tmp_path):
    source = transport.LocalMirror(tmp_path / 'mirror')
    dest = tmp_path / 'a.fits'
    with pytest.raises(transport.TransportError, match='Could not fetch'):
        source.fetch('missing.fits', dest, 3, None)
    assert not dest.with_name('a.fits.part').exists(), 'a failed download leaves no part file'


def test_bad_manifest(tmp_path):
    _write(tmp_path / 'mirror' / 'manifest.json', '{"not": "a manifest"}')
    with pytest.raises(transport.TransportError, match='Could not read the manifest'):
        transport.LocalMirror(tmp_path / 'mirror').manifest()
    with pytest.raises(transport.TransportError, match='Could not read the manifest'):
        transport.LocalMirror(tmp_path / 'nowhere').manifest()


@pytest.fixture
def http_mirror(tmp_path):
    """
    Serve a mirror directory over HTTP on localhost, and return its URL and manifest.
    """
    root = tmp_path / 'served'
    manifest = _make_mirror(root, {'inst/setup/with space.fits': 'spaced', 'inst/b.fits': 'b'})
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    handler.log_message = lambda *args: None
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f'http://127.0.0.1:{server.server_address[1]}/', manifest
    server.shutdown()
    server.server_close()


def test_http_mirror(tmp_path, http_mirror):
    url, manifest = http_mirror
    source = transport.mirror_from(url)
    assert isinstance(source, transport.HttpMirror), 'a URL should give an HTTP mirror'
    assert source.manifest() == manifest, 'the manifest should be read over HTTP'
    info = manifest['files']['inst/setup/with space.fits']
    dest = tmp_path / 'spaced.fits'
    source.fetch('inst/setup/with space.fits', dest, info['size'], info['md5'])
    assert dest.read_text() == 'spaced', 'a path with a space should be quoted in the URL'
    with pytest.raises(transport.TransportError, match='Could not fetch'):
        source.fetch('inst/missing.fits', tmp_path / 'm.fits', 1, None)


def test_location_types(tmp_path):
    assert isinstance(transport.mirror_from(str(tmp_path)), transport.LocalMirror), (
        'a directory should give a local mirror'
    )
    assert isinstance(transport.destination_from('s3://b/p'), transport.S3Destination), (
        'an s3:// prefix should give an S3 destination'
    )
    assert isinstance(transport.destination_from(str(tmp_path)), transport.LocalDestination), (
        'a directory should give a local destination'
    )


def test_local_destination(tmp_path):
    local = _write(tmp_path / 'f.log', 'log')
    transport.LocalDestination(tmp_path / 'up').upload(local, 'inst/setup/logs/f.log')
    assert (tmp_path / 'up' / 'inst' / 'setup' / 'logs' / 'f.log').read_text() == 'log', (
        'the file should be copied to its key under the directory'
    )


AWS_STUB = '''\
import json, os, sys
with open(os.environ['AWS_STUB_LOG'], 'a') as f:
    f.write(json.dumps(sys.argv[1:]) + '\\n')
if os.environ.get('AWS_STUB_FAIL') == '1':
    print('access denied')
    sys.exit(1)
'''


@pytest.fixture
def aws_stub(tmp_path, monkeypatch):
    """
    Put a stub ``aws`` on the PATH; return the file it logs its arguments to.
    """
    bin_dir = tmp_path / 'bin'
    _write(bin_dir / 'aws', f'#!{sys.executable}\n{AWS_STUB}').chmod(0o755)
    log_file = tmp_path / 'aws.jsonl'
    monkeypatch.setenv('PATH', f'{bin_dir}{os.pathsep}{os.environ["PATH"]}')
    monkeypatch.setenv('AWS_STUB_LOG', str(log_file))
    monkeypatch.delenv('AWS_STUB_FAIL', raising=False)
    return log_file


def test_s3_destination(tmp_path, monkeypatch, aws_stub):
    local = _write(tmp_path / 'f.log', 'log')
    monkeypatch.delenv('ENDPOINT_URL', raising=False)
    destination = transport.S3Destination('s3://pypeit/Reports/run/')
    destination.upload(local, 'inst/setup/f.log')
    monkeypatch.setenv('ENDPOINT_URL', 'http://s3.internal')
    destination.upload(local, 'f.log')
    calls = [json.loads(line) for line in aws_stub.read_text().splitlines()]
    assert calls[0][:4] == ['s3', 'cp', str(local), 's3://pypeit/Reports/run/inst/setup/f.log'], (
        'the file should be copied to its key under the prefix'
    )
    assert calls[1][:2] == ['--endpoint-url', 'http://s3.internal'], (
        'ENDPOINT_URL should be passed to aws when it is set'
    )
    monkeypatch.setenv('AWS_STUB_FAIL', '1')
    with pytest.raises(transport.TransportError, match='access denied') as error:
        destination.upload(local, 'f.log')
    assert 'export ENDPOINT_URL' not in str(error.value), (
        'with ENDPOINT_URL set, a failure should not suggest setting it'
    )


def test_s3_download_results(tmp_path, monkeypatch, aws_stub):
    monkeypatch.delenv('ENDPOINT_URL', raising=False)
    monkeypatch.delenv('AWS_ENDPOINT_URL', raising=False)
    destination = transport.S3Destination('s3://pypeit/Reports/run/')
    scratch = tmp_path / 'scratch'
    assert destination.download_results(scratch) == scratch, (
        'the records should be read from the scratch directory'
    )
    call = json.loads(aws_stub.read_text().splitlines()[0])
    assert call[:5] == ['s3', 'cp', 's3://pypeit/Reports/run/', str(scratch), '--recursive'], (
        'the whole prefix should be copied recursively into the scratch directory'
    )
    filters = call[5:11]
    assert filters == [
        '--exclude', '*', '--include', 'run.json', '--include', '*result.json'
    ], 'only the result records should be downloaded'
    monkeypatch.setenv('AWS_STUB_FAIL', '1')
    with pytest.raises(transport.TransportError, match='access denied') as error:
        destination.download_results(scratch)
    assert 'export ENDPOINT_URL=https://s3-west.nrp-nautilus.io' in str(error.value), (
        'without an endpoint, a failure should say how to set the Nautilus endpoint'
    )
    monkeypatch.setenv('AWS_ENDPOINT_URL', 'https://s3.example.org')
    with pytest.raises(transport.TransportError) as error:
        destination.download_results(scratch)
    assert 'export ENDPOINT_URL' not in str(error.value), (
        'with aws\'s own AWS_ENDPOINT_URL set, a failure should not suggest ENDPOINT_URL'
    )


def test_local_download_results(tmp_path):
    destination = transport.LocalDestination(tmp_path / 'up')
    assert destination.download_results(tmp_path / 'scratch') == tmp_path / 'up', (
        'a local destination should be read in place'
    )


# ---------------------------------------------------------------------------------------
# FETCH, CLEANUP and UPLOAD


def test_fetch_and_cleanup(tmp_path):
    manifest = _make_mirror(tmp_path / 'mirror', {
        'inst/setup/a.fits': 'a', 'inst/setup/sub/b.fits': 'bb', 'inst/setup/c.fits': 'ccc',
        'inst/other/d.fits': 'd'
    })
    raw_root = tmp_path / 'raw'
    # A developer's file, already present
    _write(raw_root / 'inst' / 'setup' / 'c.fits', 'ccc')
    ledger = cloud.Ledger(tmp_path / 'out' / 'fetched.json')
    source = CountingMirror(tmp_path / 'mirror')

    assert cloud.missing_bytes(manifest, 'inst/setup', raw_root) == 3, (
        'only the files not on disk should count'
    )
    fetched, errors = cloud.fetch_raw(source, manifest, 'inst/setup', raw_root, ledger)
    assert errors == [] and fetched == {'inst/setup/a.fits': 1, 'inst/setup/sub/b.fits': 2}, (
        'the two missing files should be downloaded'
    )
    assert cloud.fetch_summary(manifest, 'inst/setup', fetched) == (
        'downloaded 2 of 3 file(s) (0.0 MiB)'
    ), 'the log should give the files downloaded out of those in the directory'
    fetched, errors = cloud.fetch_raw(source, manifest, 'inst/setup', raw_root, ledger)
    assert errors == [] and fetched == {}, 'a second FETCH should download nothing'
    assert cloud.fetch_summary(manifest, 'inst/setup', fetched) == (
        'all 3 file(s) already present'
    ), 'the log should say when every file is already present'
    assert sorted(source.fetched) == ['inst/setup/a.fits', 'inst/setup/sub/b.fits'], (
        'the file already present should not be downloaded'
    )
    assert not (raw_root / 'inst' / 'other').exists(), 'another directory is not fetched'
    reloaded = cloud.Ledger(tmp_path / 'out' / 'fetched.json').entry('inst/setup')
    assert reloaded == {
        'files': ['inst/setup/a.fits', 'inst/setup/sub/b.fits'], 'dirs': ['inst/setup/sub']
    }, 'the ledger file should record exactly what FETCH created'

    assert cloud.cleanup_raw('inst/setup', raw_root, ledger) == 2, (
        'CLEANUP should delete the two fetched files'
    )
    assert (raw_root / 'inst' / 'setup' / 'c.fits').read_text() == 'ccc', (
        'CLEANUP should never delete a file that was already there'
    )
    assert not (raw_root / 'inst' / 'setup' / 'sub').exists(), (
        'a directory FETCH created should be removed once empty'
    )
    assert ledger.entry('inst/setup') == {'files': [], 'dirs': []}, (
        'the cleaned directory should be dropped from the ledger'
    )


def test_fetch_creates_the_raw_directory(tmp_path):
    manifest = _make_mirror(tmp_path / 'mirror', {'inst/setup/a.fits': 'a'})
    raw_root = tmp_path / 'raw'
    ledger = cloud.Ledger(tmp_path / 'fetched.json')
    cloud.fetch_raw(
        transport.LocalMirror(tmp_path / 'mirror'), manifest, 'inst/setup', raw_root, ledger
    )
    assert ledger.entry('inst/setup')['dirs'] == ['inst', 'inst/setup'], (
        'the directories FETCH created should be recorded, from the top down'
    )
    cloud.cleanup_raw('inst/setup', raw_root, ledger)
    assert raw_root.is_dir() and not any(raw_root.iterdir()), (
        'CLEANUP should remove the directories FETCH created, but not RAW_DATA'
    )


def test_fetch_never_overwrites(tmp_path):
    manifest = _make_mirror(tmp_path / 'mirror', {'inst/setup/a.fits': 'a', 'inst/setup/b': 'b'})
    raw_root = tmp_path / 'raw'
    _write(raw_root / 'inst' / 'setup' / 'a.fits', 'a different file')
    ledger = cloud.Ledger(tmp_path / 'fetched.json')
    source = CountingMirror(tmp_path / 'mirror')
    fetched, errors = cloud.fetch_raw(source, manifest, 'inst/setup', raw_root, ledger)
    assert len(errors) == 1 and 'differs from the mirror' in errors[0], (
        'a local file of the wrong size should be reported'
    )
    assert (raw_root / 'inst' / 'setup' / 'a.fits').read_text() == 'a different file', (
        'the local file should be left as it is'
    )
    assert source.fetched == [] and fetched == {}, 'nothing should be downloaded'


def test_fetch_directory_not_mirrored(tmp_path):
    manifest = _make_mirror(tmp_path / 'mirror', {'inst/setup/a.fits': 'a'})
    _, errors = cloud.fetch_raw(
        transport.LocalMirror(tmp_path / 'mirror'), manifest, 'inst/new', tmp_path / 'raw',
        cloud.Ledger(tmp_path / 'fetched.json')
    )
    assert len(errors) == 1 and 'not in the mirror' in errors[0], (
        'a raw directory missing from the mirror should be reported'
    )
    assert 'tools/mirror_raw_data' in errors[0], 'the error should say how to update the mirror'


def test_fetch_records_only_good_files(tmp_path):
    manifest = _make_mirror(tmp_path / 'mirror', {'inst/setup/a.fits': 'a', 'inst/setup/b': 'b'})
    manifest['files']['inst/setup/b']['md5'] = '0' * 32
    raw_root = tmp_path / 'raw'
    ledger = cloud.Ledger(tmp_path / 'fetched.json')
    fetched, errors = cloud.fetch_raw(
        transport.LocalMirror(tmp_path / 'mirror'), manifest, 'inst/setup', raw_root, ledger
    )
    assert len(errors) == 1 and 'inst/setup/b' in errors[0], 'the bad file should be reported'
    assert ledger.entry('inst/setup')['files'] == ['inst/setup/a.fits'], (
        'only the good file should be recorded'
    )
    assert fetched == {'inst/setup/a.fits': 1}, 'only the good file should be returned'
    assert not (raw_root / 'inst' / 'setup' / 'b').exists(), 'the bad file should not be kept'


def test_upload_files(tmp_path):
    workdir = tmp_path / 'work'
    kept = [
        'logs/reduce.log', 'pytest/vet.xml', 'pytest/vet.log', 'test_state.json',
        'run_pypeit_20261216.log', 'inst_A/pypeit_setup.log', 'versions.json',
        'environment.json'
    ]
    left = [
        'Science/spec1d.fits', 'QA/PNGs/a.png', 'QA/MF_A.html', 'a.pypeit', 'run_pypeit.env.json'
    ]
    for name in kept + left:
        _write(workdir / name, 'x')
    uploaded = [p.relative_to(workdir).as_posix() for p in cloud.upload_files(workdir)]
    assert uploaded == sorted(kept), (
        'only the logs, results and environment summaries should be uploaded, never the '
        'products or the environment files the summaries replace'
    )
    assert cloud.upload_files(tmp_path / 'missing') == [], 'a missing directory has no files'


def test_upload_dataset(tmp_path):
    workdir = tmp_path / 'work'
    _write(workdir / 'logs' / 'reduce.log', 'log')
    _write(workdir / 'test_state.json', '{}')
    uploaded, errors = cloud.upload_dataset(
        transport.LocalDestination(tmp_path / 'up'), workdir, 'inst/setup'
    )
    assert uploaded == 2 and errors == [], 'both files should be uploaded'
    assert (tmp_path / 'up' / 'inst' / 'setup' / 'logs' / 'reduce.log').is_file(), (
        'the files should be uploaded under the dataset\'s name'
    )


class KeyRecorder(transport.LocalDestination):
    """
    A local destination that records the keys in the order they are uploaded, and
    fails for the keys in ``fail``.
    """

    def __init__(self, directory, fail=()):
        super().__init__(directory)
        self.keys = []
        self.fail = fail

    def upload(self, local, key):
        if key in self.fail:
            raise transport.TransportError(f'Could not upload {key}')
        self.keys.append(key)
        super().upload(local, key)


def test_upload_dataset_record_last(tmp_path):
    workdir = tmp_path / 'work'
    _write(workdir / 'logs' / 'reduce.log', 'log')
    _write(workdir / 'test_state.json', '{}')
    _write(workdir / 'result.json', '{}')
    destination = KeyRecorder(tmp_path / 'up')
    uploaded, errors = cloud.upload_dataset(destination, workdir, 'inst/setup')
    assert uploaded == 3 and errors == [], 'every file should be uploaded'
    assert destination.keys[-1] == 'inst/setup/result.json', (
        'result.json should be uploaded last'
    )

    destination = KeyRecorder(tmp_path / 'up2', fail=['inst/setup/test_state.json'])
    uploaded, errors = cloud.upload_dataset(destination, workdir, 'inst/setup')
    assert len(errors) == 1 and uploaded == 1, 'the failed upload should be reported'
    assert not (tmp_path / 'up2' / 'inst' / 'setup' / 'result.json').exists(), (
        'result.json should not be uploaded unless every other file was'
    )


def test_cleanup_leftovers(tmp_path):
    raw_root = tmp_path / 'raw'
    ledger = cloud.Ledger(tmp_path / 'fetched.json')
    for raw in ['inst/old', 'inst/new']:
        _write(raw_root / raw / 'a.fits', 'a')
        ledger.add(raw, files=[f'{raw}/a.fits'], dirs=[raw])
    _write(raw_root / 'inst' / 'mine' / 'a.fits', 'a')
    deleted = cloud.cleanup_leftovers({'inst/new'}, raw_root, ledger)
    assert deleted == {'inst/old': 1}, 'only the raw directory this run doesn\'t need is cleaned'
    assert not (raw_root / 'inst' / 'old').exists(), 'its fetched files should be deleted'
    assert (raw_root / 'inst' / 'new' / 'a.fits').is_file(), (
        'a raw directory this run reads should be kept for its own CLEANUP'
    )
    assert (raw_root / 'inst' / 'mine' / 'a.fits').is_file(), (
        'a file that was never fetched should never be deleted'
    )
    assert ledger.raw_dirs() == ['inst/new'], 'the cleaned directory leaves the ledger'


def test_run_key(tmp_path):
    assert cloud.run_key(tmp_path / 'out' / 'report.txt', tmp_path / 'out') == 'report.txt', (
        'a file in the output directory should keep its relative path'
    )
    assert cloud.run_key(tmp_path / 'elsewhere' / 'perf.csv', tmp_path / 'out') == 'perf.csv', (
        'a file elsewhere should be uploaded under its name'
    )


# ---------------------------------------------------------------------------------------
# The scheduler


def _plan(root, name, depends_on=()):
    """
    A stand-in for a TestPlan, with what the scheduler reads.
    """
    return SimpleNamespace(
        dataset=SimpleNamespace(name=name, depends_on=list(depends_on)),
        context=SimpleNamespace(workdir=root / 'out' / name)
    )


class Recorder:
    """
    Stand-in job functions that record when each job runs and what it found on disk.

    Parameters
    ----------
    raw_root : pathlib.Path
        The local ``RAW_DATA``.
    raw_dirs : dict
        Maps each dataset to the raw directories its job reads.
    duration : float
        How long each job runs, in seconds.
    """

    def __init__(self, raw_root, raw_dirs, duration=0.2):
        self.raw_root = raw_root
        self.raw_dirs = raw_dirs
        self.duration = duration
        self.lock = threading.Lock()
        self.active = 0
        self.max_active = 0
        self.order = []
        self.seen = {}
        self.stopped = {}

    def run_job(self, plan, dependencies):
        name = plan.dataset.name
        with self.lock:
            self.order.append(name)
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        for event in dependencies.values():
            event.wait()
        self.seen[name] = {
            'raw': all(
                any((self.raw_root / r).rglob('*.fits')) for r in self.raw_dirs.get(name, [])
            ),
            'dependency_products': all(
                (plan.context.workdir.parent.parent / d / 'product.fits').is_file()
                for d in plan.dataset.depends_on
            )
        }
        _write(plan.context.workdir / 'product.fits', 'product')
        _write(plan.context.workdir / 'logs' / 'reduce.log', 'log')
        time.sleep(self.duration)
        with self.lock:
            self.active -= 1
        return SimpleNamespace(plan=plan, errors=[])

    def stop_job(self, plan, errors):
        self.stopped[plan.dataset.name] = errors
        return SimpleNamespace(plan=plan, errors=list(errors))


def _stages(tmp_path, files, cleanup=True, destination=None):
    manifest = _make_mirror(tmp_path / 'mirror', files)
    return schedule.CloudStages(
        raw_root=tmp_path / 'raw', source=CountingMirror(tmp_path / 'mirror'),
        manifest=manifest, destination=destination, cleanup=cleanup,
        ledger=cloud.Ledger(tmp_path / 'out' / 'fetched.json')
    )


def test_shared_raw_directory(tmp_path):
    # Like the NGPS datasets: three datasets read one raw directory
    stages = _stages(tmp_path, {'shared/x/a.fits': 'a', 'shared/x/b.fits': 'b'})
    names = ['ngps/u', 'ngps/g', 'ngps/r']
    raw_dirs = {name: ['shared/x'] for name in names}
    recorder = Recorder(stages.raw_root, raw_dirs)
    plans = [_plan(tmp_path, name) for name in names]
    results = schedule.Scheduler(
        plans, recorder.run_job, recorder.stop_job, threads=2, raw_dirs=raw_dirs, stages=stages
    ).run()
    assert [r.plan.dataset.name for r in results] == names, 'results come in the plans\' order'
    assert sorted(stages.source.fetched) == ['shared/x/a.fits', 'shared/x/b.fits'], (
        'a shared raw directory should be fetched once'
    )
    assert all(recorder.seen[name]['raw'] for name in names), (
        'the raw data should stay until the last dataset that reads it has run'
    )
    assert not (stages.raw_root / 'shared').exists(), (
        'the shared directory should be deleted after the last dataset'
    )
    assert not any((tmp_path / 'out' / 'ngps').iterdir()), (
        'every output directory should be deleted'
    )


def test_dependencies_keep_products_and_raw(tmp_path):
    stages = _stages(tmp_path, {'a/x/a.fits': 'a', 'b/x/b.fits': 'b'})
    # inst/b depends on inst/a, and its unit tests read inst/a's raw data
    raw_dirs = {'inst/a': ['a/x'], 'inst/b': ['a/x', 'b/x']}
    recorder = Recorder(stages.raw_root, raw_dirs)
    plans = [_plan(tmp_path, 'inst/a'), _plan(tmp_path, 'inst/b', depends_on=['inst/a'])]
    schedule.Scheduler(
        plans, recorder.run_job, recorder.stop_job, threads=2, raw_dirs=raw_dirs, stages=stages
    ).run()
    assert recorder.seen['inst/b'] == {'raw': True, 'dependency_products': True}, (
        'a dependent should find the raw data and products of the dataset it depends on'
    )
    assert not (tmp_path / 'out' / 'inst' / 'a').exists(), (
        'the products should be deleted once the dependent has finished'
    )
    assert stages.source.fetched.count('a/x/a.fits') == 1, 'shared raw data is fetched once'


def test_no_cleanup_keeps_everything(tmp_path):
    stages = _stages(tmp_path, {'a/x/a.fits': 'a'}, cleanup=False)
    raw_dirs = {'inst/a': ['a/x']}
    recorder = Recorder(stages.raw_root, raw_dirs, duration=0)
    schedule.Scheduler(
        [_plan(tmp_path, 'inst/a')], recorder.run_job, recorder.stop_job, raw_dirs=raw_dirs,
        stages=stages
    ).run()
    assert (stages.raw_root / 'a' / 'x' / 'a.fits').is_file(), 'without CLEANUP, raw data stays'
    assert (tmp_path / 'out' / 'inst' / 'a' / 'product.fits').is_file(), (
        'without CLEANUP, the products stay'
    )


def test_fetch_failure_stops_only_that_job(tmp_path):
    stages = _stages(tmp_path, {'a/x/a.fits': 'a'})
    raw_dirs = {'inst/a': ['a/x'], 'inst/new': ['new/x']}
    recorder = Recorder(stages.raw_root, raw_dirs, duration=0)
    results = schedule.Scheduler(
        [_plan(tmp_path, 'inst/new'), _plan(tmp_path, 'inst/a')], recorder.run_job,
        recorder.stop_job, raw_dirs=raw_dirs, stages=stages
    ).run()
    assert 'not in the mirror' in recorder.stopped['inst/new'][0], (
        'the job whose raw data isn\'t mirrored should be stopped with the reason'
    )
    assert recorder.order == ['inst/a'] and results[1].errors == [], (
        'the other job should still run'
    )


def test_upload_after_each_job(tmp_path, aws_stub, monkeypatch):
    stages = _stages(
        tmp_path, {'a/x/a.fits': 'a'}, destination=transport.LocalDestination(tmp_path / 'up')
    )
    raw_dirs = {'inst/a': ['a/x']}
    recorder = Recorder(stages.raw_root, raw_dirs, duration=0)
    schedule.Scheduler(
        [_plan(tmp_path, 'inst/a')], recorder.run_job, recorder.stop_job, raw_dirs=raw_dirs,
        stages=stages
    ).run()
    assert (tmp_path / 'up' / 'inst' / 'a' / 'logs' / 'reduce.log').is_file(), (
        'the logs should be uploaded before CLEANUP deletes them'
    )
    assert not (tmp_path / 'up' / 'inst' / 'a' / 'product.fits').exists(), (
        'products should never be uploaded'
    )

    # A failed upload is a job error
    monkeypatch.setenv('AWS_STUB_FAIL', '1')
    stages.destination = transport.S3Destination('s3://bucket/run')
    results = schedule.Scheduler(
        [_plan(tmp_path, 'inst/a')], recorder.run_job, recorder.stop_job, raw_dirs=raw_dirs,
        stages=stages
    ).run()
    assert any('UPLOAD failed' in e for e in results[0].errors), (
        'a failed upload should be recorded as an error of the job'
    )


@pytest.mark.parametrize('room, expected', [(5 * GIB, 1), (7 * GIB, 2), (None, 3)])
def test_disk_budget(tmp_path, room, expected):
    names = ['inst/a', 'inst/b', 'inst/c']
    recorder = Recorder(tmp_path / 'raw', {})
    plans = [_plan(tmp_path, name) for name in names]
    # 3 GiB of products each, in the room left beside the cache reserve
    budget = None if room is None else schedule.CACHE_RESERVE + room
    schedule.Scheduler(
        plans, recorder.run_job, recorder.stop_job, threads=3,
        products={name: 3 * GIB for name in names}, budget=budget
    ).run()
    assert recorder.max_active == expected, (
        f'with {room} bytes beside the cache reserve, {expected} job(s) should run at once'
    )
    assert recorder.order == names, 'the jobs should start in the order given'


def test_oversized_job_runs_alone(tmp_path):
    names = ['inst/big', 'inst/a', 'inst/b']
    recorder = Recorder(tmp_path / 'raw', {})
    products = {'inst/big': 30 * GIB, 'inst/a': 1 * GIB, 'inst/b': 1 * GIB}
    stages = schedule.CloudStages(raw_root=tmp_path / 'raw', cleanup=True)
    schedule.Scheduler(
        [_plan(tmp_path, name) for name in names], recorder.run_job, recorder.stop_job,
        threads=3, products=products, budget=schedule.CACHE_RESERVE + 5 * GIB, stages=stages
    ).run()
    assert recorder.order == names, 'the oversized job should still run, in its turn'
    assert recorder.max_active == 2, (
        'it should run alone, and the two small jobs together once it is cleaned up'
    )


# ---------------------------------------------------------------------------------------
# Result records


def test_read_records(tmp_path):
    results.write_record(tmp_path / 'run.json', {'datasets': ['inst/a', 'inst/b']})
    results.write_record(tmp_path / 'inst' / 'a' / 'result.json', {'name': 'inst/a'})
    results.write_record(tmp_path / 'pypeit_tests.result.json', {'name': 'PypeIt tests'})
    _write(tmp_path / 'inst' / 'b' / 'result.json', '{not json')
    run, datasets, global_runs = results.read_records(tmp_path)
    assert run == {'datasets': ['inst/a', 'inst/b']}, 'run.json should be read'
    assert list(datasets) == ['inst/a'], (
        'each readable result.json should be read, keyed by the dataset; an unreadable one '
        'is ignored'
    )
    assert list(global_runs) == ['pypeit_tests'], 'a global run is keyed by its file name'
    assert results.read_records(tmp_path / 'none') == (None, {}, {}), (
        'a directory without records should give none'
    )


def test_datasets_to_rerun():
    depends_on = {'a': [], 'b': ['a'], 'c': ['b', 'elsewhere'], 'd': []}
    rerun = results.datasets_to_rerun(depends_on, finished={'a', 'b', 'd'})
    assert rerun == {'a', 'b', 'c'}, (
        'an unfinished dataset reruns, with the datasets it depends on, as far down the '
        'chain as it goes'
    )
    assert results.datasets_to_rerun(depends_on, finished={'a', 'b', 'c', 'd'}) == set(), (
        'nothing reruns once every dataset has finished'
    )
    assert results.datasets_to_rerun(depends_on, finished={'b', 'c', 'd'}) == {'a'}, (
        'a dependency reruns alone if the datasets that depend on it have finished'
    )


def test_run_record_attempts():
    first = datetime.datetime(2026, 12, 17, 10)
    record = results.run_record(['pypeit_test', 'all'], ['reduce'], ['inst/a'], [], 2, first)
    assert record['start'] == first.isoformat() and record['attempts'] == [first.isoformat()], (
        'the first attempt starts the run'
    )
    second = datetime.datetime(2026, 12, 17, 12)
    resumed = results.run_record(
        ['pypeit_test', 'all'], ['reduce'], ['inst/a'], [], 2, second, previous=record
    )
    assert resumed['start'] == first.isoformat(), 'a resumed run keeps its start'
    assert resumed['attempts'] == [first.isoformat(), second.isoformat()], (
        'each attempt should be recorded'
    )


def test_record_differences():
    previous = {'test_types': ['reduce'], 'datasets': ['inst/a', 'inst/b']}
    assert results.record_differences(previous, ['reduce'], ['inst/b', 'inst/a']) == [], (
        'the same test types and datasets, in any order, should not differ'
    )
    differences = results.record_differences(previous, ['reduce', 'vet'], ['inst/a', 'inst/c'])
    assert len(differences) == 3, 'the test types and the added and dropped datasets differ'
    assert 'datasets added: inst/c' in differences, 'the added dataset should be named'
    assert 'datasets dropped: inst/b' in differences, 'the dropped dataset should be named'


def test_record_differences_commit():
    previous = {
        'test_types': ['reduce'], 'datasets': ['inst/a'],
        'pypeit_test': {'commit': 'aaa', 'modified': False}
    }
    assert results.record_differences(
        previous, ['reduce'], ['inst/a'], revision={'commit': 'aaa', 'modified': True}
    ) == [], 'the same commit should not differ'
    assert results.record_differences(
        previous, ['reduce'], ['inst/a'], revision={'commit': 'bbb', 'modified': False}
    ) == ['PypeIt-test was at commit aaa; now bbb'], 'a different commit should be named'
    assert results.record_differences(previous, ['reduce'], ['inst/a']) == [], (
        'an unknown commit should not be compared'
    )


def _git(directory, *args):
    """
    Run git in a directory, with an identity for commits.
    """
    subprocess.run(
        ['git', '-C', str(directory), '-c', 'user.name=Test', '-c', 'user.email=t@example.org',
         *args], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


def test_source_revision(tmp_path):
    repo = tmp_path / 'repo'
    repo.mkdir()
    assert results.source_revision(repo) is None, 'a directory outside git has no commit'
    _git(repo, 'init', '-q')
    _write(repo / 'a.txt', 'a')
    _git(repo, 'add', 'a.txt')
    _git(repo, 'commit', '-q', '-m', 'first')
    head = subprocess.run(
        ['git', '-C', str(repo), 'rev-parse', 'HEAD'], stdout=subprocess.PIPE, text=True,
        check=True
    ).stdout.strip()
    _write(repo / 'untracked.txt', 'u')
    assert results.source_revision(repo) == {'commit': head, 'modified': False}, (
        'a clean checkout should give its commit; untracked files are not changes'
    )
    _write(repo / 'a.txt', 'changed')
    assert results.source_revision(repo) == {'commit': head, 'modified': True}, (
        'a changed tracked file should be reported'
    )
    record = results.run_record(
        ['pypeit_test'], ['reduce'], [], [], 1, datetime.datetime(2026, 12, 18),
        revision=results.source_revision(repo)
    )
    assert record['pypeit_test']['commit'] == head, 'run.json should record the commit'
