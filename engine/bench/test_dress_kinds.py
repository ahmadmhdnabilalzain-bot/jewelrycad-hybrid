"""uv run python engine/bench/test_dress_kinds.py: cufflinks and a tie bar are read, briefed and signed off as their own
kinds, and a piece of the wrong size is refused."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import handed_over
import render
import seats
from bench import brief, checklist
from bench.reading import differences, parse


def reading(kind: str):
    element = {'name': 'shank.plain', 'count': 1, 'technique': 'plain', 'role': 'main'}
    return parse({'kind': kind, 'worn': 'on a shirt', 'metal': '18k yellow', 'size': 'standard', 'elements': [element]},
                 'reading.yaml')


def discs(across: float) -> m3d.Manifold:
    """A pair of round faces, +Z out, each a plain 2 mm plate."""
    one = m3d.Manifold.cylinder(2.0, across / 2, across / 2, 256)
    return one + one.translate([across + 5, 0, 0])


def bar(long: float) -> m3d.Manifold:
    return m3d.Manifold.cube([long, 6.0, 2.0], True)


def signed(kind: str, solid, size: float | None, bodies: int) -> dict:
    order = checklist.Order(kind, design=kind, bodies=bodies, length_mm=size)
    with tempfile.TemporaryDirectory() as out:
        return checklist.sign_off(seats.manifold_to_trimesh(solid), [], order, out, photo_stones=[])


def held_to_its_size(kind: str, make, good: float, bodies: int, silly: float):
    r = reading(f'{kind}.{"toggle" if kind == "cufflinks" else "clip"}')
    assert differences(r, kind, (('shank.plain', 1),), 0) == []
    assert differences(r, 'ring', (('shank.plain', 1),), 0), 'taken as a ring'
    assert r.kind in brief.brief(r)
    ok = signed(kind, make(good), good, bodies)
    assert ok['castable'], ok['failing']
    for solid, ordered, word in ((make(good * 1.3), good, 'mm off'), (make(silly), silly, 'is worn'),
                                 (make(good), None, 'no size')):
        failing = signed(kind, solid, ordered, bodies)['failing']
        assert any(word in f for f in failing), (word, failing)
    assert handed_over.RENDER_KIND[kind] in render.VIEWS


def test_cufflinks():
    held_to_its_size('cufflinks', discs, 16.0, 2, 30.0)


def test_a_tie_bar():
    held_to_its_size('tie_bar', bar, 50.0, 1, 90.0)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
