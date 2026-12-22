"""Owl-head brooch after The Met 238030 (Castellani, about 1860): 18k yellow, two banded agates, one casting.

    python agent/pieces/met238030/build.py DP-12990-011.jpg out/            # from the repository's root, engine environment
    python agent/pieces/met238030/build.py DP-12990-011.jpg out/ study      # one scale and one eye, large and alone

Every place on the face is a pixel of the Met's front photo (traced.py). The depth is not in that photo: the museum gives
1.1 cm over all, the rest is decided here and named in NOTES.md. mm; X right and Y up in the photo, Z towards the viewer,
Z = 0 the back of the rim. "photo", "museum", "rule" and "decided" in a comment say where a number comes from.
"""
from __future__ import annotations

import json
import os
import resource
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import manifold3d as m3
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import export
import final_check
import seats
import traced
from bench import camera, checklist, clay, finish, look, piece, units

WALLS = {'standard': 0.80, 'lightweight': 0.55}         # mm of shell under the feathers. decided
RIM_X, RIM_Y, SQUARE = 20.25, 16.70, 2.2                # photo: the oval inside the rim's rope, a little squarer than an ellipse
SKIRT, DOME = 0.5, 7.4                                  # mm: upright wall at the back, then the dome. decided (museum: 11 in all)
FULL = 2.1                                              # the dome's section: 2 = ellipse, more = fuller shoulders. decided
ROPE, ROPE_LEAD = 0.70, 0.88                            # mm. photo: 22-25 px across, a strand every 14-15 px
RIM_ROPE = 0.85                                         # photo: the thickest wire of all
STRAND, OFF = 0.335, 0.165                              # of a rope's thickness: a strand's radius, and how far its middle lies off
GROOVE = 0.25                                           # how round the groove between two strands is: 0 a knife cut
ROUND_END = 0.24                                        # mm of a rope's end that is rounded off
ROPE_LIFT = 0.25                                        # the rope's middle over the metal it lies on
ROPE_STEP = 0.051                                       # mm, facets along a wire: at 0.056 a strand still turns 6 deg a facet, the bar is 5
LEGS = 0.38                                             # photo: rad the wire runs on past the half round, between its neighbours
STEP_UP = 0.16                                          # a feather's tip over the one it covers; its rope stands 0.4 higher still. decided
STONE = 8.0                                             # photo: 7.9-8.05; a calibrated cabochon
BEZEL_WALL, BEZEL_FIT = 0.80, 0.04                      # rule: seat_rules.bezel_walls(8, 18) asks 0.8 at the base
NOSTRIL = 1.2                                           # mm deep. decided
PUSH_HOLE = 5.2                                         # mm through the cup's floor: a 1.4 mm ledge carries the stone. decided
THIN_WIRE = 0.43                                        # rule: a wax pattern fills walls from 0.40; the photo's thinnest are 0.30-0.35
PETALS_ROUND = 18                                       # photo: petals of the setting, 57 px apart
FACET, FACET_WIDE = 0.0006, 0.085                       # mm the facets may leave the skin by, and their width round a wire
WELD = 0.001                                            # mm: shorter edges go, or one closes up when the STL is welded
CRUMB = 0.01                                            # mm3: a chip smaller than this is dust of a cut, not a part
PIN_Y = 1.9                                             # photo of the back: the pin lies a little above the middle


# ---------------------------------------------------------------- closed solids

def solid(v: np.ndarray, f: np.ndarray) -> m3.Manifold:
    man = m3.Manifold(m3.Mesh64(np.asarray(v, float), np.asarray(f, np.uint64)))
    if man.status() != m3.Error.NoError:
        raise ValueError(f'not a closed solid: {man.status()}')
    return man if man.volume() > 0 else solid(v, np.asarray(f)[:, ::-1])


def union(parts: list) -> m3.Manifold:
    man = m3.Manifold.batch_boolean(parts, m3.OpType.Add)
    if man.status() != m3.Error.NoError or man.is_empty():
        raise ValueError(f'a part of the union is broken: {[str(p.status()) for p in parts if p.is_empty()]}')
    return man


def skin(rings: np.ndarray, closed: bool = False) -> m3.Manifold:
    """The solid through sections (n, k, 3) of k points each, with flat ends unless closed."""
    n, k, _ = rings.shape
    i, j = np.meshgrid(np.arange(n if closed else n - 1), np.arange(k), indexing='ij')
    a, b = (i * k + j).ravel(), (i * k + (j + 1) % k).ravel()
    c, d = ((i + 1) % n * k + j).ravel(), ((i + 1) % n * k + (j + 1) % k).ravel()
    v, f = rings.reshape(-1, 3), [np.c_[a, b, d], np.c_[a, d, c]]
    if not closed:
        v = np.vstack([v, rings[0].mean(0), rings[-1].mean(0)])
        j, last = np.arange(k), (n - 1) * k
        f += [np.c_[np.full(k, n * k), (j + 1) % k, j], np.c_[np.full(k, n * k + 1), last + j, last + (j + 1) % k]]
    return solid(v, np.vstack(f))


def bent(rings: np.ndarray, closed: bool = False, pieces: int = 6) -> m3.Manifold:
    """A wire's skin in lengths joined end to end: one skin crosses itself where the bend is tighter than the wire is thick."""
    if closed:
        return skin(rings, True)
    cuts = np.linspace(0, len(rings) - 1, pieces + 1).astype(int)
    return union([skin(rings[a:b + 1]) for a, b in zip(cuts, cuts[1:])])


def slab(top: np.ndarray, bottom: np.ndarray) -> m3.Manifold:
    """The solid between two sheets of points (n, k, 3) with the same grid."""
    return skin(np.concatenate([top, bottom[:, ::-1]], 1))


def ball(at, radius: float) -> m3.Manifold:
    return m3.Manifold.sphere(radius, 24 + 8 * round(4 * radius)).translate(tuple(map(float, at)))


