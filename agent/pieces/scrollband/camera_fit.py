"""The camera of a wide band whose finger hole is not see-through, from points picked on four of its edge circles.

    python agent/pieces/scrollband/camera_fit.py photo.png out/       # from the repository's root, engine environment

bench.camera.fit_ring needs a hole in the outline; this photo looks at the far wall through it. The circles seen: the
bore's near edge, the top corner of the near rail's inner side, and on the far rail both that corner and the line where
its wall meets the field. One light hole in the far wall says which way round the ring is turned. Fitted together with
the camera: the band's width, the rails' inner edge and the heights of field and rail. Writes out/camera.json.
Proof that it holds: a peg meets its own mirror image in the polished field exactly on the circle this camera draws there.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
from bench import camera, trace

BORE = 19.84                # mm, the size the photo was traced at; the order's size comes in with build.K
SIZE = (618, 618)

# picked on the photo, px
EDGES = {
    'bore': [(200, 457.9), (184.3, 485), (172.9, 511.4), (172.4, 522.9), (177.1, 535.7), (187, 542.9), (204.3, 545.4),
             (221.4, 542.9), (247, 537), (321.4, 502.9), (245.7, 400), (360, 302), (422.9, 263.6), (472.9, 238.6),
             (502.9, 228.3), (531.4, 225), (547, 228.6), (557.9, 242.9), (556.4, 262.9), (550, 282.9), (538.6, 304.3),
             (508.6, 345.7), (484.3, 375.7)],
    'near rail': [(360, 248.6), (382.9, 237.1), (407, 220), (428.6, 208.6), (451.4, 200), (480, 191.4), (508.6, 185.7),
                  (525.7, 185.4), (150, 456.4), (160, 441.4), (175.7, 418.6), (188.6, 400.7)],
    'far field': [(96.7, 296.7), (126.7, 258.3), (270, 137.5), (313.3, 115), (300, 119.4), (362.5, 95), (387.5, 90),
                  (410, 89.1), (425, 91.3), (441.3, 97.5)],
    'far rail': [(300, 111.9), (357.5, 90), (380, 83.1), (412.5, 82.3), (431, 85)],
}
HOLE = (308.6, 405.7)        # the light hole seen in the far wall
HOLE_AT = np.radians(202.5)  # where that hole stands in the piece (build.PHOTO_S0 and one and a half repeats): the circles say
#                              nothing about the turn round the ring's own axis, so left free it drifts (it once was 8 px off)
# what the fit gave, in mm at BORE: the build uses these
WIDTH, RAIL_FROM, FIELD_R, RAIL_R = 8.73, 2.97, 10.266, 10.685


def circle(radius: float, y: float) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, 2881)
    return np.stack([radius * np.sin(a), np.full_like(a, y), radius * np.cos(a)], 1)


def camera_of(q) -> camera.Camera:
    dist = float(np.exp(q[3]))
    return camera.Camera(Rotation.from_rotvec(q[:3]).as_matrix(), dist, float(q[4]) * dist, float(q[5]), float(q[6]), *SIZE)


def off(cam, radius, y, picked) -> np.ndarray:
    """px from each picked point to the projected circle, signed, square to it."""
    u = np.asarray(cam.project(circle(radius, y))[0])[:-1]
    i = cKDTree(u).query(picked)[1]
    along = u[(i + 1) % len(u)] - u[i - 1]
    along /= np.linalg.norm(along, axis=1)[:, None]
    e = np.asarray(picked) - u[i]
    return e[:, 0] * along[:, 1] - e[:, 1] * along[:, 0]


def miss(q) -> np.ndarray:
    """q: rotation, log distance, focal over distance, centre; then width, rail's inner edge, field and rail radius."""
    cam, (width, inner, field, rail), hole = camera_of(q), q[7:], HOLE_AT
    r = BORE / 2
    seen = np.asarray(cam.project(r * np.array([[np.sin(hole), 0, np.cos(hole)]]))[0])[0] - HOLE
    return np.concatenate([off(cam, r, width / 2, EDGES['bore']), off(cam, rail, inner, EDGES['near rail']),
                           off(cam, field, -inner, EDGES['far field']), off(cam, rail, -inner, EDGES['far rail']), 1.5 * seen])


def fit(start: camera.Camera):
    """From a camera that already stands about right (the one kept beside this file), at several distances."""
    best = None
    for dist in (50, 75, 120, 220):
        q0 = [*Rotation.from_matrix(np.asarray(start.rot)).as_rotvec(), np.log(dist), start.focal / start.dist, start.cx, start.cy,
              9.0, 3.0, 10.4, 10.8]
        r = least_squares(miss, q0, loss='soft_l1', f_scale=1.0, max_nfev=400)
        if best is None or r.cost < best.cost:
            best = r
    return best


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    best = fit(camera.Camera.load(Path(__file__).with_name('camera.json')))
    cam = camera_of(best.x)
    print(f'width {best.x[7]:.3f}, rail from {best.x[8]:.3f}, field r {best.x[9]:.3f}, rail r {best.x[10]:.3f} mm; '
          f'miss rms {np.sqrt((miss(best.x) ** 2).mean()):.2f} px, distance {cam.dist:.1f} mm')
    cam.save(out / 'camera.json')
    trace.unwrap(photo, cam, trace.Finger(FIELD_R), (-7, 16), (-3, 3), px_per_mm=60).save(out / 'unwrapped.png')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
