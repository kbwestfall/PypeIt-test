"""
The spatial flexure correction of the science frames.
"""
from pypeit import spec2dobj


def test_spat_flexure(dataset):
    spec2d = spec2dobj.Spec2DObj.from_file(
        dataset.find_one('Science/spec2d_LR.20181206.40617-nR2n25061_LRISr_*.fits'), 'DET01'
    )
    assert spec2d.sci_spat_flexure is not None, 'A spatial flexure shift should be measured'
    assert spec2d.sci_spat_flexure > 0., (
        f'The spatial flexure shift should be positive, not {spec2d.sci_spat_flexure}'
    )
