"""
Tests of the S3 mirror's manifest and commands (:mod:`pypeit_test.mirror`), of
``tools/mirror_raw_data``, with ``rclone`` replaced by a stub, and of
``nautilus/gen_kube_mirror``.
"""
import datetime
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

from pypeit_test import mirror


def _repo_root():
    """
    Return the top-level directory of the repository (see ``conftest._repo_root``).
    """
    return Path(__file__).resolve().parents[3]


LISTING = [
    {'Path': 'shane_kast_blue', 'Size': -1, 'IsDir': True},
    {'Path': 'shane_kast_blue/600_4310_d55/b1.fits.gz', 'Size': 100, 'IsDir': False,
     'Hashes': {'md5': 'aaa'}},
    {'Path': 'shane_kast_blue/600_4310_d55/sub/b2.fits.gz', 'Size': 50, 'IsDir': False,
     'Hashes': {'MD5': 'bbb'}},
    {'Path': 'shane_kast_blue/600_4310_d550/b3.fits.gz', 'Size': 7, 'IsDir': False},
    {'Path': 'keck_deimos/README.docx', 'Size': 3, 'IsDir': False, 'Hashes': {}},
    {'Path': mirror.MANIFEST_NAME, 'Size': 10, 'IsDir': False}
]
"""
A listing of a small mirror, as ``rclone lsjson --recursive --hash`` gives it.  The
setup ``600_4310_d550`` shares a prefix with ``600_4310_d55``, to check that a raw
directory doesn't match another whose name starts with its own.
"""


def test_build_manifest():
    written = datetime.datetime(2026, 12, 14, 12, tzinfo=datetime.timezone.utc)
    manifest = mirror.build_manifest(LISTING, 'gdrive:RAW_DATA', written=written)
    assert manifest['source'] == 'gdrive:RAW_DATA', 'The manifest should record its source'
    assert manifest['written'] == '2026-12-14T12:00:00+00:00', (
        'The manifest should record when it was written'
    )
    assert list(manifest['files']) == sorted(
        e['Path'] for e in LISTING if not e['IsDir'] and e['Path'] != mirror.MANIFEST_NAME
    ), 'The manifest should list every file but itself, sorted, and no directories'
    files = manifest['files']
    assert files['shane_kast_blue/600_4310_d55/b1.fits.gz'] == {'size': 100, 'md5': 'aaa'}, (
        'A file should have its size and lower-case md5'
    )
    assert files['shane_kast_blue/600_4310_d55/sub/b2.fits.gz']['md5'] == 'bbb', (
        'An upper-case MD5 should be accepted'
    )
    assert files['keck_deimos/README.docx']['md5'] is None, (
        'A file without an MD5 should have None'
    )
    assert files['shane_kast_blue/600_4310_d550/b3.fits.gz']['md5'] is None, (
        'A file without hashes should have None'
    )


@pytest.mark.parametrize(
    'entry', [{'Size': 1}, {'Path': 'a/b'}, {'Path': '/a/b', 'Size': 1},
              {'Path': 'a/../b', 'Size': 1}]
)
def test_build_manifest_rejects(entry):
    with pytest.raises(ValueError):
        mirror.build_manifest([entry], 'gdrive:RAW_DATA')


def test_manifest_round_trip(tmp_path):
    manifest = mirror.build_manifest(LISTING, 'gdrive:RAW_DATA')
    path = tmp_path / mirror.MANIFEST_NAME
    mirror.write_manifest(path, manifest)
    assert mirror.load_manifest(path) == manifest, 'A written manifest should read back'


@pytest.mark.parametrize(
    'text, message',
    [('{', 'not valid JSON'), ('[]', 'no "files"'), ('{"files": []}', 'no "files"'),
     ('{"files": {"a/b": {}}}', 'no size'), ('{"files": {"a/b": {"size": "1"}}}', 'no size'),
     ('{"files": {"/a": {"size": 1}}}', 'Not a relative path')]
)
def test_parse_manifest_rejects(text, message):
    with pytest.raises(ValueError, match=message):
        mirror.parse_manifest(text)


