"""The camera of a wide band whose finger hole is not see-through, from points picked on three of its edge circles.

    python agent/pieces/scrollband/camera_fit.py photo.png out/       # from the repository's root, engine environment

bench.camera.fit_ring needs a hole in the outline; this photo looks at the far wall through it. The three circles seen:
the bore edge and the outer edge of the near side face, and the outer edge of the far side. Writes out/camera.json.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
from bench import camera, trace

BORE = 19.84                # US 10, a man's wide band (decision: no size is given with the photo)
FINGER_AXIS_DEPTH = 1       # +Y is the finger axis; the near side face is at +width/2

# picked on the photo, px
EDGES = {
    'bore_near': [(173, 505), (200, 542), (280, 527), (380, 478), (480, 400), (545, 315), (558, 250), (545, 228),
                  (500, 232), (450, 255), (400, 287), (330, 342), (270, 395), (220, 452), (190, 488)],
    'outer_near': [(572, 245), (550, 310), (520, 350), (480, 395), (425, 445), (375, 485), (320, 520), (270, 542),
                   (220, 556), (190, 556)],
    'outer_far': [(42, 345), (45, 320), (65, 275), (100, 225), (150, 175), (200, 135), (250, 100), (300, 78),
                  (350, 62), (395, 59)],
}


def circle(radius: float, y: float) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, 1440, endpoint=False)
    return np.stack([radius * np.sin(a), np.full_like(a, y), radius * np.cos(a)], 1)


def camera_of(q, size) -> camera.Camera:
    rot = Rotation.from_rotvec(q[:3]).as_matrix()
    dist = float(np.exp(q[3]))
    return camera.Camera(rot, dist, float(q[4]) * dist, float(q[5]), float(q[6]), *size)


def miss(q, size) -> np.ndarray:
    """Distance in px from every picked point to its projected circle; q[7], q[8]: band thickness and width (mm)."""
    cam, t, w = camera_of(q, size), q[7], q[8]
    r_in = BORE / 2
    rings = {'bore_near': circle(r_in, w / 2), 'outer_near': circle(r_in + t, w / 2),
             'outer_far': circle(r_in + t, -w / 2)}
    out = []
    for name, picked in EDGES.items():
        u = cam.project(rings[name])[0]
        out.extend(np.sqrt(((u[None] - np.array(picked)[:, None]) ** 2).sum(-1).min(1)))
    return np.array(out)


def fit(size=(618, 618), starts: int = 80, seed: int = 0):
    """Best of many starts: the outline of a band has mirrored readings, the three circles together do not."""
    rng = np.random.default_rng(seed)
    low = [-4, -4, -4, np.log(60), 5, 150, 150, 0.9, 5.0]
    high = [4, 4, 4, np.log(2000), 60, 470, 470, 3.0, 14.0]
    best = None
    for rot in Rotation.random(starts, rng=rng):
        q0 = [*rot.as_rotvec(), np.log(200), 22, 309, 309, 1.8, 8.0]
        q0[:3] = np.clip(q0[:3], -3.99, 3.99)
        r = least_squares(miss, q0, args=(size,), bounds=(low, high), loss='soft_l1', f_scale=3, max_nfev=150)
        if best is None or r.cost < best.cost:
            best = r
    return best


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    best = fit()
    cam = camera_of(best.x, (618, 618))
    t, w = best.x[7:]
    res = miss(best.x, (618, 618))
    print(f'thickness {t:.2f} mm, width {w:.2f} mm, miss rms {np.sqrt((res ** 2).mean()):.1f} px, '
          f'{cam.px_per_mm:.1f} px/mm, towards viewer {cam.towards_viewer.round(2)}')
    cam.save(out / 'camera.json')
    chart = trace.Finger(BORE / 2 + t)
    trace.unwrap(photo, cam, chart, (-22, 22), (-w / 2 - 0.5, w / 2 + 0.5), px_per_mm=40, grid_mm=1).save(out / 'unwrap.png')
    from PIL import ImageDraw
    im = trace._photo(photo)
    d = ImageDraw.Draw(im)
    for radius, y in ((BORE / 2, w / 2), (BORE / 2 + t, w / 2), (BORE / 2 + t, -w / 2)):
        d.line([tuple(p) for p in cam.project(circle(radius, y))[0]], fill=(230, 0, 0))
    im.resize((1236, 1236)).save(out / 'circles.png')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
