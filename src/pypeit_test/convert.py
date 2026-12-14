"""
Convert the old registry into dataset directories, and check that they agree.

Until the cut-over from ``PypeIt-development-suite``, the registry in
``src/pypeit_test/setups.py`` and ``src/pypeit_test/registry.py`` stays authoritative
for every dataset it defines, because the dev suite keeps changing it and those
changes are merged here.  This module turns the registry into the per-dataset layout:

- :func:`convert` writes ``tests/datasets/<instrument>/<setup>/dataset.toml`` for each
  dataset in the registry, and moves the dataset's input files into the same
  directory, from ``tests/input_files/<kind>/`` or from the dev suite's old input
  directories (e.g. ``pypeit_files/``), where new files from the dev suite land.
  Generated files start with a marker line and are rewritten on every run; a
  ``dataset.toml`` without the marker is hand-written and is left alone.
- :func:`check_equivalence` loads every ``dataset.toml`` and checks that the steps
  match those the registry defines, so nothing is dropped or changed by the
  conversion, by hand edits, or by a registry change that wasn't converted.

Run it as ``python -m pypeit_test.convert`` (convert, then check) or
``python -m pypeit_test.convert --check`` (check only).  This module, like the
registry, is removed at the cut-over.
"""
import argparse
import dataclasses
import json
from pathlib import Path
import shutil
import subprocess
import sys

from . import config
from . import paths
from . import pypeit_tests
from . import registry as default_registry


class ConversionError(Exception):
    """
    Raised when the registry has a test the converter cannot express.
    """


def generated_marker():
    """
    Return the first line of every generated ``dataset.toml``.

    Returns
    -------
    str
        The marker line.
    """
    return ('# Generated from src/pypeit_test/registry.py by pypeit_test.convert; '
            'do not edit by hand.')


def input_kinds():
    """
    Return the kinds of input file, keyed by file extension.

    Returns
    -------
    dict
        Maps each extension (e.g. ``.pypeit``) to a tuple ``(kind, old_dir)``:
        ``kind`` is the subdirectory of ``tests/input_files``, and ``old_dir`` is the
        top-level directory that held these files in the dev suite.
    """
    return {
        '.pypeit': ('pypeit', 'pypeit_files'), '.sens': ('sensfunc', 'sensfunc_files'),
        '.flux': ('flux', 'fluxing_files'), '.flex': ('flexure', 'flexure_files'),
        '.coadd1d': ('coadd1d', 'coadd1d_files'), '.coadd2d': ('coadd2d', 'coadd2d_files'),
        '.tell': ('tellfit', 'tellfit_files')
    }


def _file_base(instrument, setup):
    """
    Return the base of a dataset's conventional input-file names.

    Returns
    -------
    str
        ``<instrument>_<setup in lower case>``, e.g. ``shane_kast_blue_600_4310_d55``.
    """
    return f'{instrument}_{setup.lower()}'


def _no_kwargs(kwargs, test_class):
    """
    Raise an error if a registry entry passes keyword arguments a test doesn't take.
    """
    if len(kwargs) > 0:
        raise ConversionError(
            f'{test_class.__name__} takes no arguments in the registry, got {sorted(kwargs)}'
        )


def _options(options, placeholders):
    """
    Convert the registry's command-line options to a step's ``options`` table.

    A value of None (a flag) becomes ``true``, and the sentinels in
    ``placeholders`` become their ``{...}`` placeholders.
    """
    return {
        option: True if value is None else placeholders.get(value, value)
        for option, value in options.items()
    }


def _reduce_step(kwargs, instrument, setup, uses_setup):
    """
    Convert the arguments of a ``PypeItReduceTest`` to a :class:`config.ReduceStep`.
    """
    unknown = set(kwargs) - {'std', 'calib_only', 'ignore_calibs'}
    if len(unknown) > 0:
        raise ConversionError(f'PypeItReduceTest: unknown arguments {sorted(unknown)}')
    std = kwargs.get('std', False)
    pypeit_file = (
        None if uses_setup and not std
        else pypeit_tests.pypeit_file_name(instrument, setup, std=std)
    )
    return config.ReduceStep(
        pypeit_file=pypeit_file, std=std, calib_only=kwargs.get('calib_only', False),
        ignore_calibs=kwargs.get('ignore_calibs') is True
    )