def test_directories():
    manifest = mirror.build_manifest(LISTING, 'gdrive:RAW_DATA')
    files = mirror.directory_files(manifest, 'shane_kast_blue/600_4310_d55')
    assert sorted(files) == [
        'shane_kast_blue/600_4310_d55/b1.fits.gz', 'shane_kast_blue/600_4310_d55/sub/b2.fits.gz'
    ], 'A raw directory should have its files, including those in subdirectories, and no '\
       'files of a directory whose name only starts with its own'
    assert mirror.directory_size(manifest, 'shane_kast_blue/600_4310_d55/') == 150, (
        'The size of a raw directory should be the total of its files, with or without a '
        'trailing slash'
    )
    assert mirror.directory_size(manifest, 'shane_kast_red/600_7500_d55') == 0, (
        'A directory that is not mirrored should have size 0'
    )
    assert mirror.missing_directories(
        manifest, ['shane_kast_red/x', 'shane_kast_blue/600_4310_d55', 'shane_kast_red/x',
                   'keck_deimos/a']
    ) == ['keck_deimos/a', 'shane_kast_red/x'], (
        'The directories without files should be listed once, sorted'
    )


@pytest.mark.parametrize(
    'remote, expected',
    [('gdrive:RAW_DATA', 'gdrive:RAW_DATA/a/b'), ('gdrive:', 'gdrive:a/b'),
     ('gdrive:RAW_DATA/', 'gdrive:RAW_DATA/a/b'), ('/data/RAW_DATA', '/data/RAW_DATA/a/b')]
)
def test_join_remote(remote, expected):
    assert mirror.join_remote(remote, 'a/b') == expected, (
        f'Joining a/b to {remote} should give {expected}'
    )


def test_public_url():
    assert mirror.public_url(
        'https://s3.example.org/', 's3:pypeit/RAW_DATA/', 'gemini_gmos/GN HAM/a#1.fits'
    ) == 'https://s3.example.org/pypeit/RAW_DATA/gemini_gmos/GN%20HAM/a%231.fits', (
        'The URL should join the endpoint, bucket, prefix and path, quoted'
    )
    with pytest.raises(ValueError, match='names no bucket'):
        mirror.public_url('https://s3.example.org', 's3:', 'a')


def test_private_files(monkeypatch):
    manifest = mirror.build_manifest(LISTING, 'gdrive:RAW_DATA')
    asked = []

    def fake_is_public(url, timeout):
        asked.append(url)
        return 'README' not in url

    monkeypatch.setattr(mirror, '_is_public', fake_is_public)
    private = mirror.private_files(manifest, 'https://s3.example.org', 's3:pypeit/RAW_DATA')
    assert private == ['keck_deimos/README.docx'], (
        'Only the file that refused a request without credentials should be listed'
    )
    assert len(asked) == len(manifest['files']) + 1, (
        'Every file, and the manifest itself, should be checked'
    )
    assert asked[0] == f'https://s3.example.org/pypeit/RAW_DATA/{mirror.MANIFEST_NAME}', (
        'The manifest should be checked first'
    )


def test_mirror_commands():
    command = mirror.mirror_commands(
        'gdrive:RAW_DATA', 's3:pypeit/RAW_DATA', config='rclone.conf',
        endpoint='http://s3.internal', dry_run=True
    )
    assert command[:4] == ['rclone', 'sync', 'gdrive:RAW_DATA', 's3:pypeit/RAW_DATA'], (
        'The mirror should sync the source to the destination'
    )
    joined = ' '.join(command)
    for option in ['--config rclone.conf', '--s3-endpoint http://s3.internal', '--dry-run',
                   '--checksum', f'--exclude /{mirror.MANIFEST_NAME}']:
        assert option in joined, f'The sync should have {option}'
    excluded = [command[i+1] for i, c in enumerate(command) if c == '--exclude']
    assert excluded == [f'/{mirror.MANIFEST_NAME}'], (
        'The sync should leave out only the manifest, so the mirror matches Google Drive'
    )
    plain = mirror.mirror_commands('gdrive:RAW_DATA', 's3:pypeit/RAW_DATA')
    for option in ['--config', '--s3-endpoint', '--dry-run']:
        assert option not in plain, f'{option} should be given only when asked for'


