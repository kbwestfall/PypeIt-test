"""
Write the Kubernetes job that runs PypeIt-test on Nautilus (``pypeit_test kube devsuite``).

The job installs PypeIt and PypeIt-test from git and runs the new engine with the cloud
stages (see "Cloud stages" in the README): each dataset's raw data is fetched from the
S3 mirror of ``RAW_DATA`` just before it runs, its logs and results are uploaded as soon
as it finishes, and its raw data and products are deleted once nothing else needs them.
Everything is uploaded under one prefix per job, ``s3://pypeit/Reports/<name>-<UTC
time>/``, fixed when the YAML is written.

Before writing the YAML, the script expands the job's selection locally (as
``pypeit_test plan`` does) and:

- checks that every raw directory the job reads is in the mirror's manifest, and stops
  if one isn't (``--skip_manifest_check`` to write the YAML anyway);
- sizes the pod's disk: the sum of the footprints of the ``2 x threads`` largest
  datasets (enough for those running and those fetched ahead), each its raw size from
  the manifest plus its product disk use from ``timings.json``, plus the PypeIt cache
  reserve, divided by 0.9 and rounded up to 10 Gi, with a minimum of 20 Gi.  The run's
  ``--disk-budget`` is 90% of the request, leaving room for the installed software.

The selection is read from the local checkout's dataset files, which should match the
branch the job clones.

If the pod is lost (evicted, preempted, or its node fails), Kubernetes starts a new pod,
up to ``--retries`` times, and the run resumes (``--resume``), skipping the datasets
already uploaded.  The job doesn't return ``pypeit_test``'s exit status, which counts
the failed tests, so failures, which are in the report, don't cause a retry.
"""
import argparse
import datetime
import math
from pathlib import Path
import shlex
import sys

import yaml

from pypeit_test import engine
from pypeit_test import mirror
from pypeit_test import runner
from pypeit_test import schedule
from pypeit_test import timings
from pypeit_test import transport


def parse_args(argv):
    """
    Parse the command-line arguments.

    Parameters
    ----------
    argv : list of str
        The arguments that follow ``pypeit_test kube devsuite``.

    Returns
    -------
    argparse.Namespace
        The parsed arguments.
    """
    parser = argparse.ArgumentParser(
        prog='pypeit_test kube devsuite', formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        description='Write the Kubernetes job that runs PypeIt-test on Nautilus, fetching '
                    'each dataset\'s raw data from the S3 mirror and uploading its results.'
    )
    parser.add_argument(
        'name', type=str,
        help='The name of the job (lower-case letters, digits, "-" and ".").'
    )
    parser.add_argument('outfile', type=str, help='The YAML file to write.')
    parser.add_argument(
        '--pypeit_fork', type=str, default='https://github.com/pypeit/PypeIt.git',
        help='The repository of PypeIt to clone.'
    )
    parser.add_argument(
        '-p', '--pypeit_branch', type=str, default='develop',
        help='The branch of PypeIt to test.'
    )
    parser.add_argument(
        '--dev_fork', type=str, default='https://github.com/pypeit/PypeIt-test.git',
        help='The repository of PypeIt-test to clone.  Until the cut-over, give the '
             'temporary repository.'
    )
    parser.add_argument(
        '-d', '--dev_branch', type=str, default='develop',
        help='The branch of PypeIt-test to clone.'
    )
    parser.add_argument(
        '-w', '--from_wheel', default=False, action='store_true',
        help='Build a PypeIt wheel and install PypeIt from it, as a user installing from '
             'PyPI would, instead of installing it from git in editable mode.'
    )
    parser.add_argument(
        '-v', '--verbose', default=False, action='store_true',
        help='Pass -v to pypeit_test, for more detail in its output.'
    )
    parser.add_argument(
        '--ncpu', type=str, default='8,8.25',
        help='The CPUs to request, and optionally the limit after a comma (at most 1.2 '
             'times the request).  The request, rounded down, is the number of parallel '
             'jobs.'
    )
    parser.add_argument(
        '--ram', type=str, default='128,150',
        help='The memory to request, in Gi, and optionally the limit after a comma.'
    )
    parser.add_argument(
        '--storage', type=str, default=None,
        help='The disk to request, in Gi, and optionally the limit after a comma.  By '
             'default it is sized from the selected datasets\' measured disk use.'
    )
    parser.add_argument(
        '--coverage', default=False, action='store_true',
        help='Collect code coverage, and upload the coverage report.'
    )
    parser.add_argument(
        '--container', type=str, default='python3.12',
        help='The container: "python3.X" for that Python version from Docker Hub, or the '
             'full path of another image.'
    )
    parser.add_argument(
        '--retries', type=int, default=2,
        help='How many times Kubernetes starts a new pod if the pod is lost; the run '
             'resumes where it stopped.'
    )
    parser.add_argument(
        '--mirror', type=str, default='http://rook-ceph-rgw-nautiluss3.rook/pypeit/RAW_DATA',
        help='The mirror of RAW_DATA the job fetches from, as seen inside the cluster.'
    )
    parser.add_argument(
        '--check_mirror', type=str, default='https://s3-west.nrp-nautilus.io/pypeit/RAW_DATA',
        help='The mirror whose manifest is read here, to check and size the job: a URL or '
             'a directory.'
    )
    parser.add_argument(
        '--skip_manifest_check', default=False, action='store_true',
        help='Write the YAML even if raw directories the job reads are not in the mirror.'
    )
    parser.add_argument(
        'test_args', type=str, nargs='*', default=['all'],
        help='The arguments for pypeit_test: the test types and any selection, e.g. '
             '"reduce vet -i shane_kast_blue" (in quotes).'
    )
    # Unlike parse_args, parse_intermixed_args takes test_args after options on Python 3.11
    return parser.parse_intermixed_args(argv)


