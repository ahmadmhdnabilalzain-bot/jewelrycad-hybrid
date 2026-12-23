"""Cage building, editing and fitting on forms we know: a truth cage is photographed, a plain cage is fitted to it.

    uv run --no-sync python engine/bench/test_cage.py            # no Blender, no network; about a minute
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import manifold3d as m3d
import numpy as np
from PIL import Image, ImageDraw
from skimage.measure import find_contours

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import cage as G
from cad import sculpt as S
from bench.camera import Camera

UP, AROUND = (0, 1, 0), 12


def camera(towards=(0, 0, 1)) -> Camera:
    """200 mm away, 40 px/mm at the origin, looking along -towards, +Y up."""
    z = np.asarray(towards, float) / np.linalg.norm(towards)
    x = np.cross([0, 1, 0], z)
    x /= np.linalg.norm(x)
    return Camera(np.stack([x, np.cross(z, x), z]), 200.0, 8000.0, 800, 600, 1600, 1200)


FRONT, TOP = camera(), camera((0, 1, .05))

# name, centre, height above, height below, half width
PLAIN = [('neck', (-8, 0, 0), 3, 3, 3), ('cheek', (-4, 0, 0), 3, 3, 3), ('brow', (0, 0, 0), 3, 3, 3),
         ('muzzle', (4, 0, 0), 2.5, 2.5, 2.5), ('nose', (7, 0, 0), 1.5, 1.5, 1.5)]
TRUE = [('neck', (-8, 0, 0), 3.2, 3.2, 3), ('cheek', (-4, .3, 0), 4.0, 3.4, 3), ('brow', (0, .2, 0), 3.6, 2.6, 3),
        ('muzzle', (4, -.3, 0), 2.2, 2.2, 2.5), ('nose', (7.5, -.5, 0), 1.6, 1.4, 1.5)]


def head(rings=PLAIN) -> G.Cage:
    return G.loft(rings, up=UP, around=AROUND, mirror='z')


def silhouette(mesh, cam) -> np.ndarray:
    """The outline of a mesh in a photo, px, closed."""
    u = cam.project(mesh.vertices)[0]
    im = Image.new('L', (cam.width, cam.height))
    d = ImageDraw.Draw(im)
    for t in u[mesh.faces]:
        d.polygon([tuple(q) for q in t], fill=255)
    c = max(find_contours(np.asarray(im), 127), key=len)
    return c[::4, ::-1].copy()


def loop_px(cage: G.Cage, name: str, cam) -> np.ndarray:
    """A named loop of the truth's surface as its photo shows it: the half that faces the lens."""
    p, facing = cage.curve(name, towards=cam)
    return cam.project(p[facing])[0]


def raises(words: str, call, *a, **k) -> str:
    try:
        call(*a, **k)
    except (ValueError, G.NotFitted) as e:
        assert words in str(e), f'{words!r} not in {e}'
        return str(e)
    raise AssertionError(f'no refusal saying {words!r}')


def closed(cage: G.Cage, step: float = .3):
    solid = cage.solid(step=step, wall=0)
    assert solid.status().name == 'NoError' and len(solid.decompose()) == 1
    return solid


def mirrored(points, tol=1e-9) -> bool:
    p = np.asarray(points)
    return all(np.abs(p * [1, 1, -1] - q).sum(1).min() < tol for q in p)


# ---------------------------------------------------------------- building and editing

def test_loft_is_one_closed_mirrored_solid_with_named_rings():
    c = head()
    assert set(c.names) >= {'neck', 'cheek', 'brow', 'muzzle', 'nose'}
    assert mirrored(c.V)
    s = closed(c)
    assert 290 < s.volume() < 344, s.volume()               # the cage holds 344 mm3; subdivision rounds it from inside


def test_move_is_exact_and_mirrored():
    c = head()
    before = c.V[c.names['cheek']].copy()
    c.move('cheek', (0, 0, .5))
    after = c.V[c.names['cheek']]
    assert mirrored(c.V)
    side = before[:, 2]
    assert np.allclose(after[:, 2] - side, .5 * np.sign(np.where(np.abs(side) < 1e-9, 0, side)))


