"""
2D coadds of slit-mask data: the spatial and spectral sampling factors, and the boxcar
radii.
"""
import numpy as np
import pytest

from pypeit import inputfiles
from pypeit import specobjs

COADD2D_FILE = 'gemini_gmos_gs_ham_b600_mos.coadd2d'


@pytest.mark.requires_steps('coadd2d')
def test_sampling_factors(dataset):
    coadd2d_file = inputfiles.Coadd2DFile.from_file(
        str(dataset.config.directory / COADD2D_FILE)
    )
    # Read the spec2d files of this reduction.  The paths must be Path objects:
    # Coadd2DFile joins them to the file names with the / operator.
    coadd2d_file.file_paths = [dataset.products_dir / 'Science']
    _, par, _ = coadd2d_file.get_pypeitpar(pypeit_fits=True)

    # The parameters set by the .coadd2d file
    assert par['coadd2d']['spat_samp_fact'] == 1.2, 'Wrong spatial sampling factor'
    assert par['coadd2d']['spec_samp_fact'] == 1.2, 'Wrong spectral sampling factor'
    boxcar_radius = par['reduce']['extraction']['boxcar_radius']
    missing_radius = par['reduce']['slitmask']['missing_objs_boxcar_rad']
    assert boxcar_radius == 1.5, 'Wrong boxcar radius'
    assert missing_radius == 1., 'Wrong boxcar radius for the undetected slit-mask objects'

    sobjs = specobjs.SpecObjs.from_fitsfile(dataset.find_all('Science/spec1d*.fits')[0])
    sobjs_coadd = specobjs.SpecObjs.from_fitsfile(
        dataset.find_all('Science_coadd/spec1d*.fits')[0]
    )

    # The boxcar radius of each coadded object, in arcsec, is the one set
    for sobj in sobjs_coadd:
        radius = missing_radius if sobj.MASKDEF_EXTRACT else boxcar_radius
        assert sobj.BOX_R_ASEC == radius, f'Wrong boxcar radius for slit {sobj.SLITID}'

    # The plate scale of the coadd is the original one times the spatial sampling factor
    platescale = sobjs[0].DETECTOR.platescale * par['coadd2d']['spat_samp_fact']
    for sobj in sobjs_coadd:
        assert np.isclose(sobj.DETECTOR.platescale, platescale), (
            f'Wrong plate scale of the coadded mosaic for slit {sobj.SLITID}'
        )
        for det in sobj.DETECTOR.detectors:
            assert det.platescale == sobj.DETECTOR.platescale, (
                f'Wrong plate scale of a coadded detector for slit {sobj.SLITID}'
            )

    # The spectra are resampled by the spectral sampling factor
    assert np.isclose(
        sobjs.OPT_WAVE.shape[1] / sobjs_coadd.OPT_WAVE.shape[1],
        par['coadd2d']['spec_samp_fact'], atol=0.01
    ), 'Wrong spectral sampling factor applied to the coadd'
