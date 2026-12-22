"""Owl-head brooch after The Met 238030 (Castellani, about 1860): 18k yellow, two banded agates, one casting.

    python agent/pieces/met238030/build.py DP-12990-011.jpg out/            # from the repository's root, engine environment
    python agent/pieces/met238030/build.py DP-12990-011.jpg out/ study      # one scale and one eye, large and alone

Every place on the face is a pixel of the Met's front photo (traced.py). The depth is not in that photo: the museum gives
1.1 cm over all, the rest is decided here and named in NOTES.md. mm; X right and Y up in the photo, Z towards the viewer,
Z = 0 the back of the rim. "photo", "museum", "rule" and "decided" in a comment say where a number comes from.
"""
from __future__ import annotations

import json
import resource
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import manifold3d as m3
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import export
import final_check
import seats
import traced
from bench import camera, checklist, look, piece

WALLS = {'standard': 0.80, 'lightweight': 0.55}         # mm of shell under the feathers. decided
RIM_X, RIM_Y, SQUARE = 20.25, 16.70, 2.2                # photo: the oval inside the rim's rope, a little squarer than an ellipse
SKIRT, DOME = 0.5, 7.4                                  # mm: upright wall at the back, then the dome. decided (museum: 11 in all)
FULL = 2.1                                              # the dome's section: 2 = ellipse, more = fuller shoulders. decided
ROPE, ROPE_LEAD = 0.60, 0.80                            # photo: 20-22 px across, a strand every 14-15 px
ROPE_LIFT = 0.21                                        # the rope's middle over the metal it lies on
ROPE_STEP = 0.051                                       # mm, facets along a wire: at 0.056 a strand still turns 6 deg a facet, the bar is 5
LEGS = 0.38                                             # photo: rad the wire runs on past the half round, between its neighbours
STEP_UP = 0.30                                          # a feather's tip over the one it covers. decided from its shadow
STONE = 8.0                                             # photo: 7.9-8.05; a calibrated cabochon
BEZEL_WALL, BEZEL_LIP, BEZEL_FIT = 0.80, 0.35, 0.04     # rule: seat_rules.bezel_walls(8, 18) asks 0.8 at the base, 0.3 at the lip
BEAK_CLEAR = 0.32                                       # mm between the beak's flank and the feathers
NOSTRIL = 0.95                                          # mm deep. decided
PUSH_HOLE = 5.2                                         # mm through the cup's floor: a 1.4 mm ledge carries the stone. decided
THIN_WIRE = 0.43                                        # rule: a wax pattern fills walls from 0.40; the photo's thinnest wires are 0.30-0.35
FRINGE = 20                                             # photo: lobes of the setting's edge
FACET, FACET_WIDE = 0.0003, 0.085                       # mm the facets may leave the skin by, and their width round a wire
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


# the beak's profile, per row of traced.BEAK: how high its ridge stands, and the height its sides start from. decided
BEAK_TOP = [7.6, 9.0, 10.0, 10.2, 9.6, 8.1, 6.3, 4.9, 3.6]
BEAK_FOOT = [6.2, 5.9, 5.6, 5.2, 4.4, 3.5, 2.8, 2.4, 2.2]


