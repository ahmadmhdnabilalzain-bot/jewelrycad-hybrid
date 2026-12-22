"""A stone's size, tilt and seat direction from points clicked on its girdle (or the rim of its bezel) in the photo.

    m = measure_stone(cam, clicks, on=Finger(10.2))                          # round; 8 clicks round the girdle
    m = measure_stone(cam, clicks, on=Flat(0), wall_mm=0.4)                  # the clicks are on a bezel's outer rim
    m = measure_stone(cam, Ellipse((812, 440), 96, 71, 30), on=Flat(0))      # an ellipse laid over the girdle
    m = measure_stone(cam, clicks, on=Flat(0), shape='oval')
    m.size_mm, m.raw_mm, m.best.normal, m.best.tilt_deg, m.ambiguous

One picture gives a direction for every pixel but no distance, so `on` says where the stone's middle sits: a chart of
bench/trace.py at the girdle's height (`Finger(r)`, `Flat(z)`). 1 % of error in that distance is 1 % in the size.

A round girdle is a circle; its outline is an ellipse that fits TWO circles, tipped one way or the other from the line
of sight. Both come back. The first is the one that leans less from the chart's surface, because a stone is set facing
out of the metal; `ambiguous` says that the two lean alike, so the photo has to be looked at.

The outline of an oval or a fancy stone cannot tell its tilt from its own proportions: it is read in the chart's tangent
plane (or in the plane of `normal`), one reading. Click the extreme points of a fancy stone: its corners and tips.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from shapely.geometry import MultiPoint

import inlays
import recommend

from .camera import Camera

AMBIGUOUS_DEG = 10.0         # the two readings lean from the surface within this of each other
MAX_GAP_DEG = 180.0          # the clicks round a girdle leave no larger gap
MISFIT_PX, MISFIT_REL = 2.0, 0.08    # allowed rms off the ellipse: px, or share of the minor radius


@dataclass(frozen=True)
class Ellipse:
    """An ellipse laid over the girdle: full axis lengths in photo pixels, `angle_deg` of the major axis anticlockwise
    from the photo's right."""
    centre_px: tuple[float, float]
    major_px: float
    minor_px: float
    angle_deg: float

    def points(self, n: int = 64) -> np.ndarray:
        t = np.linspace(0, 2 * np.pi, n, endpoint=False)
        a = np.radians(self.angle_deg)
        x, y = self.major_px / 2 * np.cos(t), self.minor_px / 2 * np.sin(t)
        return np.stack([self.centre_px[0] + x * np.cos(a) - y * np.sin(a),
                         self.centre_px[1] - x * np.sin(a) - y * np.cos(a)], 1)


@dataclass(frozen=True)
class Reading:
    """One pose of what was clicked (the girdle, or the bezel rim), in piece coordinates."""
    centre: np.ndarray       # mm
    normal: np.ndarray       # unit: the way the seat faces
    length_mm: float
    width_mm: float
    tilt_deg: float          # between `normal` and the line of sight
    lean_deg: float          # between `normal` and the chart's surface normal


@dataclass(frozen=True)
class StoneMeasure:
    shape: str
    size_mm: tuple[float, float]     # (length, width) of the stone, snapped to what the trade stocks
    raw_mm: tuple[float, float]      # as measured (the bezel wall taken off), before snapping
    calibrated: bool                 # False: outside the calibrated sizes, a custom cut
    rule: str                        # how size_mm was chosen
    readings: tuple[Reading, ...]    # the chosen one first
    fit_rms_px: float | None         # the clicks off their ellipse; None for a fancy outline

    @property
    def best(self) -> Reading:
        return self.readings[0]

    @property
    def ambiguous(self) -> bool:
        a = self.readings
        return (len(a) > 1 and abs(a[0].lean_deg - a[1].lean_deg) < AMBIGUOUS_DEG
                and _angle(a[0].normal, a[1].normal) > AMBIGUOUS_DEG)


def _angle(a, b) -> float:
    return float(np.degrees(np.arccos(np.clip(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)), -1, 1))))


def _fit_conic(p: np.ndarray) -> tuple[np.ndarray, np.ndarray, float] | None:
    """(centre, (major, minor) radii, angle of the major axis) of the least-squares ellipse (Halir & Flusser 1998, which
    cannot return a hyperbola); None: the points lie on a line."""
    mid = p.mean(0)
    k = np.abs(p - mid).max()
    x, y = ((p - mid) / k).T
    d1, d2 = np.stack([x * x, x * y, y * y], 1), np.stack([x, y, np.ones_like(x)], 1)
    s2 = d1.T @ d2
    try:
        t = -np.linalg.solve(d2.T @ d2, s2.T)
    except np.linalg.LinAlgError:
        return None
    _, v = np.linalg.eig(np.linalg.solve([[0, 0, 2], [0, -1, 0], [2, 0, 0]], d1.T @ d1 + s2 @ t))
    v = v.real[:, 4 * v.real[0] * v.real[2] - v.real[1] ** 2 > 0]
    if not v.size:
        return None
    a, b, c = v[:, 0]
    dd, e, f = t @ v[:, 0]
    q = np.array([[a, b / 2], [b / 2, c]])
    centre = np.linalg.solve(2 * q, [-dd, -e])
    lam, vec = np.linalg.eigh(q)
    r2 = (centre @ q @ centre - f) / lam
    if not (r2 > 0).all():
        return None
    r = np.sqrt(r2)
    i = int(r.argmax())
    return centre * k + mid, r[[i, 1 - i]] * k, float(np.arctan2(vec[1, i], vec[0, i]))


