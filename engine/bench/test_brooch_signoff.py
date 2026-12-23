"""uv run python engine/bench/test_brooch_signoff.py: a brooch is signed off only with a pin and catch that are there and
work on the written casting, and at a weight its cloth can carry."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import seats
from bench import checklist
from bench.pin_catch import closure
from bench.test_pin_catch import plate, shell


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


def test_a_brooch_has_its_own_pictures():
    import handed_over
    import render

    assert handed_over.RENDER_KIND['brooch'] == 'brooch' and 'brooch' in render.VIEWS


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
