"""Does a fillet that was placed show in the finished metal? Cut through it and look.

A fillet built for another size of post lies buried in the metal, and the joint stays a sharp corner though the code has a
fillet (once 12 of 16 joints of one head). Name every joint a piece rounds and ask here, on the finished body:

    fillets.check(mesh, [fillets.Joint('foot 1', at=(x, y, z), axis=(0, 0, 1))], radius=0.2)    # raises FilletError

at: where the two faces would meet, were there no fillet. axis: along the joint; the cut stands square to it. ends: the places where
the fillet runs out into another edge. Built bar by bar it often stops there in a small V, open to the outside, where no wheel
reaches (the same head again): any corner that turns inwards by more than CREASE_DEG near an end is refused. A distance field
(`bench.rods`) lets the two roundings run into each other.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

STEP = 0.01             # mm between the places looked at along the cut's outline
SHARE = 0.4             # a hollow of less than this share of the radius asked for is no fillet of that radius
CREASE_DEG = 35.0       # between two faces of the mesh; a fillet of 0.12 mm on a grid of 0.03 turns 14 from face to face
CREASE_MM = 0.05        # all such edges near one end, together: less is the mesh's own crumbs, not a V one can see
NEAR = 3.0              # how many radii from the end count as near


class FilletError(ValueError):
    pass


@dataclass(frozen=True)
class Joint:
    name: str
    at: tuple
    axis: tuple = (0.0, 0.0, 1.0)
    ends: tuple = ()


def hollow(mesh, joint: Joint, radius: float) -> tuple[float, float]:
    """(degrees the outline turns inwards near the joint, the smallest radius it turns with), on a cut through the finished
    mesh. (0, inf): no hollow there at all."""
    axis = np.asarray(joint.axis, float) / np.linalg.norm(joint.axis)
    side = np.cross(axis, [1.0, 0, 0] if abs(axis[0]) < 0.9 else [0, 1.0, 0])
    side /= np.linalg.norm(side)
    frame, at = np.array([side, np.cross(axis, side)]), np.asarray(joint.at, float)
    cut = mesh.section(axis, at)
    if cut is None:
        raise FilletError(f'{joint.name}: no metal where the joint should be, at {np.round(at, 2).tolist()}')
    turned, tightest = 0.0, np.inf
    window = max(3, round(SHARE * radius / STEP))
    for line in cut.discrete:
        flat = (np.asarray(line) - at) @ frame.T
        length = np.hypot(*np.diff(flat, axis=0).T)
        flat = flat[np.concatenate([[True], length > 1e-6])]
        along = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(flat, axis=0).T))])
        if along[-1] < 4 * radius:
            continue
        n = int(along[-1] / STEP)
        where = np.arange(n) * along[-1] / n
        p = np.column_stack([np.interp(where, along, flat[:, k]) for k in (0, 1)])
        step = np.roll(p, -1, 0) - p
        # which side the metal is on: a point a little to the left of the first straight stretch, asked of the mesh's outline
        area = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1))
        inside = sum(_holds(np.asarray(o) @ frame.T - at @ frame.T, p[0]) for o in cut.discrete if o is not line)
        sign = np.sign(area) * (-1 if inside % 2 else 1)                 # an outline inside another one is a hole
        angle = np.arctan2(step[:, 1], step[:, 0])
        turn = -sign * ((np.roll(angle, -1) - angle + np.pi) % (2 * np.pi) - np.pi)
        near = np.hypot(*np.roll(p, -1, 0).T) < 1.2 * radius
        if not near.any():
            continue
        turn = np.where(near, turn, 0.0)
        turned = max(turned, float(np.degrees(turn[turn > 0].sum())))
        # the most it turns inwards over a short stretch: that stretch's length over its turn is the radius there
        run = np.convolve(np.concatenate([turn[-window:], turn, turn[:window]]), np.ones(window), 'same')[window:-window]
        most = float(run[near].max())
        if most > np.radians(5):
            tightest = min(tightest, window * STEP / most)
    return turned, tightest


def _holds(ring: np.ndarray, q: np.ndarray) -> bool:
    a, b = ring[:-1], ring[1:]
    up = (a[:, 1] > q[1]) != (b[:, 1] > q[1])
    a, b = a[up], b[up]
    return bool(np.sum(q[0] < a[:, 0] + (q[1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])) % 2)


def creases(mesh, joint: Joint, radius: float) -> list[str]:
    """The Vs where the joint's fillet runs out."""
    edges = mesh.face_adjacency_edges[~mesh.face_adjacency_convex & (mesh.face_adjacency_angles > np.radians(CREASE_DEG))]
    a, b = mesh.vertices[edges[:, 0]], mesh.vertices[edges[:, 1]]
    middle, long = (a + b) / 2, np.linalg.norm(b - a, axis=1)
    out = []
    for end in joint.ends:
        total = long[np.linalg.norm(middle - end, axis=1) < NEAR * radius].sum()
        if total > CREASE_MM:
            out.append(f'{joint.name}: its fillet runs out in a V at {np.round(end, 2).tolist()}: {total:.2f} mm of corner sharper than '
                       f'{CREASE_DEG:g} degrees, open to the outside')
    return out


def problems(mesh, joints: list[Joint], radius: float) -> list[str]:
    out = []
    for j in joints:
        turned, r = hollow(mesh, j, radius)
        if turned < 20:
            out.append(f'{j.name}: no hollow corner at {np.round(j.at, 2).tolist()}: the place is wrong, or the joint is not there')
        elif r < SHARE * radius:
            out.append(f'{j.name}: a sharp corner at {np.round(j.at, 2).tolist()}, radius {r:.2f} mm where {radius:.2f} was built: '
                       'the fillet lies buried or was cut away')
        out += creases(mesh, j, radius)
    return out


def check(mesh, joints: list[Joint], radius: float) -> None:
    bad = problems(mesh, joints, radius)
    if bad:
        raise FilletError('; '.join(bad))
