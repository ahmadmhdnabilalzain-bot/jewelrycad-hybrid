"""The clay tools on a form we know: a ring with a two-eyed head, seen by a known camera.

    uv run python engine/bench/test_clay.py            # no Blender, no network, no generated mesh; about a minute
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import repair
from render_normals import corner_normals

from bench import clay as C
from bench import locks, wires
from bench.camera import Camera

BORE = 17.0
STEP = 0.06
HEAD = np.array([0, 0, 11.5])
TURN = trimesh.transformations.euler_matrix(1.9, .4, -.7)[:3, :3]     # how the generated form lies in its own frame
SCALE, SHIFT = 0.043, np.array([.02, -.01, .03])


def camera() -> Camera:
    z = np.array([.35, .3, .89])
    z /= np.linalg.norm(z)
    x = np.cross([0, 1, 0], z)
    x /= np.linalg.norm(x)
    return Camera(np.stack([x, np.cross(z, x), z]), 150.0, 6000.0, 500, 700, 1000, 1400)


CAM = camera()


def ball(centre, r, squash=(1, 1, 1)) -> trimesh.Trimesh:
    m = trimesh.creation.icosphere(5, r)
    m.apply_scale(squash)
    m.apply_translation(centre)
    return m


def form() -> trimesh.Trimesh:
    """Shells that cross, as generated forms have: a torus, a head, a snout and two ears."""
    ring = trimesh.creation.torus(BORE / 2 + .9, 1.2, 128, 48)
    ring.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return trimesh.util.concatenate([ring, ball(HEAD, 3.5, (1, 1, .9)), ball([0, -3, 12.5], 1.5), ball([-2, 1, 14.4], .8),
                                     ball([2, 1, 14.4], .8)])


def sketch() -> C.Sketch:
    """The form as a generator hands it over: another frame, another size, and torn open."""
    m = form()
    m.vertices = SCALE * m.vertices @ TURN.T + SHIFT
    m.update_faces(np.arange(len(m.faces)) % 5000 != 0)
    assert not m.is_watertight
    return C.Sketch(m)


def in_sketch(points) -> np.ndarray:
    return SCALE * np.asarray(points, float) @ TURN.T + SHIFT


def raises(words: str, call, *a, **k) -> None:
    try:
        call(*a, **k)
    except ValueError as e:
        assert words in str(e), f'{e!s} does not say {words!r}'
        return
    raise AssertionError(f'nothing raised; expected {words!r}')


def on_head(clay, xy) -> np.ndarray:
    """Photo pixels of places on the head's top, by their x, y in mm."""
    xy = np.asarray(xy, float)
    z = C._march(clay.field, clay.lo, clay.step, np.c_[xy, np.full(len(xy), 20.)], np.tile([0., 0., -1.], (len(xy), 1)))
    return CAM.project(np.c_[xy, 20 - z])[0]


def test_fit() -> C.Clay:
    s = sketch()
    tips = np.array([[-2, 1, 15.2], [2, 1, 15.2], [0, -3, 14.0], [0, -4.5, 12.5], [0, 0, 14.65]])
    clicks = CAM.project(tips)[0] + np.array([[1, -2], [-1, 1], [2, 1], [0, -2], [1, 1]])       # a jeweller's error
    hole = C.find_hole(s, TURN @ [.1, 1, -.1])
    assert abs(hole.radius / SCALE - (BORE / 2 - .3)) < .06, hole.radius / SCALE
    assert np.abs(hole.axis @ TURN[:, 1]) > .9995
    pose = C.fit(s, CAM, in_sketch(tips), clicks, bore_mm=BORE - .6, hole=hole)
    p = form().vertices
    off = np.linalg.norm(pose.place(in_sketch(p)) - p, axis=1)
    assert off.max() < .25, f'fit with the hole: {off.max():.3f} mm'
    free = C.fit(s, CAM, in_sketch(tips), clicks)
    assert np.linalg.norm(CAM.project(free.place(in_sketch(tips)))[0] - clicks, axis=1).max() / CAM.px_per_mm < .15
    raises('click 2', C.fit, s, CAM, in_sketch(tips), clicks + np.eye(5)[2][:, None] * 90, BORE - .6, hole)
    raises('4 or more', C.fit, s, CAM, in_sketch(tips[:3]), clicks[:3])
    clay = C.model(s, pose, STEP)
    err = np.abs(clay.distance(ball(HEAD, 3.5, (1, 1, .9)).vertices[::50] * [1, 1, 1]))
    assert np.median(err) < .2
    return clay


