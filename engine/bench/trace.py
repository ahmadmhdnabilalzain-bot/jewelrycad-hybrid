"""The photo flattened in mm, so that a scroll is traced where it really runs.

    img = unwrap(photo, cam, Finger(9.6), s=(-6, 6), v=(-2, 6))       # look at it, read points off its mm grid
    pts = to_chart(cam, Finger(9.6), [(1236, 248), ...])              # or trace straight on the photo's pixels

A chart is the surface that a head is laid out on: `Finger` (round the finger at a radius) or `Flat` (a plane). Its
coordinates are s, v in mm along the surface and h in mm above it. Trace the MIDDLE of a wire at the radius of the wire's
middle: read at another radius, the same pixel is another place (rg230: 0.5 mm of radius moved the outline 0.3 mm).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

BACKGROUND = (120, 170, 255)      # shows holes that go through the piece; a photo's own black or white would hide them


@dataclass(frozen=True)
class Finger:
    """s: mm of arc from the head (+Z) towards +X at radius r; v: mm along the finger (+Y); h: mm outwards."""
    r: float

    def place(self, s, v, h=0.0) -> np.ndarray:
        s, v, h = np.broadcast_arrays(*(np.asarray(q, float) for q in (s, v, h)))
        a = s / self.r
        return np.stack([(self.r + h) * np.sin(a), v, (self.r + h) * np.cos(a)], -1)

    def read(self, points) -> np.ndarray:
        p = np.asarray(points)
        return np.stack([np.arctan2(p[..., 0], p[..., 2]) * self.r, p[..., 1], np.hypot(p[..., 0], p[..., 2]) - self.r], -1)

    def hit(self, origin, dirs) -> np.ndarray:
        """Where rays first meet the surface; NaN where they pass it."""
        a = dirs[..., 0] ** 2 + dirs[..., 2] ** 2
        b = origin[0] * dirs[..., 0] + origin[2] * dirs[..., 2]
        disc = b * b - a * (origin[0] ** 2 + origin[2] ** 2 - self.r ** 2)
        with np.errstate(invalid='ignore'):
            return origin + dirs * ((-b - np.sqrt(disc)) / a)[..., None]

    def normal(self, s, v) -> np.ndarray:
        s = np.asarray(s, float) / self.r
        return np.stack([np.sin(s), np.zeros_like(s), np.cos(s)], -1)


@dataclass(frozen=True)
class Flat:
    """The plane at height z: s = X, v = Y, h = Z above it (a pendant, an earring, a brooch)."""
    z: float = 0.0

    def place(self, s, v, h=0.0) -> np.ndarray:
        s, v, h = np.broadcast_arrays(*(np.asarray(q, float) for q in (s, v, h)))
        return np.stack([s, v, self.z + h], -1)

    def read(self, points) -> np.ndarray:
        return np.asarray(points, float) - [0, 0, self.z]

    def hit(self, origin, dirs) -> np.ndarray:
        return origin + dirs * ((self.z - origin[2]) / dirs[..., 2])[..., None]

    def normal(self, s, v) -> np.ndarray:
        return np.broadcast_to([0.0, 0.0, 1.0], (*np.shape(s), 3))


@dataclass(frozen=True)
class Lifted:
    """A face of any height over X and Y to lay wires on (`wires.solid`; a true sphere is `patterns.Dome`): s = X, v = Y,
    h = Z above z + height(X, Y) (`straps.dome`). Trace on `Flat`: a photo of a flat-on piece shows X and Y."""
    z: float
    height: object

    def place(self, s, v, h=0.0) -> np.ndarray:
        s, v, h = np.broadcast_arrays(*(np.asarray(q, float) for q in (s, v, h)))
        return np.stack([s, v, self.z + self.height(s, v) + h], -1)

    def read(self, points) -> np.ndarray:
        p = np.asarray(points)
        return np.stack([p[..., 0], p[..., 1], p[..., 2] - self.z - self.height(p[..., 0], p[..., 1])], -1)

    def normal(self, s, v) -> np.ndarray:
        return np.broadcast_to([0.0, 0.0, 1.0], (*np.shape(s), 3))           # heights stand on +Z, as `place` lays them


def to_chart(cam, chart, pixels) -> np.ndarray:
    """Photo pixels → (s, v) mm on the chart. A pixel that misses the surface raises: it was not traced on the piece."""
    o, d = cam.rays(np.atleast_2d(pixels))
    p = chart.hit(o, d)
    if not np.isfinite(p).all():
        bad = np.atleast_2d(pixels)[~np.isfinite(p).all(-1)].tolist()
        raise ValueError(f'these pixels miss the surface: {bad}')
    return chart.read(p)[..., :2]


def _photo(photo) -> Image.Image:
    im = (photo if isinstance(photo, Image.Image) else Image.open(photo)).convert('RGBA')
    bg = Image.new('RGBA', im.size, (*BACKGROUND, 255))
    bg.alpha_composite(im)
    return bg.convert('RGB')


def _ruler(im: Image.Image, x, y, label) -> Image.Image:
    """Grid lines at the image positions x, y (value → px), each with its value."""
    d = ImageDraw.Draw(im)
    for val, px in x:
        d.line([(px, 0), (px, im.height)], fill=(0, 90, 255))
        d.text((px + 3, 2), label(val), fill=(255, 0, 0), font_size=18)
    for val, py in y:
        d.line([(0, py), (im.width, py)], fill=(0, 200, 0))
        d.text((3, py + 2), label(val), fill=(255, 0, 0), font_size=18)
    return im


def sampled(photo, px, order: int = 1) -> np.ndarray:
    """The photo's colours (.., 3) at pixels (.., 2). order: 1 = straight lines between pixels, 3 = smooth, for enlarging."""
    from scipy.ndimage import map_coordinates
    img = np.asarray(_photo(photo), float)
    out = [map_coordinates(img[..., k], [px[..., 1], px[..., 0]], order=order, mode='nearest') for k in range(3)]
    return np.clip(np.stack(out, -1), 0, 255).astype(np.uint8)


