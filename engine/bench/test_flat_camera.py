"""uv run python engine/bench/test_flat_camera.py: a flat piece projected by a known camera, found again from clicks."""
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.camera import facing
from bench.flat_camera import camera_from_length, camera_from_stone
from bench.trace import Flat, to_chart

SIZE = (3000, 2000)
RULER = np.array([[-9.0, -5.0, 0], [9.0, 4.0, 0]])          # a length elsewhere on the piece, to judge the camera by


def truth(tilt, dist: float, focal: float):
    return replace(facing(SIZE, dist / focal, (SIZE[0] / 2, SIZE[1] / 2), tilt), dist=dist, focal=focal)


def circle(cam, centre, d, noise, rng, n=10):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False) + rng.uniform(0, 1)
    px = cam.project(centre + d / 2 * np.stack([np.cos(t), np.sin(t), 0 * t], 1))[0]
    return px + rng.normal(0, noise, px.shape)


def judge(found, cam):
    """(tilt error deg, scale error % on the ruler)."""
    tilt = np.degrees(np.arccos(np.clip(found.rot[:, 2] @ cam.rot[:, 2], -1, 1)))
    ends = to_chart(found, Flat(0), cam.project(RULER)[0])
    return float(tilt), float((np.linalg.norm(ends[1] - ends[0]) / np.linalg.norm(RULER[1] - RULER[0]) - 1) * 100)


def run(dist, give_focal, noise, seeds, stone=6.5, px_per_mm=60.0):
    rows = []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        size = np.radians(rng.uniform(15, 35))
        a = rng.uniform(0, 2 * np.pi)
        cam = truth((np.degrees(size) * np.cos(a), np.degrees(size) * np.sin(a)), dist, dist * px_per_mm)
        centre = np.array([rng.uniform(-6, 6), rng.uniform(-4, 4), 0])
        cams = camera_from_stone(SIZE, circle(cam, centre, stone, noise, rng), stone,
                                 focal_px=cam.focal if give_focal else None)
        assert len(cams) == 2
        rows.append(min((judge(c, cam) for c in cams), key=lambda r: r[0]))
    tilt, scale = np.abs(np.array(rows)).T
    return tilt, scale


def report(name, tilt, scale):
    print(f'{name}: tilt error median {np.median(tilt):.2f} deg max {tilt.max():.2f}; '
          f'scale error median {np.median(scale):.2f} % max {scale.max():.2f} %')


# exact clicks
for name, dist, focal in (('long lens', 2000.0, False), ('close lens, focal known', 120.0, True)):
    tilt, scale = run(dist, focal, 0.0, range(10))
    assert tilt.max() < 0.2 and scale.max() < 0.2, (name, tilt.max(), scale.max())

# noisy clicks: a 6.5 mm stone 390 px across, 0.8 px sigma
tilt, scale = run(2000.0, False, 0.8, range(100, 160))
report('long lens, 0.8 px noise', tilt, scale)
assert np.median(tilt) < 1.0 and tilt.max() < 2.5 and np.median(scale) < 0.7 and scale.max() < 2.5
tilt, scale = run(120.0, True, 0.8, range(200, 260))
report('lens at 120 mm, focal known', tilt, scale)
assert np.median(tilt) < 1.0 and tilt.max() < 2.5 and np.median(scale) < 0.7 and scale.max() < 2.5
tilt, scale = run(150.0, False, 0.8, range(200, 260))
report('lens at 150 mm, focal NOT given', tilt, scale)
assert scale.max() > 3, 'the documented limit of a missing focal length no longer shows'

# nearer_px puts the true reading first, whichever way the piece is tipped
for seed, tilt in enumerate([(25, 0), (-25, 0), (0, 25), (0, -25), (15, -20), (-18, 12)]):
    cam = truth(tilt, 150.0, 150.0 * 60)
    clicks = circle(cam, np.array([2.0, 1.0, 0]), 6.5, 0.8, np.random.default_rng(seed))
    rim = 8 * np.stack([np.cos(np.arange(0, 6.3, 0.1)), np.sin(np.arange(0, 6.3, 0.1)), 0 * np.arange(0, 6.3, 0.1)], 1)
    px, depth = cam.project(rim)
    cams = camera_from_stone(SIZE, clicks, 6.5, focal_px=cam.focal, nearer_px=px[depth.argmax()])
    assert judge(cams[0], cam)[0] < 3 < judge(cams[1], cam)[0], (tilt, judge(cams[0], cam), judge(cams[1], cam))
    assert abs(cams[0].band['tilt_deg'] - np.degrees(np.arccos(cam.rot[2, 2]))) < 3

# square on: one camera in two copies, both right
cam = truth((0, 0), 2000.0, 2000.0 * 60)
cams = camera_from_stone(SIZE, circle(cam, np.zeros(3), 6.5, 0.0, np.random.default_rng(0)), 6.5)
assert all(judge(c, cam)[0] < 1 and abs(judge(c, cam)[1]) < 0.1 for c in cams)

# a known length: scale from two clicks, the tilt as told
errs = []
for seed in range(40):
    rng = np.random.default_rng(seed)
    cam = truth((20.0, -10.0), 150.0, 150.0 * 60)
    px = cam.project(np.array([[-8.0, 2, 0], [8.0, -1, 0]]))[0] + rng.normal(0, 0.8, (2, 2))
    found = camera_from_length(SIZE, px, float(np.hypot(16, 3)), tilt_deg=(20.0, -10.0), focal_px=cam.focal)
    assert judge(found, cam)[0] < 1e-3
    errs.append(abs(judge(found, cam)[1]))
print(f'known length 16 mm, tilt given, 0.8 px noise: scale error max {max(errs):.2f} %')
assert max(errs) < 0.5
flat = camera_from_length(SIZE, [(900, 1000), (2100, 1000)], 20.0)
assert abs(flat.px_per_mm - 60) < 1e-6 and flat.band['tilt_deg'] == 0 and np.allclose(flat.rot, np.eye(3))

# refusals say what to do
cam = truth((20, 0), 2000.0, 2000.0 * 60)
good = circle(cam, np.zeros(3), 6.5, 0.0, np.random.default_rng(0))
for call, word in [(lambda: camera_from_stone(SIZE, good, 0.0), 'diameter'),
                   (lambda: camera_from_stone(SIZE, good[:4], 6.5), 'click 8'),
                   (lambda: camera_from_stone(SIZE, good, 6.5, focal_px=-1), 'focal'),
                   (lambda: camera_from_stone(SIZE, good, 6.5, nearer_px=cam.project(np.zeros(3))[0]), 'further'),
                   (lambda: camera_from_length(SIZE, [(5, 5), (5, 5)], 3.0), 'two places')]:
    try:
        call()
    except ValueError as err:
        assert word in str(err), err
    else:
        raise AssertionError(f'accepted: {word}')
print('ok')
