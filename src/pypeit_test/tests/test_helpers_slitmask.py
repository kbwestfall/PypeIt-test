"""
Tests of :mod:`pypeit_test.helpers.slitmask`, on synthetic spectra, with PypeIt's slit
tracing and matching replaced by stand-ins.
"""
from types import SimpleNamespace

import pytest
from astropy.io import fits

from pypeit_test.helpers import slitmask
from pypeit_test.tests import synthetic


def _sobj(slitid, objname, extract):
    sobj = synthetic.make_specobj(slitid=slitid)
    sobj.MASKDEF_ID = 1000 + slitid
    sobj.MASKDEF_OBJNAME = objname
    sobj.RA = 10.
    sobj.DEC = 20.
    sobj.MASKDEF_EXTRACT = extract
    return sobj


def test_strip_maskdef_info():
    sobjs = synthetic.make_specobjs(
        _sobj(100, 'a', False), _sobj(200, 'forced', True), _sobj(300, 'b', False)
    )
    stripped = slitmask.strip_maskdef_info(sobjs)
    assert stripped.nobj == 2, 'the forced extraction should be removed'
    assert list(stripped.SLITID) == [100, 300], 'the detected objects should be kept'
    for sobj in stripped:
        for key in ['MASKDEF_ID', 'MASKDEF_OBJNAME', 'RA', 'DEC', 'MASKDEF_EXTRACT']:
            assert sobj[key] is None, f'{key} should be cleared'


class _Calls:
    """
    Records the calls the stand-ins receive.
    """
    def __init__(self):
        self.calls = {}

    def record(self, name, result):
        return lambda *args, **kwargs: self.calls.setdefault(name, (args, kwargs)) and result


def test_recover_maskdef_info(fake_dataset, monkeypatch):
    for name in ['f1.fits', 'f2.fits']:
        synthetic.touch(fake_dataset.raw_dir / name)
    synthetic.write_spec1d(
        fake_dataset.products_dir / 'Science' / 'spec1d_x.fits', _sobj(100, 'a', False),
        _sobj(200, 'forced', True)
    )
    c = _Calls()
    par = {
        'calibrations': {'traceframe': 'traceframe', 'slitedges': {'det_buffer': 5}},
        'reduce': {'slitmask': 'slitmask', 'findobj': {'find_fwhm': 3.}}
    }
    instrument = SimpleNamespace(
        default_pypeit_par=lambda: par, config_specific_par=lambda f: par,
        list_detectors=lambda: ['DET01']
    )
    slits = SimpleNamespace(maskfile=str(fake_dataset.raw_dir / 'f1.fits'))
    monkeypatch.setattr(slitmask, 'load_spectrograph', lambda name: instrument)
    monkeypatch.setattr(
        slitmask.buildimage, 'buildimage_fromlist',
        c.record('buildimage', SimpleNamespace(files=['f1.fits']))
    )
    monkeypatch.setattr(
        slitmask.edgetrace, 'EdgeTraceSet',
        c.record('edges', SimpleNamespace(get_slits=lambda: slits))
    )
    monkeypatch.setattr(
        slitmask, 'detector_platescale',
        lambda inst, det, raw: c.calls.setdefault('platescale', (det, raw)) and 0.18
    )
    monkeypatch.setattr(
        slitmask.slittrace, 'get_maskdef_objpos_offset_alldets', c.record('offsets', 'calib')
    )
    monkeypatch.setattr(slitmask.slittrace, 'average_maskdef_offset', c.record('average', 'avg'))
    monkeypatch.setattr(
        slitmask.slittrace, 'assign_addobjs_alldets',
        lambda sobjs, *args: c.calls.setdefault('assign', (sobjs, args)) and sobjs
    )

    sobjs = slitmask.recover_maskdef_info(
        fake_dataset, 'keck_mosfire', 1, ['f1.fits', 'f2.fits'], 'Science/spec1d_*.fits',
        dither_off=1.5
    )
    args, _ = c.calls['buildimage']
    assert args[1] == 1 and args[3] == [
        str(fake_dataset.raw_dir / 'f1.fits'), str(fake_dataset.raw_dir / 'f2.fits')
    ], 'the trace image should be built from the dataset\'s raw flats, on the detector'
    assert c.calls['platescale'] == (1, slits.maskfile), (
        'the plate scale should be read for the detector, from the mask file'
    )
    args, kwargs = c.calls['offsets']
    assert args[3] == [0.18] and kwargs == {'dither_off': 1.5}, (
        'the offsets should use the detector\'s plate scale and the dither offset'
    )
    assert c.calls['assign'][1][0] == 'avg', 'the averaged offsets should be used'
    assert sobjs.nobj == 1 and sobjs[0].MASKDEF_OBJNAME is None, (
        'the matching should start from the stripped spectra'
    )



def test_detector_platescale(tmp_path):
    raw = tmp_path / 'raw.fits'
    fits.PrimaryHDU().writeto(raw)
    seen = []
    instrument = SimpleNamespace(
        get_detector_par=lambda det, hdu: seen.append((det, len(hdu))) or {'platescale': 0.25}
    )
    assert slitmask.detector_platescale(instrument, 3, str(raw)) == 0.25, (
        'the plate scale of the detector parameters'
    )
    assert seen == [(3, 1)], 'the parameters should be read for the detector, from the file'


def test_check_maskdef_objects(fake_dataset):
    synthetic.write_spec1d(
        fake_dataset.products_dir / 'Science' / 'spec1d_a-mask.fits',
        _sobj(100, 'gal21', False), _sobj(200, 'gal49', True)
    )
    sobjs = slitmask.check_maskdef_objects(
        fake_dataset, 'Science/spec1d_a-*.fits', ['gal21', 'gal49']
    )
    assert sobjs.nobj == 2, 'the spectra should be returned'
    with pytest.raises(AssertionError, match="mask.fits: slit-mask object\\(s\\) \\['gal7'\\]"):
        slitmask.check_maskdef_objects(
            fake_dataset, 'Science/spec1d_a-*.fits', ['gal21', 'gal7']
        )
