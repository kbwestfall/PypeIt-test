import numpy as np
from pypeit import spec2dobj
from pypeit import inputfiles

from pathlib import Path
from IPython import embed

import pytest

def test_spat_flexure_science(redux_out):

    # The keck_deimos/830G_LVM_8400 part of this test is in that dataset's
    # vet/test_flexure.py
    specs = ['keck_hires', 'keck_esi']
    setups = ['Q1009+2956_G10H_BLUE_C5_ECH_-0.00_XD_1.02_1x3', 'Ech_2x1']
    detnames = ['MSC01', 'DET01']
    flexure_sigdet = [1., 0.1]
    flexure_maxlag = [5, 10]
    spat_flexure = [1.3, 0.1]

    for spec, setup, det, sigdet, maxlag, flex in zip(specs, setups, detnames, flexure_sigdet, flexure_maxlag, spat_flexure):

        # Define the path with the raw data
        data_redux = Path(redux_out).absolute() / spec / setup
        assert data_redux.exists(), f'TEST ERROR: REDUX data path does not exist for {spec}/{setup}'

        # find pypeit file
        pypeit_file = data_redux / f'{spec.lower()}_{setup.lower()}.pypeit'
        assert pypeit_file.exists(), 'Missing test pypeit file'
        pypeitFile = inputfiles.PypeItFile.from_file(pypeit_file)
        _, par, _ = pypeitFile.get_pypeitpar()
        # check flexure parameters
        assert par['scienceframe']['process']['spat_flexure_correct'] == True, 'Spat flexure should be set to True'
        assert par['scienceframe']['process']['spat_flexure_sigdetect'] == sigdet, f'Spat flexure sigdetect should be {sigdet}'
        assert par['scienceframe']['process']['spat_flexure_maxlag'] == maxlag, f'Spat flexure maxlag should be {maxlag}'

        # read the spec2d file
        spec2d_files = list(data_redux.glob('Science/spec2d*.fits'))
        assert len(spec2d_files) > 0, 'No spec2d files found'
        spat_flex_list = []
        for spec2d_file in spec2d_files:
            spec2dObj = spec2dobj.Spec2DObj.from_file(spec2d_file, det)
            spat_flex_list.append(spec2dObj.sci_spat_flexure)
        spat_flex_list = np.array(spat_flex_list)
        assert np.all(spat_flex_list != None), 'Spat flexure should not be None'
        assert np.all(spat_flex_list < par['scienceframe']['process']['spat_flexure_maxlag']), \
            'Spat flexure should be less than maxlag'
        assert np.all(np.isclose(spat_flex_list, flex, atol=1.5)), f'Spat flexure should be close to {flex} pixels'
