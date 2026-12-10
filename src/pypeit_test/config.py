"""
The dataset configuration: the schema of ``dataset.toml``, its loader, and its
validation.

Each dataset (one instrument setup) has its own directory,
``tests/datasets/<instrument>/<setup>/``, holding a ``dataset.toml``, the dataset's
input files, and its tests.  The ``dataset.toml`` names the instrument and setup, the
raw-data directory, and the steps run on the dataset.  Each step kind is an array of
tables, ``[[kind]]``, with one table per step; e.g.

.. code-block:: toml

    instrument = "gemini_gnirs_echelle"
    setup = "32_SB_SXD"

    [[reduce]]
    pypeit_file = "gemini_gnirs_echelle_32_sb_sxd.pypeit"

    [[sensfunc]]
    std_file = "Science/spec1d_*S0206-HIP62745*.fits"
    sens_file = "gemini_gnirs_echelle_32_sb_sxd.sens"

The steps run in a fixed order of their kinds (that of :func:`step_classes`), and
steps of the same kind in the order they appear in the file.

A dataset whose vet tests read the products of other datasets names them with
``depends_on``, e.g. ``depends_on = ["vlt_xshooter/NIR"]``: the dataset's vet tests
run after those datasets finish, and a test that reads one of them is skipped unless
it was part of the same run and succeeded (see :mod:`pypeit_test.plugin`).

Only datasets with ``development_test = true`` are part of the development tests,
i.e. selected by a full run, an instrument, or a bare setup name; the others run only
when named as ``<instrument>/<setup>``.  A directory without a ``dataset.toml`` is not
a dataset, and is ignored.  ``tests/templates/
dataset.toml`` describes every key.

Loading a file (:func:`load_dataset`) checks its structure: unknown keys and step
kinds, missing or mistyped values, and missing input files are errors.
:func:`validate` also parses every input file with PypeIt's own input-file classes.
Neither needs raw data.
"""
import dataclasses
import logging
from pathlib import Path, PurePosixPath
import tomllib
import types
import typing

from pypeit import inputfiles
from pypeit import log

from . import paths


class ConfigError(Exception):
    """
    Raised when a ``dataset.toml`` file is invalid.

    Parameters
    ----------
    errors : list of str
        The problems found, one message each.
    """

    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__('\n'.join(self.errors))


def _input_file(parser, default=dataclasses.MISSING):
    """
    Declare a step field that names an input file in the dataset's directory.

    Parameters
    ----------
    parser : type
        The PypeIt input-file class (from :mod:`pypeit.inputfiles`) that reads the
        file.
    default : object, optional
        The default value; if not given, the field is required.

    Returns
    -------
    dataclasses.Field
        The field, with the parser in its metadata.
    """
    return dataclasses.field(default=default, metadata={'input_file': parser})


@dataclasses.dataclass(kw_only=True)
class Step:
    """
    Base class of the step kinds.

    Each subclass is one ``[[kind]]`` table in ``dataset.toml``.  Its fields are the
    table's keys; a field with a default is optional.  ``kind`` and ``stage`` are
    class attributes.

    Parameters
    ----------
    after : list of str, optional
        Step kinds of the same dataset that must run before this step, in addition
        to those implied by the fixed order of the kinds.
    """
    kind: typing.ClassVar[str] = ''
    stage: typing.ClassVar[str] = ''
    after: list[str] = dataclasses.field(default_factory=list)


@dataclasses.dataclass(kw_only=True)
class PypeItSetupStep(Step):
    """
    Run ``pypeit_setup`` to write the ``.pypeit`` file the reductions use.
    """
    kind = 'pypeit_setup'
    stage = 'PREP'


@dataclasses.dataclass(kw_only=True)
class CalibStepByStepStep(Step):
    """
    Run ``pypeit_run_to_calibstep`` for each calibration step.

    Parameters
    ----------
    files : list of str
        The science frames to process.
    detectors : list of str
        The detectors or mosaics, as passed to ``--det``.
    """
    kind = 'calib_step_by_step'
    stage = 'REDUCE'
    files: list[str]
    detectors: list[str]