def registry_step(test_class, kwargs, instrument, setup, uses_setup):
    """
    Convert one test of the registry into the equivalent step.

    Parameters
    ----------
    test_class : type
        The ``PypeItTest`` subclass (the ``factory`` in ``all_tests``).
    kwargs : dict
        The keyword arguments the registry passes to it.
    instrument, setup : str
        The dataset.
    uses_setup : bool
        Whether the dataset runs ``pypeit_setup``, whose ``.pypeit`` file the
        reductions then use.

    Returns
    -------
    config.Step
        The step.

    Raises
    ------
    ConversionError
        Raised for a test class or argument the converter doesn't know.
    """
    base = _file_base(instrument, setup)
    kwargs = dict(kwargs)
    if test_class is pypeit_tests.PypeItSetupTest:
        _no_kwargs(kwargs, test_class)
        return config.PypeItSetupStep()
    if test_class is pypeit_tests.PypeItCalibStepByStep:
        files, detectors = kwargs.pop('files'), kwargs.pop('detectors')
        _no_kwargs(kwargs, test_class)
        return config.CalibStepByStepStep(files=list(files), detectors=list(detectors))
    if test_class is pypeit_tests.PypeItReduceNcpuTest:
        ncpu = kwargs.pop('ncpu', 2)
        _no_kwargs(kwargs, test_class)
        return config.NcpuStep(ncpu=ncpu)
    if test_class is pypeit_tests.PypeItReduceTest:
        return _reduce_step(kwargs, instrument, setup, uses_setup)
    if test_class is pypeit_tests.PypeItReduceStepByStepTest:
        files, detectors = kwargs.pop('files'), kwargs.pop('detectors')
        _no_kwargs(kwargs, test_class)
        return config.StepByStepStep(files=list(files), detectors=list(detectors))
    if test_class is pypeit_tests.PypeItSensFuncTest:
        std_file, sens_file = kwargs.pop('std_file'), kwargs.pop('sens_file', None)
        _no_kwargs(kwargs, test_class)
        # The old test searches for std_file in the Science directory; steps take globs
        # relative to the reduction products.
        return config.SensfuncStep(std_file=f'Science/{std_file}', sens_file=sens_file)
    if test_class is pypeit_tests.PypeItFluxSetupTest:
        _no_kwargs(kwargs, test_class)
        return config.FluxSetupStep()
    if test_class is pypeit_tests.PypeItFluxTest:
        _no_kwargs(kwargs, test_class)
        return config.FluxStep(file=f'{base}.flux')
    if test_class is pypeit_tests.PypeItFlexureTest:
        _no_kwargs(kwargs, test_class)
        return config.FlexureStep(file=f'{base}.flex')
    if test_class is pypeit_tests.PypeItCollate1DTest:
        files = kwargs.pop('files')
        return config.Collate1dStep(files=list(files), options=_options(kwargs, {}))
    if test_class is pypeit_tests.PypeItCoadd1DTest:
        _no_kwargs(kwargs, test_class)
        return config.Coadd1dStep(file=f'{base}.coadd1d')
    if test_class is pypeit_tests.PypeItCoadd2DTest:
        if kwargs.pop('coadd_file', None) is not True:
            raise ConversionError('PypeItCoadd2DTest needs coadd_file=True')
        _no_kwargs(kwargs, test_class)
        return config.Coadd2dStep(file=pypeit_tests.coadd2d_file_name(instrument, setup))
    datacube = {
        pypeit_tests.PypeItSetupDataCubeTest: config.DatacubeSetupStep,
        pypeit_tests.PypeItCoaddDataCubeTest: config.DatacubeCoaddStep,
        pypeit_tests.PypeItExtractDataCubeTest: config.DatacubeExtractStep
    }
    if test_class in datacube:
        target = kwargs.pop('target')
        _no_kwargs(kwargs, test_class)
        return datacube[test_class](target=target)
    if test_class is pypeit_tests.PypeItTelluricTest:
        coadd_file = kwargs.pop('coadd_file')
        if kwargs.pop('tell_file', None) is not True:
            raise ConversionError('PypeItTelluricTest needs tell_file=True')
        _no_kwargs(kwargs, test_class)
        return config.TellfitStep(coadd_file=coadd_file, file=f'{base}.tell')
    if test_class is pypeit_tests.PypeItQuickLookTest:
        files, name = kwargs.pop('files'), kwargs.pop('test_name', None)
        placeholders = {
            'USE_CALIB_DIR': '{calib_dir}', 'USE_ARCHIVE_CALIB_DIR': '{archive_calib_dir}'
        }
        return config.QuickLookStep(
            files=list(files), name=name, options=_options(kwargs, placeholders)
        )
    raise ConversionError(f'No step kind for test class {test_class.__name__}')