def test_split_crease_inset_extrude_keep_one_closed_solid_and_names():
    c = head()
    c.line('browline', [('brow', 2), ('muzzle', 2)])
    c.split('brow', 'muzzle', .5, 'eyes')
    assert len(c.names['eyes']) == AROUND and len(c.names['browline']) == 3
    c.inset('cheek', 'brow', cols=(1, 3), by=.4, name='eye')
    assert 'eye' in c.names and 'eye~' in c.names            # the twin on the other side
    c.extrude('neck', 'cheek', cols=(1, 3), by=(0, 1.5, 1.0), shrink=.5, name='ear')
    c.crease('eye', 3)
    assert mirrored(c.V)
    s = closed(c, step=.25)
    ear = c.V[c.names['ear']]
    assert ear[:, 2].mean() > 0 and c.V[c.names['ear~']][:, 2].mean() < 0
    assert s.volume() > closed(head(), step=.25).volume()       # the ear is added metal


def test_refusals_say_what_is_wrong():
    c = head()
    raises('no loop', c.move, 'jowl', (0, 0, 1))
    raises('not joined', c.line, 'x', [('neck', 0), ('brow', 0)])
    raises('next to each other', c.split, 'neck', 'brow', .5, 'mid')


# ---------------------------------------------------------------- folds

def flipped(before: G.Cage, after: G.Cage) -> int:
    was, now = (S.poly_normals(c.V, c.F)[1] for c in (before, after))
    return int(((was * now).sum(1) < 0).sum())


def test_a_move_that_would_turn_a_face_over_is_held_and_named():
    c = head()
    before = c.copy()
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter('always')
        c.move('brow', (-12, 0, 0))                          # past the cheek ring, 4 mm behind it
    assert flipped(before, c) == 0 and mirrored(c.V)
    went = before.V[c.names['brow'], 0] - c.V[c.names['brow'], 0]
    assert 2 < went.max() < 4.01, went.max()
    assert 'brow' in c.held[-1] and 'held' in str(said[-1].message)


def test_a_push_through_the_far_side_stops_a_wall_short_of_it():
    c = head()
    c.inset('cheek', 'muzzle', cols=(1, 3), by=.3, name='pit')
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        c.extrude('pit', out=-8, name='floor')                      # the head is 6 mm thick
    assert any('floor' in h for h in c.held), c.held
    assert closed(c).volume() > 0 and c.solid(step=.3, wall=.5).volume() > 0


def test_an_edit_within_its_room_is_not_held():
    c = head()
    c.extrude('neck', 'cheek', cols=(1, 3), by=(0, 1.5, 1.0), shrink=.5, name='ear')
    c.move('brow', (0, .5, 0))
    assert c.held == []


def test_a_fit_that_would_fold_is_held_and_says_where():
    start = head()
    far = head()
    far.V[far.names['brow'], 0] -= 6                          # the traces want the brow and cheek rings swapped
    far.V[far.names['cheek'], 0] += 6
    views = [G.View(FRONT, lines={n: loop_px(far, n, FRONT) for n in ('brow', 'cheek')})]
    fitted, report = G.fit(start, views, within=99)
    assert flipped(start, fitted) == 0 and mirrored(fitted.V)
    assert report.held and 'fold limit' in str(report), report


# ---------------------------------------------------------------- held sizes

def test_a_held_width_stays_through_the_fit_and_the_miss_is_reported():
    wide = head([(n, at, u, d, w * 1.3) for n, at, u, d, w in TRUE])
    mesh = wide.mesh(step=.2)
    views = [G.View(cam, outline=silhouette(mesh, cam)) for cam in (FRONT, TOP)]
    start = head()
    start.hold('z', 6.0)
    assert abs(np.ptp(start.mesh(.3).vertices[:, 2]) - 6.0) < .03
    fitted, report = G.fit(start, views, within=99)
    assert abs(np.ptp(fitted.mesh(.2).vertices[:, 2]) - 6.0) < .03
    assert mirrored(fitted.V) and 'held: z 6.00 mm' in str(report), report
    free = G.fit(head(), views, within=99)[1]
    assert max(p.after_max for p in report.parts.values()) > max(p.after_max for p in free.parts.values())


def test_hold_refuses_an_axis_that_would_break_the_mirror():
    raises('mirror', head().hold, (0, 1, 1), 6.0)


# ---------------------------------------------------------------- features of a face

SKULL = [('neck', (-9, 0, 0), 5, 5, 5), ('cheek', (-5, 0, 0), 6, 6, 5.5), ('brow', (-1, 0, 0), 6, 5.5, 5.5),
         ('eyes', (2, 0, 0), 5, 5, 5), ('muzzle', (5, -.5, 0), 3.5, 3.5, 3.5), ('nose', (8, -.8, 0), 2.5, 2.5, 2.5)]


def skull() -> G.Cage:
    return G.loft(SKULL, up=UP, around=16, mirror='z')


