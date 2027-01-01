"""Engraved V cuts that open wider than 60 degrees, measured on the mesh.

    cuts, unmeasured = find(metal)      # each [{mm, at, open_deg, surface_mm, depth_mm}], narrowest first

`mm` is the width of the cut at half its depth, and that is what a machine's smallest detail is held against: where it is
smaller than the limit the machine closes the cut over more than half its depth, and a shallow scratch is left of it. It
is also what `machines._grooves` reads on steeper grooves (the median of a V's width), so 59 and 61 degrees agree.

How: every sharp concave edge of the mesh may be a cut's floor. From points along it the section across the floor is
walked face by face, up both walls. A ball of BALL_MM resting on that section touches it at the two lips. A cut has two
of them, each a real edge, and a floor that narrows to a point; so an inner corner (no lips), a step (one), a fillet
and a dish (the ball reaches the bottom) are none. Page: agent/skills/machines.md.
"""
from __future__ import annotations

from typing import NamedTuple

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import castability

OPEN_DEG = (59.5, 120.0)   # narrower: machines._grooves measures it; wider: listed as unmeasured
FOLD_DEG = 10.0            # an edge that turns less than this is part of a smooth surface, not a floor
SEED_MM = 0.1              # one section per this much floor
STEP_MM = 0.01             # points along a section
REACH_MM = 1.0             # how far up each wall it is walked: a cut with longer walls is open enough for every machine
BALL_MM = 1.0              # radius of the ball that finds the lips; surfaces that curve gentler do not disturb it
LIP_MM, LIP_DEG = 0.05, 15.0   # a lip turns the section outwards by this angle within this length on either side
V_SHAPE = 0.62             # width at half depth / width at the surface: a V has 0.5, a round floor 0.7 and more
MIN_DEPTH_MM = 0.02        # shallower is the mesh's own noise
LINK_MM, LIKE = 0.25, 0.25     # neighbouring sections are one cut when their widths differ by no more than this share
CHUNK = 10_000             # sections worked on at a time
MAX_FACES_WALKED = 1000
BALL_MOVES = 60


class Mesh(NamedTuple):
    V: np.ndarray          # vertices
    F: np.ndarray          # faces
    N: np.ndarray          # face normals
    across: np.ndarray     # per half edge (3 * face + k, from corner k to k + 1): the half edge on the other face, or -1


class Seeds(NamedTuple):
    P: np.ndarray          # points on concave edges
    half: np.ndarray       # the half edge each lies on
    axis: np.ndarray       # the direction of the floor there
    length: np.ndarray     # mm of floor each stands for


class Sections(NamedTuple):
    mm: np.ndarray         # width at half depth
    surface: np.ndarray    # width between the lips
    depth: np.ndarray
    open_deg: np.ndarray
    lips: np.ndarray       # bool: two real lips were found


def _connected(metal) -> Mesh:
    V, same = np.unique(np.round(np.asarray(metal.vertices, float), 6), axis=0, return_inverse=True)
    F = same.reshape(-1)[np.asarray(metal.faces)].astype(np.int64)
    normal = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    size = np.linalg.norm(normal, axis=1)
    whole = size > 0
    F, normal = F[whole], normal[whole] / size[whole, None]
    return Mesh(V, F, normal, _across(F, len(V)))


def _across(F: np.ndarray, vertices: int) -> np.ndarray:
    a, b = F.ravel(), F[:, [1, 2, 0]].ravel()
    key = np.minimum(a, b) * vertices + np.maximum(a, b)
    order = np.argsort(key, kind='stable')
    _, first, count = np.unique(key[order], return_index=True, return_counts=True)
    one = first[count == 2]                      # an edge of one face, or of three, ends the walk
    out = np.full(len(key), -1, np.int64)
    out[order[one]], out[order[one + 1]] = order[one + 1], order[one]
    return out


