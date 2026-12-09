"""
pytest configuration for the PypeIt tests.

The plugin, :mod:`pypeit_test.plugin`, provides the ``dataset`` fixture, the
``--redux_out`` and ``--steps`` options, the ``requires_steps`` marker, and the rule
that directories named ``vet`` are collected only with ``--redux_out``.
"""
pytest_plugins = ['pypeit_test.plugin']
