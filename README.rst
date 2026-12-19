PypeIt-test: the test suite for the Python Spectroscopic Data Reduction Pipeline (PypeIt)
=========================================================================================

.. note::

    **This repository is pre-release.**  It is being separated from
    `PypeIt-development-suite <https://github.com/pypeit/PypeIt-development-suite>`__
    and refactored.  Until the cut-over, the development suite remains
    authoritative for test development, and pull requests to this repository are
    not accepted.

This repository provides the test harness, input files and tests used to test
`PypeIt <https://github.com/pypeit/PypeIt>`__ on real data.

Installation
------------

``PypeIt-test`` requires a development installation of PypeIt, with its ``dev``
extra.  For example, from a clone of the PypeIt repository:

.. code-block:: console

    pip install -e ".[dev]"

Then clone this repository and install it:

.. code-block:: console

    git clone <PypeIt-test repository URL> PypeIt-test
    cd PypeIt-test
    pip install -e .

This installs the ``pypeit_test`` command.  The command and the tests expect an
environment variable, ``PYPEIT_TST``, that points to the top level of the
``PypeIt-test`` checkout.  For example,

 - If you use c-shell, add the following to your ``~/.cshrc``:

   .. code-block:: console

    setenv PYPEIT_TST ${HOME}/PypeIt-test

 - If you use zsh (the default shell on macOS) or bash, add the following to
   your ``~/.zshrc`` for zsh or, for bash, your ``~/.bashrc`` or
   ``~/.bash_profile``:

   .. code-block:: console

    export PYPEIT_TST=${HOME}/PypeIt-test

Until the cut-over, PypeIt's own documentation build still uses ``PYPEIT_DEV``,
pointing to the development suite.

Data Access
-----------

Given its volume, this repo does not contain the raw data.  Instead the
raw test data are hosted in a
`Google Drive <https://drive.google.com/drive/folders/1oh19siB1-F0jjmY-F_jr73eA-TQYEiFW?usp=sharing>`__.

The easiest way to access the test data is to download and use `Google Drive
for desktop <https://support.google.com/googleone/answer/10838124>`__.  Google
Drive for desktop is a Dropbox-like application that syncs your Google Drive
with a local directory on your machine.

Using Google Drive for desktop, you will be able to access the test data under
your local Google Drive mount point, at a path like:

``<Google Drive mount point>/My Drive/PypeIt-development-suite/``

The location of the mount point depends on your operating system and the
version of Google Drive for desktop; check the application's preferences if
you are unsure.

If ``PypeIt-development-suite`` does not appear under ``My Drive``, go to the
Google Drive web interface, find it under ``Shared with me``, right click it, and
select ``Add shortcut to drive``.

If you cannot or would rather not use Google Drive for desktop, you can simply
download the appropriate files directly using the Google Drive web interface
(although this can be a bit onerous and does not keep in sync with the remote
Google Drive). Alternately you can use `rclone <https://rclone.org/>`__, through
``tools/mirror_raw_data local``.  Configure an ``rclone`` remote for your Google
Drive, and give the path of ``RAW_DATA`` on it with ``--remote`` or the
``PYPEIT_RAW_DATA_REMOTE`` environment variable.  The tool copies all of
``RAW_DATA``, or only the raw directories of the datasets you select with ``-i``
and ``-s`` (as ``pypeit_test`` selects them), into ``$PYPEIT_TST/RAW_DATA`` (or
``--dest``):

.. code-block:: console

    export PYPEIT_RAW_DATA_REMOTE="mydrive:PypeIt-development-suite/RAW_DATA"
    $PYPEIT_TST/tools/mirror_raw_data local -i shane_kast_blue
    $PYPEIT_TST/tools/mirror_raw_data local --dry-run

It never deletes a local file unless you add ``--sync``, which also deletes local
files that are no longer on the Google Drive (only within the selected raw
directories, if you selected any).

An ``rclone`` Google Drive remote lists ``My Drive``, so if
``PypeIt-development-suite`` is only under ``Shared with me``, ``rclone`` reports
``directory not found``.  To reach the shared folder, set ``rclone``'s
``shared_with_me`` option, either in the remote path (requires ``rclone`` 1.55
or later):

.. code-block:: console

    export PYPEIT_RAW_DATA_REMOTE="mydrive,shared_with_me:PypeIt-development-suite/RAW_DATA"

or through its environment variable:

.. code-block:: console

    export PYPEIT_RAW_DATA_REMOTE="mydrive:PypeIt-development-suite/RAW_DATA"
    export RCLONE_DRIVE_SHARED_WITH_ME=true

``rclone`` 1.54 and later also follow a ``My Drive`` shortcut to the folder (see
above), in which case neither option is needed.

The Google Drive contains the ``RAW_DATA`` directory that must be accessible
for testing PypeIt (see below).

  - If you download the data directly from the Google Drive, place it in
    your ``PypeIt-test`` directory.  **Make sure that you *do not* add this
    directory to the repo!**

  - If you're using Google Drive for desktop, add a symlink to your
    ``PypeIt-test`` directory as follows (be sure to quote the path, otherwise
    the space in "My Drive" will cause problems):

    .. code-block:: console

        cd $PYPEIT_TST
        ln -s "<Google Drive mount point>/My Drive/PypeIt-development-suite/RAW_DATA" RAW_DATA

Testing PypeIt
--------------

This suite includes several examples of the PypeIt data reduction process
for some of the supported instruments.

The tests are run with the ``pypeit_test`` command, which works from any
directory.  It requires the PypeIt ``run_pypeit`` script to be on your ``PATH``
and the ``PYPEIT_TST`` environment variable to be set (see above). It has one
required argument, the type of tests to run.

.. code-block:: console

    $ pypeit_test all

The above runs all pypeit tests, including the unit tests in the PypeIt
installation. To run a subset of tests you can specify one or more test type. For example:

.. code-block:: console

    # Run the non-pytest tests, similar to develop in prior versions
    $ pypeit_test reduce afterburn ql

    # Run reduce tests followed by the vet pytest tests
    $ pypeit_test reduce vet

All of the supported test test types are shown in the table below.