def height(c: G.Cage, name: str) -> float:
    """Mean distance of a loop from the axis of the skull, mm."""
    return float(np.linalg.norm(c.V[c.names[name]][:, 1:], axis=1).mean())


def sound(c: G.Cage) -> float:
    assert mirrored(c.V, 1e-6) and c.held == [], c.held
    c.solid(step=.3, wall=.5)
    return closed(c).volume()


def test_a_ridge_stands_proud_with_a_crisp_edge_on_both_sides():
    c = skull()
    c.ridge('brow', 'eyes', cols=(1, 3), out=.8, name='brow_ridge')
    assert {'brow_ridge', 'brow_ridge~'} <= set(c.names)
    assert c.sharp and sound(c) > sound(skull())


def test_a_hollow_has_a_named_rim_and_a_floor_below_it():
    c = skull()
    c.hollow('muzzle', 'nose', cols=(2, 4), depth=.6, name='nostril')
    assert {'nostril', 'nostril~', 'nostril_floor'} <= set(c.names)
    assert height(c, 'nostril_floor') < height(c, 'nostril') - .5 and sound(c) < sound(skull())


def test_an_eye_has_a_lid_a_socket_and_a_ball_that_stands_in_it():
    c = skull()
    c.eye('brow', 'eyes', cols=(3, 5), depth=.8, ball=.6, name='eye')
    assert {'eye', 'eye_floor', 'eye_ball', 'eye_ball~'} <= set(c.names)
    assert height(c, 'eye_floor') + .4 < height(c, 'eye_ball') and height(c, 'eye_floor') < height(c, 'eye') - .5
    sound(c)


def test_an_eye_over_two_ring_spans_is_an_almond():
    c = skull()
    c.eye('cheek', 'eyes', cols=(3, 5), depth=.8, ball=.6, name='eye')
    rim = c.V[c.names['eye']]
    along = rim[:, 0] - (rim[:, 0].max() + rim[:, 0].min()) / 2
    ends, middle = np.abs(along) > .6 * np.abs(along).max(), np.abs(along) < .3 * np.abs(along).max()
    corners = [np.ptp(rim[ends & (np.sign(along) == side)][:, 1:], axis=0).max() for side in (-1, 1)]
    waist = np.linalg.norm(np.subtract(*rim[middle][:2, 1:]))
    assert max(corners) < .65 * waist, (corners, waist)
    sound(c)


def test_an_ear_stands_up_and_is_hollow():
    c = skull()
    c.ear('cheek', 'brow', cols=(1, 3), height_mm=2.5, depth=1.0, name='ear')
    assert {'ear', 'ear_rim', 'ear_floor'} <= set(c.names)
    assert height(c, 'ear_floor') < height(c, 'ear_rim') - .6 and height(c, 'ear_rim') > height(skull(), 'cheek') + 1
    sound(c)


def test_moving_a_feature_carries_what_is_inside_it():
    c = skull()
    c.ear('cheek', 'brow', cols=(1, 3), height_mm=2.5, depth=1.0, name='ear')
    before = c.copy()
    c.move('ear', (.6, 0, 0))
    for name in ('ear', 'ear_rim', 'ear_floor', 'ear_rim~'):
        assert np.allclose(c.V[c.names[name]] - before.V[c.names[name]], (.6, 0, 0)), name
    assert mirrored(c.V, 1e-6) and c.held == []
    c.move('ear_floor', (0, .2, 0))                                # an inner loop moves alone
    assert np.allclose(c.V[c.names['ear']], before.V[before.names['ear']] + (.6, 0, 0))


def test_a_traced_line_drives_a_feature():
    def built():
        c = skull()
        c.eye('cheek', 'eyes', cols=(3, 6), depth=.8, ball=.6, name='eye')
        return c
    truth, start = built(), built()
    truth.move('eye', (.6, 0, 0))
    assert truth.held == []
    fitted, report = G.fit(start, [G.View(FRONT, lines={'eye': loop_px(truth, 'eye', FRONT)})], within=.2)
    assert report.parts['eye'].before_rms > .3 and report.parts['eye'].after_rms < .15, report
    assert np.linalg.norm((fitted.V - start.V)[fitted.names['eye_ball']], axis=1).mean() > .2, 'the ball stayed'


# ---------------------------------------------------------------- walls

def test_a_thin_blade_is_refused_and_named():
    c = head([('neck', (-8, 0, 0), 3, 3, 3), ('blade', (0, 0, 0), 3, 3, .12), ('tip', (5, 0, 0), 3, 3, .12)])
    raises('tip', c.solid, step=.2, wall=.5)
    assert head().solid(step=.3, wall=.5).volume() > 0


