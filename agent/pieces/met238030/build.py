"""Owl-head brooch after The Met 238030 (Castellani, about 1860): 18k yellow, two banded agates, one casting.

    python agent/pieces/met238030/build.py DP-12990-011.jpg out/            # from the repository's root, engine environment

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
from dataclasses import dataclass, replace
from functools import cached_property, lru_cache
from pathlib import Path

import manifold3d as m3
import numpy as np
import trimesh
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, grey_closing, map_coordinates
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import export
import final_check
import seats
import traced
from bench import camera, checklist, finish, look, piece, pin_catch
from bench.solids import resampled, spline

WALLS = {'standard': 0.68, 'lightweight': 0.55}         # mm of shell under the feathers: over 25 g cloth does not carry it. decided
RIM_X, RIM_Y, SQUARE = 20.25, 16.70, 2.2                # photo: the oval inside the rim's rope, a little squarer than an ellipse
EASE = 0.02                                             # of the oval: how gently places at its edge are drawn in
SKIRT, DOME = 0.5, 7.4                                  # mm: upright wall at the back, then the dome. decided (museum: 11 in all)
FULL = 2.1                                              # the dome's section: 2 = ellipse, more = fuller shoulders. decided
ROPE, ROPE_LEAD = 0.58, 0.84                            # mm. photo: 21-23 px across, a strand every 15-16 px
RIM_WIRE, ROPE_Z = 0.80, 1.20                            # photo of the back; the rope's middle over it: over the ears' sheets
RIM_ROPE = 0.64                                         # photo: 23-24 px
STRAND, OFF = 0.335, 0.165                              # of a rope's thickness: a strand's radius, and how far its middle lies off
GROOVE = 0.25                                           # how round the groove between two strands is: 0 a knife cut
BEND = 0.8                                              # a wire's radius over its tightest bend's: at 1 its skin folds
ROUND_END = 0.24                                        # mm of a rope's end that is rounded off
SEAM_END = 0.55                                         # mm over which the solder beside a rope runs out before the rope's end
ROPE_LIFT = 0.17                                        # the rope's middle over the metal it lies on
ROPE_STEP = 0.046                                       # mm, facets along a wire: at 0.056 a strand still turns 6 deg a facet, the bar is 5
LEGS = 0.38                                             # photo: rad the wire runs on past the half round, between its neighbours
STEP_UP = 0.16                                          # a feather's tip over the one it covers; its rope stands 0.4 higher still. decided
DISH = 0.10                                             # photo: its sheet lies a little hollow between its wires, as hammered. decided
STONE = 8.0                                             # photo: 7.9-8.05; a calibrated cabochon
BEZEL_WALL, BEZEL_FIT = 0.80, 0.04                      # rule: seat_rules.bezel_walls(8, 18) asks 0.8 at the base
NOSTRIL = 1.2                                           # mm deep. decided
POCKET = 6.4                                            # mm: the room under the stone; a 0.8 mm ledge carries it. decided
LOOP_WIRE = 0.36                                        # photo: 0.30-0.35; half sunk in the sheet, so that it is a ridge and no free wire
PETALS_ROUND = 17                                       # photo: loops of the setting, 57 px apart
FACET, WIRE_SIDES = 0.00015, 76                         # mm the facets may leave the skin by; a wire's sides, under the bar's 5 deg each
WELD = 0.0004                                            # mm: shorter edges go, or one closes up when the STL is welded
CRUMB = 0.01                                            # mm3: a chip smaller than this is dust of a cut, not a part
PIN_X, PIN_Y, PIN_LONG, SEATED = 0.2, 1.9, 39.2, 0.40                # photo of the back: the pin lies a little above the middle, from rim to rim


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
    """A wire's skin. One that comes back to itself would cross itself, so it is made in lengths, and each length starts with a
    cone inside the one before: two flat ends face to face only just touch, and the STL's pinch there gets a rod of metal.
    For round sections only: a hollow one has its middle outside the metal."""
    if closed or not meets_itself(rings):
        return skin(rings, closed)
    cuts, parts = np.linspace(0, len(rings) - 1, pieces + 1).astype(int), []
    for a, b in zip(cuts, cuts[1:]):
        length = rings[a:b + 1]
        if a:
            root = rings[a - 6]
            length = np.concatenate([[root.mean(0) + .4 * (root - root.mean(0))], length])
        parts.append(skin(length))
    return union(parts)


def meets_itself(rings: np.ndarray) -> bool:
    """Whether two places of a wire, more than a half turn apart along it, lie closer than its thickness."""
    line = rings.mean(1)
    thick = 2 * np.linalg.norm(rings - line[:, None], axis=2).max()
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    pairs = cKDTree(line).query_pairs(thick, output_type='ndarray')
    return bool(len(pairs) and (np.abs(run[pairs[:, 0]] - run[pairs[:, 1]]) > 1.7 * thick).any())


def slab(top: np.ndarray, bottom: np.ndarray) -> m3.Manifold:
    """The solid between two sheets of points (n, k, 3) with the same grid."""
    return skin(np.concatenate([top, bottom[:, ::-1]], 1))


def ball(at, radius: float) -> m3.Manifold:
    return m3.Manifold.sphere(radius, 48 + 8 * round(4 * radius)).translate(tuple(map(float, at)))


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
        soft = self.edge - EASE                          # from here on ever closer to the edge: no two places fall on one
        far = r > soft if EASE and self.edge < 1 else r > np.inf
        new = np.where(far, self.edge - EASE * np.exp(-(r - soft) / EASE), np.minimum(r, self.edge))
        xy = xy * new / np.maximum(r, 1e-9)
        r, z = new, self.height(xy)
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


# The beak's body per row of traced.BEAK, mm: how high its middle line runs, how far it reaches out of that line and back into
# the head. It leaves the forehead level, bows out, narrows and hooks down over the rim. decided: the photo is square on
BEAK_LINE = [6.9, 7.1, 7.35, 7.55, 7.65, 7.65, 7.5, 7.3, 6.9, 6.25, 5.35, 4.35, 3.35, 2.6]
BEAK_OUT = [0.8, 1.25, 1.6, 1.85, 2.0, 2.05, 2.05, 2.0, 1.9, 1.7, 1.45, 1.15, 0.85, 0.65]
BEAK_BACK = [1.6, 2.2, 2.6, 3.0, 3.0, 3.0, 3.0, 2.9, 2.6, 2.2, 1.7, 1.15, 0.8, 0.6]
DENT = (-.20, -7.60, 4.40), (3.02, 5.04, 3.70), -.40     # the dent behind the beak: an egg's middle and half axes, mm, and its tilt. decided
BLEND_BOWL = 1.4                                        # mm over which it runs out into the bowl. decided
BLEND_BROW, BLEND_CHIN = 1.4, 0.9                       # mm over which it flows into the head, at the brow and at the hook. decided
BEAK_GRID = 0.08                                        # mm, the grid its field lies on
FULL_CHEEK = 2.3                                        # its section: 2 = an oval, more = fuller cheeks. decided
BEAK_BOX = ((-7.2, -18.6, 1.2), (7.2, -1.4, 11.2))


@dataclass(frozen=True)
class Spine:
    """The beak's middle line and the oval round it at each of its points."""
    at: np.ndarray
    along: np.ndarray
    out: np.ndarray
    size: np.ndarray                                     # half width, reach outwards, reach back

    @classmethod
    def traced(cls) -> Spine:
        px = np.array(traced.BEAK, float)
        left, right = mm(px[:, [1, 0]]), mm(px[:, [2, 0]])
        table = np.c_[(left + right) / 2, BEAK_LINE, (right - left)[:, 0] / 2, BEAK_OUT, BEAK_BACK]
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(table[:, :3], axis=0), axis=1))]
        fine = np.linspace(0, run[-1], 700)
        table = gaussian_filter1d(PchipInterpolator(run, table)(fine), 0.45 / fine[1], axis=0, mode='nearest')
        along = unit(np.gradient(table[:, :3], axis=0))
        out = unit(np.cross([1.0, 0, 0], along))
        return cls(table[:, :3], along, out * np.sign(out[:, 2:]), table[:, 3:])

    def distance(self, p: np.ndarray) -> np.ndarray:
        """About how far outside the beak's oval, mm; its end is rounded like its sides."""
        k = cKDTree(self.at).query(p)[1]
        v, (half, high, back) = p - self.at[k], self.size[k].T
        x, y, z = v[:, 0], np.einsum('ij,ij->i', v, self.out[k]), np.einsum('ij,ij->i', v, self.along[k])
        deep = np.where(y > 0, high, back)
        scale = np.stack([half, deep, np.minimum(half, high)], 1)
        q = np.maximum(np.abs(np.stack([x, y, z], 1)) / scale, 1e-9)
        r = (q ** FULL_CHEEK).sum(1) ** (1 / FULL_CHEEK)
        return (r - 1) * r ** (FULL_CHEEK - 1) / np.linalg.norm(q ** (FULL_CHEEK - 1) / scale, axis=1)