============= ==============================================================================================================
Test Type     Description
============= ==============================================================================================================
pypeit_tests  Runs the pytest tests installed with PypeIt in pypeit/tests. These tests are self contained and can run in CI. With ``-i`` or ``-s``, ``all`` leaves them out; they then run only if named.
unit          Runs each dataset's ``unit/`` tests, which need only raw data (not with ``--engine old``).
reduce        Runs the reduction tests that call run_pypeit directly.
afterburn     Runs the PypeIt tests that directly call PypeIt post-reduction tools (e.g. flux calibration, coadding, etc). ``after`` is accepted as an alias.
ql            Runs the Quick Look tests.
vet           Runs each dataset's ``vet/`` tests, which check the products of earlier steps (not with ``--engine old``). A test whose steps did not succeed is skipped, and a dataset that has never run in the output directory is reported as not run, so ``vet`` alone checks the products of an earlier run.
all           Runs all of the above, in the order listed above; later test types depend on the results of earlier ones.
list          This does not run any tests, instead it lists all of the supported instruments and setups. (See below).
validate      This does not run any tests, instead it checks every ``tests/datasets/<instrument>/<setup>/dataset.toml`` and parses the input files it names. It needs no raw data, and exits with status 1 if it finds any problem. Warnings PypeIt logs while reading the files are counted; ``-v`` lists them.
plan          This does not run any tests, instead it shows what the new engine would run for the test types and selection that follow it, and the raw directories needed; ``--json`` prints it as JSON. (See `The new engine`_.)
timings       This does not run any tests, instead it compares the timings a run measured with the authoritative ``timings.json``. It takes its own options; see ``pypeit_test timings -h``. (See `The new engine`_.)
============= ==============================================================================================================

``pypeit_test`` exits with status 0 only if every requested test passed.
Otherwise the exit status is the number of failed PypeIt tests plus the number
of failed pytest runs (``pypeit_tests``, ``unit``, ``vet``), capped at 255.  A
pytest run that collects no tests counts as failed.

Running Unit and Vet tests separately
-------------------------------------

The unit and vet tests can also be run directly using pytest.  They live in the dataset
directories, as ``tests/datasets/<instrument>/<setup>/unit/`` and ``vet/``.  Where each
test of the former ``tests/unit`` and ``tests/vet`` went is listed in
``tests/MIGRATION.md``.

- **Unit tests** need only the dataset's raw data.  Plain ``pytest``, run at the top
  level, runs every unit test (and no harness tests): those of every dataset.  It needs
  all of ``RAW_DATA``: a dataset's unit tests fail, naming the missing directory, if its
  raw data is missing.  To run some, select them by path.
- **Vet tests** check the products of an earlier run, so they need ``--redux_out``,
  the run's output directory.  Without it, directories named ``vet`` are not
  collected.

.. code-block:: console

    $ cd $PYPEIT_TST

    # Run all unit tests
    $ pytest

    # Run the unit tests of one dataset
    $ pytest tests/datasets/shane_kast_blue/600_4310_d55/unit

    # Run the vet tests of one dataset, on the products of a run of the new engine
    $ pytest tests/datasets/shane_kast_blue/600_4310_d55/vet --redux_out REDUX_OUT

    # Run the vet tests of every dataset, on the products of a run of the new engine
    $ pytest tests/datasets/*/*/vet --redux_out REDUX_OUT

A dataset's vet test is skipped, with the reason, if a step whose products it checks did
not succeed according to the dataset's ``test_state.json`` (written by the new engine),
so a failure is reported once, at the step.  A vet file names those steps with a
marker, e.g. ``pytestmark = pytest.mark.requires_steps('sensfunc', 'flux')``; a file
without one checks the reduction (``reduce``).  ``--steps flux`` selects only the vet
tests that depend on the named step kinds.

A few vet tests also read the products of other datasets, e.g. to flux and coadd the
VIS and NIR arms of X-Shooter together.  Their dataset lists those datasets in
``depends_on`` in its ``dataset.toml``, and each such test names the ones it reads with
``@pytest.mark.requires_datasets(...)``.  The new engine runs the dataset's vet tests
after those datasets finish.  Such a test runs only if every dataset it reads is part of
the same ``pypeit_test`` run and succeeded in it; otherwise it is skipped, and the
report and the log give the reason.  So ``-s vlt_xshooter/VIS_2x1`` alone skips the
VIS+NIR test; select its datasets too, e.g. ``-i vlt_xshooter``, to run it.  A selected
dataset counts as part of the run even if it has nothing to do in it.

A few unit tests likewise read the raw data of other datasets, e.g. to check that
``pypeit_setup`` separates two setups of one instrument.  They are declared the same
way, run only if those datasets are part of the run (skipped otherwise), and fail if
their raw data is missing.  The unit tests don't wait for those datasets' jobs.

A dataset with no ``[[reduce]]`` is *data-only*: it registers raw data that only its
unit tests read, and it has no steps.

The tests of a dataset use its ``dataset`` fixture, which gives them their dataset's
raw-data and output directories, file lookups that fail clearly when the wrong number of
files match, and a scratch directory for anything they write.  See
``tests/templates/README.rst`` for how to write them.

See the `pytest docs <https://docs.pytest.org/>`__ for more information on running pytest.

Testing the test harness
------------------------

The code that runs the tests is the ``pypeit_test`` Python package, in
``src/pypeit_test/``.  Its own tests are in ``src/pypeit_test/tests/`` and are run
with:

.. code-block:: console

    $ pytest --pyargs pypeit_test

These tests do not run PypeIt and need no raw data.  They are also run by the
repository's continuous integration.

Selecting test setups and instruments to test
---------------------------------------------

The ``-i`` and ``-s`` options to ``pypeit_test`` can be used to select multiple
instruments and setups to test. Setups can be specified in conjunction with
an instrument or by using a ``/`` between instrument and setup name. For example:

.. code-block:: console

    # Run all of pytest tests and all of the shane_kast_blue and shane_kast_red tests
    $ pypeit_test all -i shane_kast_blue shane_kast_red

    # Run one reduce test from shane_kast_blue and shane_kast_red respectively
    $ pypeit_test reduce -i shane_kast_blue shane_kast_red -s 600_4310_d55 600_7500_d57

    # Run the same tests as above, using the / syntax
    $ pypeit_test reduce -s shane_kast_blue/600_4310_d55 shane_kast_red/600_7500_d57

