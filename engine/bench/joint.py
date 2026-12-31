"""Castings that are soldered or laser welded together after some of the bench work.

    failing, notes = joint.check(sent, parts, 'soldered')          # sent: the joined piece, parts: ((name, trimesh), ..)
    failing, notes = joint.setter_room(sent, stones, parts)        # a stone set before a part is joined: without it

'assembled': the parts are fitted and stay free (a tongue in its box, a hinged safety): they need not touch.

The signed file is the joined body. Each part is its own casting and file, lying where it goes: they must not overlap,
must add up to the signed piece, and each must meet another. The faces where they meet are told for the spec sheet; no
floor is set for a joint's size (no sourced number in the pool).
"""
from __future__ import annotations

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import seats
from bench import setter

KINDS = ('soldered', 'laser welded', 'assembled')
MEET_MM = 0.03              # faces this close are one joint
SPACING_MM = 0.05
OVERLAP_MM3 = 0.02          # parts may not fill the same space
ADD_UP = 0.005              # the parts' volume against the signed piece's


def _faces(a: trimesh.Trimesh, b: trimesh.Trimesh) -> list[tuple[np.ndarray, float]]:
    """(middle, mm2) of each place where the two parts meet."""
    n = int(np.clip(a.area / SPACING_MM ** 2, 1000, 600_000))
    P = np.asarray(trimesh.sample.sample_surface(a, n, seed=0)[0])
    B = np.asarray(trimesh.sample.sample_surface(b, int(np.clip(b.area / SPACING_MM ** 2, 1000, 600_000)), seed=1)[0])
    P = P[np.isfinite(cKDTree(B).query(P, distance_upper_bound=MEET_MM + SPACING_MM)[0])]
    if len(P):
        P = P[trimesh.proximity.closest_point(b, P)[1] <= MEET_MM]
    if len(P) < 10:
        return []
    pairs = cKDTree(P).query_pairs(4 * SPACING_MM, output_type='ndarray')
    graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(P), len(P)))
    count, label = connected_components(graph, directed=False)
    out = []
    for k in range(count):
        Q = P[label == k]
        if len(Q) >= 10:
            out.append((Q.mean(0), float(len(Q) * a.area / n)))
    return out


def check(sent: trimesh.Trimesh, parts, kind: str) -> tuple[list[str], list[str]]:
    """(why the parts are not this piece, what the sheet says of the joint)."""
    failing, notes = [], []
    if len(parts) < 2 or len({n for n, _ in parts}) != len(parts):
        return [f'joint: a {kind} piece has at least two named parts, given {[n for n, _ in parts]}'], notes
    solids = {}
    for name, m in parts:
        if not m.is_watertight or len(m.split(only_watertight=False)) != 1:
            failing.append(f'joint: part {name} is not one closed casting')
        solids[name] = seats.trimesh_to_manifold(m)
    names = [n for n, _ in parts]
    joined = {n: {n} for n in names}
    faces = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            over = float((solids[a] ^ solids[b]).volume())
            if over > OVERLAP_MM3:
                failing.append(f'joint: parts {a} and {b} overlap ({over:.3f} mm3)')
            met = _faces(dict(parts)[a], dict(parts)[b])
            if met:
                faces.append((a, b, met))
                group = joined[a] | joined[b]
                for n in group:
                    joined[n] = group
    for n in names:
        if kind != 'assembled' and joined[n] != joined[names[0]]:
            failing.append(f'joint: part {n} is joined to nothing that holds {names[0]}')
    total = sum(float(s.volume()) for s in solids.values())
    signed = abs(float(sent.volume))
    if abs(total - signed) > ADD_UP * signed:
        failing.append(f'joint: the parts do not add up to the signed piece ({total:.2f} against {signed:.2f} mm3)')
    for a, b, met in faces:
        places = ', '.join(f'{np.round(c, 2).tolist()} ({area:.2f} mm2)' for c, area in met)
        notes.append(f"{kind}: {a} to {b}, {len(met)} face{'s' if len(met) > 1 else ''} at {places}")
    return failing, notes


def setter_room(sent: trimesh.Trimesh, stones, parts) -> tuple[list[str], list[dict]]:
    """(what no setter can do, setter.room's rows): a stone marked set_before=<part> is read on the other parts alone,
    every other stone on the joined piece."""
    names = [n for n, _ in parts]
    stones = list(stones)
    failing, rows = [], []
    for before in sorted({s.extra.get('set_before') for s in stones}, key=str):
        ids = [i for i, s in enumerate(stones) if s.extra.get('set_before') == before]
        if before is None:
            mesh = sent
        elif before in names:
            rest = [seats.trimesh_to_manifold(m) for n, m in parts if n != before]
            mesh = seats.manifold_to_trimesh(sum(rest[1:], rest[0]))
        else:
            failing.append(f"setter: there is no part '{before}' (parts: {names}); stones {ids}")
            continue
        for row in setter.room(mesh, [stones[i] for i in ids]):
            row['stone'] = ids[row['stone']]
            row['set_before'] = None            # read for real: no longer a note
            rows.append(row)
    rows.sort(key=lambda r: r['stone'])
    shut, _ = setter.problems(sent, stones, rows=rows)
    return failing + [f'setter: {line}' for line in shut], rows
