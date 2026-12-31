"""A wire that changes its width is smooth along its whole length: no stairs, no line where the reading passes from one
stretch to the next. A wire of one width is read exactly as before.

    PYTHONPATH=engine python -P engine/bench/test_wires_taper.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import wires  # noqa: E402

ROUGH_MM = 0.001             # most that the surface may stand off a smooth line
OFF = 0.30                   # mm from the wire's middle, where the surface is read


def _path(xyz: np.ndarray, width) -> wires.Path:
    up = np.tile([0.0, 0.0, 1.0], (len(xyz), 1))
    half = np.broadcast_to(np.asarray(width, float) / 2, len(xyz)).copy()
    return wires.Path(xyz, up, half, half.copy())


def _curl(width, turn_deg: float = 200.0, radius: float = 1.5) -> wires.Path:
    a = np.radians(np.linspace(0, turn_deg, int(np.radians(turn_deg) * radius / wires.SAMPLE_MM) + 1))
    return _path(np.stack([radius * np.sin(a), radius * np.cos(a), 0 * a], 1), width(np.degrees(a)))


def _roughness(d: np.ndarray, window: int = 41) -> float:
    """Largest distance of the readings from a parabola fitted to the places round each of them, mm."""
    x = np.arange(window) - window // 2
    fit = np.linalg.pinv(np.stack([x ** 0, x, x ** 2], 1).astype(float))[0]
    return float(np.abs(np.convolve(d, fit[::-1], 'valid') - d[window // 2:-(window // 2)]).max())


def _read(p: np.ndarray, path: wires.Path) -> np.ndarray:
    ok, d = wires._wire_distance(p, path, 2.0)
    assert ok.all(), 'a place beside the wire is read by no stretch of it'
    return d.astype(float)


def _swell(at: np.ndarray, slim: float, ball: float) -> np.ndarray:
    """The width along a stroke: slim, then out to a ball between at = 0 and 1, without a corner."""
    return slim + (ball - slim) * (1 - np.cos(np.pi * np.clip(at, 0, 1))) / 2


def test_a_tapering_end_has_no_stairs():
    x = np.arange(0, 3 + 1e-9, wires.SAMPLE_MM)
    for what, width in (('thinning', np.linspace(.72, .50, len(x))), ('into its ball', _swell((x - 1.2) / .5, .5, .9))):
        path = _path(np.stack([x, 0 * x, 0 * x], 1), width)
        along = np.arange(.5, 2.5, .001)
        rough = _roughness(_read(np.stack([along, OFF + 0 * along, 0 * along], 1), path))
        print(f'   {what}: {1000 * rough:.2f} um')
        assert rough < ROUGH_MM, (what, rough)


def test_no_stretch_ends_where_the_wire_swells():
    """A curl that ends in a ball, its 90 degrees of turn full in the middle of the swelling."""
    path = _curl(lambda a: _swell((a - 80) / 20, .5, .8), 130, 1.5)
    a = np.radians(np.arange(84, 97, .02))                      # beside the swelling, where the end stood out
    turn = np.degrees(np.arctan2(path.xyz[:, 0], path.xyz[:, 1]))
    half = np.interp(np.degrees(a), turn, path.half_width)
    rough = 0.0
    for r in (1.5 - half, 1.5 + half):
        rough = max(rough, _roughness(_read(np.stack([r * np.sin(a), r * np.cos(a), 0 * a], 1), path)))
    ends = [round(float(turn[first]), 1) for first, _ in path.arms[1:]]
    print(f'   stretches end at {ends} degrees: {1000 * rough:.2f} um')
    assert ends and rough < ROUGH_MM, (ends, rough)


def test_a_tight_curl_keeps_the_metal_of_both_its_stretches():
    """Inside a curl a place lies beside two stretches, and next to an end of one: the end's metal is still counted."""
    path = _curl(lambda a: .5 + .3 * a / 330, 330, .45)
    p = np.random.default_rng(3).uniform((-1, -1, -.3), (1, 1, .3), (20000, 3))
    d = _read(p, path)
    near = np.linalg.norm(p[:, None] - path.xyz[None], axis=2) - .97 * path.half_width     # balls strung on the wire
    assert (near.min(1) < 0).sum() > 1000 and d[near.min(1) < 0].max() < 0, 'metal lost inside the curl'


def test_no_place_is_lost_at_a_corner():
    """Straight from point to point: outside the corner neither stretch goes on, and the corner stays closed."""
    side = np.arange(0, 1 + 1e-9, wires.SAMPLE_MM)
    xyz = np.vstack([np.stack([side, 0 * side, 0 * side], 1), np.stack([1 - .2 * side[1:], side[1:], 0 * side[1:]], 1)])
    path = _path(xyz, np.linspace(.5, .3, len(xyz)))
    assert len(path.arms) > 1
    p = xyz[path.arms[1][0]] + np.random.default_rng(1).uniform(-.4, .4, (20000, 3))
    d = _read(p, path)
    near = np.sqrt(((p[:, None] - xyz[None, ::4]) ** 2).sum(2)).min(1)
    assert d[near < .10].max() < 0, 'a hollow in the corner'


def test_a_wire_of_one_width_is_read_as_before():
    path = _curl(lambda a: .6 + 0 * a)
    p = np.random.default_rng(2).uniform((-2.2, -2.2, -.5), (2.2, 2.2, .5), (20000, 3))
    want = np.full(len(p), np.inf, np.float32)
    for first, tree in path.arms:                               # the reading of before, written out
        d, i = tree.query(p)
        i = i + first
        w, h = path.half_width[i], path.half_height[i]
        dh = np.abs(((p - path.xyz[i]) * path.up[i]).sum(1))
        d = np.sqrt(np.maximum(d * d - dh * dh, 0))
        g = ((d / w) ** path.shape + (dh / h) ** path.shape) ** (1 / path.shape)
        k1 = np.sqrt((d / w) ** 2 + (dh / h) ** 2) + 1e-6
        k2 = np.sqrt((d / w ** 2) ** 2 + (dh / h ** 2) ** 2) + 1e-6
        want = np.minimum(want, ((g - 1) * k1 / k2).astype(np.float32))
    ok, got = wires._wire_distance(p, path, np.inf)
    assert ok.all() and np.array_equal(got, want), float(np.abs(got - want).max())


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
