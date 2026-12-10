"""
2D coadds: the default output name.
"""
from pypeit import coadd2d


def test_default_basename_single_spec2d(dataset):
    """
    The default name of a coadd of one spec2d file, whose raw file is ``.fits.fz``
    (see ``spectrographs/soar_goodman.py``): the first and last file are the same, and
    the raw extension is stripped completely.
    """
    spec2d = dataset.find_one('Science/spec2d*.fits')
    basename = coadd2d.CoAdd2D.default_basename([str(spec2d)])
    assert basename == (
        '0141_BB034315_m660205_10-02-2023-0141_BB034315_m660205_10-02-2023-BB034315_m660205'
    ), 'Wrong basename for soar_goodman_blue/M1'
    assert '.fits' not in basename and '.fz' not in basename, (
        'Raw extension not fully stripped from basename'
    )
