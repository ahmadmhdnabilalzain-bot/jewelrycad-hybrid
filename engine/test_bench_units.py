"""bench/units.py: rows of small shapes rebuilt on a dome and on a tapering band.  python engine/test_bench_units.py"""
import sys
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench import clay as C
from bench import crevices, units
from bench.checklist import Order
from bench.wires import RingBand

STEP = 0.06
LIMIT = 0.13                 # mm, no slit narrower (bench.crevices)
BAND = RingBand(16.0, width=6.0, thickness=2.0, back_width=4.0, back_thickness=1.6)
DOME_R = 7.0


def _lumps(p: np.ndarray) -> np.ndarray:
    """Melted relief of a rough form, mm."""
    return (0.18 * np.sin(5 * p[..., 0]) * np.sin(5 * p[..., 1]) * np.sin(5 * p[..., 2] + 1)).astype(np.float32)


def _clay(distance, lo, hi) -> C.Clay:
    axes = [np.arange(a, b + STEP, STEP) + 0.000271 for a, b in zip(lo, hi)]
    p = np.stack(np.meshgrid(*axes, indexing='ij'), -1)
    return C.Clay(distance(p).astype(np.float32), p[0, 0, 0], STEP)


def _dome_distance(p: np.ndarray) -> np.ndarray:
    """The cap of a ball over a flat back at z = 2, melted bumps on it."""
    ball = np.linalg.norm(p, axis=-1) - DOME_R
    return np.maximum(ball + _lumps(p), 3.0 - p[..., 2])


@lru_cache
def dome():
    clay = _clay(_dome_distance, (-6.8, -6.8, 2.4), (6.8, 6.8, 7.8))
    part = C.Box((-5.0, -5.0, 4.0), (5.0, 5.0, 7.3))
    base = units.skin(clay, part, radius=0.5, sink=0.2)

    def on_dome(x, y):
        return (x, y, np.sqrt(DOME_R ** 2 - x * x - y * y))
    rows = [units.row(base, [on_dome(-3.6, y), on_dome(0, y), on_dome(3.6, y)], 1.9, 0.9, aspect=0.6, fade=1)
            for y in (-1.5, 0.0, 1.5)]
    return clay, base, rows


@lru_cache
def band():
    """A row down one shoulder of a tapering band, and its mirror image down the other."""
    clay = _clay(lambda p: BAND.distance(p) + _lumps(p), (-11.0, -4.0, -11.0), (11.0, 4.0, 11.5))
    part = C.Box((-10.5, -3.5, -2.0), (10.5, 3.5, 11.0))
    base = units.skin(clay, part, radius=0.5, sink=0.2)

    def on_band(turn, y):
        r = 8 + 2.2
        return (r * np.sin(np.radians(turn)), y, r * np.cos(np.radians(turn)))
    half = [units.row(base, [on_band(t, y) for t in range(9, 100, 10)], 2.0, 1.0, aspect=0.6, fade=2) for y in (-0.95, 0.95)]
    both = units.mirrored(base, half[0] + half[1], _Across())
    return clay, base, half, both


class _Across:
    normal, offset = (1.0, 0.0, 0.0), 0.0


@lru_cache
def built(name: str):
    if name == 'dome':
        clay, base, rows = dome()
        all_, bore = sum(rows, []), None
    else:
        clay, base, _, all_ = band()
        bore = BAND.bore_mm
    t = time.time()
    cells = units.cells(base, all_, sides=4)
    new, report = units.build(clay, base, cells)
    metal, made = C.finish(new, bore)
    print(f'   {name}: {report}, {made}, {time.time() - t:.0f} s')
    return metal, cells


def test_the_finished_piece_is_one_closed_solid() -> None:
    for name in ('dome', 'band'):
        metal, cells = built(name)
        assert metal.is_watertight and len(metal.split(only_watertight=False)) == 1, name
        assert len(cells) >= 8 and all(len(c.corners) <= 4 for c in cells)


