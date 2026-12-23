"""python bench/test_crevices.py (from engine/)"""
import dataclasses
import gc
import sys
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manifold3d as m3d
import numpy as np

import castability
import detail_metrics
import export
import seats
from bench import crevices, machines
from bench.checklist import Order

ORDER = Order(kind='pendant')
LIMIT = 0.13


def _plate_with_beads(gap: float) -> m3d.Manifold:
    """A plate with two upright round posts whose sides stand `gap` apart: the crevice of two neighbouring beads."""
    post = m3d.Manifold.cylinder(1.2, .6, .6, 96)
    x = .6 + gap / 2
    return m3d.Manifold.cube((6, 4, 1.5), True) + post.translate((x, 0, .7)) + post.translate((-x, 0, .7))


def test_a_crevice_between_two_posts_is_filled_and_nothing_else_moves():
    before = _plate_with_beads(.05)
    metal, report = crevices.close(seats.manifold_to_trimesh(before), [], ORDER, LIMIT)
    assert report['closed'] and not report['left'], report
    after = seats.trimesh_to_manifold(metal)
    assert metal.is_watertight and len(after.decompose()) == 1
    assert (before - after).volume() < 1e-4, 'the filler only adds'
    [added] = [body for body in (after - before).decompose() if body.volume() > 1e-6]     # the rest is rounding dust
    x0, y0, _, x1, y1, _ = added.bounding_box()
    assert max(-x0, x1) < .1 and max(-y0, y1) < .35, 'only between the posts'
    assert not machines.too_fine(metal, ORDER, LIMIT)


def _coarse_pairs(metal) -> int:
    """Neighbouring facets that turn by more than the detail gate's limit without being an edge."""
    turn = np.degrees(metal.face_adjacency_angles)
    return int(((turn > detail_metrics.PRINTER['turn_deg']) & (turn < detail_metrics.CREASE_DEG)).sum())


def test_the_filler_brings_few_coarse_facets():
    tops = [m3d.Manifold.sphere(.6, 96).translate((x, 0, 1.3)) for x in (-.625, .625)]          # beads: round on top
    before = seats.manifold_to_trimesh((_plate_with_beads(.05) + tops[0] + tops[1]).rotate((35, 20, 10)))
    metal, report = crevices.close(before, [], ORDER, LIMIT)
    assert report['closed'] and not report['left'], report
    assert _coarse_pairs(metal) - _coarse_pairs(before) < 1300, 'one slit, or its two ends, filled'


def test_a_wide_gap_is_left_alone():
    plate = seats.manifold_to_trimesh(_plate_with_beads(.4))
    metal, report = crevices.close(plate, [], ORDER, LIMIT)
    assert report == {'closed': [], 'left': []}
    assert metal is plate


def test_the_stone_and_its_way_in_stay_free():
    stone = export.Stone('round', (.8,), (0, .55, 1.3), (0, 0, 1), 'pave', (1, 0, 0))
    metal, _ = crevices.close(seats.manifold_to_trimesh(_plate_with_beads(.05) - crevices._room(stone)), [stone], ORDER, LIMIT)
    body = seats.trimesh_to_manifold(export.gem_mesh(stone))
    metal = seats.trimesh_to_manifold(metal)
    assert (metal ^ body).volume() < 1e-6
    assert (metal ^ body.translate((0, 0, .5))).volume() < 1e-6


def _seated_plate(across: int):
    """A plate with a square of round seats, 2,400 faces each: the size of a pave without the wait of building one."""
    seat = m3d.Manifold.sphere(.5, 96)
    places = 1.5 * (np.arange(across) - (across - 1) / 2)
    seats_cut = m3d.Manifold.batch_boolean([seat.translate((x, y, 1)) for x in places for y in places], m3d.OpType.Add)
    return seats.manifold_to_trimesh(m3d.Manifold.cube((1.5 * across + 1, 1.5 * across + 1, 2), True) - seats_cut)


def test_reading_a_large_piece_leaves_no_work_arrays_in_memory():
    """Bytes for each face, counted by Python and so the same on every machine. Before, 504 stayed after a reading and 719
    were held at once; three readings a search, on 2 M faces, ended a pave at 8 GB."""
    triangles = _seated_plate(8).triangles
    gc.collect()
    tracemalloc.start()
    try:
        castability.prepare(triangles, 1.0)
        left, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert left < 150 * len(triangles) and peak < 650 * len(triangles), (left / len(triangles), peak / len(triangles))


def test_a_search_costs_less_than_two_casting_checks():
    """The clock against the same machine's own `analyse`. Before, every search ran it three times: 2.8 to 3.2 times as
    long; now 1.2."""
    plate = _seated_plate(8)
    start = time.perf_counter()
    castability.analyse(plate.triangles, kind=ORDER.kind, scale=1.0)
    one = time.perf_counter() - start
    start = time.perf_counter()
    assert machines.too_fine(plate, ORDER, LIMIT) == []
    search = time.perf_counter() - start
    assert search < 2 * one, (search, one)


def test_a_search_finds_what_three_whole_checks_find():
    """`too_fine` samples the skin alone; the field of the whole casting check gives the same grooves, seed by seed."""
    metal = seats.manifold_to_trimesh(_plate_with_beads(.05))
    bodies = castability.solid_bodies(metal.triangles)
    for seed in range(machines.SEEDS):
        whole = castability.analyse(metal.triangles, kind=ORDER.kind, scale=1.0, seed=seed)[1]
        skin = castability.skin_samples(bodies, seed=seed)[0]
        assert all(np.array_equal(whole[k], skin[k]) for k in 'PNLSA'), seed
def test_plug_fills_a_slit_with_a_ball_and_keeps_the_stones_room():
    before = _plate_with_beads(.03)
    metal, left = crevices.plug(seats.manifold_to_trimesh(before), [], ORDER, .06)
    after = seats.trimesh_to_manifold(metal)
    assert not left and metal.is_watertight and (after - before).volume() > 0 and (before - after).volume() < 1e-4
    stone = export.Stone('round', (.8,), (0, .55, 1.3), (0, 0, 1), 'pave', (1, 0, 0))
    metal, _ = crevices.plug(seats.manifold_to_trimesh(before - crevices._room(stone)), [stone], ORDER, .06)
    assert (seats.trimesh_to_manifold(metal) ^ seats.trimesh_to_manifold(export.gem_mesh(stone))).volume() < 1e-6



def test_plug_keeps_every_casting_of_a_piece_in_two():
    before = _plate_with_beads(.03)
    two = m3d.Manifold.compose([before, before.translate((50, 0, 0))])
    metal, left = crevices.plug(seats.manifold_to_trimesh(two), [], dataclasses.replace(ORDER, bodies=2), .06)
    assert not left and len(seats.trimesh_to_manifold(metal).decompose()) == 2


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