@dataclasses.dataclass(kw_only=True)
class ReduceStep(Step):
    """
    Run ``run_pypeit``.

    Parameters
    ----------
    pypeit_file : str, optional
        The ``.pypeit`` file in the dataset's directory.  Required unless the
        dataset has a ``[[pypeit_setup]]`` step, whose file is then used (except for
        a standards reduction, which always names its file).
    std : bool, optional
        This is the reduction of the standard stars, with its own ``.pypeit`` file.
    calib_only : bool, optional
        Only reduce the calibrations (``run_pypeit -c``).
    ignore_calibs : bool, optional
        Ignore existing calibrations (``run_pypeit -m``).
    """
    kind = 'reduce'
    stage = 'REDUCE'
    pypeit_file: str | None = _input_file(inputfiles.PypeItFile, default=None)
    std: bool = False
    calib_only: bool = False
    ignore_calibs: bool = False


@dataclasses.dataclass(kw_only=True)
class NcpuStep(Step):
    """
    Reduce again with ``run_pypeit --ncpu``, for comparison with the serial reduction.

    Parameters
    ----------
    ncpu : int, optional
        The number of processes; at least 2.
    """
    kind = 'ncpu'
    stage = 'REDUCE'
    ncpu: int = 2


@dataclasses.dataclass(kw_only=True)
class StepByStepStep(Step):
    """
    Run ``pypeit_reduce_by_step`` for each reduction step.

    Parameters
    ----------
    files : list of str
        The science frames to process.
    detectors : list of str
        The detectors or mosaics, as passed to ``--det``.
    """
    kind = 'step_by_step'
    stage = 'REDUCE'
    files: list[str]
    detectors: list[str]


@dataclasses.dataclass(kw_only=True)
class SensfuncStep(Step):
    """
    Run ``pypeit_sensfunc``.

    Parameters
    ----------
    std_file : str
        Glob pattern for the standard star's ``spec1d`` file(s), relative to the
        reduction products (e.g. ``Science/spec1d_*Feige66*.fits``).
    sens_file : str, optional
        The ``.sens`` file in the dataset's directory.
    """
    kind = 'sensfunc'
    stage = 'AFTERBURN'
    std_file: str
    sens_file: str | None = _input_file(inputfiles.SensFile, default=None)


@dataclasses.dataclass(kw_only=True)
class FluxSetupStep(Step):
    """
    Run ``pypeit_flux_setup``.
    """
    kind = 'flux_setup'
    stage = 'AFTERBURN'


@dataclasses.dataclass(kw_only=True)
class FluxStep(Step):
    """
    Run ``pypeit_flux_calib``.

    Parameters
    ----------
    file : str
        The ``.flux`` file in the dataset's directory.
    """
    kind = 'flux'
    stage = 'AFTERBURN'
    file: str = _input_file(inputfiles.FluxFile)


@dataclasses.dataclass(kw_only=True)
class FlexureStep(Step):
    """
    Run ``pypeit_multislit_flexure``.

    Parameters
    ----------
    file : str
        The ``.flex`` file in the dataset's directory.
    """
    kind = 'flexure'
    stage = 'AFTERBURN'
    file: str = _input_file(inputfiles.FlexureFile)


@dataclasses.dataclass(kw_only=True)
class Collate1dStep(Step):
    """
    Run ``pypeit_collate_1d``.

    Parameters
    ----------
    files : list of str
        Glob patterns for the ``spec1d`` files, relative to the reduction products.
    options : dict, optional
        Further command-line options, in order.  A value of ``true`` gives the
        option alone (a flag); any other value is passed after the option.
    """
    kind = 'collate1d'
    stage = 'AFTERBURN'
    files: list[str]
    options: dict[str, str | int | float | bool] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass(kw_only=True)
class Coadd1dStep(Step):
    """
    Run ``pypeit_coadd_1dspec``.

    Parameters
    ----------
    file : str
        The ``.coadd1d`` file in the dataset's directory.
    """
    kind = 'coadd1d'
    stage = 'AFTERBURN'
    file: str = _input_file(inputfiles.Coadd1DFile)