def parse_resource_list(arg_list, arg_type, arg_name):
    """
    Parse the request and limit of a resource.

    Parameters
    ----------
    arg_list : str
        One value, used for both, or two separated by a comma: the request and the
        limit.
    arg_type : callable
        Converts one value, e.g. :class:`int`.
    arg_name : str
        The resource's option, for error messages.

    Returns
    -------
    request, limit
        The values.

    Raises
    ------
    ValueError
        Raised if a value can't be converted or there are more than two.
    """
    values = arg_list.split(',')
    if len(values) > 2:
        raise ValueError(f'--{arg_name} takes one value or two separated by a comma')
    try:
        parsed = [arg_type(v) for v in values]
    except ValueError as e:
        raise ValueError(f'Invalid value for --{arg_name}: {arg_list}: {e}') from e
    return parsed[0], parsed[-1]


def selection(test_args):
    """
    Expand the job's selection, as ``pypeit_test plan`` would.

    Parameters
    ----------
    test_args : list of str
        The arguments for ``pypeit_test``.

    Returns
    -------
    dict
        Maps each planned dataset's name to the raw directories its job reads.

    Raises
    ------
    pypeit_test.engine.SelectionError, pypeit_test.engine.PlanError
        Raised if the selection is invalid.
    """
    pargs = runner.parser(['plan'] + test_args)
    _, registered, plans, _ = engine.load_selection(pargs, Path('/tmp/REDUX_OUT'))
    by_name = {dataset.name: dataset for dataset in registered}
    return {plan.dataset.name: engine.raw_dirs_read(plan, by_name) for plan in plans}


def footprints(raw_dirs, manifest, reference):
    """
    Return each dataset's disk footprint: its raw size and its product disk use.

    Parameters
    ----------
    raw_dirs : dict
        Maps each dataset to the raw directories its job reads (see :func:`selection`).
    manifest : dict
        The mirror's manifest.
    reference : dict
        The authoritative timings.

    Returns
    -------
    dict
        Maps each dataset to its footprint, in bytes.
    """
    products = engine.product_footprints(list(raw_dirs), reference)
    return {
        name: products[name] + sum(mirror.directory_size(manifest, raw) for raw in raws)
        for name, raws in raw_dirs.items()
    }


def storage_request(sizes, threads):
    """
    Size the pod's disk request (see the module docstring).

    Parameters
    ----------
    sizes : dict
        Each dataset's footprint, in bytes.
    threads : int
        The number of parallel jobs.

    Returns
    -------
    int
        The request, in Gi.
    """
    largest = sorted(sizes.values(), reverse=True)[:2 * threads]
    need = (sum(largest) + schedule.CACHE_RESERVE) / 0.9 / 2**30
    return max(20, 10 * math.ceil(need / 10))


