Dataset templates
=================

A dataset is one instrument setup with its own directory,
``tests/datasets/<instrument>/<setup>/``, holding:

- ``dataset.toml``: the dataset's configuration;
- its input files: ``.pypeit``, ``.sens``, ``.flux``, ``.coadd1d``, ``.coadd2d``,
  ``.tell`` and ``.flex`` files, as its steps need;
- ``unit/``: tests that need only the dataset's raw data;
- ``vet/``: tests that check the dataset's reduction products.

To add a dataset:

1. Put its raw data in ``$PYPEIT_TST/RAW_DATA/<instrument>/<setup>/`` and on the
   shared Google Drive.  The raw data of every dataset must be hosted there.
2. Create ``tests/datasets/<instrument>/<setup>/``, copy ``dataset.toml`` from this
   directory into it, and edit it as its comments describe.
3. Add the input files its steps name.
4. Run ``pypeit_test validate``.

A directory is a dataset only if it holds a ``dataset.toml``; ``pypeit_test`` ignores
any other.  Set ``development_test = true`` (as the template does) to include the
dataset in the development tests, i.e. in full runs and in ``-i``/``-s`` selections by
instrument or setup name.  Without it (the default is false), the dataset is kept as an
example: it is still validated, but it runs only when named as ``-s
<instrument>/<setup>``, and it is left out of the timings.

Until the cut-over from ``PypeIt-development-suite``, the datasets defined in
``src/pypeit_test/registry.py`` are generated from it: their ``dataset.toml`` files are
rewritten by the converter and must not be edited by hand.  A dataset added only in
``PypeIt-test`` is written by hand from this template.

Writing the tests
-----------------

Copy ``unit_example.py`` into the dataset's ``unit/`` directory and ``vet_example.py``
into its ``vet/`` directory, renamed to the topic they test (see below), and adapt them.
(Their names here don't start with ``test_``, so pytest doesn't collect them.)  Every
test that uses the dataset's files takes the ``dataset`` fixture, a
``pypeit_test.plugin.DatasetContext``:

- ``dataset.raw_dir``, ``dataset.raw_file(name)``: the raw data;
- ``dataset.workdir``: the dataset's output directory, ``<redux_out>/<instrument>/<setup>``
  (vet tests only);
- ``dataset.products_dir``: where the reduction products are; ``workdir``, or
  ``workdir/<instrument>_A`` for a dataset that runs ``pypeit_setup``;
- ``dataset.product(name)``, ``dataset.find_one(pattern)``,
  ``dataset.find_all(pattern)``: products, failing clearly if a file is missing or if
  the wrong number of files match a pattern.  Use patterns rather than full names with
  time stamps, and ``find_one`` rather than an index into a list of files;
- ``dataset.scratch``, ``dataset.copy_to_scratch(path)``: an empty directory for
  anything the test writes.  A test never writes into the raw data or the products.

The helpers only accept paths inside the dataset's raw-data, output and scratch
directories: each test uses its own dataset's data only.  A small input or reference
file that only a test reads (not a step) goes in a ``files/`` directory next to the
test, e.g. ``vet/files/``, read as ``Path(__file__).parent / 'files' / name``.

A vet file names the steps whose products it checks with a ``requires_steps`` marker
(without one, it checks the reduction); its tests are skipped if one of those steps did
not succeed.

A test that needs the products of other datasets (e.g. combining the arms of a
multi-arm spectrograph) lists them in its dataset's ``depends_on``, names the ones it
reads with ``@pytest.mark.requires_datasets(...)``, and reaches them with
``dataset.dependency(name)``, a context for that dataset sharing the test's scratch
directory.  The test runs only when those datasets are part of the same ``pypeit_test``
run and succeeded; otherwise it is skipped, with the reason.  A unit test that needs the
raw data of other datasets (e.g. checking that ``pypeit_setup`` separates two setups)
is declared the same way and reaches their raw data with
``dataset.dependency(name).raw_file(...)``; it runs when those datasets are part of the
run, and fails if their raw data is missing.  Like any test, it writes
only to scratch: copy what it would modify (``pypeit_flux_calib``, for one, rewrites the
spec1d files it fluxes).  Use this only when a test can't be split into one test per
dataset.  Logic that more than one dataset uses belongs in
``src/pypeit_test/helpers/``, with its own harness tests; the expected values and
thresholds stay in the dataset's tests.  Every ``assert`` carries a message that says
what was expected.

Conventional test file names
----------------------------

Each test file in ``unit/`` and ``vet/`` covers one topic, and the usual names below
keep datasets consistent and let one topic be run across datasets by path, e.g.
``pytest tests/datasets/*/*/vet/test_wavelengths.py``.  The names are a convention, not
a rule: ``pypeit_test validate`` doesn't check them, and a dataset can have whatever
other tests it needs.  The list mirrors the topic files of ``tests/unit/`` and the
former ``tests/vet/``, and is updated as the unit tests are migrated.

``unit/``:

======================== =================================================================
File                     Topic
======================== =================================================================
test_load_images.py      Reading and processing raw frames
test_buildimage.py       Combining frames into calibration images
test_frametype.py        Frame typing
test_metadata.py         Frame metadata and the ``fitstbl``
test_setups.py           ``pypeit_setup`` and configuration identification
test_calibrations.py     Calibration association and processing
test_slitmask.py         Slit-mask design and matching
test_spectrographs.py    Spectrograph-specific behavior on the dataset's raw files
test_scripts.py          PypeIt scripts run on the raw data
test_quicklook.py        ``pypeit_ql`` on the raw data
test_input_files.py      Reading PypeIt input files
test_setup_gui.py        The setup GUI
test_dashboard_model.py  The PypeIt Dashboard
======================== =================================================================

``vet/``:

======================== =================================================================
File                     Topic
======================== =================================================================
test_wavelengths.py      Wavelength calibration
test_wavetilts.py        Wavelength tilts
test_edgetrace.py        Slit-edge tracing
test_scattlight.py       Scattered light
test_findobj.py          Object finding
test_skysub.py           Sky subtraction
test_extraction.py       Extraction
test_flexure.py          Flexure correction
test_sensfunc.py         Sensitivity functions
test_fluxing.py          Flux calibration
test_coadd1d.py          1D coadds
test_coadd2d.py          2D coadds
test_collate1d.py        ``pypeit_collate_1d``
test_datacube.py         Datacubes
test_telluric.py         Telluric correction
test_quicklook.py        Quick-look reductions
test_step_by_step.py     The step-by-step reductions
test_echelle.py          Echelle orders
test_ncpu.py             Serial and ``--ncpu`` reductions agree
test_scripts.py          PypeIt scripts run on the reduction products
test_specutils.py        Reading the products with ``specutils``
======================== =================================================================