@dataclasses.dataclass(kw_only=True)
class Coadd2dStep(Step):
    """
    Run ``pypeit_coadd_2dspec``.

    Parameters
    ----------
    file : str
        The ``.coadd2d`` file in the dataset's directory.
    """
    kind = 'coadd2d'
    stage = 'AFTERBURN'
    file: str = _input_file(inputfiles.Coadd2DFile)


@dataclasses.dataclass(kw_only=True)
class DatacubeSetupStep(Step):
    """
    Run ``pypeit_setup_datacube`` for one target.

    Parameters
    ----------
    target : str
        The target name.
    """
    kind = 'datacube_setup'
    stage = 'AFTERBURN'
    target: str


@dataclasses.dataclass(kw_only=True)
class DatacubeCoaddStep(Step):
    """
    Run ``pypeit_coadd_datacube`` for one target set up by ``[[datacube_setup]]``.

    Parameters
    ----------
    target : str
        The target name.
    """
    kind = 'datacube_coadd'
    stage = 'AFTERBURN'
    target: str


@dataclasses.dataclass(kw_only=True)
class DatacubeExtractStep(Step):
    """
    Run ``pypeit_extract_datacube`` for one target coadded by ``[[datacube_coadd]]``.

    Parameters
    ----------
    target : str
        The target name.
    """
    kind = 'datacube_extract'
    stage = 'AFTERBURN'
    target: str


@dataclasses.dataclass(kw_only=True)
class TellfitStep(Step):
    """
    Run ``pypeit_tellfit``.

    Parameters
    ----------
    coadd_file : str
        The coadded spectrum to fit, relative to the reduction products.
    file : str
        The ``.tell`` file in the dataset's directory.
    """
    kind = 'tellfit'
    stage = 'AFTERBURN'
    coadd_file: str
    file: str = _input_file(inputfiles.TelluricFile)


@dataclasses.dataclass(kw_only=True)
class QuickLookStep(Step):
    """
    Run ``pypeit_ql``.

    Parameters
    ----------
    name : str, optional
        Distinguishes the dataset's QL runs; the output goes to ``QL_<name>`` (or
        ``QL`` without a name).
    files : list of str
        The raw frames to reduce.
    options : dict, optional
        Further command-line options, in order.  A value of ``true`` gives the
        option alone (a flag); any other value is passed after the option.  The
        placeholder ``{calib_dir}`` stands for the calibrations of the dataset's
        reduction, and ``{archive_calib_dir}`` for the directory of archived
        calibrations.
    """
    kind = 'ql'
    stage = 'QL'
    name: str | None = None
    files: list[str]
    options: dict[str, str | int | float | bool] = dataclasses.field(default_factory=dict)


def step_classes():
    """
    Return the step classes, keyed by kind, in the order the kinds run.

    Returns
    -------
    dict
        Maps each step kind to its :class:`Step` subclass.
    """
    classes = [
        PypeItSetupStep, CalibStepByStepStep, ReduceStep, NcpuStep, StepByStepStep,
        SensfuncStep, FluxSetupStep, FluxStep, FlexureStep, Collate1dStep, Coadd1dStep,
        Coadd2dStep, DatacubeSetupStep, DatacubeCoaddStep, DatacubeExtractStep, TellfitStep,
        QuickLookStep
    ]
    return {cls.kind: cls for cls in classes}


def input_file_fields(step):
    """
    Return the input files a step names.

    Parameters
    ----------
    step : Step
        The step.

    Returns
    -------
    list of tuple
        One ``(file_name, parser)`` per input file the step sets, where ``parser``
        is the PypeIt input-file class that reads it.
    """
    return [
        (getattr(step, f.name), f.metadata['input_file'])
        for f in dataclasses.fields(step)
        if 'input_file' in f.metadata and getattr(step, f.name) is not None
    ]


