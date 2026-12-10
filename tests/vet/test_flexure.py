import os
import numpy as np
from pypeit import spec2dobj
from pypeit import multislit_flexure
from pypeit.spectrographs.util import load_spectrograph
from pypeit import inputfiles

from pypeit.tests.tstutils import data_output_path
from pathlib import Path
from IPython import embed

import pytest

def test_spat_flexure_science(redux_out):

    specs = ['keck_hires', 'keck_esi', 'keck_deimos']
    setups = ['Q1009+2956_G10H_BLUE_C5_ECH_-0.00_XD_1.02_1x3', 'Ech_2x1', '830G_LVM_8400']
    detnames = ['MSC01', 'DET01', 'MSC03']
    flexure_sigdet = [1., 0.1, 5.]
    flexure_maxlag = [5, 10, 10]
    spat_flexure = [1.3, 0.1, 0.2]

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


def test_flex_multi(redux_out):

    # Set output file
    outfile = data_output_path('tst_multi_flex.fits')
    if os.path.isfile(outfile):
        # Remove it if it already exists
        os.remove(outfile)

    spec1d_file = os.path.join(redux_out,
                             'keck_deimos',
                             '830G_M_8500', 
                             'Science', 
                             'spec1d_DE.20100913.22358-CFHQS1_DEIMOS_20100913T061231.334.fits')

    msFlex = multislit_flexure.MultiSlitFlexure(s1dfile=spec1d_file) 
    # Parameters
    keck_deimos = load_spectrograph('keck_deimos')
    par = keck_deimos.default_pypeit_par()
    # Init                    
    msFlex.init(keck_deimos, par['flexure'])
    # INITIAL SKY LINE STUFF
    msFlex.measure_sky_lines()
    # FIT SURFACES
    msFlex.fit_mask_surfaces()
    # Apply
    msFlex.update_fit()
    # QA
    #mask = header['TARGET'].strip()
    #fnames = header['FILENAME'].split('.')
    #root = mask+'_'+fnames[2]
    #mdFlex.qa_plots('./', root)

    # Write
    msFlex.to_file(outfile, overwrite=True)

    # Read
    msFlex2 = multislit_flexure.MultiSlitFlexure.from_file(outfile)
    # Check
    assert np.array_equal(msFlex2.fit_b, msFlex.fit_b), 'Bad read'

    # Try to overwrite
    msFlex2.to_file(outfile, overwrite=True)

    # Clean up
    if os.path.isfile(outfile):
        os.remove(outfile)
