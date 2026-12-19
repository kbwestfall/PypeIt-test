# PypeIt-test

This repository (`PypeIt-test/`) provides the test harness, input files and tests used
to validate [PypeIt](https://github.com/pypeit/PypeIt), the pure-Python spectroscopic
data-reduction pipeline, against real raw data from many supported spectrographs.  The
harness is a Python package, `pypeit_test`, installed with `pip install -e .`; it is a
testing tool, not something PypeIt users install for processing.

## Status: separation and refactor in progress

This repository is being separated from `PypeIt-development-suite` and refactored so
that each instrument/setup is tested on its own.  The plan is in the dev suite, on its
`dev-suite-restructure` branch, in `claude_prompts/dev-suite-restructure.md`.  Read it
before making structural changes here.

- Until the cut-over (the plan's Phase 10), the dev suite's `develop` branch remains
  authoritative for test development.  Its changes are merged into this repository
  regularly (the plan's section 3) with `tools/sync_devsuite`, which starts the merge,
  resolves the routine conflicts, and lists what must be ported by hand.  It never
  commits; the merge is committed with the current phase prefix.
- Every commit subject starts with the plan phase it belongs to, e.g.
  `Phase 2: ...`.
- Pull requests to this repository are not accepted before the cut-over.

## Relationship to the main PypeIt repository

- The main code repository (https://github.com/pypeit/PypeIt) is typically
  cloned as a sibling directory of this one; the clone's directory name varies
  between developers.  It has its own `AGENTS.md` describing its architecture,
  coding conventions, and development workflow.  Consult it when a test failure
  points at pipeline behavior rather than test setup.

- This repository **requires a development install of PypeIt** with its `dev` extra
  (`pip install -e ".[dev]"` in the main repo), so that `run_pypeit` and the other
  `pypeit/scripts` entry points are on `PATH`.  `PypeIt-test` itself is installed with
  `pip install -e .`, and supports the same Python versions as PypeIt.

- The two repos are versioned independently and are developed in tandem: a
  change to PypeIt that affects reduction results often requires a matching
  change to a `.pypeit` file, expected output, or test here.  Branches are
  frequently coordinated by name (see the Nautilus branch options under
  "Repository layout").

- A subset of the tests run here are the **same pytest unit tests** that live in
  the main repo's `pypeit/tests/` (invoked via the `pypeit_tests` test type,
  which `all` leaves out when `-i` or `-s` is given);
  the rest are integration/regression tests unique to this repo.

## Prerequisites and environment

- **`PYPEIT_TST`** environment variable must point to the top level of this repo.
  `pypeit_test` and the tests read it, through `src/pypeit_test/paths.py`.

- **`RAW_DATA/`** is large and is **not** committed to git (see `.gitignore`).
  It is hosted on a
  [Google Drive](https://drive.google.com/drive/folders/1oh19siB1-F0jjmY-F_jr73eA-TQYEiFW?usp=sharing)
  and is placed (or symlinked) at the top level of this repo.  Never add raw
  data, FITS files, or reduction outputs to the repo.

- Git-ignored working directories: `REDUX_OUT/` (the default output directory
  for reductions) and `QL_CALIB/` (the default output directory of
  `tools/build_ql_calibs`).

- For headless/GUI tests, `source tools/source_headless_test.sh` to set
  `QT_QPA_PLATFORM=offscreen` (a Qt backend must be installed; PypeIt installs
  `pyqt6` by default).

## Running the tests

**`README.rst` is the authority on how to run the tests**: the `pypeit_test`
command (`src/pypeit_test/runner.py`), its test types and options, running the
unit and vet tests directly with pytest, the harness's own tests, reports,
coverage, performance statistics, parallel and headless testing, and running on
Nautilus.  Read it before running or changing the tests.

**Keep `README.rst` consistent with the code.**  Any change to the test
framework (`src/pypeit_test/`, `tests/conftest.py`,
`tools/source_headless_test.sh`, etc.) must be verified against `README.rst`, and the
README updated in the same change if it no longer matches; e.g., the `pypeit_test -h`
listing must match the current output of `pypeit_test -h`.

## Repository layout

- **`pyproject.toml`** — the `pypeit-test` package: its dependency (`pypeit[dev]`),
  the `pypeit_test` console script, and the pytest settings (`testpaths = ["tests"]`,
  `--import-mode=importlib`).
- **`src/pypeit_test/`** — the test harness, an installable package:
  - `setups.py` and `registry.py` — **the single source of truth** for what the
    suite contains: the `all_setups` dict (instrument → setups) in `setups.py`, and
    in `registry.py` the per-test-type setup dicts (`_sensfunc`, `_quick_look`, …)
    plus `all_tests`, which defines test ordering and phases (PREP, REDUCE,
    AFTERBURN, QL). **Edit these files to add/modify instruments, setups, or tests.**
    Until the cut-over they stay authoritative for every dataset they define.
  - `config.py` — the `dataset.toml` schema, its loader, and `pypeit_test validate`'s
    checks.
  - `convert.py` — converts the registry into the dataset directories and checks that
    they agree (`python -m pypeit_test.convert`, or `--check`); removed at cut-over.
  - `pypeit_tests.py` — the old engine's `PypeItTest` subclasses that launch each
    kind of test as a child process.
  - `steps.py` — the new engine's steps: one class per PypeIt script, wrapping a
    `dataset.toml` step table, with its requirements, inputs, commands and expected
    outputs.  A new step kind needs a class here and a schema class in `config.py`
    (and, until the cut-over, a `PypeItTest` subclass and registry entries).
  - `engine.py` — the new engine, the default: dataset selection, plan
    expansion, the per-dataset jobs and their `test_state.json`, the pytest stages
    (read from JUnit XML), and reporting; also `pypeit_test plan` and
    `pypeit_test report --from`.
  - `timings.py` — `timings.json` and `pypeit_test timings`.
  - `schedule.py` — the new engine's scheduler: starts each dataset's job in order on
    the workers, admits it within the disk budget, and runs the cloud stages around it,
    with reference counts for shared raw directories and `depends_on`.
  - `cloud.py` — the cloud stages (FETCH, UPLOAD, CLEANUP) and the ledger of fetched
    files, `<outputdir>/fetched.json`; CLEANUP deletes only what the ledger lists.
  - `transport.py` — where FETCH reads (`HttpMirror`, `LocalMirror`) and UPLOAD writes
    (`S3Destination`, `LocalDestination`); the harness tests use the local ones.
  - `results.py` — the result records (`run.json`, each dataset's `result.json`, each
    global pytest run's `<name>.result.json`) that `--resume` and
    `pypeit_test report --from` read, and the choice of datasets a resumed run reruns.
  - `versions.py` — collects the software environments PypeIt's scripts record (the
    `PYPEIT_DEPENDENCIES` log line and `*.env.json` files) into `versions.json` and
    `environment.json`, per dataset and per run; also `pypeit_test versions`.  It parses
    the logs and files and never imports PypeIt's `pypeit.pkg.environment`, so it works
    with any PypeIt version.
  - `plugin.py` — the pytest plugin for the tests in the dataset directories, loaded
    by `tests/conftest.py`: the `dataset` fixture (a `DatasetContext`), the
    `--redux_out`, `--steps` and `--run_datasets` options, the `requires_steps` and
    `requires_datasets` markers, and the rule that `vet` directories are collected
    only with `--redux_out`.
  - `helpers/` — logic shared by the tests of more than one dataset, by topic
    (`images.py`, `setups.py`, `quicklook.py`, `step_by_step.py`, `wavecalib.py`,
    `echelle.py`, `slitmask.py`, `flexure.py`, `ncpu.py`, `fluxing.py`, `datacube.py`,
    `scattlight.py`, `fiber_skysub.py`, `spectrographs.py`, …).  Each helper module has
    a harness test module, `tests/test_helpers_<topic>.py`, that shows its checks pass
    *and* fail.
  - `runner.py` — the `pypeit_test` command: argument parsing, and the old engine's
    orchestration, threading and reporting.  The new engine is the default (the plan's
    Phase 9); the old one, `--engine old`, is kept for comparisons until the cut-over
    (Phase 10).
  - `paths.py` — the one place the test-suite paths are defined.
  - `kube/` — `pypeit_test kube`, which writes the Kubernetes jobs for the Nautilus
    cluster: `devsuite.py` (`kube devsuite`, the job that runs `pypeit_test` with the
    cloud stages) and `mirror_job.py` (`kube mirror`, the job that runs
    `tools/mirror_raw_data mirror`), dispatched by `command.py`; and `rclone.conf`, the
    `rclone` remotes (Google Drive and the S3 mirror), installed as package data.
    `tools/mirror_raw_data` reads `rclone.conf` from the checkout without importing
    PypeIt, so `kube/__init__.py` imports nothing.  `kube devsuite` selects the branches
    to test with `-p/--pypeit_branch` and `-d/--dev_branch`; note that `-p` means
    something different (`--prep_only`) in `pypeit_test`.
  - `tests/` — the harness's own tests, which need no raw data and run in CI;
    `tests/synthetic.py` builds synthetic PypeIt products and datasets for them.
- **`tests/`** — the PypeIt tests and their inputs:
  - `conftest.py` — loads `pypeit_test.plugin`.
  - `datasets/<instrument>/<setup>/` — one directory per dataset: its `dataset.toml`,
    its input files (`.pypeit`, `.sens`, `.flux`, `.coadd1d`, `.coadd2d`, `.tell`,
    `.flex`), and its own tests, in `unit/` (raw data only) and `vet/` (reduction
    products).  A directory without a `dataset.toml` is not a dataset and is ignored.
    Only datasets with `development_test = true` are in the development tests (full
    runs, `-i`, bare `-s`); the others are examples for users, run only when named as
    `-s <instrument>/<setup>`.  Every dataset's raw data must be hosted with
    `RAW_DATA`.  The `dataset.toml` files of registry datasets are generated by
    `convert.py`, always with `development_test = true`, and are not edited by hand.
  - `input_files/<kind>/` — input files of setups that aren't registered datasets, which
    no test reads.  A unit test that needs an input file of a setup with no reduction
    keeps it in a data-only dataset: a dataset with no `[[reduce]]` and no steps, only
    unit tests, listed in the registry's `_data_only_setups`.
  - `templates/` — the template `dataset.toml`, starter unit and vet test files, and a
    README on writing a dataset's tests, with the conventional test file names.
  - `MIGRATION.md` — the migration ledger: where each test of the former `unit/` and
    `vet/` directories went (deleted in the plan's Phases 7 and 6).
- **`RAW_DATA/`** (not committed) — raw frames organized as
  `RAW_DATA/<instrument>/<setup>/`, e.g. `RAW_DATA/shane_kast_blue/600_4310_d55/`.
- **`tools/`** — scripts run from a checkout: `build_ql_calibs` (build Quick-Look
  calibrations; writes to the directory given by the `QL_CALIB` environment variable,
  or `./QL_CALIB` if it is not set; the new engine points it at the dataset's own
  `<workdir>/QL_CALIB`), `source_headless_test.sh`, `sync_devsuite`
  (merge the dev suite's `develop`; removed at cut-over), and `mirror_raw_data` (below).
- **`test_priority_list`** — the old engine's slowest→fastest setup ordering for
  parallel scheduling; regenerated on a full passing run.
- **`timings.json`** — the authoritative run time and disk use of each registered
  dataset, as measured on Nautilus; the new engine orders the datasets by it.  A run
  never changes it: each run writes an updated copy to `<outputdir>/timings.json`, and
  replacing the committed copy is a decision for a pull request.  An update is
  warranted only when it would change the run order enough to lengthen a run (the
  report's simulated wall time, `timings.compare_order`); per-dataset changes, which
  vary by tens of percent between Nautilus runs, don't decide it.  A dataset with no
  entry runs last.
- **`tools/mirror_raw_data`** — copies `RAW_DATA` from Google Drive with `rclone`:
  `mirror` syncs it to the S3 mirror (`s3:pypeit/RAW_DATA`) and writes the mirror's
  `manifest.json`; `local` copies all of it, or the raw directories of the datasets
  `-i`/`-s` select, to the local `RAW_DATA` through the developer's own remote
  (`--remote` or `PYPEIT_RAW_DATA_REMOTE`), deleting nothing unless `--sync` is given.
  The manifest code is `src/pypeit_test/mirror.py`, standard library only, so mirror
  mode runs in a bare Python container.

The shared agent skills (`add-devsuite-setup`, `run-dev-suite`, `new-spectrograph`,
…) live in the dev suite's `.claude/skills/`, not here; the two repositories share one
workspace.

## Adding to the test suite

To add a new instrument/setup or test (per the header docs in
`src/pypeit_test/registry.py`):

1. Place the raw data under `$PYPEIT_TST/RAW_DATA/<instrument>/<setup>/` (and on
   the Google Drive), plus any needed `.pypeit`/afterburn input files in the
   dataset's directory, `tests/datasets/<instrument>/<setup>/`.
2. Add the instrument/setup to `all_setups` in `src/pypeit_test/setups.py`.
3. Add `instrument/setup` entries to the relevant per-test-type dicts in
   `src/pypeit_test/registry.py` for any additional tests desired.
4. To add a wholly new *type* of test: add a `PypeItTest` subclass in
   `pypeit_tests.py`, create a setup dict for it, and register it in `all_tests`
   with its factory, phase, and setups.  The converter must also learn to express it
   (a step class in `config.py` and a case in `convert.registry_step`), and the new
   engine to run it (a class in `steps.py`, listed in `steps.step_classes`).
5. Run `python -m pypeit_test.convert` to regenerate the `dataset.toml` files, then
   `pypeit_test validate`.

Until the cut-over, add new datasets and tests in the dev suite rather than here; they
reach this repository through the regular merges, and `tools/sync_devsuite` runs the
converter.  A dataset added only here has no registry entry: write its `dataset.toml`
by hand from `tests/templates/dataset.toml`; the converter leaves it alone.  This is
also how an example dataset, outside the development tests, is added: leave out
`development_test` (the old engine never runs it either way).

## When changing PypeIt, also update the test suite

- **A change that alters reduction results, parameters, or input-file
  formats**: update the affected `.pypeit`/afterburn input files and the
  vet tests that check the changed products.
- **A new spectrograph, or a new mode of an existing one**: add a test-suite
  setup (see "Adding to the test suite" above).
- **A renamed or removed PypeIt script, option, or API**: update the callers in
  `src/pypeit_test/pypeit_tests.py`, `src/pypeit_test/steps.py`,
  `src/pypeit_test/helpers/`, and the dataset directories' `unit/` and `vet/` tests.

## Coding Conventions

**The harness (`src/pypeit_test/`) and the tests (`tests/`) follow the conventions
below.**

As in the main repo, **these conventions apply to new code.**  Much of the
existing code does not yet follow them; it is migrated gradually, and only when
a developer asks for it.  Do not reformat or restyle code that you are not
otherwise changing.

### Inherited from the main repo

Follow the "Coding Conventions" section of `AGENTS.md` in the main PypeIt repo
(formatting, logic and numerics, structure and imports, and American English),
with these exceptions:

- **Docstrings:** only the NumPy style and the "opening `"""` alone on its
  line" rules apply, and only in `src/pypeit_test/`.  The Sphinx-specific rules
  (79-character wrapping, `r"""`, intersphinx roles, `ln`/`log`) do not apply,
  because this repo has no Sphinx documentation.  Tests do not require
  docstrings.
- **Not required:** the rules on module-level globals, `import ... as`, and
  attribution notes for adapted code.

### Specific to this repository

- **Tests are plain module-level functions**, not `TestX` classes.
- **Tests are deterministic**: random-number generators use fixed seeds.
- **Every `assert` carries a message describing the expected behavior.**
- **A dataset's tests use its `dataset` fixture**, and data from that dataset only:
  its raw data, its products (looked up with `find_one`/`find_all`/`product`, by
  pattern, never by index into a glob or by a time-stamped name), and its scratch
  directory, which is where they write anything.  A vet file names the steps it checks
  with `requires_steps`.  The one exception: a vet test may read the products of
  datasets its dataset lists in `depends_on` (generated from the registry's
  `_dataset_dependencies`), naming them with `requires_datasets` and reaching them
  through `dataset.dependency(name)`; it runs only when they are part of the same run
  and succeeded, and is skipped otherwise.  It never writes into their products.  A
  unit test may likewise read the raw data of datasets in `depends_on`, when the test
  can't be split (e.g. `pypeit_setup` separating two setups); it runs only when they
  are part of the run, and fails if their raw data is missing.  See
  `tests/templates/README.rst`.
- **Porting a dev-suite test change**: `tools/sync_devsuite` flags changes to the
  dev suite's `unit_tests/` and `vet_tests/`; port them into the matching dataset's
  `unit/` or `vet/` tests (`tests/MIGRATION.md` gives each old test's new location),
  putting logic used by more than one dataset in `src/pypeit_test/helpers/` (with
  harness tests).
- **Paths come from `pypeit_test.paths`**, never from the environment variable
  directly.  Import the module (`from pypeit_test import paths`), not its functions,
  so that pytest never collects a helper as a test.
- **Test data:** raw data goes in `RAW_DATA` (and on the Google Drive); small
  reference files live next to the tests that use them, in a `files/` directory
  (e.g. `tests/datasets/shane_kast_red/600_5000_d46/vet/files/`).
  This replaces the main repo's rule that test data never goes under a tests
  directory.
- **Sort directory listings** (`sorted(Path.glob(...))`) even more strictly
  than in the main repo: tests that walk `REDUX_OUT` or `RAW_DATA` must behave
  the same on macOS, Linux, and Nautilus.
- **When test code uses PypeIt's API:**
  - select frames with the `PypeItMetaData` query methods (`find_frames`,
    `find_frame_files`, ...) rather than operating on `fitstbl.table`
    directly;
  - use `from pypeit import log` and `PypeItError`, not the removed `msgs`
    interface;
  - do not call PypeIt's private (`_`-prefixed) functions.  The two repos are
    versioned independently, so such calls break silently when PypeIt is
    refactored.

## Constraints

- **No large/binary data in git**: raw data, FITS, PNG, JSON, YAML, TXT, logs,
  and notebooks are git-ignored (see `.gitignore`).  Because these patterns are
  ignored, a new file of one of these types will not appear in `git status`; a
  small file that genuinely must be tracked has to be added with `git add -f`.
- **Naming**: setup-specific input files follow `<instrument>_<setup>.<ext>`, with the
  setup in lower case; the old runner and the converter rely on this mapping (only
  `.sens` files are named explicitly in the registry).
- **Runtime and memory**: the full suite is long-running and memory-intensive;
  see `README.rst` before running it.

## Documentation

- This repo's user-facing instructions live in `README.rst`.
- The test-suite workflow is also documented in the main repo at
  `doc/dev/development.rst` and on
  [ReadTheDocs](https://pypeit.readthedocs.io/); those pages still describe the dev
  suite until the cut-over.
