"""The carved field round small stones: a disc of seven (18k and 21k), a curved S-row of six on a finger, straight rows of
1.2 and 1.6 mm.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_scallop.py
"""
from __future__ import annotations

import functools
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import export
import rays
import seats

from bench import solids, stone_plan, trace, wires
from bench.part_library import scallop

BITE = 0.08         # a bead reaches this far over a girdle
BODY = 1.25         # mm of metal under the seats


def seam_beads(stones, size: float) -> list:
    """Two beads at each seam of a row and one at each end."""
    at, reach = stones[:, :2], stones[:, 2] / 2 + size / 2 - BITE
    out = []
    for i in range(len(at) - 1):
        way = at[i + 1] - at[i]
        gap = np.linalg.norm(way)
        way = way / gap
        x = (gap ** 2 + reach[i] ** 2 - reach[i + 1] ** 2) / (2 * gap)
        y = np.sqrt(reach[i] ** 2 - x ** 2)
        out += [at[i] + x * way + k * y * np.array([-way[1], way[0]]) for k in (-1, 1)]
    for a, b, r in ((at[0], at[1], reach[0]), (at[-1], at[-2], reach[-1])):
        out.append(a + r * (a - b) / np.linalg.norm(a - b))
    return [(*p, size) for p in out]


def row(line, sizes, gap: float = 0.05) -> np.ndarray:
    """Stones of these sizes one after another along a line, `gap` between their girdles, the row on the line's middle."""
    path, sizes = shapely.LineString(line), np.asarray(sizes, float)
    s = np.concatenate([[0], np.cumsum((sizes[1:] + sizes[:-1]) / 2 + 1.03 * gap)])
    return np.array([(*path.interpolate(k).coords[0], d) for k, d in zip(s + (path.length - s[-1]) / 2, sizes)])


def disc():
    a = 0.3 + np.arange(6) * np.pi / 3
    stones = np.vstack([[0, 0, 1.15], np.stack([1.235 * np.cos(a), 1.235 * np.sin(a), np.full(6, 1.15)], 1)])
    b = a + np.pi / 6
    beads = [(r * np.cos(q), r * np.sin(q), d) for r, d in ((0.72, 0.40), (1.47, 0.50)) for q in b]
    q = np.linspace(0, 2 * np.pi, 240, endpoint=False)
    return trace.Flat(0.0), stones, beads, 2.05 * np.stack([np.cos(q), np.sin(q)], 1), 'lip'


def ribbon(line, sizes, chart, half: float, gap: float = 0.05):
    stones = row(line, sizes, gap)
    edge = shapely.LineString(line).buffer(half, 32)
    return chart, stones, seam_beads(stones, 0.45), np.array(edge.exterior.coords)[:-1], 'free'


def s_row():
    x = np.linspace(-3.5, 3.5, 80)
    return ribbon(np.stack([x, 0.45 * np.sin(np.pi * x / 3.5)], 1), [1.0, 1.2, 1.3, 1.2, 1.1, 0.9], trace.Finger(9.9), 1.05)


def straight():
    return ribbon(np.array([(-3.6, 0.0), (3.6, 0.0)]), [1.2] * 6, trace.Flat(0.0), 1.0)


def disc_21k():
    """The same disc in soft 21k: its inner beads are 0.50 mm too, and stand further out."""
    chart, stones, beads, border, edge = disc()
    b = 0.3 + np.arange(6) * np.pi / 3 + np.pi / 6
    return chart, stones, [(0.75 * np.cos(q), 0.75 * np.sin(q), 0.50) for q in b] + beads[6:], border, edge


def straight_large():
    return ribbon(np.array([(-4.0, 0.0), (4.0, 0.0)]), [1.6] * 5, trace.Flat(0.0), 1.2, gap=0.1)


CASES = {'disc': disc, 'disc_21k': disc_21k, 's_row': s_row, 'straight': straight, 'straight_large': straight_large}
KARAT = {'disc_21k': 21}


