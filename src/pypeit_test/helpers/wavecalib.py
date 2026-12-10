"""
Helpers for tests of the wavelength calibration.
"""
from pypeit.wavecalib import WaveCalib


def check_rms(wave_calib, rms_max, what, index=0):
    """
    Check the RMS of the wavelength solutions of a calibration.

    Parameters
    ----------
    wave_calib : pypeit.wavecalib.WaveCalib
        The wavelength calibration.
    rms_max : float
        The threshold.
    what : str
        What is checked, for the failure message.
    index : int, optional
        The solution to check, which must have an RMS strictly below ``rms_max``.  If
        None, every solution that has an RMS (some slits or orders may not) must have
        one at most ``rms_max``.

    Raises
    ------
    AssertionError
        Raised if a checked RMS is too high, or if the solution checked has none.
    """
    if index is None:
        rms = [fit.rms for fit in wave_calib.wv_fits if fit.rms is not None]
        assert len(rms) > 0, f'{what}: no wavelength solution has an RMS'
        high = [r for r in rms if r > rms_max]
        assert len(high) == 0, (
            f'{what}: wavelength RMS too high: {len(high)} solution(s) above {rms_max} '
            f'(max {max(rms):.3f})'
        )
        return
    rms = wave_calib.wv_fits[index].rms
    assert rms is not None, f'{what}: wavelength solution {index} has no RMS'
    assert rms < rms_max, (
        f'{what}: wavelength RMS of solution {index} is {rms:.3f}, not below {rms_max}'
    )


def check_wavecalib_rms(dataset, rms_max, index=0, calib='WaveCalib_A_0_DET01.fits'):
    """
    Check the RMS of the wavelength solutions of a dataset's calibration.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    rms_max : float
        The threshold.
    index : int, optional
        The solution to check; None checks every solution (see :func:`check_rms`).
    calib : str, optional
        The ``WaveCalib`` file in the ``Calibrations`` directory, or a pattern matching
        exactly one.
    """
    calib_file = dataset.find_one(calib, directory='Calibrations')
    check_rms(
        WaveCalib.from_file(calib_file), rms_max, f'{dataset.name} {calib_file.name}',
        index=index
    )
