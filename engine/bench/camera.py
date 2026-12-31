"""The photo's camera, found from the piece itself.

    cams = fit_ring(mask, 17.35, head_foot_px=(1160, 519), head_top_px=(1151, 350), ignore=boxes)
    cam = cams[0]; px, depth = cam.project(points); o, d = cam.rays(pixels)

A ring's band is a circle of a known size, so its outline fixes the camera. One outline has two readings (the ring tilted
towards the viewer or away, as a drawn wire cube flips), and the wrong one can match the outline better (rg230: 0.986
against 0.979). What settles it is which way the head stands in the photo, so that is asked for. Both readings come back,
best first; LOOK at the overlay (`band_over`) before trusting one. A flat piece is read with `facing`.

Where the outline does not show the finger hole (not cut out, seen nearly side-on, open because the band is partly hidden,
covered by the head) the band's edges are clicked on the photo and the outline is fitted together with the clicks:

    fit_ring(mask, 17.35, foot, top, ignore=boxes, inner_px=[...], outer_px=[...])

Pinhole model: camera space x right, y up, z towards the viewer; the piece's origin is `dist` mm in front of the lens.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, replace

import numba as nb
import numpy as np
from PIL import Image, ImageDraw
import preprocess

FIT_PX = 320                 # the outline is compared at this size first, then at FINE_PX
FINE_PX = 640
SEGMENTS = 120
MAX_LEAN_DEG = 30.0          # the head stands this far off the photo's direction: the flipped reading
MIN_OVERLAP = 0.95           # below this the camera is not found: a pixel would land in the wrong place
# measured on six ring forms, each spoiled as a first draft is (slab, head missing, 5 % wide), two views each:
MARKS_NEEDED = 6      # ... with this many marks all 60 cameras came out right (5 degrees, 0.3 mm) at overlaps .38 to .99
MARK_MISS = 0.065     # ... their mean miss was at most .055 of sqrt(piece px); a wrong camera's was .079 or more
MIN_CLICKS = 6               # a tilted circle has 5 unknowns; one more click shows a wrong one
MIN_INNER = 3                # fewer on the hole's edge: a large thin band and a small thick one look the same
SIDE_ON_DEG = 86.0           # leaning further, 2 px of click error moved the size by 7 % at an overlap of 0.995
CLICK_MM = 0.1               # how well a click lands on an edge: clicks this far off cost as much as CLICK_COST of overlap
CLICK_COST = 0.01
MIN_HOLE = 0.002             # share of the picture: less background than this is no finger hole
EDGE_SHARE = 0.01            # of the picture: the rim of a hole that a click's error can reach
REFINE_LENSES = (.4, 1.0, 2.2)       # times the lens distance that `refine` was given
START_BAND = (2.0, 1.3)      # mm, width and thickness that the search starts from
COMFORT_MAX = .5             # of the thickness: the deepest inner rounding that is tried
COMFORT_AT = (.95, .8, .5)   # where across half the width the rounded inner face is drawn
FAR_RIM, NEAR_RIM = 0, 7     # which of _band_loops are the rims of the finger hole
OUTLINE_POINTS = 400         # places on each edge of the photo's outline that `_trace` holds the band against
OUTLINE_FAR = .001           # of the picture: a place this far off the band's edge counts less and less (it is no band)
ALONG = .1                   # weight of how far along the head its foot was clicked, against how far beside its line
EDGE_PX = 6                  # `_polish` compares the pixels this near the outline


FAR_OFF = 10             # picture sizes: a camera on a crop can have its middle outside the crop, never this far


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
    marks: int | None = None                        # places marked by hand it was solved from; None: not from marks
    miss: float | None = None                       # their mean miss against the piece's size on the photo
    points: tuple = ()                              # the marks: (x, y, z mm on the form, u, v px) each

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

    def faults(self) -> list[str]:
        """What makes this no camera: a build may hand over any numbers, and a false scale blinds every check that uses it."""
        out = [f'camera {name} is {v}, not a finite number above 0'
               for name in ('focal', 'dist', 'width', 'height') if not (np.isfinite(v := getattr(self, name)) and v > 0)]
        out += [f'camera {name} is {v}, further than {FAR_OFF} pictures from the picture' for name, size in
                (('cx', self.width), ('cy', self.height)) if not abs(v := getattr(self, name)) <= FAR_OFF * size]
        rot = np.asarray(self.rot, float)
        if rot.shape != (3, 3) or not np.allclose(rot @ rot.T, np.eye(3), atol=1e-3) or np.linalg.det(rot) < 0:
            out.append('camera rot is not a rotation (three unit axes at right angles, right-handed)')
        if self.marks is not None and not (isinstance(self.marks, int) and self.marks >= 0):
            out.append(f'camera marks is {self.marks}, not a count')
        if self.miss is not None and not (np.isfinite(self.miss) and self.miss >= 0):
            out.append(f'camera miss is {self.miss}, not a distance')
        if self.points and not (np.asarray(self.points, float).shape == (len(self.points), 5) and np.isfinite(self.points).all()):
            out.append('camera points are not rows of x, y, z, u, v')
        return out

    def unproven(self) -> str | None:
        """Why nothing may be handed over through this camera, or None. One solved from marks needs MARKS_NEEDED of
        them, met within MARK_MISS; any other needs its own recorded score: `overlap`, or a flat camera's scale error."""
        if self.marks is not None:
            if self.marks < MARKS_NEEDED:
                return f'the camera was solved from {self.marks} marks, {MARKS_NEEDED} are needed: mark more places'
            if self.miss is not None and self.miss > MARK_MISS:
                return f"the camera misses its marks by {self.miss:.3f} of the piece's size, {MARK_MISS} allowed"
            return None
        if self.overlap is None and 'scale_error_pct' not in self.band:
            return ('the camera has no recorded score: keep the one it was fitted with, or record its overlap with the '
                    'photo (dataclasses.replace(cam, overlap=look.outline(photo, cam, metal)[\'overlap\']))')
        return None

    def to_dict(self) -> dict:
        return {'rot': np.asarray(self.rot).tolist(), 'dist': self.dist, 'focal': self.focal, 'cx': self.cx,
                'cy': self.cy, 'width': self.width, 'height': self.height, 'overlap': self.overlap, 'band': self.band,
                'marks': self.marks, 'miss': self.miss, 'points': [list(map(float, row)) for row in self.points]}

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
    im = preprocess.open_photo(photo)
    if 'A' not in im.getbands():
        raise ValueError('the photo has a background: cut the piece out first (engine/preprocess.py)')
    return np.asarray(im.getchannel('A')) > 128