def fit_outline(pixels) -> tuple[Ellipse, float]:
    """The ellipse through clicks that go round a girdle, and their rms distance from it in px."""
    p = np.asarray(pixels, float)
    if len(p) < 5:
        raise ValueError(f'{len(p)} points: an ellipse needs 5, click 8 spread round the girdle')
    fit = _fit_conic(p)
    if fit is None:
        raise ValueError('no ellipse goes through these points: click 8 spread round the girdle')
    centre, (a, b), th = fit
    at = np.sort(np.arctan2(*(p - centre).T[::-1]))
    gap = np.degrees(np.diff(at, append=at[0] + 2 * np.pi).max())
    if gap > MAX_GAP_DEG:
        raise ValueError(f'the points leave {gap:.0f} deg of the girdle unclicked: click on the far side too')
    out = Ellipse((float(centre[0]), float(centre[1])), float(2 * a), float(2 * b), float(-np.degrees(th)))
    curve = out.points(1440)
    rms = float(np.sqrt(np.mean(((p[:, None] - curve) ** 2).sum(-1).min(1))))
    limit = max(MISFIT_PX, MISFIT_REL * b)
    if rms > limit:
        raise ValueError(f'the points are {rms:.1f} px rms off an ellipse (limit {limit:.1f}): zoom in '
                         '(trace.zoom) and click the girdle again, or give the shape of a fancy stone')
    return out, rms


def _rays(cam: Camera, pixels) -> np.ndarray:
    """Pixels → directions in camera space (x right, y up, z towards the viewer), z = -1."""
    u = np.asarray(pixels, float)
    return np.stack([(u[..., 0] - cam.cx) / cam.focal, (cam.cy - u[..., 1]) / cam.focal, -np.ones(u.shape[:-1])], -1)


def circle_poses(cam: Camera, outline: Ellipse) -> list[tuple[np.ndarray, np.ndarray, float]]:
    """The two circles that are seen as this ellipse: (normal towards the lens, centre, radius) in camera space, lens at
    the origin, for a circle whose plane passes 1 mm from the lens. Scale both together for another distance."""
    d = _rays(cam, outline.points())
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    x, y, z = d.T
    c = np.linalg.svd(np.stack([x * x, y * y, z * z, x * y, x * z, y * z], 1))[2][-1]
    q = np.array([[c[0], c[3] / 2, c[4] / 2], [c[3] / 2, c[1], c[5] / 2], [c[4] / 2, c[5] / 2, c[2]]])
    w, v = np.linalg.eigh(q)
    if (w > 0).sum() == 1:
        w, v = np.linalg.eigh(-q)
    l3, l2, l1 = w
    e1 = v[:, 2] * np.sqrt(max(l1 - l2, 0) / (l1 - l3))
    e3 = v[:, 0] * np.sqrt(max(l2 - l3, 0) / (l1 - l3))
    middle = _rays(cam, outline.centre_px)
    if e3 @ middle > 0:
        e3 = -e3
    out = []
    for n in (e3 + e1, e3 - e1):
        p = d / -(d @ n)[:, None]
        a = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
        a /= np.linalg.norm(a)
        b = np.cross(n, a)
        s, t = (p + n) @ a, (p + n) @ b
        sol = np.linalg.lstsq(np.stack([2 * s, 2 * t, np.ones_like(s)], 1), s * s + t * t, rcond=None)[0]
        out.append((n, -n + sol[0] * a + sol[1] * b, float(np.sqrt(sol[2] + sol[0] ** 2 + sol[1] ** 2))))
    return out


def _surface_hit(cam: Camera, chart, direction) -> tuple[np.ndarray, np.ndarray]:
    """Where the ray from the lens (direction in piece coords) meets the chart: (point, the chart's normal there)."""
    lens = cam.rays(np.zeros(2))[0]
    p = chart.hit(lens, direction / np.linalg.norm(direction))
    if not np.isfinite(p).all():
        raise ValueError(f'the stone\'s middle misses the chart {chart}: use a chart that reaches under the stone')
    s, v = chart.read(p)[:2]
    return p, np.asarray(chart.normal(s, v), float)