def test_camera_and_bend():
    s = sketch()
    pose = C.stand(s, C.find_hole(s, TURN @ [0, 1, 0]), BORE - .6, in_sketch([0, 0, 14.65]))
    p = form().vertices
    assert np.linalg.norm(pose.place(in_sketch(p)) - p, axis=1).max() < .15
    marks = np.array([[-2, 1, 15.2], [2, 1, 15.2], [0, -3, 14], [0, -4.5, 12.5], [9.4, 1.2, 0], [-9.4, 1.2, 0], [0, 1.2, -9.4], [0, 0, -10.6]])
    cam, miss = C.find_camera(marks, CAM.project(marks)[0], (1000, 1400))
    assert miss.max() < .02 and np.degrees(np.arccos(min(cam.towards_viewer @ CAM.towards_viewer, 1.0))) < 1, miss
    ears, still = marks[:2], np.vstack([marks[4:], [[0, 0, 9]]])
    aim = CAM.project(ears)[0] + [20, -8]
    bent = C.bend(s, pose, CAM, in_sketch(ears), aim, in_sketch(still))
    i = np.linalg.norm(p - ears[0], axis=1).argmin()
    assert np.linalg.norm(CAM.project(pose.place(bent.mesh.vertices[i]))[0] - aim[0]) < 3
    i = np.linalg.norm(p - marks[6], axis=1).argmin()
    assert np.linalg.norm(pose.place(bent.mesh.vertices[i]) - p[i]) < .15
    raises('7 or more', C.find_camera, marks[:6], marks[:6, :2], (1000, 1400))


def test_true_hole():
    """An oval, hollow-backed band: its hole is found where the finger touches, and made round."""
    m = form()
    turn = np.arctan2(m.vertices[:, 0], m.vertices[:, 2])
    m.vertices[:, [0, 2]] *= (1 + .03 * np.cos(2 * turn))[:, None]
    m.vertices = SCALE * m.vertices @ TURN.T + SHIFT
    s = C.Sketch(m)
    hole = C.find_hole(s, TURN @ [0, 1, 0])
    assert abs(hole.radius / SCALE - .97 * (BORE / 2 - .3)) < .08, hole.radius / SCALE
    pose = C.stand(s, hole, BORE, in_sketch([0, 0, 14.65]))
    band = pose.place(C.true_hole(s, pose, BORE).mesh.vertices)[:128 * 48]
    inside = np.array([np.hypot(q[:, 0], q[:, 2]).min() for q in band.reshape(128, 48, 3)])
    assert np.abs(inside - (BORE / 2 - C.HOLE_SKIN)).max() < .06, (inside.min(), inside.max())


def test_hole_open_to_one_side():
    """A hole that widens towards the head, as under an animal lying on the band, does not tilt the axis."""
    m = trimesh.creation.annulus(BORE / 2, BORE / 2 + 1.8, 6.0, sections=256).subdivide_to_size(1.0)
    x, y, z = np.array(m.vertices).T
    turn, r = np.arctan2(y, x), np.hypot(x, y)
    r += .25 * (z + 3) * np.clip(np.sin(turn), 0, 1)
    m.vertices = np.c_[r * np.cos(turn), r * np.sin(turn), z]
    hole = C.find_hole(C.Sketch(m), [.05, .1, 1])
    assert np.degrees(np.arccos(min(abs(hole.axis[2]), 1))) < 3, hole                    # 10 degrees read off the walls
    assert abs(hole.radius - BORE / 2) < .02, hole.radius


def test_tune_camera(clay):
    grid = np.stack(np.meshgrid(np.arange(1000) + .5, np.arange(1400) + .5), -1)
    mask = np.isfinite(C._hits(clay, CAM, grid)[:, 0]).reshape(1400, 1000)
    rot = trimesh.transformations.euler_matrix(.06, -.05, .03)[:3, :3] @ CAM.rot
    off = Camera(rot, CAM.dist, CAM.focal * 1.03, CAM.cx + 20, CAM.cy - 15, 1000, 1400)
    marks = np.array([[-2, 1, 15.2], [2, 1, 15.2], [0, -4.5, 12.5]])
    cam = C.tune_camera(clay, off, mask, marks, CAM.project(marks)[0])
    lean = np.degrees(np.arccos(min(cam.towards_viewer @ CAM.towards_viewer, 1)))
    assert cam.overlap > .965 and lean < .6, (cam.overlap, lean)      # started 4.5 degrees off


def true_clay() -> C.Clay:
    return C._from_mesh(form(), STEP, None)


def test_look_and_pick(clay):
    p = C.pick(clay, CAM, CAM.project(np.array([[2, 1, 15.2]]))[0])
    assert np.linalg.norm(p - [2, 1, 15.2]) < .1, p
    raises('miss the clay', C.pick, clay, CAM, [(3, 3)])
    s = sketch()
    view = C.look_from(s, TURN @ [0, 0, 1], TURN @ [0, 1, 0])
    im = np.asarray(C.picture(s.rough, view))
    metal = (im != (120, 170, 255)).any(-1).mean()
    assert .1 < metal < .9
    q = C.pick(s.rough, view, view.project(in_sketch([[2, 1, 15.2]]))[0])
    assert np.linalg.norm(q - in_sketch([2, 1, 15.2])) / SCALE < .2