def facing(size_px, mm_per_px: float, centre_px, tilt_deg=(0.0, 0.0), dist: float = 2000.0) -> Camera:
    """A piece photographed flat (pendant, earring, brooch): its face (+Z) towards the lens, turned by `tilt_deg`:
    leaning towards the photo's foot, then turned on its own upright (+Y stays upright in the photo). dist: mm to the
    lens; a near lens looks onto a long piece's far end at another angle than onto its middle (neck10010: 2 degrees on
    the head, 8 on the bit)."""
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
    p[9:12] vary once round; p[12] rounds the outside edges (0 = square, 1 = as round as they go); p[13], where given, is
    how deep the inner face is rounded, mm (comfort fit: the finger hole keeps its size at the middle). A model without
    either reads width, thickness and scale wrong."""
    th = np.linspace(0, 2 * np.pi, SEGMENTS + 1)
    first = np.stack([np.ones_like(th), np.cos(th), np.sin(th)])
    w, t = p[6:9] @ first / 2, p[9:12] @ first
    c = np.clip(p[12], 0, 1) * np.minimum(w, t)
    d = np.clip(p[13], 0, t - c) if len(p) > 13 else 0 * t           # how deep the inner face is rounded (comfort fit)
    side = [(w, d), (w, t - c), (w - c * (1 - np.sqrt(.5)), t - c * (1 - np.sqrt(.5))), (w - c, t)]
    inner = [(u * w, d * (1 - np.sqrt(1 - u * u))) for u in COMFORT_AT]
    section = ([(-y, h) for y, h in side] + [(y, h) for y, h in side[::-1]]
               + inner + [(0 * w, 0 * t)] + [(-y, h) for y, h in inner[::-1]])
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


@dataclass(frozen=True)
class _Clicks:
    """Places on the band's edges in the photo, px. inner: the rim of the finger hole on the side towards the viewer, a
    circle of the ordered size; outer: the band's outline against the background, on the outside. px_per_mm: the scale that
    their misses are read at; fixed, or a search would shrink every miss by enlarging the ring."""
    inner: np.ndarray
    outer: np.ndarray
    px_per_mm: float

    @classmethod
    def read(cls, inner_px, outer_px, bore_mm: float, thickness_mm: float | None,
             size: tuple[int, int]) -> _Clicks:
        inner, outer = (np.asarray(q, float).reshape(-1, 2) for q in (inner_px, outer_px))
        n = len(inner) + len(outer)
        if n and n < MIN_CLICKS:
            raise ValueError(f'{n} clicks on the band\'s edges, {MIN_CLICKS} are needed: add some, spread as far round as the band is seen')
        if n and len(inner) < MIN_INNER and thickness_mm is None:
            raise ValueError(f'{len(inner)} clicks on the finger hole\'s edge, {MIN_INNER} are needed to tell the size from the '
                             'thickness: add inner_px, or give the band\'s thickness_mm where no edge of the hole is seen')
        both = np.vstack([inner, outer])
        out = both[((both < 0) | (both >= size)).any(1)]
        if len(out):
            raise ValueError(f'clicks outside the photo of {size[0]} x {size[1]} px: {out.tolist()}; give them as (x, y)')
        return cls(inner, outer, np.ptp(both, axis=0).max() / bore_mm if n else 0.0)

    def __len__(self) -> int:
        return len(self.inner) + len(self.outer)

    def scaled(self, k: float) -> _Clicks:
        return _Clicks(self.inner * k, self.outer * k, self.px_per_mm * k)

    def miss(self, p, r_in: float) -> np.ndarray:
        """How far each click lies from the edge it was put on, mm."""
        cam = _camera(p, 0)
        loops = [cam.project(q)[0] for q in _band_loops(p, r_in)]
        out = [_to_line(self.inner, loops[NEAR_RIM])]
        if len(self.outer):
            from scipy.spatial import ConvexHull, QhullError
            q = np.concatenate(loops)
            try:
                hull = ConvexHull(q).vertices
                q = q[np.append(hull, hull[0])]
            except QhullError:      # a step of _polish that shrinks the band to a dot or a line has no outline to walk
                pass                # round: the clicks miss what is left of it, and the step is not taken
            out.append(_to_line(self.outer, q))
        return np.concatenate(out) / self.px_per_mm


def _to_line(points: np.ndarray, line: np.ndarray) -> np.ndarray:
    """Distance of each point to a drawn line."""
    a, d = line[:-1], np.diff(line, axis=0)
    q = points[:, None] - a
    t = np.clip((q * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-12), 0, 1)
    return np.linalg.norm(q - t[..., None] * d, axis=-1).min(1)


def _loss(p, r_in: float, target: np.ndarray, use: np.ndarray, clicks: _Clicks) -> float:
    return 1.0 - _overlap(p, r_in, target, use) + _click_cost(p, r_in, clicks) if _possible(p, r_in) else 2.0


def _click_cost(p, r_in: float, clicks: _Clicks) -> float:
    return CLICK_COST * float(np.mean((clicks.miss(p, r_in) / CLICK_MM) ** 2)) if len(clicks) else 0.0


def _possible(p, r_in: float) -> bool:
    w = p[6] + np.hypot(p[7], p[8]) * np.array([-1, 1])
    t = p[9] + np.hypot(p[10], p[11]) * np.array([-1, 1])
    return (min(w[0], t[0]) >= 0.4 and w[1] <= 25 and t[1] <= 8 and np.log(3 * r_in) < p[2] < np.log(3000) and p[3] > 0
            and 0 <= p[12] <= 1 and (len(p) < 14 or 0 <= p[13] <= COMFORT_MAX * p[9]) and abs(p[0]) <= np.pi / 2)       # past 90 degrees it is the other reading


def _overlap(p, r_in: float, target: np.ndarray, use: np.ndarray) -> float:
    m = _band_mask(p, r_in, target.shape[0])
    return (m & target & use).sum() / max(((m | target) & use).sum(), 1)


def _boxes(ignore, shape: tuple[int, int]) -> np.ndarray:
    skip = np.zeros(shape, bool)
    for box in ignore:
        x0, y0, x1, y1 = (max(int(q), 0) for q in box)          # a box may reach over the photo's edge
        if not skip[y0:y1, x0:x1].size:
            raise ValueError(f'ignore box {tuple(box)} covers nothing of the photo: give it as (left, top, right, bottom) in px')
        skip[y0:y1, x0:x1] = True
    return skip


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
    if n < 2 or sizes.max() < MIN_HOLE * target.size:
        raise ValueError('no finger hole in the outline: it is not cut out, the ring is seen side-on, or the band is hidden. '
                         f'Click {MIN_CLICKS} or more places on the band\'s edges: inner_px on the rim of the finger hole that is '
                         'nearer to you, outer_px on the band\'s outside against the background; box the rest with ignore')
    yy, xx = np.nonzero(lab == sizes.argmax())
    c = np.array([xx.mean(), yy.mean()]) - 1
    val, vec = np.linalg.eigh(np.cov(np.stack([xx, -yy])))
    minor, major = 2 * np.sqrt(val)
    return float(np.arccos(np.clip(minor / major, 0.05, 1))), float(np.arctan2(*vec[::-1, 0])), float(major / r_in), c


def _click_start(clicks: _Clicks, r_in: float, thickness_mm: float | None) -> np.ndarray:
    """The band that passes nearest to the clicks, from a lens far away. What they do not say stays near START_BAND."""
    from scipy.optimize import least_squares
    points = np.vstack([clicks.inner, clicks.outer])
    scale = clicks.px_per_mm
    first = np.array([START_BAND[0], thickness_mm or START_BAND[1]])
    hold = np.array([0.03, 0.03 if thickness_mm is None else 10.0])

    def band(x):
        return np.array([x[0], x[1], np.log(20 * r_in), scale * np.exp(x[2]), *(points.mean(0) + x[3:5] * scale),
                         x[5], 0, 0, x[6], 0, 0, 0.3])

    def miss(x):
        return np.concatenate([clicks.miss(band(x), r_in), hold * (x[5:7] - first)])
    # the clicks reach at most across a thick band's outside, and at least over half of the ring
    lo, hi = [0, -np.inf, -0.6, -np.inf, -np.inf, 0.5, 0.5], [np.pi / 2, np.inf, 0.7, np.inf, np.inf, 20, 7]
    runs = [least_squares(miss, [tilt, az, 0, 0, 0, *first], bounds=(lo, hi), x_scale=[.3, .3, .1, 1, 1, 1, .5])
            for tilt in (0.4, 0.9, 1.3, 1.5) for az in np.arange(0, 2 * np.pi, np.pi / 4)]
    return band(min(runs, key=lambda r: r.cost).x)


def _clear_hole(p, r_in: float, target: np.ndarray, use: np.ndarray) -> np.ndarray:
    """Where the outline is compared, less the clicked hole when no background shows in it: then it is either not cut out or
    closed by the band's far side, and the outline cannot say which."""
    rim = _camera(p, 0).project(_band_loops(p, r_in)[NEAR_RIM])[0]
    im = Image.new('1', target.shape)
    ImageDraw.Draw(im).polygon([tuple(q) for q in rim], fill=1)
    hole = np.asarray(im)
    open_px = (_middle_of(hole) & ~target).sum()
    return use if open_px > MIN_HOLE * target.size else use & ~hole


