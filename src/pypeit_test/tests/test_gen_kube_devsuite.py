"""
Tests of ``nautilus/gen_kube_devsuite``, which writes the Kubernetes job that runs
PypeIt-test on Nautilus.

The selection is expanded from the real dataset files (linked into the fake checkout by
the ``fake_test_root`` fixture), and the mirror is a local directory holding only a
manifest.
"""
import datetime
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import re
import shlex

import pytest
import yaml

from pypeit_test import mirror
from pypeit_test import schedule


GIB = 2**30
DATASET = 'shane_kast_blue/600_4310_d55'
SELECTION = ['reduce', '-s', DATASET]
"""
The selection, as ``pypeit_test`` receives it.
"""


def _repo_root():
    """
    Return the top-level directory of the repository (see ``conftest._repo_root``).
    """
    return Path(__file__).resolve().parents[3]


def _gen_kube_devsuite():
    """
    Import ``nautilus/gen_kube_devsuite``, which has no ``.py`` extension, as a module.
    """
    path = _repo_root() / 'nautilus' / 'gen_kube_devsuite'
    loader = importlib.machinery.SourceFileLoader('gen_kube_devsuite', str(path))
    spec = importlib.util.spec_from_loader('gen_kube_devsuite', loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def _write_mirror(directory, sizes):
    """
    Write a mirror's manifest, with one file of the given size in each raw directory.
    """
    listing = [
        {'Path': f'{raw}/a.fits.gz', 'Size': size, 'IsDir': False}
        for raw, size in sizes.items()
    ]
    directory.mkdir(parents=True, exist_ok=True)
    mirror.write_manifest(
        directory / mirror.MANIFEST_NAME, mirror.build_manifest(listing, 'gdrive:RAW_DATA')
    )
    return directory


def _script(job):
    """
    Return the shell script of the job's container, and its ``pypeit_test`` command line.
    """
    container = job['spec']['template']['spec']['containers'][0]
    script = container['args'][0]
    command = [line for line in script.splitlines() if line.startswith('pypeit_test ')]
    assert len(command) == 1, 'The script should run pypeit_test once'
    return script, shlex.split(command[0])


def _option(command, name):
    """
    Return the value given to an option in a command line.
    """
    return command[command.index(name) + 1]


def test_default_job(tmp_path, capsys):
    check = _write_mirror(tmp_path / 'mirror', {DATASET: 5 * GIB})
    # Measured products of 3 GiB, in KiB
    (tmp_path / 'timings.json').write_text(
        json.dumps({'datasets': {DATASET: {'duration': 60., 'disk': 3 * 2**20}}})
    )
    outfile = tmp_path / 'job.yaml'
    status = _gen_kube_devsuite().main(
        ['Test-Job', str(outfile), '--check_mirror', str(check), shlex.join(SELECTION)]
    )
    assert status == 0, 'The generator should succeed'
    job = yaml.safe_load(outfile.read_text())
    assert job['metadata']['name'] == 'test-job', 'The job name should be lower case'
    assert job['spec']['backoffLimit'] == 2, 'A lost pod should be replaced twice by default'
    pod = job['spec']['template']['spec']
    assert pod['restartPolicy'] == 'Never', 'A failed pod should be replaced, not restarted'
    assert [v['name'] for v in pod['volumes']] == ['prp-s3-credentials', 'dshm', 'ephemeral'], (
        'The pod should mount the S3 credentials, shared memory and scratch disk, and no '
        'Google Drive credentials'
    )
    container = pod['containers'][0]
    assert container['image'] == 'docker.io/library/python:3.12', (
        'The default container should be Python 3.12'
    )
    # (5 GiB raw + 3 GiB products + the cache reserve) / 0.9, rounded up to 10 Gi
    request = 10 * -(-(8 * GIB + schedule.CACHE_RESERVE) // (9 * GIB))
    resources = container['resources']
    assert resources['requests']['ephemeral-storage'] == f'{request}Gi', (
        'The disk should be sized from the raw size and the measured products'
    )
    assert resources['limits']['ephemeral-storage'] == f'{request}Gi', (
        'The disk limit should equal the request'
    )
    assert resources['requests']['cpu'] == '8.0' and resources['limits']['cpu'] == '8.25', (
        'The default CPU request and limit should be used'
    )
    assert resources['requests']['memory'] == '128Gi', 'The default memory should be used'

    script, command = _script(job)
    assert 'rclone' not in script and 'gdrive' not in script, (
        'The job should not copy RAW_DATA from Google Drive'
    )
    assert script.splitlines()[-1] == 'echo "pypeit_test exit status: $?"', (
        'The job should end by reporting pypeit_test\'s exit status, so failed tests '
        'don\'t cause a retry'
    )
    assert command[1:4] == SELECTION, 'The selection should be passed to pypeit_test'
    for flag in ['--cloud', '--resume']:
        assert flag in command, f'The run should use {flag}'
    assert _option(command, '--engine') == 'new', 'The run should use the new engine'
    assert _option(command, '-t') == '8', 'The CPU request should set the parallel jobs'
    assert _option(command, '--mirror') == (
        'http://rook-ceph-rgw-nautiluss3.rook/pypeit/RAW_DATA'
    ), 'The run should fetch from the mirror through the in-cluster endpoint'
    assert float(_option(command, '--disk-budget')) == round(0.9 * request, 1), (
        'The disk budget should be 90% of the request'
    )
    prefix = _option(command, '--upload')
    assert re.fullmatch(r's3://pypeit/Reports/test-job-\d{8}T\d{6}Z', prefix) is not None, (
        'The upload prefix should be unique to the job, named after it and the time'
    )
    for flag in ['-v', '--coverage']:
        assert flag not in command, f'{flag} should not be given by default'
    assert f'pypeit_test report --from {prefix}' in capsys.readouterr().out, (
        'The summary should say how to rebuild the report from the uploads'
    )


def test_options(tmp_path):
    outfile = tmp_path / 'job.yaml'
    # --storage with --skip_manifest_check needs no manifest
    status = _gen_kube_devsuite().main([
        'job', str(outfile), '--check_mirror', str(tmp_path / 'missing'),
        '--skip_manifest_check', '--storage', '50,60', '--ncpu', '4', '--ram', '64',
        '--retries', '0', '--container', 'python3.11', '-w', '-v', '--coverage',
        '--dev_fork', 'https://example.org/t.git', '-d', 'phase8', '-p', 'feature',
        shlex.join(SELECTION)
    ])
    assert status == 0, 'The generator should succeed'
    job = yaml.safe_load(outfile.read_text())
    assert job['spec']['backoffLimit'] == 0, 'The retries should set the backoff limit'
    container = job['spec']['template']['spec']['containers'][0]
    assert container['image'] == 'docker.io/library/python:3.11', (
        'The container should be the Python version given'
    )
    resources = container['resources']
    assert resources['requests']['ephemeral-storage'] == '50Gi', 'The disk given is requested'
    assert resources['limits']['ephemeral-storage'] == '60Gi', 'The disk limit given is used'
    assert resources['requests']['cpu'] == resources['limits']['cpu'] == '4.0', (
        'One CPU value should be both the request and the limit'
    )
    script, command = _script(job)
    assert 'git clone --branch phase8 --depth 1 https://example.org/t.git PypeIt-test' in (
        script
    ), 'The PypeIt-test fork and branch given should be cloned'
    assert 'git clone --branch feature --filter=blob:none' in script, (
        'The PypeIt branch given should be cloned with its history and tags, from which '
        'PypeIt takes its version'
    )
    assert 'python -m build --sdist --wheel' in script, 'With -w, PypeIt is built as a wheel'
    assert 'pip install -e ".[dev]"' not in script, 'With -w, PypeIt is not installed editable'
    assert _option(command, '-t') == '4', 'The CPU request should set the parallel jobs'
    assert _option(command, '--disk-budget') == '45.0', 'The budget is 90% of the request'
    assert '-v' in command, '-v should be passed to pypeit_test'
    assert _option(command, '--coverage') == '/tmp/REDUX_OUT/coverage.report', (
        'The coverage report should be written in the output directory, to be uploaded'
    )


def test_missing_raw_directory(tmp_path, capsys):
    check = _write_mirror(tmp_path / 'mirror', {'shane_kast_blue/830_3460_d46': GIB})
    outfile = tmp_path / 'job.yaml'
    generator = _gen_kube_devsuite()
    status = generator.main(
        ['job', str(outfile), '--check_mirror', str(check), shlex.join(SELECTION)]
    )
    assert status == 1, 'A raw directory missing from the mirror should stop the generator'
    assert not outfile.exists(), 'No YAML should be written'
    err = capsys.readouterr().err
    assert DATASET in err and '--skip_manifest_check' in err, (
        'The error should name the missing directory and how to write the YAML anyway'
    )

    status = generator.main(
        ['job', str(outfile), '--check_mirror', str(check), '--skip_manifest_check',
         shlex.join(SELECTION)]
    )
    assert status == 0, 'With --skip_manifest_check, the YAML should be written'
    resources = yaml.safe_load(outfile.read_text())['spec']['template']['spec'][
        'containers'
    ][0]['resources']
    # The default 1 GiB of products (no timings.json) and no raw data
    request = 10 * -(-(GIB + schedule.CACHE_RESERVE) // (9 * GIB))
    assert resources['requests']['ephemeral-storage'] == f'{request}Gi', (
        'The disk should still be sized, counting no raw data for the missing directory'
    )


@pytest.mark.parametrize('options, test_args', [
    (['--ncpu', 'eight'], SELECTION), (['--ram', '1,2,3'], SELECTION),
    (['--storage', 'x'], SELECTION), ([], ['reduce', '-i', 'no_such_instrument'])
])
def test_invalid_arguments(tmp_path, options, test_args):
    check = _write_mirror(tmp_path / 'mirror', {DATASET: GIB})
    outfile = tmp_path / 'job.yaml'
    argv = ['job', str(outfile), '--check_mirror', str(check), *options, shlex.join(test_args)]
    status = _gen_kube_devsuite().main(argv)
    assert status == 1, f'{argv} should stop the generator'
    assert not outfile.exists(), 'No YAML should be written'


def test_unreadable_manifest(tmp_path, capsys):
    outfile = tmp_path / 'job.yaml'
    status = _gen_kube_devsuite().main(
        ['job', str(outfile), '--check_mirror', str(tmp_path / 'missing'), shlex.join(SELECTION)]
    )
    assert status == 1, 'A manifest that can\'t be read should stop the generator'
    assert not outfile.exists(), 'No YAML should be written'


@pytest.mark.parametrize('sizes, threads, expected', [
    # Only the cache reserve: 20 GiB / 0.9, rounded up to 10 Gi
    ({}, 8, 30),
    # The two largest for one parallel job: (10 + 5 + 20) / 0.9 = 38.9
    ({'a': 10 * GIB, 'b': 5 * GIB, 'c': 3 * GIB}, 1, 40),
    # All three for two parallel jobs: (18 + 20) / 0.9 = 42.2
    ({'a': 10 * GIB, 'b': 5 * GIB, 'c': 3 * GIB}, 2, 50)
])
def test_storage_request(sizes, threads, expected):
    assert schedule.CACHE_RESERVE == 20 * GIB, 'The expected values assume a 20 GiB reserve'
    assert _gen_kube_devsuite().storage_request(sizes, threads) == expected, (
        'The request should cover the 2 x threads largest footprints and the cache '
        'reserve, with 10% to spare, rounded up to 10 Gi'
    )


def test_upload_prefix():
    now = datetime.datetime(2026, 12, 17, 9, 5, 3, tzinfo=datetime.UTC)
    assert _gen_kube_devsuite().upload_prefix('My-Job', now=now) == (
        's3://pypeit/Reports/my-job-20261217T090503Z'
    ), 'The prefix should be the lower-case job name and the UTC time'