@functools.lru_cache(None)
def built(name: str):
    """(metal, stones, field) of a case: a plate with the field's outline, carved, seats cut, beads up."""
    chart, stones, beads, border, edge = CASES[name]()
    field = scallop.carve(chart, stones, beads, border, karat=KARAT.get(name, 18), under=-BODY, edge=edge)
    frames = [seats.frame_at(chart.place(s, v), chart.normal(s, v)) for s, v, _ in stones]
    sets = [seats.seat_only(float(d), f, BODY + 0.3, cone_half_angle_deg=47.0) for (_, _, d), f in zip(stones, frames)]
    sets[0].retainers += [seats.place(seats.cq_to_manifold(seats.bead_pin(d, 0.42), *seats.bead_tess(d)),
                                      seats.frame_at(chart.place(s, v), chart.normal(s, v))) for s, v, d in beads]
    man = field.add
    if edge == 'lip':                       # a wall round the disc, as a cup has
        ring = shapely.Polygon(border).buffer(0.3, 64)
        wall = m3d.CrossSection([np.array(ring.exterior.coords)[:-1]], m3d.FillRule.NonZero).extrude(BODY + 0.3).translate((0, 0, -BODY))
        man = wall - field.cut + field.add
    man = solids.only_body(seats.apply_settings(man, sets, max_faces=None) + field.bed, name)
    gems = [export.Stone('round', (float(d),), tuple(f[:3, 3] + f[:3, 2] * (seats.girdle_height(float(d)) + 0.01 * d)),
                         tuple(f[:3, 2]), 'pave', tuple(f[:3, 0])) for (_, _, d), f in zip(stones, frames)]
    return wires.one_body(seats.manifold_to_trimesh(man)), gems, field


def heights(chart, metal, points) -> np.ndarray:
    """The metal's height over the chart at (s, v) places, from above."""
    points = np.asarray(points, float)
    up = np.array([chart.normal(s, v) for s, v in points])
    start = np.array([chart.place(s, v, 2.0) for s, v in points])
    far, _ = rays.first_hit(metal, start, -up)
    return 2.0 - far


def test_each_field_is_one_castable_body():
    for name in CASES:
        metal, _, _ = built(name)
        assert metal.is_watertight and len(metal.split()) == 1, name
        rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=KARAT.get(name, 18), scale=1.0)
        bad = {k: v for k, v in rep['checks'].items() if v['verdict'] == 'fail'}
        assert not bad, (name, bad)


def test_a_setter_can_put_every_stone_in():
    for name in CASES:
        metal, gems, _ = built(name)
        got = stone_plan.plan(metal, stone_plan.marked(gems, 'cz', False), 'cz', KARAT.get(name, 18), 'yellow', False)
        assert not got['problems'], (name, got['problems'][:2])


def test_the_floor_is_sunk_the_rims_stand_and_every_bead_has_its_arm():
    for name in CASES:
        chart, stones, beads, border, _ = CASES[name]()
        metal, _, field = built(name)
        area = shapely.Polygon(border)
        for i, to, length, width in field.arms:                 # half way down the arm it stands well over the floor
            a = np.array(beads[i][:2])
            if to != 'border':
                continue
            near = np.array(area.exterior.interpolate(area.exterior.project(shapely.Point(a))).coords[0])
            assert width >= seats.bead_floor(1.0, KARAT.get(name, 18)) and length < 1.2, (name, i, width, length)
            mid = heights(chart, metal, [a + (near - a) * 0.6])[0]
            assert mid > field.floor + 0.12, (name, i, 'no arm', mid, field.floor)
        rim = []                                                # beside every stone, away from beads, over the girdle's height
        for s, v, d in stones:
            q = np.linspace(0, 2 * np.pi, 72, endpoint=False)
            p = np.stack([s + (d / 2 + 0.03) * np.cos(q), v + (d / 2 + 0.03) * np.sin(q)], 1)
            keep = [min(np.hypot(*(x - np.array(b[:2]))) - b[2] / 2 for b in beads) > 0.2
                    and min(np.hypot(*(x - o[:2])) - o[2] / 2 for o in stones) > 0.02 for x in p]
            if any(keep):
                rim.append((heights(chart, metal, p[keep]) - seats.girdle_height(float(d))).min())
        assert min(rim) > -0.02, (name, 'a rim lies under its girdle', rim)


