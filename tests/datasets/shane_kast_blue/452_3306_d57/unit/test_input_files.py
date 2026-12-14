"""
Reading the dataset's PypeIt file.
"""
from pypeit import inputfiles

from pypeit_test.helpers.setups import dataset_pypeit_file


def test_get_spectrograph(dataset):
    pypeit_file = inputfiles.PypeItFile.from_file(str(dataset_pypeit_file(dataset)))
    spec = pypeit_file.get_spectrograph()
    assert spec.name == 'shane_kast_blue', (
        f'The spectrograph should be shane_kast_blue, not {spec.name}'
    )