@dataclass(frozen=True)
class Field:
    """Distance to a skin on a grid, negative in the metal."""
    d: np.ndarray

    def read(self, p: np.ndarray, of: np.ndarray | None = None) -> np.ndarray:
        at = (np.asarray(p) - BEAK_BOX[0]) / BEAK_GRID
        return map_coordinates(self.d if of is None else of, np.moveaxis(at, -1, 0), order=1, mode='nearest')

    @cached_property
    def slope(self) -> list[np.ndarray]:
        return np.gradient(self.d, BEAK_GRID)

    def way_out(self, p: np.ndarray) -> np.ndarray:
        return unit(np.stack([self.read(p, g) for g in self.slope], -1))

    def onto(self, p: np.ndarray) -> np.ndarray:
        """Points near the skin, moved onto it."""
        for _ in range(12):
            g = np.stack([self.read(p, g) for g in self.slope], -1)
            p = p - (np.clip(self.read(p), -.3, .3) / np.maximum((g ** 2).sum(-1), .2))[..., None] * g
        return p

    @cached_property
    def top(self) -> np.ndarray:
        """Per column of the grid the height of the skin seen from in front."""
        inside, n = self.d < 0, self.d.shape[2]
        k = np.clip(n - 1 - np.argmax(inside[:, :, ::-1], axis=2), 0, n - 2)
        a, b = (np.take_along_axis(self.d, i[..., None], 2)[..., 0] for i in (k, k + 1))
        return np.where(inside.any(2), BEAK_BOX[0][2] + (k + a / (a - b)) * BEAK_GRID, -9.0)

    def solid(self) -> m3.Manifold:
        from skimage.measure import marching_cubes
        shut = np.pad(np.where(np.abs(self.d) < 1e-5, 1e-5, self.d), 1, constant_values=1.0)
        v, f, _, _ = marching_cubes(shut, 0.0, spacing=(BEAK_GRID,) * 3)
        return solid(v + np.array(BEAK_BOX[0]) - BEAK_GRID, f)


def beak_grid() -> np.ndarray:
    lo, hi = np.array(BEAK_BOX)
    return np.stack(np.meshgrid(*(np.arange(a, b, BEAK_GRID) for a, b in zip(lo, hi)), indexing='ij'), -1)


@lru_cache(1)
def beak_field() -> Field:
    """Beak and head run together: no line where one ends and the other starts. The head lies .05 mm low in it, so that away
    from the beak the exact dome is the skin."""
    p = beak_grid()
    y = p[0, :, 0, 1]
    xy = p[:, :, 0, :2]
    _, up = Dome().lay(xy)
    head = (p[..., 2] - Dome().height(xy)[..., None]) * np.maximum(up[..., 2], .25)[..., None] + .05
    beak = Spine.traced().distance(p.reshape(-1, 3)).reshape(head.shape)
    reach = np.interp(y, mm([[0, 1740], [0, 1650]])[:, 1], [BLEND_CHIN, BLEND_BROW])[None, :, None]
    near = np.maximum(reach - np.abs(head - beak), 0) / reach
    return Field(gaussian_filter(np.minimum(head, beak) - near ** 2 * reach / 4, 1.5))


@lru_cache(1)
def beak_depth() -> np.ndarray:
    """How deep each point of the grid lies under the skin of head and beak."""
    d = beak_field().d
    return distance_transform_edt(np.pad(d < 0, 1, mode='edge'), sampling=BEAK_GRID)[1:-1, 1:-1, 1:-1]


@lru_cache(2)
def beak_hollow(skin_mm: float) -> m3.Manifold:
    """The room behind the beak, `skin_mm` inside its skin everywhere."""
    return Field(gaussian_filter(skin_mm - beak_depth(), 2.0)).solid()


@lru_cache(2)
def bowl_dip(wall: float) -> m3.Manifold:
    """A smooth dent behind the beak that runs out into the bowl without an edge, as the back photo shows one smooth bowl. It
    is an egg, the largest that keeps the nostrils' depth and a wall over it, and no copy of the beak: that one had creases."""
    p, deep = beak_grid(), beak_depth()
    xy = p[:, :, 0, :2]
    _, up = Dome().lay(xy)
    bowl = (p[..., 2] - Dome().height(xy)[..., None]) * np.maximum(up[..., 2], .25)[..., None] + wall + .02
    middle, half, tilt = DENT
    v = p - middle
    v = np.stack([v[..., 0], v[..., 1] * np.cos(tilt) + v[..., 2] * np.sin(tilt), v[..., 2] * np.cos(tilt) - v[..., 1] * np.sin(tilt)], -1)
    r = np.sqrt(((v / half) ** 2).sum(-1))
    egg = (r - 1) * r / np.maximum(np.sqrt(((v / np.square(half)) ** 2).sum(-1)), 1e-9)
    near = np.maximum(BLEND_BOWL - np.abs(bowl - egg), 0) / BLEND_BOWL
    dip = gaussian_filter(np.maximum(np.minimum(bowl, egg) - near ** 2 * BLEND_BOWL / 4, egg - 2 * BLEND_BOWL), 2.0)
    least = deep[(dip < 0) & (bowl > .05)].min()
    if least < wall - .06:
        raise ValueError(f'the dent behind the beak leaves {least:.2f} mm of {wall}')
    return Field(dip).solid()


@dataclass(frozen=True)
class Face:
    """Dome and beak together: what a wire on the forehead or the beak lies on."""

    def height(self, xy: np.ndarray) -> np.ndarray:
        at = (np.asarray(xy) - BEAK_BOX[0][:2]) / BEAK_GRID
        seen = map_coordinates(beak_field().top, np.moveaxis(at, -1, 0), order=1, mode='constant', cval=-9.0)
        return np.maximum(Dome().height(xy), seen)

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


def unkinked(line: np.ndarray, up: np.ndarray, radius: float) -> tuple[np.ndarray, np.ndarray]:
    """The line with every bend eased until it is wider than the wire is thick: in a tighter one the wire's skin folds over itself."""
    for _ in range(200):
        t = unit(np.gradient(line, axis=0))
        bend = np.linalg.norm(np.gradient(t, axis=0), axis=1) / np.linalg.norm(np.gradient(line, axis=0), axis=1)
        tight = np.flatnonzero(bend * radius > BEND)
        if not len(tight):
            return line, up
        near = np.abs(np.arange(len(line))[:, None] - tight).min(1)
        k = np.clip(1.5 - near / 12, 0, 1)[:, None]                      # full at the bend, nothing 18 points from it
        k[0] = k[-1] = 0
        line = line + k * (gaussian_filter1d(line, 3, axis=0, mode='nearest') - line)
        up = unit(up + k * (gaussian_filter1d(up, 3, axis=0, mode='nearest') - up))
    raise ValueError(f'a wire of radius {radius} still folds at {line[tight[0]].round(2).tolist()}')


