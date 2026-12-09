"""
Tests of :mod:`pypeit_test.helpers.setups`, with ``pypeit_setup`` replaced by a stub.
"""
from pathlib import Path

import pytest

from pypeit_test.helpers import setups
from pypeit_test.tests import synthetic


def test_setup_output_dir():
    out = Path('/out')
    assert setups.setup_output_dir(out, 'spec') == out / 'setup_files', 'no cfg'
    assert setups.setup_output_dir(out, 'spec', cfg='all') == out / 'spec_A', 'cfg all'
    assert setups.setup_output_dir(out, 'spec', cfg='B') == out / 'spec_B', 'named cfg'


def test_check_setup_files(tmp_path):
    tmp_path = tmp_path / 'setup_files'
    with pytest.raises(AssertionError, match='did not create'):
        setups.check_setup_files(tmp_path)
    tmp_path.mkdir()
    with pytest.raises(AssertionError, match='wrote nothing'):
        setups.check_setup_files(tmp_path)
    for ext in setups.expected_setup_extensions():
        synthetic.touch(tmp_path / f'spec_A{ext}')
    setups.check_setup_files(tmp_path)
    synthetic.touch(tmp_path / 'spec_A.log')
    with pytest.raises(AssertionError, match='unexpected extensions.*spec_A.log'):
        setups.check_setup_files(tmp_path)


class _FakeSetup:
    """
    Stand-in for :class:`pypeit.scripts.setup.Setup` that records its arguments and
    writes the files named by :attr:`write`.
    """
    args = None
    write = []

    @staticmethod
    def parse_args(args):
        return args

    @staticmethod
    def main(args):
        _FakeSetup.args = args
        output_path = Path(args[args.index('-d') + 1])
        for name in _FakeSetup.write:
            synthetic.touch(output_path / name)


@pytest.fixture
def fake_setup(monkeypatch):
    _FakeSetup.args = None
    _FakeSetup.write = []
    monkeypatch.setattr(setups, 'Setup', _FakeSetup)
    return _FakeSetup


def test_check_pypeit_setup(fake_dataset, fake_setup):
    fake_setup.write = ['setup_files/shane_kast_blue.sorted', 'setup_files/x.obslog']
    directory = setups.check_pypeit_setup(fake_dataset)
    assert directory == fake_dataset.scratch / 'setup_files', 'output in scratch'
    assert fake_setup.args == [
        '-r', str(fake_dataset.raw_dir), '-s', 'shane_kast_blue', '-d', str(fake_dataset.scratch)
    ], 'pypeit_setup is run on the raw data, writing to scratch'

    fake_setup.write = ['other_A/other_A.pypeit']
    setups.check_pypeit_setup(
        fake_dataset, spectrograph='other', cfg='all', subdir='sub', extension='.fits'
    )
    assert fake_setup.args == [
        '-r', str(fake_dataset.raw_dir / 'sub'), '-s', 'other', '-d', str(fake_dataset.scratch),
        '--extension', '.fits', '-c', 'all'
    ], 'the options are passed on'


def test_check_pypeit_setup_fails(fake_dataset, fake_setup):
    fake_setup.write = ['setup_files/shane_kast_blue.sorted', 'setup_files/junk.txt']
    with pytest.raises(AssertionError, match='junk.txt'):
        setups.check_pypeit_setup(fake_dataset)
    fake_setup.write = []
    with pytest.raises(AssertionError, match='did not create'):
        setups.check_pypeit_setup(fake_dataset, cfg='all')