def _middle_of(hole: np.ndarray) -> np.ndarray:
    """Away from its edge: a click's error there is not background seen through the hole."""
    from scipy import ndimage as ndi
    return ndi.binary_erosion(hole, iterations=max(2, round(len(hole) * EDGE_SHARE)))


def _search(p, r_in, target, use, clicks: _Clicks, free: np.ndarray, rounds: int):
    from scipy.optimize import minimize
    n = target.shape[0] / FIT_PX
    step = np.array([.07, .07, .5, .03 * p[3], 4 * n, 4 * n, .5, .3, .3, .3, .2, .2, .3, .15])
    f = None

    def loss(x):
        q = p.copy()
        q[free] = x
        return _loss(q, r_in, target, use, clicks)
    for k in range(rounds):
        x = p[free]
        r = minimize(loss, x, method='Nelder-Mead',
                     options={'maxiter': 1500, 'initial_simplex': np.vstack([x, x + np.diag(step[free] / 2 ** k)]),
                              'xatol': 1e-4, 'fatol': 1e-6})
        p, f = p.copy(), r.fun
        p[free] = r.x
    return p, f


def _cover(p, r_in: float, size: int) -> np.ndarray:
    """_band_mask with each pixel's share of band, so that a small change of the band is a small change of the picture."""
    cam = _camera(p, size)
    loops = [2 * cam.project(q)[0] - .5 for q in _band_loops(p, r_in)]
    im = Image.new('L', (2 * size, 2 * size))
    draw = ImageDraw.Draw(im)
    for u, v in zip(loops, loops[1:] + loops[:1]):
        for i in range(SEGMENTS):
            draw.polygon([tuple(u[i]), tuple(u[i + 1]), tuple(v[i + 1]), tuple(v[i])], fill=255)
    return np.asarray(im.resize((size, size), Image.BOX), np.float32) / 255


