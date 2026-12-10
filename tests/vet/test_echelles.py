""" Tests on echelle spectrographs """
import sys

import pytest

# The other echelle datasets' tests are in their dataset directories, and use
# pypeit_test.helpers.echelle.check_orders (see tests/MIGRATION.md).

#def test_keck_hires_orders(redux_out):
#    """ Confirm that all of the orders processed fine for each setup"""
#    instr = 'keck_hires'
#
#    # Some orders are rightly rejected
#    chk_orders(instr, redux_out, det='MSC01', max_bad=3)