# ---------------------------------------------------------------- fitting

def test_fit_lands_on_two_photos_and_stays_mirrored():
    truth = head(TRUE)
    truth.line('browline', [(r, 2) for r in ('cheek', 'brow', 'muzzle')])
    start = head()
    start.line('browline', [(r, 2) for r in ('cheek', 'brow', 'muzzle')])
    mesh = truth.mesh(step=.2)
    views = [G.View(cam, outline=silhouette(mesh, cam), lines={'browline': loop_px(truth, 'browline', cam)})
             for cam in (FRONT, TOP)]
    fitted, report = G.fit(start, views, within=.15)
    assert mirrored(fitted.V)
    assert report.parts['cheek'].before_max > .7, report
    assert all(p.after_rms < .12 for p in report.parts.values()), report
    assert 'browline' in report.parts
    assert not {'neck', 'cheek', 'brow'} & set(report.not_seen), f'two photos at 90 degrees see the depth: {report}'
    assert report.moved_mm > .5 and report.seconds < 60
    closed(fitted)
    assert start.V[start.names['cheek']][:, 1].max() == 3        # the agent's cage is not changed


def test_one_photo_keeps_depth_and_says_so():
    truth, start = head(TRUE), head()
    fitted, report = G.fit(start, [G.View(FRONT, outline=silhouette(truth.mesh(step=.2), FRONT))], within=.15)
    assert np.abs(fitted.V[:, 2] - start.V[:, 2]).max() < .12, 'depth was invented'
    assert 'depth' in report.not_seen['cheek'], report
    assert all(p.after_rms < .12 for p in report.parts.values()), report


def test_a_rough_form_gives_the_depth_the_photo_cannot():
    truth = head([(n, at, u, d, w * 1.3) for n, at, u, d, w in PLAIN])
    fitted, report = G.fit(head(), [G.View(FRONT, outline=silhouette(truth.mesh(step=.2), FRONT))],
                           reference=truth.mesh(step=.3), within=.15)
    assert np.abs(fitted.V[:, 2]).max() > 1.15 * np.abs(head().V[:, 2]).max()
    assert 'reference' in report.not_seen['cheek']


def test_an_unreachable_trace_is_refused_in_words():
    wild = np.array([[800 + 40 * x, 600 - 40 * 9 * (x % 2)] for x in range(-8, 8)], float)   # a saw blade of 9 mm
    said = raises('not converged', G.fit, head(), [G.View(FRONT, outline=wild)])
    assert 'mm' in said and 'photo 1 at px (' in said, 'where to look is not said'


def test_the_pages_example_runs():
    page = (Path(__file__).resolve().parents[2] / 'agent/skills/cage.md').read_text(encoding='utf-8')
    code = page.split('```python\n')[1].split('```')[0]
    seen: dict = {}
    exec(compile(code, 'agent/skills/cage.md', 'exec'), seen)
    head, = seen['parts'](None)                                   # what the live bench builds and shows
    metal = head.make(*head.args)
    assert metal.status() == m3d.Error.NoError and metal.volume() > 0
    assert isinstance(seen['camera_of'](None), Camera)


def test_measured_against_a_file_in_mm_per_part():
    truth = skull()
    reference = truth.mesh(step=.3)
    same = G.measure(truth, reference)
    assert set(same) == set(truth.part) | {'file'} and max(worst for _, worst in same.values()) < .05, same
    wrong = skull()
    wrong.move('brow', (0, 1.0, 0))
    said = G.measure(wrong, reference)
    assert said['brow'][1] > .6 and said['neck'][1] < .1, said
    assert said['file'][1] > .6, said                     # and the file has skin the cage does not reach


def test_measure_looks_only_at_the_side_that_is_given():
    reference = skull().mesh(step=.3)
    top = reference.submesh([reference.face_normals[:, 1] > .2], append=True)
    assert G.measure(skull(), top)['neck'][1] > 1.0       # the underside has no file under it
    assert G.measure(skull(), reference, towards=(0, 1, 0))['neck'][1] < .05
    cut = reference.submesh([reference.face_normals[:, 1] > -.3], append=True)     # holds all of the upper side
    assert G.measure(skull(), cut, towards=(0, 1, 0))['neck'][1] < .05


def main():
    import time
    tests = [v for k, v in globals().items() if k.startswith('test_')]
    for t in tests:
        t0 = time.time()
        t()
        print(f'ok {t.__name__} {time.time() - t0:.1f}s')
    print(f'{len(tests)} passed')


if __name__ == '__main__':
    main()