def registry_datasets(registry=None):
    """
    Return the datasets the registry defines, with their steps.

    Parameters
    ----------
    registry : module, optional
        An object with the registry's ``all_setups``, ``all_tests``,
        ``data_only_setups`` and ``raw_dir_name``; defaults to
        :mod:`pypeit_test.registry`.

    Returns
    -------
    datasets : dict
        Maps ``(instrument, setup)`` to ``(raw, steps)``: the raw-data directory
        relative to ``RAW_DATA``, and the steps in the order the old runner runs
        them.  The setups are those in ``all_setups``, which the old runner runs,
        and the data-only setups, which have no steps.

    Raises
    ------
    ConversionError
        Raised if a data-only setup is also in ``all_setups``.
    ignored : list of str
        Registry entries for setups not in ``all_setups``, which the old runner
        never runs.
    """
    registry = default_registry if registry is None else registry
    setup_tests = [t for t in registry.all_tests if t['factory'] is pypeit_tests.PypeItSetupTest]
    datasets = {}
    for instrument, setups in registry.all_setups.items():
        for setup in setups:
            uses_setup = any(setup in t['setups'].get(instrument, {}) for t in setup_tests)
            steps = []
            for test in registry.all_tests:
                for kwargs in test['setups'].get(instrument, {}).get(setup, []):
                    try:
                        step = registry_step(
                            test['factory'], kwargs, instrument, setup, uses_setup
                        )
                    except (ConversionError, KeyError) as e:
                        raise ConversionError(
                            f'{instrument}/{setup}, {test["factory"].__name__}: '
                            f'{type(e).__name__}: {e}'
                        ) from e
                    steps.append(step)
            raw = f'{registry.raw_dir_name(instrument)}/{setup}'
            datasets[(instrument, setup)] = (raw, steps)
    for instrument, setups in registry.data_only_setups().items():
        for setup in setups:
            if (instrument, setup) in datasets:
                raise ConversionError(
                    f'{instrument}/{setup} is both a data-only setup and in all_setups'
                )
            datasets[(instrument, setup)] = (f'{registry.raw_dir_name(instrument)}/{setup}', [])

    ignored = sorted({
        f'{test["factory"].__name__}: {instrument}/{setup}'
        for test in registry.all_tests
        for instrument, setups in test['setups'].items() for setup in setups
        if setup not in registry.all_setups.get(instrument, [])
    })
    return datasets, ignored


def _toml_value(value):
    """
    Write one value as TOML: a string, bool, int, float, list, or inline table.
    """
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        # A JSON string is a valid TOML basic string.
        return json.dumps(value)
    if isinstance(value, list):
        return '[' + ', '.join(_toml_value(v) for v in value) + ']'
    if isinstance(value, dict):
        items = ', '.join(f'{json.dumps(k)} = {_toml_value(v)}' for k, v in value.items())
        return '{ ' + items + ' }'
    raise TypeError(f'Cannot write {type(value).__name__} as TOML')