@dataclasses.dataclass
class Dataset:
    """
    One dataset, as configured by its ``dataset.toml``.

    Parameters
    ----------
    instrument : str
        The instrument name.
    setup : str
        The setup name.
    directory : pathlib.Path
        The dataset's directory, ``tests/datasets/<instrument>/<setup>``.
    raw : str
        The raw-data directory, relative to ``RAW_DATA``.
    tags : list of str
        Labels for selecting datasets.
    steps : list of Step
        The steps, in the order they run.
    development_test : bool, optional
        The dataset is part of the development tests.
    depends_on : list of str, optional
        The datasets, ``<instrument>/<setup>``, whose products the vet tests read.
    """
    instrument: str
    setup: str
    directory: Path
    raw: str
    tags: list[str]
    steps: list[Step]
    development_test: bool = False
    depends_on: list[str] = dataclasses.field(default_factory=list)

    @property
    def name(self):
        """
        The dataset's name, ``<instrument>/<setup>``.
        """
        return f'{self.instrument}/{self.setup}'

    @property
    def raw_dir(self):
        """
        The dataset's raw-data directory, :func:`pypeit_test.paths.raw_data_dir`
        joined with :attr:`raw`.
        """
        return paths.raw_data_dir() / self.raw

    def input_files(self):
        """
        Return the input files the steps name, each once.

        Returns
        -------
        list of tuple
            One ``(path, parser)`` per input file, in the order the steps first name
            them, where ``parser`` is the PypeIt input-file class that reads it.
        """
        files = {}
        for step in self.steps:
            for name, parser in input_file_fields(step):
                files.setdefault(self.directory / name, parser)
        return list(files.items())


def _type_matches(value, annotation):
    """
    Check whether a value read from TOML has the type a step field declares.

    Parameters
    ----------
    value : object
        The value.
    annotation : type
        The field's type: ``str``, ``bool``, ``int``, ``float``, ``list[...]``,
        ``dict[str, ...]``, or a union of these (``None`` never matches, because
        TOML has no null).

    Returns
    -------
    bool
        True if the value matches.
    """
    origin = typing.get_origin(annotation)
    if origin is types.UnionType:
        return any(_type_matches(value, arm) for arm in typing.get_args(annotation))
    if origin is list:
        item = typing.get_args(annotation)[0]
        return isinstance(value, list) and all(_type_matches(v, item) for v in value)
    if origin is dict:
        item = typing.get_args(annotation)[1]
        return (
            isinstance(value, dict)
            and all(isinstance(k, str) and _type_matches(v, item) for k, v in value.items())
        )
    if annotation is type(None):
        return False
    if annotation is bool:
        return isinstance(value, bool)
    if annotation is int:
        return isinstance(value, int) and not isinstance(value, bool)
    if annotation is float:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, annotation)


def _type_name(annotation):
    """
    Return a readable name for a step field's type, for error messages.

    Parameters
    ----------
    annotation : type
        The field's type.

    Returns
    -------
    str
        E.g. ``str``, ``list[str]``, ``str or None``.
    """
    if typing.get_origin(annotation) is types.UnionType:
        arms = [arm for arm in typing.get_args(annotation) if arm is not type(None)]
        return ' or '.join(_type_name(arm) for arm in arms)
    if typing.get_origin(annotation) is None:
        return annotation.__name__
    return str(annotation)


def _build_step(cls, table, where, errors):
    """
    Build one step from its TOML table, recording any problems.

    Parameters
    ----------
    cls : type
        The step's class.
    table : dict
        The table read from the file.
    where : str
        Identifies the table in error messages.
    errors : list of str
        Problems are appended here.

    Returns
    -------
    Step or None
        The step, or None if the table has problems.
    """
    fields = {f.name: f for f in dataclasses.fields(cls)}
    n_errors = len(errors)
    for key in sorted(set(table) - set(fields)):
        errors.append(f'{where}: unknown key "{key}"')
    for name, f in fields.items():
        required = (
            f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
        )
        if name not in table:
            if required:
                errors.append(f'{where}: missing required key "{name}"')
            continue
        if not _type_matches(table[name], f.type):
            errors.append(
                f'{where}: "{name}" must be {_type_name(f.type)}, not '
                f'{type(table[name]).__name__}'
            )
    if len(errors) > n_errors:
        return None
    return cls(**table)