def _floor_edges(m: Mesh) -> tuple[np.ndarray, np.ndarray]:
    """The concave half edges that turn by FOLD_DEG or more (one of each pair), and their turn's cosine."""
    half = np.flatnonzero(m.across > np.arange(len(m.across)))
    other = m.across[half]
    cosine = np.einsum('ij,ij->i', m.N[half // 3], m.N[other // 3])
    sharp = cosine < np.cos(np.radians(FOLD_DEG))
    half, other, cosine = half[sharp], other[sharp], cosine[sharp]
    tip = m.V[m.F[other // 3, (other % 3 + 2) % 3]]
    concave = np.einsum('ij,ij->i', tip - m.V[m.F[half // 3, half % 3]], m.N[half // 3]) > 0
    return half[concave], cosine[concave]


def _seeds(m: Mesh) -> Seeds:
    """Points along the floor edges, the sharpest one of each SEED_MM cell."""
    half, cosine = _floor_edges(m)
    start = m.V[m.F[half // 3, half % 3]]
    along = m.V[m.F[half // 3, (half % 3 + 1) % 3]] - start
    size = np.linalg.norm(along, axis=1)
    count = np.maximum(1, np.ceil(size / SEED_MM)).astype(int)
    edge = np.repeat(np.arange(len(half)), count)
    nth = np.arange(len(edge)) - np.repeat(np.cumsum(count) - count, count)
    P = start[edge] + along[edge] * ((nth + .5) / count[edge])[:, None]
    _, cell = np.unique(np.floor(P / SEED_MM).astype(np.int64), axis=0, return_inverse=True)
    cell = cell.reshape(-1)
    order = np.lexsort((cosine[edge], cell))
    keep = order[np.unique(cell[order], return_index=True)[1]]
    length = np.minimum(np.bincount(cell, weights=(size / count)[edge]), SEED_MM * np.sqrt(2))
    return Seeds(P[keep], half[edge[keep]], _floor_direction(P[keep], (along / size[:, None])[edge[keep]]), length)


def _floor_direction(P: np.ndarray, edge: np.ndarray, near_mm: float = 0.3) -> np.ndarray:
    """The line through the neighbouring floor points; the edge itself where they form none (a crossing, an end). On a
    mesh from a grid the edges zigzag along the floor."""
    if len(P) < 3:
        return edge
    far, near = cKDTree(P).query(P, k=min(9, len(P)), distance_upper_bound=near_mm, workers=-1)
    known = np.isfinite(far)
    Q = np.where(known[..., None], P[np.minimum(near, len(P) - 1)], 0.0)
    count = known.sum(1)
    Q = np.where(known[..., None], Q - (Q.sum(1) / count[:, None])[:, None, :], 0.0)
    spread, axes = np.linalg.eigh(np.einsum('nki,nkj->nij', Q, Q))
    line = (count >= 4) & (spread[:, 1] < 0.05 * spread[:, 2])
    # a line of seeds that runs across this edge belongs to other floors
    line &= np.abs(np.einsum('ij,ij->i', axes[:, :, 2], edge)) > 0.5
    return np.where(line[:, None], axes[:, :, 2], edge)


def _walk(m: Mesh, P, axis, half, right, up) -> np.ndarray:
    """The section through P square to axis, from half edge `half` over its face and on: its points every STEP_MM as
    (right, up) coordinates, (n, steps, 2), nan where it ended. Which edge it leaves by follows from the side of the
    plane each corner is on, so it cannot get lost between faces."""
    steps = int(round(REACH_MM / STEP_MM)) + 1
    out = np.full((len(P), steps, 2), np.nan)
    out[:, 0] = 0.0
    here, gone = np.zeros((len(P), 2)), np.zeros(len(P))
    alive = np.arange(len(P))
    for _ in range(MAX_FACES_WALKED):
        if not len(alive):
            break
        face, k = half // 3, half % 3
        corner = m.V[m.F[face]] - P[alive][:, None, :]
        side = np.einsum('nki,ni->nk', corner, axis[alive])
        row = np.arange(len(alive))
        a, b, c = side[row, k] >= 0, side[row, (k + 1) % 3] >= 0, side[row, (k + 2) % 3] >= 0
        leave = np.where(b != c, (k + 1) % 3, (k + 2) % 3)
        s0, s1 = side[row, leave], side[row, (leave + 1) % 3]
        good = a != b
        share = np.where(good, s0 / np.where(s0 == s1, 1, s0 - s1), 0)[:, None]
        point = corner[row, leave] * (1 - share) + corner[row, (leave + 1) % 3] * share
        there = np.stack([np.einsum('ij,ij->i', point, right[alive]), np.einsum('ij,ij->i', point, up[alive])], 1)
        end = np.where(good, gone + np.linalg.norm(there - here, axis=1), gone)
        _mark(out, alive, here, there, gone, end)
        half = m.across[3 * face + leave]
        on = good & (half >= 0) & (end < REACH_MM)
        alive, half, here, gone = alive[on], half[on], there[on], end[on]
    return out


def _mark(out, ray, here, there, gone, end) -> None:
    """Write the points of the pieces here -> there (at gone .. end along the section) that fall on whole steps."""
    first = np.floor(gone / STEP_MM).astype(int) + 1
    last = np.minimum(np.floor(end / STEP_MM).astype(int), out.shape[1] - 1)
    count = np.maximum(0, last - first + 1)
    piece = np.repeat(np.arange(len(ray)), count)
    step = first[piece] + np.arange(len(piece)) - np.repeat(np.cumsum(count) - count, count)
    share = ((step * STEP_MM - gone[piece]) / (end - gone)[piece])[:, None]
    out[ray[piece], step] = here[piece] * (1 - share) + there[piece] * share


def _lips(left: np.ndarray, right: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Where a ball of BALL_MM rests on each section: the step on the left and right wall, and whether it does rest on
    both (else it reaches the floor, or the walls stand further apart than the ball)."""
    n, steps = left.shape[:2]
    both, row = np.concatenate([left, right], 1), np.arange(n)
    touch = np.ones((2, n), int)
    rests, active = np.zeros(n, bool), row
    for _ in range(BALL_MOVES):
        a, b = left[active, touch[0, active]], right[active, touch[1, active]]
        chord = b - a
        square = (chord ** 2).sum(1)
        with np.errstate(invalid='ignore', divide='ignore'):
            lift = np.sqrt(BALL_MM ** 2 / square - .25)[:, None]
        middle = (a + b) / 2 + np.stack([-chord[:, 1], chord[:, 0]], 1) * lift
        off = ((both[active] - middle[:, None, :]) ** 2).sum(2)
        off = np.where(np.isnan(off), np.inf, off)
        deepest = off.argmin(1)
        inside = off[np.arange(len(active)), deepest] < (BALL_MM - 1e-5) ** 2
        possible = np.isfinite(lift[:, 0])
        rests[active[possible & ~inside]] = True
        move = possible & inside
        active, deepest = active[move], deepest[move]
        touch[(deepest >= steps).astype(int), active] = deepest % steps
        active = active[deepest % steps > 0]                     # it touches the floor itself: nothing is closed to it
        if not len(active):
            break
    return touch[0], touch[1], rests


def _turns_out(wall: np.ndarray, at: np.ndarray, sign: int) -> np.ndarray:
    """Does the section turn outwards, by LIP_DEG or more, at this step? sign: +1 on the right wall, -1 on the left."""
    row, reach = np.arange(len(wall)), int(round(LIP_MM / STEP_MM))
    inner, outer = wall[row, np.maximum(at - reach, 0)], wall[row, np.minimum(at + reach, wall.shape[1] - 1)]
    a, b = wall[row, at] - inner, outer - wall[row, at]
    turn = -sign * np.degrees(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1)))
    return (at + reach < wall.shape[1]) & (turn >= LIP_DEG)      # nan (the mesh ended) is False


def _at_half_depth(wall: np.ndarray, below: np.ndarray, floor: np.ndarray, half: np.ndarray) -> np.ndarray:
    """The point where the wall first comes up to half the depth. below: each step's depth under the lips."""
    row, step = np.arange(len(wall)), np.arange(wall.shape[1])
    up = np.where(np.isnan(below), False, below <= half[:, None]) & (step >= np.maximum(floor, 1)[:, None])
    k = np.maximum(up.argmax(1), 1)
    d0, d1 = below[row, k - 1], below[row, k]
    share = np.clip((d0 - half) / np.where(d0 == d1, 1, d0 - d1), 0, 1)[:, None]
    return wall[row, k - 1] * (1 - share) + wall[row, k] * share


def _read(left: np.ndarray, right: np.ndarray) -> Sections:
    row = np.arange(len(left))
    i, j, rests = _lips(left, right)
    a, b = left[row, i], right[row, j]
    lips = rests & _turns_out(left, i, -1) & _turns_out(right, j, 1)
    chord = b - a
    surface = np.linalg.norm(chord, axis=1)
    normal = np.stack([chord[:, 1], -chord[:, 0]], 1) / np.maximum(surface, 1e-9)[:, None]       # down, into the cut
    under = [np.einsum('nki,ni->nk', wall - a[:, None, :], normal) for wall in (left, right)]
    steps = np.arange(left.shape[1])
    held = [np.where((steps <= lip[:, None]) & ~np.isnan(u), u, -np.inf) for u, lip in zip(under, (i, j))]
    floor = [h.argmax(1) for h in held]
    deep = [h[row, f] for h, f in zip(held, floor)]
    depth = np.maximum(*deep)
    on_left = deep[0] > deep[1]
    bottom = np.where(on_left[:, None], left[row, floor[0]], right[row, floor[1]])
    p = _at_half_depth(left, under[0], np.where(on_left, floor[0], 0), depth / 2) - bottom
    q = _at_half_depth(right, under[1], np.where(on_left, 0, floor[1]), depth / 2) - bottom
    angle = np.degrees(np.abs(np.arctan2(p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0], (p * q).sum(1))))
    return Sections(np.linalg.norm(q - p, axis=1), surface, depth, angle, lips)


def walls(m: Mesh, seeds: Seeds) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Each section's directions right and up (n, 3), and its left and right wall as `_walk` gives them."""
    P, half, axis = seeds[:3]
    up = m.N[half // 3] + m.N[m.across[half] // 3]
    up -= axis * np.einsum('ij,ij->i', up, axis)[:, None]
    up /= np.maximum(np.linalg.norm(up, axis=1), 1e-9)[:, None]
    right = np.cross(up, axis)
    inward = np.cross(m.N[half // 3], m.V[m.F[half // 3, (half % 3 + 1) % 3]] - m.V[m.F[half // 3, half % 3]])
    flip = np.einsum('ij,ij->i', inward, right) < 0            # `half` belongs to the face on the left
    other = m.across[half]
    return (right, up, _walk(m, P, axis, np.where(flip, half, other), right, up),
            _walk(m, P, axis, np.where(flip, other, half), right, up))


def _sections(m: Mesh, seeds: Seeds) -> Sections:
    parts = []
    for start in range(0, len(seeds.P), CHUNK):
        parts.append(_read(*walls(m, Seeds(*(x[start:start + CHUNK] for x in seeds)))[2:]))
    return Sections(*(np.concatenate(column) for column in zip(*parts)))


def _joined(P: np.ndarray, length: np.ndarray, s: Sections, chosen: np.ndarray, min_area: float,
            short: list | None = None) -> list[dict]:
    """The chosen sections as cuts, narrowest first: neighbours of like width together, read by their median, if their
    walls cover min_area (what a patch must cover everywhere else in this check)."""
    here = np.flatnonzero(chosen)
    if not len(here):
        return []
    pairs = cKDTree(P[here]).query_pairs(LINK_MM, output_type='ndarray')
    a, b = s.mm[here[pairs[:, 0]]], s.mm[here[pairs[:, 1]]]
    pairs = pairs[np.abs(a - b) <= LIKE * np.maximum(a, b)]
    graph = coo_matrix((np.ones(len(pairs)), pairs.T), shape=(len(here),) * 2)
    count, label = connected_components(graph, directed=False)
    walls = 2 * np.hypot(s.surface / 2, s.depth)[here] * length[here]
    area = np.bincount(label, weights=walls, minlength=count)
    out = [_told(P, s, here[label == n]) for n in np.flatnonzero(area >= min_area)]
    if short is not None:               # half the area or more: one small change elsewhere brings it over or drops it
        near = (area < min_area) & (area >= min_area / 2)
        short += sorted((_told(P, s, here[label == n]) for n in np.flatnonzero(near)), key=lambda cut: cut['mm'])
    return sorted(out, key=lambda cut: cut['mm'])


def _told(P: np.ndarray, s: Sections, rows: np.ndarray) -> dict:
    """at: the section of median width, a point that is on the cut (the middle of a curved line is not)."""
    k = rows[np.argsort(s.mm[rows])[len(rows) // 2]]
    return {'mm': round(float(s.mm[k]), 3), 'at': np.round(P[k], 2).tolist(), 'open_deg': round(float(s.open_deg[k])),
            'surface_mm': round(float(s.surface[k]), 3), 'depth_mm': round(float(s.depth[k]), 3)}


def find(metal, min_area: float = castability.MIN_PATCH_AREA, short: list | None = None) -> tuple[list[dict], list[dict]]:
    """metal: the written piece (trimesh, mm). Returns the V cuts open between 60 and 120 degrees, and the other narrow
    marks with two lips (wider open, or with a round or flat floor), which nothing here can judge.
    short: a list to fill with the V cuts whose walls cover less than min_area but at least half of it."""
    m = _connected(metal)
    seeds = _seeds(m)
    if not len(seeds.P):
        return [], []
    s = _sections(m, seeds)
    real = s.lips & (s.depth >= MIN_DEPTH_MM)
    vee = s.mm <= V_SHAPE * s.surface
    cut = real & vee & (s.open_deg >= OPEN_DEG[0]) & (s.open_deg <= OPEN_DEG[1])
    other = real & ~cut & (s.open_deg > OPEN_DEG[0])
    return _joined(seeds.P, seeds.length, s, cut, min_area, short), _joined(seeds.P, seeds.length, s, other, min_area)