def test_local_commands(tmp_path):
    commands = mirror.local_commands('mine:RAW_DATA', tmp_path)
    assert len(commands) == 1, 'Without raw directories, one command should copy everything'
    assert commands[0][:4] == ['rclone', 'copy', 'mine:RAW_DATA', str(tmp_path)], (
        'By default the local mode should copy, never sync'
    )
    assert f'/{mirror.MANIFEST_NAME}' in commands[0], (
        'Copying everything should leave out the mirror\'s manifest'
    )

    commands = mirror.local_commands(
        'mine:RAW_DATA', tmp_path, raw_dirs=['b/y', 'a/x', 'b/y'], sync=True, dry_run=True,
        config='my.conf'
    )
    assert [c[:4] for c in commands] == [
        ['rclone', 'sync', 'mine:RAW_DATA/a/x', str(tmp_path / 'a/x')],
        ['rclone', 'sync', 'mine:RAW_DATA/b/y', str(tmp_path / 'b/y')]
    ], 'Each raw directory should be synced once, in sorted order'
    assert all('--dry-run' in c and 'my.conf' in c for c in commands), (
        'Every command should have the dry run and the configuration file'
    )


def test_local_commands_modify_window(tmp_path):
    whole = mirror.local_commands('mine:RAW_DATA', tmp_path)
    some = mirror.local_commands('mine:RAW_DATA', tmp_path, raw_dirs=['a/x', 'b/y'])
    for command in whole + some:
        i = command.index('--modify-window') if '--modify-window' in command else -1
        assert i > 0 and command[i+1] == '1s', (
            'Every local command should allow a 1-second modification-time tolerance, so '
            'that unchanged files on file systems with 1-second times are not updated'
        )


# --- tools/mirror_raw_data, with a stub rclone

STUB = '''\
import json, os, shutil, sys
args = sys.argv[1:]
with open(os.environ['RCLONE_STUB_LOG'], 'a') as f:
    f.write(json.dumps(args) + '\\n')
if args[0] == os.environ.get('RCLONE_STUB_FAIL'):
    sys.exit(3)
if args[0] == 'lsjson':
    print(open(os.environ['RCLONE_STUB_LISTING']).read())
elif args[0] == 'copyto':
    shutil.copy(args[1], os.environ['RCLONE_STUB_COPYTO'])
'''


@pytest.fixture
def stub_rclone(tmp_path, monkeypatch):
    """
    Put a stub ``rclone`` first on the ``PATH``.

    The stub records each call's arguments, prints :data:`LISTING` for ``lsjson``,
    copies the file given to ``copyto`` to ``uploaded_manifest.json``, and fails the
    command named by ``RCLONE_STUB_FAIL``.

    Returns
    -------
    callable
        Returns the recorded calls, each a list of arguments.
    """
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    stub = bin_dir / 'rclone'
    stub.write_text(f'#!{sys.executable}\n{STUB}')
    stub.chmod(0o755)
    log = tmp_path / 'rclone_calls.txt'
    listing = tmp_path / 'listing.json'
    listing.write_text(json.dumps(LISTING))
    monkeypatch.setenv('PATH', f'{bin_dir}{os.pathsep}{os.environ["PATH"]}')
    monkeypatch.setenv('RCLONE_STUB_LOG', str(log))
    monkeypatch.setenv('RCLONE_STUB_LISTING', str(listing))
    monkeypatch.setenv('RCLONE_STUB_COPYTO', str(tmp_path / 'uploaded_manifest.json'))
    monkeypatch.delenv('ENDPOINT_URL', raising=False)
    monkeypatch.delenv('PYPEIT_RAW_DATA_REMOTE', raising=False)

    def calls():
        if not log.is_file():
            return []
        return [json.loads(line) for line in log.read_text().splitlines()]

    return calls


def _run_tool(*args):
    """
    Run ``tools/mirror_raw_data`` with the given arguments.
    """
    return subprocess.run(
        [sys.executable, str(_repo_root() / 'tools' / 'mirror_raw_data'), *args],
        capture_output=True, text=True
    )


