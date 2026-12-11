"""
Echelle object finding on the reduced exposure of BD+28d4211: filling in a missing
order with the plate-scale conversion, and the limit on the trace centroid shifts.
"""
import numpy as np
import pytest

from pypeit import spec2dobj
from pypeit import specobjs
from pypeit.core import findobj_skymask
from pypeit.spectrographs.util import load_spectrograph


@pytest.fixture
def esi_data(dataset):
    """
    The spectra and images of the BD+28d4211 exposure most useful for the tests.

    Returns a dict with:

    - ``sobjs``: the spectra of the object with ``ECH_OBJID`` 1, one per order;
    - ``order_vec``: the sorted echelle orders;
    - ``slit_left``, ``slit_right``: the tweaked slit edges, (nspec, norders), or the
      original ones if they weren't tweaked;
    - ``slit_spat_id``: the spatial ID of each slit;
    - ``image``, ``ivar``: the science image and its inverse-variance model;
    - ``slitmask``: the slit image (-1 off the slits);
    - ``spec_min_max``: the spectral range of each order, (2, norders);
    - ``norders``: the number of orders;
    - ``binning``: the detector binning.
    """
    spec1d_file = dataset.find_one('Science/spec1d_e221024_0040-BD+28d4211_ESI_*.fits')
    spec2d_file = dataset.find_one('Science/spec2d_e221024_0040-BD+28d4211_ESI_*.fits')

    sobjs_all = specobjs.SpecObjs.from_fitsfile(spec1d_file)
    sobjs = sobjs_all[sobjs_all.ECH_OBJID == 1]

    spec2d = spec2dobj.Spec2DObj.from_file(spec2d_file, 'DET01')
    slits = spec2d.slits
    nspec = spec2d.sciimg.shape[0]
    norders = slits.nslits
    return dict(
        sobjs=sobjs, order_vec=np.sort(np.unique(sobjs.ECH_ORDER)),
        slit_left=slits.left if slits.left_tweak is None else slits.left_tweak,
        slit_right=slits.right if slits.right_tweak is None else slits.right_tweak,
        slit_spat_id=slits.spat_id, image=spec2d.sciimg, ivar=spec2d.ivarmodel,
        slitmask=slits.slit_img(),
        # The file's specmin and specmax are infinite; use the full spectral range
        spec_min_max=np.array([[0] * norders, [nspec - 1] * norders]), norders=norders,
        binning=sobjs_all[0].DETECTOR.binning
    )


def _check_filled_order(sobjs_filled, missing_order, src, pscale_conv):
    """
    Check the object ``ech_fill_in_orders`` added in the missing order: its FWHM, mask
    width and boxcar radius, in pixels, are the source order's times ``pscale_conv``.
    """
    filled = sobjs_filled[sobjs_filled.ECH_ORDER == missing_order]
    assert len(filled) == 1, (
        f'One object should be filled in for order {missing_order}, not {len(filled)}'
    )
    for name in ['FWHM', 'maskwidth', 'BOX_R_PIX']:
        value = getattr(filled[0], name)
        expected = getattr(src, name) * pscale_conv
        assert np.isclose(value, expected), (
            f'The filled-in {name} is {value}, not {expected} (pscale_conv={pscale_conv})'
        )


def test_fill_in_orders_plate_scale_conversion(esi_data):
    """
    ``ech_fill_in_orders`` scales the FWHM, mask width and boxcar radius of a filled-in
    order by the ratio of the plate scales: unchanged with a uniform plate scale, and
    doubled when the missing order has half the source order's plate scale.
    """
    sobjs = esi_data['sobjs']
    order_vec = esi_data['order_vec']
    # Drop the highest order, as if it were missing
    missing_order = order_vec[-1]
    sobjs_partial = sobjs[sobjs.ECH_ORDER != missing_order]
    obj_id = np.ones(len(sobjs_partial), dtype=int)
    # The source is the nearest detected order
    src = sobjs_partial[sobjs_partial.ECH_ORDER == order_vec[-2]][0]
    args = (
        sobjs_partial, esi_data['slit_left'], esi_data['slit_right'],
        esi_data['slit_spat_id'], order_vec
    )

    plate_scale = np.full(esi_data['norders'], 0.154)
    _check_filled_order(
        findobj_skymask.ech_fill_in_orders(*args, plate_scale, obj_id), missing_order, src, 1.
    )
    plate_scale[-1] = 0.077
    _check_filled_order(
        findobj_skymask.ech_fill_in_orders(*args, plate_scale, obj_id), missing_order, src,
        0.154 / 0.077
    )


def _find_main_object(esi_data, plate_scale, maxshift):
    """
    Find the objects in each order with the given limit on the centroid shifts, and
    return those of the object found in the most orders.
    """
    sobjs = findobj_skymask.ech_findobj_ineach_order(
        esi_data['image'], esi_data['ivar'], esi_data['slitmask'], esi_data['slit_left'],
        esi_data['slit_right'], esi_data['slit_spat_id'], esi_data['order_vec'],
        esi_data['spec_min_max'], plate_scale, maxshift=maxshift,
        inmask=esi_data['ivar'] > 0, snr_thresh=10.
    )
    obj_id = findobj_skymask.ech_fof_sobjs(
        sobjs, esi_data['slit_left'], esi_data['slit_right'], esi_data['order_vec'],
        plate_scale, fof_link=1.5
    )
    ids, counts = np.unique(obj_id, return_counts=True)
    return sobjs[obj_id == ids[np.argmax(counts)]]


def test_ech_findobj_ineach_order_maxshift(esi_data):
    """
    ``maxshift`` limits the centroid shifts of ``ech_findobj_ineach_order``: with 0, the
    traces stay at the initial peak; with 2 pixels, they follow the spectrum's
    curvature, so the two differ on every order by more than 0.1 pixel on average.
    """
    plate_scale = load_spectrograph('keck_esi').order_platescale(
        esi_data['order_vec'], binning=esi_data['binning']
    )
    sobjs_tight = _find_main_object(esi_data, plate_scale, 0.)
    sobjs_loose = _find_main_object(esi_data, plate_scale, 2.)
    for label, sobjs in [('0', sobjs_tight), ('2', sobjs_loose)]:
        assert len(sobjs) == esi_data['norders'], (
            f'With maxshift={label}, {len(sobjs)} objects were found for '
            f'{esi_data["norders"]} orders'
        )
    for sobj_tight, sobj_loose in zip(sobjs_tight, sobjs_loose):
        mean_diff = np.abs(sobj_loose.TRACE_SPAT - sobj_tight.TRACE_SPAT).mean()
        assert mean_diff > 0.1, (
            f'Order {sobj_tight.ECH_ORDER}: TRACE_SPAT should differ by more than 0.1 pixel '
            f'between maxshift=0 and maxshift=2, not {mean_diff:.4f}'
        )
