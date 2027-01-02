"""uv run python engine/bench/test_brooch_signoff.py: a brooch is signed off only with a pin and catch that are there and
work on the written casting, and at a weight its cloth can carry."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import seats
from bench import checklist
from bench.pin_catch import closure
from bench.test_pin_catch import plate, shell
from jeweller import handover
from jeweller.__main__ import order_arguments


def signed(host, without: str = '', pin: bool = True) -> dict:
    c = closure(host)
    parts = [(n, m) for n, m in c.findings() if n != without]
    order = checklist.Order('brooch', design='brooch', pin=c.record if pin else None)
    with tempfile.TemporaryDirectory() as out:
        return checklist.sign_off(seats.manifold_to_trimesh(c.fit(host)), [], order, out, photo_stones=[], findings=parts)


def said(rep: dict, word: str) -> list[str]:
    return [f for f in rep['failing'] if word in f]


def test_a_good_brooch_is_castable():
    rep = signed(shell())
    assert rep['castable'], rep['failing']


def test_a_brooch_without_its_catch_or_its_record_fails():
    assert said(signed(shell(), without='catch'), 'catch is not among the bought parts')
    assert said(signed(shell(), pin=False), 'does not say where the pin back sits')


def test_a_brooch_too_heavy_for_cloth_fails():
    rep = signed(plate(70, 40))
    assert said(rep, 'brooch weight'), (rep['grams'], rep['failing'])


def test_an_ordered_brooch_size_is_held():
    """A brooch ordered at a size is measured, as a pendant is: it was signed off at any size."""
    c = closure(shell())
    made = seats.manifold_to_trimesh(c.fit(shell()))
    across = float(max(made.extents[:2]))
    for ordered, fails in ((across, False), (across * 1.4, True), (across * 0.7, True)):
        order = checklist.Order('brooch', design='brooch', pin=c.record, length_mm=ordered)
        with tempfile.TemporaryDirectory() as out:
            rep = checklist.sign_off(made, [], order, out, photo_stones=[], findings=c.findings())
        assert bool(said(rep, 'brooch.size')) is fails, (ordered, across, rep['failing'])


def test_a_brooch_has_its_own_pictures():
    import handed_over
    import render

    assert handed_over.RENDER_KIND['brooch'] == 'brooch' and 'brooch' in render.VIEWS


def test_the_jeweller_takes_a_brooch_order_and_keeps_its_pin():
    """The workbench command accepts --kind brooch, and the pin back survives the hand-over between the two processes."""
    ap = argparse.ArgumentParser()
    order_arguments(ap)
    assert ap.parse_args(['--kind', 'brooch']).kind == 'brooch'
    c = closure(shell())
    order = checklist.Order('brooch', design='brooch', pin=c.record)
    back = handover._order(json.loads(json.dumps(asdict(order))))
    assert back.pin == c.record, back.pin
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(seats.manifold_to_trimesh(c.fit(shell())), [], back, out, photo_stones=[], findings=c.findings())
    assert rep['castable'], rep['failing']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
