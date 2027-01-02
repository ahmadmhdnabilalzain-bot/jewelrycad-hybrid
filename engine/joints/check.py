"""Does a joint work? Measured on its finished solids, for tests and for the final check.

1. Sound: every body is one closed solid.
2. Free: closed, no two bodies overlap and the cast halves keep the joint's clearance.
3. Moves: through the whole motion range no two bodies collide.
4. Holds: no body can be pulled, pushed, lifted or wiggled out of the others (a search over its free positions).
5. Opens (clasps): in the released state side b leaves along the release motion without a collision.
"""
from __future__ import annotations

import heapq
import itertools

import manifold3d as m3d
import numpy as np

from .base import Joint, JointError, rotation_about, union

OVERLAP_MM3 = 1e-5  # boolean noise between touching facets
GAP_TOL = 0.01  # facet allowance on a designed clearance
SOLDER_GAP = 0.05  # a soldered pair must sit this close (the capillary fit of a solder joint; inferred)
MOTION_STEPS = 25
# The escape search. Step 0.15 is under the thinnest wall of any joint (0.5), so a body cannot jump through metal.
# A body that gets its reach away from where it started is out. The reach is farther than the joint's own slack: the
# longest opening the other body passes through, plus REACH_MARGIN, and never under REACH.
STEP = 0.15
REACH = 2.5
REACH_MARGIN = 1.0
LARGE = 200_000  # triangles; above it only the metal near the joint is searched (4 million: over 10 minutes and 13 GB, now 42 s)
TILT_DEG = 12.0  # the search repeats with the body tipped this far about each axis
MOVES = tuple(itertools.product(range(3), (-1, 1)))  # (axis, sign): every way a body can creep


def overlap(a: m3d.Manifold, b: m3d.Manifold) -> float:
    return abs((a ^ b).volume())


def _threaded(body: m3d.Manifold, other: m3d.Manifold) -> float:
    """The longest opening of `body` that `other` passes through, mm; 0 when it passes through none. Each loose solid is
    looked at flat on, along the axis it is thinnest on: a link's opening shows there however the link lies."""
    longest = 0.0
    for part in body.decompose():
        points = np.asarray(part.to_mesh().vert_properties)[:, :3]
        centre = points.mean(axis=0)
        axes = np.linalg.svd(points - centre, full_matrices=False)[2]  # rows: widest first, thinnest last
        if np.linalg.det(axes) < 0:
            axes[0] *= -1
        lay = np.c_[axes, -axes @ centre].tolist()
        flat = part.transform(lay)
        lo_hi = flat.bounding_box()
        through = other.transform(lay).trim_by_plane((0, 0, 1), lo_hi[2]).trim_by_plane((0, 0, -1), -lo_hi[5])
        if through.is_empty():
            continue
        through = through.project()
        for ring in flat.project().to_polygons():
            x, y = ring[:, 0], ring[:, 1]
            if np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)) >= 0:
                continue  # an outline, not a hole
            if (m3d.CrossSection([ring[::-1]]) ^ through).area() > 1e-6:
                longest = max(longest, float(np.linalg.norm(ring[:, None] - ring[None, :], axis=2).max()))
    return longest


def reach_for(fixed: m3d.Manifold, moving: m3d.Manifold) -> float:
    opening = max(_threaded(fixed, moving), _threaded(moving, fixed))
    return max(REACH, opening + REACH_MARGIN) if opening else REACH


def escape_offset(fixed: m3d.Manifold, moving: m3d.Manifold, reach: float | None = None, step: float = STEP,
                  tilts: bool = True, moves: tuple = MOVES) -> tuple | None:
    """The offset at which `moving` has left `fixed`, or None when `fixed` holds it. Best-first search (farthest
    first) over the collision-free translations on a `step` lattice, repeated for small tilts about the body's own
    centre. moves: the directions it may creep in, where only those matter (a toggle is loose when slack; what counts
    is that it does not follow the pull). reach: None takes it from the metal (reach_for)."""
    if reach is None:
        # Held at REACH is held at any longer reach, so the metal is read only for a body that got out there.
        out = escape_offset(fixed, moving, REACH, step, tilts, moves)
        longer = reach_for(fixed, moving) if out is not None else REACH
        return out if longer <= REACH else escape_offset(fixed, moving, longer, step, tilts, moves)
    bb = np.array(moving.bounding_box())
    centre = (bb[:3] + bb[3:]) / 2
    poses = [None] + ([(axis, s * TILT_DEG) for axis in np.eye(3) for s in (-1, 1)] if tilts else [])
    for pose in poses:
        body = moving if pose is None else moving.transform(rotation_about(centre, pose[0], pose[1]))
        out = _search(fixed, body, reach, step, moves)
        if out is not None:
            return out
    return None


def _meeting(a: m3d.Manifold, b: m3d.Manifold, pad: float) -> m3d.Manifold:
    """The part of `a` that `b`, moved up to `pad` along each axis, can touch: what lies in b's box grown by pad."""
    box = np.array(b.bounding_box())
    return a ^ m3d.Manifold.cube((box[3:] - box[:3] + 2 * pad).tolist()).translate((box[:3] - pad).tolist())