Run ``pypeit_test list`` to see a list of all supported instruments and setups.

The new engine
--------------

``pypeit_test`` has two engines.  The new one, described here, is the default.  The old
one, selected with ``--engine old``, is kept for comparisons until the cut-over to this
repository, when it is removed.  Both run the same steps, from the same input files,
into the same output directories, but the old engine doesn't run the datasets'
``unit/`` and ``vet/`` tests or accept the options marked "New engine only".

.. code-block:: console

    $ pypeit_test reduce afterburn ql -t 4 -i shane_kast_blue

**How it runs.**  Each dataset (one instrument setup, configured by its
``tests/datasets/<instrument>/<setup>/dataset.toml``) is an independent job, and ``-t``
jobs run at once, the slowest first.  A job runs the dataset's own ``unit/`` tests (if
it has any), its steps in dependency order, and its own ``vet/`` tests.  PypeIt's own
tests (``pypeit_tests``) run once, before the jobs, unless ``-i`` or ``-s`` is given
(see the test types above).  With only ``vet`` requested, a job runs no steps, and the vet tests check the products already in
the output directory; a dataset that has never run there is reported as not run.

- A step that fails skips only the steps that need its products; the dataset's other
  steps still run.  (The old engine skips everything after the first failure.)
- A step also fails if it exits with status 0 but doesn't write the products it should
  (e.g. ``run_pypeit`` without a ``spec2d`` file).
- A dataset whose raw data or input files are missing is not run, and counts as one
  failure; the other datasets still run.
- The exit status is the number of failed steps, plus failed pytest tests, plus
  datasets that couldn't run, capped at 255.

**Where things go.**  For each dataset, in ``<outputdir>/<instrument>/<setup>/``:

- ``logs/<step>.log``: each step's log (several for a step that runs several
  commands);
- ``test_state.json``: the latest result of each step and pytest stage, kept across
  runs;
- ``pytest/``: the JUnit XML results and the console output of its pytest runs.

The run's own log is ``<outputdir>/pypeit_test.log``, and the global pytest run
(``pypeit_tests``) writes to ``<outputdir>/pytest/``.  The quick-look calibrations that
``tools/build_ql_calibs`` builds go to the dataset's own ``QL_CALIB`` directory,
not a shared ``<outputdir>/QL_CALIB``.

**Which datasets exist.**  A dataset is a directory
``tests/datasets/<instrument>/<setup>/`` with a ``dataset.toml``; directories without
one are ignored, and can't be run.  A dataset is part of the *development tests* only
if its ``dataset.toml`` sets ``development_test = true`` (the default is false).  The
others are kept as examples, with their input files, for users to check out: they are
validated like the rest, but run only when named explicitly, and are left out of the
timings.  The raw data of every dataset, in the development tests or not, must be
hosted with the rest of ``RAW_DATA``.

**Selecting datasets.**  The rules of ``-i`` and ``-s`` are strict:

- With neither, every dataset in the development tests is selected.
- ``-i`` selects the datasets of each instrument that are in the development tests.
  An unknown instrument is an error, as is one with no such dataset.
- ``-s setup`` (no instrument) selects the datasets of that name in the development
  tests, across all instruments, or among the ``-i`` instruments if given.  A name that
  matches nothing is an error, as is an ``-i`` instrument that has none of the named
  setups.
- ``-s instrument/setup`` selects that dataset, whether or not it is in the development
  tests; this is the only way to run one that isn't.  An unknown dataset is an error.

Reports mark a dataset outside the development tests "(not in development tests)".

**Selecting steps.**

- ``--steps sensfunc,flux`` runs only steps of those kinds, plus the steps they need
  (e.g. the reduction and ``sensfunc`` for ``flux``).  The kinds must belong to the
  requested test types.  It runs no unit tests, and only the vet tests that depend on
  those kinds (see `Running Unit and Vet tests separately`_).
- ``--reuse`` skips a needed (not named) step if ``test_state.json`` records a success
  with the same PypeIt version and the same inputs (its ``dataset.toml`` table, input
  files, and raw-file names and sizes), and its products still exist.  So this reruns
  only the flux calibration of one dataset, and its vet tests:

  .. code-block:: console

      $ pypeit_test afterburn vet --steps flux --reuse -s shane_kast_blue/600_4310_d55

- ``--no-deps`` runs exactly the named kinds, on whatever products exist.

**Seeing the plan.**  ``plan`` shows what a run would do, without running it:

.. code-block:: console

    $ pypeit_test plan reduce afterburn -i gemini_gmos
    $ pypeit_test plan --json all

**Timings.**  ``timings.json``, at the top level of the repository, records the run
time and disk use of each dataset in the development tests, as measured on Nautilus;
the new engine uses the run times to start the slowest datasets first.  Every run writes
an updated copy, ``<outputdir>/timings.json``, with the values it measured for each
dataset whose steps all ran and passed, and its report says whether the updated copy
would change the run order enough to matter:

