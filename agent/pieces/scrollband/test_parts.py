"""scrollband's parts() for the live bench: together they are the piece build() makes, and one change rebuilds one part.

    python agent/pieces/scrollband/test_parts.py
"""
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'engine'))
import export  # noqa: E402
import seats  # noqa: E402
from bench import live, look  # noqa: E402
from cad import quality  # noqa: E402


def module():
    return live._load(HERE / 'build.py')


def keys(m) -> dict:
    return {p.name: live.digest(p.make, p.args, p.material, p.smooth, root=HERE) for p in m.parts(None)}


def test_the_parts_together_are_the_piece():
    m = module()
    made = {p.name: p.make(*p.args) for p in m.parts(None)}
    assert list(made) == ['band', 'rails', 'wing', 'fleur', 'stations', 'stones']
    whole, stones = m.castings()
    assert made['stones'] == stones
    cam = m.camera_of(None)
    one = look.silhouette(cam, whole)
    together = np.any([look.silhouette(cam, live.repair_mesh(made[n])) for n in list(made)[:-1]], axis=0)
    assert (one & together).sum() / (one | together).sum() > 0.99


def test_a_change_of_the_wing_rebuilds_the_wing_alone():
    m = module()
    before = keys(m)
    stem = m.carving.WING['stem']
    m.carving.WING = m.carving.WING | {'stem': replace(stem, line=tuple((s, v, w * 1.1) for s, v, w in stem.line))}
    after = keys(m)
    assert [n for n in before if before[n] != after[n]] == ['wing']


def test_the_band_is_the_ordered_size_with_a_comfort_fit():
    m = module()
    whole, _ = m.castings()
    centre = m.turn()[:3, :3] @ [0, 1, 0]                                   # the finger's axis
    on = trimesh.sample.sample_surface(whole, 400_000, seed=0)[0]          # the band's facets have no corner mid-width
    v = on @ centre
    r = np.linalg.norm(on - np.outer(v, centre), axis=1)
    half = np.ptp(v) / 2
    middle, edge = r[np.abs(v) < 0.1 * half].min(), r[(np.abs(v) > 0.85 * half) & (np.abs(v) < 0.95 * half)].min()
    assert abs(2 * middle - m.ORDERED) < 0.05, 2 * middle
    assert 0.3 < edge - middle < 0.55, edge - middle                        # the finger face is domed, not flat
    assert whole.volume < 640, whole.volume                                 # mm3: under 10 g of 18k


def test_the_lighter_one_takes_gold_from_the_finger_side_alone_and_keeps_the_floor_and_the_size():
    m = module()
    whole, light = m.castings()[0], m.castings(light=True)[0]
    assert whole.volume - light.volume > 19, (whole.volume, light.volume)          # 0.3 g: half a gram showed in the photo's view
    outside = [x.vertices[np.linalg.norm((x.vertices @ m.turn()[:3, :3])[:, [0, 2]], axis=1) > m.R - 0.01] for x in (whole, light)]
    assert abs(len(outside[0]) - len(outside[1])) < 0.02 * len(outside[0])         # nothing of it is on the side that is seen
    taken = np.asarray((m.finger_face(True) - m.finger_face()).to_mesh().vert_properties)[:, :3]
    r, v = np.hypot(taken[:, 0], taken[:, 2]), abs(taken[:, 1])
    rail = v > m.RAIL_FROM
    assert m.R - r[~rail].max() > 0.82, m.R - r[~rail].max()                       # the engine's floor for a shank is 0.80
    u = np.linspace(m.RAIL_FROM, m.WIDTH / 2, 400)
    spared = np.interp(u, *zip(*m.SPARED))
    assert (m.R + m.RAIL_UP - m.ORDERED / 2 - m.COMFORT * (2 * u / m.WIDTH) ** m.DOME - spared)[spared > 0].min() > 1.0
    deep = ~rail & (r > m.ORDERED / 2 + m.COMFORT * (2 * v / m.WIDTH) ** m.DOME + 0.005)
    assert deep.sum() > 1000
    for k in range(m.REPEATS):                                                     # the pads under the stones stand as they were
        a = np.arctan2(taken[:, 0], taken[:, 2]) * m.R - (k + .5) * m.PITCH
        a = (a + np.pi * m.R) % (2 * np.pi * m.R) - np.pi * m.R
        assert np.hypot(a, v)[deep].min() > m.DISH_S[0] - 0.1


def test_the_photo_does_not_see_that_the_lighter_one_lost_gold():
    from bench import checklist, shown_loss
    from bench.piece import Piece
    m = module()
    order = checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=m.ORDERED, design='scrollband')
    whole, light = (Piece(*m.castings(x), order, m.camera_of(None), []) for x in (False, True))
    assert not (seen := shown_loss.find(whole, light)), shown_loss.words(seen)


def test_the_setter_adds_no_gold_and_every_stone_is_held():
    m = module()
    cast, gems = m.castings()
    shut = m.pressed(cast, gems)
    assert abs(shut.volume - cast.volume) < 0.05, shut.volume - cast.volume
    assert len(seats.trimesh_to_manifold(shut).decompose()) == 1, 'crumbs beside the set ring'
    rows = quality.stone_checks(seats.trimesh_to_manifold(shut), gems)['rows']
    assert len(rows) == m.REPEATS and all(r['retained'] and r['hold_gap_deg'] < 90 for r in rows), rows
    rows = quality.stone_checks(seats.trimesh_to_manifold(cast), gems)['rows']
    assert not any(r['retained'] for r in rows), 'a stone cannot go in'


def test_both_versions_are_as_fine_as_the_quality_gate_asks():
    for light in (False, True):
        metal, gems = module().castings(light)
        seen = quality.detail_check(metal, stones=gems)
        assert seen['pass'], (light, seen['failing'])


def test_no_two_sheets_meet_along_a_bare_edge():
    whole, _ = module().castings()
    assert whole.is_watertight
    bare = export.pinch_edges(whole)
    assert np.linalg.norm(np.diff(bare, axis=1), axis=2).sum() < 0.05, bare      # mm: specks of the weld, no edge


def test_the_stones_sit_where_the_photo_shows_them():
    """The girdle's outline of the station in front, in photo pixels, read off the photo by hand."""
    m = module()
    cam = m.camera_of(None)
    girdles = [np.array(s.position) + m.STONE / 2 * (np.cos(a) * np.array(s.x_axis) + np.sin(a) * np.cross(s.direction, s.x_axis))
               for s in m.stones(m.stations()) for a in np.linspace(0, 2 * np.pi, 180, endpoint=False)]
    seen = np.asarray(cam.project(np.array(girdles))[0]).reshape(3, 180, 2)
    rim = ((105.2, 362.5), (105.2, 370.0), (105.8, 380.0), (107.9, 388.3), (112.5, 396.7), (117.9, 402.9),
           (121.7, 354.6), (125.8, 357.1), (129.2, 360.8), (132.9, 366.2), (135.4, 371.7))      # read at 12 times its size
    for spot in rim:
        assert np.linalg.norm(seen - spot, axis=2).min() < 1.5, spot


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
