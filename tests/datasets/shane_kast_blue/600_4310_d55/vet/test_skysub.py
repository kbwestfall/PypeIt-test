"""
Sky subtraction with user-defined sky regions.
"""
from pathlib import Path

import numpy as np

from pypeit import exposure
from pypeit import io
from pypeit import pypeit
from pypeit import spec2dobj
from pypeit.calibframe import CalibFrame
from pypeit.core import skysub
from pypeit.images.buildimage import SkyRegions
from pypeit.spectrographs.util import load_spectrograph


def test_skysub(dataset):
    spec = load_spectrograph('shane_kast_blue')
    spec2d = dataset.find_one('Science/spec2d_b24-Feige66*.fits')
    spec2d_obj = spec2dobj.Spec2DObj.from_file(spec2d, spec.get_det_name(1), chk_version=True)

    # The SkyRegions file is written next to copies of the calibrations, in scratch
    calib_dir = dataset.copy_to_scratch('Calibrations')
    calib_key, _ = CalibFrame.parse_key_dir(spec2d_obj.calibs['EDGES'], from_filename=True)
    regfile = Path(SkyRegions.construct_file_name(
        calib_key, calib_dir=str(calib_dir),
        basename=io.remove_suffix(spec2d_obj.head0['FILENAME'])
    )).absolute()

    # Make the mask regions
    region = ':40,60:'
    status, regs = skysub.read_userregions(
        region, spec2d_obj.slits.nslits,
        maxslitlength=np.max(spec2d_obj.slits.get_slitlengths(initial=True))
    )
    assert status == 0, 'Bad user region status'
    # And save them to the SkyRegions file
    left, right, _ = spec2d_obj.slits.select_edges(initial=True)
    mask = skysub.generate_mask('MultiSlit', regs, spec2d_obj.slits, left, right)
    SkyRegions(image=mask.astype(float), PYP_SPEC='shane_kast_blue').to_file(file_path=regfile)
    assert regfile.exists(), 'Regions not written'

    # Re-reduce the standard using the "user-defined" sky regions, from a copy of the
    # .pypeit file, so nothing is written next to the original
    pypeit_file = dataset.copy_to_scratch('shane_kast_blue_A.pypeit')
    pypeit_obj = pypeit.PypeIt(
        str(pypeit_file), reuse_calibs=True, overwrite=True, redux_path=str(dataset.scratch)
    )
    assert pypeit_obj.fitstbl.n_calib_groups == 1, 'Number of calibration groups changed'
    is_standard = pypeit_obj.fitstbl.find_frames('standard')
    assert np.sum(is_standard) == 1, 'Number of standard frames changed'
    std_frame = np.where(is_standard)[0]
    calib_id = pypeit_obj.fitstbl.find_frame_calib_groups(std_frame[0])[0]

    # Use the SkyRegions file.  The products are returned, not written.
    pypeit_obj.par['reduce']['skysub']['user_regions'] = 'user'
    new_spec2d, new_spec1d = exposure.reduce_exposure(
        spec, pypeit_obj.fitstbl, pypeit_obj.par, std_frame, calib_id, str(calib_dir)
    )
    # TODO: Would be nice to have tests that can tell whether or not the code actually used
    # the SkyRegions file...
    assert len(new_spec1d) == 1, 'Should extract 1 spectrum'

    # And try again using a directly defined region
    pypeit_obj.par['reduce']['skysub']['user_regions'] = region
    _new_spec2d, _new_spec1d = exposure.reduce_exposure(
        spec, pypeit_obj.fitstbl, pypeit_obj.par, std_frame, calib_id, str(calib_dir)
    )
    assert len(_new_spec1d) == 1, 'Should extract 1 spectrum'

    # The results should be identical.  (np.array_equal caused an error in the cloud.)
    assert np.allclose(new_spec1d[0].BOX_WAVE, _new_spec1d[0].BOX_WAVE), (
        'wavelength should be the same'
    )
    assert np.allclose(new_spec1d[0].BOX_COUNTS, _new_spec1d[0].BOX_COUNTS), (
        'extracted counts should be the same'
    )
