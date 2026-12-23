"""bench.link_cameras against chains whose true poses are known.  PYTHONPATH=. uv run --no-sync python bench/test_link_cameras.py"""
from dataclasses import replace

import numpy as np
from scipy.spatial.transform import Rotation

from bench.link_cameras import Link, fit_links

SIZE = (3000, 2000)
FOCAL = 4166.0                     # a phone at 50 mm equivalent
PITCH = 10.0                       # mm
PINS = np.array([[-5.0, 0, 0], [5.0, 0, 0]])
# the face's four corners and two points on the raised middle: what a person can click on a link
POINTS = np.array([[-4.0, -3, 0], [4, -3, 0], [4, 3, 0], [-4, 3, 0], [-1.5, 0, 1.8], [1.5, 0, 1.8]])
N = 9


def chain(turns) -> list:
    """(rotation, centre) of links hung pin to pin, one per turn."""
    out, at = [], np.zeros(3)
    for r in turns:
        centre = at - r.apply(PINS[0])
        out.append((r, centre))
        at = centre + r.apply(PINS[1])
    mid = np.mean([c for _, c in out], 0)
    return [(r, c - mid) for r, c in out]


def euler(*a):
    return Rotation.from_euler('xyz', a, degrees=True)


rng = np.random.default_rng(3)
SCENES = {'worn': chain([euler(0, a, 0) for a in np.linspace(-55, 55, N)]),
          'drape': chain([euler(15 + 3 * i, 0, 35 - 70 * i / (N - 1)) for i in range(N)]),
          'pile': chain([euler(*rng.uniform(-40, 40, 2), rng.uniform(-90, 90)) for _ in range(N)])}


def shot(scene, noise: float, dist: float = 220.0, seed: int = 0) -> list:
    jitter = np.random.default_rng(seed)
    links = []
    for r, c in scene:
        x = r.apply(POINTS) + c - (0, 0, dist)
        px = np.array(SIZE) / 2 + FOCAL * x[:, :2] * (1, -1) / -x[:, 2:]
        links.append(Link(POINTS, PINS, px + jitter.normal(0, noise, px.shape)))
    return links


def off(fit, scene) -> tuple:
    """(worst turn deg, worst pin miss mm) against the truth; the chain's place as a whole is not judged."""
    turns, pins, true = [], [], []
    for pose, (r, c) in zip(fit.poses, scene):
        k = np.cbrt(np.linalg.det(pose[:3, :3]))
        turns.append(np.degrees((Rotation.from_matrix(pose[:3, :3] / k) * r.inv()).magnitude()))
        pins += list(PINS @ pose[:3, :3].T + pose[:3, 3])
        true += list(r.apply(PINS) + c)
    diff = np.array(pins) - np.array(true)
    return max(turns), float(np.linalg.norm(diff - diff.mean(0), axis=1).max())


for name, scene in SCENES.items():
    for noise in (1.0, 2.0):
        fit = fit_links(SIZE, shot(scene, noise), length_mm=N * PITCH, count=N, focal_px=FOCAL)
        turn, pin = off(fit, scene)
        print(f'{name:6s} {noise:.0f} px: turn {turn:4.1f} deg, pin {pin:4.2f} mm, joint {max(fit.joint_mm):4.2f} mm, '
              f'link {max(fit.link_mm):4.2f} mm, unsure {fit.unsure}')
        assert len(fit.poses) == N and len(fit.joint_mm) == N - 1
        assert turn < 6 * noise and pin < 1.5 * noise, (name, noise, turn, pin)
        assert not fit.unsure, (name, noise, fit.unsure)
        # the one camera and the poses put the clicked points back on the clicks
        for pose, link in zip(fit.poses, shot(scene, noise)):
            got = fit.camera.project(POINTS @ pose[:3, :3].T + pose[:3, 3])[0]
            assert np.linalg.norm(got - link.pixels, axis=1).max() < 4 * noise + 1