def dataset_toml(instrument, setup, raw, steps, depends_on=None):
    """
    Write a generated ``dataset.toml``.

    Only values that differ from the schema's defaults are written.  Every registry
    dataset is part of the development tests, so ``development_test = true`` is
    always written.

    Parameters
    ----------
    instrument, setup : str
        The dataset.
    raw : str
        The raw-data directory, relative to ``RAW_DATA``.
    steps : list of config.Step
        The steps, in order.
    depends_on : list of str, optional
        The datasets whose products the vet tests read.

    Returns
    -------
    str
        The file's text.
    """
    lines = [
        generated_marker(), '', f'instrument = {_toml_value(instrument)}',
        f'setup = {_toml_value(setup)}'
    ]
    if raw != f'{instrument}/{setup}':
        lines.append(f'raw = {_toml_value(raw)}')
    lines.append('development_test = true')
    if depends_on is not None and len(depends_on) > 0:
        lines.append(f'depends_on = {_toml_value(depends_on)}')
    for step in steps:
        lines += ['', f'[[{step.kind}]]']
        for f in dataclasses.fields(step):
            value = getattr(step, f.name)
            default = (
                f.default if f.default_factory is dataclasses.MISSING else f.default_factory()
            )
            if value == default:
                continue
            lines.append(f'{f.name} = {_toml_value(value)}')
    return '\n'.join(lines) + '\n'


def _is_generated(toml_file):
    """
    Check whether a ``dataset.toml`` was written by the converter.
    """
    with toml_file.open() as f:
        return f.readline().rstrip('\n') == generated_marker()


def _in_git(root):
    """
    Check whether a directory is inside a git checkout.
    """
    result = subprocess.run(
        ['git', '-C', str(root), 'rev-parse', '--is-inside-work-tree'], capture_output=True,
        text=True
    )
    return result.returncode == 0 and result.stdout.strip() == 'true'