def upload_prefix(name, now=None):
    """
    Return the job's upload prefix.

    Parameters
    ----------
    name : str
        The job's name.
    now : datetime.datetime, optional
        The time to put in the prefix; the current UTC time by default.

    Returns
    -------
    str
        ``s3://pypeit/Reports/<name>-<UTC time>``.
    """
    now = datetime.datetime.now(datetime.UTC) if now is None else now
    return f's3://pypeit/Reports/{name.lower()}-{now.strftime("%Y%m%dT%H%M%SZ")}'


def job_script(args, threads, prefix, budget):
    """
    Return the shell script the job's container runs.

    Parameters
    ----------
    args : argparse.Namespace
        The parsed arguments.
    threads : int
        The number of parallel jobs.
    prefix : str
        The upload prefix.
    budget : float
        The disk budget, in GiB.

    Returns
    -------
    str
        The script, for ``/bin/bash -c``.
    """
    if args.from_wheel:
        install = [
            'pip install build || exit 1',
            'python -m build --sdist --wheel || exit 1',
            'whl_file=(dist/pypeit*.whl)',
            'pip install "${whl_file}[dev]" || exit 1'
        ]
    else:
        install = ['pip install -e ".[dev]" || exit 1']
    test_args = shlex.split(' '.join(args.test_args))
    run = [
        'pypeit_test', *test_args, '-t', str(threads), '--engine', 'new', '--cloud',
        '--resume', '--upload', prefix, '--mirror', args.mirror, '--disk-budget', str(budget),
        '-o', '/tmp/REDUX_OUT', '--csv', '/tmp/REDUX_OUT/performance.csv'
    ]
    if args.verbose:
        run.append('-v')
    if args.coverage:
        run += ['--coverage', '/tmp/REDUX_OUT/coverage.report']
    lines = [
        'apt-get -y update && apt-get -y install git awscli build-essential qtbase5-dev '
        '|| exit 1',
        'cd /tmp',
        # PypeIt's version comes from its git tags, which a shallow clone lacks
        f'git clone --branch {args.pypeit_branch} --filter=blob:none {args.pypeit_fork} '
        'PypeIt || exit 1',
        'cd PypeIt',
        *install,
        'cd /tmp',
        f'git clone --branch {args.dev_branch} --depth 1 {args.dev_fork} PypeIt-test '
        '|| exit 1',
        'cd PypeIt-test',
        'pip install -e . || exit 1',
        'source tools/source_headless_test.sh',
        shlex.join(run),
        # The failed tests are in the report; only a lost pod should start another
        'echo "pypeit_test exit status: $?"'
    ]
    return '\n'.join(lines) + '\n'


def job(args, threads, prefix, budget, storage):
    """
    Build the Kubernetes job.

    Parameters
    ----------
    args : argparse.Namespace
        The parsed arguments.
    threads, prefix, budget
        As for :func:`job_script`.
    storage : tuple of int
        The disk request and limit, in Gi.

    Returns
    -------
    dict
        The job, ready to write as YAML.
    """
    cpu = parse_resource_list(args.ncpu, float, 'ncpu')
    ram = parse_resource_list(args.ram, int, 'ram')
    image = (
        f'docker.io/library/python:{args.container[len("python"):]}'
        if args.container.startswith('python') else args.container
    )
    container = {
        'name': 'container',
        'image': image,
        'imagePullPolicy': 'Always',
        'command': ['/bin/bash', '-c'],
        'args': [job_script(args, threads, prefix, budget)],
        'env': [
            {'name': 'PYPEIT_TST', 'value': '/tmp/PypeIt-test'},
            {'name': 'ENDPOINT_URL', 'value': 'http://rook-ceph-rgw-nautiluss3.rook'},
            {'name': 'S3_ENDPOINT', 'value': 'rook-ceph-rgw-nautiluss3.rook'}
        ],
        'resources': {
            'requests': {
                'cpu': str(cpu[0]), 'memory': f'{ram[0]}Gi',
                'ephemeral-storage': f'{storage[0]}Gi'
            },
            'limits': {
                'cpu': str(cpu[1]), 'memory': f'{ram[1]}Gi',
                'ephemeral-storage': f'{storage[1]}Gi'
            }
        },
        'volumeMounts': [
            {'name': 'prp-s3-credentials', 'mountPath': '/root/.aws/credentials',
             'subPath': 'credentials'},
            {'name': 'ephemeral', 'mountPath': '/tmp'},
            {'name': 'dshm', 'mountPath': '/dev/shm'}
        ]
    }
    return {
        'apiVersion': 'batch/v1',
        'kind': 'Job',
        'metadata': {'name': args.name.lower()},
        'spec': {
            'backoffLimit': args.retries,
            'template': {
                'spec': {
                    'restartPolicy': 'Never',
                    'containers': [container],
                    'volumes': [
                        {'name': 'prp-s3-credentials',
                         'secret': {'secretName': 'prp-s3-credentials'}},
                        {'name': 'dshm', 'emptyDir': {'medium': 'Memory'}},
                        {'name': 'ephemeral', 'emptyDir': {}}
                    ]
                }
            }
        }
    }


