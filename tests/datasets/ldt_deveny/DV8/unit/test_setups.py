"""
``pypeit_setup`` on the dataset's raw data.
"""
from pypeit.scripts.setup import Setup

from pypeit_test.helpers.setups import check_pypeit_setup


def test_setup(dataset):
    check_pypeit_setup(dataset)


def test_setup_cfg_A(dataset):
    check_pypeit_setup(dataset, cfg='A')


def test_setup_param_block(dataset):
    """
    ``pypeit_setup -p`` adds a block of user parameters to the PypeIt file it writes,
    and without ``-p`` none of them is added.
    """
    pars = [
        '[calibrations]', '  [[slitedges]]', '    minimum_slit_length = 45',
        '  [[flatfield]]', '    pixelflat_min_wave = 4200', '[reduce]', '  [[findobj]]',
        '    find_fwhm = 6.0', '  [[extraction]]', '    use_user_fwhm = True'
    ]
    parblock_file = dataset.scratch / 'xtra_params.txt'
    parblock_file.write_text('\n'.join(pars) + '\n')
    args = ['-r', str(dataset.raw_dir), '-s', 'ldt_deveny', '-c', 'A', '-d', str(dataset.scratch)]
    pypeit_file = dataset.scratch / 'ldt_deveny_A' / 'ldt_deveny_A.pypeit'
    # Indentation doesn't matter, so the lines are compared without it
    expected = [line.strip() for line in pars]

    Setup.main(Setup.parse_args(args + ['-p', str(parblock_file)]))
    lines = [line.strip() for line in pypeit_file.read_text().splitlines()]
    missing = [par for par in expected if par not in lines]
    assert len(missing) == 0, f'The PypeIt file lacks the requested parameters: {missing}'

    Setup.main(Setup.parse_args(args))
    lines = [line.strip() for line in pypeit_file.read_text().splitlines()]
    found = [par for par in expected if par in lines]
    assert len(found) == 0, f'Without -p, the PypeIt file has the parameters: {found}'
