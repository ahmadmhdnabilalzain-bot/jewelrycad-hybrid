"""The photo's camera, found from the piece itself.

    cams = fit_ring(mask, 17.35, head_foot_px=(1160, 519), head_top_px=(1151, 350), ignore=boxes)
    cam = cams[0]; px, depth = cam.project(points); o, d = cam.rays(pixels)

A ring's band is a circle of a known size, so its outline fixes the camera. One outline has two readings (the ring tilted
towards the viewer or away, as a drawn wire cube flips), and the wrong one can match the outline better (rg230: 0.986
against 0.979). What settles it is which way the head stands in the photo, so that is asked for. Both readings come back,
best first; LOOK at the overlay (bench/look.py) before trusting one. A flat piece is read with `facing`.

Pinhole model: camera space x right, y up, z towards the viewer; the piece's origin is `dist` mm in front of the lens.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageDraw

FIT_PX = 320                 # the outline is compared at this size first, then at FINE_PX
FINE_PX = 640
SEGMENTS = 120
MAX_LEAN_DEG = 30.0          # the head stands this far off the photo's direction: the flipped reading
MIN_OVERLAP = 0.95           # below this the camera is not found: a pixel would land in the wrong place


@dataclass(frozen=True)
class Camera:
    """rot: rows are the camera's right, up and towards-viewer directions in piece coordinates."""
    rot: np.ndarray
    dist: float              # mm from the lens to the piece's origin
    focal: float             # px
    cx: float
    cy: float
    width: int               # px of the photo
    height: int
    overlap: float | None = None                    # outline of the fitted band against the photo (1 = exact)
    band: dict = field(default_factory=dict)        # the band the outline asks for: width and thickness, mm

    def project(self, points) -> tuple[np.ndarray, np.ndarray]:
        """Piece coordinates → (photo pixels, depth: larger is nearer the viewer)."""
        q = np.asarray(points, float) @ self.rot.T
        s = self.focal / (self.dist - q[..., 2])
        return np.stack([self.cx + q[..., 0] * s, self.cy - q[..., 1] * s], -1), q[..., 2]

    def rays(self, pixels) -> tuple[np.ndarray, np.ndarray]:
        """Photo pixels → (lens position, unit directions) in piece coordinates."""
        u = np.asarray(pixels, float)
        d = np.stack([(u[..., 0] - self.cx) / self.focal, (self.cy - u[..., 1]) / self.focal,
                      -np.ones(u.shape[:-1])], -1) @ self.rot
        return np.array([0, 0, self.dist]) @ self.rot, d / np.linalg.norm(d, axis=-1, keepdims=True)

    @property
    def px_per_mm(self) -> float:
        return self.focal / self.dist

    @property
    def towards_viewer(self) -> np.ndarray:
        return self.rot[2]

    def to_dict(self) -> dict:
        return {'rot': np.asarray(self.rot).tolist(), 'dist': self.dist, 'focal': self.focal, 'cx': self.cx,
                'cy': self.cy, 'width': self.width, 'height': self.height, 'overlap': self.overlap, 'band': self.band}

    def save(self, path) -> None:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=1)

    @classmethod
    def load(cls, path) -> Camera:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return cls(**{**d, 'rot': np.array(d['rot'])})


def photo_mask(photo) -> np.ndarray:
    """The piece in a cut-out photo (its alpha). A photo with a background goes through engine/preprocess.py first."""
    im = photo if isinstance(photo, Image.Image) else Image.open(photo)
    if 'A' not in im.getbands():
        raise ValueError('the photo has a background: cut the piece out first (engine/preprocess.py)')
    return np.asarray(im.getchannel('A')) > 128


def facing(size_px, mm_per_px: float, centre_px, tilt_deg=(0.0, 0.0), dist: float = 2000.0) -> Camera:
    """A piece photographed flat (pendant, earring, brooch): its face (+Z) towards the lens, turned by `tilt_deg`:
    leaning towards the photo's foot, then turned on its own upright (+Y stays upright in the photo). dist: mm to the lens; a near lens looks onto a long piece's far end at
    another angle than onto its middle (neck10010: 2 degrees on the head, 8 on the bit)."""
    from scipy.spatial.transform import Rotation
    rot = Rotation.from_euler('yx', tilt_deg[::-1], degrees=True).as_matrix()
    return Camera(rot, dist, dist / mm_per_px, float(centre_px[0]), float(centre_px[1]), int(size_px[0]), int(size_px[1]))


# ---------------------------------------------------------------- a ring's camera from its outline