def _check_options(step, where, placeholders, errors):
    """
    Check a step's ``options`` table.

    Parameters
    ----------
    step : Collate1dStep or QuickLookStep
        The step.
    where : str
        Identifies the table in error messages.
    placeholders : list of str
        The placeholders (e.g. ``{calib_dir}``) allowed as values.
    errors : list of str
        Problems are appended here.
    """
    for option, value in step.options.items():
        if not option.startswith('-'):
            errors.append(f'{where}: option "{option}" must start with "-"')
        if value is False:
            errors.append(
                f'{where}: option "{option}" is false; give a flag as true, or leave it out'
            )
        if isinstance(value, str) and value.startswith('{') and value not in placeholders:
            allowed = ', '.join(placeholders) if len(placeholders) > 0 else 'none'
            errors.append(
                f'{where}: option "{option}" has unknown placeholder {value} (allowed: '
                f'{allowed})'
            )


def _check_steps(dataset, errors):
    """
    Check the rules that involve more than one table of a dataset.

    Parameters
    ----------
    dataset : Dataset
        The dataset, with its steps built.
    errors : list of str
        Problems are appended here.
    """
    by_kind = {}
    for step in dataset.steps:
        by_kind.setdefault(step.kind, []).append(step)
    path = dataset.directory / 'dataset.toml'

    if len(by_kind.get('pypeit_setup', [])) > 1:
        errors.append(f'{path}: at most one [[pypeit_setup]] is allowed')
    has_setup = 'pypeit_setup' in by_kind
    for i, step in enumerate(by_kind.get('reduce', [])):
        where = f'{path}: [[reduce]] #{i+1}'
        if step.std and step.pypeit_file is None:
            errors.append(f'{where}: a standards reduction (std = true) needs "pypeit_file"')
        elif not step.std and has_setup and step.pypeit_file is not None:
            errors.append(
                f'{where}: "pypeit_file" is not allowed, because [[pypeit_setup]] writes '
                'the .pypeit file'
            )
        elif not step.std and not has_setup and step.pypeit_file is None:
            errors.append(f'{where}: missing "pypeit_file" (there is no [[pypeit_setup]])')

    if 'reduce' not in by_kind:
        others = sorted(set(by_kind) - {'pypeit_setup'})
        if len(others) > 0 or has_setup:
            errors.append(
                f'{path}: a dataset with no [[reduce]] is data-only and can have no other '
                f'steps (found: {", ".join(sorted(by_kind))})'
            )

    for i, step in enumerate(by_kind.get('ncpu', [])):
        if step.ncpu < 2:
            errors.append(f'{path}: [[ncpu]] #{i+1}: "ncpu" must be at least 2')

    for kind in ['calib_step_by_step', 'step_by_step', 'collate1d', 'ql']:
        for i, step in enumerate(by_kind.get(kind, [])):
            where = f'{path}: [[{kind}]] #{i+1}'
            if len(step.files) == 0:
                errors.append(f'{where}: "files" is empty')
            if hasattr(step, 'detectors') and len(step.detectors) == 0:
                errors.append(f'{where}: "detectors" is empty')

    for i, step in enumerate(by_kind.get('collate1d', [])):
        _check_options(step, f'{path}: [[collate1d]] #{i+1}', [], errors)
    names = []
    for i, step in enumerate(by_kind.get('ql', [])):
        _check_options(
            step, f'{path}: [[ql]] #{i+1}', ['{calib_dir}', '{archive_calib_dir}'], errors
        )
        if step.name in names:
            label = (
                'more than one [[ql]] has no "name"' if step.name is None
                else f'more than one [[ql]] has name "{step.name}"'
            )
            errors.append(f'{path}: {label}')
        names.append(step.name)

    for kind, needs in [('datacube_coadd', 'datacube_setup'),
                        ('datacube_extract', 'datacube_coadd')]:
        available = [step.target for step in by_kind.get(needs, [])]
        for i, step in enumerate(by_kind.get(kind, [])):
            if step.target not in available:
                errors.append(
                    f'{path}: [[{kind}]] #{i+1}: target "{step.target}" has no [[{needs}]]'
                )

    for step in dataset.steps:
        for kind in step.after:
            if kind not in by_kind:
                errors.append(
                    f'{path}: [[{step.kind}]]: "after" names "{kind}", which this dataset '
                    'does not have'
                )

    for name, _ in [item for step in dataset.steps for item in input_file_fields(step)]:
        if '/' in name or '\\' in name:
            errors.append(
                f'{path}: input file "{name}" must be a file name in the dataset\'s directory, '
                'not a path'
            )
        elif not (dataset.directory / name).is_file():
            errors.append(f'{path}: input file "{name}" does not exist in {dataset.directory}')