def _polish(p, r_in: float, target: np.ndarray, use: np.ndarray, free: np.ndarray, clicks: _Clicks) -> np.ndarray:
    """Least squares on the pixels along the outline, and on the clicks where there are any. `_search` follows one number
    over all the unknowns and stops short: on a drawn ring it ended at an overlap of .973 where the true ring gives .992,
    its thickness 40 % off. That number counts whole pixels, so it has a shallow dip every few hundredths of a degree and
    a shift of the photo under a pixel moved which one it stopped in (head 0.6 or 1.2 degrees); here each pixel has its
    share of band, the clicks weigh what `_click_cost` gives them, and the answer moves with the photo."""
    from scipy import ndimage as ndi
    from scipy.optimize import least_squares
    want = ndi.gaussian_filter(target.astype(np.float32), 1.0)
    edge = ndi.binary_dilation(target, iterations=EDGE_PX) & ~ndi.binary_erosion(target, iterations=EDGE_PX) & use
    step = np.array([.004, .004, .05, .002 * p[3], .3, .3, .02, .02, .02, .015, .015, .015, .06, .02])[free]
    # a wrong pixel costs 1 / (pixels of the band) of overlap: the clicks' miss, on the same scale as `_click_cost`
    weigh = np.sqrt(CLICK_COST * target[use].sum() / len(clicks)) / CLICK_MM if len(clicks) else 0.0

    def res(x):
        q = p.copy()
        q[free] = x
        q[12:] = np.maximum(q[12:], 0)
        pixels = (ndi.gaussian_filter(_cover(q, r_in, target.shape[0]), 1.0) - want)[edge]
        return np.concatenate([pixels, weigh * clicks.miss(q, r_in)]) if len(clicks) else pixels

    def jac(x):
        return np.stack([(res(x + h) - res(x - h)) / (2 * h.sum()) for h in np.diag(step)], 1)
    best = None
    for comfort in (0.0, .2 * p[9]) if free[13] else (p[13],):    # comfort and thickness trade off: two starts
        q = p.copy()
        q[13] = comfort
        # soft_l1 sets the few pixels aside that no band explains; it would set a missed click aside just the same
        run = least_squares(res, q[free], jac=jac, max_nfev=60 if len(clicks) else 40, x_scale=step * 20,
                            **({} if len(clicks) else dict(loss='soft_l1', f_scale=.3)))
        if best is None or run.cost < best.cost:
            best = run
    q = p.copy()
    q[free] = best.x
    q[12] = np.clip(q[12], 0, 1)
    q[13] = np.clip(q[13], 0, COMFORT_MAX * q[9])
    return q


