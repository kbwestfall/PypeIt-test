import os, sys
import numpy as np
from pathlib import Path

from pypeit.spectrographs.util import load_spectrograph
from pypeit.wavecalib import WaveCalib

import pytest
from IPython import embed


def test_deimos(redux_out):

    for setup, index, rms, mosaic in zip(
        ['1200B_LVM_5200', '600ZD_M_6500', '900ZD_LVM_5500'],
        [3, 1, 1],
        [0.15, 0.35, 0.1],
        ['MSC03', 'MSC03', 'MSC03']
        ):
        setupID = 'A_0'
        # Check that spatial flexure shift was set!
        file_path = os.path.join(redux_out,
                             'keck_deimos',
                             setup,
                             'Calibrations',
                             f'WaveCalib_{setupID}_{mosaic}.fits')
        # Load
        waveCalib = WaveCalib.from_file(file_path)
        assert waveCalib.wv_fits[index].rms < rms, f'RMS of keck_deimos {setup} is too high!'

def test_keck_hires(redux_out):

    _redux_out = Path(redux_out).absolute()
    for setup, rms in zip(['J0100+2802_H204Hr_RED_C1_ECH_-0.82_XD_1.62_1x2',
                           'J0100+2802_H204Hr_RED_C1_ECH_0.75_XD_1.69_1x2',
                           'J0100+2802_H237Hr_RED_C1_ECH_-0.91_XD_1.46_1x2',
                           'J0100+2802_H237Hr_RED_C1_ECH_0.88_XD_1.46_1x2',
                           'J0100+2802_N255Hr_RED_C2_ECH_0.74_XD_1.39_1x3',
                           'J0306+1853_U074_RED_C2_ECH_-0.86_XD_1.31_1x3',
                           'J0306+1853_U074_RED_C2_ECH_0.72_XD_1.42_1x3',
                           'J1723+2243_W241_RED_C5_ECH_-0.15_XD_0.90_2x2',
                           'Q1009+2956_G10H_BLUE_C5_ECH_-0.00_XD_1.02_1x3'],
                          [0.37,
                           0.29,
                           0.37,
                           0.25,
                           0.45,
                           0.32,
                           0.30,
                           0.21,
                           0.35]):

        # get WaveCalib file
        this_calib = _redux_out / 'keck_hires' / setup / 'Calibrations'
        assert this_calib.is_dir(), f'Calibration directory {this_calib} does not exist!'
        file_path = list(this_calib.glob(f'WaveCalib_*.fits'))[0]
        # Load
        waveCalib = WaveCalib.from_file(file_path)
        # get all the rms values
        rms_vals = np.array([ww.rms for ww in waveCalib.wv_fits if ww.rms is not None])
        # check the wavelength solution rms
        assert np.all(rms_vals <= rms), f'wave RMS for setup {setup} is too high!'