def load_dataset(path):
    """
    Load and check one ``dataset.toml``.

    Parameters
    ----------
    path : str or pathlib.Path
        The file, ``tests/datasets/<instrument>/<setup>/dataset.toml``.

    Returns
    -------
    Dataset
        The dataset.

    Raises
    ------
    ConfigError
        Raised if the file is invalid; its ``errors`` lists every problem found.
    """
    path = Path(path)
    try:
        with path.open('rb') as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError([f'{path}: not valid TOML: {e}']) from e

    classes = step_classes()
    errors = []
    top_level = {
        'instrument': str, 'setup': str, 'raw': str, 'tags': list[str],
        'development_test': bool, 'depends_on': list[str]
    }
    for key in sorted(set(data) - set(top_level) - set(classes)):
        errors.append(f'{path}: unknown key or step kind "{key}"')
    for key, annotation in top_level.items():
        if key in ['instrument', 'setup'] and key not in data:
            errors.append(f'{path}: missing required key "{key}"')
        elif key in data and not _type_matches(data[key], annotation):
            errors.append(f'{path}: "{key}" must be {_type_name(annotation)}')
    if len(errors) > 0:
        raise ConfigError(errors)

    instrument, setup = data['instrument'], data['setup']
    directory = path.parent
    if (directory.parent.name, directory.name) != (instrument, setup):
        errors.append(
            f'{path}: instrument and setup ("{instrument}", "{setup}") must match the '
            f'directory, {directory.parent.name}/{directory.name}'
        )
    raw = data.get('raw', f'{instrument}/{setup}')
    if PurePosixPath(raw).is_absolute() or '..' in PurePosixPath(raw).parts:
        errors.append(f'{path}: "raw" must be a path relative to RAW_DATA, not "{raw}"')

    depends_on = data.get('depends_on', [])
    for name in depends_on:
        if len(name.split('/')) != 2 or '' in name.split('/'):
            errors.append(f'{path}: depends_on: "{name}" must be <instrument>/<setup>')
        elif name == f'{instrument}/{setup}':
            errors.append(f'{path}: depends_on: a dataset can\'t depend on itself')
    if len(set(depends_on)) != len(depends_on):
        errors.append(f'{path}: depends_on names a dataset more than once')

    steps = []
    for kind, cls in classes.items():
        if kind not in data:
            continue
        tables = data[kind]
        if not isinstance(tables, list) or not all(isinstance(t, dict) for t in tables):
            errors.append(f'{path}: "{kind}" must be an array of tables, written [[{kind}]]')
            continue
        for i, table in enumerate(tables):
            step = _build_step(cls, table, f'{path}: [[{kind}]] #{i+1}', errors)
            if step is not None:
                steps.append(step)

    dataset = Dataset(
        instrument=instrument, setup=setup, directory=directory, raw=raw,
        tags=data.get('tags', []), steps=steps,
        development_test=data.get('development_test', False), depends_on=depends_on
    )
    if len(errors) == 0:
        _check_steps(dataset, errors)
        if len(depends_on) > 0 and not any(step.kind == 'reduce' for step in steps):
            errors.append(f'{path}: depends_on needs a [[reduce]]: only vet tests use it')
    if len(errors) > 0:
        raise ConfigError(errors)
    return dataset


def load_datasets(root=None):
    """
    Load every dataset under a directory.

    Parameters
    ----------
    root : str or pathlib.Path, optional
        The directory holding ``<instrument>/<setup>/dataset.toml``; defaults to
        :func:`pypeit_test.paths.datasets_dir`.

    Each ``<instrument>/<setup>`` directory with a ``dataset.toml`` is a dataset;
    directories without one are ignored (see :func:`directories_without_config`).

    Returns
    -------
    datasets : list of Dataset
        The datasets that loaded, sorted by name.
    errors : list of str
        The problems found in the ``dataset.toml`` files.
    """
    root = paths.datasets_dir() if root is None else Path(root)
    datasets = []
    errors = []
    for toml_file in sorted(root.glob('*/*/dataset.toml')):
        try:
            datasets.append(load_dataset(toml_file))
        except ConfigError as e:
            errors += e.errors
    return datasets, errors + dependency_problems(datasets)