@dataclass(frozen=True)
class _Outline:
    """Where the photo's bare band ends, px of the photo: against the background outside, and round the finger hole."""
    outer: np.ndarray
    hole: np.ndarray
    size: int

    @classmethod
    def read(cls, mask: np.ndarray, skip: np.ndarray) -> _Outline:
        from scipy import ndimage as ndi
        from skimage import measure
        soft = ndi.gaussian_filter(np.pad(mask, 2).astype(np.float32), 1.0)
        far = ~ndi.binary_dilation(skip, iterations=3) if skip.any() else ~skip
        loops = [c[:, ::-1] - 2 for c in measure.find_contours(soft, .5)]
        area = [np.sum(c[:-1, 0] * c[1:, 1] - c[1:, 0] * c[:-1, 1]) / 2 for c in loops]          # holes run the other way
        outer = int(np.argmax(np.abs(area)))
        holes = [k for k in range(len(loops)) if area[k] * area[outer] < 0]
        out = []
        for c in (loops[outer], loops[max(holes, key=lambda k: abs(area[k]))]):
            x, y = np.clip(np.round(c).astype(int), 0, [[mask.shape[1] - 1, mask.shape[0] - 1]]).T
            c = c[far[y, x]]
            out.append(c[np.linspace(0, len(c) - 1, min(len(c), OUTLINE_POINTS)).astype(int)] if len(c) else c)
        return cls(*out, max(mask.shape))

    def miss(self, p, r_in: float) -> np.ndarray:
        """How far each place lies outside (+) or inside (-) the drawn band's edge, px. A band's outside is its convex
        hull's; the hole that is seen through it lies inside every circle of its inner face."""
        from scipy.spatial import ConvexHull
        cam = _camera(p, 0)
        loops = [cam.project(q)[0] for q in _band_loops(p, r_in)]
        q = np.concatenate(loops)
        inner = [loops[FAR_RIM], *loops[NEAR_RIM:]]
        return np.r_[_signed(self.outer, q[ConvexHull(q).vertices]), -np.max([_signed(self.hole, c[:-1]) for c in inner], 0)]


