"""uv run python engine/bench/test_measure.py: stones of a known size and tilt, projected, clicked with noise, read."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.camera import Camera
from bench.measure import Ellipse, fit_outline, measure_stone
from bench.trace import Finger, Flat


def camera(dist: float, px_per_mm: float = 60.0, euler=(12.0, -20.0, 5.0)) -> Camera:
    from scipy.spatial.transform import Rotation
    rot = Rotation.from_euler('xyz', euler, degrees=True).as_matrix()
    return Camera(rot, dist, dist * px_per_mm, 1000.0, 800.0, 2000, 1600)


def frame(normal, tilt_deg: float, about_deg: float):
    """(normal tipped `tilt_deg` from `normal` towards azimuth `about_deg`, two axes of its plane)."""
    n = np.asarray(normal, float)
    a = np.cross([0, 1.0, 0], n)
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    t, p = np.radians(tilt_deg), np.radians(about_deg)
    m = n * np.cos(t) + (a * np.cos(p) + b * np.sin(p)) * np.sin(t)
    u = np.cross([0, 1.0, 0], m)
    u /= np.linalg.norm(u)
    return m, u, np.cross(m, u)


def clicks(cam, centre, u, v, length, width, n, noise, rng, corners=False):
    if corners:
        local = np.array([(1, 1), (-1, 1), (-1, -1), (1, -1)]) * [length / 2, width / 2]
    else:
        t = np.linspace(0, 2 * np.pi, n, endpoint=False) + rng.uniform(0, 1)
        local = np.stack([length / 2 * np.cos(t), width / 2 * np.sin(t)], 1)
    px = cam.project(centre + local[:, :1] * u + local[:, 1:] * v)[0]
    return px + rng.normal(0, noise, px.shape)


def angle(a, b):
    return np.degrees(np.arccos(np.clip(a @ b, -1, 1)))


def trial(chart, d, tilt, dist, noise, seed):
    rng = np.random.default_rng(seed)
    cam = camera(dist)
    centre = chart.place(1.5, 0.8)
    n, u, v = frame(chart.normal(1.5, 0.8), tilt, rng.uniform(0, 360))
    m = measure_stone(cam, clicks(cam, centre, u, v, d, d, 8, noise, rng), on=chart)
    size = (m.raw_mm[0] - d) / d * 100
    nearest = min(angle(r.normal, n) for r in m.readings)
    return size, angle(m.best.normal, n), nearest, m


# exact clicks: both chart kinds, a close lens (strong perspective) and a far one; one of the two readings is the truth
for chart in (Flat(0), Finger(10.0)):
    for dist in (45.0, 300.0):
        for tilt in (0.0, 15.0, 35.0):
            size, best, nearest, m = trial(chart, 5.0, tilt, dist, 0.0, 3)
            assert abs(size) < 0.1 and nearest < 0.5, (chart, dist, tilt, size, nearest)
            assert m.size_mm == (5.12, 5.12) and m.calibrated, m.size_mm          # 0.50 ct
            assert len(m.readings) == 2 and m.best.lean_deg <= m.readings[1].lean_deg

# noisy clicks (0.8 px sigma, stones 180-390 px across, 8 clicks)
rows = []
for seed in range(60):
    rng = np.random.default_rng(1000 + seed)
    chart = (Flat(0), Finger(10.0))[seed % 2]
    d, tilt, dist = rng.uniform(3, 6.5), rng.uniform(15, 40), rng.uniform(80, 400)
    size, best, nearest, m = trial(chart, d, tilt, dist, 0.8, seed)
    rows.append((abs(size), best, nearest))
size, best, nearest = np.array(rows).T
print(f'round, 0.8 px noise, tilt 15-40: size error median {np.median(size):.2f} % max {size.max():.2f} %; '
      f'right reading tilt error median {np.median(nearest):.1f} deg max {nearest.max():.1f}; '
      f'chosen reading within 10 deg in {np.mean(best < 10) * 100:.0f} %')
assert np.median(size) < 0.6 and size.max() < 2.0
assert np.median(nearest) < 2.0 and nearest.max() < 7.0

# a melee stone, 1.3 mm = 78 px, face-on: the size holds, the tilt is loose
face = [trial(Flat(0), 1.3, 0.0, 200.0, 0.8, s) for s in range(20)]
print(f'melee 1.3 mm face-on: size error max {max(abs(f[0]) for f in face):.2f} %, '
      f'tilt error median {np.median([f[1] for f in face]):.1f} deg max {max(f[1] for f in face):.1f}')
assert all(abs(f[3].size_mm[0] - 1.3) < 0.051 for f in face)          # a 2 % misread may land on the next sieve step

# a bezel rim: the wall comes off; an Ellipse instead of clicks
cam, rng = camera(150.0), np.random.default_rng(1)
n, u, v = frame([0, 0, 1.0], 0.0, 0.0)
rim = clicks(cam, np.zeros(3), u, v, 4.8, 4.8, 10, 0.0, rng)
m = measure_stone(cam, rim, on=Flat(0), wall_mm=0.4, colourless=False)
assert abs(m.raw_mm[0] - 4.0) < 0.01 and m.size_mm == (4.0, 4.0) and abs(m.best.length_mm - 4.8) < 0.01
e = fit_outline(rim)[0]
assert abs(measure_stone(cam, e, on=Flat(0)).raw_mm[0] - 4.8) < 0.01
assert np.allclose(fit_outline(Ellipse((500, 400), 200, 90, 30).points())[0].angle_deg % 180, 30)

# oval and emerald: read in the chart's tangent plane, both sides of the size
for shape, corners, limit in (('oval', False, 1.5), ('emerald', True, 1.5)):
    errs = []
    for seed in range(20):
        rng = np.random.default_rng(seed)
        chart = Finger(10.0)
        cam = camera(150.0)
        n, u, v = frame(chart.normal(1.0, 0), 0.0, 0.0)
        px = clicks(cam, chart.place(1.0, 0), u, v, 8.0, 6.0, 10, 0.8, rng, corners)
        m = measure_stone(cam, px, on=chart, shape=shape)
        assert m.size_mm == (8.0, 6.0) and m.calibrated and len(m.readings) == 1, (shape, m.raw_mm, m.size_mm)
        errs.append(max(abs(m.raw_mm[0] - 8) / 8, abs(m.raw_mm[1] - 6) / 6) * 100)
    print(f'{shape} 8 x 6 on the ring: size error max {max(errs):.2f} %')
    assert max(errs) < limit

# refusals say what to do
cam = camera(150.0)
good = Ellipse((1000, 800), 300, 250, 0).points(8)
for bad, kw, word in [(good[:4], {}, 'click 8'),
                      (Ellipse((1000, 800), 300, 250, 0).points(32)[:10], {}, 'far side'),
                      (good + np.random.default_rng(0).normal(0, 25, good.shape), {}, 'click'),
                      (good, {'shape': 'star'}, 'known'),
                      (good, {'wall_mm': 9.0}, 'no stone')]:
    try:
        measure_stone(cam, bad, on=Flat(0), **kw)
    except ValueError as err:
        assert word in str(err), err
    else:
        raise AssertionError(f'accepted: {word}')
try:
    measure_stone(cam, Ellipse((1800, 800), 100, 80, 0), on=Finger(0.5))
except ValueError as err:
    assert 'chart' in str(err)
else:
    raise AssertionError('a stone off the chart was accepted')
print('ok')