def _inner_points(tip, a, b, clear: float = 0.2) -> np.ndarray:
    """Places of the triangle tip-a-b that lie `clear` mm or more (past every rounding) from all 3 of its edges."""
    u, v = np.meshgrid(np.linspace(0, 1, 9), np.linspace(0, 1, 9))
    keep = u + v <= 1
    p = tip + u[keep][:, None] * (a - tip) + v[keep][:, None] * (b - tip)
    for q, r in ((tip, a), (tip, b), (a, b)):
        p = p[np.linalg.norm(np.cross(p - q, r - q), axis=1) / np.linalg.norm(r - q) >= clear]
    return p


def test_every_face_of_every_pyramid_is_flat_on_the_finished_metal() -> None:
    for name in ('dome', 'band'):
        metal, cells = built(name)
        points = []
        for c in cells:
            if c.unit.height >= 0.4:                           # the faded end: rounding, hardly a face left
                _, tip = units.facets(c)
                points += [_inner_points(tip, a, b) for a, b in zip(c.corners, np.roll(c.corners, -1, 0))]
        points = np.vstack(points)
        _, off, _ = trimesh.proximity.closest_point(metal, points)
        on = off < 0.008
        assert len(points) > 100 and on.mean() > 0.95, (name, len(points), on.mean(), np.percentile(off, [50, 90, 99]))


def _height_on_metal(metal, c) -> float:
    """From the foot up to the highest metal on the unit's axis."""
    u = c.unit
    hits, _, _ = metal.ray.intersects_location([u.foot + 4 * u.up], [-u.up])
    return max((h - u.foot) @ u.up for h in hits)


def test_the_units_shrink_in_order_along_every_row() -> None:
    for name, rows in (('dome', dome()[2]), ('band', band()[2])):
        metal, cells = built(name)
        for row in rows:
            mine = [min(cells, key=lambda c: np.linalg.norm(c.unit.foot - u.foot)) for u in row if u.height >= units.MIN_HEIGHT_MM]
            got = [_height_on_metal(metal, c) for c in mine]
            assert all(a > b for a, b in zip(got, got[1:])), (name, np.round(got, 2))
            assert got[0] > 2 * got[-1]
            for c, h in zip(mine, got):
                assert abs(h - c.unit.height) < 0.15, (name, c.unit.height, h)


def test_a_mirrored_row_is_the_same_on_both_halves() -> None:
    _, _, half, both = band()
    assert len(both) == 2 * len(half[0] + half[1])
    feet = np.array([u.foot for u in both])
    for f in feet:
        assert np.linalg.norm(feet - f * (-1, 1, 1), axis=1).min() < 0.05


def test_no_slit_narrower_than_the_limit_and_the_wall_is_kept() -> None:
    for name, order in (('dome', Order(kind='pendant')), ('band', Order(kind='ring', inner_diameter_mm=BAND.bore_mm))):
        metal, _ = built(name)
        _, report = crevices.close(metal, [], order, LIMIT)
        assert report == {'closed': [], 'left': []}, (name, report)


def test_a_tip_clicked_on_the_photo_is_built_under_its_pixel() -> None:
    _, base, rows = dome()
    cam = C.look_from(C.Sketch(base.mesh()), (0.3, -0.4, 1))
    row = rows[1][:3]
    px = cam.project(np.array([u.tip for u in row]))[0]
    got = units.from_photo(base, cam, px, height=[u.height for u in row], size=[u.size for u in row])
    off = np.linalg.norm(cam.project(np.array([u.tip for u in got]))[0] - px, axis=1) / cam.px_per_mm
    assert off.max() < 0.08, off


def test_clicked_valley_points_are_the_cells_corners() -> None:
    _, base, rows = dome()
    u = rows[1][0]
    x, y = u.along, np.cross(u.up, u.along)
    clicks = [u.foot + 0.9 * (i * x + j * y) for i, j in ((1, 0), (0, 1), (-1, 0), (0, -1))]
    cell, = units.cells(base, [u], valleys_mm=clicks)
    assert len(cell.corners) == 4
    for c in clicks:
        assert np.linalg.norm(cell.corners - c, axis=1).min() < 0.15, c