def test_a_web_between_two_stones_lies_where_carve_says():
    for name in CASES:
        chart, stones, _, _, _ = CASES[name]()
        metal, _, _ = built(name)
        stones = np.asarray(stones, float)
        least = min(seats.girdle_height(float(d)) for d in stones[:, 2])
        seen = 0
        for i, j in ((i, j) for i in range(len(stones)) for j in range(i)):
            way = stones[j, :2] - stones[i, :2]
            gap = np.hypot(*way) - (stones[i, 2] + stones[j, 2]) / 2
            if gap > scallop.WEB:
                continue
            middle = stones[i, :2] + way / np.hypot(*way) * (stones[i, 2] + gap) / 2
            under = least - heights(chart, metal, [middle])[0]
            assert abs(under - (scallop.WEB - gap) / 2) < 0.006, (name, i, j, gap, under)
            seen += 1
        assert seen, name


def test_the_beads_keep_a_core_when_the_seats_are_cut():
    for name in CASES:
        _, _, field = built(name)
        assert min(share for share, _ in field.cores) > 0.5 and min(wide for _, wide in field.cores) >= 0.24, (name, field.cores)
    whole, half = scallop.cores([(0.0, 0.0, 1.0)], [(0.8, 0.0, 0.4), (0.5, 0.0, 0.4)])
    assert abs(whole[0] - 1) < 1e-6 and abs(whole[1] - 0.4) < 0.005             # it stands clear of the stone
    assert 0.5 < half[0] < 0.6 and 0.18 < half[1] < 0.23, half                  # cut to its middle


def test_a_free_edge_runs_smooth_past_the_arms():
    chart, _, _, border, _ = straight()
    metal, _, field = built('straight')
    x = np.linspace(-3.0, 3.0, 61)
    for side in (-0.95, 0.95):
        h = heights(chart, metal, np.stack([x, np.full_like(x, side)], 1))
        assert np.ptp(h) < 0.02, (side, h.round(3))


def test_a_slope_makes_one_smooth_field_with_a_ditch():
    chart, stones, beads, border, edge = disc()
    far = float(np.hypot(*np.asarray(border)[0]))
    top, low = 0.25, seats.girdle_height(1.0) - scallop.SUNK

    def slope(p):
        u = np.clip((np.hypot(p[:, 0], p[:, 1]) - (far - 0.36)) / 0.36, 0, 1)
        return low + (top - low) * u * u * (3 - 2 * u)
    field = scallop.carve(chart, stones, beads, border, karat=18, under=-BODY, edge=edge, lip=top, slope=slope)
    metal = seats.manifold_to_trimesh(solids.only_body(field.add, 'slope'))
    assert metal.is_watertight
    reach = max(np.hypot(s, v) + d / 2 for s, v, d in stones)
    q = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    for r in np.arange(reach + 0.04, far - 0.02, 0.05):            # once round, half a degree a step: no cut, no step, no tooth
        h = heights(chart, metal, r * np.stack([np.cos(q), np.sin(q)], 1))
        turn = np.abs(np.roll(h, 1) + np.roll(h, -1) - 2 * h)
        assert turn.max() < 0.004, (r, turn.max())
    edge_line = heights(chart, metal, (far - 0.01) * np.stack([np.cos(q), np.sin(q)], 1))
    assert np.ptp(edge_line) < 0.01 and abs(edge_line.mean() - top) < 0.01, 'the rim keeps its height all round'


def refused(words: str, case: str, **kw):
    chart, stones, beads, border, edge = CASES[case]()
    change = {'chart': chart, 'stones': stones, 'beads': beads, 'border': border, 'karat': 18, 'under': -BODY, 'edge': edge} | kw
    try:
        scallop.carve(**change)
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted: {words}')


def test_planted_faults_are_refused():
    refused('a slope belongs', 'straight', slope=lambda p: p[:, 0] * 0)
    refused('under the sunk floor', 'disc', under=-0.45)                    # the floor would be a skin
    refused('an arm of 0.2 mm', 's_row', arm=0.2)
    refused('an arm of 0.45 mm', 's_row', karat=21)                        # 21k wants 0.50
    chart, stones, beads, border, _ = s_row()
    refused('reach over the border', 's_row', stones=stones + [0, 0.6, 0])
    refused('stones of', 's_row', stones=stones * [1, 1, 0.5])
    refused('stands free', 'disc', beads=[(0.0, 0.0, 0.4)])                 # a bead with no way out between the stones
    refused("edge 'round'", 'disc', edge='round')


if __name__ == '__main__':
    for key, test in list(globals().items()):
        if key.startswith('test_'):
            test()
            print('ok', key, flush=True)