def _move(source, destination, use_git):
    """
    Move a file, with ``git mv`` if it is tracked, so its history follows it.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    if use_git:
        tracked = subprocess.run(
            ['git', '-C', str(source.parent), 'ls-files', '--error-unmatch', source.name],
            capture_output=True
        ).returncode == 0
        if tracked:
            subprocess.run(
                ['git', '-C', str(source.parent), 'mv', source.name, str(destination)],
                check=True, capture_output=True
            )
            return
    shutil.move(source, destination)


def _source_dirs(extension):
    """
    Return the directories where an input file with this extension may be found,
    before it is moved into its dataset's directory.
    """
    kind, old_dir = input_kinds()[extension]
    return [paths.input_file_dir(kind), paths.root_dir() / old_dir]


@dataclasses.dataclass
class ConversionReport:
    """
    What :func:`convert` did.

    Parameters
    ----------
    moved : list of tuple
        ``(source, destination)`` for each input file moved.
    written : list of pathlib.Path
        The ``dataset.toml`` files written or rewritten.
    hand_written : list of pathlib.Path
        ``dataset.toml`` files of registry datasets left alone because they are
        hand-written.
    missing : list of str
        Input files a dataset needs that were found nowhere.
    conflicts : list of str
        Input files found both in their dataset's directory and elsewhere.
    stale : list of pathlib.Path
        Generated ``dataset.toml`` files of datasets no longer in the registry.
    ignored : list of str
        Registry entries for setups not in ``all_setups``.
    """
    moved: list = dataclasses.field(default_factory=list)
    written: list = dataclasses.field(default_factory=list)
    hand_written: list = dataclasses.field(default_factory=list)
    missing: list = dataclasses.field(default_factory=list)
    conflicts: list = dataclasses.field(default_factory=list)
    stale: list = dataclasses.field(default_factory=list)
    ignored: list = dataclasses.field(default_factory=list)


def _wanted_files(instrument, setup, steps):
    """
    Return the names of the input files that belong in a dataset's directory.

    These are the files its steps name, plus any other input file named for the
    dataset (``<instrument>_<setup>.<ext>`` or ``<instrument>_<setup>_std.<ext>``,
    with the setup in lower case) that is found in the input directories.
    """
    names = {name for step in steps for name, _ in config.input_file_fields(step)}
    base = _file_base(instrument, setup)
    for extension in input_kinds():
        for directory in _source_dirs(extension):
            for name in [f'{base}{extension}', f'{base}_std{extension}']:
                if (directory / name).is_file():
                    names.add(name)
    return sorted(names)


def convert(registry=None, move_files=True):
    """
    Write every registry dataset's ``dataset.toml`` and move its input files.

    Parameters
    ----------
    registry : module, optional
        The registry; defaults to :mod:`pypeit_test.registry`.
    move_files : bool, optional
        Move the input files into the dataset directories.  If False, only the
        ``dataset.toml`` files are written.

    Returns
    -------
    ConversionReport
        What was done, and the problems found.
    """
    registry_module = default_registry if registry is None else registry
    datasets, ignored = registry_datasets(registry)
    report = ConversionReport(ignored=ignored)
    use_git = _in_git(paths.root_dir())
    for (instrument, setup), (raw, steps) in datasets.items():
        directory = paths.dataset_dir(instrument, setup)
        directory.mkdir(parents=True, exist_ok=True)

        if move_files:
            for name in _wanted_files(instrument, setup, steps):
                extension = Path(name).suffix
                if extension not in input_kinds():
                    continue
                found = [d / name for d in _source_dirs(extension) if (d / name).is_file()]
                if (directory / name).is_file():
                    report.conflicts += [
                        f'{source} (already in {directory})' for source in found
                    ]
                elif len(found) == 0:
                    report.missing.append(f'{instrument}/{setup}: {name}')
                elif len(found) > 1:
                    report.conflicts.append(f'{name} is in more than one of {found}')
                else:
                    _move(found[0], directory / name, use_git)
                    report.moved.append((found[0], directory / name))

        toml_file = directory / 'dataset.toml'
        if toml_file.is_file() and not _is_generated(toml_file):
            report.hand_written.append(toml_file)
            continue
        text = dataset_toml(
            instrument, setup, raw, steps,
            depends_on=registry_module.dataset_dependencies(instrument, setup)
        )
        if not toml_file.is_file() or toml_file.read_text() != text:
            toml_file.write_text(text)
            report.written.append(toml_file)

    expected = {paths.dataset_dir(i, s) / 'dataset.toml' for i, s in datasets}
    for toml_file in sorted(paths.datasets_dir().glob('*/*/dataset.toml')):
        if toml_file not in expected and _is_generated(toml_file):
            report.stale.append(toml_file)

    # Remove input directories the moves emptied.
    for extension in input_kinds():
        for directory in _source_dirs(extension):
            if directory.is_dir() and not any(directory.iterdir()):
                directory.rmdir()
    return report


def _same_steps_reordered(steps, other):
    """
    Check whether two lists hold the same steps, ignoring their order.

    Steps can't be hashed or sorted, so each step of ``other`` is matched against an
    unused, equal step of ``steps``.
    """
    if len(steps) != len(other):
        return False
    unmatched = list(steps)
    for step in other:
        if step not in unmatched:
            return False
        unmatched.remove(step)
    return True


def check_equivalence(registry=None):
    """
    Check that the ``dataset.toml`` files define the same steps as the registry.

    Parameters
    ----------
    registry : module, optional
        The registry; defaults to :mod:`pypeit_test.registry`.

    Returns
    -------
    list of str
        The differences found, and any ``dataset.toml`` that failed to load.  Empty
        if the two agree.  Datasets that are hand-written and not in the registry are
        not compared.
    """
    registry_module = default_registry if registry is None else registry
    datasets, _ = registry_datasets(registry)
    loaded, problems = config.load_datasets()
    by_name = {(d.instrument, d.setup): d for d in loaded}
    for (instrument, setup), (raw, steps) in datasets.items():
        name = f'{instrument}/{setup}'
        if (instrument, setup) not in by_name:
            problems.append(f'{name}: in the registry, but has no valid dataset.toml')
            continue
        dataset = by_name[(instrument, setup)]
        if dataset.raw != raw:
            problems.append(f'{name}: raw is "{dataset.raw}", the registry gives "{raw}"')
        if not dataset.development_test:
            problems.append(f'{name}: development_test is not true, but the registry runs it')
        depends_on = registry_module.dataset_dependencies(instrument, setup)
        if dataset.depends_on != depends_on:
            problems.append(
                f'{name}: depends_on is {dataset.depends_on}, the registry gives {depends_on}'
            )
        if dataset.steps != steps and _same_steps_reordered(dataset.steps, steps):
            problems.append(
                f'{name}: the same steps as the registry, in a different order.  The '
                'registry\'s all_tests order no longer matches the fixed order of step kinds '
                '(pypeit_test.config.step_classes); update one to match the other.'
            )
        elif dataset.steps != steps:
            n = min(len(steps), len(dataset.steps))
            first = next((i for i in range(n) if steps[i] != dataset.steps[i]), n)
            problems.append(
                f'{name}: steps differ from the registry from step {first+1}: the registry '
                f'has {steps[first] if first < len(steps) else "nothing"}, dataset.toml has '
                f'{dataset.steps[first] if first < len(dataset.steps) else "nothing"}'
            )
    for dataset in loaded:
        toml_file = dataset.directory / 'dataset.toml'
        if (dataset.instrument, dataset.setup) not in datasets and _is_generated(toml_file):
            problems.append(f'{dataset.name}: generated, but no longer in the registry')
    return problems


def _print_report(report):
    """
    Print what :func:`convert` did, and the problems found.

    Returns
    -------
    int
        The number of problems.
    """
    print(f'Wrote {len(report.written)} dataset.toml file(s); moved {len(report.moved)} '
          'input file(s).')
    sections = [
        ('Hand-written dataset.toml files left alone', report.hand_written, False),
        ('Registry entries for setups not in all_setups (never run; not converted)',
         report.ignored, False),
        ('Input files not found', report.missing, True),
        ('Input files found in more than one place (not moved)', report.conflicts, True),
        ('Generated dataset.toml files no longer in the registry (delete them)',
         report.stale, True)
    ]
    n_problems = 0
    for title, items, is_problem in sections:
        if len(items) == 0:
            continue
        print(f'\n{title}:')
        for item in items:
            print(f'    {item}')
        if is_problem:
            n_problems += len(items)
    return n_problems


def main(argv=None):
    """
    Run the converter from the command line.

    Parameters
    ----------
    argv : list of str, optional
        The arguments; if None, ``sys.argv[1:]`` is used.

    Returns
    -------
    int
        0 if there were no problems and the datasets agree with the registry, and 1
        otherwise.
    """
    parser = argparse.ArgumentParser(
        prog='python -m pypeit_test.convert',
        description='Write each registry dataset\'s dataset.toml and move its input files '
                    'into tests/datasets/<instrument>/<setup>/, then check that every '
                    'dataset.toml agrees with the registry.'
    )
    parser.add_argument(
        '--check', action='store_true', default=False,
        help='Only check that the dataset.toml files agree with the registry.'
    )
    parser.add_argument(
        '--no-move', action='store_true', default=False,
        help='Write the dataset.toml files, but do not move any input files.'
    )
    args = parser.parse_args(argv)

    n_problems = 0
    if not args.check:
        n_problems += _print_report(convert(move_files=not args.no_move))
    differences = check_equivalence()
    if len(differences) > 0:
        print('\nThe datasets do not agree with the registry:')
        for difference in differences:
            print(f'    {difference}')
    else:
        print('\nEvery registry dataset\'s dataset.toml agrees with the registry.')
    return 0 if n_problems == 0 and len(differences) == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