def _reading(cam: Camera, centre, normal, length, width, surface_normal) -> Reading:
    lens = cam.rays(np.zeros(2))[0]
    return Reading(centre, normal, float(length), float(width), _angle(normal, lens - centre),
                   _angle(normal, surface_normal))


def _circle_readings(cam: Camera, outline: Ellipse, chart) -> list[Reading]:
    """Both poses of a round girdle, each with its centre on the chart; the one nearer the surface's normal first."""
    out = []
    for n, c, r in circle_poses(cam, outline):
        p, surface = _surface_hit(cam, chart, c @ cam.rot)
        k = np.linalg.norm(p - cam.rays(np.zeros(2))[0]) / np.linalg.norm(c)
        out.append(_reading(cam, p, n @ cam.rot, 2 * r * k, 2 * r * k, surface))
    return sorted(out, key=lambda q: q.lean_deg)


def _plane_reading(cam: Camera, pixels, chart, shape: str, normal) -> Reading:
    """The clicks laid on the plane through the stone's middle: the chart's tangent plane, or the one with `normal`."""
    lens, rays = cam.rays(np.asarray(pixels, float))
    middle, surface = _surface_hit(cam, chart, cam.rays(np.mean(pixels, axis=0))[1])
    n = surface if normal is None else np.asarray(normal, float) / np.linalg.norm(normal)
    facing_lens = rays @ n
    if (facing_lens > -0.05).any():
        raise ValueError('the stone\'s plane is seen edge-on or from behind: give its `normal`, '
                         'or measure from a photo that sees its face')
    pts = lens + rays * (((middle - lens) @ n) / facing_lens)[:, None]
    a = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
    a /= np.linalg.norm(a)
    flat = (pts - middle) @ np.stack([a, np.cross(n, a)], 1)
    if shape in ('round', 'oval'):
        e = fit_outline(flat * 1000)[0]           # in thousandths of a mm, so that the px limits do not bite
        length, width = e.major_px / 1000, e.minor_px / 1000
        if shape == 'round':
            length = width = (length + width) / 2
    else:
        box = np.asarray(MultiPoint(flat).minimum_rotated_rectangle.exterior.coords)
        width, length = sorted(np.linalg.norm(np.diff(box[:3], axis=0), axis=1))
    return _reading(cam, middle, n, length, width, surface)


def _snap(shape: str, length: float, width: float, colourless: bool) -> tuple[tuple[float, float], bool, str]:
    if shape == 'round':
        s = recommend.snap_stone(shape, width, colourless)
        return (s['length'], s['width']), s['calibrated'], f"{s['rule']} ({s['source']})"
    size = inlays.snap_size(shape, length, width)
    reached = recommend.calibrated_reach(shape, width)
    return size, reached, (f'nearest calibrated {shape} size by length and width (inlays.snap_size)' if reached else
                           f'custom cut: outside the calibrated {shape} sizes, measured size kept')


def measure_stone(cam: Camera, outline, on, shape: str = 'round', wall_mm: float = 0.0, normal=None,
                  colourless: bool = True) -> StoneMeasure:
    """outline: clicked pixels (n × 2) or an Ellipse. on: the chart under the stone's middle. wall_mm: the bezel's wall
    when the clicks are on its OUTER rim (0: they are on the girdle). normal: the seat's direction if it is known."""
    if shape not in recommend.calibrated_table():
        raise ValueError(f'no calibrated sizes for a {shape!r} stone; known: {sorted(recommend.calibrated_table())}')
    ellipse, pixels, rms = None, None, None
    if isinstance(outline, Ellipse):
        if shape not in ('round', 'oval'):
            raise ValueError(f'an ellipse cannot outline a {shape} stone: click its corners and tips')
        ellipse, pixels = outline, outline.points(16)
    else:
        pixels = np.asarray(outline, float)
        if shape in ('round', 'oval'):
            ellipse, rms = fit_outline(pixels)
            pixels = ellipse.points(16)
        elif len(pixels) < 4:
            raise ValueError(f'{len(pixels)} points: click every corner and tip of the {shape} stone, 4 or more')
    if shape == 'round' and normal is None:
        readings = _circle_readings(cam, ellipse, on)
    else:
        readings = [_plane_reading(cam, pixels, on, shape, normal)]
    length, width = (v - 2 * wall_mm for v in (readings[0].length_mm, readings[0].width_mm))
    if width <= 0:
        raise ValueError(f'wall_mm {wall_mm} leaves no stone inside a rim {readings[0].width_mm:.2f} mm wide')
    size, calibrated, rule = _snap(shape, length, width, colourless)
    return StoneMeasure(shape, size, (round(length, 3), round(width, 3)), calibrated, rule, tuple(readings),
                        None if rms is None else round(rms, 2))
