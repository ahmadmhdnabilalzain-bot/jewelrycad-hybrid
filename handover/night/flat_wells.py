"""Flat blind wells: the ones `final_check.check_blind_wells` does not read, as it takes round floors only.

    PYTHONPATH=engine uv run --no-sync python handover/night/flat_wells.py            # the planted pair
    PYTHONPATH=engine uv run --no-sync python handover/night/flat_wells.py piece.stl  # a written casting

A tool for the lead's table, NOT a check: nothing calls it and it refuses nothing. Width is the narrow side (the pool
says "depth at most twice the width", workshop.yaml printed_pattern_minimums; no row speaks of area over perimeter), and
it counts only between two walls that face each other, or a corner of a wide well reads as a narrow one. It also looks
6 mm out, where the round check looks 1.6: a 4 mm box did not close round otherwise. The table is in flat_wells.md.
"""
from __future__ import annotations

import sys

import manifold3d as m3d
import numpy as np
import trimesh

import final_check as F
import seats

TURN = np.linspace(0, 2 * np.pi, 24, endpoint=False)
NARROWEST_MM = 0.4      # narrower is a narrow hole (`hole.narrow`)


def across(man, m, n, reach=6.0):
    """(width, shift to its middle) between two facing walls across the axis n at m; None where the metal does not close
    all round, or no two walls face each other."""
    u, v = F._around(n)
    d = np.outer(np.cos(TURN), u) + np.outer(np.sin(TURN), v)
    r, faces = np.zeros(24), np.zeros(24, bool)
    for k in range(24):
        hit = F._first(man, m, m + reach * d[k])
        if hit is None:
            return None
        r[k] = np.linalg.norm(np.asarray(hit.position) - m)
        faces[k] = np.dot(hit.normal, d[k]) < -0.9
    pair = faces[:12] & faces[12:]
    if not pair.any():
        return None
    k = np.flatnonzero(pair)[np.argmin((r[:12] + r[12:])[pair])]
    return float(r[k] + r[k + 12]), (r[k] - r[k + 12]) / 2 * d[k]


def flat_wells(surface) -> list[tuple]:
    """(depth over width, width, depth, middle, floor), worst first, of the blind wells deeper than WELL_DEPTH_X widths."""
    man, P, N, _ = surface
    _, first = np.unique((P / 0.2).astype(int), axis=0, return_index=True)
    found = []
    for p, n in zip(P[first], N[first]):
        if any(np.linalg.norm(p - x[4]) < max(x[1], 0.8) for x in found):
            continue
        got = across(man, p + 0.08 * n, n)
        if got is None:
            continue
        p = p + got[1]
        got = across(man, p + 0.08 * n, n)
        if got is None or got[0] < NARROWEST_MM:
            continue
        if F._first(man, p + 0.08 * n, p - 0.12 * n) is None:      # the shift left a ledge: no floor in the middle
            continue
        wide, depth = got[0], 0.08
        while depth < 12:
            up = across(man, p + (depth + 0.1) * n, n)
            if up is None or up[0] > 1.6 * wide:
                break
            depth += 0.1
        if depth < F.HOLE_DEEP_MM or depth <= F.WELL_DEPTH_X * wide + F.WELL_READ_MM:
            continue
        mouth = p + (depth + 0.1) * n
        if F._first(man, p + 1e-3 * n, mouth) is None and not F._hits(man, mouth, n, 40):     # open above, shut below
            found.append((depth / wide, wide, depth, p + depth / 2 * n, p))
    return sorted(found, key=lambda x: -x[0])


def ledge() -> trimesh.Trimesh:
    """A slot open at both ends, wider below: its ledge faces into open air and is no floor."""
    slot = (m3d.Manifold.cube((1.0, 3.0, 5.0), True).translate((0, 0, 2.0))
            + m3d.Manifold.cube((1.4, 3.0, 3.6), True).translate((0, 0, -1.75)))
    return seats.manifold_to_trimesh(m3d.Manifold.cube((8, 8, 7), True) - slot)


def planted(a: float, b: float, deep: float) -> trimesh.Trimesh:
    hole = m3d.Manifold.cube((a, b, deep), True).translate((0, 0, 3.5 - deep / 2 + 1e-3))
    return seats.manifold_to_trimesh(m3d.Manifold.cube((8, 8, 7), True) - hole)


if __name__ == '__main__':
    meshes = ([(path, trimesh.load(path)) for path in sys.argv[1:]] or
              [(f'{a} x {b}, {d} deep', planted(a, b, d))
               for a, b, d in ((4, 2.41, 6.7), (4, 2.4, 4.7), (3, 1, 2.6), (3, 1, 1.9), (2, 0.6, 1.6), (2, 0.6, 1.1))] +
              [('a through slot with a ledge', ledge())])
    for name, mesh in meshes:
        print(name, [(round(float(x), 2), round(float(w), 2), round(float(d), 2), np.round(at, 1).tolist())
                     for x, w, d, at, _ in flat_wells(F._surface(mesh))][:4])