def main(argv):
    """
    Check the job's selection against the mirror, size its disk, and write its YAML.

    Parameters
    ----------
    argv : list of str
        The arguments that follow ``pypeit_test kube devsuite``.

    Returns
    -------
    int
        0, or 1 if the job can't be written (an invalid option or selection, an
        unreadable manifest, or raw directories missing from the mirror).
    """
    args = parse_args(argv)
    try:
        cpu, _ = parse_resource_list(args.ncpu, float, 'ncpu')
        parse_resource_list(args.ram, int, 'ram')
        storage = (
            None if args.storage is None
            else parse_resource_list(args.storage, int, 'storage')
        )
    except ValueError as e:
        print(f'ERROR: {e}', file=sys.stderr)
        return 1
    threads = max(1, int(cpu))
    test_args = shlex.split(' '.join(args.test_args))
    try:
        raw_dirs = selection(test_args)
    except (engine.SelectionError, engine.PlanError) as e:
        print(f'ERROR: {e}', file=sys.stderr)
        return 1

    manifest = None
    if not args.skip_manifest_check or storage is None:
        try:
            manifest = transport.mirror_from(args.check_mirror).manifest()
        except transport.TransportError as e:
            print(f'ERROR: {e}', file=sys.stderr)
            return 1
    if not args.skip_manifest_check:
        missing = mirror.missing_directories(
            manifest, [raw for raws in raw_dirs.values() for raw in raws]
        )
        if len(missing) > 0:
            print(
                f'ERROR: The mirror ({args.check_mirror}) lacks {len(missing)} of the raw '
                'directories the job reads:\n    ' + '\n    '.join(missing)
                + '\nUpdate the mirror (see "The S3 mirror of RAW_DATA" in the README), or '
                  'pass --skip_manifest_check.', file=sys.stderr
            )
            return 1
    if storage is None:
        sizes = footprints(raw_dirs, manifest, timings.load(timings.authoritative_file()))
        request = storage_request(sizes, threads)
        storage = (request, request)
    budget = round(0.9 * storage[0], 1)
    prefix = upload_prefix(args.name)

    outfile = Path(args.outfile)
    with outfile.open('w', encoding='utf8') as f:
        yaml.safe_dump(
            job(args, threads, prefix, budget, storage), f, default_flow_style=False,
            sort_keys=False
        )
    name = args.name.lower()
    print(
        f'Wrote {outfile}: {len(raw_dirs)} dataset(s) in {threads} parallel job(s); disk '
        f'{storage[0]} Gi (--disk-budget {budget} GiB).\n\n'
        f'Submit the job with:\n\n    kubectl -n pypeit create -f {outfile}\n\n'
        f'Follow it with:\n\n    kubectl -n pypeit logs -f job/{name}\n\n'
        f'Its results are uploaded to {prefix}/ as each dataset finishes.  Rebuild the '
        f'report at any time with:\n\n    pypeit_test report --from {prefix}\n'
    )
    return 0