def test_tool_mirror(tmp_path, stub_rclone):
    result = _run_tool('mirror', '--endpoint', 'http://s3.internal')
    assert result.returncode == 0, f'The mirror should succeed:\n{result.stderr}'
    calls = stub_rclone()
    assert [c[0] for c in calls] == ['sync', 'lsjson', 'copyto'], (
        'The mirror should sync, list the mirror, and upload the manifest, in that order'
    )
    assert calls[0][1:3] == ['gdrive:RAW_DATA', 's3:pypeit/RAW_DATA'], (
        'The default sync should go from Google Drive to s3:pypeit/RAW_DATA'
    )
    config = str(_repo_root() / 'nautilus' / 'rclone.conf')
    assert all(config in c and 'http://s3.internal' in c for c in calls), (
        'Every call should use the Nautilus configuration and the given endpoint'
    )
    assert calls[2][2] == f's3:pypeit/RAW_DATA/{mirror.MANIFEST_NAME}', (
        'The manifest should be uploaded to the top of the mirror'
    )
    uploaded = mirror.load_manifest(tmp_path / 'uploaded_manifest.json')
    assert len(uploaded['files']) == 4 and uploaded['source'] == 'gdrive:RAW_DATA', (
        'The uploaded manifest should list the four files of the listing'
    )
    assert 'Wrote the manifest: 4 files' in result.stdout, 'The tool should report the manifest'
    assert 'have no MD5' in result.stdout, 'The tool should warn about files without an MD5'


def test_tool_mirror_dry_run(stub_rclone):
    result = _run_tool('mirror', '--dry-run')
    assert result.returncode == 0, f'The dry run should succeed:\n{result.stderr}'
    calls = stub_rclone()
    assert len(calls) == 1 and '--dry-run' in calls[0], (
        'A dry run should only run the sync, with --dry-run, and write no manifest'
    )


@pytest.mark.parametrize('failing, expected', [('sync', ['sync']),
                                                ('lsjson', ['sync', 'lsjson']),
                                                ('copyto', ['sync', 'lsjson', 'copyto'])])
def test_tool_mirror_failure(stub_rclone, monkeypatch, failing, expected):
    monkeypatch.setenv('RCLONE_STUB_FAIL', failing)
    result = _run_tool('mirror')
    assert result.returncode == 1, f'A failed {failing} should fail the mirror'
    assert [c[0] for c in stub_rclone()] == expected, (
        f'Nothing should run after the failed {failing}'
    )


def test_tool_check_public(stub_rclone, tmp_path):
    # The endpoint is a closed local port, so nothing answers: every file is private.
    result = _run_tool('mirror', '--check-public', '--endpoint', 'http://127.0.0.1:9')
    assert result.returncode == 1, 'Files that refuse requests should fail the check'
    assert '5 file(s) can\'t be read without credentials' in result.stderr, (
        'The check should count the four files and the manifest'
    )


def test_tool_local_needs_remote(stub_rclone):
    result = _run_tool('local', '--dest', 'RAW_DATA')
    assert result.returncode == 2, 'The local mode should refuse to run without a remote'
    assert 'PYPEIT_RAW_DATA_REMOTE' in result.stderr, 'The error should say how to give one'
    assert len(stub_rclone()) == 0, 'Nothing should be copied'


def test_tool_local_all(stub_rclone, tmp_path, monkeypatch):
    monkeypatch.setenv('PYPEIT_RAW_DATA_REMOTE', 'mine:RAW_DATA')
    result = _run_tool('local', '--dest', str(tmp_path / 'RAW_DATA'), '--sync')
    assert result.returncode == 0, f'The local copy should succeed:\n{result.stderr}'
    calls = stub_rclone()
    assert [c[:3] for c in calls] == [['sync', 'mine:RAW_DATA', str(tmp_path / 'RAW_DATA')]], (
        'Without a selection, the remote from the environment should be synced as a whole'
    )


