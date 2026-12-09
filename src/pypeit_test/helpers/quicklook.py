"""
Helpers for tests of ``pypeit_ql`` products.
"""
from pypeit import specobjs
from pypeit.inputfiles import PypeItFile


def ql_reduction_dir(dataset, name, folder):
    """
    Return the directory of one quick-look reduction.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    name : str
        The name of the quick-look run, from the ``[[ql]]`` table of ``dataset.toml``.
    folder : str
        The reduction folder ``pypeit_ql`` names after the science frames, e.g. ``b27``
        or ``b27-b28``.

    Returns
    -------
    pathlib.Path
        ``<workdir>/QL_<name>/<folder>``.
    """
    return dataset.workdir / f'QL_{name}' / folder


def check_ql_products(dataset, name, folder, spectrograph=None):
    """
    Check the products of one quick-look reduction, and read its spectra.

    The reduction must have a ``.pypeit`` file with ``quicklook`` set, and exactly one
    ``spec2d`` and one ``spec1d`` file in its ``Science`` directory.

    Parameters
    ----------
    dataset : pypeit_test.plugin.DatasetContext
        The dataset.
    name : str
        The name of the quick-look run.
    folder : str
        The reduction folder (see :func:`ql_reduction_dir`).
    spectrograph : str, optional
        The spectrograph, which names the ``.pypeit`` file; defaults to the dataset's
        instrument.

    Returns
    -------
    pypeit.specobjs.SpecObjs
        The extracted spectra.

    Raises
    ------
    AssertionError
        Raised if the ``.pypeit`` file isn't a quick-look file.
    pypeit_test.plugin.DatasetPathError
        Raised if a file is missing, or if there is more than one ``spec2d`` or
        ``spec1d`` file.
    """
    spectrograph = dataset.instrument if spectrograph is None else spectrograph
    rdx_dir = ql_reduction_dir(dataset, name, folder)
    pypeit_file = dataset.find_one(f'{spectrograph}_A.pypeit', directory=rdx_dir)
    # The configuration values are strings; as_bool reads 'False' as False
    rdx = PypeItFile.from_file(pypeit_file).config['rdx']
    assert 'quicklook' in rdx and rdx.as_bool('quicklook'), (
        f'{pypeit_file} should set quicklook'
    )
    dataset.find_one('spec2d*', directory=rdx_dir / 'Science')
    spec1d_file = dataset.find_one('spec1d*.fits', directory=rdx_dir / 'Science')
    return specobjs.SpecObjs.from_fitsfile(spec1d_file)