INSET = units.CAST_GAP_MM / 2 + 0.02       # what `build` keeps a dome or leaf off its cell's edge


@lru_cache
def round_built(profile: str):
    """The dome's 3 rows as domes, or as leaves that point down their rows."""
    clay, base, rows = dome()
    cells = units.cells(base, sum(rows, []))
    new, report = units.build(clay, base, cells, profile=profile)
    metal, made = C.finish(new)
    print(f'   {profile}: {report}, {made}')
    return metal, cells


def _over(metal, c, x: float, y: float) -> float:
    """Height of the metal over the unit's foot level at x along and y across the unit."""
    u = c.unit
    start = u.foot + x * u.along + y * np.cross(u.up, u.along) + 4 * u.up
    hits, _, _ = metal.ray.intersects_location([start], [-u.up])
    return max((h - u.foot) @ u.up for h in hits)


def _sound_and_shrinking(profile: str) -> None:
    metal, cells = round_built(profile)
    assert metal.is_watertight and len(metal.split(only_watertight=False)) == 1
    _, report = crevices.close(metal, [], Order(kind='pendant'), LIMIT)
    assert report == {'closed': [], 'left': []}, report
    for row in dome()[2]:
        mine = [min(cells, key=lambda c: np.linalg.norm(c.unit.foot - u.foot)) for u in row if u.height >= units.MIN_HEIGHT_MM]
        got = [_over(metal, c, 0, 0) for c in mine]
        assert all(a > b for a, b in zip(got, got[1:])), np.round(got, 2)
        for c, h in zip(mine, got):
            assert abs(h - c.unit.height) < 0.05, (c.unit.height, h)


def test_domes_are_round_whole_apart_and_shrink() -> None:
    _sound_and_shrinking('dome')
    metal, cells = round_built('dome')
    for c in cells:
        if c.unit.height < 0.4:
            continue
        a, b = units.dome_axes(c, INSET)
        for x, y in ((a / 2, 0), (-a / 2, 0), (0, b / 2), (0, -b / 2)):
            want = c.unit.height * np.sqrt(0.75)
            assert abs(_over(metal, c, x, y) - want) < 0.05, (c.unit.tip.round(2), x, y, _over(metal, c, x, y), want)


def test_leaves_are_pointed_blades_with_a_midrib() -> None:
    _sound_and_shrinking('leaf')
    metal, cells = round_built('leaf')
    for c in cells:
        if c.unit.height < 0.6:
            continue
        x0, x1, wide = units.leaf_axes(c, INSET)
        high = c.unit.height
        rib, flank, rim = (_over(metal, c, 0, k * wide) for k in (0, 0.45, 0.75))
        assert rib - flank > 0.12 * high and rim > 0.2 * high, (c.unit.tip.round(2), rib, flank, rim)
        near_point = x1 - 0.06 * (x1 - x0)
        assert _over(metal, c, near_point, 0.6 * wide) < 0.15 * high < _over(metal, c, near_point, 0)


def test_units_are_turned_the_way_asked() -> None:
    _, _, rows = dome()
    for u in units.pointing(rows[0], (0, 1, 0)):
        assert u.along @ (0, 1, 0) > 0.9 and abs(u.along @ u.up) < 1e-9


def test_errors_name_the_place() -> None:
    clay, base, rows = dome()
    twice = rows[1] + rows[1][:1]
    for call, word in ((lambda: units.cells(base, twice), 'clicked twice'),
                       (lambda: units.build(clay, base, units.cells(base, rows[1]), leave=9.0), 'thick at'),
                       (lambda: units.build(clay, base, units.cells(base, rows[1]), profile='cube'), 'profile'),
                       (lambda: units.build(clay, base, units.cells(base, rows[1]), profile='dome', hollow=0.05), 'hollow')):
        try:
            call()
        except ValueError as e:
            assert word in str(e), e
        else:
            raise AssertionError(word)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            t = time.time()
            test()
            print('ok', name, f'{time.time() - t:.0f} s')
