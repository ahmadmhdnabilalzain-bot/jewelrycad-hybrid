"""bench.twin_depth against made-up solids whose depth is known.  PYTHONPATH=. uv run --no-sync python bench/test_twin_depth.py"""
from dataclasses import replace

import numpy as np
from scipy.spatial.transform import Rotation

from bench.camera import Camera
from bench.twin_depth import solve

CAM = Camera(np.eye(3), 200.0, 4166.0, 1500.0, 1000.0, 3000, 2000)     # a phone at 20 cm: 21 px a mm


def mirrored(seed: int, n: int = 10) -> np.ndarray:
    """(n, 2, 3): points of a piece 20 x 20 x 8 mm and their twins across x = 0."""
    p = np.random.default_rng(seed).uniform((2, -10, -4), (10, 10, 4), (n, 3))
    return np.stack([p, p * (-1, 1, 1)], 1)


def turned(seed: int, k: int, n: int = 4) -> np.ndarray:
    """(n, k, 3): points of one petal and of the k - 1 others round the Z axis."""
    p = np.random.default_rng(seed).uniform((4, -2, -3), (10, 2, 3), (n, 3))
    return np.stack([Rotation.from_euler('z', 360 * j / k, degrees=True).apply(p) for j in range(k)], 1)


def shot(pts: np.ndarray, turn: Rotation, noise: float, seed: int = 0) -> np.ndarray:
    px = CAM.project(turn.apply(pts.reshape(-1, 3)))[0]
    return (px + np.random.default_rng(seed).normal(0, noise, px.shape)).reshape(*pts.shape[:2], 2)


def miss(got, pts, turn: Rotation) -> tuple[float, float]:
    """(rms mm of depth, rms mm in space) against the truth, the place of the whole aside."""
    d = got.points - turn.apply(pts.reshape(-1, 3)).reshape(pts.shape)
    d = d[np.isfinite(d[..., 0])]
    d -= d.mean(0)
    return float(np.sqrt(np.mean(d[:, 2] ** 2))), float(np.sqrt(np.mean(np.sum(d ** 2, 1))))


def refused(word, *a, **kw):
    try:
        solve(CAM, *a, **kw)
    except ValueError as e:
        assert word in str(e), e
        print('refused:', e)
    else:
        raise AssertionError(f'not refused: {word}')


# mirror twins with the face's tilt read off a round stone (here 2 deg off): depth to half a mm from 20 deg, and said so
def told(turn: Rotation, seed: int) -> Camera:
    read = Rotation.from_rotvec(np.random.default_rng(100 + seed).normal(0, np.radians(2), 3)) * turn
    return replace(CAM, rot=read.as_matrix())


def measured(cam, pts, turn, noise, seed, **kw):
    got = solve(cam, shot(pts, turn, noise, seed), mirror=True, click_px=noise, max_error_mm=1e9, **kw)
    d = got.points @ cam.rot.T - turn.apply(pts.reshape(-1, 3)).reshape(pts.shape)
    d -= d.reshape(-1, 3).mean(0)
    return got, float(np.sqrt(np.mean(d[..., 2] ** 2)))


for face, yaws, limit in ((True, (20, 30, 45), 0.5), (False, (30, 45), 1.6)):
    for yaw in yaws:
        turn = Rotation.from_euler('y', yaw, degrees=True)
        errs, said = [], []
        for seed in range(5):
            for noise in (1.0, 2.0):
                got, deep = measured(told(turn, seed) if face else CAM, mirrored(seed), turn, noise, seed, face=face)
                errs.append(deep)
                said.append(float(np.median(got.error_mm)))
        print(f'mirror, face {"known" if face else "not known"}, {yaw} deg off the plane: depth wrong by {np.mean(errs):.2f} mm, '
              f'stated {np.mean(said):.2f}')
        assert np.mean(errs) < limit, np.mean(errs)
        assert 0.4 < np.mean(errs) / np.mean(said) < 2, 'the stated error does not say how wrong it is'

# the default limit refuses what the clicks do not tell: without the face, a small piece at arm's length mostly
refused('straight on', shot(mirrored(0), Rotation.from_euler('y', 10, degrees=True), 2.0), mirror=True, click_px=2.0)
got = solve(told(Rotation.from_euler('y', 30, degrees=True), 0), shot(mirrored(0), Rotation.from_euler('y', 30, degrees=True), 1.0),
            mirror=True, face=True, click_px=1.0)
assert np.median(got.error_mm) <= 0.5 and abs(got.angle_deg - 30) < 5, (got.angle_deg, got.error_mm)

pts = mirrored(1)
refused('straight on', shot(pts, Rotation.identity(), 1.0), mirror=True)
refused('2 pairs', shot(pts[:1], Rotation.from_euler('y', 30, degrees=True), 1.0), mirror=True)
odd = pts.copy()
odd[::2, 1, 1] += 2.0                                                        # every other twin stands 2 mm higher
refused('not symmetric', shot(odd, Rotation.from_euler('y', 30, degrees=True), 1.0), mirror=True)

# repeats round an axis: every copy is another view; some are hidden
for tilt in (20, 35, 50):
    turn = Rotation.from_euler('x', -tilt, degrees=True)
    pts = turned(2, 6)
    marks = shot(pts, turn, 1.5)
    marks[0, 3] = marks[2, 4] = np.nan                                       # not seen
    got = solve(CAM, marks, turns=6, click_px=1.5)
    deep, space = miss(got, pts, turn)
    print(f'6 repeats, axis {tilt} deg off the line of sight: depth {deep:.2f} mm, space {space:.2f} mm, stated {np.median(got.error_mm):.2f}')
    assert deep < 0.5 and abs(got.angle_deg - tilt) < 4, (deep, got.angle_deg)
    assert np.isfinite(got.points[0, 3]).all(), 'a hidden copy has its place too'
refused('straight on', shot(turned(2, 6), Rotation.identity(), 1.5), turns=6, click_px=1.5)

# one known length sets the scale
turn = Rotation.from_euler('y', 30, degrees=True)
pts = mirrored(3)
far = solve(Camera(np.eye(3), 500.0, 4166.0, 1500.0, 1000.0, 3000, 2000), shot(pts, turn, 0.5), mirror=True,
            known=((0, 0), (0, 1), float(np.linalg.norm(pts[0, 0] - pts[0, 1]))), max_error_mm=5)
assert miss(far, pts, turn)[1] < 0.5, miss(far, pts, turn)
print('ok')
