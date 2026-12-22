"""The joint interface: what every builder in this package returns (usage: the top of engine/parts.py).

A joint is built CLOSED (the worn position) in its own frame:
    origin  the joint's working centre (hinge axis, ring centre, clasp mouth)
    ±Y      side 'a' is at -Y, side 'b' is at +Y (the direction of the pull when the piece is worn)
    +Z      the front face of the piece
    +X      across the piece (hinge axes run along X)
Move it onto the piece with Joint.placed() and fuse each cast half into its host with Joint.fuse().
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import manifold3d as m3d
import numpy as np

import findings as F

CLEARANCE = F.MIN_CLEARANCE  # 0.3 between parts that must stay free (CONVENTIONS §5; 12#10010P at 0.038 would fuse)
# Finishing removes metal: up to 0.2 (Stuller production standards, PR-028); polishing 0.1-0.15 in total (CD-051).
# It only widens a running gap, but it eats a catch, so every lip, head or detent overlaps by at least MIN_ENGAGE.
FINISH_LOSS = 0.2
MIN_ENGAGE = 0.3
SIDES = ("a", "b")


class JointError(ValueError):
    """A joint that cannot be built or does not work; the message names the joint, the step and the number."""


def union(solids) -> m3d.Manifold:
    return m3d.Manifold.batch_boolean(list(solids), m3d.OpType.Add)


def box(x: tuple, y: tuple, z: tuple) -> m3d.Manifold:
    """Box from three (low, high) ranges."""
    size = [float(x[1] - x[0]), float(y[1] - y[0]), float(z[1] - z[0])]
    if min(size) <= 0:
        raise JointError(f"box with no size: {size}")
    return m3d.Manifold.cube(size).translate([float(x[0]), float(y[0]), float(z[0])])


def cylinder_x(x0: float, x1: float, r: float, seg: int = 96) -> m3d.Manifold:
    """Cylinder along X from x0 to x1, centred on the X axis."""
    return m3d.Manifold.cylinder(float(x1 - x0), float(r), float(r), seg).rotate([0, 90, 0]).translate([float(x0), 0, 0])


RIVET_HEAD_OVER = 0.6  # the peened head is this much wider than the bore: 0.3 of bearing per side
HEAD_T = 0.5
HEAD_PLAY = 0.05  # end play of a riveted pin (the designers' radial play, GLBR-0020)


def rivet(half_span: float, hole: float, d_pin: float) -> m3d.Manifold:
    """A riveted pin along X, as it is in the finished piece: a peened head outside each end of a stack
    2 × half_span wide."""
    head_r = (hole + RIVET_HEAD_OVER) / 2
    reach = half_span + HEAD_PLAY
    return union([cylinder_x(-reach - 0.01, reach + 0.01, d_pin / 2),
                  cylinder_x(-reach - HEAD_T, -reach, head_r),
                  cylinder_x(reach, reach + HEAD_T, head_r)])


def _identity() -> np.ndarray:
    return np.hstack([np.eye(3), np.zeros((3, 1))])


def rotation_about(origin, axis, deg: float) -> np.ndarray:
    """3 × 4 matrix (manifold3d transform) turning `deg` about the line through `origin` along `axis`."""
    o, k = np.asarray(origin, float), np.asarray(axis, float)
    k = k / np.linalg.norm(k)
    a = np.radians(deg)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    R = np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * (K @ K)
    return np.hstack([R, (o - R @ o).reshape(3, 1)])


@dataclass(frozen=True)
class Body:
    """One solid of a joint. side: which half it travels with. cast=False: bought (3DM + spec sheet, never cast)."""
    name: str
    solid: m3d.Manifold
    side: str
    cast: bool = True
    bought: dict | None = None


@dataclass(frozen=True)
class Motion:
    """How side b moves against side a: 'rotate' (lo/hi in degrees about origin + axis) or 'slide' (lo/hi in mm
    along axis). 0 is the closed position."""
    kind: str
    axis: tuple
    lo: float
    hi: float
    origin: tuple = (0.0, 0.0, 0.0)

    def matrix(self, value: float) -> np.ndarray:
        if self.kind == "rotate":
            return rotation_about(self.origin, self.axis, value)
        if self.kind == "slide":
            m = _identity()
            a = np.asarray(self.axis, float)
            m[:, 3] = a / np.linalg.norm(a) * value
            return m
        raise JointError(f"unknown motion kind {self.kind!r}")


@dataclass(frozen=True)
class Anchor:
    """Where the host fuses to a half: `point` on the half's outer face, `outward` from the joint into the host.
    The host must overlap the half there (by ≥ MIN_ENGAGE), over a face `width` (X) × `thick` (Z)."""
    point: tuple
    outward: tuple
    width: float
    thick: float


@dataclass(frozen=True)
class Release:
    """How a clasp opens. `shapes` replaces named bodies by their pressed or flexed form (a spring is one solid per
    state); side b then leaves along `motion`."""
    how: str
    shapes: dict
    motion: Motion


@dataclass(frozen=True)
class Joint:
    kind: str
    bodies: tuple  # Body, closed position
    anchors: dict  # {'a': Anchor, 'b': Anchor}
    clearance: float  # the smallest gap designed between cast bodies of the two sides
    motion: Motion | None = None  # None: the joint is loose (rings, links)
    release: Release | None = None
    keepout: dict = field(default_factory=dict)  # {'a': Manifold}: space the host of that side must leave empty
    dims: dict = field(default_factory=dict)
    notes: tuple = ()
    soldered: tuple = ()  # (name, name) pairs joined at the bench: they hold as one body

    def __post_init__(self):
        names = [b.name for b in self.bodies]
        if len(set(names)) != len(names):
            raise JointError(f"{self.kind}: two bodies share a name: {names}")
        if set(self.anchors) != set(SIDES) or any(b.side not in SIDES for b in self.bodies):
            raise JointError(f"{self.kind}: needs anchors and body sides 'a' and 'b' only")

    def body(self, name: str) -> Body:
        for b in self.bodies:
            if b.name == name:
                return b
        raise JointError(f"{self.kind}: no body {name!r}; it has {[b.name for b in self.bodies]}")

    def cast_half(self, side: str) -> m3d.Manifold:
        """The cast metal of one side (what goes into the STL)."""
        return union(b.solid for b in self.bodies if b.side == side and b.cast)

    @property
    def bought(self) -> list:
        return [b.bought for b in self.bodies if b.bought]

    def fuse(self, host: m3d.Manifold, side: str) -> m3d.Manifold:
        """The host with this side's keep-out cleared and the cast half joined. Raises when they do not join."""
        cleared = host - self.keepout[side] if side in self.keepout else host
        out = cleared + self.cast_half(side)
        before = len(cleared.decompose()) + len(self.cast_half(side).decompose())
        if len(out.decompose()) >= before:
            raise JointError(f"{self.kind}: side {side!r} does not touch its host at "
                             f"{np.round(self.anchors[side].point, 2).tolist()}; the joint would fall off")
        return out

    def placed(self, matrix) -> "Joint":
        """The joint moved onto the piece by a rigid 3 × 4 matrix [R | t] (no mirroring, no scaling)."""
        m = np.asarray(matrix, float)
        R, t = m[:, :3], m[:, 3]
        if not np.allclose(R @ R.T, np.eye(3), atol=1e-6) or np.linalg.det(R) < 0:
            raise JointError(f"{self.kind}: placed() takes a rigid rotation + translation only")

        def point(p):
            return tuple(R @ np.asarray(p, float) + t)

        def direction(d):
            return tuple(R @ np.asarray(d, float))

        def motion(mo):
            return mo and replace(mo, axis=direction(mo.axis), origin=point(mo.origin))

        def move(s):
            return s.transform(m)

        rel = self.release and Release(self.release.how, {k: move(v) for k, v in self.release.shapes.items()},
                                       motion(self.release.motion))
        return replace(self, bodies=tuple(replace(b, solid=move(b.solid)) for b in self.bodies),
                       anchors={s: replace(a, point=point(a.point), outward=direction(a.outward))
                                for s, a in self.anchors.items()},
                       motion=motion(self.motion), release=rel,
                       keepout={s: move(v) for s, v in self.keepout.items()})
