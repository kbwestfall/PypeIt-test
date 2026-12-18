"""
The ``pypeit_test kube`` command, which writes the Kubernetes jobs that run on Nautilus.
"""
import sys

from pypeit_test.kube import devsuite
from pypeit_test.kube import mirror_job


def main(argv):
    """
    Run a ``pypeit_test kube`` subcommand.

    Parameters
    ----------
    argv : list of str
        The arguments that follow ``pypeit_test kube``: the subcommand and its own
        arguments.

    Returns
    -------
    int
        The subcommand's exit status; 0 for ``-h``, and 1 for a missing or unknown
        subcommand.
    """
    commands = {
        'devsuite': (devsuite.main, 'write the job that runs PypeIt-test'),
        'mirror': (mirror_job.main, 'write the job that updates the S3 mirror of RAW_DATA')
    }
    if len(argv) > 0 and argv[0] in commands:
        return commands[argv[0]][0](argv[1:])
    usage = (
        'usage: pypeit_test kube {' + ','.join(commands) + '} ...\n\n'
        'Write a Kubernetes job for Nautilus:\n'
        + ''.join(f'  {name:<10}{text}\n' for name, (_, text) in commands.items())
        + '\nRun "pypeit_test kube <subcommand> -h" for its options.'
    )
    if len(argv) > 0 and argv[0] in ['-h', '--help']:
        print(usage)
        return 0
    message = 'a subcommand is required' if len(argv) == 0 else f'unknown subcommand: {argv[0]}'
    print(f'{usage}\n\nERROR: {message}', file=sys.stderr)
    return 1
