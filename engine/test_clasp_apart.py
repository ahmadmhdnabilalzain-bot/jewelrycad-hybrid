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


def test_the_made_tongue_holds_at_every_karat_that_cannot_cast_it():
    """14k, 21k, 22k: bent from cold worked sheet and soldered to its cast plate, each against its own strain limit."""
    for karat in (14, 21, 22):
        for width in (3.0, 4.3, 5.2, 8.0):
            p = BC.plan(width, karat, made=True)
            assert p.flex.strain <= BC.strain_limit(karat), (karat, width, p.flex.strain)
            assert p.L >= 1.1 * BC.spring_length(karat) - 1e-9, (karat, width, p.L, BC.spring_length(karat))
            assert abs((p.y_base[1] - p.y_base[0]) - BC.LEAF_T) < 1e-9, ('base leaf is not the sheet', karat, width)
            assert p.guide, ('nothing keeps the tongue from sliding sideways', karat, width)
        failing, line = BC.measured_apart(5.2, karat, made=True)
        assert not failing and line.startswith('clasp measured apart: holds'), (karat, failing, line)


def test_the_made_tongue_is_a_body_of_its_own_and_is_not_cast():
    for karat in (14, 21, 22):
        joint = BC.box_clasp(5.2, karat, made=True)
        sheet, plate = joint.body('tongue'), joint.body('tongue_plate')
        assert plate.cast and not sheet.cast and str(karat) + 'k' in sheet.bought['spec'], (karat, sheet.bought)
        assert '0.5 mm' in sheet.bought['spec'] and 'clasp' not in sheet.bought['item'], sheet.bought
        assert (sheet.solid ^ plate.solid).volume() < 1e-6, ('sheet and plate fill the same room', karat)
        assert sheet.solid.min_gap(plate.solid, 0.1) < 1e-3, ('the sheet does not sit in its plate', karat)
        assert abs(joint.cast_half('b').volume() - plate.solid.volume()) < 1e-6, karat
        assert len(sheet.solid.decompose()) == 1 and len(plate.solid.decompose()) == 1, karat
        assert BC.safety_failures(joint) == [], (karat, BC.safety_failures(joint))


def test_the_cast_clasp_is_as_it_was():
    for karat in (14, 18):
        joint = BC.box_clasp(5.2, karat)
        assert [b.name for b in joint.bodies] == ['box', 'tongue', 'safety'] and joint.body('tongue').cast, karat


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