def prism(outline: np.ndarray, z0: float, z1: float) -> m3.Manifold:
    return m3.CrossSection([np.asarray(outline, float)], m3.FillRule.NonZero).extrude(z1 - z0).translate((0, 0, z0))


def outer_shell(man: m3.Manifold) -> m3.Manifold:
    """One body with every shut-in pocket filled and the cuts' crumbs left out; a loose part is named."""
    parts = sorted(man.decompose(), key=lambda m: -m.volume())
    loose = [m for m in parts[1:] if m.volume() > CRUMB]
    if loose:
        raise ValueError(f'{len(loose)} loose parts, the largest at {np.round(loose[0].bounding_box(), 2).tolist()}')
    return parts[0]


# ---------------------------------------------------------------- places

def mm(pixels) -> np.ndarray:
    """Photo pixels as (x, y) in mm."""
    return (np.asarray(pixels, float) - traced.MIDDLE) / traced.PX_PER_MM * [1, -1]


def spline(points: np.ndarray, step: float, closed: bool = False) -> np.ndarray:
    """A smooth line through the points, resampled every `step` mm."""
    p = np.vstack([points, points[:1]]) if closed else np.asarray(points, float)
    u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .5)]
    fine = CubicSpline(u, p, bc_type='periodic' if closed else 'natural')(np.linspace(0, u[-1], 40 * len(p)))
    return resampled(fine, step)[:-1 if closed else None]


def resampled(line: np.ndarray, step: float) -> np.ndarray:
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    at = np.linspace(0, s[-1], max(4, int(np.ceil(s[-1] / step)) + 1))
    return np.stack([np.interp(at, s, line[:, k]) for k in range(line.shape[1])], 1)


def share(xy: np.ndarray) -> np.ndarray:
    """How far out in the head's oval: 0 its middle, 1 its edge."""
    return (np.abs(xy / [RIM_X, RIM_Y]) ** SQUARE).sum(-1) ** (1 / SQUARE)


def oval(grow: float = 0.0, step: float = ROPE_STEP) -> tuple[np.ndarray, np.ndarray]:
    """The head's outline `grow` mm outside its edge, and the way out of it; a closed line without its last point."""
    a = np.linspace(0, 2 * np.pi, 6000)
    xy = np.stack([np.sign(f) * np.abs(f) ** (2 / SQUARE) for f in (np.cos(a), np.sin(a))], 1) * [RIM_X, RIM_Y]
    xy = resampled(xy, step)[:-1]
    out = unit(np.sign(xy) * np.abs(xy) ** (SQUARE - 1) / np.power([RIM_X, RIM_Y], SQUARE))
    return xy + grow * out, out