def _dependency_cycle(name, depends_on, path):
    """
    Return a cycle of ``depends_on`` reachable from a dataset, as a list of names that
    starts and ends with the same dataset, or None if there is none.

    ``depends_on`` maps each dataset's name to the names it depends on, and ``path`` is
    the chain of names that led to ``name``.
    """
    if name in path:
        return path[path.index(name):] + [name]
    for other in depends_on.get(name, []):
        cycle = _dependency_cycle(other, depends_on, path + [name])
        if cycle is not None:
            return cycle
    return None


def dependency_problems(datasets):
    """
    Check the ``depends_on`` of a set of datasets: each name must be one of the
    datasets, and the dependencies must not form a cycle.

    Parameters
    ----------
    datasets : list of Dataset
        The datasets.

    Returns
    -------
    list of str
        The problems found.
    """
    depends_on = {d.name: d.depends_on for d in datasets}
    problems = []
    for dataset in datasets:
        unknown = [name for name in dataset.depends_on if name not in depends_on]
        if len(unknown) > 0:
            problems.append(
                f'{dataset.directory / "dataset.toml"}: depends_on names unknown '
                f'dataset(s) {", ".join(unknown)}'
            )
    reported = set()
    for dataset in datasets:
        cycle = _dependency_cycle(dataset.name, depends_on, [])
        if cycle is not None and frozenset(cycle) not in reported:
            reported.add(frozenset(cycle))
            problems.append(f'depends_on forms a cycle: {" -> ".join(cycle)}')
    return problems


def directories_without_config(root=None):
    """
    Return the ``<instrument>/<setup>`` directories that have no ``dataset.toml``.

    They are not datasets, so they are ignored; ``pypeit_test validate`` lists them,
    in case one was meant to be a dataset.

    Parameters
    ----------
    root : str or pathlib.Path, optional
        The directory holding ``<instrument>/<setup>/``; defaults to
        :func:`pypeit_test.paths.datasets_dir`.

    Returns
    -------
    list of pathlib.Path
        The directories, sorted.
    """
    root = paths.datasets_dir() if root is None else Path(root)
    return sorted(
        p for p in root.glob('*/*') if p.is_dir() and not (p / 'dataset.toml').is_file()
    )


class _WarningCollector(logging.Handler):
    """
    Logging handler that keeps the messages of the warnings it receives.
    """

    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.messages = []

    def emit(self, record):
        """
        Keep the record's message.
        """
        self.messages.append(record.getMessage())


def validate(datasets):
    """
    Parse every input file of the datasets with PypeIt's input-file classes.

    The structure of each ``dataset.toml``, including that its input files exist,
    is checked when it is loaded; this adds the check that PypeIt can read them.
    PypeIt's log output is suppressed while the files are read; its warnings are
    collected and returned instead.

    Parameters
    ----------
    datasets : list of Dataset
        The loaded datasets.

    Returns
    -------
    errors : list of str
        The problems found, one per file PypeIt could not read.
    warnings : list of str
        The warnings PypeIt logged while reading the files, each prefixed by the
        file's path; e.g. about deprecated formats.
    """
    errors = []
    warnings = []
    level = log.sh.level
    log.sh.setLevel(logging.CRITICAL)
    collector = _WarningCollector()
    log.addHandler(collector)
    try:
        for dataset in datasets:
            for path, parser in dataset.input_files():
                collector.messages.clear()
                try:
                    parser.from_file(str(path))
                except Exception as e:
                    errors.append(f'{path}: PypeIt could not read it: {e}')
                warnings += [f'{path}: {message}' for message in collector.messages]
    finally:
        log.removeHandler(collector)
        log.sh.setLevel(level)
    return errors, warnings
