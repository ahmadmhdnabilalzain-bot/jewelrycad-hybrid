"""What the photo's camera sees of a built field of stones, for `stones_compare` and `stones_ground`: the metal nearest to the
lens at every pixel, and every stone's girdle as an ellipse of the picture. Nothing is searched for: it is projected."""
from __future__ import annotations

from dataclasses import dataclass

import numba as nb
import numpy as np
import trimesh
from shapely import contains_xy
from shapely.geometry import Polygon

from .camera import Camera

IN_SIGHT = 0.5               # least share of a girdle that no metal hides: beads bite a stone's edge, a petal covers it
CLEARANCE_MM = 0.02          # metal nearer to the lens than the girdle by more than this hides it


@dataclass(frozen=True)
class Stones:
    """The stones of one side as the picture shows them. short: short over long axis. turn: of the long axis, radians."""
    at: np.ndarray           # (n, 2) px
    long_px: np.ndarray
    short: np.ndarray
    turn: np.ndarray

    def __len__(self) -> int:
        return len(self.at)

    def take(self, which) -> Stones:
        return Stones(self.at[which], self.long_px[which], self.short[which], self.turn[which])


@nb.njit(cache=True)
def nearest_face(uvz, faces, x0, y0, w, h):
    """(depth, face) of the metal nearest to the lens at every pixel's middle of a window, -inf and -1 where there is none."""
    out, face = np.full((h, w), -np.inf), np.full((h, w), -1)
    for k in range(len(faces)):
        f = faces[k]
        a, b, c = uvz[f[0]], uvz[f[1]], uvz[f[2]]
        i0 = max(int(np.ceil(min(a[0], b[0], c[0]) - x0 - .5)), 0)
        i1 = min(int(np.floor(max(a[0], b[0], c[0]) - x0 - .5)), w - 1)
        j0 = max(int(np.ceil(min(a[1], b[1], c[1]) - y0 - .5)), 0)
        j1 = min(int(np.floor(max(a[1], b[1], c[1]) - y0 - .5)), h - 1)
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if i0 > i1 or j0 > j1 or area == 0:
            continue
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                x, y = i + x0 + .5, j + y0 + .5
                p = ((b[0] - x) * (c[1] - y) - (b[1] - y) * (c[0] - x)) / area
                q = ((c[0] - x) * (a[1] - y) - (c[1] - y) * (a[0] - x)) / area
                depth = p * a[2] + q * b[2] + (1 - p - q) * c[2]
                if p >= 0 and q >= 0 and p + q <= 1 and depth > out[j, i]:
                    out[j, i], face[j, i] = depth, k
    return out, face


def nearest(uvz, faces, x0, y0, w, h) -> np.ndarray:
    """The depth of `nearest_face` alone."""
    return nearest_face(uvz, faces, x0, y0, w, h)[0]


def girdles(stones, cam: Camera) -> tuple[Stones, np.ndarray]:
    """Every built stone's girdle in the picture, and (n, 3): the depth of its middle and the depth's slope per px."""
    p, n = (np.array([getattr(s, k) for s in stones], float) for k in ('position', 'direction'))
    long, short = np.array([s.dims for s in stones], float).T
    if not np.allclose(long, short, rtol=.05):
        raise ValueError(f'stones_compare: a stone of {long.max():.2f} mm is not round, small stones in a field are')
    at, depth = cam.project(p)
    m = n / np.linalg.norm(n, axis=1, keepdims=True) @ cam.rot.T                  # right, up, towards the viewer
    px = cam.focal / (cam.dist - depth)
    out = Stones(at, long * px, np.abs(m[:, 2]), np.arctan2(m[:, 0], m[:, 1]))     # y runs down the picture
    towards = np.where(np.abs(m[:, 2]) > .05, m[:, 2], .05)
    return out, np.stack([depth, -m[:, 0] / towards / px, m[:, 1] / towards / px], 1)


def discs(shape, corner, s: Stones) -> list[tuple[tuple, np.ndarray]]:
    """The pixels of each ellipse inside a window: (the slices it lies in, its mask there)."""
    out = []
    for (x, y), long, short, turn in zip(s.at - corner, s.long_px, s.short, s.turn):
        r = long / 2
        box = tuple(slice(max(int(q - r), 0), max(int(q + r) + 2, 0)) for q in (y, x))
        j, i = np.ogrid[tuple(slice(b.start, min(b.stop, n)) for b, n in zip(box, shape))]
        dx, dy = i + .5 - x, j + .5 - y
        u, v = dx * np.cos(turn) + dy * np.sin(turn), dy * np.cos(turn) - dx * np.sin(turn)
        out.append((box, np.hypot(u, v / max(short, .05)) < r))
    return out


def visible(outline_px, metal: trimesh.Trimesh, stones, cam: Camera) -> tuple[Stones, np.ndarray]:
    """The built stones that the photo's camera sees inside the outline, and their planes as `girdles` gives them."""
    every, plane = girdles(stones, cam)
    inside = contains_xy(Polygon(outline_px), *every.at.T)
    s, plane = every.take(inside), plane[inside]
    if not len(s):
        raise ValueError(f'stones_compare: 0 of the {len(stones)} built stones lie in the outline: wrong camera or outline')
    corner = np.floor((s.at - s.long_px[:, None]).min(0))
    w, h = np.ceil((s.at + s.long_px[:, None]).max(0) - corner).astype(int)
    uv, z = cam.project(metal.vertices)
    skin = nearest(np.column_stack([uv, z]), np.asarray(metal.faces), *corner, w, h)
    sight = np.empty(len(s))
    for k, ((rows, cols), disc) in enumerate(discs(skin.shape, corner, s)):
        j, i = np.mgrid[rows, cols][:, :disc.shape[0], :disc.shape[1]]
        dx, dy = i + .5 + corner[0] - s.at[k, 0], j + .5 + corner[1] - s.at[k, 1]
        girdle = plane[k, 0] + plane[k, 1] * dx + plane[k, 2] * dy
        sight[k] = (skin[rows, cols] < girdle + CLEARANCE_MM)[disc].mean()
    seen = sight >= IN_SIGHT
    if not seen.any():
        raise ValueError(f'stones_compare: metal hides all {len(s)} built stones in the outline, the clearest shows '
                         f'{sight.max():.0%} of its girdle')
    return s.take(seen), plane[seen]


def px_per_mm(plane: np.ndarray, cam: Camera) -> float:
    """At the depth of these stones."""
    return cam.focal / (cam.dist - float(np.median(plane[:, 0])))


def built(outline_px, metal: trimesh.Trimesh, stones, cam: Camera) -> tuple[Stones, float]:
    """The built stones that the photo's camera sees inside the outline, and the px per mm at their depth."""
    s, plane = visible(outline_px, metal, stones, cam)
    return s, px_per_mm(plane, cam)


def laid_over(outline_px, s: Stones) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The window round an outline: (its first corner, the pixels in the outline, the pixels under a stone)."""
    poly = Polygon(outline_px)
    x0, y0, x1, y1 = poly.bounds
    corner = np.floor([x0, y0]) - 1
    w, h = np.ceil(np.array([x1, y1]) - corner).astype(int) + 1
    x, y = np.meshgrid(np.arange(w) + corner[0] + .5, np.arange(h) + corner[1] + .5)
    laid = np.zeros((h, w), bool)
    for box, disc in discs(laid.shape, corner, s):
        laid[box] |= disc
    return corner, contains_xy(poly, x, y), laid