def _rotation(tilt: float, az: float, phase: float) -> np.ndarray:
    """Finger axis (+Y) leaning `tilt` from the line of sight towards screen angle `az`; `phase` turns the ring on it."""
    y = np.array([np.sin(tilt) * np.cos(az), np.sin(tilt) * np.sin(az), np.cos(tilt)])
    z = np.array([-np.sin(az), np.cos(az), 0.0])
    z = z * np.cos(phase) + np.cross(y, z) * np.sin(phase)
    return np.stack([np.cross(y, z), y, z], 1)


def _band_loops(p, r_in: float) -> list[np.ndarray]:
    """The circles that a band's section draws round the finger, in order round the section. Width p[6:9] and thickness
    p[9:12] vary once round; p[12] rounds the outside edges (0 = square, 1 = as round as they go). A square model of a
    round-edged band reads its width and thickness wrong."""
    th = np.linspace(0, 2 * np.pi, SEGMENTS + 1)
    first = np.stack([np.ones_like(th), np.cos(th), np.sin(th)])
    w, t = p[6:9] @ first / 2, p[9:12] @ first
    c = np.clip(p[12], 0, 1) * np.minimum(w, t)
    side = [(w, 0 * t), (w, t - c), (w - c * (1 - np.sqrt(.5)), t - c * (1 - np.sqrt(.5))), (w - c, t)]
    section = [(-y, h) for y, h in side] + [(y, h) for y, h in side[::-1]]
    return [np.stack([(r_in + h) * np.cos(th), y, (r_in + h) * np.sin(th)], 1) for y, h in section]


def _camera(p, size: int, phase: float = 0.0, **kw) -> Camera:
    dist = float(np.exp(p[2]))
    return Camera(_rotation(p[0], p[1], phase), dist, float(p[3]) * dist, float(p[4]), float(p[5]), size, size, **kw)


def _band_mask(p, r_in: float, size: int) -> np.ndarray:
    cam = _camera(p, size)
    loops = [cam.project(q)[0] for q in _band_loops(p, r_in)]
    im = Image.new('1', (size, size))
    draw = ImageDraw.Draw(im)
    for u, v in zip(loops, loops[1:] + loops[:1]):
        for i in range(SEGMENTS):
            draw.polygon([tuple(u[i]), tuple(u[i + 1]), tuple(v[i + 1]), tuple(v[i])], fill=1)
    return np.asarray(im)


def _loss(p, r_in: float, target: np.ndarray, use: np.ndarray) -> float:
    w = p[6] + np.hypot(p[7], p[8]) * np.array([-1, 1])
    t = p[9] + np.hypot(p[10], p[11]) * np.array([-1, 1])
    if min(w[0], t[0]) < 0.4 or w[1] > 25 or t[1] > 8 or not np.log(3 * r_in) < p[2] < np.log(3000) or p[3] <= 0 or not 0 <= p[12] <= 1:
        return 2.0
    m = _band_mask(p, r_in, target.shape[0])
    return 1.0 - (m & target & use).sum() / max(((m | target) & use).sum(), 1)


def _square(mask: np.ndarray, ignore: np.ndarray, size: int) -> tuple[np.ndarray, np.ndarray, float]:
    n = max(mask.shape)
    out = []
    for m in (mask, ignore):
        sq = np.zeros((n, n), np.uint8)
        sq[:m.shape[0], :m.shape[1]] = m * 255
        out.append(np.asarray(Image.fromarray(sq).resize((size, size), Image.BOX)) > 127)
    return out[0], ~out[1], n / size


def _start(target: np.ndarray, r_in: float) -> tuple[float, float, float, np.ndarray]:
    """(tilt, screen angle, px per mm, centre) from the finger hole: the largest hole of the outline, an ellipse."""
    from scipy import ndimage as ndi
    lab, n = ndi.label(~np.pad(target, 1, constant_values=False))
    sizes = np.bincount(lab.ravel())
    sizes[[0, lab[0, 0]]] = 0
    if n < 2 or sizes.max() < 0.002 * target.size:
        raise ValueError('no finger hole in the outline: the ring is seen side-on, or its hole is not cut out')
    yy, xx = np.nonzero(lab == sizes.argmax())
    c = np.array([xx.mean(), yy.mean()]) - 1
    val, vec = np.linalg.eigh(np.cov(np.stack([xx, -yy])))
    minor, major = 2 * np.sqrt(val)
    return float(np.arccos(np.clip(minor / major, 0.05, 1))), float(np.arctan2(*vec[::-1, 0])), float(major / r_in), c