def test_mirror(clay):
    lump = C._from_mesh(trimesh.util.concatenate([form(), ball([2.6, -1, 13.4], .6)]), STEP, None)
    part = C.Ball([.2, -.2, 12.2], 4.6)
    plane = C.find_mirror(lump, part, (1, .05, 0))
    assert abs(plane.normal[0]) > .999 and abs(plane.offset) < .06, plane
    out = C.mirror(lump, plane, keep=(2, 1, 15), part=part)
    p = np.random.default_rng(0).normal(size=(4000, 3)) * 1.6 + [0, 0, 13]
    p = p[C.Ball([0, 0, 12.2], 3.7).weight(p) > .999]
    assert np.abs(out.distance(p) - out.distance(C.symmetry.reflect(p, plane.normal, plane.offset))).max() < 1.5 * STEP
    assert out.distance([[-2.8, -1, 13.7]]) < 0 < clay.distance([[-2.8, -1, 13.7]]), 'the lump is not on both sides'
    raises('mirror plane', C.mirror, lump, plane, np.asarray(plane.normal) * plane.offset, part)


def test_carve(clay):
    px = on_head(clay, [(-1.5, -.6), (-.7, -.1), (0, 0), (.8, -.1), (1.5, -.6)])
    line = C.trace_line(clay, CAM, px)
    assert np.abs(clay.distance(line.points)).max() < .02
    middle = line.points[len(line.points) // 4: -len(line.points) // 4]
    n = line.normals[len(line.points) // 4: -len(line.points) // 4]
    across = np.cross(np.gradient(middle, axis=0), n)
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    for profile in ('round', 'v', 'flat'):
        cut = C.carve(clay, line, width=.4, depth=.3, profile=profile)
        assert abs(np.median(cut.distance(middle - .3 * n))) < .04, profile
        assert np.abs(cut.distance(middle + .37 * across) - clay.distance(middle + .37 * across)).max() < 1e-3, profile
    fine = C.carve(clay, line, width=.18, depth=.15, profile='v')
    assert abs(np.median(fine.distance(middle)) - .15) < .04, 'a 0.18 mm line is lost'
    step = C.carve(clay, line, width=.8, depth=.25, profile='step', lower='right')
    left, right = (np.median(step.distance(middle + s * .1 * across) - clay.distance(middle + s * .1 * across)) for s in (-1, 1))
    assert left < .01 and right > .2, (left, right)
    assert CAM.project(middle + .1 * across)[0][:, 1].mean() > CAM.project(middle)[0][:, 1].mean(), 'right is down for a line drawn to the right'
    ridge = C.raise_(clay, line, width=.4, height=.25)
    assert abs(np.median(ridge.distance(middle + .25 * n))) < .04
    ends = C.carve(clay, line, width=.4, depth=.3, taper=.5)
    assert ends.distance(line.points[:1]) < .03 < ends.distance(line.points[len(line.points) // 2][None])
    raises('does not cast', C.carve, clay, line, .2, .4)
    raises('step=', C.carve, clay, line, .1, .05)
    thin = C._from_mesh(trimesh.creation.box((6, 6, .7)), STEP, None)
    flat = C.trace_line(thin, CAM, CAM.project(np.array([[-1, 0, .35], [1, 0, .35]]))[0])
    raises('0.7', C.carve, thin, flat, .4, .3)
    assert np.allclose(C.carve(thin, flat, .4, .3, leave=.3).distance([[0, 0, -.35]]), 0, atol=.01), 'the far side of the wall moved'
    raises('another surface', C.trace_line, clay, CAM, CAM.project(np.array([[2, 1, 15.2], [6, 1, 9.4]]))[0])


def test_carve_over_lumps(clay):
    """A step drawn across melted stones: as even as the same step on a plain skin, not torn by every lump."""
    lumps = clay
    for x in np.arange(-1.2, 1.3, .4):
        lumps = C.carve(lumps, C.trace_line(lumps, CAM, on_head(clay, [(x, -1.1), (x + .1, .3)])), .25, .15, sharp=.3)
    line = C.trace_line(lumps, CAM, on_head(clay, [(-1.4, -.5), (0, -.2), (1.4, -.5)]))
    out = C.carve(lumps, line, width=.7, depth=.15, profile='step')
    plain = C.trace_line(clay, CAM, on_head(clay, [(-1.4, -.5), (0, -.2), (1.4, -.5)]))
    right = C._unit(np.cross(np.gradient(plain.points, axis=0), plain.normals))[10:-10]
    for side, low, high in ((.15, .11, .16), (-.15, -.005, .01)):
        q = plain.points[10:-10] + side * right
        q = q - clay.distance(q)[:, None] * clay.normal(q)
        sunk = out.distance(q) - lumps.distance(q)
        assert low < sunk.min() and sunk.max() < high, (side, sunk.min(), sunk.max())


def test_patch(clay):
    corners = on_head(clay, [(-1.2, -1.2), (1.2, -1.2), (1.2, .4), (-1.2, .4)])
    part = C.patch(clay, CAM, corners)
    top = np.array([[0, -.4, 0], [0, 1.6, 0]])
    p = C.pick(clay, CAM, on_head(clay, top[:, :2]))
    sunk, up = C.press(clay, part, .2), C.press(clay, part, -.2)
    assert np.allclose(sunk.distance(p), [.2, 0], atol=.03) and np.allclose(up.distance(p), [-.2, 0], atol=.03)
    assert np.allclose(sunk.distance([[0, 0, -10.6]]), clay.distance([[0, 0, -10.6]])), 'the far side moved'
    lumpy = C.carve(clay, C.trace_line(clay, CAM, on_head(clay, [(-1, -.4), (1, -.4)])), .3, .2)
    ball_ = C.Ball([0, 0, 13], 4)
    assert C.smooth(lumpy, ball_, .3).distance(p[:1]) < .1 < C.smooth(lumpy, ball_, .3, spare=[part]).distance(p[:1])
    raises('crosses itself', C.patch, clay, CAM, corners[[0, 2, 1, 3]])
    raises('0.7', C.press, C._from_mesh(trimesh.creation.box((6, 6, .7)), STEP, None),
           C.patch(C._from_mesh(trimesh.creation.box((6, 6, .7)), STEP, None), CAM,
                   CAM.project(np.array([[-1, -1, .35], [1, -1, .35], [1, 1, .35], [-1, 1, .35]]))[0]), .3)


def _block():
    """A flat block, top at z = 0, with one bump at (0, 2), and a line along x to cut at."""
    lo, step = np.array([-3.5, -3.5, -2.5]), .1
    x, y, z = np.meshgrid(*(lo[k] + np.arange(n) * step for k, n in enumerate((71, 71, 36))), indexing='ij')
    f = np.maximum.reduce([np.abs(x) - 3, np.abs(y) - 3, z, -z - 2])
    f -= .08 * np.exp(-(x ** 2 + (y - 2) ** 2) / .02)
    n = 101
    line = C.Line(np.c_[np.linspace(-2.5, 2.5, n), np.zeros(n), np.zeros(n)], np.tile([0., 0, 1], (n, 1)))
    return C.Clay(f.astype(np.float32), lo, step), line


def _heights(clay, ys):
    """z of the top skin over (0, y)."""
    z = np.linspace(-1, .5, 601)
    out = []
    for y in ys:
        d = clay.distance(np.c_[np.zeros_like(z), np.full_like(z, y), z])
        i = np.flatnonzero(d < 0)[-1]
        out.append(z[i] + (z[i + 1] - z[i]) * -d[i] / (d[i + 1] - d[i]))
    return np.array(out)


def test_a_polished_form_shows_no_zigzag():
    """The grid's slivers tilt the render's normals to and fro: every highlight on polished gold came out ragged."""
    T = trimesh.transformations.euler_matrix(np.pi / 2 + .12, .07, 0)[:3, :3]

    def off(p):                                        # a tilted torus, exact: ring 2 mm, tube .5 mm
        q = p @ T
        return np.hypot(np.hypot(q[..., 0], q[..., 1]) - 2, q[..., 2]) - .5
    step = .1
    at = -2.9 + step * np.arange(59)
    form = C.Clay(off(np.stack(np.meshgrid(at, at, at, indexing='ij'), -1)).astype(np.float32), np.full(3, -2.9), step)
    metal, _ = C.finish(form)
    normal = np.stack([off(metal.vertices + e) - off(metal.vertices - e) for e in np.eye(3) * 1e-4], 1)
    normal = (normal / np.linalg.norm(normal, axis=1, keepdims=True))[metal.faces.ravel()]
    lean = np.degrees(np.arccos(np.clip((corner_normals(metal.vertices, metal.faces) * normal).sum(1), -1, 1)))
    p95, p99 = np.percentile(lean, [95, 99])
    assert p95 < 1.2 and p99 < 2 and np.abs(off(np.r_[metal.vertices, metal.triangles_center])).max() < .007, (p95, p99)
    bored, _ = C.finish(form, bore_mm=3.1)             # the finger hole stays the exact cut: no point slid into it
    hole = repair.from_manifold(repair.to_manifold(bored) ^ wires.finger_hole(3.1))
    assert abs(float(hole.volume)) < 1e-4, hole.volume


def test_smoothing_leaves_the_edges_that_were_cut():
    """A sculptor's later smoothing turned an 83 degree ledge into 37 degrees."""
    block, line = _block()
    over = C.Box((-3, -3, -1), (3, 3, 1))
    ys, bump = np.linspace(-.35, .35, 71), [2.0]
    for profile in ('step', 'v'):
        cut = C.carve(block, line, width=1.2, depth=.3, profile=profile)
        later = {'smooth': C.smooth(cut, over, .2), 'polish': C.polish(cut, over, .2),
                 'evened': locks.on(cut, cut.field, even=2.0)}
        for name, after in later.items():
            moved = np.abs(_heights(after, ys) - _heights(cut, ys)).max()
            assert moved < .008, f'{name} moved the {profile} edge by {moved:.3f} mm'
            assert _heights(after, bump)[0] < .5 * _heights(cut, bump)[0], f'{name} left the bump'
    assert C._grown(cut, cut.bounds + [[-1], [1]]).edges == cut.edges       # `join` keeps them
    # an edge that no tool laid (a plane meeting a plane, an imported form) is named by hand
    plain = C.replace(C.carve(block, line, width=1.2, depth=.3, profile='step'), edges=())
    named = C.smooth(plain, over, .2, spare=[line])
    assert np.abs(_heights(C.smooth(plain, over, .2), ys) - _heights(plain, ys)).max() > .03
    assert np.abs(_heights(named, ys) - _heights(plain, ys)).max() < .08


def test_sharpen():
    box = trimesh.creation.box((6, 6, 4))
    melted = C.smooth(C._from_mesh(box, STEP, None), C.Ball([0, 0, 0], 9), .4)
    corner = np.array([[x, 3, 2.] for x in np.linspace(-2, 2, 9)])
    assert melted.distance(corner[4:5]) > .1, 'the smoothing left the edge crisp'
    line = C.trace_line(melted, CAM, CAM.project(corner - [0, .15, .15])[0])
    crisp = C.sharpen(melted, line, reach=1.5)
    assert np.abs(crisp.distance(corner[2:7])).max() < .08, crisp.distance(corner)
    side = C.trace_line(melted, CAM, CAM.project(np.array([[-1, 0, 2.], [1, 0, 2]]))[0])
    raises('no edge', C.sharpen, melted, side, 1.0)


def test_polish():
    """A cross-shaped bar: its outer edges are worn round, its inner corners stay as sharp as they were."""
    a, b = trimesh.creation.box((8, 2, 3)), trimesh.creation.box((2, 8, 3))
    cut = C._from_mesh(trimesh.boolean.union([a, b], engine='manifold'), STEP, None)
    worn = C.polish(cut, C.Ball([0, 0, 0], 9), .25)
    assert worn.distance(np.array([[4, 1, 1.5]]))[0] > .1, 'an outer corner is worn'
    assert np.abs(worn.distance(np.array([[1, 1, 0.], [3, 1, 0]])) - cut.distance(np.array([[1, 1, 0.], [3, 1, 0]]))).max() < .03
    assert (worn.field >= cut.field).all(), 'metal only comes off'


def test_join_and_finish(clay):
    head = C._from_mesh(form(), STEP, [[-5, -6, 7.5], [5, 5, 17]])
    band = wires.RingBand(BORE, 4.0, 1.8)
    metal, report = C.finish(C.join(head, band, fillet=.4), bore_mm=BORE)
    assert metal.is_watertight and metal.body_count == 1 and report['volume_mm3'] > 300, report
    r = np.hypot(metal.vertices[:, 0], metal.vertices[:, 2])
    assert r.min() > BORE / 2 * np.cos(np.pi / 360) - .004, 'metal inside the finger hole'
    assert (np.abs(r - BORE / 2) < .004).sum() > 300, 'the hole is not the ordered circle'
    far = C._from_mesh(ball([0, 0, 25], 2), STEP, None)
    raises('separate bodies', C.finish, C.join(far, band))
    as_mesh = wires.surface(*_band_field(band))
    other, _ = C.finish(C.join(head, as_mesh, fillet=.4), bore_mm=BORE)
    assert abs(other.volume / metal.volume - 1) < .01, 'a shank given as a mesh is not the shank given as a band'
    trimmed = C.trim(clay, [0, 0, 8], [0, 0, -1])
    assert trimmed.distance([[0, 0, -9.4]]) > 1 and trimmed.distance([HEAD]) < 0


def test_a_fine_box_of_a_large_piece():
    ring = trimesh.creation.annulus(9, 11, 8, sections=256)
    part = C._from_mesh(ring, .02, [[9.5, -1, -1], [11.2, 1, 1]])              # the whole ring has too many such cells
    assert abs(part.distance(np.array([[10.9, 0, 0]]))[0] + .1) < .02


def test_crisp():
    """Melted pyramids get their facets back, tips and valleys too; what is spared keeps every point of its skin."""
    pitch, high = 2.0, .9
    axes = [np.arange(-2.5, 2.5, .05), np.arange(-2.5, 2.5, .05), np.arange(-1.5, 1.6, .05)]
    p = np.stack(np.meshgrid(*axes, indexing='ij'), -1)
    up = np.abs(((p[..., :2] / pitch) % 1) - .5).max(-1)                                 # the same pyramids as a formula
    slope = 2 * high / pitch
    solid = np.maximum.reduce([(p[..., 2] - high * (1 - 2 * up)) / np.hypot(1, slope), np.abs(p[..., 0]) - 2.1,
                               np.abs(p[..., 1]) - 2.1, -1.1 - p[..., 2]])
    melted = C.Clay(C.ndimage.gaussian_filter(solid, 4.5).astype(np.float32), np.array([a[0] for a in axes]), .05)
    tips = np.array([[1, 1, high], [-1, 1, high], [1, -1, high], [-1, -1, high]], float)
    valley = np.array([[0, y, 0.] for y in (-.9, -.5, .5, .9)])
    part = C.Ball((0, 0, 0), 5)
    sharp = C.crisp(melted, part, .3)

    def height(clay):
        v = clay.mesh().vertices
        return np.array([v[np.linalg.norm(v[:, :2] - q[:2], axis=1) < .3, 2].max() for q in tips])
    assert height(melted).max() < high - .2 and height(sharp).min() > high - .15, (height(melted), height(sharp))

    def bottom(clay):
        v = clay.mesh().vertices
        v = v[v[:, 2] > -.9]
        return np.array([v[np.linalg.norm(v[:, :2] - q[:2], axis=1) < .1, 2].min() for q in valley])
    assert bottom(melted).min() > .13 and bottom(sharp).max() < .1, (bottom(melted), bottom(sharp))
    half = C.crisp(melted, part, .3, spare=(C.Ball((1, 1, .5), 1.2, .1),))
    assert abs(height(half)[0] - height(melted)[0]) < .01 and height(half)[3] > high - .15, height(half)
    raises('grid steps', C.crisp, melted, part, .1)
    raises('no skin', C.crisp, melted, C.Ball((9, 9, 9), 1), .3)


def test_morph(clay):
    """A generated shank runs over into an exact band, and the head keeps every point."""
    band = wires.RingBand(BORE, 3.0, 1.5)
    out = C.morph(clay, band, C.Box((-14, -5, -14), (14, 5, 2), 2.0))
    outer = BORE / 2 + 1.5
    p = np.array([[0, 0, -outer], [0, 1.5, .75 - outer], [np.sqrt(outer ** 2 - 4), 0, -2]])
    assert np.abs(out.distance(p)).max() < .06, out.distance(p)
    assert np.array_equal(out.field[:, :, -40:], clay.field[:, :, -40:])


def test_engrave_and_inlay(clay):
    metal, _ = C.finish(clay)
    line = C.trace_line(clay, CAM, on_head(clay, [(-1, -.4), (1, -.4)]))
    cut = C.engrave(metal, [line], width=.1, depth=.08)
    assert cut.is_watertight and cut.body_count == 1
    middle, n = line.points[len(line.points) // 2], line.normals[len(line.points) // 2]
    hit = cut.ray.intersects_location([middle + n], [-n], multiple_hits=False)[0][0]
    assert abs((middle - hit) @ n - .08) < .02, (middle - hit) @ n
    assert 0 < metal.volume - cut.volume < .1 * .08 * line.at_mm[-1]
    raises('no deeper than it is wide', C.engrave, metal, [line], .1, .2)
    eye = C.trace_line(clay, CAM, on_head(clay, [(-.6, 0), (0, -.4), (.6, 0), (0, .4)]), closed=True)
    bed, stone = C.inlay(metal, eye, depth=.4, dome=.2)
    assert bed.is_watertight and bed.body_count == 1 and stone.is_watertight
    clash = (repair.to_manifold(bed) ^ repair.to_manifold(stone)).volume()
    assert clash < 1e-3 * stone.volume, clash
    assert metal.volume - bed.volume > .3 * stone.volume
    raises('closed line', C.inlay, metal, line, .4, .2)


def _band_field(band):
    lo, hi = band.bounds
    axes = [np.arange(a, b, .08) for a, b in zip(lo, hi)]
    return band.distance(np.stack(np.meshgrid(*axes, indexing='ij'), -1)).astype(np.float32), lo, .08


def dome() -> C.Clay:
    """The top of an 8 mm ball: a form whose every distance is known."""
    return C._from_mesh(trimesh.creation.icosphere(subdivisions=6, radius=8.0), .07, np.array([[-7, -2, 0], [7, 9, 11.]]))


def around(az, el) -> np.ndarray:
    """Unit directions from the ball's middle: az round the upright axis, el above the equator (rad)."""
    az, el = np.broadcast_arrays(az, el)
    return np.stack([np.cos(el) * np.sin(az), np.sin(el), np.cos(el) * np.cos(az)], -1)


def proud(clay, az, el) -> np.ndarray:
    """mm that the skin stands over the ball in these directions."""
    d = around(az, el)
    lo, hi = np.full(d.shape[:-1], 7.0), np.full(d.shape[:-1], 10.5)
    for _ in range(30):
        m = (lo + hi) / 2
        metal = clay.distance(d * m[..., None]) < 0
        lo, hi = np.where(metal, m, lo), np.where(metal, hi, m)
    return lo - 8


def test_a_wide_stroke_has_no_ripples():
    az = np.linspace(-.5, .5, 200)
    p = 8 * around(az, .45)                                                  # a curved line
    for sharp in (1.0, .3):
        c = C.raise_(dome(), C.Line(p, p / 8), 4.0, 1.0, sharp=sharp)
        along = np.linspace(-.3, .3, 600)
        for off in (0, .6, 1.2):                                             # the crest and down the flank
            h = proud(c, along, .45 + off / 8)
            assert np.ptp(h - np.polyval(np.polyfit(along, h, 2), along)) < .005, (sharp, off)
        assert abs(proud(c, [0.0], .45)[0] - 1.0) < .008


def test_a_wide_cut_has_no_ripples_on_its_floor():
    az = np.linspace(-.5, .5, 200)
    p = 8 * around(az, .45)
    for sharp in (1.0, .3):
        c = C.carve(dome(), C.Line(p, p / 8), 4.0, 1.0, sharp=sharp)
        along = np.linspace(-.3, .3, 600)
        for off in (0, .6, 1.2):
            h = proud(c, along, .45 + off / 8)
            assert np.ptp(h - np.polyval(np.polyfit(along, h, 2), along)) < .005, (sharp, off, np.ptp(h))
        assert abs(proud(c, [0.0], .45)[0] + 1.0) < .008


DOWN = Camera(np.eye(3), 200.0, 10000.0, 400, 700, 800, 900)                # looks along -z at the dome, 52 px to the mm


def px(az, el) -> np.ndarray:
    return DOWN.project(8 * around(az, el).reshape(-1, 3))[0]


def oval(az, el, across, along, turn=np.linspace(0, 2 * np.pi, 40, endpoint=False)) -> np.ndarray:
    """An outline on the ball: half `across` mm sideways and `along` mm up, round (az, el)."""
    return px(az + across / 8 * np.cos(turn), el + along / 8 * np.sin(turn))


def test_a_mass_is_as_high_as_asked_and_smooth():
    for wide in (1.0, 6.0):
        c = C.masses(dome(), DOWN, [C.Mass(oval(0, .45, wide / 2, wide / 2), .7)])
        assert abs(proud(c, [0.0], .45)[0] - .7) < .03, wide
        assert abs(proud(c, [0.0], .45 + (wide / 2 + .3) / 8)[0]) < .01, 'nothing outside the outline'
    az = np.linspace(-.35, .35, 100)
    bent = np.concatenate([px(az, .6), px(az[::-1], .3)])                     # a lock 2.4 mm wide along a curve
    c = C.masses(dome(), DOWN, [C.Mass(bent, .8, crest=px(az, .45))])
    along = np.linspace(-.25, .25, 500)
    h = proud(c, along, .45)
    assert abs(h.mean() - .8) < .03 and np.ptp(h - np.polyval(np.polyfit(along, h, 2), along)) < .005, (h.mean(), np.ptp(h))


def test_two_masses_meet_in_a_crisp_valley():
    left, right = (C.Mass(oval(a, .45, 1.2, 1.5), .8) for a in (-1.2 / 8 / np.cos(.45), 1.2 / 8 / np.cos(.45)))
    c = C.masses(dome(), DOWN, [left, right])
    x = np.array([-.25, 0, .25]) / 8 / np.cos(.45)
    h = proud(c, x, .45)
    assert h[1] < .12 and h[0] - h[1] > .15 and h[2] - h[1] > .15, h          # a V, not a saddle


def test_the_later_mass_lies_over_the_earlier():
    a = C.Mass(oval(-.06, .45, 1.5, 1.5), .9)
    b = C.Mass(oval(.06, .45, 1.5, 1.5), .5)
    at = [.06]                                                               # b's middle, inside a too
    assert abs(proud(C.masses(dome(), DOWN, [a, b]), at, .45)[0] - .5) < .03
    assert proud(C.masses(dome(), DOWN, [b, a]), at, .45)[0] > .6


def test_a_mass_runs_out_softly_where_its_trace_is_open():
    out = oval(0, .45, 1.2, 2.0)
    firm, soft = (C.masses(dome(), DOWN, [C.Mass(out, .8, open_at=o)]) for o in (None, (22, 38)))   # open: the lower end
    low = .45 - 1.7 / 8
    assert proud(soft, [0.0], low)[0] < proud(firm, [0.0], low)[0] - .1
    assert abs(proud(soft, [0.0], .45 + .5 / 8)[0] - proud(firm, [0.0], .45 + .5 / 8)[0]) < .05


def test_a_long_mass_is_whole_and_smooth_where_the_form_curves_away():
    az = np.linspace(-.8, .8, 160)
    lock = np.concatenate([px(az, .6), px(az[::-1], .3)])
    c = C.masses(dome(), DOWN, [C.Mass(lock, .8, crest=px(az, .45))])
    assert np.abs(proud(c, [-.6, -.3, 0, .3, .6], .45) - .8).max() < .03          # whole, to both sides of the ball
    along = np.linspace(-.6, .6, 900)
    for el in (.45, .45 + .7 / 8):                                                # the crest and a flank
        h = proud(c, along, el)
        assert np.ptp(h - np.polyval(np.polyfit(along, h, 6), along)) < .008, (el, np.ptp(h))


def test_a_masses_flank_runs_into_the_skin_cleanly():
    az = np.linspace(-.5, .5, 30)
    outline = np.concatenate([px(az, np.arcsin(np.sin(.45) + 1.2 / 8)), px(az[::-1], np.arcsin(np.sin(.45) - 1.2 / 8))])
    c = C.masses(dome(), DOWN, [C.Mass(outline, 1.0, crest=px(az, .45))])
    span = np.linspace(-.3, .3, 500)
    def up(mm):                                                              # el that many mm above the crest, as seen
        return float(np.arcsin(np.sin(.45) + mm / 8))
    for side in (-1, 1):
        for inside in (.1, .3):                                              # mm from the outline
            h = proud(c, span, up(side * (1.2 - inside)))
            assert np.ptp(h - np.polyval(np.polyfit(span, h, 4), span)) < .012, (side, inside)
        foot = float(proud(c, [0.0], up(side * 1.14))[0])
        assert foot < .06, ('the foot is a small radius, not a wall', side, foot)


def test_a_sleeve_thickens_the_form_round_a_bore_and_nothing_else():
    base = dome()
    a, b = 8 * around(0.0, .45) * .9, 8 * around(0.0, .45) * 1.2              # a stub out of the skin, outwards
    c = C.sleeve(base, a, b, radius=1.2)
    way = around(0.0, .45)
    assert abs(float(c.distance((a + .5 * (b - a) + 1.2 * C._unit(np.cross(way, [0, 1, 0])))[None])[0])) < .03
    assert proud(c, [0.0], .45)[0] > 1.5, 'the flat end stands where asked'
    assert np.abs(proud(c, np.linspace(.4, .6, 20), .45)).max() < .003, 'nothing away from it'


def test_two_planes_meet_in_an_edge_of_the_radius_asked_and_stay_planes_through_the_hand_over():
    from bench import locks
    step = .08
    g = np.arange(-5.0, 5.0 + step, step)
    ball = C.Clay((np.linalg.norm(np.stack(np.meshgrid(g, g, g, indexing='ij'), -1), axis=-1) - 4).astype(np.float32),
                     np.array([-5.0] * 3), step)
    normals = [C._unit(np.array([x, 0.0, 1.0])) for x in (-.6, .6)]               # 62 degrees apart

    def rim(n, depth=3.4, turns=8):                                            # points of the ball `depth` out along n
        a = C._unit(np.cross(n, [0.0, 1.0, 0.0]))
        b, out = np.cross(n, a), np.sqrt(16 - depth ** 2)
        return [depth * n + out * (np.cos(t) * a + np.sin(t) * b) for t in np.linspace(0, 2 * np.pi, turns, endpoint=False)]

    corner = np.array([0.0, 0.0, 3.4 / normals[0][2]])                        # where the two planes cross
    for radius in (.1, .4):
        cut = ball
        for n in normals:
            cut = C.plane(cut, rim(n), radius=radius)
        short = radius * (1 / normals[0][2] - 1)                           # how far a round edge stays inside a sharp one
        ts = np.linspace(-.2, .2, 401)
        along = corner + ts[:, None] * [0.0, 0.0, 1.0]
        skin = ts[np.argmax(cut.distance(along) > 0)]
        assert abs(-skin - short) < .02, (radius, -skin, short)
    metal = locks.finish(cut)[0]
    for n in normals:
        away = metal.vertices @ n - 3.4
        flat = metal.vertices[(np.abs(away) < .05) & (np.linalg.norm(metal.vertices - 3.4 * n, axis=1) < 1.2)
                              & (np.abs(metal.vertices[:, 0]) > .5)]
        assert len(flat) >= 3 and np.abs(flat @ n - 3.4).max() < .01, 'the facet is a plane'    # few points left on a plane
    try:
        C.plane(ball, rim(normals[0]), radius=.1, reach=1.0)
    except ValueError as e:
        assert 'reach' in str(e)
    else:
        raise AssertionError('a facet running past its reach would leave a wall')


def test_the_measure_of_planes_tells_a_swell_from_faceted_gold():
    from bench import facets
    ball, block = trimesh.creation.icosphere(subdivisions=5, radius=4), trimesh.creation.box((6, 6, 6))
    swell, faceted = facets.planes(ball), facets.planes(block)
    assert swell['plane'] < .05 and swell['firm'] == 0, swell
    assert faceted['plane'] > .6 and .05 < faceted['firm'] < .4, faceted


if __name__ == '__main__':
    test_fit()
    test_camera_and_bend()
    test_true_hole()
    test_hole_open_to_one_side()
    test_a_fine_box_of_a_large_piece()
    test_crisp()
    test_a_wide_stroke_has_no_ripples()
    test_a_mass_is_as_high_as_asked_and_smooth()
    test_two_masses_meet_in_a_crisp_valley()
    test_the_later_mass_lies_over_the_earlier()
    test_a_mass_runs_out_softly_where_its_trace_is_open()
    test_a_long_mass_is_whole_and_smooth_where_the_form_curves_away()
    test_a_wide_cut_has_no_ripples_on_its_floor()
    test_a_masses_flank_runs_into_the_skin_cleanly()
    test_a_sleeve_thickens_the_form_round_a_bore_and_nothing_else()
    CLAY = true_clay()
    test_look_and_pick(CLAY)
    test_tune_camera(CLAY)
    test_mirror(CLAY)
    test_carve(CLAY)
    test_carve_over_lumps(CLAY)
    test_patch(CLAY)
    test_a_polished_form_shows_no_zigzag()
    test_smoothing_leaves_the_edges_that_were_cut()
    test_sharpen()
    test_polish()
    test_morph(CLAY)
    test_join_and_finish(CLAY)
    test_engrave_and_inlay(CLAY)
    test_two_planes_meet_in_an_edge_of_the_radius_asked_and_stay_planes_through_the_hand_over()
    test_the_measure_of_planes_tells_a_swell_from_faceted_gold()
    print('ok')
