"""
A value in the dataset's PypeIt file overriding the one in a raw file's header.
"""
from pypeit import inputfiles
from pypeit.metadata import PypeItMetaData
from pypeit.spectrographs.util import load_spectrograph

from pypeit_test.helpers.setups import dataset_pypeit_file


def test_lris_blue_pypeit_overwrite(dataset):
    pypeit_file = inputfiles.PypeItFile.from_file(str(dataset_pypeit_file(dataset)))
    # Read the raw files from this checkout's raw-data directory
    pypeit_file.file_paths = [dataset.raw_dir]
    data_files = pypeit_file.filenames

    spectrograph = load_spectrograph('keck_lris_blue')
    par = spectrograph.default_pypeit_par()
    fitstbl = PypeItMetaData(spectrograph, par, files=data_files)
    fitstbl_usr = PypeItMetaData(spectrograph, par, files=data_files, usrdata=pypeit_file.data)
    assert fitstbl['target'][0] == 'unknown', 'The target in the header should be unknown'
    assert fitstbl_usr['target'][0] == 'test', 'The PypeIt file should set the target to test'
