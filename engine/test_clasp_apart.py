"""Run: PYTHONPATH=engine python -P engine/test_clasp_apart.py: a bracelet written flat never has its box clasp shut in
the file, so the clasp is measured shut on the joint itself and the sheet says what was found."""
import importlib
from dataclasses import replace

BC = importlib.import_module('joints.box_clasp')


def test_the_clasp_measured_apart_holds():
    for width in (3.0, 5.2):
        failing, line = BC.measured_apart(width, 18)
        assert not failing and line.startswith('clasp measured apart: holds'), (width, failing, line)


def test_below_18k_a_cast_tongue_is_not_said_to_hold():
    """The tongue is cast on the end link; 14k, 21k and 22k take a set unless the leaf is cold worked sheet."""
    failing, line = BC.measured_apart(5.2, 14)
    assert failing and 'holds (' not in line and any('not cold worked' in f for f in failing), (failing, line)


def test_a_clasp_that_would_not_hold_is_not_said_to():
    was = BC.closure
    cast = was(4.0)
    BC.closure = lambda w, k=18: replace(cast, spring=replace(cast.spring, state='cast'))     # a leaf left soft
    try:
        failing, line = BC.measured_apart(4.0)
    finally:
        BC.closure = was
    assert failing and 'holds' not in line and any('yield' in f for f in failing), (failing, line)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