def test_tool_local_selection(stub_rclone, fake_test_root):
    result = _run_tool(
        'local', '--remote', 'mine:RAW_DATA', '-s', 'shane_kast_blue/600_4310_d55',
        'p200_ngps_u/1.5_2x3', 'p200_ngps_g/1.5_2x3'
    )
    assert result.returncode == 0, f'The local copy should succeed:\n{result.stderr}'
    raw = fake_test_root / 'RAW_DATA'
    assert [c[:3] for c in stub_rclone()] == [
        ['copy', 'mine:RAW_DATA/p200_ngps/1.5_2x3', str(raw / 'p200_ngps/1.5_2x3')],
        ['copy', 'mine:RAW_DATA/shane_kast_blue/600_4310_d55',
         str(raw / 'shane_kast_blue/600_4310_d55')]
    ], 'Each selected raw directory should be copied once (the NGPS datasets share one) '\
       'into $PYPEIT_TST/RAW_DATA'


def test_tool_local_bad_selection(stub_rclone, fake_test_root):
    result = _run_tool('local', '--remote', 'mine:RAW_DATA', '-s', 'shane_kast_blue/nosuch')
    assert result.returncode == 2, 'An invalid selection should be refused'
    assert len(stub_rclone()) == 0, 'Nothing should be copied'


# --- nautilus/gen_kube_mirror

def _gen_kube_mirror():
    """
    Import ``nautilus/gen_kube_mirror``, which has no ``.py`` extension, as a module.
    """
    path = _repo_root() / 'nautilus' / 'gen_kube_mirror'
    loader = importlib.machinery.SourceFileLoader('gen_kube_mirror', str(path))
    spec = importlib.util.spec_from_loader('gen_kube_mirror', loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_gen_kube_mirror(tmp_path):
    outfile = tmp_path / 'mirror.yaml'
    assert _gen_kube_mirror().main([str(outfile)]) == 0, 'The generator should succeed'
    job = yaml.safe_load(outfile.read_text())
    assert job['metadata']['name'] == 'pypeit-mirror-raw-data', 'The job name should be fixed'
    assert job['spec']['ttlSecondsAfterFinished'] == 86400, (
        'The finished job should be deleted after a day, freeing its name'
    )
    pod = job['spec']['template']['spec']
    assert {v['name'] for v in pod['volumes'] if 'secret' in v} == {
        'prp-s3-credentials', 'devsuite-rawdata'
    }, 'The job should mount the S3 credentials and the Google Drive service account'
    container = pod['containers'][0]
    assert container['image'] == 'docker.io/library/python:3.12', (
        'The default container should be Python 3.12'
    )
    resources = container['resources']
    assert resources['limits'] == resources['requests'], (
        'Nautilus allows limits of at most 1.2 times the requests; they should be equal'
    )
    script = container['args'][0]
    assert ('git clone --branch develop --depth 1 https://github.com/pypeit/PypeIt-test.git'
            in script), 'The job should clone the develop branch of PypeIt-test'
    assert 'tools/mirror_raw_data mirror --check-public' in script, (
        'The job should run the mirror and check that the files are public'
    )
    assert 's3://pypeit/Logs/pypeit-mirror-raw-data-' in script, (
        'The job should upload its output'
    )


def test_gen_kube_mirror_options(tmp_path):
    outfile = tmp_path / 'mirror.yaml'
    _gen_kube_mirror().main([
        str(outfile), '--name', 'Test-Mirror', '--dev_fork', 'https://example.org/t.git', '-d',
        'phase8', '--container', 'python3.11', '--ttl', '60', '--no_check_public', '--dry_run'
    ])
    job = yaml.safe_load(outfile.read_text())
    assert job['metadata']['name'] == 'test-mirror', 'The name should be lower case'
    assert job['spec']['ttlSecondsAfterFinished'] == 60, 'The TTL should be the one given'
    container = job['spec']['template']['spec']['containers'][0]
    assert container['image'] == 'docker.io/library/python:3.11', (
        'The container should be the Python version given'
    )
    script = container['args'][0]
    assert 'git clone --branch phase8 --depth 1 https://example.org/t.git' in script, (
        'The job should clone the given fork and branch'
    )
    assert 'mirror_raw_data mirror --dry-run' in script and '--check-public' not in script, (
        'The job should do a dry run without the public check'
    )
