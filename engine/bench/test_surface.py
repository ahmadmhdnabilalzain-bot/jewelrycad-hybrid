"""uv run python -P test_surface.py   (in engine/bench, PYTHONPATH=engine)

Forms drawn here as formulas, so that every distance is known beforehand: a cupped petal, a cathedral shoulder.
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import castability

from bench import surface
from bench.camera import facing


def petal(u, v):
    """u 0..1 from stalk to tip, v -1..1 across: 12 mm long, cupped, curled at the end."""
    u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
    w = 3.0 * np.sin(np.pi * (.10 + .80 * u)) ** .8
    return np.stack([12 * u, v * w, 1.5 * v * v * np.sin(np.pi * (.1 + .8 * u)) + 2.0 * u * u], -1)


def net(form, us=(0, .33, .66, 1), vs=(-1, 0, 1), k=11, scale=1.0):
    """(along, across): the curves a builder would trace on that form, about k points each."""
    tu, tv = np.linspace(0, 1, k), np.linspace(-1, 1, k)
    along = [scale * form(np.union1d(tu, us), v) for v in vs]
    across = [scale * form(u, np.union1d(tv, vs)) for u in us]
    return along, across


def truth(form, scale=1.0):
    a, b = np.meshgrid(np.linspace(0, 1, 60), np.linspace(-1, 1, 40), indexing='ij')
    return scale * form(a, b).reshape(-1, 3)


def off(made, points):
    return trimesh.proximity.closest_point(made.face, points)[1]


def raises(make, *words):
    try:
        make()
    except surface.SurfaceError as error:
        for word in words:
            assert word in str(error), f'expected "{word}" in "{error}"'
        return str(error)
    raise AssertionError(f'nothing raised; expected {words}')


def closed_body(made):
    assert len(made.solid.decompose()) == 1 and made.solid.genus() == 0 and made.solid.volume() > 0
    back = made.mesh()
    assert back.is_watertight and back.is_winding_consistent


# --- a surface filling a closed outline ------------------------------------------------------------------------

def saddle(x, y):
    return 0.08 * (x * x - y * y)


def saddle_rim(r=5.0, n=24):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    x, y = r * np.cos(a), r * np.sin(a)
    return np.c_[x, y, saddle(x, y)]


def test_a_patch_fills_a_saddle_outline():
    made = surface.patch(saddle_rim(), inner=[(0, 0, 0)], wall=0.8)
    closed_body(made)
    assert off(made, saddle_rim()).max() < 0.01 and made.drift < 0.01, (off(made, saddle_rim()).max(), made.drift)
    r, a = np.meshgrid(np.linspace(0, 4.8, 30), np.linspace(0, 2 * np.pi, 60))
    x, y = r * np.cos(a), r * np.sin(a)
    inside = np.c_[x.ravel(), y.ravel(), saddle(x, y).ravel()]
    assert off(made, inside).max() < 0.05, off(made, inside).max()
    assert np.percentile(np.degrees(made.face.face_adjacency_angles), 95) < 4


def test_a_patch_keeps_the_corners_it_is_given():
    """A leaf: two sharp tips, five sides of nothing to do with four."""
    x = np.linspace(-6, 6, 9)
    half = 2.5 * (1 - (x / 6) ** 2)
    outline = np.r_[np.c_[x, -half, 0 * x], np.c_[x, half, 0 * x][::-1][1:-1]]
    made = surface.patch(outline, corners=(0, 8), inner=[(-3, 0, .5), (0, 0, .7), (3, 0, .5)], wall=0.6)
    closed_body(made)
    assert off(made, [(-6, 0, 0), (6, 0, 0), (0, 0, .7)]).max() < 0.01
    ys = made.face.vertices[:, 1]
    assert abs(ys.max() - 2.5) < 0.05 and abs(ys.min() + 2.5) < 0.05, (ys.min(), ys.max())
    flat = surface.patch([(0, 0, 0), (4, 0, 0), (6, 3, 0), (2, 6, 0), (-2, 3, 0)], corners=range(5), wall=0.8)
    assert abs(flat.face.area - 30.0) < 0.2, flat.face.area


def test_a_patch_is_proven_from_2_to_60_mm():
    for across in (2.0, 60.0):
        rim = saddle_rim(across / 2) * [1, 1, 0]
        made = surface.patch(rim, wall=0.5)
        closed_body(made)
        assert abs(made.face.area / (np.pi * across ** 2 / 4) - 1) < 0.02, (across, made.face.area)
    raises(lambda: surface.patch(saddle_rim(0.8), wall=0.5), 'proven from')
    raises(lambda: surface.patch(saddle_rim(31.0), wall=0.8), 'proven from')


def test_a_patch_that_cannot_be_built_says_what_to_change():
    bow = [(0, 0, 0), (6, 6, 0), (6, 0, 0), (0, 6, 0)]
    raises(lambda: surface.patch(bow, corners=range(4), wall=0.8), 'crosses itself')
    square = [(0, 0, 0), (6, 0, 0), (6, 6, 0), (0, 6, 0)]
    raises(lambda: surface.patch(square, corners=range(4), inner=[(9, 3, 0)], wall=0.8), 'outside the outline')
    raises(lambda: surface.patch(square, corners=range(4), inner=[(3, 3, 4)], wall=0.8), 'folds', )
    raises(lambda: surface.patch(square[:2], wall=0.8), 'three or more')
    raises(lambda: surface.patch(square, corners=(7,), wall=0.8), 'corner')
    raises(lambda: surface.patch(square, corners=range(4), inner=[(3, 3, 0), (3, 3, 1)], wall=0.8), 'drift')


# --- a flat design flowed onto a surface --------------------------------------------------------------------------

def bent(radius=8.0, deg=80.0, wide=4.0):
    """A strip bent about the y axis: u runs round the arc, v along y."""
    a = np.radians(np.linspace(-deg / 2, deg / 2, 11))
    def arc(y):
        return np.c_[radius * np.sin(a), np.full(11, y), radius * np.cos(a)]
    across = [np.c_[np.full(3, p[0]), [-wide / 2, 0, wide / 2], np.full(3, p[2])] for p in arc(0.0)[::5]]
    return surface.through([arc(-wide / 2), arc(0.0), arc(wide / 2)], across, wall=0.8)


def test_a_design_flows_round_a_bend_at_its_true_size():
    bar = m3d.Manifold.cube((8.0, 1.0, 0.4), center=True)
    made = surface.flow(bar, bent(), sink=0.0)
    p = np.asarray(made.to_mesh64().vert_properties)[:, :3]
    r, turn = np.hypot(p[:, 0], p[:, 2]), np.degrees(np.arctan2(p[:, 0], p[:, 2]))
    assert abs(r.min() - 8.0) < 0.01 and abs(r.max() - 8.4) < 0.01, (r.min(), r.max())
    assert abs((turn.max() - turn.min()) - np.degrees(8.0 / 8.0)) < 0.6, turn.max() - turn.min()
    assert abs(p[:, 1].max() - p[:, 1].min() - 1.0) < 0.01


def test_a_flowed_design_unites_with_its_surface():
    base = bent()
    dots = m3d.Manifold.sphere(0.5, 64).translate((-2, 0, 0)) + m3d.Manifold.sphere(0.5, 64).translate((2, 0, 0))
    metal = base.solid + surface.flow(dots, base)
    assert len(metal.decompose()) == 1 and metal.volume() > base.solid.volume()


def test_a_design_stretched_covers_the_surface():
    plate = m3d.Manifold.cube((1.0, 1.0, 0.3), center=True)
    made = surface.flow(plate, bent(), fit='stretch', sink=0.0)
    p = np.asarray(made.to_mesh64().vert_properties)[:, :3]
    turn = np.degrees(np.arctan2(p[:, 0], p[:, 2]))
    assert abs(turn.max() - 40) < 0.3 and abs(turn.min() + 40) < 0.3 and abs(np.ptp(p[:, 1]) - 4.0) < 0.02


def test_a_design_flows_over_a_blend_between_two_edges():
    a = surface.Edge(np.c_[np.zeros(5), np.linspace(-2, 2, 5), np.zeros(5)], (1, 0, .5))
    b = surface.Edge(np.c_[np.full(5, 8.0), np.linspace(-2, 2, 5), np.zeros(5)], (-1, 0, .5))
    blend = surface.between(a, b, wall=0.8, behind=(0, 0, -1))
    made = surface.flow(m3d.Manifold.sphere(0.5, 64), blend)
    assert made.volume() > 0 and len((blend.solid + made).decompose()) == 1


def test_a_design_stretched_onto_a_pointed_petal():
    tip = petal(0.0, 0.0)[None]
    along, across = net(petal)
    ends = [np.vstack([tip, c[1:-1], petal(1.0, 0.0)[None]]) for c in along]
    pointed = surface.through(ends, [tip, across[1], across[2], petal(1.0, 0.0)[None]], wall=0.8)
    made = surface.flow(m3d.Manifold.cube((1.0, 1.0, 0.2), center=True), pointed, fit='stretch')
    assert made.volume() > 0 and len((pointed.solid + made).decompose()) == 1


def test_a_design_that_does_not_fit_the_surface_is_refused():
    base = bent()
    raises(lambda: surface.flow(m3d.Manifold.cube((14.0, 1.0, 0.4), center=True), base), '14.0', 'stretch')
    raises(lambda: surface.flow(m3d.Manifold.cube((4.0, 6.0, 0.4), center=True), base), 'across')
    leaf = surface.patch(saddle_rim(), wall=0.8)
    raises(lambda: surface.flow(m3d.Manifold.cube((1, 1, 1), center=True), leaf), 'two directions')
    hollow = surface.through([c * [1, 1, -1] for c in (np.c_[2 * np.sin(a), np.full(9, y), 2 * np.cos(a)]
                              for a in [np.linspace(-1.2, 1.2, 9)] for y in (-2, 2))],
                             [np.c_[np.full(3, 2 * np.sin(t)), [-2, 0, 2], np.full(3, -2 * np.cos(t))] for t in (-1.2, 0, 1.2)],
                             wall=0.5)
    raises(lambda: surface.flow(m3d.Manifold.cube((2.0, 1.0, 3.0), center=True), hollow), 'bend')


# --- a surface through curves ------------------------------------------------------------------------------------

def test_every_given_curve_is_on_the_surface():
    along, across = net(petal)
    made = surface.through(along, across, wall=0.8)
    closed_body(made)
    given = np.vstack(along + across)
    assert off(made, given).max() < 0.01 and made.drift < 0.01, (off(made, given).max(), made.drift)
    assert off(made, truth(petal)).max() < 0.06, off(made, truth(petal)).max()


def test_the_surface_is_smooth():
    made = surface.through(*net(petal), wall=0.8)
    turns = np.degrees(made.face.face_adjacency_angles)
    assert np.percentile(turns, 95) < 4, np.percentile(turns, 95)


def test_the_wall_is_the_wall_asked_for_and_behind_the_traced_face():
    made = surface.through(*net(petal), wall=0.9)
    mesh = made.mesh()
    thinnest = castability.thickness_field([made.solid])
    values = np.asarray(thinnest['T'])
    assert np.percentile(values, 1) > 0.8, np.percentile(values, 1)
    hits, _, _ = mesh.ray.intersects_location([[6.0, 0.6, 20]], [[0, 0, -1]], multiple_hits=True)
    z = np.sort(hits[:, 2])
    assert len(z) == 2 and abs(z[1] - petal(.5, .6 / 3.0)[2]) < 0.1 and 0.85 < z[1] - z[0] < 1.0, z


def test_the_same_curves_give_the_same_solid():
    a, b = (surface.through(*net(petal), wall=0.8).mesh() for _ in range(2))
    assert np.array_equal(a.vertices, b.vertices) and np.array_equal(a.faces, b.faces)


def test_two_rails_and_two_sections_sweep_a_shoulder():
    def shoulder(u, v):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        a = np.radians(25 + 55 * u)
        r = 9.0 + 3.2 * u ** 2.4 + (.55 + .35 * u) * (1 - v * v)
        return np.stack([r * np.cos(a), r * np.sin(a), v * (1.15 + 1.35 * u ** 3)], -1)
    along, across = net(shoulder, us=(0, .5, 1))
    made = surface.through(along, across, wall=0.9, behind=(-1, -1, 0))
    closed_body(made)
    assert off(made, truth(shoulder)).max() < 0.05, off(made, truth(shoulder)).max()


def test_curves_may_run_to_one_tip():
    def leaf(u, v):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        w = 3.0 * np.sin(np.pi * (.15 + .85 * u))
        w = np.where(u >= 1, 0.0, w)
        return np.stack([11 * u, v * w, 0.8 * v * v * (1 - u) + u], -1)
    along, across = net(leaf, us=(0, .35, .7))
    made = surface.through(along, across + [leaf(1.0, 0.0)[None]], wall=0.8)
    closed_body(made)
    assert off(made, np.vstack(along + across)).max() < 0.02


def test_proven_for_longest_curves_from_2_to_60_mm():
    for scale, wall in ((2 / 12, 0.5), (55 / 12, 1.5)):
        along, across = net(petal, scale=scale)
        made = surface.through(along, across, wall=wall)
        closed_body(made)
        assert off(made, np.vstack(along + across)).max() < 0.02, scale


def test_outside_the_proven_sizes_is_refused():
    raises(lambda: surface.through(*net(petal, scale=8), wall=1), 'mm long', '60')
    raises(lambda: surface.through(*net(petal), wall=0.3), '0.5')


def test_curves_that_do_not_meet_are_named_with_the_gap():
    along, across = net(petal)
    across[1] = across[1] + [0, 0, 0.6]
    raises(lambda: surface.through(along, across, wall=0.8), 'across 1', 'apart', 'meet')


def test_curves_out_of_order_are_refused():
    along, across = net(petal)
    across = [across[0], across[2], across[1], across[3]]
    raises(lambda: surface.through(along, across, wall=0.8), 'order')


def test_a_curve_running_past_the_edge_is_refused():
    along, across = net(petal)
    along[1] = np.vstack([along[1], along[1][-1] + [1.5, 0, 0.4]])
    raises(lambda: surface.through(along, across, wall=0.8), 'along 1', 'past')


def test_a_surface_that_drifts_from_the_curves_is_refused():
    along, across = net(petal)
    across[1] = across[1] + [0, 0, 0.12]                      # the curves miss each other by 0.12: each gives half
    raises(lambda: surface.through(along, across, wall=0.8, tol=0.03), 'drifts', '0.03', 'tol')


def test_a_bend_tighter_than_the_wall_is_refused():
    def fold(u, v):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        return np.stack([8 * u, 1.5 * v, -3.0 * np.exp(-((u - .5) / .04) ** 2)], -1)
    along, across = net(fold, us=(0, .42, .5, .58, 1), k=41)
    raises(lambda: surface.through(along, across, wall=1.6), 'wall', 'near', 'build to the rounding')


def test_curves_are_read_off_the_photo_at_a_given_depth():
    cam = facing((800, 600), 0.05, (400, 300))
    pixels = [(400, 300), (500, 250), (620, 260)]
    points = surface.on_photo(cam, pixels, [0.0, 1.0, 2.0])
    back, _ = cam.project(points)
    assert np.allclose(back, pixels, atol=1e-6) and np.allclose(points @ cam.towards_viewer, [0, 1, 2])


# --- a surface between two edges ---------------------------------------------------------------------------------

def two_cylinders():
    """Two bars of radius 3 lying along y, their axes 10 mm apart: a band's side and a head's."""
    def bar(x):
        c = trimesh.creation.cylinder(radius=3.0, height=8.0, sections=256)
        c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        c.apply_translation([x, 0, 0])
        return c
    return bar(0.0), bar(10.0)


def edge_of(x, angle):
    ys = np.linspace(-3, 3, 7)
    return np.c_[np.full(len(ys), x + 3 * np.cos(angle)), ys, np.full(len(ys), 3 * np.sin(angle))]


def test_between_two_edges_is_smooth_at_both():
    a, b = two_cylinders()
    one = surface.edge_on(a, edge_of(0, np.radians(60)), towards=(10, 0, 3))
    two = surface.edge_on(b, edge_of(10, np.radians(120)), towards=(0, 0, 3))
    made = surface.between(one, two, wall=0.9, continuity='tangent')
    closed_body(made)
    assert max(made.kink) < 1.0, made.kink
    assert off(made, np.vstack([one.points, two.points])).max() < 0.02
    middle = made.face.vertices[np.abs(made.face.vertices[:, 0] - 5) < 0.1]
    # both leave downwards at 60 deg over a 7 mm gap: z = 2.598 - 7 / 4 * sin 30 at the middle
    assert len(middle) and abs(np.median(middle[:, 2]) - 1.72) < 0.1, np.median(middle[:, 2])
    import manifold3d as m3d
    whole = made.solid
    for part in (a, b):
        whole += m3d.Manifold(m3d.Mesh64(np.array(part.vertices), np.array(part.faces, np.uint64)))
    assert len(whole.decompose()) == 1, 'the blend does not fuse with its parts'


def radius_at_joint(made, edge_x, edge_z, along_x):
    """Radius of the delivered face's section (the plane y = 0) AT a joint: the circles through its first vertices
    inside the blend, their curvature carried back to the edge."""
    v = made.face.vertices[np.abs(made.face.vertices[:, 1]) < 1e-6][:, [0, 2]]
    v = v[(v[:, 0] - edge_x) * along_x > -0.01]                 # the lap is 0.1 mm back
    p = v[np.argsort((v[:, 0] - edge_x) * along_x)][:4]
    bend = []
    for a, b, c in (p[0:3], p[1:4]):
        sides = np.linalg.norm([b - a, c - b, c - a], axis=1)
        bend.append(2 * abs((b - a)[0] * (c - a)[1] - (b - a)[1] * (c - a)[0]) / sides.prod())
    return float(1 / max(2 * bend[0] - bend[1], 1e-6))


def test_between_matches_the_curvature_of_both_parts():
    a, b = two_cylinders()                                     # radius 3: the blend must leave each with radius 3
    one = surface.edge_on(a, edge_of(0, np.radians(60)), towards=(10, 0, 3))
    two = surface.edge_on(b, edge_of(10, np.radians(120)), towards=(0, 0, 3))
    made = surface.between(one, two, wall=0.9)
    closed_body(made)
    for x, way in ((1.5, 1), (8.5, -1)):
        radius = radius_at_joint(made, x, 2.598, way)
        assert abs(radius - 3.0) < 0.3, radius
    for joint in made.joints:
        assert joint['mm'] < 0.01 and joint['deg'] < 1.0 and joint['curve_pct'] < 5.0, joint
    plain = surface.between(one, two, wall=0.9, continuity='tangent')
    assert radius_at_joint(plain, 1.5, 2.598, 1) > 4.0          # tangent only: it leaves flat


def test_curvature_needs_a_smooth_face_behind_the_edge():
    c = trimesh.creation.box(extents=(4, 8, 2))                # its face ends 0.3 mm behind the edge asked for
    ys = np.linspace(-3, 3, 7)
    edge = np.c_[np.full(7, -1.7), ys, np.full(7, 1.0)]
    one = surface.edge_on(c, edge, towards=(8, 0, 1))
    two = surface.Edge(np.c_[np.full(7, 6.0), ys, np.full(7, 1.0)], (-1, 0, 0))
    raises(lambda: surface.between(one, two, wall=0.9, behind=(0, 0, -1), continuity='curvature'), 'curvature', 'tangent')


def test_what_lies_between_the_curves_is_refused_when_a_form_shows_it():
    def eye(u, v):                                             # a smooth patch with a boss no curve crosses
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        return np.stack([10 * u, 4 * v, .6 * np.sin(np.pi * u) + .8 * np.exp(-((u - .5) ** 2 / .02 + (v - .5) ** 2 / .12))], -1)
    a, b = np.meshgrid(np.linspace(0, 1, 201), np.linspace(-1, 1, 161), indexing='ij')
    grid = eye(a, b)
    i = np.arange(201 * 161).reshape(201, 161)
    faces = np.r_[np.c_[i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel()],
                  np.c_[i[:-1, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()]]
    form = trimesh.Trimesh(grid.reshape(-1, 3), faces, process=False)
    along, across = net(eye, us=(0, .25, .75, 1), vs=(-1, 0, 1))
    said = raises(lambda: surface.through(along, across, wall=0.8, form=form), 'add a curve', 'sculpt', 'near (5.0, 2.0')
    assert 'along 1 and along 2' in said and 'across 1 and across 2' in said, said
    closed_body(surface.through(along, across, wall=0.8))      # without a form nothing can know
    along, across = net(eye, us=(0, .25, .4, .5, .6, .75, 1), vs=(-1, 0, .3, .5, .7, 1), k=21)
    closed_body(surface.through(along, across, wall=0.8, form=form))


def test_between_takes_directions_given_by_hand():
    ys = np.linspace(-2, 2, 5)
    zeros = np.zeros_like(ys)
    one = surface.Edge(np.c_[zeros, ys, zeros], (1, 0, 0))
    two = surface.Edge(np.c_[zeros + 6, ys, zeros + 2], (-1, 0, 0))
    raises(lambda: surface.between(one, two, wall=0.8), 'behind')
    made = surface.between(one, two, wall=0.8, behind=(0, 0, -1))
    closed_body(made)
    assert max(made.kink) < 3.0, made.kink


def test_edges_given_in_opposite_order_are_refused():
    a, b = two_cylinders()
    one = surface.edge_on(a, edge_of(0, np.radians(60)), towards=(10, 0, 3))
    two = surface.edge_on(b, edge_of(10, np.radians(120))[::-1], towards=(0, 0, 3))
    raises(lambda: surface.between(one, two, wall=0.9), 'same order')


def test_an_edge_off_its_part_is_refused():
    a, _ = two_cylinders()
    raises(lambda: surface.edge_on(a, edge_of(0, 1.0) + [0, 0, 1.0], towards=(10, 0, 3)), 'off the part', 'mm')


def test_between_is_proven_from_1_to_30_mm_of_gap():
    ys = np.linspace(-1, 1, 5)
    zeros = np.zeros_like(ys)
    for gap in (1.0, 30.0):
        one = surface.Edge(np.c_[zeros, ys * max(gap / 4, 1), zeros], (1, 0, .3))
        two = surface.Edge(np.c_[zeros + gap, ys * max(gap / 4, 1), zeros], (-1, 0, .3))
        closed_body(surface.between(one, two, wall=0.6, behind=(0, 0, -1)))
    one = surface.Edge(np.c_[zeros, ys, zeros], (1, 0, 0))
    raises(lambda: surface.between(one, surface.Edge(np.c_[zeros + 45, ys, zeros], (-1, 0, 0)),
                                   wall=0.8, behind=(0, 0, -1)), '30')


def test_the_page_examples_run():
    import os
    import re
    import tempfile
    page = (Path(__file__).resolve().parents[2] / 'agent/skills/network_surface.md').read_text()
    blocks = re.findall(r'```python\n(.*?)```', page, re.DOTALL)
    assert len(blocks) == 4
    here = os.getcwd()
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        try:
            for code in blocks:
                exec(compile(code, 'network_surface.md', 'exec'), {})   # noqa: S102 - our own page
        finally:
            os.chdir(here)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
