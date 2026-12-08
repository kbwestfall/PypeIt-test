"""
Tests of ``tools/sync_devsuite``, in throwaway git repositories.

Each test builds a miniature dev suite, restructures it as ``PypeIt-test`` was (deleting
the development-only material, moving the testing files, rewriting the top-level
files), and makes scripted changes on an "upstream" branch that forks before the
restructure.  The script then merges that branch.
"""
from pathlib import Path
import subprocess
import sys

import pytest


def _git(repo, *args):
    """
    Run a git command in ``repo`` and return its standard output.
    """
    return subprocess.run(
        ['git', *args], cwd=repo, capture_output=True, text=True, check=True
    ).stdout


def _write(path, text):
    """
    Write a file with enough distinct lines for git to recognize it after a move.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    body = ''.join(f'{path.name} line {i}\n' for i in range(10))
    path.write_text(f'{text}\n{body}')


def _append(path, text):
    with path.open('a') as f:
        f.write(f'{text}\n')


@pytest.fixture
def repo(fake_test_root):
    """
    A miniature dev suite restructured as ``PypeIt-test``, with a branch ``upstream``
    at the commit before the restructure.
    """
    repo = fake_test_root / 'repo'
    repo.mkdir()
    _git(repo, 'init', '-q', '-b', 'develop')
    # Set an identity in the repository itself, so that both these helpers and the script
    # under test can commit and merge where git has no global identity (e.g. in CI).
    # Commit signing is turned off in case the developer's global configuration enables it.
    _git(repo, 'config', 'user.name', 'Test')
    _git(repo, 'config', 'user.email', 'test@example.com')
    _git(repo, 'config', 'commit.gpgsign', 'false')
    for name in [
        'pypeit_files/kast_a.pypeit', 'test_scripts/test_main.py', 'unit_tests/test_x.py',
        'pypeitdev/mod.py', 'claude_prompts/plan.md', 'pypeit_test', 'README.rst',
        'pyproject.toml'
    ]:
        _write(repo / name, 'original')
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-q', '-m', 'seed')
    _git(repo, 'branch', 'upstream')

    # The restructure, in the same order as the real one.
    _git(repo, 'rm', '-q', '-r', 'pypeitdev', 'claude_prompts', 'pyproject.toml')
    _git(repo, 'commit', '-q', '-m', 'delete development-only material')
    (repo / 'src' / 'pypeit_test').mkdir(parents=True)
    (repo / 'tests' / 'input_files').mkdir(parents=True)
    _git(repo, 'mv', 'test_scripts/test_main.py', 'src/pypeit_test/runner.py')
    _git(repo, 'mv', 'pypeit_files', 'tests/input_files/pypeit')
    _git(repo, 'mv', 'unit_tests', 'tests/unit')
    _git(repo, 'commit', '-q', '-m', 'move')
    _git(repo, 'rm', '-q', 'pypeit_test')
    (repo / 'README.rst').write_text('PypeIt-test README\n')
    (repo / 'pyproject.toml').write_text('[project]\nname = "pypeit-test"\n')
    (repo / 'src' / 'pypeit_test' / '__init__.py').write_text('')
    (repo / 'src' / 'pypeit_test' / 'convert.py').write_text(FAKE_CONVERTER)
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-q', '-m', 'package')
    return repo


# A stand-in for the registry converter: it writes one dataset.toml under PYPEIT_TST, and
# fails if FAKE_CONVERTER_FAIL is set.
FAKE_CONVERTER = '''
import os
from pathlib import Path
import sys
toml_file = Path(os.environ['PYPEIT_TST']) / 'tests' / 'datasets' / 'inst' / 'su' / 'dataset.toml'
toml_file.parent.mkdir(parents=True, exist_ok=True)
toml_file.write_text('generated\\n')
print('fake converter ran')
sys.exit(1 if 'FAKE_CONVERTER_FAIL' in os.environ else 0)
'''


def _commit_upstream(repo, changes):
    """
    Apply ``changes`` (a function of the checkout's path) on the ``upstream`` branch.
    """
    _git(repo, 'checkout', '-q', 'upstream')
    changes(repo)
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-q', '-m', 'upstream changes')
    _git(repo, 'checkout', '-q', 'develop')


def _sync(repo, fake_test_root, *args):
    tool = fake_test_root / 'tools' / 'sync_devsuite'
    return subprocess.run(
        [sys.executable, str(tool), '-u', 'upstream', '--no-fetch', *args], cwd=repo,
        capture_output=True, text=True
    )


def _index(repo):
    return set(_git(repo, 'ls-files').split())


def test_routine_conflicts_resolved(repo, fake_test_root):
    def changes(checkout):
        _append(checkout / 'test_scripts' / 'test_main.py', 'upstream harness edit')
        _append(checkout / 'pypeitdev' / 'mod.py', 'upstream dev edit')
        _write(checkout / 'pypeitdev' / 'new.py', 'new dev file')
        _append(checkout / 'pyproject.toml', 'upstream packaging edit')
        _write(checkout / 'pypeit_files' / 'kast_b.pypeit', 'new input file')
        _append(checkout / 'pypeit_test', 'upstream script edit')
        _append(checkout / 'README.rst', 'upstream README edit')
    _commit_upstream(repo, changes)
    head = _git(repo, 'rev-parse', 'HEAD')

    result = _sync(repo, fake_test_root)

    assert result.returncode == 1, \
        f'Conflicts remain, so the exit status should be 1:\n{result.stdout}{result.stderr}'
    assert (repo / '.git' / 'MERGE_HEAD').exists(), 'The merge should be left in progress'
    assert _git(repo, 'rev-parse', 'HEAD') == head, 'The script must never commit'
    index = _index(repo)
    assert not any(p.startswith('pypeitdev/') for p in index), \
        'Edited and new development-only files should be deleted again'
    assert (repo / 'pyproject.toml').read_text().startswith('[project]\nname = "pypeit-test"'), \
        'pyproject.toml should keep PypeIt-test\'s version'
    assert 'tests/input_files/pypeit/kast_b.pypeit' in index, \
        'A new input file should be accepted in its new directory'
    assert 'upstream harness edit' in (repo / 'src' / 'pypeit_test' / 'runner.py').read_text(), \
        'An edit to a moved harness file should be applied at its new path'
    unmerged = set(_git(repo, 'diff', '--name-only', '--diff-filter=U').split())
    assert unmerged == {'README.rst', 'pypeit_test'}, \
        f'Only the rewritten README and the deleted script should conflict, not {unmerged}'
    for name in ['README.rst', 'pypeit_test', 'pypeitdev/new.py', 'kast_b.pypeit']:
        assert name in result.stdout, f'The report should mention {name}'


def test_clean_merge_left_uncommitted(repo, fake_test_root):
    def changes(checkout):
        _append(checkout / 'pypeit_files' / 'kast_a.pypeit', 'upstream input edit')
        _write(checkout / 'claude_prompts' / 'new.md', 'new dev file')
    _commit_upstream(repo, changes)
    head = _git(repo, 'rev-parse', 'HEAD')

    result = _sync(repo, fake_test_root)

    assert result.returncode == 0, \
        f'Nothing is left to resolve, so the exit status should be 0:\n{result.stdout}'
    assert _git(repo, 'rev-parse', 'HEAD') == head, 'The script must never commit'
    assert 'claude_prompts/new.md' not in _index(repo), \
        'A new development-only file should be deleted'
    edited = (repo / 'tests' / 'input_files' / 'pypeit' / 'kast_a.pypeit').read_text()
    assert 'upstream input edit' in edited, \
        'An edit to a moved input file should be applied at its new path'
    assert 'fake converter ran' in result.stdout, 'The sync should run the converter'
    assert 'tests/datasets/inst/su/dataset.toml' in _index(repo), \
        'What the converter writes should be staged as part of the merge'


def test_converter_failure_is_reported(repo, fake_test_root, monkeypatch):
    _commit_upstream(repo, lambda checkout: _append(checkout / 'pypeit_files' / 'kast_a.pypeit',
                                                    'upstream input edit'))
    monkeypatch.setenv('FAKE_CONVERTER_FAIL', '1')

    result = _sync(repo, fake_test_root)

    assert result.returncode == 1, \
        f'A converter failure leaves work to do, so the status should be 1:\n{result.stdout}'
    assert 'the converter reported problems' in result.stdout, 'The failure should be named'


def test_converter_skipped_on_harness_conflict(repo, fake_test_root):
    # The same line of the runner is changed on both sides, so it conflicts.
    _append(repo / 'src' / 'pypeit_test' / 'runner.py', 'local runner edit')
    _git(repo, 'commit', '-q', '-a', '-m', 'local runner edit')
    _commit_upstream(repo, lambda checkout: _append(checkout / 'test_scripts' / 'test_main.py',
                                                    'upstream runner edit'))

    result = _sync(repo, fake_test_root)

    assert result.returncode == 1, f'The conflict leaves work to do:\n{result.stdout}'
    assert 'Registry converter not run' in result.stdout and 'runner.py' in result.stdout, \
        f'The converter should be skipped, naming the conflict:\n{result.stdout}'
    assert not (repo / 'tests' / 'datasets').exists(), 'The converter should not have run'


def test_clean_merge_of_rewritten_file_listed(repo, fake_test_root):
    # Rewrite README.rst so that it keeps the seed's text below a new first line; an
    # upstream line appended at the end then doesn't overlap, and merges cleanly.
    seed = _git(repo, 'show', 'upstream:README.rst')
    (repo / 'README.rst').write_text(f'PypeIt-test introduction\n{seed}')
    _git(repo, 'commit', '-q', '-a', '-m', 'rewrite README keeping the seed text')
    _commit_upstream(repo, lambda checkout: _append(checkout / 'README.rst', 'upstream edit'))

    result = _sync(repo, fake_test_root)

    assert len(_git(repo, 'diff', '--name-only', '--diff-filter=U').split()) == 0, \
        'The README.rst edit should merge without a conflict'
    assert result.returncode == 1, (
        'A cleanly merged rewritten file needs review, so the status should be 1:\n'
        f'{result.stdout}'
    )
    assert 'merged without a conflict' in result.stdout and 'README.rst' in result.stdout, \
        f'The report should list README.rst for review:\n{result.stdout}'


def test_up_to_date(repo, fake_test_root):
    result = _sync(repo, fake_test_root)
    assert result.returncode == 0, 'An up-to-date checkout is not an error'
    assert 'Already up to date' in result.stdout, 'The script should say there is nothing to merge'
    assert not (repo / '.git' / 'MERGE_HEAD').exists(), 'No merge should be started'


def test_refuses_uncommitted_changes(repo, fake_test_root):
    _commit_upstream(repo, lambda checkout: _append(checkout / 'README.rst', 'upstream edit'))
    _append(repo / 'README.rst', 'local edit')

    result = _sync(repo, fake_test_root)

    assert result.returncode == 2, 'Uncommitted changes to tracked files should stop the sync'
    assert not (repo / '.git' / 'MERGE_HEAD').exists(), 'No merge should be started'
