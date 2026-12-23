"""Milgrain and rope along a traced edge.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_border.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import repair

from bench import pierced
from bench.part_library import border, chart

TOP = 1.0      # mm, the plate's face


def plate(across: float):
    """A wavy six-lobed plate as traced, and the line 0.4 mm inside its edge on its face."""
    a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    r = across / 2 * (1 + .1 * np.cos(6 * a))
    outline = pierced.closed_curve(np.stack([r * np.cos(a), r * np.sin(a)], 1))
    metal = repair.from_manifold(pierced.sheet(outline, [], TOP).translate((0, 0, TOP)))
    inner = outline * (1 - .8 / across)
    return metal, np.column_stack([inner, np.full(len(inner), TOP)])


def casts(metal, above: float):
    assert metal.is_watertight and len(metal.split()) == 1, len(metal.split())
    assert abs(metal.vertices[:, 2].max() - TOP - above) < .08, metal.vertices[:, 2].max()
    rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
    assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], rep['checks']


def test_milgrain_on_a_traced_edge():
    for across, bead in ((8.0, .4), (14.0, .7), (30.0, 1.2)):
        metal, line = plate(across)
        casts(border.milgrain(metal, line, bead, closed=True), (1 - border.SINK) * bead)
        casts(border.milgrain(metal, line[:len(line) // 3], bead), (1 - border.SINK) * bead)


def test_rope_on_a_traced_edge():
    for across, diameter in ((10.0, .5), (16.0, 1.0), (30.0, 1.8)):
        metal, line = plate(across)
        out = border.rope(metal, line, diameter, closed=True)
        casts(out, (1 - border.SINK) * diameter)


def test_a_corner_is_rounded_to_one_and_a_half_ropes():
    a = np.linspace(0, 1, 21)[:, None]
    corners = np.array([(0, 0, 0), (8, 0, 0), (8, 8, 0), (0, 8, 0.0)])
    square = np.vstack([p + a[:-1] * (q - p) for p, q in zip(corners, np.roll(corners, -1, 0))])
    out = chart.rounded(square, 1.2, closed=True)
    d0, d1 = out - np.roll(out, 1, 0), np.roll(out, -1, 0) - out
    turn = np.arccos(np.clip((d0 * d1).sum(1) / np.linalg.norm(d0, axis=1) / np.linalg.norm(d1, axis=1), -1, 1))
    assert (turn / np.linalg.norm(d0, axis=1)).max() < 1.15 / 1.2, 1 / (turn / np.linalg.norm(d0, axis=1)).max()
    assert np.abs(out - (4, 0, 0)).sum(1).min() < .06                  # the straights stay put
    assert np.linalg.norm(out - (8, 8, 0), axis=1).min() > .3          # the corner is cut
    held = chart.rounded(square, 1.2, closed=True, keep=[(8, 8, 0)])
    assert np.linalg.norm(held - (8, 8, 0), axis=1).min() < .1


def test_outside_the_range_it_says_why():
    metal, line = plate(10.0)
    for words, call in (('0.4 to 1.2', lambda: border.milgrain(metal, line, .3)),
                        ('0.5 to 1.8', lambda: border.rope(metal, line, .4)),
                        ('two points', lambda: border.rope(metal, line[:1], .8)),
                        ('separate bodies', lambda: border.milgrain(metal, line + (0, 0, 2.0), .5))):
        try:
            call()
        except ValueError as e:
            assert words in str(e), str(e)
        else:
            raise AssertionError(f'accepted: {words}')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
