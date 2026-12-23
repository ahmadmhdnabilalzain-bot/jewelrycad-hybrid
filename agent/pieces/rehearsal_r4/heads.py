"""The solids that stand on the two beast heads: hooked beak, latticed eye dome, rolled curls and the stone collets.
Built for the head at +phi (photo right); the other is its mirror image."""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

import export
import layout as L
import relief as R
import seats
from mesh import capped, spline, tube, union
from orb import orb

COLLET_PAD_R = 1.9             # a solid bed joining the collet to its curl
STONE_L, STONE_W = 3.0, 2.6        # red cabochons, measured on the photo
COLLET_WALL = .6
COLLETS = ((26.8, 21.0), (26.6, -20.0))          # (phi, psi) on each head
EYE = (21.3, 66.0, 3.7)                          # (phi, psi, radius)


def _on(phi, psi, lift) -> np.ndarray:
    return L.surface(phi, psi, lift)[0]


def beak() -> m3d.Manifold:
    """A hooked beak along the ring, its tip at the ball: ridge on top, parted mouth line along the side."""
    path = spline([_on(27, -2, -1.0), _on(21.5, 4, 3.4), _on(16.5, 0, 4.4), _on(12.6, -20, 3.2)], 320)
    s = np.linspace(0, 1, len(path))
    tall = np.interp(s, (0, .35, .7, 1), (4.2, 4.0, 2.8, .9))
    deep = np.interp(s, (0, .35, .7, 1), (3.2, 3.0, 2.1, .9))
    a = np.linspace(0, 2 * np.pi, 370, endpoint=False)
    bump = lambda deg, wide: np.exp(-(((np.degrees(a) - deg + 180) % 360 - 180) / wide) ** 2)
    shape = 1 + .2 * bump(62, 14) - .045 * bump(-18, 13) + .05 * bump(-36, 11) + .03 * bump(32, 9) + .03 * bump(10, 9)
    _, out, up = L.frame(np.interp(s, (0, 1), (27, 12.4)))
    fade = np.sin(np.pi * np.clip(s, .02, .98))[:, None] ** .3
    rr = 1 + (shape - 1)[None, :] * fade
    pts = path[:, None] + (out[:, None] * (deep[:, None] * np.cos(a))[..., None]
                           + up[:, None] * (tall[:, None] * np.sin(a))[..., None]) * rr[..., None]
    cap = lambda i, d: path[i] + d + (pts[i] - path[i]) * .5
    tip = (path[-1] - path[-2]) / np.linalg.norm(path[-1] - path[-2])
    root = path[0] + (pts[0] - path[0]) * np.linspace(.03, 1, 40, endpoint=False)[:, None, None]   # no long fan facets
    return capped(np.concatenate([root, pts, cap(-1, tip * .35)[None]]), 'beak')


def eye_dome() -> m3d.Manifold:
    phi, psi, r = EYE
    point, normal = L.surface(phi, psi, .2)
    step = 1.25
    lattice = [R.line([(x, -r), (x, r)], .8, .4, sink=True) for x in np.arange(-r, r + .1, step)]
    lattice += [R.line([(-r, y), (r, y)], .7, .55, sink=True) for y in np.arange(-r, r + .1, step)]
    base = [R.dot((0, 0), 2 * r * 1.2, .35)] + lattice
    frill = [R.line([(r * 1.3 * np.cos(t), r * 1.3 * np.sin(t)), (r * 1.6 * np.cos(t), r * 1.6 * np.sin(t))],
                    (.6, .85), (.55, .75)) for t in np.linspace(0, 2 * np.pi, 30, endpoint=False)]
    rim = [R.line(R.spiral((0, 0), r * 1.2, r * 1.2, 1, 0), .55, .65)]
    tan, _, _ = L.frame(phi)
    return orb(point, normal, tan, (r, r, r * .82), base + rim + frill, 'eye dome', cell_mm=.06, smooth_mm=.44)


def curls() -> list:
    """Rolled horns: the two that carry the stones, and the scrolls between them and the neck."""
    out = []
    for phi, psi in COLLETS:
        up = 1 if psi > 0 else -1
        out.append(tube([_on(37, psi + 4 * up, -.8), _on(33.5, psi + 17 * up, 1.0), _on(29.5, psi + 12 * up, 1.9),
                         _on(phi, psi, 1.7)], (1.2, 2.5, 2.5, 2.2), 'stone curl', ridges=6, ridge_mm=.2))
        out.append(tube([_on(35, psi - 2 * up, -.6), _on(30, psi - 11 * up, 1.2), _on(25.5, psi - 9 * up, 1.6),
                         _on(24.5, psi + 1 * up, 1.2)], (1.3, 2.0, 1.6, .9), 'under curl', ridges=4, ridge_mm=.14))
    out.append(tube([_on(39, 30, -.5), _on(34, 58, 1.0), _on(29, 62, 1.2), _on(28, 52, 1.1)],
                    (.8, 1.45, 1.4, .9), 'crest curl', ridges=7, ridge_mm=.1))
    out.append(tube([_on(39, -30, -.5), _on(34, -60, 1.0), _on(28, -62, 1.1), _on(27, -45, .9)],
                    (.8, 1.45, 1.35, .9), 'jaw curl', ridges=7, ridge_mm=.1))
    return out


@dataclass(frozen=True)
class Collets:
    bases: m3d.Manifold
    cutters: m3d.Manifold
    stones: list                    # export.Stone, the lost one left out


def collets(side: int, empty: tuple = ()) -> Collets:
    """side: +1 right head, -1 left. empty: indices whose stone is missing in the photo (the collet stays)."""
    bases, cuts, stones = [], [], []
    for i, (phi, psi) in enumerate(COLLETS):
        point, normal = L.surface(phi, psi, 3.25)
        normal = normal + np.array([0, -.35, .15])
        normal /= np.linalg.norm(normal)
        flip = np.array([side, 1, 1.0])
        point, normal = point * flip, normal * flip
        frame = seats.frame_at(point, normal, (0, 0, 1))
        rim = seats.stone_rim('cabochon', STONE_L, STONE_W, frame, (COLLET_WALL, COLLET_WALL))
        seat = seats.cabochon_seat(STONE_L, STONE_W, frame, stone_type='garnet')
        bases += rim.bases
        bases.append(m3d.Manifold.sphere(COLLET_PAD_R, 64).translate((point - normal * 1.6).tolist()))  # no wire left under the rim
        cuts += seat.cutters
        if i not in empty:
            stones.append(export.Stone('cabochon', (STONE_L, STONE_W), tuple(point), tuple(normal), 'bezel',
                                       tuple(frame[:3, 0]), 'ruby'))
    return Collets(union(bases), union(cuts), stones)


def _mirrored(solids, side: int) -> list:
    return list(solids) if side > 0 else [s.mirror([1, 0, 0]) for s in solids]


def on_ring(side: int) -> m3d.Manifold:
    """What fuses to the ring behind the joint: curls and eye dome."""
    return union(_mirrored([*curls(), eye_dome()], side))


def beak_of(side: int) -> m3d.Manifold:
    return _mirrored([beak()], side)[0]
