"""
Harness tests for the collection of the software environments the PypeIt scripts record
(:mod:`pypeit_test.versions`), on synthetic logs and environment files.
"""
import json

from pypeit_test import versions


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def _deps(numpy='2.4.1', pypeit='3.1.0'):
    return {
        'python': '3.13.1', 'platform': 'fake', 'pypeit': pypeit,
        'dependencies': {'numpy': numpy}, 'optional': {}
    }


def _line(deps):
    return (
        '[INFO]    :: scriptbase.py 270 record_environment() - PYPEIT_DEPENDENCIES v1 '
        + json.dumps(deps) + '\n'
    )


def _env(numpy='2.4.1', created='2026-12-17T10:00:00'):
    return json.dumps({
        'format': 1, 'created': created, 'pypeit': '3.1.0',
        'packages': [{'name': 'numpy', 'version': numpy}]
    })


def test_parse_dependencies_line():
    deps = _deps()
    assert versions.parse_dependencies_line(_line(deps)) == deps, (
        'the dependencies should be read from a logged line, whatever precedes the marker'
    )
    assert versions.parse_dependencies_line('PYPEIT_DEPENDENCIES v2 {"python": "3.14"}') == (
        {'python': '3.14'}
    ), 'a later format version should still be read'
    assert versions.parse_dependencies_line('[INFO] - Reducing') is None, (
        'a line without the marker should give None'
    )
    assert versions.parse_dependencies_line('PYPEIT_DEPENDENCIES v1 {cut') is None, (
        'a truncated line should give None'
    )


def _run_tree(root):
    """
    A run's output directory: two datasets with the same software, one with a different
    numpy, and one whose logs come from a PypeIt that records nothing.
    """
    for name in ['inst/a', 'inst/b', 'inst/c', 'inst/old']:
        _write(root / name / 'test_state.json', '{}')
    for name in ['inst/a', 'inst/b']:
        _write(root / name / 'logs' / 'reduce.log', '# run_pypeit\n' + _line(_deps()))
        _write(root / name / 'inst_A' / 'inst_A.log', _line(_deps()))
        _write(root / name / 'inst_A' / 'inst_A.env.json', _env(created=name))
    _write(root / 'inst/c' / 'logs' / 'reduce.log', _line(_deps(numpy='2.5.0')))
    _write(root / 'inst/c' / 'inst_A' / 'inst_A.env.json', _env(numpy='2.5.0'))
    _write(root / 'inst/old' / 'logs' / 'reduce.log', '[INFO] - Reducing\n')
    # Neither of these is a script's log
    _write(root / 'inst/old' / 'pytest' / 'vet.log', _line(_deps(numpy='9.9')))
    _write(root / 'pypeit_test.log', '[INFO] - Running 4 dataset(s)\n')


def test_collect(tmp_path):
    _run_tree(tmp_path)
    found, environment = versions.collect(tmp_path)
    assert found['environments'] == [
        {'dependencies': _deps(), 'sources': ['inst/a', 'inst/b']},
        {'dependencies': _deps(numpy='2.5.0'), 'sources': ['inst/c']},
    ], (
        'each distinct set of dependencies should be listed once, with the datasets that '
        'ran with it; pytest logs should not be read'
    )
    assert found['unknown'] == ['inst/old'], (
        'a dataset whose logs record no dependencies should be listed as unknown'
    )
    assert [e['sources'] for e in environment['environments']] == [
        ['inst/a', 'inst/b'], ['inst/c']
    ], 'environment files that differ only in when they were written should be merged'
    assert 'created' not in environment['environments'][0]['environment'], (
        'the time an environment file was written should be left out'
    )


def test_collect_one_dataset(tmp_path):
    _run_tree(tmp_path)
    found, _ = versions.collect(tmp_path / 'inst' / 'a', name='inst/a')
    assert found == {
        'format': 1, 'environments': [{'dependencies': _deps(), 'sources': ['inst/a']}],
        'unknown': []
    }, 'everything in a dataset\'s output directory should be credited to the dataset'


def test_collect_uses_summaries(tmp_path):
    _run_tree(tmp_path)
    for name in ['inst/a', 'inst/b', 'inst/c', 'inst/old']:
        found, environment = versions.collect(tmp_path / name, name=name)
        versions.write(tmp_path / name, found, environment)
    # A log line the summary doesn't hold; it should not be read again
    _write(tmp_path / 'inst/a' / 'logs' / 'late.log', _line(_deps(numpy='0.1')))
    found, _ = versions.collect(tmp_path)
    assert [e['sources'] for e in found['environments']] == [['inst/a', 'inst/b'], ['inst/c']], (
        'a dataset directory with summaries should contribute them, not its logs'
    )
    assert found['unknown'] == ['inst/old'], 'the unknown datasets should be kept'


def test_merge():
    first = {'format': 1, 'environments': [{'dependencies': _deps(), 'sources': ['inst/a']}],
             'unknown': ['inst/b']}
    second = {'format': 1, 'environments': [{'dependencies': _deps(), 'sources': ['inst/b']}],
              'unknown': []}
    merged = versions.merge([first, second])
    assert merged['environments'] == [
        {'dependencies': _deps(), 'sources': ['inst/a', 'inst/b']}
    ], 'the same environment from two summaries should be listed once'
    assert merged['unknown'] == [], 'a source known in another summary is not unknown'
    assert versions.merge([]) == {'format': 1, 'environments': []}, (
        'merging nothing gives an empty summary'
    )


def test_summary_lines(tmp_path):
    _run_tree(tmp_path)
    found, _ = versions.collect(tmp_path)
    lines = versions.summary_lines(found)
    assert lines[0].startswith('WARNING: Software environments: 2'), (
        'several environments should be reported as a warning'
    )
    assert '    numpy: 2.4.1 (inst/a, inst/b); 2.5.0 (inst/c)' in lines, (
        'the package that differs should be named, with the datasets that had each version'
    )
    assert not any('PypeIt:' in line for line in lines), (
        'packages with the same version everywhere should not be listed'
    )
    assert lines[-1].endswith('for 1 source(s): inst/old'), 'the unknown datasets should be named'

    one = {'format': 1, 'environments': [{'dependencies': _deps(), 'sources': ['inst/a']}]}
    assert versions.summary_lines(one) == [
        'Software environments: 1 (PypeIt 3.1.0, Python 3.13.1, fake)'
    ], 'a single environment should be described in one line'
    assert versions.summary_lines({'environments': []}) == [
        'Software environments: none recorded'
    ], 'a run with no records should say so'


def test_main(tmp_path, capsys):
    _run_tree(tmp_path)
    out = tmp_path.parent / 'summaries'
    assert versions.main([str(tmp_path), '-o', str(out)]) == 2, (
        'datasets that ran with different software should give exit status 2'
    )
    assert (out / 'versions.json').is_file() and (out / 'environment.json').is_file(), (
        'both summaries should be written'
    )
    assert 'numpy: 2.4.1' in capsys.readouterr().out, 'the differences should be printed'
    for path in sorted((tmp_path / 'inst/c').rglob('*')):
        if path.is_file():
            path.unlink()
    assert versions.main([str(tmp_path)]) == 0, 'one environment should give exit status 0'
    assert (tmp_path / 'versions.json').is_file(), (
        'by default, the summaries should be written in the directory'
    )
    assert versions.main([str(tmp_path / 'missing')]) == 1, 'a missing directory should fail'