@dataclass(frozen=True)
class Beak:
    """The beak over the dome; `shrink`: mm taken off its skin, for the hollow inside."""
    shrink: float = 0.0

    def rows(self, y: np.ndarray) -> np.ndarray:
        """Per y: middle x, half width, top, foot."""
        px = np.array(traced.BEAK, float)
        at = mm(np.c_[px[:, 1], px[:, 0]])
        half = (px[:, 2] - px[:, 1]) / 2 / traced.PX_PER_MM
        table = np.c_[at[:, 0] + half, half, BEAK_TOP, BEAK_FOOT][::-1]
        q = CubicSpline(at[::-1, 1], table)(y)
        q[..., 1] -= self.shrink
        q[..., 2] -= self.shrink
        return q

    @property
    def span(self) -> tuple[float, float]:
        """The y of its tip and of its brow."""
        y = mm([[0, r[0]] for r in traced.BEAK])[:, 1]
        if self.shrink <= 0:
            return y[-1], y[0] - self.shrink
        ys = np.linspace(y[-1], y[0] - self.shrink, 400)
        _, half, top, foot = self.rows(ys).T
        narrow = np.flatnonzero((half < 0.3) | (top - foot < 0.3))
        narrow = narrow[ys[narrow] < y[len(y) // 2]]     # the hollow ends where the beak grows too slim for one
        return ys[narrow[-1] + 1] if len(narrow) else ys[0], ys[-1]

    def height(self, xy: np.ndarray) -> np.ndarray:
        lo, hi = self.span
        x, half, top, foot = np.moveaxis(self.rows(np.clip(xy[..., 1], lo, hi)), -1, 0)
        t = 1 - ((xy[..., 0] - x) / half) ** 2
        return np.where((t > 0) & (xy[..., 1] > lo) & (xy[..., 1] < hi), foot + (top - foot) * np.sqrt(np.maximum(t, 0)), -9.0)

    def body(self) -> m3.Manifold:
        """Sections across the beak, each half an ellipse over a shallow one."""
        x, half, top, foot = self.rows(ys := np.linspace(*self.span, 110)).T
        a = np.linspace(0, 2 * np.pi, 96, endpoint=False)
        up = np.where(np.sin(a) > 0, (top - foot)[:, None] * np.sin(a), 0.7 * np.sin(a))
        return skin(np.stack([x[:, None] + half[:, None] * np.cos(a), np.repeat(ys[:, None], 96, 1), foot[:, None] + up], -1))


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
    strand, off = 0.345 * diameter, 0.155 * diameter     # its waist, 0.37 mm, must fill too
    a = np.linspace(0, 2 * np.pi, around, endpoint=False)[None]
    of = a - phase[:, None]                              # the grid stands still and the strands run through it: no torn facets
    r = off * np.abs(np.cos(of)) + np.sqrt(strand ** 2 - (off * np.sin(of)) ** 2)
    return bent(line[:, None] + (r * np.cos(a))[..., None] * side[:, None] + (r * np.sin(a))[..., None] * out[:, None], closed)


def solder(line: np.ndarray, up: np.ndarray, high: float = 0.10) -> m3.Manifold:
    """The seam a rope sits in: a low ribbon, so that no slit narrower than a printer's pixel stays beside the rope."""
    side, out = frames(line, up, False)
    section = [(-.32, high), (-.46, -.15), (.46, -.15), (.32, high)]
    return bent(np.stack([line + x * side + (z - ROPE_LIFT) * out for x, z in section][::-1], 1))


def laid(ground, xy: np.ndarray, lift: float, bridge: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """A line on the metal; `bridge`: mm over which a stiff wire evens out a step under it."""
    at, up = ground.lay(xy)
    if bridge:
        spread = bridge / np.linalg.norm(np.diff(xy, axis=0), axis=1).mean()
        at = gaussian_filter1d(at, spread, axis=0, mode='nearest')
        up = unit(gaussian_filter1d(up, spread, axis=0, mode='nearest'))
    return at + lift * up, up


# ---------------------------------------------------------------- feathers

def feather(ground, arch, legs: float = LEGS) -> list[m3.Manifold]:
    """One scale: a tongue that rises to its tip, and the rope round its edge. arch: (end, tip, end), mm in the photo."""
    a, tip, b = (np.asarray(p, float) for p in arch)
    root, half = (a + b) / 2, (b - a) / 2
    reach = tip - root
    t = np.linspace(np.pi + legs, -legs, 90)[:, None]
    line = resampled(root + half * np.cos(t) + reach * np.sin(t), ROPE_STEP)
    v, u = np.meshgrid(np.linspace(0, 0.992, 18), np.linspace(-1, 1, 22), indexing='ij')
    sheet = root + (u * np.sqrt(1 - v ** 2))[..., None] * half + v[..., None] * reach
    at, up = ground.lay(sheet)
    wound = laid(ground, line, ROPE_LIFT, 0.22)          # stiff enough to turn the dome's edge without a kink
    return [slab(at + (0.01 + STEP_UP * v[..., None]) * up, at - 0.3 * up), rope(*wound), solder(*wound)]


def head_feathers() -> m3.Manifold:
    arches = [mm(arch) for arch in traced.SCALES] + chin_row()
    return union([part for arch in arches for part in feather(Dome(), arch)])


def chin_row() -> list[np.ndarray]:
    """One more row low on the chin, either side of the beak, where the photo looks along the metal and shows only an edge. decided"""
    out = []
    for first in (-122, -80):
        for a in np.radians(first + 8.4 * np.arange(5)):
            around = np.stack([np.cos([a - .07, a, a + .07]), np.sin([a - .07, a, a + .07])], 1) * [RIM_X, RIM_Y]
            out.append(around / share(around)[:, None] * np.array([.950, .988, .950])[:, None])
    return out


# ---------------------------------------------------------------- eyes

@dataclass(frozen=True)
class Eye:
    """The frame of one eye: Z out of the dome, at the middle of its stone."""
    at: np.ndarray
    axes: np.ndarray                                     # rows: x, y, z

    @classmethod
    def on(cls, pixel) -> Eye:
        at, up = Dome().lay(mm([pixel]))
        x = unit(np.cross([0, 1, 0], up[0]))
        return cls(at[0], np.stack([x, np.cross(up[0], x), up[0]]))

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


SEAT = 0.10                                             # mm the stone's flat back stands over the dome's top


def round_line(radius: float, step: float = ROPE_STEP) -> np.ndarray:
    return np.linspace(0, 2 * np.pi, int(2 * np.pi * radius / step), endpoint=False)


def bezel() -> m3.Manifold:
    """The stone's cup, in the eye's frame: a wall with a lobed edge, a loop of wire on each lobe, as the photo's cut fringe."""
    a = round_line(STONE / 2)
    lobe = np.abs(np.cos(a * FRINGE / 2)) ** .5
    top = SEAT + 0.95 + 0.35 * lobe                      # rule BZ-015: a third of a cabochon's height, 1.07, stands in it
    r0 = STONE / 2 + BEZEL_FIT
    lip, foot = r0 + BEZEL_LIP, r0 + BEZEL_WALL
    section = [(r0, None), (lip - .06, None), (lip, -.08), (foot, -.95), (foot, -1.9), (r0, -1.9)]
    rings = np.stack([np.stack([r * np.cos(a), r * np.sin(a), top if z is None else (top + z if z > -1 else np.full_like(a, z))], 1)
                      for r, z in section], 1)
    floor = m3.Manifold.cylinder(1.9 + SEAT, r0 + .1, r0 + .1, 160).translate((0, 0, -1.9))
    return union([skin(rings, True), floor, *(fringe_loop(2 * np.pi * k / FRINGE, lip) for k in range(FRINGE))])


def fringe_loop(angle: float, radius: float) -> m3.Manifold:
    a = round_line(0.5, 0.06)
    out, across = np.array([np.cos(angle), np.sin(angle), 0]), np.array([-np.sin(angle), np.cos(angle), 0])
    lean = unit(0.45 * out + np.array([0, 0, 1.0]))
    middle = (radius + 0.02) * out + np.array([0, 0, SEAT + 0.78])
    line = middle + 0.55 * np.cos(a)[:, None] * across + 0.40 * np.sin(a)[:, None] * lean
    return wire(line, np.broadcast_to(np.cross(across, lean), line.shape), THIN_WIRE, True)


def eye(e: Eye) -> m3.Manifold:
    parts = [e.place(bezel()), rope(*e.ring(4.95, 0.15, round_line(4.95)), ROPE, True),
             wire(*e.ring(5.55, 0.12, round_line(5.55)), 0.38, True), wire(*e.ring(7.0, 0.14, round_line(7.0)), 0.46, True)]
    a = round_line(5.0)                                  # solder between cup, rope and ring: no slit a printer would close
    band = [e.ring(q, lift, a)[0] for q, lift in ((4.60, .22), (5.50, .22), (5.50, -.40), (4.60, -.40))]
    parts.append(skin(np.stack(band, 1), True))
    n = 17                                               # photo: scallops between the two plain rings
    t = np.linspace(0, np.pi, 40)
    for k in range(n):
        angle = 2 * np.pi * (k + .5) / n + 0.40 * 2 * np.pi / n * np.cos(t)
        parts.append(wire(*e.ring(5.62 + 0.98 * np.sin(t), 0.09, angle), THIN_WIRE))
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
    drills = [m3.CrossSection([spline(mm(px), .06, True)], m3.FillRule.NonZero).offset(-.28, m3.JoinType.Round).offset(.10, m3.JoinType.Round)
              for px in traced.NOSTRILS]                 # inside the wire, with no corner sharper than a printer draws
    return union([d.extrude(7).translate((0, 0, 5)) for d in drills]) - Beak().body().translate((0, 0, -NOSTRIL))


def beak() -> m3.Manifold:
    face = Face()
    parts = [Beak().body()]
    parts += [wire(*laid(face, spline(mm(px), .07), 0.13, 0.3), 0.44) for px in traced.RIDGES]
    parts += [wire(*laid(face, spline(mm(px), .06, True), 0.08), 0.42, True) for px in traced.NOSTRILS]
    parts += [ball(laid(face, mm([px]), 0.38)[0][0], 0.50) for px in traced.BEAK_GRAINS]
    return union(parts)


def forehead() -> m3.Manifold:
    """Each petal's wire in two halves: its ends come closer than its own thickness, and one skin must not cross itself."""
    out = []
    for px in traced.PETALS:
        line, up = laid(Face(), spline(mm(px), ROPE_STEP), ROPE_LIFT, 0.3)
        top = int(np.argmax(line[:, 1]))
        for half in (slice(None, top + 2), slice(top - 1, None)):
            out += [rope(line[half], up[half]), solder(line[half], up[half])]
    return union(out)


EAR_Z = (0.25, 1.05)                                    # an ear's sheet, back and front. decided; the back photo shows it flat


def inside(outline: np.ndarray, points: np.ndarray) -> np.ndarray:
    from matplotlib.path import Path as Outline
    return Outline(outline).contains_points(points)


def ear(pixels) -> m3.Manifold:
    line = spline(mm(pixels), .07)
    ground = Flat(EAR_Z[1])
    sheet = np.vstack([line, 0.72 * line[-1], 0.72 * line[0]])
    parts = [prism(sheet, *EAR_Z), wire(*laid(ground, line, 0.05), 0.76)]
    parts += [ball((*p, EAR_Z[1] + 0.16), 0.29) for p in ear_grains(line)]
    return union(parts)


def ear_grains(line: np.ndarray) -> np.ndarray:
    """Grains in offset rows along the ear's longer side, clear of its wire and of the rim's rope."""
    pitch = traced.EAR_GRAIN_PITCH / traced.PX_PER_MM
    corner = line[np.argmax(np.linalg.norm(line, axis=1))]
    along = unit(line[0] - line[len(line) // 3])
    rows = np.array([[(i + .5 * (j % 2)) * pitch, j * pitch * np.sqrt(3) / 2] for i in range(-20, 21) for j in range(-20, 21)])
    p = corner + rows @ np.stack([along, [-along[1], along[0]]])
    gap = np.linalg.norm(p[:, None] - line[None], axis=2).min(1)
    beyond = share(p * np.divide([RIM_X, RIM_Y], [RIM_X + .72, RIM_Y + .72]))
    return p[inside(np.vstack([line, 0.72 * line[-1], 0.72 * line[0]]), p) & (gap > .56) & (beyond > 1)]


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
    line, out = oval(0.12)
    return band + rope(np.c_[line, np.full(len(line), 0.62)], np.c_[out, np.zeros(len(out))], ROPE, True)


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
    worn = head_feathers() - union([*(eye_clear(e) for e in eyes), Beak(-BEAK_CLEAR).body()])
    half = len(traced.TUFTS) // 2
    front = union([dome_solid(0), worn, *(eye(e) for e in eyes), beak(), forehead(), *(ear(px) for px in traced.EARS),
                   tuft(traced.TUFTS[:half]), tuft(traced.TUFTS[half:])])
    hollow = union([dome_solid(wall), Beak(NOSTRIL + wall - .1).body()])
    shell = front - hollow - nostrils()
    whole = union([shell, rim(), *(within(part) for part in (hinge(), catch(), safety_loop()))])
    return outer_shell(whole - union([push_hole(e) for e in eyes])).set_tolerance(WELD).simplify(FACET)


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
                       findings=(('pin stem and rivet', pin_stem()),))


# ---------------------------------------------------------------- pictures

def banded(stone: export.Stone) -> list[tuple[str, trimesh.Trimesh]]:
    """The agate's bands, for the picture only: the engine has one colour per stone. Radii from the photo."""
    gem = seats.trimesh_to_manifold(export.gem_mesh(stone))
    frame = seats.frame_at(np.asarray(stone.position), np.asarray(stone.direction))[:3, :4]
    out, left = [], gem
    for radius, name in ((2.85, 'enamel_brown'), (3.42, 'enamel_white'), (3.68, 'enamel_brown'), (9, 'enamel_white')):
        band, left = left.split(m3.Manifold.cylinder(9, radius, radius, 96).translate((0, 0, -2)).transform(frame))
        out.append((name, seats.manifold_to_trimesh(band)))
    return out


PICTURE = (1200, 780, 2800, 2120)                       # the part of the photo that holds the brooch


def pictures(metal: trimesh.Trimesh, out: Path, views=('photo', 'front', 'side', 'under'), box=None, size: int = 1500) -> dict:
    extras = [b for s in stones() for b in banded(s)] + [('yellow', pin_stem())]
    return look.render(metal, [], the_camera(PICTURE), out, 'yellow', views=views, size=size, extras=extras, box=box)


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

def signed(photo: Path, out: Path, version: str) -> None:
    p = build(photo, version)
    rep = checklist.sign_off(p.metal, p.stones, p.order, out / version, p.photo_stones, findings=p.findings,
                             remarks=('stones: two banded agate cabochons 8.0 mm, dark middle, set after casting',
                                      'pin stem: hard 18k wire 0.9 mm, riveted through the hinge after casting'))
    print(version, 'castable', rep['castable'], rep['grams'], 'g', rep['size_mm'], rep['faces'], 'faces', rep['failing'])


def drawn(photo: Path, out: Path) -> None:
    metal = trimesh.load(json.loads((out / 'standard/sign_off.json').read_text())['files']['stl'])
    views = pictures(metal, out / 'views')
    from PIL import Image
    look.sheet(Image.open(photo).crop(PICTURE), views).save(out / 'sheet.png')


def main(photo: str, out: str, stage: str = 'all') -> int:
    photo, out = Path(photo).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    start = time.time()
    if stage == 'all':
        for one in (*WALLS, 'drawn'):
            subprocess.run([sys.executable, __file__, str(photo), str(out), one], check=True)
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
