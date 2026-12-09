"""
Shared logic for the PypeIt tests in the dataset directories.

The per-dataset tests in ``tests/datasets/<instrument>/<setup>/unit/`` and ``vet/``
call these helpers, organized by topic, for checks that more than one dataset makes.
Dataset-specific details (file names, detectors, expected values and thresholds) stay
in the tests.  Each helper takes the test's ``dataset`` fixture, a
:class:`pypeit_test.plugin.DatasetContext`, and keeps its call into PypeIt thin, so its
own logic can be tested without data (``src/pypeit_test/tests/test_helpers_*.py``).
"""
