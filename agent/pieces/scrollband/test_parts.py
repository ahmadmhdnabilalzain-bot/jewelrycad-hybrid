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
    assert whole.volume - light.volume > 5, (whole.volume, light.volume)           # one soft hollow: what the judge asks for saves less
    outside = [x.vertices[np.linalg.norm((x.vertices @ m.turn()[:3, :3])[:, [0, 2]], axis=1) > m.R - 0.01] for x in (whole, light)]
    assert abs(len(outside[0]) - len(outside[1])) < 0.02 * len(outside[0])         # nothing of it is on the side that is seen
    v = np.linspace(-m.WIDTH / 2, m.WIDTH / 2, 401)
    deep, rail = m.hollow(np.radians(np.arange(360)), v), abs(v) > m.RAIL_FROM
    assert deep[:, rail].max() == 0                                                # the rails keep all their gold
    left = m.FIELD_T - m.COMFORT * abs(2 * v / m.WIDTH) ** m.DOME - deep
    assert left[:, ~rail].min() > 0.82, left[:, ~rail].min()                       # the engine's floor for a shank is 0.80


def test_the_hollow_is_one_and_soft():
    m = module()
    assert len([x for x in (m.finger_face(True) - m.finger_face()).decompose() if x.volume() > 1e-3]) == 1
    deg, v = np.linspace(-60, 60, 241), np.linspace(-m.RAIL_FROM, m.RAIL_FROM, 121)
    deep = m.hollow(np.radians(deg), v)
    along, across = np.gradient(deep, np.radians(.5) * m.R, v[1] - v[0])
    assert np.degrees(np.arctan(np.hypot(along, across).max())) < 12              # a slope, no step
    for line in (*deep, *deep.T):                                                  # it goes down once and comes up once: no island
        turns = np.sign(np.diff(line))[abs(np.diff(line)) > 1e-9]
        assert (np.diff(turns) != 0).sum() <= 1
    assert deep[[0, -1]].max() == deep[:, [0, -1]].max() == 0                      # the metal behind each stone stands as it was


def slits(solid, radius: float, wide: float, high: float, px=.01) -> np.ndarray:
    """How deep a 0.15 disc is kept out of the metal on a field of this radius, per pixel, from level cuts of it unrolled."""
    from PIL import Image, ImageChops, ImageDraw
    from scipy import ndimage
    flat = solid.trim_by_plane((0, 0, 1), .2).warp_batch(
        lambda p: np.stack([np.arctan2(p[:, 0], p[:, 2]) * radius, p[:, 1], np.hypot(p[:, 0], p[:, 2]) - radius], 1))
    y, x = np.mgrid[-7:8, -7:8]
    size, deep = (round(2 * wide / px), round(2 * high / px)), 0
    for z in np.arange(.03, .42, .02):
        cut = Image.new('1', size)
        for loop in flat.slice(z).to_polygons():
            one = Image.new('1', size)
            ImageDraw.Draw(one).polygon([tuple(q) for q in (np.asarray(loop) + [wide, high]) / px], fill=1)
            cut = ImageChops.logical_xor(cut, one)
        metal = np.asarray(cut)
        deep = deep + (ndimage.binary_closing(metal, x * x + y * y <= 7.5 ** 2) & ~metal) * .02
    return deep


def test_no_slit_is_left_that_a_printer_or_a_polisher_cannot_reach():
    from scipy import ndimage
    m = module()
    deep = slits(m.rail_band() + m.wings(m.carving.WING) + m.fleurs(m.carving.FLEUR), m.R, 11.4, 3.0)
    marks, n = ndimage.label(deep > .17)
    area = ndimage.sum(deep > .17, marks, range(1, n + 1)) * 1e-4
    assert area.max(initial=0) < .004, sorted(area)[-5:]                           # mm2: specks where two outlines part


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


def test_each_peg_is_one_body_turned_and_lies_over_its_stone():
    """Cast leaning out, set upright: the same gold, never in the stone, and 0.14 mm of it over the edge where it lies on the crown."""
    import manifold3d as m3d
    m = module()
    for st, shut, gem in zip(m.stations(), m.stations(True), m.stones(m.stations())):
        stone, middle, up = seats.trimesh_to_manifold(export.gem_mesh(gem)), np.array(gem.position), np.array(gem.direction)
        side = np.cross([0, 1., 0], up)
        way = m3d.Manifold.cylinder(3, m.STONE / 2, m.STONE / 2, 128).transform(np.c_[side, [0, 1., 0], up, middle])
        for cast, peg in zip(st.retainers, shut.retainers):
            cast, peg = m._placed(cast), m._placed(peg)
            assert (cast ^ way).volume() < 1e-4, 'the stone cannot come in'
            assert abs(cast.volume() - peg.volume()) < .002 and (peg ^ stone).volume() < .001
            over = np.asarray((peg ^ way).to_mesh().vert_properties)[:, :3] - middle
            high = over @ up
            on = (high > .03) & (high < m.STONE / 2 * np.tan(np.radians(seats.GEM['crown_deg'])) * .2 + .033)     # where it meets the crown
            assert m.STONE / 2 - np.linalg.norm(over[on] - high[on, None] * up, axis=1).min() > m.LAP
        tip = export.gem_mesh(gem).vertices
        assert np.hypot(tip[:, 0], tip[:, 2]).min() > m.ORDERED / 2 + .1              # the stone's tip stays inside the band


def test_the_ground_between_the_ornaments_is_clean():
    """No low web, pad or stud on the channel's floor, and no hair slit in a wall: read on the casting itself."""
    import rays
    from scipy import ndimage
    m = module()
    for light in (False, True):
        metal, _ = m.castings(light)
        a, v = np.meshgrid(np.arange(0, 2 * np.pi, .02 / m.R), np.arange(.03 - m.RAIL_FROM, m.RAIL_FROM - .03, .02), indexing='ij')
        down = -np.stack([np.sin(a), 0 * a, np.cos(a)], -1).reshape(-1, 3)
        far, _ = rays.first_hit(metal, -down * (m.R + 3) + np.c_[0 * a.ravel(), v.ravel(), 0 * a.ravel()], down)
        high = (3 - far).reshape(a.shape)
        low = ndimage.binary_opening((high > .02) & (high < .15), np.ones((3, 3)))       # 0.06 mm wide and more: no mere wall
        assert low.sum() * 4e-4 < .02, (light, low.sum() * 4e-4)
        np.random.seed(1)
        at, face = trimesh.sample.sample_surface(metal, 600000)
        out, up = metal.face_normals[face], np.hypot(at[:, 0], at[:, 2]) - m.R
        on = (up > .01) & (up < .15)                                                  # low on a wall: no crease between two ridges
        far, _ = rays.first_hit(metal, at[on] + out[on] * 2e-4, out[on])
        assert (far < .05).sum() < 25, (light, at[on][far < .05][:9].round(2))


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