def _search(fixed, body, reach, step, moves) -> tuple | None:
    if fixed.num_tri() + body.num_tri() > LARGE:     # the overlaps stay the same: they lie in both boxes
        fixed, body = _meeting(fixed, body, reach + 2 * step), _meeting(body, fixed, reach + 2 * step)

    def free(cell):
        return overlap(fixed, body.translate([c * step for c in cell])) <= OVERLAP_MM3

    start = (0, 0, 0)
    if not free(start):
        return None  # this tilt cannot be reached in place
    seen, tick = {start}, itertools.count()
    queue = [(0.0, next(tick), start)]
    while queue:
        _, _, cell = heapq.heappop(queue)
        for axis, sign in moves:
            nxt = tuple(c + (sign if i == axis else 0) for i, c in enumerate(cell))
            if nxt in seen:
                continue
            seen.add(nxt)
            if not free(nxt):
                continue
            dist = step * float(np.linalg.norm(nxt))
            if dist >= reach:
                return tuple(round(c * step, 3) for c in nxt)
            heapq.heappush(queue, (-dist, next(tick), nxt))
    return None


def sound_failures(joint: Joint) -> list[str]:
    out = []
    for b in joint.bodies:
        if b.solid.status() != m3d.Error.NoError or b.solid.volume() <= 0:
            out.append(f"{b.name}: not a closed solid")
        elif len(b.solid.decompose()) != 1:
            out.append(f"{b.name}: {len(b.solid.decompose())} loose pieces, expected 1")
    for p, q in joint.soldered:
        gap = joint.body(p).solid.min_gap(joint.body(q).solid, 1.0)
        if gap > SOLDER_GAP:
            out.append(f"{p} and {q} are {gap:.3f} mm apart, solder cannot bridge more than {SOLDER_GAP}")
    return out


def closed_failures(joint: Joint) -> list[str]:
    out = []
    for p, q in itertools.combinations(joint.bodies, 2):
        v = overlap(p.solid, q.solid)
        if v > OVERLAP_MM3:
            out.append(f"closed: {p.name} and {q.name} overlap by {v:.4f} mm3 (they would cast as one)")
        elif p.cast and q.cast and p.side != q.side:
            gap = p.solid.min_gap(q.solid, joint.clearance + 1.0)
            if gap < joint.clearance - GAP_TOL:
                out.append(f"closed: {p.name} to {q.name} gap {gap:.3f} < {joint.clearance}")
    return out


def motion_failures(joint: Joint, steps: int = MOTION_STEPS) -> list[str]:
    mo = joint.motion
    if mo is None:
        return []
    fixed = union(b.solid for b in joint.bodies if b.side == "a")
    moving = union(b.solid for b in joint.bodies if b.side == "b")
    out = []
    for value in np.linspace(mo.lo, mo.hi, steps):
        v = overlap(fixed, moving.transform(mo.matrix(float(value))))
        if v > OVERLAP_MM3:
            out.append(f"{mo.kind} {value:.1f}: the halves collide by {v:.4f} mm3")
    return out


def _units(joint: Joint) -> list[tuple]:
    """The bodies that move as one: each soldered group, and every other body alone."""
    groups = [{b.name} for b in joint.bodies]
    for pair in joint.soldered:
        touched = [g for g in groups if g & set(pair)]
        groups = [g for g in groups if g not in touched] + [set().union(*touched)]
    return [tuple(b for b in joint.bodies if b.name in g) for g in groups]


def pull_failures(joint: Joint, reach: float | None = None) -> list[str]:
    """Every body (a soldered group as one) against all the others: nothing may come out."""
    out = []
    units = _units(joint)
    for unit in units:
        rest = union(b.solid for other in units if other is not unit for b in other)
        off = escape_offset(rest, union(b.solid for b in unit), reach)
        if off is not None:
            out.append(f"{' + '.join(b.name for b in unit)} comes out: free at offset {off} mm")
    return out


def release_failures(joint: Joint, steps: int = MOTION_STEPS) -> list[str]:
    rel = joint.release
    if rel is None:
        return []
    shapes = {b.name: rel.shapes.get(b.name, b.solid) for b in joint.bodies}
    fixed = union(shapes[b.name] for b in joint.bodies if b.side == "a")
    moving = union(shapes[b.name] for b in joint.bodies if b.side == "b")
    out = []
    for value in np.linspace(rel.motion.lo, rel.motion.hi, steps):
        v = overlap(fixed, moving.transform(rel.motion.matrix(float(value))))
        if v > OVERLAP_MM3:
            out.append(f"released ({rel.how}): at {value:.2f} the halves collide by {v:.4f} mm3")
    return out


def failures(joint: Joint, reach: float | None = None) -> list[str]:
    """Everything wrong with the joint; [] when it works."""
    bad = sound_failures(joint)
    if bad:
        return bad
    return closed_failures(joint) + motion_failures(joint) + pull_failures(joint, reach) + release_failures(joint)


def verify(joint: Joint, reach: float | None = None) -> None:
    bad = failures(joint, reach)
    if bad:
        raise JointError(f"{joint.kind}: " + "; ".join(bad))
