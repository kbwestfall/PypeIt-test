"""
Tests of :mod:`pypeit_test.helpers.images`, with PypeIt's raw-frame reader replaced by
a stub.
"""
import pytest

from pypeit_test.helpers import images
from pypeit_test.plugin import DatasetPathError
from pypeit_test.tests import synthetic


class _Recorder:
    """
    Stand-in for :class:`pypeit.images.rawimage.RawImage` that records its arguments.
    """
    calls = []

    def __init__(self, ifile, spectrograph, det):
        _Recorder.calls.append((ifile, spectrograph, det))


@pytest.fixture
def recorder(monkeypatch):
    _Recorder.calls = []
    monkeypatch.setattr(images, 'RawImage', _Recorder)
    monkeypatch.setattr(images, 'load_spectrograph', lambda name: f'spectrograph {name}')
    return _Recorder


def test_grab_img(fake_dataset, recorder):
    raw = synthetic.touch(fake_dataset.raw_dir / 'b1.fits.gz')
    img = images.grab_img(fake_dataset, 'b1.fits.gz')
    assert isinstance(img, recorder), 'grab_img returns the raw image'
    assert recorder.calls == [(raw, 'spectrograph shane_kast_blue', 1)], (
        'by default, detector 1 of the file is read with the dataset instrument'
    )
    images.grab_img(fake_dataset, 'b1.fits.gz', det=(1, 2), spectrograph='other')
    assert recorder.calls[-1] == (raw, 'spectrograph other', (1, 2)), (
        'the detector and spectrograph can be given'
    )


def test_grab_img_errors(fake_dataset, recorder):
    with pytest.raises(DatasetPathError, match='no raw file'):
        images.grab_img(fake_dataset, 'missing.fits')
    with pytest.raises(DatasetPathError, match='outside the dataset'):
        images.grab_img(fake_dataset, '../../elsewhere.fits')
    assert len(recorder.calls) == 0, 'no frame is read when the file is wrong'