- the rank correlation (Kendall's tau) between the two copies' run times, and how many
  of the 20 slowest datasets they share;
- the wall time of a simulated run of every dataset, with the updated run times and the
  run's number of jobs, started in each copy's order.  An update is recommended when the
  authoritative order makes it more than 2% longer.

Run times on Nautilus vary by tens of percent between runs, mostly by a factor common to
the whole run, which changes no ranks; so changes to individual datasets don't decide
an update.  To compare again, with another number of jobs or threshold, or to list the
datasets whose run time or disk use changed significantly (by more than 25% *and* 2
minutes or 100 MiB, by default):

.. code-block:: console

    $ pypeit_test timings REDUX_OUT/timings.json --jobs 16
    $ pypeit_test timings REDUX_OUT/timings.json --details --relative 0.5

The run never changes the authoritative copy; replacing it with an updated one, normally
from a Nautilus run, is a decision for a pull request.  (The disk use is kept for the
disk budget of cloud runs.)

**Cloud stages.**  A cloud run wraps each dataset's job in three more stages, which are
off by default and run only when asked for:

- ``--fetch`` downloads, before the dataset runs, the files of its raw directories that
  are missing from ``RAW_DATA``.  They come from the S3 mirror (see `The S3 mirror of
  RAW_DATA`_), or from the mirror given by ``--mirror`` (a URL or a directory), and each
  is checked against the size and MD5 in the mirror's manifest.  A file already in
  ``RAW_DATA`` is never overwritten: one whose size differs from the manifest fails the
  dataset instead.  A raw directory missing from the manifest fails the dataset too; run
  the mirror to add it.
- ``--upload <prefix>`` sends, as each dataset finishes, its logs and results (the step
  logs, the pytest logs and JUnit files, ``test_state.json``, PypeIt's own logs, and the
  dataset's ``versions.json`` and ``environment.json``; see `Software environments`_)
  to ``<prefix>/<instrument>/<setup>/``, and at the end the run's report, CSV, coverage
  report (with ``--coverage``), ``timings.json``, ``versions.json``, ``environment.json``
  and ``pypeit_test.log`` to ``<prefix>/``.  The prefix is
  an ``s3://`` location (uploaded with ``aws s3 cp``) or a directory.  Reduction
  products are never uploaded.  A failed upload counts as a failure of the dataset.
- ``--cleanup`` deletes each dataset's output directory, and the raw files ``--fetch``
  downloaded, once no remaining dataset in the run needs them: a raw directory shared by
  several datasets is fetched once and kept until the last of them finishes, and the
  products of a dataset that others depend on are kept until they finish.  It deletes
  only what ``--fetch`` recorded in ``<outputdir>/fetched.json``, so a local
  ``RAW_DATA`` is never reduced.

``--cloud`` is ``--fetch --cleanup`` and requires ``--upload``.  ``--disk-budget <GiB>``
limits the disk a run uses: a dataset starts only when its footprint (the raw data still
to download, its product disk use from ``timings.json``, and a 20 GiB reserve for the
PypeIt cache, counted once) fits within the budget.  Datasets start in the run's order,
so a dataset that doesn't fit holds back the ones behind it; one too large for the
budget on its own runs alone.  For example, to run one dataset as a cloud job would,
with a local directory standing in for S3:

.. code-block:: console

    $ pypeit_test reduce vet -s shane_kast_blue/600_4310_d55 --cloud --upload /tmp/upload -o /tmp/redux

Because ``--cleanup`` deletes each dataset's output directory once it is finished, give
a scratch output directory with ``-o``, as here, rather than one holding reductions you
want to keep.

**Resuming a run, and its report.**  A run records what it plans in
``<outputdir>/run.json``, and each dataset's result, when its job finishes, in
``<outputdir>/<instrument>/<setup>/result.json``.  With ``--upload``, ``run.json`` is
uploaded when the run starts, and a dataset's ``result.json`` is uploaded after the rest
of its files, so a ``result.json`` at the destination means the dataset finished and
was uploaded in full.

- ``--resume`` (which requires ``--upload``) reruns an interrupted run: add it to the
  original command.  The datasets with a ``result.json`` at the destination, passed or
  failed, are not rerun, unless a dataset that depends on them reruns (their products
  are gone).  The final report covers the whole run, with the earlier results marked
  ``(from an earlier attempt)``, and their failures count toward the exit status.  To
  rerun a dataset that failed, start a new run for it.
- ``pypeit_test report --from <location>`` rebuilds a run's report from its records,
  even if the run never finished: it lists the datasets that have no result, and counts
  each as a failure.  The location is the ``--upload`` prefix or directory, or a local
  run's output directory.  Reading an ``s3://`` prefix needs the ``aws`` command and
  credentials for the bucket (and the endpoint, e.g. with ``--endpoint-url`` in an
  ``aws`` profile or ``ENDPOINT_URL``).  ``-r`` writes the detailed report, ``--csv``
  the performance CSV, and ``--timings`` the updated ``timings.json``.

.. code-block:: console

    $ pypeit_test reduce vet -s shane_kast_blue/600_4310_d55 --cloud --upload /tmp/upload -o /tmp/redux --resume
    $ pypeit_test report --from /tmp/upload -r /tmp/report.txt

With ``--cleanup``, a run also deletes the raw files that an earlier, interrupted run
in the same output directory fetched, if no dataset in this run reads them.

.. _Software environments:

**Software environments.**  Each PypeIt script records the software it runs with when it
starts (in PypeIt versions that do; see PypeIt's documentation page "Recording the
software environment"): one log line, marked ``PYPEIT_DEPENDENCIES v1``, with the Python,
platform, PypeIt and dependency versions, and, if it writes a log file, every installed
package in ``<log file stem>.env.json`` next to it.  When a dataset finishes, the engine
collects these from the dataset's logs and files into two summaries in its output
directory: ``versions.json`` (each distinct set of dependency versions, once, and
``unknown`` for logs from a PypeIt that records nothing) and ``environment.json`` (each
distinct full environment, once).  At the end, the run combines them into
``<outputdir>/versions.json`` and ``environment.json``, and the report's summary gives
one line, e.g. ``Software environments: 1 (PypeIt 3.1.0, Python 3.13.1, ...)``, or a
warning that names each package whose version differs between datasets, and where.
``pypeit_test versions <directory> [-o DIR]`` does the same for any directory tree (a
run's output directory, or its uploaded or downloaded results), crediting each record
to the dataset directory it is in; its exit status is 2 if the datasets didn't all run
with the same software.

The run also records the commit of the PypeIt-test checkout (``PYPEIT_TST``) it ran
from, and whether its tracked files had uncommitted changes, in ``run.json`` and each
dataset's ``result.json``.  The report's summary gives it as ``PypeIt-test: commit
<hash>``, followed by ``(with uncommitted changes)`` if there were any.  If the
datasets ran with different commits, which can happen when a resumed run's checkout
has changed, the summary lists each commit and its number of datasets, and ``--resume``
logs a warning.

**Options.**  The new engine accepts the same options as the old one, except
``-p/--prep_only`` (use ``plan`` to see what would run, or ``--steps pypeit_setup`` to
run only ``pypeit_setup``) and ``--debug`` (use ``-i shane_kast_blue``); both still
work with ``--engine old``.  ``-q`` shows
only warnings and errors.

Test Reports
------------

A test report can be generated using the ``-r`` option, for example:

.. code-block:: console

    pypeit_test all -r test_report.txt

The contents of the report contain complete pytest output and additional information about the test setups run. Below is an example of some of the output:

.. code-block:: console

    PypeIt Unit Tests Results:
    -------------------------
    ============================= test session starts ==============================
    platform linux -- Python 3.8.5, pytest-6.2.4, py-1.10.0, pluggy-0.13.1 -- /root/miniconda3/bin/python
    cachedir: .pytest_cache
    hypothesis profile 'default' -> database=DirectoryBasedExampleDatabase('/tmp/REDUX_OUT/.hypothesis/examples')
    rootdir: /PypeIt, configfile: setup.cfg
    plugins: hypothesis-6.14.2, arraydiff-0.3, astropy-header-0.1.2, cov-2.12.1, doctestplus-0.10.0, filter-subpackage-0.1.1, openfiles-0.5.0, remotedata-0.3.2
    collecting ... collected 193 items

    ../../PypeIt/pypeit/tests/test_alignments.py::test_alignments PASSED     [  0%]
    ../../PypeIt/pypeit/tests/test_arc.py::test_detect_lines PASSED          [  1%]
    ../../PypeIt/pypeit/tests/test_archive.py::test_archive_meta PASSED      [  1%]
    ../../PypeIt/pypeit/tests/test_archive.py::test_archive_dir PASSED       [  2%]

    ...

    Reduced data for the following setups:
        shane_kast_blue/452_3306_d57
        shane_kast_blue/600_4310_d55
        shane_kast_blue/830_3460_d46

    Ran tests in 4 parallel processes

    -------------------------
    Test Setup: shane_kast_blue/830_3460_d46

    -------------------------
    Directories:
            Raw data: /tmp/PypeIt-test/RAW_DATA/shane_kast_blue/830_3460_d46
        PypeIt output: /tmp/REDUX_OUT/shane_kast_blue/830_3460_d46
    Files:
        .pypeit file: None
    Std .pypeit file: None
    Tests:
    ----
    shane_kast_blue/830_3460_d46 pypeit  Result: --- PASSED

    Logfile:    /tmp/REDUX_OUT/shane_kast_blue/830_3460_d46/shane_kast_blue_830_3460_d46.test.log
    Process Id: 1188
    Start time: Thu Jan  5 07:20:05 2023
    End time:   Thu Jan  5 07:21:18 2023
    Duration:   0:01:13.575440
    Mem Usage:  1100517376
    Command:    run_pypeit /tmp/REDUX_OUT/shane_kast_blue/830_3460_d46/shane_kast_blue_830_3460_d46.pypeit -o

    Error Messages:

    End of Log:
    [INFO]    :: run_pypeit.py 111 main() - Generating QA HTML
    Wrote: /tmp/REDUX_OUT/shane_kast_blue/830_3460_d46/QA/MF_A.html
    Wrote: /tmp/REDUX_OUT/shane_kast_blue/830_3460_d46/QA/MF_A.html

    ...

    Test Summary
    --------------------------------------------------------
    --- PYTEST PYPEIT UNIT TESTS PASSED  205 passed, 137 warnings in 212.65s (0:03:32) ---
    --- PYTEST UNIT TESTS PASSED  118 passed, 260 warnings in 956.59s (0:15:56) ---
    --- PYTEST VET TESTS PASSED  29 passed, 160 warnings in 813.29s (0:13:33) ---
    --- PYPEIT DEVELOPMENT SUITE PASSED 155/155 TESTS  ---
    Coverage results:
    TOTAL                                              41653  12057    71%

    Testing Started at 2023-01-04T21:35:25.696424
    Testing Completed at 2023-01-05T07:35:30.909205
    Total Time: 10:00:05.212781

Code coverage
-------------

The test suite can also collect coverage data for ``PypeIt`` using
`Coverage <https://coverage.readthedocs.io/>`__ . To do this add
``--coverage <coverage report file>`` to the ``pypeit_test`` command:

.. code-block:: console

    $ pypeit_test all --coverage coverage_report_file.txt

The coverage report contains a file by file list of the coverage information, including missed lines. It ends with a summary of the total code coverage.
The ``PypeIt`` unit tests are omitted.
For example:

.. code-block:: console

    Name                                                               Stmts   Miss  Cover   Missing
    ------------------------------------------------------------------------------------------------
    /home/dusty/work/PypeIt/pypeit/__init__.py                            20      5    75%   45-49
    ...
    /home/dusty/work/PypeIt/pypeit/wavemodel.py                          330    286    13%   50-79, 108-137, 149-152, 195-211, 227-233, 247-257, 315-418, 459-535, 568-602, 627-648, 686-715, 765-788, 841-863
    /home/dusty/work/PypeIt/pypeit/wavetilts.py                          240    104    57%   90, 204-205, 297, 311-319, 435-525, 562-581, 593, 598-600, 611-614, 627-630, 635, 661-681, 688, 714-717, 722-729
    ------------------------------------------------------------------------------------------------
    TOTAL                                                              41785  22139    47%

Performance Statistics
----------------------

The test suite collects performance information about how fast each test
runs and how much memory it uses. This can be output to a CSV file using
the ``-c`` or ``--csv`` option.

.. code-block:: console

    $ pypeit_test all --csv performance.csv

The output contains the duration of each test and its memory usage. For example (spaces added for clarity):

.. code-block:: console

    Setup,                       Test Type,        Start Time,                 End Time,                   Duration(s), Memory Usage (bytes), Duration (D:H:M:S), Memory Usage (MiB)
    gemini_gmos/GS_HAM_R400_860, pypeit,           2023-01-06 13:18:44.050069, 2023-01-06 14:42:15.791558, 5011.741489, 5697548288,           1:23:31.741489,     5433.60546875
    gemini_gmos/GS_HAM_R400_860, pypeit standards, 2023-01-06 14:42:15.791808, 2023-01-06 14:45:43.122017, 207.330209,  2606161920,           0:03:27.330209,     2485.4296875
    gemini_gmos/GS_HAM_R400_860, pypeit_sensfunc,  2023-01-06 14:45:43.124685, 2023-01-06 14:47:07.308025, 84.18334,    272601088,            0:01:24.183340,     259.97265625
    gemini_gmos/GS_HAM_R400_860, pypeit_flux_setup,2023-01-06 14:47:07.308275, 2023-01-06 14:47:08.978942, 1.670667,    249856,               0:00:01.670667,     0.23828125
    gemini_gmos/GS_HAM_R400_860, pypeit_flux,      2023-01-06 14:47:08.979198, 2023-01-06 14:47:12.503334, 3.524136,    210182144,            0:00:03.524136,     200.4453125

Parallel Testing
----------------

The test suite currently takes over 12 hours to run. This can be
sped up by running parallel tests:

.. code-block:: console

    pypeit_test -t 2 all

The number of threads that can be run depends on the amount of memory
available. Based on testing, the memory requirements of the test suite are:

+------------+--------------+
| Number of  | Memory Usage |
|  Threads   |              |
+============+==============+
|        1   |  20 GiB      |
+------------+--------------+
|        2   |  40 GiB      |
+------------+--------------+
|        4   |  58 GiB      |
+------------+--------------+
|        6   |  78 GiB      |
+------------+--------------+
|        8   |  98 GiB      |
+------------+--------------+
|       12   | 133 GiB      |
+------------+--------------+
|       16   | 148 GiB      |
+------------+--------------+

For systems with more virtual CPUs than physical CPU
cores (i.e. Hyperthreading) the number of threads should not exceed the
number of physical cores, or else there could be a performance hit as
threads compete for resources.

To keep all cpus active as long as possible ``pypeit_test`` runs the
slowest tests first. To do this it needs the ``test_priority_list`` file
which contains a list of all the test setups ordered from slowest to
fastest. This file is re-written every time a run of the full test suite
passes (i.e., ``pypeit_test all`` without the ``-i``, ``-s``, or ``--debug``
options), and should be kept up to date by periodically pushing it to git.

The pytest portion of the test suite currently cannot be run in parallel.

Headless Testing
----------------

Some of the tests in the test suite will start GUI applications. To run
in a headless environment where this isn't possible, a Qt backend must still
be installed.  By default, ``PypeIt`` installs ``pyqt6``, whose wheels bundle
the Qt libraries; see the `installation documentation
<https://pypeit.readthedocs.io/en/latest/installing.html>`__.

Then set the ``QT_QPA_PLATFORM`` environment variable to
``offscreen``. There is a convenience file named
``tools/source_headless_test.sh`` that will do this. For example:

.. code-block:: console

    source $PYPEIT_TST/tools/source_headless_test.sh

Running in Nautilus
-------------------

The test suite can be run in the `Nautilus cluster
<https://docs.nationalresearchplatform.org/>`__.  ``pypeit_test kube devsuite`` writes
the YAML of a Kubernetes job, which you submit with ``kubectl``.  The job installs
PypeIt and PypeIt-test from git and runs the new engine with the cloud stages (see
**Cloud stages** under `The new engine`_): each dataset's raw data is fetched from the
S3 mirror (see `The S3 mirror of RAW_DATA`_) just before it runs, its logs and results
are uploaded as soon as it finishes, and its raw data and products are deleted once
nothing else needs them.  So the pod needs disk only for the datasets in progress, and
the results of a job that dies are not lost.

.. code-block:: console

    $ pypeit_test kube devsuite test-job-name test_job_file.yml -p pypeit_branch -d test_branch
    $ kubectl -n pypeit create -f test_job_file.yml

The first two arguments are the job's name (lower-case letters, digits, ``-`` and
``.``) and the YAML file to write.  Any further arguments are passed to ``pypeit_test``:
the test types and the selection, which default to ``all``.  Give them as one quoted
string, because several of the generator's own options (``-p``, ``-d``, ``-v``, ``-w``)
mean something else to ``pypeit_test``:

.. code-block:: console

    $ pypeit_test kube devsuite kast-job kast_job.yml "reduce vet -i shane_kast_blue"

The main options are:

- ``-p/--pypeit_branch`` and ``--pypeit_fork``: the PypeIt branch and repository to test
  (``develop`` of ``pypeit/PypeIt`` by default).
- ``-d/--dev_branch`` and ``--dev_fork``: the PypeIt-test branch and repository to clone
  (``develop`` of ``pypeit/PypeIt-test`` by default).
- ``-w/--from_wheel``: build a PypeIt wheel and install from it, as a user installing
  from PyPI would, instead of installing PypeIt from git in editable mode.
- ``--ncpu``, ``--ram`` and ``--storage``: the CPUs, memory (Gi) and disk (Gi) to
  request, each optionally followed by a comma and the limit (Nautilus allows limits of
  at most 1.2 times the requests).  The CPU request, rounded down, is the number of
  parallel jobs (``-t``).  The disk is sized automatically unless ``--storage`` is given
  (see below).
- ``--coverage``: collect code coverage, and upload the coverage report.  Coverage slows
  the tests, so the run's times are not representative.
- ``--container``: the image, ``python3.12`` by default; ``python3.X`` selects that
  Python image from Docker Hub, and anything else is used as the image's full path,
  e.g. ``--container docker.io/library/ubuntu:22.04``.
- ``--retries``: how many times Kubernetes starts a new pod if the pod is lost (2 by
  default; see below).
- ``-v``: pass ``-v`` to ``pypeit_test``.

Run ``pypeit_test kube devsuite -h`` for the rest.

**Before writing the YAML,** the generator expands the job's selection locally, as
``pypeit_test plan`` does, from the dataset files of your checkout, which should match
the branch the job clones.  It then:

- checks that every raw directory the job reads is in the manifest of the mirror
  (``--check_mirror``, the public URL of the S3 mirror by default), and stops, writing
  nothing, if one isn't.  Update the mirror, or pass ``--skip_manifest_check`` to write
  the YAML anyway (the datasets whose raw data is missing then fail).
- sizes the pod's disk: the footprints of the ``2 x threads`` largest datasets (those
  running and those fetched ahead), each its raw size from the manifest plus its product
  disk use from ``timings.json``, plus the 20 GiB reserve for the PypeIt cache, divided
  by 0.9 and rounded up to 10 Gi, with a minimum of 20 Gi.  The limit equals the
  request, and the run's ``--disk-budget`` is 90% of the request, leaving room for the
  installed software.  A full run with 8 parallel jobs needs about 160 Gi.

**Where the results go.**  Each job uploads to its own prefix,
``s3://pypeit/Reports/<name>-<UTC time>/``, fixed when the YAML is written and printed
by the generator: each dataset's logs and results under
``<prefix>/<instrument>/<setup>/``, and at the end the run's report
(``pypeit_test_results.txt``), performance CSV (``performance.csv``), coverage report,
``timings.json``, ``versions.json``, ``environment.json`` and ``pypeit_test.log`` under
``<prefix>/``.  Rebuild the report at any time, even while the job is running or after
it died, with:

.. code-block:: console

    $ pypeit_test report --from s3://pypeit/Reports/test-job-name-20261217T120000Z -r report.txt

Reading the bucket needs the ``aws`` command, credentials for it, and the endpoint
``https://s3-west.nrp-nautilus.io`` (e.g. ``export
ENDPOINT_URL=https://s3-west.nrp-nautilus.io``).  Single files can be copied directly:

.. code-block:: console

    $ aws --endpoint-url https://s3-west.nrp-nautilus.io s3 cp s3://pypeit/Reports/test-job-name-20261217T120000Z/pypeit_test_results.txt .

``rclone`` can also be used to access the Nautilus S3 storage; when configuring it, use
``https://s3-west.nrp-nautilus.io`` as the endpoint.

**Lost pods.**  If the pod is lost (evicted, preempted, or its node fails), Kubernetes
starts a new one, up to ``--retries`` times.  The job always runs with ``--resume``, so
the new pod skips the datasets already uploaded and runs the rest.  The job doesn't
return ``pypeit_test``'s exit status (it prints it as its last line instead), so failed
tests, which are in the report, don't cause a retry.

**Monitoring.**  The generator prints the commands for following the job:

.. code-block:: console

    $ kubectl -n pypeit get pods

    NAME                         READY    STATUS    RESTARTS
    test-job-name--1-fpjxw       1/1      RUNNING   0

    $ kubectl -n pypeit logs -f job/test-job-name

The job can also be monitored with the `Nautilus Grafana page
<https://grafana.nrp-nautilus.io/?orgId=1>`__.


The S3 mirror of RAW_DATA
-------------------------

Google Drive holds the authoritative ``RAW_DATA``.  Cloud jobs download their raw
data from a mirror of it in the Nautilus S3 storage, ``s3://pypeit/RAW_DATA``,
whose files are publicly readable.  Because the bucket can't be listed without
credentials, the mirror has a manifest, ``s3://pypeit/RAW_DATA/manifest.json``,
which lists every file with its size and MD5 checksum.

**Update the mirror by hand before a cloud run, whenever** ``RAW_DATA`` **on the
Google Drive has changed** (e.g., a dataset was added).  The update runs on
Nautilus, as a job that clones ``PypeIt-test`` and runs ``tools/mirror_raw_data
mirror``.  The job syncs the Google Drive to the mirror, copying only the files
whose contents changed, writes the manifest, and checks that every file can be
read without credentials.  It uses the cluster's Google Drive service account and
S3 credentials.  ``pypeit_test kube mirror`` writes the job's YAML file:

.. code-block:: console

    $ pypeit_test kube mirror mirror_raw_data.yaml
    $ kubectl -n pypeit create -f mirror_raw_data.yaml
    $ kubectl -n pypeit logs -f job/pypeit-mirror-raw-data

The job's output is also uploaded to
``s3://pypeit/Logs/pypeit-mirror-raw-data-<UTC time>.log``.  Kubernetes deletes
the finished job after a day (``--ttl``), freeing its name for the next update;
to update again sooner, delete it with ``kubectl -n pypeit delete job
pypeit-mirror-raw-data``.

The YAML file changes only with the ``PypeIt-test`` fork or branch the job clones,
its container, or its options (see ``pypeit_test kube mirror -h``), so the same file
can be submitted again for later updates.  For example, ``--dry_run`` only reports
what the sync would change:

.. code-block:: console

    $ pypeit_test kube mirror mirror_raw_data_dry.yaml --dev_fork <PypeIt-test repository URL> -d develop --dry_run

The mirror can also be updated from your own machine, if your AWS credentials can
write to the bucket: ``tools/mirror_raw_data mirror`` uses the remotes in
``src/pypeit_test/kube/rclone.conf``, so pass ``--source`` with your own Google Drive
remote (and ``--config`` with an ``rclone`` configuration that defines it and an S3
remote like the one in ``src/pypeit_test/kube/rclone.conf``).  That moves every changed
file through your machine, so it suits small updates.

Nautilus administration
-----------------------

The jobs use two Kubernetes secrets in the ``pypeit`` namespace: ``prp-s3-credentials``
(the S3 credentials, mounted as ``~/.aws/credentials``) and, for the mirror job only,
``devsuite-rawdata`` (the Google Drive service account).  These steps are needed only
to replace them or change who can write to the bucket.

**The Google Drive service account.**  The mirror job reads the Google Drive through a
service account, which the ``[gdrive]`` remote in ``src/pypeit_test/kube/rclone.conf``
uses.  To create a new one:

1. In the `Google Cloud console <https://console.cloud.google.com/>`__, select or create
   the project (the current one is "PypeIt Devsuite", under ucolick.org).
2. Under **IAM and Admin**, **Service Accounts**, create a service account; it needs no
   roles.
3. Under the account's **Keys**, add a new JSON key, which downloads a key file.  It
   can't be downloaded again; if it is lost, create a new key.
4. Store the key as the ``credentials`` of the ``devsuite-rawdata`` secret:

   .. code-block:: console

       $ kubectl -n pypeit create secret generic devsuite-rawdata --from-file=credentials=<key file>

5. Share the Google Drive's ``RAW_DATA`` folder with the service account's e-mail
   address (like ``devsuite@pypeit-devsuite.iam.gserviceaccount.com``).

**Access to the bucket.**  The mirror's files are made publicly readable one by one as
they are uploaded (``acl = public-read`` in the ``[s3]`` remote), so the bucket needs
no public policy.  To see the bucket's grants and give another Nautilus user write
access, keeping the existing grantees (the Nautilus user id may differ from the Matrix
name):

.. code-block:: console

    $ aws --endpoint-url https://s3-west.nrp-nautilus.io s3api get-bucket-acl --bucket pypeit
    $ aws --endpoint-url https://s3-west.nrp-nautilus.io s3api put-bucket-acl --bucket pypeit --grant-full-control id=<existing>,...,id=<new>

To make a single file publicly readable:

.. code-block:: console

    $ aws --endpoint-url https://s3-west.nrp-nautilus.io s3api put-object-acl --bucket pypeit --key <key> --acl public-read

It can then be read at ``https://s3-west.nrp-nautilus.io/pypeit/<key>``.

Additional Options
------------------

.. code-block:: console

    $ pypeit_test -h
    usage: pypeit_test [-h] [-o OUTPUTDIR] [-i INSTRUMENTS [INSTRUMENTS ...]]
                       [-s SETUPS [SETUPS ...]] [--debug] [-p] [-m] [-t THREADS]
                       [-q] [-v] [--coverage COVERAGE] [-r REPORT] [-c CSV] [-w]
                       [--engine {old,new}] [--steps STEPS] [--reuse] [--no-deps]
                       [--json] [--fetch] [--mirror MIRROR] [--upload UPLOAD]
                       [--cleanup] [--cloud] [--resume]
                       [--disk-budget DISK_BUDGET]
                       tests [tests ...]

    Run pypeit tests on a set of instruments. Typical call for testing pypeit when
    developing new code is `pypeit_test all`. Execution requires you to have a
    PYPEIT_TST environmental variable, pointing to the top-level directory of the
    PypeIt-test repository. Raw data for testing is expected to be at
    ${PYPEIT_TST}/RAW_DATA. To run all tests for the supported instruments, use
    'all'. To only run the basic reductions, use 'reduce'. To only run the tests
    that use the results of the reductions, use 'afterburn''. Use 'list' to view
    all supported setups.

    positional arguments:
      tests                 Which test types to run. Options are: pypeit_tests,
                            unit, reduce, afterburn, ql, vet, or all. With -i or
                            -s, all leaves out pypeit_tests (PypeIt's own unit
                            tests), which then run only if named. Use list to show
                            all supported instruments and setups. Use validate to
                            check every dataset.toml and the input files it names,
                            without running anything or needing raw data. Use
                            plan, followed by test types, to show what the new
                            engine would run, without running it. Use timings to
                            compare a run's measured timings with the
                            authoritative ones (see pypeit_test timings -h). Use
                            kube to write a Kubernetes job for Nautilus (see
                            pypeit_test kube -h).

    options:
      -h, --help            show this help message and exit
      -o, --outputdir OUTPUTDIR
                            Output folder. (default: REDUX_OUT)
      -i, --instruments INSTRUMENTS [INSTRUMENTS ...]
                            One or more instruments to run tests for. Use
                            "pypeit_test list" to see all supported instruments.
                            (default: None)
      -s, --setups SETUPS [SETUPS ...]
                            One or more setups to run tests for. Use "pypeit_test
                            list" to see all supported setups. (default: None)
      --debug               Debug using only blue setups (default: False)
      -p, --prep_only       Only prepare to execute run_pypeit, but do not
                            actually run it. (default: False)
      -m, --do_not_reuse_calibs
                            run pypeit without using any existing processed
                            calibration frames (default: False)
      -t, --threads THREADS
                            Run THREADS number of parallel tests. (default: 1)
      -q, --quiet           Supress all output to stdout. If -r is not a given, a
                            report file will be written to
                            <outputdir>/pypeit_test_results.txt (default: False)
      -v, --verbose         Output additional detailed information while running
                            the tests and output a detailed report at the end of
                            testing. This has no effect if -q is given (default:
                            False)
      --coverage COVERAGE   Collect code coverage information. and write it to the
                            given file. (default: None)
      -r, --report REPORT   Write a detailed test report to REPORT. (default:
                            None)
      -c, --csv CSV         Write performance numbers to a CSV file. (default:
                            None)
      -w, --show_warnings   Show warnings when running unit tests and vet tests.
                            (default: False)
      --engine {old,new}    The engine that runs the tests. The new one runs each
                            dataset as an independent job, and accepts the options
                            below. The old one is kept for comparisons until the
                            cut-over. (default: new)
      --steps STEPS         New engine only: run only these step kinds (comma-
                            separated, e.g. sensfunc,flux), plus the steps they
                            require. (default: None)
      --reuse               New engine only: skip a required step whose previous
                            success, recorded in the dataset's test_state.json,
                            used the same PypeIt version and inputs. (default:
                            False)
      --no-deps             New engine only: run exactly the --steps kinds, on
                            whatever products exist. (default: False)
      --json                With plan: print the plan as JSON. (default: False)
      --fetch               New engine only: before each dataset runs, download
                            the files of its raw directories that are missing from
                            RAW_DATA, from the mirror (--mirror). A file already
                            in RAW_DATA is never overwritten. (default: False)
      --mirror MIRROR       With --fetch or --cloud: the mirror of RAW_DATA, a URL
                            or a directory, with its manifest.json at the top.
                            (default: https://s3-west.nrp-
                            nautilus.io/pypeit/RAW_DATA)
      --upload UPLOAD       New engine only: when each dataset finishes, upload
                            its logs and results (never its reduction products) to
                            this s3:// prefix or directory, and the run's report,
                            CSV, timings and log at the end. (default: None)
      --cleanup             New engine only: delete each dataset's output
                            directory, and the raw data --fetch downloaded, once
                            no remaining dataset needs them. (default: False)
      --cloud               New engine only: --fetch and --cleanup; requires
                            --upload. (default: False)
      --resume              New engine only; requires --upload: resume an
                            interrupted run, skipping the datasets whose results
                            are already at the --upload destination. (default:
                            False)
      --disk-budget DISK_BUDGET
                            New engine only: the disk space, in GiB, the run may
                            use for raw data, products and the PypeIt cache; a
                            dataset starts only when its footprint fits. Unlimited
                            by default. (default: None)