# the template in other units: the order's length gives the size; so does one known stone
half = [replace(l, points=l.points / 2, pins=l.pins / 2) for l in shot(SCENES['worn'], 1.0)]
for scale in ({'length_mm': N * PITCH, 'count': N}, {'stone': (1.5, 3.0)}):
    fit = fit_links(SIZE, half, focal_px=FOCAL, **scale)
    assert abs(fit.mm_per_unit - 2.0) < 1e-6, fit.mm_per_unit


def refused(word, links, **kw):
    try:
        fit_links(SIZE, links, **kw)
    except ValueError as e:
        assert word in str(e), e
        print('refused:', e)
    else:
        raise AssertionError(f'not refused: {word}')


good = shot(SCENES['drape'], 1.0)
ordered = {'length_mm': N * PITCH, 'count': N, 'focal_px': FOCAL}
refused("order's length, never a guess", good, focal_px=FOCAL)
refused('4 or more', [replace(good[0], points=POINTS[:3], pixels=good[0].pixels[:3]), *good[1:]], **ordered)
# all in one plane, the lean can be read either way (measured: up to 69 deg wrong): refused
refused('flat_camera', [replace(l, points=POINTS[:4], pixels=l.pixels[:4]) for l in good], **ordered)
four = [0, 1, 2, 4]                                                               # 4 are enough with one off the face
fit = fit_links(SIZE, [replace(l, points=POINTS[four], pixels=l.pixels[four]) for l in good], **ordered)
print('four clicks: turn %.1f deg, pin %.2f mm' % off(fit, SCENES['drape']), 'unsure', fit.unsure)
assert off(fit, SCENES['drape'])[0] < 8 or fit.unsure
refused('joint', good[:4] + good[5:], **ordered)                                   # a link left out: the pins do not meet
refused('link 3', [*good[:2], replace(good[2], pixels=good[2].pixels[[1, 0, 2, 3, 4, 5]]), *good[3:]], **ordered)

# no lens data: read as through a long lens; leans come out worse, and the measuring page says so
fit = fit_links(SIZE, shot(SCENES['drape'], 1.0), length_mm=N * PITCH, count=N)
turn, pin = off(fit, SCENES['drape'])
print(f'no lens data: turn {turn:.1f} deg, pin {pin:.2f} mm, unsure {fit.unsure}')
assert turn < 15 and pin < 4, (turn, pin)
# the scale's error is stated; a second size that disagrees with the order by over 5 % is asked about, never hidden
from bench.flat_camera import camera_line

fit = fit_links(SIZE, good, **ordered)
assert 0 < fit.camera.band['scale_error_pct'] < 3 and not fit.questions, (fit.camera.band, fit.questions)
assert not camera_line(fit.camera)[1], camera_line(fit.camera)
loose = fit_links(SIZE, good, length_mm=N * PITCH, count=N)                       # no lens data
assert loose.camera.band['scale_error_pct'] > 3 and camera_line(loose.camera)[1], loose.camera.band
for wrong, what in (({'length_mm': N * PITCH * 1.12, 'count': N}, 'the links as drawn'),
                    ({'length_mm': N * PITCH, 'count': N, 'stone': (3.0, 3.6)}, 'the stone'),
                    ({'length_mm': (N - 2) * PITCH, 'count': N - 2}, 'links are seen')):
    fit = fit_links(SIZE, good, focal_px=FOCAL, **wrong)
    said, warned = camera_line(fit.camera)
    assert warned and fit.questions and what in said and 'ask the customer' in said, (what, fit.questions, said)
    print(said)

# a piece that closes on itself (a bangle's two halves, a fastened bracelet): the last link meets the first
ring = chain([euler(0, a, 0) for a in np.linspace(0, 360, N, endpoint=False)])
ring = [(euler(55, 0, 0) * r, euler(55, 0, 0).apply(c)) for r, c in ring]         # seen aslant, as a bangle is
fit = fit_links(SIZE, shot(ring, 1.0), closed=True, **ordered)
turn, pin = off(fit, ring)
print(f'closed ring: turn {turn:.1f} deg, pin {pin:.2f} mm, joint {max(fit.joint_mm):.2f} mm')
assert len(fit.joint_mm) == N and turn < 6 and pin < 1.5
refused('joint', shot(ring, 1.0)[:-1], closed=True, **ordered)

print('ok')