def _search(p, r_in, target, use, rounds: int):
    from scipy.optimize import minimize
    n = target.shape[0] / FIT_PX
    step = np.array([.07, .07, .5, .03 * p[3], 4 * n, 4 * n, .5, .3, .3, .3, .2, .2, .3])
    f = None
    for k in range(rounds):
        sim = np.vstack([p, p + np.diag(step / 2 ** k)])
        r = minimize(_loss, p, (r_in, target, use), 'Nelder-Mead',
                     options={'maxiter': 1500, 'initial_simplex': sim, 'xatol': 1e-4, 'fatol': 1e-6})
        p, f = r.x, r.fun
    return p, f


def _head_phase(cam: Camera, foot_px, r_out: float) -> float | None:
    """The turn that brings +Z under `foot_px` on the band's OUTER face; None: there that face looks away."""
    o, d = cam.rays(np.asarray(foot_px, float))
    a, b, c = d[0] ** 2 + d[2] ** 2, o[0] * d[0] + o[2] * d[2], o[0] ** 2 + o[2] ** 2 - r_out ** 2
    disc = b * b - a * c
    if disc < 0:                      # the head stands past the band's edge: the nearest place on it
        q = o - d * (o @ d)
        return float(np.arctan2(q[0], q[2]))
    q = o + d * (-b - np.sqrt(disc)) / a
    n = np.array([q[0], 0, q[2]]) / r_out
    return float(np.arctan2(n[0], n[2])) if n @ (o - q) > 0 else None


def _lean_deg(cam: Camera, r_out: float, foot_px, top_px) -> float:
    """Angle in the photo between the way the head stands and the way this camera says it stands."""
    a, b = cam.project(np.array([[0, 0, r_out], [0, 0, r_out + 1]]))[0]
    u, v = b - a, np.subtract(top_px, foot_px)
    return float(np.degrees(np.arccos(np.clip(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9), -1, 1))))


def fit_ring(mask: np.ndarray, bore_mm: float, head_foot_px, head_top_px, ignore=()) -> list[Camera]:
    """Both cameras that a ring's outline allows, best first. mask: the piece (photo_mask); head_foot_px, head_top_px:
    where the head's middle leaves the band and where it ends, in photo pixels; ignore: (x0, y0, x1, y1) boxes round
    everything that is not plain band. Check `overlap` against MIN_OVERLAP and `band['head_lean_deg']` (small)."""
    mask = np.asarray(mask, bool)
    skip = np.zeros_like(mask)
    for x0, y0, x1, y1 in ignore:
        skip[int(y0):int(y1), int(x0):int(x1)] = True
    r_in = bore_mm / 2
    target, use, _ = _square(mask, skip, FIT_PX)
    tilt, az, scale, c = _start(target, r_in)
    out = []
    for flip in (0.0, np.pi):
        best = None
        for dist in (6 * r_in, 20 * r_in):
            p = np.array([tilt, az + flip, np.log(dist), scale, *c, 2.0, 0, 0, 1.3, 0, 0, 0.3])
            r = _search(p, r_in, target, use, 3)
            best = r if best is None or r[1] < best[1] else best
        fine, fine_use, k = _square(mask, skip, FINE_PX)
        p = best[0].copy()
        p[3:6] *= FINE_PX / FIT_PX
        p, f = _search(p, r_in, fine, fine_use, 2)
        p[3:6] *= k
        plain = _camera(p, max(mask.shape))
        t = float(p[9] + np.hypot(p[10], p[11]))
        phase = _head_phase(plain, head_foot_px, r_in + t)
        turn = phase or 0.0
        rot = plain.rot @ np.array([[np.cos(turn), 0, np.sin(turn)], [0, 1, 0], [-np.sin(turn), 0, np.cos(turn)]])
        cam = Camera(rot, plain.dist, plain.focal, plain.cx, plain.cy, mask.shape[1], mask.shape[0], round(1 - float(f), 4))
        cam.band.update(width_mm=round(float(p[6]), 3), width_swing_mm=round(float(np.hypot(p[7], p[8])), 3),
                        thickness_mm=round(float(p[9]), 3), thickness_swing_mm=round(float(np.hypot(p[10], p[11])), 3), edge_round=round(float(p[12]), 2),
                        head_on_outer_face=phase is not None,
                        head_lean_deg=round(_lean_deg(cam, r_in + t, head_foot_px, head_top_px), 1))
        out.append(cam)
    return sorted(out, key=lambda q: (not q.band['head_on_outer_face'], q.band['head_lean_deg'] > MAX_LEAN_DEG,
                                      -q.overlap))