def unit(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


@dataclass(frozen=True)
class Dome:
    """The head: a fuller-than-round dome on an oval, standing on an upright skirt."""
    edge: float = 0.99                                   # places outside the oval are pulled in to this share of it

    def height(self, xy: np.ndarray) -> np.ndarray:
        r = share(xy)
        return SKIRT + DOME * np.maximum(1 - r ** FULL, 0) ** (1 / FULL)

    def lay(self, xy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The points on the metal under the photo's places, and the way out of the metal there."""
        r = share(xy)[..., None]
        xy = xy * np.minimum(1, self.edge / np.maximum(r, 1e-9))
        r, z = np.minimum(r, self.edge), self.height(xy)
        flat = np.maximum(r, 1e-6) ** (FULL - SQUARE) * np.sign(xy) * np.abs(xy) ** (SQUARE - 1) / np.power([RIM_X, RIM_Y], SQUARE)
        up = ((z - SKIRT) / DOME) ** (FULL - 1) / DOME
        return np.concatenate([xy, z[..., None]], -1), unit(np.concatenate([flat, up[..., None]], -1))


@dataclass(frozen=True)
class Flat:
    """The sheet of an ear or a tuft, at height z."""
    z: float

    def lay(self, xy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        up = np.zeros((*xy.shape[:-1], 3))
        up[..., 2] = 1
        return np.concatenate([xy, np.full((*xy.shape[:-1], 1), self.z)], -1), up


# how high the beak's ridge stands, per row of traced.BEAK: it leaves the forehead level, bows out and hooks down. decided
BEAK_TOP = [7.45, 8.0, 8.55, 9.0, 9.4, 9.6, 9.6, 9.15, 8.1, 6.8, 5.45, 4.1, 3.0]
BEAK_SUNK, BEAK_DEEP = 0.35, 2.7                        # mm its flanks start under the feathers; past the rim: how deep for its half width


@dataclass(frozen=True)
class Beak:
    """The beak over the dome, a round skin with no edge in it; `shrink`: mm taken off, for the hollow inside."""
    shrink: float = 0.0

    def rows(self, y: np.ndarray) -> np.ndarray:
        """Per y: middle x, half width, top, foot."""
        px = np.array(traced.BEAK, float)
        left, right = mm(px[:, [1, 0]]), mm(px[:, [2, 0]])
        half = (right[:, 0] - left[:, 0]) / 2
        foot = np.maximum(np.minimum(Dome().height(left), Dome().height(right)) - BEAK_SUNK,
                          np.array(BEAK_TOP) - BEAK_DEEP * half)
        table = np.c_[left[:, 0] + half, half, BEAK_TOP, foot][::-1]
        q = self.smooth(left[::-1, 1], table)(y)
        q[..., 1:3] -= self.shrink
        return q

    @staticmethod
    def smooth(y: np.ndarray, table: np.ndarray) -> CubicSpline:
        """The rows joined without a bend: a polished skin shows each one."""
        fine = np.linspace(y[0], y[-1], 400)
        spread = 0.7 / (fine[1] - fine[0])
        return CubicSpline(fine, gaussian_filter1d(PchipInterpolator(y, table)(fine), spread, axis=0, mode='nearest'))

    @property
    def span(self) -> tuple[float, float]:
        """The y of its tip and of its brow; a hollow ends where the beak grows too slim for one."""
        y = mm([[0, r[0]] for r in traced.BEAK])[:, 1]
        if not self.shrink:
            return y[-1], y[0]
        ys = np.linspace(y[-1], y[0], 600)
        _, half, top, foot = self.rows(ys).T
        room = ys[(half > 0.3) & (top - foot > 0.3)]
        return room[0], room[-1]

    def height(self, xy: np.ndarray) -> np.ndarray:
        lo, hi = self.span
        x, half, top, foot = np.moveaxis(self.rows(np.clip(xy[..., 1], lo, hi)), -1, 0)
        t = 1 - ((xy[..., 0] - x) / half) ** 2
        return np.where((t > 0) & (xy[..., 1] > lo) & (xy[..., 1] < hi), foot + (top - foot) * np.sqrt(np.maximum(t, 0)), -9.0)

    def body(self) -> m3.Manifold:
        """Sections across the beak, each half an ellipse over a shallow one."""
        x, half, top, foot = self.rows(ys := np.linspace(*self.span, 160)).T
        a = np.linspace(0, 2 * np.pi, 120, endpoint=False)
        under = np.minimum(0.7, foot)[:, None]
        up = np.where(np.sin(a) > 0, (top - foot)[:, None] * np.sin(a), under * np.sin(a))
        return skin(np.stack([x[:, None] + half[:, None] * np.cos(a), np.repeat(ys[:, None], 120, 1), foot[:, None] + up], -1))


@dataclass(frozen=True)
class Face:
    """Dome and beak together: what a wire on the forehead or the beak lies on."""

    def height(self, xy: np.ndarray) -> np.ndarray:
        return np.maximum(Dome().height(xy), Beak().height(xy))

    def lay(self, xy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        e = 0.12
        dx, dy = (self.height(xy + d) - self.height(xy - d) for d in np.eye(2) * e)
        slope = np.clip(np.stack([-dx, -dy], -1) / (2 * e), -1.5, 1.5)
        return (np.concatenate([xy, self.height(xy)[..., None]], -1),
                unit(np.concatenate([slope, np.ones((*xy.shape[:-1], 1))], -1)))


# ---------------------------------------------------------------- wires

def frames(line: np.ndarray, up: np.ndarray, closed: bool) -> tuple[np.ndarray, np.ndarray]:
    """Across the wire and away from its metal, at each of its points."""
    t = np.roll(line, -1, 0) - np.roll(line, 1, 0) if closed else np.gradient(line, axis=0)
    side = unit(np.cross(unit(t), up))
    return side, np.cross(side, unit(t))


def wire(line: np.ndarray, up: np.ndarray, diameter: float, closed: bool = False) -> m3.Manifold:
    side, out = frames(line, up, closed)
    around = max(14, int(np.ceil(np.pi * diameter / FACET_WIDE)))
    a = np.linspace(0, 2 * np.pi, around, endpoint=False)[None, :, None]
    return bent(line[:, None] + diameter / 2 * (np.cos(a) * side[:, None] + np.sin(a) * out[:, None]), closed)


def rope(line: np.ndarray, up: np.ndarray, diameter: float = ROPE, closed: bool = False, around: int = 24) -> m3.Manifold:
    """Two strands turned round each other: their outline, turned along the line. Closed: the turns come out whole."""
    side, out = frames(line, up, closed)
    steps = np.linalg.norm(np.diff(line, axis=0, append=line[:1]), axis=1)
    s = np.r_[0, np.cumsum(steps)]
    turns = s[-1 if closed else -2] / (ROPE_LEAD * diameter / ROPE)
    phase = 2 * np.pi * (max(1, round(turns)) if closed else turns) * s[:-1] / s[-1 if closed else -2]
    strand, off = STRAND * diameter, OFF * diameter
    a = np.linspace(0, 2 * np.pi, around, endpoint=False)[None]
    of = a - phase[:, None]                              # the grid stands still and the strands run through it: no torn facets
    r = off * np.hypot(np.cos(of), GROOVE) + np.sqrt(strand ** 2 - (off * np.sin(of)) ** 2)
    if not closed:                                       # its ends melted round, as solder leaves them
        near = np.clip(np.minimum(s[:-1], s[-2] - s[:-1]) / ROUND_END, 0, 1)
        r = r * np.maximum(np.sqrt(1 - (1 - near) ** 2), .2)[:, None]
    return bent(line[:, None] + (r * np.cos(a))[..., None] * side[:, None] + (r * np.sin(a))[..., None] * out[:, None], closed)


def ribbon(line: np.ndarray, up: np.ndarray, section) -> m3.Manifold:
    """A band along a wire; section: (across, over the metal the wire lies on) in mm."""
    side, out = frames(line, up, False)
    return bent(np.stack([line + x * side + (z - ROPE_LIFT) * out for x, z in section][::-1], 1))


def solder(line: np.ndarray, up: np.ndarray) -> m3.Manifold:
    """The seam a rope sits in, so that no slit narrower than a printer's pixel stays beside the rope."""
    return ribbon(line, up, [(-.34, .12), (-.48, -.15), (.48, -.15), (.34, .12)])


def shade(line: np.ndarray, up: np.ndarray, wide: float = 0.43, high: float = 0.20, low: float = -0.30) -> m3.Manifold:
    """Where the patina stays along a rope: its foot and a hair line of the metal beside it."""
    at = np.unique(np.r_[np.arange(0, len(line), 3), len(line) - 1])
    return ribbon(line[at], up[at], [(-wide, high), (-wide, low), (wide, low), (wide, high)])


def laid(ground, xy: np.ndarray, lift: float, bridge: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """A line on the metal; `bridge`: mm over which a stiff wire evens out a step under it."""
    at, up = ground.lay(xy)
    if bridge:
        spread = bridge / np.linalg.norm(np.diff(xy, axis=0), axis=1).mean()
        at = gaussian_filter1d(at, spread, axis=0, mode='nearest')
        up = unit(gaussian_filter1d(up, spread, axis=0, mode='nearest'))
    return at + lift * up, up


# ---------------------------------------------------------------- feathers

def scale_line(arch, legs: float) -> np.ndarray:
    """The middle of a feather's rope: half an ellipse, its ends run on by `legs` rad. arch: (end, tip, end), mm."""
    a, tip, b = (np.asarray(p, float) for p in arch)
    root, t = (a + b) / 2, np.linspace(np.pi + legs, -legs, 90)[:, None]
    return resampled(root + (b - a) / 2 * np.cos(t) + (tip - root) * np.sin(t), ROPE_STEP)


def scale_rope(ground, arch, legs: float = LEGS) -> tuple[np.ndarray, np.ndarray]:
    return laid(ground, scale_line(arch, legs), ROPE_LIFT, 0.22)     # stiff enough to turn the dome's edge without a kink


def feather(ground, arch, legs: float = LEGS) -> list[m3.Manifold]:
    """One scale: a tongue that comes out of the metal and rises to its tip, and the rope that stands round its edge."""
    a, tip, b = (np.asarray(p, float) for p in arch)
    root = (a + b) / 2
    v, u = np.meshgrid(np.linspace(0, 0.992, 18), np.linspace(-1, 1, 22), indexing='ij')
    at, up = ground.lay(root + (u * np.sqrt(1 - v ** 2))[..., None] * (b - a) / 2 + v[..., None] * (tip - root))
    wound = scale_rope(ground, arch, legs)
    return [slab(at + (STEP_UP * (1.06 * v[..., None] ** 2 - .06)) * up, at - 0.3 * up), rope(*wound), solder(*wound)]


def head_feathers() -> m3.Manifold:
    return union([part for arch in head_arches() for part in feather(Dome(), arch)])


def head_arches() -> list[np.ndarray]:
    return [mm(arch) for arch in traced.SCALES]


# ---------------------------------------------------------------- eyes

@dataclass(frozen=True)
class Eye:
    """The frame of one eye: Z out of the dome, at the middle of its stone."""
    at: np.ndarray
    axes: np.ndarray                                     # rows: x, y, z

    @classmethod
    def on(cls, pixel) -> Eye:
        at, up = Dome().lay(mm([pixel]))
        z = unit(up[0] + [0, 0, EYE_UP])
        x = unit(np.cross([0, 1, 0], z))
        return cls(at[0], np.stack([x, np.cross(z, x), z]))

    @property
    def frame(self) -> np.ndarray:
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = self.axes.T, self.at
        return m

    def place(self, man: m3.Manifold) -> m3.Manifold:
        return man.transform(self.frame[:3, :4])

    def ring(self, radius, lift: float, angles: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Points round the eye laid on the dome, looking down the eye's own axis."""
        r = np.broadcast_to(radius, angles.shape)
        p = self.at + (r * np.cos(angles))[:, None] * self.axes[0] + (r * np.sin(angles))[:, None] * self.axes[1]
        for _ in range(12):                              # slide down the axis until the point is on the dome
            p = p - ((p[:, 2] - Dome().height(p[:, :2])) * 0.8)[:, None] * self.axes[2]
        return laid(Dome(), p[:, :2], lift)

    def band(self, inner: float, outer: float, high: float, low: float) -> m3.Manifold:
        """A flat ring on the dome, from `low` to `high` mm over it."""
        a = round_line(5.0)
        return skin(np.stack([self.ring(r, z, a)[0] for r, z in ((inner, high), (outer, high), (outer, low), (inner, low))], 1), True)


SEAT = 0.40                                             # mm the stone's flat back stands over the dome's top
EYE_UP = 0.8                                            # photo: the bands lie 0.3 mm off the stone's middle, so it leans less than the dome


def round_line(radius: float, step: float = ROPE_STEP) -> np.ndarray:
    return np.linspace(0, 2 * np.pi, int(2 * np.pi * radius / step), endpoint=False)


def bezel() -> m3.Manifold:
    """The stone's cup, in the eye's frame: a plain wall, and petals leaning out over it that will be pressed to the stone."""
    r0 = STONE / 2 + BEZEL_FIT
    a = round_line(r0)
    section = [(r0 - .3, .42), (r0 + BEZEL_WALL, .42), (r0 + BEZEL_WALL + .06, -2.7), (r0 - .3, -2.7)]
    wall = skin(np.stack([np.stack([r * np.cos(a), r * np.sin(a), np.full_like(a, SEAT + z)], 1) for r, z in section][::-1], 1), True)
    floor = m3.Manifold.cylinder(2.3 + SEAT, r0 + .1, r0 + .1, 160).translate((0, 0, -2.3))
    return union([wall, floor, *(setting_petal(2 * np.pi * (k + .5) / PETALS_ROUND) for k in range(PETALS_ROUND))])


def setting_petal(angle: float) -> m3.Manifold:
    """A round tongue, dished, its tip at the stone; two neighbours meet and leave a notch at the stone. rule BZ-015: a
    third of a cabochon's height, 1.07 mm, stands in the setting."""
    tongue = m3.Manifold.cylinder(1.0, 1, 1, 80).translate((0, 0, -1.0)).scale((PETAL[0], PETAL[1], 1))
    dish = m3.Manifold.sphere(1, 72).scale((PETAL[0] - .19, PETAL[1] - .19, 0.30)).translate((0, 0, 0.03))
    turned = (tongue - dish).rotate((-PETAL_LEAN, 0, 0)).translate((0, PETAL_AT, SEAT + .84))
    return turned.rotate((0, 0, np.degrees(angle) - 90)) ^ m3.Manifold.cylinder(9, PETALS_OUT, PETALS_OUT, 200).translate((0, 0, -4))


PETAL = (0.84, 0.78)                                    # photo: half a petal's width and length
PETAL_LEAN, PETAL_AT = 28, 4.76                         # deg it leans out, mm its middle lies from the stone's: only the half
PETALS_OUT = 4.90                                       # towards the stone is seen, the rope covers the rest


ROPE_RING, INNER_RING, OUTER_RING = 5.18, 5.70, 7.0     # photo: radii of the wires round an eye


def eye(e: Eye) -> m3.Manifold:
    wound = e.ring(ROPE_RING, ROPE_LIFT, round_line(ROPE_RING))
    parts = [e.place(bezel()), rope(*wound, ROPE, True), wire(*e.ring(INNER_RING, 0.12, round_line(INNER_RING)), 0.40, True),
             wire(*e.ring(OUTER_RING, 0.16, round_line(OUTER_RING)), 0.54, True)]
    parts.append(e.band(4.60, 5.62, .22, -.40))          # solder between cup, rope and ring: no slit a printer would close
    parts += [wire(*line, THIN_WIRE) for line in scallops(e)]
    return union(parts) - e.place(m3.Manifold.cylinder(9, STONE / 2 + BEZEL_FIT, STONE / 2 + BEZEL_FIT, 200).translate((0, 0, SEAT)))


def scallops(e: Eye) -> list[tuple[np.ndarray, np.ndarray]]:
    """photo: 17 small arches between the two plain rings."""
    n, t = 17, np.linspace(0, np.pi, 40)
    return [e.ring(5.76 + 0.88 * np.sin(t), 0.10, 2 * np.pi * (k + .5) / n + 0.40 * 2 * np.pi / n * np.cos(t)) for k in range(n)]


def eye_shade(e: Eye) -> m3.Manifold:
    """Patina: the notches between the petals, both sides of the rope, and the floor along the rings and arches."""
    notch = m3.Manifold.cylinder(1.2, 4.72, 4.72, 160) - m3.Manifold.cylinder(1.2, STONE / 2, STONE / 2, 160)    # under the dishes
    parts = [e.place(notch.translate((0, 0, SEAT - .63))), e.band(4.70, 5.56, .30, -.1), e.band(5.80, 5.95, .04, -.2),
             e.band(6.66, 7.33, .10, -.2)]
    parts += [shade(at, up, 0.27, 0.22) for at, up in scallops(e)]
    return union(parts)


def eye_clear(e: Eye) -> m3.Manifold:
    """No feather runs into the eye: what is cut from them."""
    return e.place(m3.Manifold.cylinder(9, 7.12, 7.12, 160).translate((0, 0, -3)))


def push_hole(e: Eye) -> m3.Manifold:
    """Through the floor of the cup: the setter tries the stone and pushes it out again. decided"""
    return e.place(m3.Manifold.cylinder(6, PUSH_HOLE / 2, PUSH_HOLE / 2, 96).translate((0, 0, -5)))


def stones() -> list[export.Stone]:
    """The agates. The engine knows this mineral as onyx: both are banded chalcedony."""
    out = []
    for px in traced.EYES:
        e = Eye.on(px)
        out.append(export.Stone('cabochon', (STONE, STONE), tuple(e.at + (SEAT + .01) * e.axes[2]), tuple(e.axes[2]), 'bezel',
                                tuple(e.axes[0]), material='onyx'))
    return out


# ---------------------------------------------------------------- beak, forehead, ears, tufts

def nostrils() -> m3.Manifold:
    """Pockets, not holes: the photo sees black in them, and the back photo no light. Their depth is decided."""
    smooth = m3.JoinType.Round                           # open to the wire, with no corner sharper than a printer draws
    drills = [m3.CrossSection([spline(mm(px), .06, True)], m3.FillRule.NonZero).offset(-.20, smooth).offset(.10, smooth)
              for px in traced.NOSTRILS]
    return union([d.extrude(7).translate((0, 0, 5)) for d in drills]) - Beak().body().translate((0, 0, -NOSTRIL))


RIDGE_WIRES = (0.50, 0.50, 0.66)                      # photo: the two wires of the ridge, and the one they become at the tip


def ridge_lines() -> list[tuple[np.ndarray, np.ndarray]]:
    return [laid(Face(), spline(mm(px), .06), 0.14, 0.3) for px in traced.RIDGES]


def beak() -> m3.Manifold:
    parts = [Beak().body(), *(wire(*line, d) for line, d in zip(ridge_lines(), RIDGE_WIRES))]
    parts += [ball(line[end], d / 2) for (line, _), d in zip(ridge_lines(), RIDGE_WIRES) for end in (0, -1)]
    parts += [wire(*laid(Face(), spline(mm(px), .06, True), 0.08), 0.42, True) for px in traced.NOSTRILS]
    parts += [ball(laid(Face(), mm([px]), 0.34)[0][0], 0.52) for px in traced.BEAK_GRAINS]
    return union(parts)


def petal_lines() -> list[tuple[np.ndarray, np.ndarray]]:
    """Each petal's wire in two halves: its ends come closer than its own thickness, and one skin must not cross itself."""
    out = []
    for px in traced.PETALS:
        line, up = laid(Face(), spline(mm(px), ROPE_STEP), ROPE_LIFT, 0.3)
        top = int(np.argmax(line[:, 1]))
        out += [(line[half], up[half]) for half in (slice(None, top + 2), slice(top - 1, None))]
    return out


def forehead() -> m3.Manifold:
    return union([part for line in petal_lines() for part in (rope(*line, PETAL_ROPE), solder(*line))])


PETAL_ROPE = 0.62                                       # photo: 20 px, a little finer than the feathers'
EAR_Z = (0.25, 1.05)                                    # an ear's sheet, back and front. decided; the back photo shows it flat


def inside(outline: np.ndarray, points: np.ndarray) -> np.ndarray:
    from matplotlib.path import Path as Outline
    return Outline(outline).contains_points(points)


EAR_WIRE = 0.80                                         # photo
GRAIN_HIGH, GRAIN_STEP = 0.30, 0.04                     # mm: a grain over the sheet (decided); the grid it is laid on
GRAIN_FOOT = 0.10                                       # mm of fillet round a grain's foot

def ear_outline(pixels) -> tuple[np.ndarray, np.ndarray]:
    """The wire's middle line, and the sheet inside it, run in under the head."""
    line = spline(mm(pixels), .07)
    return line, np.vstack([line, 0.72 * line[-1], 0.72 * line[0]])


def ear(pixels) -> m3.Manifold:
    line, sheet = ear_outline(pixels)
    return union([granulated(sheet, ear_grains(line, sheet)), wire(*laid(Flat(EAR_Z[1]), line, 0.10), EAR_WIRE)])


def granulated(sheet: np.ndarray, places: np.ndarray) -> m3.Manifold:
    """The sheet covered with round grains (bench.units)."""
    lo, hi = sheet.min(0) - .5, sheet.max(0) + .5
    block = m3.Manifold.cube((*(hi - lo), EAR_Z[1] - EAR_Z[0])).translate((*lo, EAR_Z[0]))
    base = clay._from_mesh(seats.manifold_to_trimesh(block), GRAIN_STEP, None)
    grains = units.on_skin(base, np.c_[places, np.full(len(places), EAR_Z[1])], GRAIN_HIGH)
    grown, _ = units.build(base, base, units.cells(base, grains), profile='dome', valley=GRAIN_FOOT)
    skin_ = grown.mesh()
    skin_.merge_vertices()
    return (seats.trimesh_to_manifold(skin_) ^ prism(sheet, -1, 3)).simplify(FACET)


def ear_grains(line: np.ndarray, sheet: np.ndarray) -> np.ndarray:
    """Grains packed edge to edge from the wire to the head's rope: an even honeycomb, eased until every grain sits in the
    middle of its own share of the field, so that no bare margin is left."""
    pitch = traced.EAR_GRAIN_PITCH / traced.PX_PER_MM
    field = np.stack(np.meshgrid(*(np.arange(a, b, .04) for a, b in zip(sheet.min(0), sheet.max(0)))), -1).reshape(-1, 2)
    beyond = share(field * np.divide([RIM_X, RIM_Y], [RIM_X + HEAD_ROPE, RIM_Y + HEAD_ROPE])) > 1
    field = field[beyond & inside(sheet, field) & (cKDTree(line).query(field)[0] > EAR_WIRE / 2)]
    i, j = np.meshgrid(np.arange(-20, 21), np.arange(-20, 21))
    grains = field.mean(0) + pitch * np.stack([i + .5 * (j % 2), j * np.sqrt(3) / 2], -1).reshape(-1, 2)
    grains = grains[cKDTree(field).query(grains)[0] < .04]
    for _ in range(40):
        own = cKDTree(grains).query(field)[1]
        n = np.bincount(own, minlength=len(grains))
        grains = np.stack([np.bincount(own, field[:, k], len(grains)) / np.maximum(n, 1) for k in (0, 1)], 1)[n > 0]
    return grains


HEAD_ROPE = 0.42                                        # mm the rim's rope stands out of the head's oval


def ear_shade(pixels) -> m3.Manifold:
    """Patina: the floor between the grains."""
    line, sheet = ear_outline(pixels)
    return prism(sheet, EAR_Z[1] - .2, EAR_Z[1] + .012)


def tuft(arches) -> m3.Manifold:
    """Loose feathers on one flat sheet; the sheet is the feathers' own outline, run in under the head."""
    parts, t = [], np.linspace(0, np.pi, 40)[:, None]
    for arch in arches:
        a, tip, b = mm(arch)
        root = (a + b) / 2
        rim = root + (b - a) / 2 * np.cos(t) + (tip - root) * np.sin(t)
        parts += [prism(np.vstack([rim, 0.80 * a, 0.80 * b]), *EAR_Z), *feather(Flat(EAR_Z[1]), (a, tip, b), 0.0)]
    return union(parts)


# ---------------------------------------------------------------- the shell and its back

def dome_solid(inset: float) -> m3.Manifold:
    """The dome filled solid, `inset` mm inside its skin; an inset one runs out at the back, so that it cuts the shell open."""
    r = np.sin(np.linspace(0, np.pi / 2, 900)) ** (2 / FULL)
    profile = resampled(np.c_[r * (RIM_X + RIM_Y) / 2, SKIRT + DOME * np.maximum(1 - r ** FULL, 0) ** (1 / FULL)], 0.22)
    out = profile[1:, 0] / ((RIM_X + RIM_Y) / 2)
    at, up = Dome(edge=1.0).lay(out[:, None, None] * oval(step=.2)[0])
    rings = at - inset * up
    foot = rings[-1].copy()
    foot[:, 2] = -3.0 if inset else 0.0
    return skin(np.concatenate([rings, foot[None]]))


def rim() -> m3.Manifold:
    """A plain band behind, 1 mm deep into the hollow, and the rope round the outside."""
    band = prism(oval(0.05)[0], 0, 0.95) - prism(oval(-1.05)[0], -1, 2)
    line, out = oval(HEAD_ROPE - RIM_ROPE / 2)                 # its outside is the brooch's
    return band + rope(np.c_[line, np.full(len(line), 0.62)], np.c_[out, np.zeros(len(out))], RIM_ROPE, True, 36)


def upright(profile_xz, y0: float, y1: float) -> m3.Manifold:
    """A plate standing across Y, from its outline in X and Z."""
    return prism(profile_xz, y0, y1).transform(np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0.]]))


PIVOT = (-17.75, 0.35)                                  # x, z of the hinge's rivet
CATCH = (17.75, 0.35)
PIN = 0.90


def hinge() -> m3.Manifold:
    """Two eyes standing in the hollow at the photo's hinge; the rivet's hole goes through both."""
    a = np.linspace(-np.pi, 0, 40)
    x, z = PIVOT
    outline = np.vstack([np.c_[x + 1.1 * np.cos(a), z + 1.1 * np.sin(a)], [(x + 1.1, 4.4), (x - 0.6, 3.4), (-19.6, 0.9), (-19.6, 0.3)]])
    eyes = [upright(outline, y, y + 0.9) for y in (PIN_Y - 1.45, PIN_Y + 0.55)]
    return union(eyes) - upright(circle(PIVOT, 0.45), PIN_Y - 3, PIN_Y + 3)


def circle(at, r: float, n: int = 64) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.c_[at[0] + r * np.cos(a), at[1] + r * np.sin(a)]


def catch() -> m3.Manifold:
    """A hook across the pin, open towards the chin, on a foot that runs up into the dome."""
    y, z = PIN_Y, CATCH[1]
    hook = m3.CrossSection([circle((y, z), 1.35)]) - m3.CrossSection([circle((y, z), 0.62)])
    mouth = m3.CrossSection([np.array([(y - 2, z - 0.50), (y, z - 0.50), (y, z + 0.50), (y - 2, z + 0.50)])])
    foot = m3.CrossSection([np.array([(y - .45, z + 0.95), (y + .75, z + .95), (y + .75, 5.0), (y - .45, 5.0)])])
    section = (hook - mouth) + foot
    across = np.array([[0, 0, 1, CATCH[0] - 0.8], [1, 0, 0, 0], [0, 1, 0, 0.]])
    return section.extrude(1.5).transform(across)


def safety_loop() -> m3.Manifold:
    """The small eye the back photo shows at the chin, for a safety chain."""
    a = round_line(1.05, 0.08)
    line = np.c_[np.zeros_like(a), -15.0 + 1.05 * np.cos(a), 0.45 + 1.05 * np.sin(a)]
    return wire(line, np.broadcast_to([1.0, 0, 0], line.shape), 0.75, True)


def pin_stem() -> trimesh.Trimesh:
    """Bought or drawn wire, hardened, with its rivet: set after casting, never in the STL."""
    along = m3.Manifold.cylinder(CATCH[0] - PIVOT[0] + 0.7, PIN / 2, PIN / 2, 48).rotate((0, 90, 0))
    stem = along.translate((PIVOT[0], PIN_Y, PIVOT[1])) + m3.Manifold.cylinder(1.0, .95, .95, 48).translate((0, 0, -.5)).rotate(
        (90, 0, 0)).translate((PIVOT[0], PIN_Y, PIVOT[1]))
    rivet = m3.Manifold.cylinder(3.1, .43, .43, 48).translate((0, 0, -1.55)).rotate((90, 0, 0)).translate((PIVOT[0], PIN_Y, PIVOT[1]))
    return seats.manifold_to_trimesh(stem + rivet)


# ---------------------------------------------------------------- the casting

def cast(wall: float) -> m3.Manifold:
    eyes = [Eye.on(px) for px in traced.EYES]
    worn = head_feathers() - union([eye_clear(e) for e in eyes])
    half = len(traced.TUFTS) // 2
    front = union([dome_solid(0), worn, *(eye(e) for e in eyes), beak(), forehead(), *(ear(px) for px in traced.EARS),
                   tuft(traced.TUFTS[:half]), tuft(traced.TUFTS[half:])])
    hollow = union([dome_solid(wall), Beak(NOSTRIL + wall - .1).body()])
    shell = front - hollow - nostrils()
    whole = union([shell, rim(), *(within(part) for part in (hinge(), catch(), safety_loop()))])
    return outer_shell(whole - union([push_hole(e) for e in eyes])).set_tolerance(WELD).simplify(FACET)


def patina() -> m3.Manifold:
    """The oxidised recesses, as the museum's piece has them: a closed body round the skin that stays dark."""
    eyes = [Eye.on(px) for px in traced.EYES]
    around = union([shade(*scale_rope(Dome(), arch)) for arch in head_arches()]) - union([eye_clear(e) for e in eyes])
    under = m3.Manifold.cube((60, 60, 9), True).translate((0, 0, EAR_Z[1] - 4.55))
    tufts = union([shade(*scale_rope(Flat(EAR_Z[1]), mm(arch), 0.0)) for arch in traced.TUFTS]) - under
    ridge = [shade(*line, d / 2 + .09, 0.18, -.60) for line, d in zip(ridge_lines(), RIDGE_WIRES)]
    brow = mm([traced.BEAK_GRAINS[0]])[0, 1]
    below = m3.Manifold.cube((60, 60, 60), True).translate((0, brow - 30.3, 0))
    foot = (dome_solid(-.10) - dome_solid(.10)) ^ Beak(-.10).body() ^ below     # where the beak comes out of the feathers
    return union([around, tufts, foot, *ridge, *(shade(*line, 0.39) for line in petal_lines()), *(eye_shade(e) for e in eyes),
                  *(ear_shade(px) for px in traced.EARS), nostrils().translate((0, 0, -.06))])


def within(part: m3.Manifold) -> m3.Manifold:
    """A finding's foot ends in the shell, never through the feathers."""
    return part - (m3.Manifold.cube((60, 60, 30), True).translate((0, 0, 15.2)) - dome_solid(0.25))


def the_camera(box=(0, 0, *traced.SIZE)) -> camera.Camera:
    """The photo's, square on; `box`: only that part of the photo."""
    middle = (traced.MIDDLE[0] - box[0], traced.MIDDLE[1] - box[1])
    return camera.facing((box[2] - box[0], box[3] - box[1]), 1 / traced.PX_PER_MM, middle)


def build(photo: Path, version: str = 'standard') -> piece.Piece:
    """photo: the front view, only checked for its size; every pixel read on it is in traced.py."""
    from PIL import Image
    with Image.open(photo) as im:
        if im.size != traced.SIZE:
            raise ValueError(f'{photo} is {im.size}: traced.py was read on the original of {traced.SIZE}')
    metal = seats.manifold_to_trimesh(cast(WALLS[version]))
    order = checklist.Order('brooch', '18k', 'yellow', design='met238030', stone='cz')
    return piece.Piece(metal, stones(), order, the_camera(), [final_check.ReadStones('centre', 'cabochon', 2, STONE)],
                       findings=(('pin stem and rivet', pin_stem()),),
                       plated=(('oxidised', seats.manifold_to_trimesh(patina())),))


# ---------------------------------------------------------------- pictures

# the agate, for the picture only: the engine has one colour per stone. (outer radius in mm, linear colour), from the photo
AGATE = {'dark': (2.54, (.030, .008, .004)), 'brown': (2.77, (.13, .045, .014)), 'white': (3.32, (.86, .87, .88)),
         'line': (3.58, (.16, .060, .018)), 'blue_white': (9, (.70, .80, .87))}


def banded(stone: export.Stone) -> list[tuple[str, trimesh.Trimesh]]:
    gem = seats.trimesh_to_manifold(export.gem_mesh(stone))
    frame = seats.frame_at(np.asarray(stone.position), np.asarray(stone.direction))[:3, :4]
    out, left = [], gem
    for name, (radius, colour) in AGATE.items():
        finish.ENAMEL[f'agate_{name}'] = colour
        band, left = left.split(m3.Manifold.cylinder(9, radius, radius, 96).translate((0, 0, -2)).transform(frame))
        out.append((f'enamel_agate_{name}', seats.manifold_to_trimesh(band)))
    return out


PICTURE = (1200, 780, 2800, 2120)                       # the part of the photo that holds the brooch


def pictures(metal: trimesh.Trimesh, photo: Path, out: Path, views=('front', 'side', 'under'), box=PICTURE,
             size: int = 1500) -> dict[str, Path]:
    """The part `box` of the photo from the photo's camera and in its kind of light, then the free views."""
    plain, dark = finish.areas(metal, [('oxidised', seats.manifold_to_trimesh(patina()))])
    extras = [b for s in stones() for b in banded(s)] + [('yellow', pin_stem()), *dark]

    def draw(which, room: str) -> dict[str, Path]:
        return look.render(plain, [], the_camera(box), out, 'yellow', views=which, size=size, extras=extras, room=room)
    return draw(('photo',), look.photo_room(photo)) | (draw(views, 'studio') if views else {})


def study(out: Path) -> dict:
    """One feather and one eye, large and alone, on a flat sheet."""
    sheet = m3.Manifold.cube((30, 18, 1.0)).translate((-9, -9, 0))
    grown = [part for dx, dy in ((0, 0), (3.1, 0), (1.55, -2.0)) for part in
             feather(Flat(1.0), np.array([(-1.5, 0), (0, 1.5), (1.5, 0)]) + [dx - 6, dy + 3])]
    e = Eye.on(traced.EYES[0])
    home = np.linalg.inv(e.frame)
    crop = e.place(m3.Manifold.cylinder(12, 8.2, 8.2, 96).translate((0, 0, -3)))
    alone = ((dome_solid(0) + eye(e)) ^ crop).transform(home[:3, :4]).translate((11, 0, 3.5))
    metal = seats.manifold_to_trimesh(union([sheet, *grown, alone]))
    return look.render(metal, [], the_camera(), out, 'yellow', views=('top', 'side'), size=1400)


# ---------------------------------------------------------------- run, each heavy stage in a process of its own

LEAN = {'MALLOC_ARENA_MAX': '2', 'MALLOC_TRIM_THRESHOLD_': '65536', 'MALLOC_MMAP_THRESHOLD_': '65536'}     # freed memory goes back at once


def signed(photo: Path, out: Path, version: str) -> None:
    p = build(photo, version)
    rep = checklist.sign_off(p.metal, p.stones, p.order, out / version, p.photo_stones, findings=p.findings, plated=p.plated,
                             remarks=('stones: two banded agate cabochons 8.0 mm, dark middle, set after casting',
                                      'pin stem: hard 18k wire 0.9 mm, riveted through the hinge after casting'))
    print(version, 'castable', rep['castable'], rep['grams'], 'g', rep['size_mm'], rep['faces'], 'faces', rep['failing'])


def drawn(photo: Path, out: Path) -> None:
    metal = trimesh.load(json.loads((out / 'standard/sign_off.json').read_text())['files']['stl'])
    views = pictures(metal, photo, out / 'views')
    from PIL import Image
    look.sheet(Image.open(photo).crop(PICTURE), views).save(out / 'sheet.png')


def main(photo: str, out: str, stage: str = 'all') -> int:
    photo, out = Path(photo).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    start = time.time()
    if stage == 'all':
        for one in (*WALLS, 'drawn'):
            subprocess.run([sys.executable, __file__, str(photo), str(out), one], check=True, env={**os.environ, **LEAN})
        return 0 if all(json.loads((out / v / 'sign_off.json').read_text())['castable'] for v in WALLS) else 1
    if stage in WALLS:
        signed(photo, out, stage)
    elif stage == 'drawn':
        drawn(photo, out)
    elif stage == 'study':
        study(out / 'study')
    else:
        raise ValueError(f'no stage {stage!r}: {[*WALLS, "drawn", "study", "all"]}')
    print(f'{stage}: {time.time() - start:.0f} s, {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:4]))