def mm_grid(im: Image.Image, s, v, px_per_mm: float, grid_mm: float) -> Image.Image:
    """Lines every `grid_mm` on a picture of s × v mm, +v up."""
    marks = [np.arange(np.ceil(a / grid_mm) * grid_mm, b, grid_mm) for a, b in (s, v)]
    return _ruler(im, [(m, (m - s[0]) * px_per_mm) for m in marks[0]], [(m, (v[1] - m) * px_per_mm) for m in marks[1]],
                  '{:g}'.format)


def unwrap(photo, cam, chart, s, v, px_per_mm: int = 100, grid_mm: float = 0.5) -> Image.Image:
    """The photo as seen square on to the chart, +v up, with a mm grid. What faces away from the lens is grey."""
    ss, vv = np.meshgrid(np.arange(*s, 1 / px_per_mm), np.arange(v[1], v[0], -1 / px_per_mm))
    p = chart.place(ss, vv)
    lens, _ = cam.rays(np.zeros(2))
    seen = ((lens - p) * chart.normal(ss, vv)).sum(-1) > 0
    out = sampled(photo, cam.project(p)[0])
    out[~seen] = 128
    return mm_grid(Image.fromarray(out), s, v, px_per_mm, grid_mm)


def zoom(photo, box, scale: int = 3, every: int = 40) -> Image.Image:
    """A part of the photo enlarged, with its own pixel numbers on a grid: read trace points off it."""
    x0, y0, x1, y1 = (int(q) for q in box)
    im = _photo(photo).crop((x0, y0, x1, y1)).resize(((x1 - x0) * scale, (y1 - y0) * scale), Image.BICUBIC)
    lines = [[(m, (m - a) * scale) for m in range(-(-a // every) * every, b, every)] for a, b in ((x0, x1), (y0, y1))]
    return _ruler(im, *lines, str)
