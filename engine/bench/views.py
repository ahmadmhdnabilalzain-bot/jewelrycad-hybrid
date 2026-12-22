"""Several photos of one piece solved together: the cameras and the piece's own dimensions from the same clicks.

    def places(p):                       # p: the unknown dimensions, mm; name -> place in the piece's frame
        a, c, top = p
        return {'right': (a, 0, top), 'near': (0, -c, top), ...}
    views = {'front': View(1140, 893, {'right': (955, 530), ...}, towards=(0, .4, 1), right=(1, 0, 0)), ...}
    p, cams, miss = fit_views(places, [12, 10, 12], views, priors=lambda p: [(2 * p[1] - 23) / .5])

For a museum piece: no single photo gives its sizes, the catalogue gives only the overall box, and the ring hole is
half hidden. Name the same places (knob tops, corners, the nose) on every view that shows them, and state what the
catalogue knows as `priors` (each entry: how far off, in units of the doubt). 5 places a view at least; the more views
share a place, the better its depth. LOOK at the miss of each view: one wrong click shows there.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from .camera import Camera

CLICK = 0.015          # of the photo's width: how well a place is clicked
LENS_MM = 250.0        # the usual working distance of a museum's macro shot, and how loosely it is held
LENS_DOUBT = 0.7       # in log units
CENTRE_DOUBT = 0.1     # of the photo: the lens's middle may sit this far off the picture's (a cropped photo)
MIN_PLACES = 5


@dataclass(frozen=True)
class View:
    """px: place name -> (x, y) pixel. towards: rough direction from the piece to the lens; right: the piece
    direction that runs to the right in the photo (both in the piece's frame)."""
    width: int
    height: int
    px: dict
    towards: tuple
    right: tuple

    def start(self) -> np.ndarray:
        w = np.asarray(self.towards, float) / np.linalg.norm(self.towards)
        r = np.asarray(self.right, float)
        r = r - (r @ w) * w
        r /= np.linalg.norm(r)
        return np.stack([r, np.cross(w, r), w])


def _camera(view: View, x) -> Camera:
    return Camera(Rotation.from_rotvec(x[:3]).as_matrix() @ view.start(), float(np.exp(x[3])), float(np.exp(x[4])),
                  float(x[5]), float(x[6]), view.width, view.height)


def fit_views(places, start, views: dict[str, View], priors=None) -> tuple[np.ndarray, dict, dict]:
    """(dimensions, {view: Camera}, {view: {place: miss in mm}}). places(p) -> {name: (x, y, z)}."""
    start = np.asarray(start, float)
    known = places(start)
    for name, v in views.items():
        if unknown := sorted(set(v.px) - set(known)):
            raise ValueError(f'view {name}: no place named {", ".join(unknown)}')
        if len(v.px) < MIN_PLACES:
            raise ValueError(f'view {name}: {len(v.px)} places, a camera needs {MIN_PLACES} or more')
    x0 = list(start)
    for v in views.values():
        px = np.array(list(v.px.values()), float)
        mm = np.array([known[k] for k in v.px], float)
        scale = np.linalg.norm(px - px.mean(0), axis=1).mean() / np.linalg.norm(mm - mm.mean(0), axis=1).mean()
        x0 += [0, 0, 0, np.log(LENS_MM), np.log(scale * LENS_MM), v.width / 2, v.height / 2]

    def miss(z):
        p = z[:len(start)]
        at, out = places(p), []
        for i, v in enumerate(views.values()):
            x = z[len(start) + 7 * i:len(start) + 7 * i + 7]
            got = _camera(v, x).project(np.array([at[k] for k in v.px], float))[0]
            out += list(((got - np.array(list(v.px.values()), float)) / (v.width * CLICK)).ravel())
            out += [(x[3] - np.log(LENS_MM)) / LENS_DOUBT, (x[5] - v.width / 2) / (v.width * CENTRE_DOUBT),
                    (x[6] - v.height / 2) / (v.height * CENTRE_DOUBT)]
        return np.array(out + list(priors(p) if priors else ()))

    sol = least_squares(miss, np.array(x0, float), loss='soft_l1')
    p = sol.x[:len(start)]
    at, cams, off = places(p), {}, {}
    for i, (name, v) in enumerate(views.items()):
        cam = cams[name] = _camera(v, sol.x[len(start) + 7 * i:len(start) + 7 * i + 7])
        off[name] = {k: round(float(np.linalg.norm(cam.project(at[k])[0] - px) / cam.px_per_mm), 2) for k, px in v.px.items()}
    return p, cams, off