def _signed(points: np.ndarray, ring: np.ndarray) -> np.ndarray:
    """Distance of the points to a convex closed line given by its corners in order, negative inside it."""
    from scipy.spatial import cKDTree
    i = cKDTree(ring).query(points)[1]
    best = np.full(len(points), np.inf)
    for k in (i - 1, i):
        a, d = ring[k % len(ring)], ring[(k + 1) % len(ring)] - ring[k % len(ring)]
        t = np.clip(((points - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
        best = np.minimum(best, np.linalg.norm(points - a - t[:, None] * d, axis=1))
    e, m = np.roll(ring, -1, 0) - ring, ring.mean(0)
    turn = np.sign(np.sum(ring[:, 0] * np.roll(ring[:, 1], -1) - np.roll(ring[:, 0], -1) * ring[:, 1]))
    side = [(e[k % len(ring)] * (points - ring[k % len(ring)])[:, ::-1] * [1, -1]).sum(1) * turn for k in (i - 1, i)]
    return np.where(np.minimum(*side) >= 0, -best, best)


def _trace(p, r_in: float, outline: _Outline, free: np.ndarray) -> tuple[np.ndarray, float]:
    """(the band whose edge runs closest to the photo's outline, its mean cost), p in photo px. The share of pixels two
    outlines have in common hardly changes when a thin band is turned: on rg230 it was higher for the wrong reading, and on
    drawn bands of 1 mm it took the ring's mirror image for the ring in three of six. The distance tells them apart."""
    from scipy.optimize import least_squares
    far = OUTLINE_FAR * outline.size
    k = outline.size / FINE_PX
    scale = np.array([.004, .004, .05, .002 * p[3], .3 * k, .3 * k, .02, .02, .02, .015, .015, .015, .06, .02])[free]

    def full(x):
        q = p.copy()
        q[free] = x
        q[12] = np.clip(q[12], 0, 1)
        q[13] = np.clip(q[13], 0, COMFORT_MAX * q[9])
        return q
    best = None
    for comfort in (p[13], 0.0, .2 * p[9]) if free[13] else (p[13],):      # comfort and thickness trade off
        q = p.copy()
        q[13] = comfort
        run = least_squares(lambda x: outline.miss(full(x), r_in), q[free], x_scale=scale * 20, diff_step=1e-5,
                            loss='soft_l1', f_scale=far, max_nfev=60)
        if best is None or run.cost < best.cost:
            best = run
    return full(best.x), float(best.cost / len(best.fun)) / far ** 2


def _head_turn(cam: Camera, phase: float, r_out: float, foot_px, top_px) -> float:
    """`_head_phase` made better with both clicks: the turn whose head stands on the line through them. Where the head
    leaves the band near the photo's edge of it, a foot clicked a pixel off, or on the rim that hides the true foot, turned
    the head by ten degrees and more; the line of the head hardly minds. How far along that line the foot was clicked
    counts little, but decides where the head points at the viewer and has no line."""
    from scipy.optimize import minimize_scalar
    clicks = np.array([foot_px, top_px], float)

    def cost(turn):
        z = np.array([np.sin(turn), 0, np.cos(turn)])
        a, b = cam.project(np.stack([r_out * z, (r_out + 1) * z]))[0]
        u = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        off = clicks - a
        return np.sum((off @ [-u[1], u[0]]) ** 2) + (ALONG * (off[0] @ u)) ** 2
    around = phase + np.radians(np.arange(-45, 46, 3))
    best = around[np.argmin([cost(t) for t in around])]
    return float(minimize_scalar(cost, bounds=(best - .06, best + .06), method='bounded').x)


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


def _turned(rot: np.ndarray, shape: np.ndarray, turn: float) -> tuple[np.ndarray, np.ndarray]:
    """The same ring in the same photo with its coordinates turned about the finger: camera directions, band shape p[6:]."""
    c, s = np.cos(turn), np.sin(turn)
    k = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    return rot @ np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]), np.concatenate([k @ shape[:3], k @ shape[3:6], shape[6:]])


def fit_ring(mask: np.ndarray, bore_mm: float, head_foot_px, head_top_px, ignore=(), inner_px=(), outer_px=(),
             thickness_mm: float | None = None, accept_low: bool = False) -> list[Camera]:
    """Both cameras that a ring's outline allows, best first. mask: the piece (photo_mask); head_foot_px, head_top_px:
    where the head's middle leaves the band and where it ends, in photo pixels; ignore: (x0, y0, x1, y1) boxes round
    everything that is not plain band.

    Clicks, for a photo whose outline does not show the finger hole (at least 6, spread as far round as the band is seen):
    inner_px on the rim of the finger hole that is nearer to the viewer, outer_px on the band's outside against the
    background. thickness_mm: the band's known mean thickness, needed where no edge of the hole is seen or the ring is side-on.

    A first reading under MIN_OVERLAP is refused. accept_low: take it all the same, to look at it or to give it to
    `refine` on a build whose band alone does not fix the camera.

    Check `band['head_lean_deg']` (small), `band['compared']` (the share of the band that the
    outline was compared on) and `band['click_miss_mm']` (the worst click)."""
    mask = np.asarray(mask, bool)
    if thickness_mm is not None and not 0.4 <= thickness_mm <= 8:
        raise ValueError(f'thickness_mm {thickness_mm}: a band is 0.4 to 8 mm thick')
    clicks = _Clicks.read(inner_px, outer_px, bore_mm, thickness_mm, mask.shape[::-1])
    skip = _boxes(ignore, mask.shape)
    if not (mask & ~skip).any():
        raise ValueError('the ignore boxes cover the whole piece: leave the plain band outside them')
    r_in = bore_mm / 2
    # clicks say nothing of a comfort fit: a clicked band is fitted flat inside
    free = np.array([(k != 9 or thickness_mm is None) and (k != 13 or not len(clicks)) for k in range(14)])
    target, use, k = _square(mask, skip, FIT_PX)
    fine, fine_use, fine_k = _square(mask, skip, FINE_PX)
    near, fine_near = clicks.scaled(1 / k), clicks.scaled(1 / fine_k)
    if len(clicks):
        start = np.append(_click_start(near, r_in, thickness_mm), 0.0)
        if np.degrees(start[0]) > SIDE_ON_DEG and thickness_mm is None:
            raise ValueError(f'the ring is seen side-on (finger axis {np.degrees(start[0]):.0f} degrees off the line of sight): its size '
                             'and its thickness cannot be told apart. Give the band\'s thickness_mm, or use another photo')
        use = _clear_hole(start, r_in, target, use)
        start_fine = start.copy()
        start_fine[3:6] *= FINE_PX / FIT_PX
        fine_use = _clear_hole(start_fine, r_in, fine, fine_use)
    else:
        tilt, az, scale, c = _start(target, r_in)
        start = np.array([tilt, az, 0, scale, *c, START_BAND[0], 0, 0, thickness_mm or START_BAND[1], 0, 0, 0.3, 0.1])
    outline = None if len(clicks) else _Outline.read(mask, skip)
    # a pixel's number is its middle: in the picture made smaller all middles lie half a new pixel less half an old one off
    half = 0.0 if len(clicks) else (fine_k - 1) / 2
    out = []
    for flip in (0.0, np.pi):
        found = []
        for dist in (6 * r_in, 20 * r_in):
            p = start.copy()
            p[1:3] = start[1] + flip, np.log(dist)
            found.append(_search(p, r_in, target, use, near, free, 3))
        if outline is None:
            p = min(found, key=lambda q: q[1])[0].copy()
            p[3:6] *= FINE_PX / FIT_PX
            if _possible(q := _polish(p, r_in, fine, fine_use, free, fine_near), r_in):
                p, f = q, _loss(q, r_in, fine, fine_use, fine_near)      # not held against the pixel count: that is the jitter
            else:
                p, f = _search(p, r_in, fine, fine_use, fine_near, free, 2)
        else:
            traced = []
            for p, _ in found:
                p = p.copy()
                p[3:6] *= k
                p[4:6] += (k - 1) / 2
                q, f = _trace(p, r_in, outline, free)
                if _possible(q, r_in):
                    traced.append((f, q))
            if traced:
                f, p = min(traced, key=lambda q: q[0])
                p[4:6] -= half                                   # `_reading` puts it back
                p[3:6] /= fine_k
            else:                                                        # the outline is no band's: the pixels decide
                p = min(found, key=lambda q: q[1])[0].copy()
                p[3:6] *= FINE_PX / FIT_PX
                p, f = _search(p, r_in, fine, fine_use, fine_near, free, 2)
                f = np.inf
        out.append((f, _reading(p, r_in, fine, fine_use, fine_near, fine_k, mask.shape[::-1], head_foot_px, head_top_px, half)))
    cams = [cam for _, cam in sorted(out, key=lambda q: (not q[1].band['head_on_outer_face'],
                                                         q[1].band['head_lean_deg'] > MAX_LEAN_DEG, q[0]))]
    if cams[0].overlap < MIN_OVERLAP and not accept_low:
        raise ValueError(f'the best camera overlaps the outline {cams[0].overlap} of {MIN_OVERLAP}: the largest hole may not '
                         'be the finger hole, or something that is not plain band is in the outline. Box that with ignore, '
                         'or click inner_px and outer_px on the band (accept_low=True returns this camera to look at)')
    return cams


def _reading(p, r_in: float, target, use, clicks: _Clicks, k: float, size, foot_px, top_px, half: float = 0.0) -> Camera:
    """The camera in photo pixels (k: photo px per px of `target`, half: what its middles
    lie off) with +Z turned to the head, and what the band measures."""
    overlap, seen = _overlap(p, r_in, target, use), _band_mask(p, r_in, target.shape[0])
    if half:                                # `_band_mask` fills each pixel it touches: 5 % too much of a band 1 mm thin
        full = _cover(np.r_[p[:4], p[4:6] + .5, p[6:]], r_in, target.shape[0]) > .5             # it counts from the corner
        overlap = (full & target & use).sum() / max(((full | target) & use).sum(), 1)
    miss = clicks.miss(p, r_in) if len(clicks) else None
    p = p.copy()
    p[3:6] *= k
    p[4:6] += half
    plain = _camera(p, max(size))
    t = float(p[9] + np.hypot(p[10], p[11]))
    phase = _head_phase(plain, foot_px, r_in + t)
    # the lean is read with the turn that the foot alone gives: turned by both clicks, the mirror image leans little too
    lean = _lean_deg(replace(plain, rot=_turned(plain.rot, p[6:], phase or 0.0)[0]), r_in + t, foot_px, top_px)
    if phase is not None:
        phase = _head_turn(plain, phase, r_in + t, foot_px, top_px)
    rot, shape = _turned(plain.rot, p[6:], phase or 0.0)
    cam = Camera(rot, plain.dist, plain.focal, plain.cx, plain.cy, size[0], size[1],
                 round(float(overlap), 4))
    cam.band.update(width_mm=round(float(p[6]), 3), width_swing_mm=round(float(np.hypot(p[7], p[8])), 3),
                    thickness_mm=round(float(p[9]), 3), thickness_swing_mm=round(float(np.hypot(p[10], p[11])), 3),
                    edge_round=round(float(p[12]), 2), comfort_mm=round(float(p[13]), 3), head_on_outer_face=phase is not None,
                    head_lean_deg=round(lean, 1),
                    compared=round(float((seen & use).sum() / seen.sum()), 2),
                    shape=shape.round(4).tolist())
    if miss is not None:
        cam.band['click_miss_mm'] = round(float(miss.max()), 3)
    return cam


def band_over(photo, cam: Camera, bore_mm: float) -> Image.Image:
    """The fitted band's edges on the photo: green the finger hole's rim nearer to the viewer, yellow its far rim, red the
    outside edges. Green and red must run on the band's own edges."""
    from .trace import _photo
    im = _photo(photo)
    draw = ImageDraw.Draw(im)
    loops = _band_loops([0] * 6 + cam.band['shape'], bore_mm / 2)
    for loop, colour in ((loops[2], (230, 0, 0)), (loops[5], (230, 0, 0)), (loops[FAR_RIM], (240, 200, 0)), (loops[NEAR_RIM], (0, 170, 0))):
        draw.line([tuple(q) for q in cam.project(loop)[0]], fill=colour, width=max(2, im.width // 550))
    return im


# ---------------------------------------------------------------- a camera corrected on the build itself

@nb.njit(cache=False)
def _shadow(tri, height: int, width: int):
    """The pixels that the triangles (px) cover, their edges included."""
    out = np.zeros((height, width), np.bool_)
    for t in range(len(tri)):
        (ax, ay), (bx, by), (cx, cy) = tri[t]
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if not np.isfinite(area) or area == 0.0:
            continue
        x0, x1 = max(0, int(np.ceil(min(ax, bx, cx)))), min(width - 1, int(np.floor(max(ax, bx, cx))))
        for y in range(max(0, int(np.ceil(min(ay, by, cy)))), min(height - 1, int(np.floor(max(ay, by, cy)))) + 1):
            for x in range(x0, x1 + 1):
                if out[y, x]:
                    continue
                u = ((bx - x) * (cy - y) - (cx - x) * (by - y)) / area
                v = ((cx - x) * (ay - y) - (ax - x) * (cy - y)) / area
                out[y, x] = u >= 0 and v >= 0 and u + v <= 1
    return out


def refine(cam: Camera, mask: np.ndarray, mesh, width: int = 650) -> Camera:
    """The camera that lays the BUILD's outline best on the photo's: for a piece whose band alone does not fix it (split,
    crossed or covered bands). Turns, shifts and rescales `cam` a little and moves the lens nearer or farther: a head drawn
    from too far away looks 14 % too small on its band (ring021). Trace points are read through the camera, so
    build again with the result and look again. mesh: a coarse or simplified build (its faces are all drawn)."""
    from scipy.optimize import minimize
    from scipy.spatial.transform import Rotation

    def moved(q) -> Camera:
        rot = Rotation.from_rotvec(q[:3]).as_matrix() @ cam.rot
        lens = float(np.exp(q[6]))
        return Camera(rot, cam.dist * lens, cam.focal * lens * float(np.exp(q[3])), cam.cx + q[4], cam.cy + q[5], cam.width,
                      cam.height)

    def search(q, step, width: int) -> tuple[float, np.ndarray]:
        k = width / cam.width
        want = np.asarray(Image.fromarray(np.asarray(mask, bool)).resize((width, round(cam.height * k))))

        def miss(q) -> float:
            have = _shadow((moved(q).project(mesh.vertices)[0] * k)[mesh.faces], *want.shape)
            return 1.0 - (have & want).sum() / max((have | want).sum(), 1)
        got = minimize(miss, q, method='Nelder-Mead', options={'initial_simplex': np.vstack([q, q + np.diag(step)]),
                                                              'maxiter': 600, 'xatol': 1e-4, 'fatol': 1e-5})
        return float(got.fun), got.x

    # the lens is started at several distances: from one, the search trades it against the scale and stays where it is
    rough = [search(np.r_[np.zeros(6), np.log(lens)], (.03, .03, .03, .02, 20, 20, .1), width // 2) for lens in REFINE_LENSES]
    miss, q = search(min(rough, key=lambda r: r[0])[1], (.01, .01, .01, .007, 6, 6, .1), width)
    out = moved(q)
    return Camera(out.rot, out.dist, out.focal, out.cx, out.cy, out.width, out.height, round(1 - miss, 4),
                  dict(cam.band))
