"""
Example unit tests: copy into ``tests/datasets/<instrument>/<setup>/unit/``, renamed to
``test_<topic>.py``.

Unit tests need only the dataset's raw data.
"""
from pypeit.pypeitsetup import PypeItSetup

from pypeit_test.helpers.images import grab_img


def test_load_image(dataset):
    img = grab_img(dataset, 'b1.fits.gz')
    assert img.image.shape == (1, 350, 2112), 'The raw frame should be one 350 x 2112 image'


def test_frame_types(dataset):
    files = dataset.find_all('b*.fits.gz', directory=dataset.raw_dir)
    setup = PypeItSetup(files, spectrograph_name=dataset.instrument)
    setup.run(setup_only=True)
    assert setup.fitstbl.find_frames('arc').sum() == 1, 'The dataset should have one arc'
