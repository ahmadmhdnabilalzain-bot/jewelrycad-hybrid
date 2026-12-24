"""Moving and flattening clay on forms we know: a ball on a plate, a bumpy block.

    uv run --no-sync python engine/bench/test_warp.py            # no Blender, no network; some seconds
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import clay as C
from bench import warp as W
from bench.camera import Camera

STEP = 0.06


def camera() -> Camera:
    z = np.array([.35, .3, .89])
    z /= np.linalg.norm(z)
    x = np.cross([0, 1, 0], z)
    x /= np.linalg.norm(x)
    return Camera(np.stack([x, np.cross(z, x), z]), 150.0, 6000.0, 500, 700, 1000, 1400)


CAM = camera()


def clay_of(distance, lo, hi) -> C.Clay:
    axes = [np.arange(a, b, STEP) for a, b in zip(lo, hi)]
    return C.Clay(distance(np.stack(np.meshgrid(*axes, indexing='ij'), -1)).astype(np.float32), np.array(lo, float), STEP)


def box(p, half) -> np.ndarray:
    q = np.abs(p) - half
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0)


def head() -> C.Clay:
    """A ball of radius 3 on a plate that reaches 5 mm to each side."""
    return clay_of(lambda p: np.minimum(np.linalg.norm(p, axis=-1) - 3, box(p - [0, 0, -2.5], [5, 4, .5])),
                   (-5.4, -4.4, -3.4), (5.4, 4.4, 3.4))


def bumpy(thick: float = 3.0) -> C.Clay:
    """A block whose top, z = 0, has bumps 0.12 mm high."""
    def distance(p):
        top = p[..., 2] - .12 * np.sin(4 * p[..., 0]) * np.sin(4 * p[..., 1])
        return np.maximum(top, box(p + [0, 0, thick / 2], [4, 4, thick / 2 + .3]))
    return clay_of(distance, (-4.4, -4.4, -thick - .8), (4.4, 4.4, .8))


def on_ball(*towards) -> np.ndarray:
    v = np.array(towards, float)
    return 3 * v / np.linalg.norm(v)


def raises(words: str, call, *a, **k) -> None:
    try:
        call(*a, **k)
    except ValueError as e:
        assert words in str(e), f'{e!s} does not say {words!r}'
        return
    raise AssertionError(f'nothing raised; expected {words!r}')


def aim(p, right: float, up: float) -> tuple[np.ndarray, np.ndarray]:
    """The mark at p, and where the photo shows it: some mm to the right and up."""
    to = p + right * CAM.rot[0] + up * CAM.rot[1]
    return to, CAM.project(to)[0]


def test_marks_land(clay):
    was = clay.field.copy()
    at = {'nose': on_ball(0, 0, 1), 'eye': on_ball(1, .8, 2), 'corner': np.array([5, -4, -2.])}
    to = {'nose': aim(at['nose'], .4, -.3), 'eye': aim(at['eye'], .2, .3), 'corner': aim(at['corner'], .5, -.2)}
    held = np.array([on_ball(-1, 0, 1), on_ball(0, -1, 1)])
    new, report = W.move(clay, CAM, {n: (at[n], to[n][1]) for n in at}, reach=2.8, hold=held)
    for n in at:
        assert report[n]['miss_mm'] < .05 and report[n]['off_skin_mm'] < .05, report
        assert abs(report[n]['moved_mm'] - np.linalg.norm(to[n][0] - at[n])) < .01, report
        assert abs(new.distance(to[n][0][None])[0]) < .05, n
    for n in ('nose', 'eye'):                            # read back through the camera, not from the report
        assert np.linalg.norm(C.pick(new, CAM, to[n][1])[0] - to[n][0]) < .05, n
    assert np.abs(new.distance(held)).max() < .005, 'a held place moved'
    assert np.array_equal(clay.field, was), 'the old clay was changed'
    return new


def test_far_skin_is_untouched(clay):
    at = on_ball(0, 0, 1)
    new, _ = W.move(clay, CAM, {'nose': (at, aim(at, .5, 0)[1])}, reach=2.0)
    far = np.linalg.norm(C._places(clay, tuple(slice(0, n) for n in clay.field.shape)) - at, axis=-1) >= 2.0
    assert np.array_equal(new.field[far], clay.field[far]) and not np.array_equal(new.field, clay.field)
    held, _ = W.move(clay, CAM, {'nose': (at, aim(at, .3, 0)[1])}, reach=2.0, hold=[on_ball(1, 0, 1.2)])
    assert np.array_equal(held.field[far], clay.field[far]), 'a held place carries the movement past the reach'


def test_metal_may_leave_the_grid(clay):
    at = np.array([5, 0, -2.2])
    to, px = aim(at, 1.0, 0)
    new, report = W.move(clay, CAM, {'rim': (at, px)}, reach=4.5)
    assert new.bounds[1][0] > to[0] > clay.bounds[1][0], (new.bounds, to)
    assert report['rim']['off_skin_mm'] < .05 and new.mesh().is_watertight
    assert np.abs(np.diff(new.field, axis=0)).max() < 3 * STEP, 'a cliff where the grid was enlarged'
    old = tuple(slice(a, a + n) for a, n in zip(np.rint((clay.lo - new.lo) / STEP).astype(int), clay.field.shape))
    assert np.array_equal(new.field[old][:40], clay.field[:40]), 'the far end moved'


def test_folds_are_refused(clay):
    a, b = on_ball(0, 0, 1), on_ball(.1, 0, 1)
    crossed = {'left': (a, aim(a, .4, 0)[1]), 'right': (b, aim(b, -.4, 0)[1]), 'eye': (on_ball(0, 1, .5), CAM.project(on_ball(0, 1, .5))[0])}
    raises("'left'", W.move, clay, CAM, crossed, 2.0)
    raises("'right'", W.move, clay, CAM, crossed, 2.0)
    raises("near 'left': ", W.move, clay, CAM, {'left': (a, aim(a, 1.5, 0)[1])}, 2.0)
    raises('held place', W.move, clay, CAM, {'left': (a, aim(a, .5, 0)[1])}, 3.0, hold=[b])
    W.move(clay, CAM, {'left': (a, aim(a, .55, 0)[1])}, 2.0)              # 0.28 of the reach, as `move` says


def test_bad_marks_are_refused(clay):
    a = on_ball(0, 0, 1)
    px = CAM.project(a)[0]
    raises('no marks', W.move, clay, CAM, {}, 2.0)
    raises('off the clay', W.move, clay, CAM, {'a': (a * 1.2, px)}, 2.0)
    raises('photo pixels', W.move, clay, CAM, {'a': (px, a)}, 2.0)
    raises('grid steps', W.move, clay, CAM, {'a': (a, px)}, .1)
    raises("on mark 'b'", W.move, clay, CAM, {'a': (a, px), 'b': (a, px)}, 2.0)
    raises('on held place', W.move, clay, CAM, {'a': (a, px)}, 2.0, hold=[a])


def test_flatten():
    clay = bumpy()
    outline = CAM.project(np.array([[-2, -2, 0], [2, -2, 0], [2, 2, 0], [-2, 2, 0.]]))[0]
    flat, report = W.flatten(clay, CAM, outline)
    assert report['rms_before_mm'] > .04 and report['rms_after_mm'] < .005, report
    xy = np.stack(np.meshgrid(np.linspace(-1.5, 1.5, 31), np.linspace(-1.5, 1.5, 31)), -1).reshape(-1, 2)
    top = C._march(flat.field, flat.lo, STEP, np.c_[xy, np.full(len(xy), .7)], np.tile([0., 0., -1.], (len(xy), 1)))
    assert np.abs(top - .7).max() < .02, 'the plane is not where the bumps\' middle was'
    p = C._places(clay, tuple(slice(0, n) for n in clay.field.shape))
    outside = (np.abs(p[..., :2]).max(-1) > 2.15) & (np.abs(p[..., 2]) < .2)      # bumps shift the traced line that much
    assert np.array_equal(flat.field[outside], clay.field[outside]), 'the skin outside the outline moved'
    half = W.flatten(clay, CAM, outline, strength=.5)[1]
    assert abs(half['rms_after_mm'] / half['rms_before_mm'] - .5) < .08, half


def test_flatten_keeps_a_thin_wall():
    clay = bumpy(.6)                                     # its back, z = -0.9, lies within a patch's depth
    outline = CAM.project(np.array([[-2, -2, 0], [2, -2, 0], [2, 2, 0], [-2, 2, 0.]]))[0]
    flat, _ = W.flatten(clay, CAM, outline)
    p = C._places(clay, tuple(slice(0, n) for n in clay.field.shape))
    back = p[..., 2] < -.65
    assert ((flat.field < 0) == (clay.field < 0))[back].all(), 'the far side of the wall moved'


def test_flatten_refuses(clay):
    outline = CAM.project(np.array([[-2, -2, 0], [2, -2, 0], [2, 2, 0], [-2, 2, 0.]]))[0]
    raises('one plane', W.flatten, clay, CAM, CAM.project(np.array([[-3, -3, 0], [4, -3, 0], [4, 3, 0], [-3, 3, 0.]]))[0])
    raises('soft border', W.flatten, bumpy(), CAM, outline, soft=5)
    raises('strength', W.flatten, clay, CAM, outline, strength=0)


def test_a_part_is_made_deeper_by_mm_and_stays_one_clean_body():
    clay, toward = head(), CAM.rot[2]
    apex = on_ball(*toward)
    got, report = W.deepen(clay, CAM, {'apex': (apex, 1.5)}, reach=8.5, hold=[(4.5, 3.5, -2.0)])
    new, mid, kept = got.distance([apex + 1.5 * toward, apex + .8 * toward, (4.5, 3.5, -2.0)])
    assert abs(new) < .1 and mid < 0 and abs(kept) < .02, report
    assert abs(report['apex']['moved_mm'] - 1.5) < .01 and report['apex']['thick_mm'] > 3, report
    assert np.linalg.norm(CAM.project(apex + 1.5 * toward)[0] - CAM.project(apex)[0]) < 1.5 * CAM.px_per_mm * .1
    body = got.mesh()
    assert body.is_watertight and len(body.split(only_watertight=False)) == 1
    flat, _ = W.deepen(clay, CAM, {'apex': (apex, -1.2)}, reach=8.5)
    assert abs(flat.distance([apex - 1.2 * toward])[0]) < .1


def test_a_push_that_leaves_too_thin_a_wall_is_refused():
    clay, face = bumpy(thick=0.5), Camera(np.eye(3), 150.0, 6000.0, 500, 700, 1000, 1400)      # bottom at -0.8
    top = np.array([0.0, 0.0, -clay.distance([(0.0, 0.0, 0.0)])[0]])
    raises('thick', W.deepen, clay, face, {'middle': (top, -0.42)}, reach=5.0, hold=[(x, y, -0.8) for x in (-.6, 0, .6) for y in (-.6, 0, .6)])


if __name__ == '__main__':
    CLAY = head()
    test_marks_land(CLAY)
    test_far_skin_is_untouched(CLAY)
    test_metal_may_leave_the_grid(CLAY)
    test_folds_are_refused(CLAY)
    test_bad_marks_are_refused(CLAY)
    test_flatten()
    test_flatten_keeps_a_thin_wall()
    test_flatten_refuses(CLAY)
    test_a_part_is_made_deeper_by_mm_and_stays_one_clean_body()
    test_a_push_that_leaves_too_thin_a_wall_is_refused()
    print('ok')
