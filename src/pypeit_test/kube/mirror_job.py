"""
Write the Kubernetes job that updates the S3 mirror of ``RAW_DATA`` on Nautilus
(``pypeit_test kube mirror``).

The job clones ``PypeIt-test`` and runs ``tools/mirror_raw_data mirror``, which syncs
``RAW_DATA`` from Google Drive to ``s3://pypeit/RAW_DATA`` and writes the mirror's
manifest.  Running it in the cluster keeps the transfer off a developer's machine and
uses the credentials the cluster already has: the Google Drive service account (secret
``devsuite-rawdata``) and the S3 credentials (secret ``prp-s3-credentials``).  The job's
output is also uploaded to ``s3://pypeit/Logs/<name>-<UTC time>.log``.

The job's name is fixed, so that the same YAML file can be submitted again: Kubernetes
deletes a finished job, and frees its name, after ``--ttl`` seconds.  Write and submit
it with::

    pypeit_test kube mirror mirror_raw_data.yaml
    kubectl -n pypeit create -f mirror_raw_data.yaml
"""
import argparse
from pathlib import Path

import yaml


def parse_args(argv):
    """
    Parse the command-line arguments.

    Parameters
    ----------
    argv : list of str
        The arguments that follow ``pypeit_test kube mirror``.

    Returns
    -------
    argparse.Namespace
        The parsed arguments.
    """
    parser = argparse.ArgumentParser(
        prog='pypeit_test kube mirror', formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        description='Write the Kubernetes job that syncs RAW_DATA from Google Drive to the '
                    'S3 mirror on Nautilus.'
    )
    parser.add_argument('outfile', type=str, help='The YAML file to write.')
    parser.add_argument(
        '--name', type=str, default='pypeit-mirror-raw-data',
        help='The name of the job (lower-case letters, digits, "-" and ".").'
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
        '--container', type=str, default='python3.12',
        help='The container: "python3.X" for that Python version from Docker Hub, or the '
             'full path of another image.'
    )
    parser.add_argument(
        '--ttl', type=int, default=86400,
        help='Seconds after the job finishes before Kubernetes deletes it and frees its '
             'name.'
    )
    parser.add_argument(
        '--no_check_public', action='store_true', default=False,
        help='Skip the check that every mirrored file can be read without credentials.'
    )
    parser.add_argument(
        '--dry_run', action='store_true', default=False,
        help='Only report what the sync would change, without writing the manifest.'
    )
    return parser.parse_args(argv)


def job_script(args):
    """
    Return the shell script the job's container runs.

    Parameters
    ----------
    args : argparse.Namespace
        The parsed arguments.

    Returns
    -------
    str
        The script, for ``/bin/bash -c``.
    """
    options = [] if args.no_check_public else ['--check-public']
    if args.dry_run:
        options += ['--dry-run']
    lines = [
        'set -o pipefail',
        'apt-get -y update && apt-get -y install git rclone awscli || exit 1',
        'cd /tmp',
        f'git clone --branch {args.dev_branch} --depth 1 {args.dev_fork} PypeIt-test || exit 1',
        'cd PypeIt-test',
        'log=/tmp/mirror_raw_data.log',
        f'python3 tools/mirror_raw_data mirror {" ".join(options)} 2>&1 | tee $log',
        'status=$?',
        'aws --endpoint $ENDPOINT_URL s3 cp $log '
        f's3://pypeit/Logs/{args.name}-$(date -u +%Y%m%dT%H%M%SZ).log',
        'exit $status'
    ]
    return '\n'.join(lines) + '\n'


def job(args):
    """
    Build the Kubernetes job.

    Parameters
    ----------
    args : argparse.Namespace
        The parsed arguments.

    Returns
    -------
    dict
        The job, ready to write as YAML.
    """
    image = (
        f'docker.io/library/python:{args.container[len("python"):]}'
        if args.container.startswith('python') else args.container
    )
    container = {
        'name': 'container',
        'image': image,
        'imagePullPolicy': 'Always',
        'command': ['/bin/bash', '-c'],
        'args': [job_script(args)],
        'env': [
            {'name': 'ENDPOINT_URL', 'value': 'http://rook-ceph-rgw-nautiluss3.rook'},
            {'name': 'S3_ENDPOINT', 'value': 'rook-ceph-rgw-nautiluss3.rook'}
        ],
        # rclone streams the files from Google Drive to S3, so the job needs little memory
        # and almost no disk.  Nautilus allows limits of at most 1.2 times the requests, so
        # the limits equal the requests.
        'resources': {
            'requests': {'cpu': '1', 'memory': '2Gi', 'ephemeral-storage': '5Gi'},
            'limits': {'cpu': '1', 'memory': '2Gi', 'ephemeral-storage': '5Gi'}
        },
        'volumeMounts': [
            {'name': 'prp-s3-credentials', 'mountPath': '/root/.aws/credentials',
             'subPath': 'credentials'},
            {'name': 'devsuite-rawdata', 'mountPath': '/root/.config/service_account.json',
             'subPath': 'credentials'},
            {'name': 'ephemeral', 'mountPath': '/tmp'}
        ]
    }
    return {
        'apiVersion': 'batch/v1',
        'kind': 'Job',
        'metadata': {'name': args.name.lower()},
        'spec': {
            'backoffLimit': 0,
            'ttlSecondsAfterFinished': args.ttl,
            'template': {
                'spec': {
                    'restartPolicy': 'Never',
                    'containers': [container],
                    'volumes': [
                        {'name': 'prp-s3-credentials',
                         'secret': {'secretName': 'prp-s3-credentials'}},
                        {'name': 'devsuite-rawdata',
                         'secret': {'secretName': 'devsuite-rawdata'}},
                        {'name': 'ephemeral', 'emptyDir': {}}
                    ]
                }
            }
        }
    }


def main(argv):
    """
    Write the job's YAML file.

    Parameters
    ----------
    argv : list of str
        The arguments that follow ``pypeit_test kube mirror``.

    Returns
    -------
    int
        0.
    """
    args = parse_args(argv)
    outfile = Path(args.outfile)
    with outfile.open('w', encoding='utf8') as f:
        yaml.safe_dump(job(args), f, default_flow_style=False, sort_keys=False)
    print(f'Wrote {outfile}.  Submit the job with:\n\n'
          f'    kubectl -n pypeit create -f {outfile}\n\n'
          f'Follow it with:\n\n    kubectl -n pypeit logs -f job/{args.name.lower()}\n\n'
          f'Its output is also uploaded to s3://pypeit/Logs/{args.name.lower()}-<UTC time>.log, '
          f'and the job is deleted {args.ttl} s after it finishes.')
    return 0