def wire(line: np.ndarray, up: np.ndarray, diameter: float, closed: bool = False) -> m3.Manifold:
    if not closed:
        line, up = unkinked(line, up, diameter / 2)
    side, out = frames(line, up, closed)
    a = np.linspace(0, 2 * np.pi, WIRE_SIDES, endpoint=False)[None, :, None]
    return bent(line[:, None] + diameter / 2 * (np.cos(a) * side[:, None] + np.sin(a) * out[:, None]), closed)


def eased_ends(line: np.ndarray, up: np.ndarray, over: float, start: bool = True, turn: float = 5.0) -> tuple[np.ndarray, np.ndarray]:
    """The line with steps that shorten towards its ends, so that an end rounded off over `over` mm turns `turn` degrees a facet."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    near = over * (1 - np.cos(np.radians(np.arange(0, 90, turn))))
    inner = s[(s > (over if start else -1)) & (s < s[-1] - over)]
    at = np.r_[near if start else [], inner, s[-1] - near[::-1]]
    return tuple(np.stack([np.interp(at, s, q[:, k]) for k in range(3)], 1) for q in (line, up))


def rope(line: np.ndarray, up: np.ndarray, diameter: float = ROPE, closed: bool = False, around: int = 28) -> m3.Manifold:
    """Two strands turned round each other: their outline, turned along the line. Closed: the turns come out whole."""
    if not closed:
        line, up = eased_ends(*unkinked(line, up, diameter / 2), ROUND_END)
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


def solder(line: np.ndarray, up: np.ndarray, edge: bool = False) -> m3.Manifold:
    """The seam a rope sits in, so that no slit narrower than a printer's pixel stays beside the rope. It ends round and low
    under the rope's own round end: nothing of it stands past the rope. `edge`: the rope is the piece's own edge there, as on the
    loose feathers, and the seam keeps under it on its outer side."""
    line, up = eased_ends(*unkinked(line, up, .40), SEAM_END)
    side, out = frames(line, up, False)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    near = np.clip(np.minimum(s, s[-1] - s) / SEAM_END, 0, 1)
    k = np.maximum(np.sqrt(1 - (1 - near) ** 2), .15)[:, None]
    foot = .27 if edge else .15                          # its outer side stands free there: over 0.25 thick, as it casts
    x, z = np.array([(-.28, .07), (-.40, -foot), (.40, -foot), (.28, .07)][::-1]).T
    x, z = x * k, -foot + (z + foot) * k - ROPE_LIFT
    if edge:
        outer = np.sign(((line - line[[0, -1]].mean(0)) * side).sum(1))[:, None]
        x = np.where(x * outer > EDGE_SEAM, EDGE_SEAM * outer, x)
    return bent(line[:, None] + x[..., None] * side[:, None] + z[..., None] * out[:, None])


def shade(line: np.ndarray, up: np.ndarray, wide: float = 0.305, high: float = 0.10, low: float = -0.30) -> m3.Manifold:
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


def sheet(ground, arch, over: float = 0.0) -> m3.Manifold:
    """A scale's tongue: it comes out of the metal and rises to its tip. over: mm its skin is lifted, for its finish."""
    a, tip, b = (np.asarray(p, float) for p in arch)
    root = (a + b) / 2
    v, u = np.meshgrid(np.linspace(0, 0.992, 28), np.linspace(-1, 1, 34), indexing='ij')
    at, up = ground.lay(root + (u * np.sqrt(1 - v ** 2))[..., None] * (b - a) / 2 + v[..., None] * (tip - root))
    rise = (STEP_UP + .001) * v ** 2.5 - .001 + DISH * u ** 2 * v ** 2 * (3 - 2 * v) * (1 - v)       # leaves the metal flat: no crease
    return slab(at + (rise + over)[..., None] * up, at - 0.3 * up)


def feather(ground, arch, legs: float = LEGS, edge: bool = False) -> list[m3.Manifold]:
    """One scale: its sheet, and the rope that stands round its edge."""
    wound = scale_rope(ground, arch, legs)
    return [sheet(ground, arch), rope(*wound), solder(*wound, edge)]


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

    def ring(self, radius, lift: float, angles: np.ndarray, over_beak: bool = False) -> tuple[np.ndarray, np.ndarray]:
        """Points round the eye laid on the dome, looking down the eye's own axis."""
        r = np.broadcast_to(radius, angles.shape)
        p = self.at + (r * np.cos(angles))[:, None] * self.axes[0] + (r * np.sin(angles))[:, None] * self.axes[1]
        for _ in range(12):                              # slide down the axis until the point is on the dome
            p = p - ((p[:, 2] - Dome().height(p[:, :2])) * 0.8)[:, None] * self.axes[2]
        return laid(Face(), p[:, :2], lift, .35) if over_beak else laid(Dome(), p[:, :2], lift)

    def band(self, inner: float, outer: float, high: float, low: float) -> m3.Manifold:
        """A flat ring on the dome, from `low` to `high` mm over it."""
        a = round_line(5.0)
        return skin(np.stack([self.ring(r, z, a)[0] for r, z in ((inner, high), (outer, high), (outer, low), (inner, low))], 1), True)


SEAT = 0.55                                             # mm the stone's flat back stands over the dome's top
EYE_UP = 0.8                                            # photo: the bands lie 0.3 mm off the stone's middle, so it leans less than the dome


def round_again(line: np.ndarray, up: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A closed line whose two ends were evened out apart: the joint too."""
    n = len(line)
    return tuple(gaussian_filter1d(np.vstack([v, v, v]), 4, axis=0)[n:2 * n] for v in (line, up))


def round_line(radius: float, step: float = ROPE_STEP) -> np.ndarray:
    return np.linspace(0, 2 * np.pi, int(2 * np.pi * radius / step), endpoint=False)


def bezel(cups: bool = True) -> m3.Manifold:
    """The stone's cup, in the eye's frame: a plain wall, and cups on tongues over it that will be pressed to the stone."""
    r0 = STONE / 2 + BEZEL_FIT
    a = round_line(r0)
    section = [(LEDGE_R - .2, BASE), (r0 + BEZEL_WALL, BASE), (r0 + BEZEL_WALL + .06, -2.7), (LEDGE_R - .2, -2.7)]
    wall = skin(np.stack([np.stack([r * np.cos(a), r * np.sin(a), np.full_like(a, SEAT + z)], 1) for r, z in section][::-1], 1), True)
    floor = m3.Manifold.cylinder(2.3 + SEAT + .01, LEDGE_R, LEDGE_R, 160).translate((0, 0, -2.3))
    return union([wall, floor, *(setting_petal(k) for k in range(PETALS_ROUND if cups else 0))])


def setting_petal(k: int, set_: bool = False, lip: bool = False) -> m3.Manifold:
    """photo: a wide shell with a round lip, one shoulder to shoulder with the next, no two alike, the rope close behind them.
    Each stands on a tongue of its own. As cast it is clear of the stone; `set_`: the same cup with its tongue bent until
    the cup touches the stone. Nothing is added or taken away by that. `lip`: only the skin of its lip, which is rubbed bright."""
    dice = np.random.default_rng(1860 + k)
    wide = CUP_RIM[0] * dice.uniform(.97, 1.01)
    turn, lean, up, where, wave = dice.uniform([-.4, -3, -.04, 0, .6], [.4, 3, .04, 6.28, 1])
    a = round_line(.6, .05)
    uneven = 1 + .022 * wave * np.sin(2 * a + where) + .014 * wave * np.sin(3 * a + 2 * where)      # as made by hand

    def full(v: np.ndarray) -> np.ndarray:
        return np.sign(v) * np.abs(v) ** (2 / CUP_SQUARE)

    def ring(half_wide: float, half_deep: float, z: float, middle: float, tilt: float, hand: float = 0.0) -> np.ndarray:
        by = 1 + hand * (uneven - 1)
        q, t = half_deep * full(np.sin(a)) * by, np.radians(tilt)
        return np.c_[half_wide * full(np.cos(a)) * (1 + CUP_FAN * np.sin(a) * (half_wide > TONGUE[0] / 2 + .01)) * by, middle + q * np.cos(t), SEAT + z + q * np.sin(t) + .8 * hand * (uneven - 1)]

    deep, high, lean = CUP_RIM[1], CUP_HIGH + up, CUP_LEAN + lean
    sin, cos = np.sin(np.radians(lean)), np.cos(np.radians(lean))
    middle = STONE / 2 + CUP_OFF + (deep + CUP_WIRE / 2) * cos
    foot = STONE / 2 + BEZEL_FIT + TONGUE[1] / 2

    def bowl(less: float, depth: float, over: float = 0.0) -> np.ndarray:
        """Half a hollow egg that hangs from the lip, square to it: `less` in from the lip's middle, `depth` deep."""
        rows = [(1, -over)] if over else []
        rows += [((1 - d ** 2.3) ** (1 / 2.3), d) for d in np.sin(np.linspace(0, np.pi / 2, 16))]
        return np.stack([ring((wide - less) * max(c, .04), (deep - less) * max(c, .04), high, middle, lean, c)
                         + depth * d * np.array([0, sin, -cos]) for c, d in rows])

    rim = ring(wide, deep, high, middle, lean, 1)
    way = np.broadcast_to([0., -sin, cos], rim.shape)
    top = high - (deep - .10) * sin - .05                # the tongue ends inside the cup's inner wall
    tongue = [ring(w / 2, TONGUE[1] / 2, z, foot, 0) for w, z in ((FOOT, BASE - .4), *((FOOT, z) for z in np.linspace(BASE, top, 9)))]
    cup = skin(bowl(-(CUP_WIRE / 2 - .01), CUP_DEEP + .25)[::-1]) + skin(np.stack(tongue)).trim_by_plane((0, sin, -cos), -(SEAT + high) * cos + middle * sin)
    cup = cup - skin(bowl(CUP_IN, CUP_DEEP, 1.0)[::-1]) + wire(rim, way, CUP_WIRE, True)
    drop = m3.Manifold.cylinder(9, STONE / 2 + BEZEL_FIT, STONE / 2 + BEZEL_FIT, 360).translate((0, 0, SEAT + BASE))
    h = np.linspace(0, 1, 25)                            # a shallow hollow under the lip, so that the lip is what touches the stone
    groove = np.c_[STONE / 2 + BEZEL_FIT + BACKED * np.sin(np.pi * h) ** 1.2, SEAT + .09 + h * (top - .11)]
    drop += m3.Manifold.revolve(m3.CrossSection([np.vstack([[3.5, groove[0, 1]], groove, [3.5, groove[-1, 1]]])]), 360)
    cup -= drop                                          # the stone's way in
    if set_:
        by = pressed(cup, foot, k)
        cup = by(wire(rim, way, CUP_WIRE + .05, True) if lip else cup)
    return cup.rotate((0, 0, 360 * (k + .5) / PETALS_ROUND + turn - 90))


def pressed(cup: m3.Manifold, foot: float, k: int):
    """How the setter leaves the cast cup, as a move of its metal: its tongue an arc over TONGUE_FREE whose middle keeps its length, the cup over it
    turned whole, until it touches the stone."""

    def bend(p: np.ndarray, by: float) -> np.ndarray:
        up = p[:, 2] - SEAT - BASE
        t = by * np.clip(up / TONGUE_FREE, 0, 1)
        on, over, arc = p[:, 1] - foot, np.maximum(up - TONGUE_FREE, 0), TONGUE_FREE / by
        return np.stack([p[:, 0], foot - arc * (1 - np.cos(t)) + on * np.cos(t) - over * np.sin(t),
                         SEAT + BASE + np.minimum(up, 0) + arc * np.sin(t) + on * np.sin(t) + over * np.cos(t)], -1)

    at = np.asarray(cup.refine_to_length(.1).to_mesh().vert_properties)[:, :3].astype(float)
    at = at[at[:, 2] > SEAT + .02]
    low, high = 1e-6, np.radians(50)
    for _ in range(16):
        half = (low + high) / 2
        p = bend(at, half)
        free = (np.hypot(p[:, 0], p[:, 1]) - stone_radius(p[:, 2] - SEAT - .01)).min() > TOUCH
        low, high = (half, high) if free else (low, half)
    BENT[k] = low

    def drawn(v: np.ndarray) -> np.ndarray:              # under the stone's edge, out of sight, the 0.03 mm it moves there is not drawn
        w = np.clip((v[:, 2] - SEAT + .04) / .2, 0, 1)[:, None]
        return v + w * w * (3 - 2 * w) * (bend(v, low) - v)

    return lambda part: part.refine_to_length(.1).warp_batch(drawn)


@lru_cache(maxsize=1)
def stone_profile() -> tuple[np.ndarray, np.ndarray]:
    """The cabochon as the engine draws it: its radius at each height over its edge."""
    at = export.Stone('cabochon', (STONE, STONE), (0., 0., 0.), (0., 0., 1.), 'bezel', (1., 0., 0.), material='banded_agate')
    v = np.asarray(export.gem_mesh(at).vertices)
    z, n = np.unique(v[:, 2].round(4), return_inverse=True)
    r = np.zeros(len(z))
    np.maximum.at(r, n, np.hypot(v[:, 0], v[:, 1]))
    return z, r


def stone_radius(z: np.ndarray) -> np.ndarray:
    return np.interp(z, *stone_profile(), right=0.0)


BENT: dict[int, float] = {}                             # rad each cup was bent, for the numbers on the sheet
BACKED = 0.055                                          # mm
TOUCH = 0.008                                           # mm left where a cup touches: two skins on one place cannot be told apart
CUP_RIM, CUP_WIRE = (0.570, 0.45), 0.30                 # photo: half a cup's width and depth to the middle of its lip; the lip's round
CUP_HIGH, CUP_DEEP, CUP_LEAN = 0.86, 0.36, -24          # mm of the lip over the stone's edge, mm deep; deg it looks to the stone, as cast. decided
CUP_SQUARE, CUP_FAN = 2.15, 0.11                         # photo: fuller than an oval (2), and wider towards the rope, as a shell
CUP_OFF = 0.06                                          # mm the cups start outside the stone: it drops in past them
CUP_IN = 0.21                                           # mm the hollow lies inside the lip's middle
BASE, LEDGE_R = -0.50, 3.72                             # the tongues start this far under the stone's edge, in a trench it hides; the ledge in it
FOOT = 1.18                                             # mm a tongue is wide
TONGUE, TONGUE_FREE = (0.84, 0.35), 0.70                # mm thick is the second; the height over which it bends, measured. decided


ROPE_RING, INNER_RING, OUTER_RING = 5.19, 5.70, 7.0     # photo: radii of the wires round an eye


TRENCH = 4.66                                           # mm: the room the cups' tongues stand in, closed behind by the rope's solder
ROPE_LEVEL = 0.6                                        # of the head's fall round the eye that the rope does not follow. photo
ROPE_STANDS = 0.20                                      # mm: round the cups it stands free by half, as round as on the head. photo


def eye(e: Eye, set_: bool = False) -> m3.Manifold:
    wound = e.ring(ROPE_RING, ROPE_STANDS, round_line(ROPE_RING))
    low = (wound[0] - e.at) @ e.axes[2]
    wound = wound[0] + (ROPE_LEVEL * (low.max() - low))[:, None] * e.axes[2], wound[1]      # the head falls away, the rope stays behind the cups
    parts = [e.place(bezel(not set_)), rope(*wound, ROPE, True), wire(*e.ring(INNER_RING, 0.12, round_line(INNER_RING)), 0.40, True),
             wire(*round_again(*e.ring(OUTER_RING, 0.16, round_line(OUTER_RING), True)), 0.54, True)]
    a = round_line(5.0)
    low = (e.ring(ROPE_RING, 0, a)[0] - e.at) @ e.axes[2]
    up = (ROPE_LEVEL * (low.max() - low))[:, None] * e.axes[2]
    corner = lambda r, z, k: e.ring(r, z, a)[0] + k * up
    parts.append(skin(np.stack([corner(TRENCH - .2, ROPE_STANDS - .06, 1), corner(4.95, ROPE_STANDS - .06, 1), corner(5.19, ROPE_STANDS - .2, 1),
                                corner(5.50, ROPE_STANDS - .16, 1), corner(5.70, .12, 0), corner(5.66, -.4, 0), corner(TRENCH - .2, -.4, 0)], 1), True))          # solder between cup, rope and ring: no slit a printer would close
    parts += [wire(*line, LOOP_WIRE) for line in scallops(e)]
    cup = seats.flat_seat_cutter('oval', STONE, STONE, 9)          # the engine's cut: it leaves a record that the sign-off reads
    parts[1:] = [union(parts[1:]) - trench(e)]
    cut = union(parts) - e.place(cup.translate((0, 0, SEAT)))
    return union([cut, *(e.place(setting_petal(k, True)) for k in range(PETALS_ROUND))]) if set_ else cut      # bent after the cut


def trench(e: Eye) -> m3.Manifold:
    """The room round the ledge that the cups' tongues stand and bend in."""
    return e.place((m3.Manifold.cylinder(4, TRENCH, TRENCH, 240) - m3.Manifold.cylinder(4, LEDGE_R, LEDGE_R, 240)).translate((0, 0, SEAT + BASE)))


def scallops(e: Eye) -> list[tuple[np.ndarray, np.ndarray]]:
    """photo: 17 small arches between the two plain rings."""
    n, t = 17, np.linspace(0, np.pi, 40)
    return [e.ring(5.80 + 0.86 * np.sin(t), 0.075, 2 * np.pi * (k + .5) / n + 0.47 * 2 * np.pi / n * np.cos(t), True) for k in range(n)]


def eye_notch(e: Eye) -> m3.Manifold:
    """Patina: the notches between the petals, under their dishes."""
    notch = m3.Manifold.cylinder(1.05, 4.62, 4.62, 160) - m3.Manifold.cylinder(1.05, STONE / 2, STONE / 2, 160)
    return e.place(notch.translate((0, 0, SEAT - .63)))


def eye_petals(e: Eye) -> m3.Manifold:
    """photo: the petals themselves are darker than the wires round them."""
    ring = m3.Manifold.cylinder(3.6, 5.00, 5.00, 160) - m3.Manifold.cylinder(3.6, STONE / 2, STONE / 2, 160)
    lips = union([setting_petal(k, True, True) for k in range(PETALS_ROUND)])
    return e.place(ring.translate((0, 0, SEAT - .40)) - lips)


def eye_shade(e: Eye) -> m3.Manifold:
    """Patina: both sides of the rope, and the floor along the rings and arches."""
    parts = [e.band(5.42, 5.56, .14, -.1), e.band(5.80, 5.95, .04, -.2), e.band(6.66, 7.33, .10, -.2)]
    return union(parts + [shade(at, up, 0.23, 0.12) for at, up in scallops(e)])


def eye_clear(e: Eye) -> m3.Manifold:
    """No feather runs into the eye: what is cut from them."""
    return e.place(m3.Manifold.cylinder(9, 7.12, 7.12, 160).translate((0, 0, -3)))


def pocket(e: Eye) -> m3.Manifold:
    """The room under a stone, cut from the front down to the head's own shell: less gold in the cup, and the bowl behind stays
    closed, as on the photo of the back. The investment leaves it in front, before the stone goes in. decided"""
    return e.place(m3.Manifold.cylinder(6, POCKET / 2, POCKET / 2, 96).translate((0, 0, -3))) - dome_solid(0)


def stones() -> list[export.Stone]:
    """The agates: banded, the bands lying level, so that the round cut shows them as rings."""
    out = []
    for px in traced.EYES:
        e = Eye.on(px)
        out.append(export.Stone('cabochon', (STONE, STONE), tuple(e.at + (SEAT + .01) * e.axes[2]), tuple(e.axes[2]), 'bezel',
                                tuple(e.axes[0]), material='banded_agate'))
    return out


# ---------------------------------------------------------------- beak, forehead, ears, tufts

def nostril_line(px) -> np.ndarray:
    """The middle of a nostril's wire: traced on a thicker one, so moved out until its opening is the photo's."""
    line = gaussian_filter1d(spline(mm(px), .06, True), 3, axis=0, mode='wrap')
    way = np.roll(line, -1, 0) - np.roll(line, 1, 0)
    out = unit(np.c_[way[:, 1], -way[:, 0]])
    turn = np.sign((line[:, 0] * np.roll(line[:, 1], -1) - line[:, 1] * np.roll(line[:, 0], -1)).sum())
    return line + .08 * turn * out


def nostrils() -> m3.Manifold:
    """Pockets, not holes: the photo sees black in them, and the back photo no light. Their depth is decided."""
    smooth = m3.JoinType.Round                           # its edge under the wire's, half a millimetre of cheek outside it
    drills = [m3.CrossSection([nostril_line(px)], m3.FillRule.NonZero).offset(-.25, smooth).offset(.08, smooth)
              for px in traced.NOSTRILS]
    return union([d.extrude(7).translate((0, 0, 5)) for d in drills]) - beak_field().solid().translate((0, 0, -NOSTRIL))


RIDGE_WIRE, NOSTRIL_WIRE = 0.46, 0.30                   # photo: 14-17 px; the nostrils' a little finer
STRAP_END, STRAP_CROWN, VALLEY = 0.25, 0.03, 0.12         # mm its end is rounded; how round its top is; the solder in the groove. decided
STRAP_FROM, STRAP_FILL = 1955, 3.6                      # photo: the row from which the two wires lie side by side; mm to one flat band


RIB, RIB_OVER = (0.42, 0.34), 1.6                        # photo: half the one rib's width, its height; mm over which two wires become it


def ridge_lines() -> list[tuple[np.ndarray, np.ndarray]]:
    """The two wires down the beak and over its hook: at each point of the spine, out of it to the skin beside its crest."""
    spine, skin_, out = Spine.traced(), beak_field(), []
    for px in traced.RIDGES:
        way = mm(px)[::-1]
        crest = spine.at + spine.size[:, 1:2] * spine.out
        side = np.interp(crest[:, 1], way[:, 1], way[:, 0])
        off = np.clip((side - spine.at[:, 0]) / spine.size[:, 0], -.95, .95)
        across = np.c_[off * spine.size[:, 0], np.zeros((len(off), 2))]
        at = spine.at + across + (np.sqrt(1 - off ** 2) * spine.size[:, 1])[:, None] * spine.out
        a, tip = np.linspace(.1, 1.35, 12)[:, None], np.array([off[-1] * spine.size[-1, 0], 0, 0]) + spine.at[-1]
        at = np.vstack([at, tip + spine.size[-1, 1] * (np.cos(a) * spine.out[-1] + np.sin(a) * spine.along[-1])])     # over its end
        start = Face().lay(spline(mm(px[:3]), .06))[0]           # its first 2 mm lie on the forehead
        line = np.vstack([start[start[:, 1] > at[0, 1] + .1], at])
        line = resampled(gaussian_filter1d(skin_.onto(line), 3, axis=0, mode='nearest'), .06)
        up = skin_.way_out(line)
        out.append((line + 0.12 * up, unit(gaussian_filter1d(up, 5, axis=0, mode='nearest'))))
    return out


def strap() -> m3.Manifold:
    """photo: the two wires run on side by side over the hook, the groove between them fills up, and the last of them is one flat
    band with a cut end. One form: the wires' own outline all the way, the valley rising to their height."""
    (left, up), (right, other) = ridge_lines()
    near = cKDTree(right).query(left)[1]
    on = np.flatnonzero(left[:, 1] < mm([0, STRAP_FROM])[1])
    half = gaussian_filter1d(np.linalg.norm(left - right[near], axis=1) / 2, 8, mode='nearest')[on]
    line, up = (left + right[near])[on] / 2, unit(up + other[near])[on]
    line, up = gaussian_filter1d(line, 4, axis=0, mode='nearest'), unit(gaussian_filter1d(up, 6, axis=0, mode='nearest'))
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    fine = np.linspace(0, run[-1], int(run[-1] / .015))
    line, up = eased_ends(*(PchipInterpolator(run, q)(fine) for q in (line, up)), STRAP_END, start=False, turn=2.0)
    to_end = np.linalg.norm(line - line[-1], axis=1)
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    # it starts inside the wires and comes through their skin at a slant of 4 degrees: no step where they end in it
    one = np.clip((along - 1.2) / RIB_OVER, 0, 1)[:, None]
    one = one ** 2 * (3 - 2 * one)
    half, r = np.interp(along, run, half)[:, None] * (1 - one) + RIB[0] * one - RIDGE_WIRE / 2 * one, RIDGE_WIRE / 2 + .012 - .13 * np.exp(-along / .16)[:, None]
    fill = np.clip(along / STRAP_FILL, 0, 1)[:, None]
    fill = VALLEY + (r - VALLEY) * fill ** 2 * (3 - 2 * fill)
    a, x = np.radians(np.arange(0, 90, 5)), np.linspace(-1, 1, 41)
    between = np.sqrt(np.maximum(r ** 2 - (half * (1 - np.abs(x))) ** 2, 0))               # the wires' inner sides
    fill = fill - .16 * np.clip(1 - along / .60, 0, 1)[:, None] ** 2                       # its start lies under the seam
    flat = fill + STRAP_CROWN * np.maximum(fill - VALLEY, 0) / (r - VALLEY) * (1 - x ** 2)
    top = np.logaddexp(80 * between, 80 * flat) / 80 - np.log(2) / 80
    top += (r - top[:, :1]) * np.abs(x) ** 8                                                # meets the outer sides
    low = np.interp(to_end, [0, .3, 1.2], [-.17, -.20, -.42])[:, None]                      # shallower at the hook, or it folds over itself
    side_x, side_z = half + r * np.cos(a), np.broadcast_to(r * np.sin(a), (len(line), len(a)))
    across = np.hstack([-half - r, -side_x, half * x, side_x[:, ::-1], half + r])
    over = np.hstack([low, side_z, top, side_z[:, ::-1], low])
    rib = RIB[1] * np.sqrt(np.maximum(1 - (across / (half + r)) ** 2, 0))
    over = np.where(over > low + 1e-9, over * (1 - one) + one * rib, over)                  # one round rib from the join to the tip
    k = np.sqrt(1 - (1 - np.clip(to_end / STRAP_END, 0, 1)) ** 2).clip(.1)[:, None]
    across, over = across * (1 - STRAP_END * (1 - k) / (half + r)), low + (over - low) * (1 - STRAP_END * (1 - k) / (r - low))
    side, out = frames(line, up, False)
    return skin((line[:, None] + across[..., None] * side[:, None] + over[..., None] * out[:, None])[:, ::-1])


def ridge_seam() -> m3.Manifold:
    """Solder between the two wires where they run side by side: without it a cut stays there that no printer draws."""
    (left, up), (right, _) = ridge_lines()
    apart, near = cKDTree(right).query(left)
    beside = np.flatnonzero(apart < 1.45 * RIDGE_WIRE)
    beside = np.arange(beside[0], beside[-1] + 1)
    beside = beside[left[beside, 1] > mm([0, STRAP_FROM + 45])[1]]         # it ends inside the strap
    line, up = (left[beside] + right[near[beside]]) / 2, up[beside]
    dive = sum(np.clip(1 - np.linalg.norm(line - end, axis=1) / .5, 0, 1)[:, None] ** 2 for end in (line[0], line[-1]))       # and dives into it: two skins
    return wire(line + (VALLEY - .215 - .32 * dive) * up, up, 0.40)                            # a hair apart are a pinch


def beak() -> m3.Manifold:
    melted = mm([0, STRAP_FROM])[1] - 1.4
    apart = []
    for line, up in ridge_lines():
        line, up = line[line[:, 1] > melted], up[line[:, 1] > melted]
        sunk = np.clip(1 - (line[:, 1] - melted) / .5, 0, 1)
        apart.append((line - (.12 * sunk ** 2 * (3 - 2 * sunk))[:, None] * up, up))         # each end dives into the strap
    parts = [beak_field().solid(), *(wire(*line, RIDGE_WIRE) for line in apart)]
    parts += [ball(line[0], RIDGE_WIRE / 2) for line, _ in ridge_lines()] + [ridge_seam()]
    for px in traced.NOSTRILS:                     # in two halves that meet in its point: one skin round it would cross itself there
        line, up = laid(Face(), nostril_line(px), -.03)      # half sunk: standing free it was a pocket's wall of .42
        tip = int(np.argmin(line[:, 1]))
        line, up = np.roll(line, -tip, 0), np.roll(up, -tip, 0)
        line, up, top = np.vstack([line, line[:1]]), np.vstack([up, up[:1]]), int(np.argmax(line[:, 1]))
        parts += [wire(line[half], up[half], NOSTRIL_WIRE) for half in (slice(None, top + 2), slice(top - 1, None))]
        parts.append(ball(line[0], NOSTRIL_WIRE / 2))
    parts += [ball(laid(Face(), mm([px]), 0.42)[0][0], 0.48) for px in traced.BEAK_GRAINS]
    return union(parts)


def petal_lines() -> list[tuple[np.ndarray, np.ndarray]]:
    """Each petal's wire in two halves: its ends come closer than its own thickness, and one skin must not cross itself."""
    out = []
    for px in traced.PETALS:
        line, up = laid(Face(), spline(mm(px), ROPE_STEP), ROPE_LIFT, 0.3)
        top = int(np.argmax(line[:, 1]))
        out += [(line[half], up[half]) for half in (slice(None, top + 2), slice(top - 1, None))]
    return out


def tongue() -> m3.Manifold:
    """photo: the two inner ropes melt into one smooth tongue that runs out in a point between the beak's wires."""
    line, up = laid(Face(), spline(mm(traced.TONGUE), .05), 0.0, .2)
    t = np.linspace(0, 1, len(line))[:, None]
    half, high = .50 * np.sqrt((1 - t ** 1.6) * np.clip(t / .25, 0, 1)) + .02, .27 * np.sqrt(1 - t ** 3) * np.clip(t / .22, 0, 1) ** .5 + .01
    a = np.linspace(0, np.pi, 25)
    across, over = np.hstack([half, half * np.cos(a), -half]), np.hstack([-.3 + 0 * t, high * np.sin(a), -.3 + 0 * t])
    side, out = frames(line, up, False)
    return bent((line[:, None] + across[..., None] * side[:, None] + over[..., None] * out[:, None]))


def forehead() -> m3.Manifold:
    return union([part for line in petal_lines() for part in (rope(*line, PETAL_ROPE), solder(*line))] + [tongue()])


PETAL_ROPE = 0.52                                       # photo: 18-19 px, a little finer than the feathers'
EAR_Z = (0.45, 1.05)                                    # an ear's sheet, back and front. decided; the back photo shows it flat


def inside(outline: np.ndarray, points: np.ndarray) -> np.ndarray:
    from matplotlib.path import Path as Outline
    return Outline(outline).contains_points(points)


EAR_WIRE = 0.56                                         # photo
GRAIN = 0.300                                           # photo: a grain is 17-21 px and touches its neighbours
GRAIN_UP, SEAM = 0.19, 0.02                             # its middle over the sheet, and the solder it stands in: no slit under a grain
GRAIN_IN = 0.02                                         # how far from the head's oval they start: half under its rope
UNEVEN = 0.030                                          # mm that places and sizes differ, as hand-laid grains do. decided


BARE, HEAP, CLOSER = 0.03, 5, 0.03                      # share of places left bare, grains to a heap, how far they lie drawn together. photo


def ear_outline(pixels) -> tuple[np.ndarray, np.ndarray]:
    """The wire's middle line, and the sheet inside it, run in under the head."""
    line = spline(mm(pixels), .07)
    return line, np.vstack([line, 0.72 * line[-1], 0.72 * line[0]])


def ear(pixels) -> m3.Manifold:
    line, sheet = ear_outline(pixels)
    places = ear_grains(line, sheet)
    dice = np.random.default_rng(238030)
    places = places + dice.uniform(-UNEVEN, UNEVEN, places.shape)
    grains = [ball((*at, EAR_Z[1] + GRAIN_UP), r) for at, r in zip(places, GRAIN + dice.uniform(-UNEVEN, UNEVEN, len(places)))]
    field = prism(sheet, EAR_Z[0], EAR_Z[1] + SEAM)
    return union([field, *grains, wire(*laid(Flat(EAR_Z[1]), line, 0.10), EAR_WIRE)])


def ear_grains(line: np.ndarray, sheet: np.ndarray) -> np.ndarray:
    """Grains from the wire to the head's rope: an even honeycomb, eased until every grain sits in the
    middle of its own share of the field, so that no bare margin is left."""
    pitch = traced.EAR_GRAIN_PITCH / traced.PX_PER_MM
    field = np.stack(np.meshgrid(*(np.arange(a, b, .04) for a, b in zip(sheet.min(0), sheet.max(0)))), -1).reshape(-1, 2)
    beyond = share(field * np.divide([RIM_X, RIM_Y], [RIM_X + GRAIN_IN, RIM_Y + GRAIN_IN])) > 1
    field = field[beyond & inside(sheet, field) & (cKDTree(line).query(field)[0] > EAR_WIRE / 2)]
    i, j = np.meshgrid(np.arange(-20, 21), np.arange(-20, 21))
    grains = field.mean(0) + pitch * np.stack([i + .5 * (j % 2), j * np.sqrt(3) / 2], -1).reshape(-1, 2)
    grains = grains[cKDTree(field).query(grains)[0] < .04]
    for _ in range(40):
        own = cKDTree(grains).query(field)[1]
        n = np.bincount(own, minlength=len(grains))
        grains = np.stack([np.bincount(own, field[:, k], len(grains)) / np.maximum(n, 1) for k in (0, 1)], 1)[n > 0]
    # photo: they lie in small heaps with bare places between, no honeycomb
    dice = np.random.default_rng(238)
    inner = cKDTree(line).query(grains)[0] > EAR_WIRE / 2 + 1.5 * GRAIN
    grains = grains[~(inner & (dice.random(len(grains)) < BARE))]
    heaps = grains[dice.permutation(len(grains))[:max(len(grains) // HEAP, 1)]]
    return grains + CLOSER * (heaps[cKDTree(heaps).query(grains)[1]] - grains)


HEAD_ROPE = 0.41                                        # mm the rim's rope stands out of the head's oval


def ear_shade(pixels) -> m3.Manifold:
    """Patina: the floor between the grains."""
    line, sheet = ear_outline(pixels)
    return prism(sheet, EAR_Z[1] - .2, EAR_Z[1] + SEAM + .012)


EDGE_SEAM = 0.24                                        # mm the seam reaches out from the rope's middle there: the rope hides it
UNDER_ROPE = 0.14                                       # mm the feathers' sheet runs out under their rope, unseen from the front


def tuft(arches) -> m3.Manifold:
    """Loose feathers on one flat sheet; the sheet is the feathers' own outline, run in under the head."""
    parts, t = [], np.linspace(0, np.pi, 40)[:, None]
    for arch in arches:
        a, tip, b = mm(arch)
        root = (a + b) / 2
        rim = root + (b - a) / 2 * np.cos(t) + (tip - root) * np.sin(t)
        flat = m3.CrossSection([np.vstack([rim, 0.80 * a, 0.80 * b])], m3.FillRule.NonZero).offset(UNDER_ROPE, m3.JoinType.Round)
        parts += [flat.extrude(EAR_Z[1] - EAR_Z[0]).translate((0, 0, EAR_Z[0])), *feather(Flat(EAR_Z[1]), (a, tip, b), 0.0, True)]
    return union(parts)


# ---------------------------------------------------------------- the shell and its back

def dome_solid(inset: float) -> m3.Manifold:
    """The dome filled solid, `inset` mm inside its skin; an inset one runs out at the back, so that it cuts the shell open."""
    r = np.sin(np.linspace(0, np.pi / 2, 900)) ** (2 / FULL)
    # the first ring lies 0.6 mm out: closer to the pole its facets are so small that a reader's weld folds them over
    profile = resampled(np.c_[r * (RIM_X + RIM_Y) / 2, SKIRT + DOME * np.maximum(1 - r ** FULL, 0) ** (1 / FULL)], 0.13)
    out = profile[profile[:, 0] > .6][:, 0] / ((RIM_X + RIM_Y) / 2)
    at, up = Dome(edge=1.0).lay(out[:, None, None] * oval(step=.13)[0])
    rings = at - inset * up
    foot = rings[-1].copy()
    foot[:, 2] = -3.0 if inset else 0.0
    return skin(np.concatenate([rings, foot[None]]))


def rim() -> m3.Manifold:
    """photo of the back: a round wire runs round the bowl's edge. Outside it the rope, high enough to pass in front of the ears'
    and the loose feathers' sheets: photo, it runs on unbroken there."""
    line, out = oval(-RIM_WIRE / 2)
    back = np.broadcast_to([0, 0, -1.0], (len(line), 3))
    round_wire = wire(np.c_[line, np.full(len(line), RIM_WIRE / 2)], back, RIM_WIRE, True)
    band = prism(oval(0.05)[0], .25, 1.05) - prism(oval(-.62)[0], -1, 2)
    line, out = oval(HEAD_ROPE - RIM_ROPE / 2)                 # its outside is the brooch's
    return union([round_wire, band, rope(np.c_[line, np.full(len(line), ROPE_Z)], np.c_[out, np.zeros(len(out))], RIM_ROPE, True, 36)])


def safety_loop() -> m3.Manifold:
    """The small eye the back photo shows at the chin, for a safety chain."""
    a = round_line(1.05, 0.08)
    line = np.c_[np.zeros_like(a), -15.0 + 1.05 * np.cos(a), 0.45 + 1.05 * np.sin(a)]
    return wire(line, np.broadcast_to([1.0, 0, 0], line.shape), 0.75, True)


def pin_back(shell: m3.Manifold) -> pin_catch.PinCatch:
    """As on the photo of the back: a riveted joint on the rim at one side of the bowl, a catch with a turning ring at the other,
    the pin outside the rim, so that the cloth lies over the back and need not reach into it. Both are bought and soldered to
    pads cast with the shell."""
    return pin_catch.closure(shell, at=(PIN_X, PIN_Y, 0), length=PIN_LONG)


def seated(whole: m3.Manifold) -> m3.Manifold:
    """Two ledges run in from the rim for the pin's pads, thin and hollow above: solid blocks up to the dome would each want a
    feeder. On the joint's side the rim's wire is cut down to the ledge, so that the pin comes that much nearer to the back."""
    place = m3.Manifold.cube((5, LEDGE_WIDE, 4), True).translate((-RIM_X, PIN_Y, 0))
    ledges = union([m3.Manifold.cube((long, LEDGE_WIDE, LEDGE), True).translate((side * (RIM_X - .3 - long / 2), PIN_Y, SEATED + LEDGE / 2))
                    for side, long in ((-1, 3.4), (1, 4.7))]) ^ dome_solid(.2)
    return whole - place.trim_by_plane((0, 0, -1), -SEATED) + ledges


LEDGE, LEDGE_WIDE = 1.2, 4.0                            # mm: how thick, and wider than a pad. decided


# ---------------------------------------------------------------- the casting

DROPS = [(-16.26, -10.36, 1.97, .24)]                   # x, y, z, radius: solder run into a nook 0.2 mm wide where two ropes cross


def cast(wall: float, set_: bool = False) -> m3.Manifold:
    """All that is cast but the pin back's two pads; `set_`: with the cups bent to the stones."""
    eyes = [Eye.on(px) for px in traced.EYES]
    worn = head_feathers() - union([eye_clear(e) for e in eyes])
    half = len(traced.TUFTS) // 2
    head = union([dome_solid(0), worn, beak(), forehead()]) - union([trench(e) for e in eyes])
    front = union([head, *(eye(e, set_) for e in eyes), *(ear(px) for px in traced.EARS),
                   tuft(traced.TUFTS[:half]), tuft(traced.TUFTS[half:])])
    hollow = union([dome_solid(wall), bowl_dip(wall)])
    shell = front - hollow - nostrils()
    drops = [m3.Manifold.sphere(r, 40).translate((x, y, z)) for x, y, z, r in DROPS]
    whole = union([shell, rim(), within(safety_loop()), *drops])
    whole = outer_shell(seated(whole) - union([pocket(e) for e in eyes])).set_tolerance(WELD).simplify(FACET)
    # joined last and finer: within WELD the strap's small rounds would be flattened to 11 degrees a facet
    return outer_shell(whole.set_tolerance(WELD / 10) + strap())


def patina() -> tuple[m3.Manifold, m3.Manifold]:
    """(brown, black): closed bodies round the skin that keeps its patina, as the museum's piece does: brown at the foot of
    the wires and between the ears' grains, near black behind the settings' petals and in the nostrils."""
    eyes = [Eye.on(px) for px in traced.EYES]
    around = union([shade(*scale_rope(Dome(), arch)) for arch in head_arches()]) - union([eye_clear(e) for e in eyes])
    under = m3.Manifold.cube((60, 60, 9), True).translate((0, 0, EAR_Z[1] - 4.55))
    tufts = union([shade(*scale_rope(Flat(EAR_Z[1]), mm(arch), 0.0)) for arch in traced.TUFTS]) - under
    melted = mm([0, STRAP_FROM])[1]
    ridge = [shade(line[line[:, 1] > melted], up[line[:, 1] > melted], RIDGE_WIRE / 2 + .04, 0.10, -.50) for line, up in ridge_lines()]
    ears = [ear_shade(px) for px in traced.EARS]
    brown = union([around, tufts, *ears, *ridge, *(shade(*line, 0.275) for line in petal_lines()), *(eye_shade(e) for e in eyes)])
    black = union([*(eye_notch(e) for e in eyes), nostrils().translate((0, 0, -.06))])
    return brown - black, black


PATINA = ('oxidised', 'antiqued', 'old_gold', 'satin_yellow')
SKIN = 0.30                                             # mm: less than any wall, so what lies deeper is the inside
WASH = 0.03                                             # mm over the sheets that takes their finish
HALO = 0.50                                             # mm to each side of a wire that the wash still darkens a little. photo


def areas() -> tuple[m3.Manifold, ...]:
    """The finishes of PATINA, in that order. photo: the sheets are a soft bright gold that deepens towards the wires; the
    beak and the petals round the eyes are deeper all over; the wires are rubbed bright and the back stays plain."""
    brown, black = patina()
    eyes = [Eye.on(px) for px in traced.EYES]
    front = m3.Manifold.cube((60, 60, 20), True).translate((0, 0, 10.2))
    bill = Field(beak_field().d - WASH).solid() - strap()
    under = union([dome_solid(-WASH), bill, *(sheet(Dome(), a, WASH) for a in head_arches()),
                   *(sheet(Flat(EAR_Z[1]), mm(a), WASH) for a in traced.TUFTS)]) ^ front
    under -= union([dome_solid(SKIN), beak_hollow(SKIN)])                   # nothing of it on the hollow's inside
    halo = union([*(shade(*scale_rope(Dome(), a), HALO, .3) for a in head_arches()),
                  *(shade(*scale_rope(Flat(EAR_Z[1]), mm(a), 0.0), HALO, .3) for a in traced.TUFTS),
                  *(shade(*line, HALO, .3) for line in petal_lines())])
    deeper = union([(halo + bill) ^ under, *(eye_petals(e) for e in eyes)]) - union([brown, black])
    return black, brown, deeper, under - union([deeper, brown, black])


def within(part: m3.Manifold) -> m3.Manifold:
    """A finding's foot ends in the shell, never through the feathers."""
    return part - (m3.Manifold.cube((60, 60, 30), True).translate((0, 0, 15.2)) - dome_solid(0.25))


def the_camera(box=(0, 0, *traced.SIZE)) -> camera.Camera:
    """The photo's, square on; `box`: only that part of the photo."""
    middle = (traced.MIDDLE[0] - box[0], traced.MIDDLE[1] - box[1])
    return camera.facing((box[2] - box[0], box[3] - box[1]), 1 / traced.PX_PER_MM, middle)


def build(photo: Path, light: bool = False) -> piece.Piece:
    """photo: the front view, only checked for its size; every pixel read on it is in traced.py."""
    from PIL import Image
    with Image.open(photo) as im:
        if im.size != traced.SIZE:
            raise ValueError(f'{photo} is {im.size}: traced.py was read on the original of {traced.SIZE}')
    wall = WALLS['lightweight' if light else 'standard']
    shell = cast(wall)
    pin = pin_back(shell)
    metal = seats.manifold_to_trimesh(pin.fit(shell))
    order = checklist.Order('brooch', '18k', 'yellow', design='met238030', stone='cz',
                            pin=replace(pin.record, at=tuple(round(v, 6) for v in pin.record.at)))
    return piece.Piece(metal, stones(), order, the_camera(), [final_check.ReadStones('centre', 'cabochon', 2, STONE)],
                       findings=pin.findings(), remarks=REMARKS, as_set=seats.manifold_to_trimesh(pin.fit(cast(wall, True))),
                       plated=tuple((name, seats.manifold_to_trimesh(area)) for name, area in zip(PATINA, areas())))


# ---------------------------------------------------------------- run

LEAN = {'MALLOC_ARENA_MAX': '2', 'MALLOC_TRIM_THRESHOLD_': '65536', 'MALLOC_MMAP_THRESHOLD_': '65536'}     # freed memory goes back at once


REMARKS = (
    'stones: two banded agate cabochons 8.0 mm, dark middle, ordered to size: each drops into its 8.08 mm seat with 0.04 mm room; try both '
    'before bending anything. Anneal after casting and quench in water, so that the yellow 18k stays soft; then set. Seventeen cups stand '
    'round each stone, each on a tongue of its own that starts 0.5 mm under the stone; push them over one by one, across from each other, '
    'about 0.2 mm at the lip (9 degrees) until each lip touches the stone; agate cracks under a hard push. No heat once the stones are in',
    'under each stone is a blind room, 6.4 mm wide, open to the front only: wash the investment out of it before setting',
    'finish, in this order: etch or fine blast the sheets matt first, then brush or hand-burnish only the tops of ropes, wires, cups and '
    'grains; no polishing wheel and no long tumbling, they round the ropes off; no granulation on the sheets',
    'the pin stem is bent at the bench to its spring, so that it presses into the catch',
    'pin stem: hard 18k wire 0.9 mm, riveted through its hinge after casting; the bought hinge and catch are soldered to the two cast pads, the '
    'thumb-piece of the catch turns its ring open and shut')


def signed(photo: Path, out: Path, version: str) -> None:
    p = build(photo, light=version == 'lightweight')
    rep = checklist.sign_off(p.metal, p.stones, p.order, out / version, p.photo_stones, findings=p.findings, plated=p.plated,
                             remarks=p.remarks)
    print(version, 'castable', rep['castable'], rep['grams'], 'g', rep['size_mm'], rep['faces'], 'faces', rep['failing'])


def drawn(photo: Path, out: Path) -> None:
    from PIL import Image
    views = look.beside_photo(photo, build(photo), out / 'views')[1]
    look.sheet(Image.open(photo), views).save(out / 'sheet.png')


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
    else:
        raise ValueError(f'no stage {stage!r}: {[*WALLS, "drawn", "all"]}')
    print(f'{stage}: {time.time() - start:.0f} s, {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:4]))
