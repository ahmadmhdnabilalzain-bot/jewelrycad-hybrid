"""The rods and balls the export's cleaning lays where two surfaces only just touch (export.seal_pinches).

They are metal nobody drew: a judge found pegs 0.2 to 0.3 mm thick standing across the wires of a signed piece, one of
them on a stone's seat. Here each is measured on the written mesh: how far it stands out of the metal that was there
before the cleaning. Buried: counted. Proud: told, the worst first, with the cure. Proud on a stone's seat, on a fitted
part, breaking the outline or standing in an opening: refused.
"""
from __future__ import annotations

import manifold3d as m3d
import numba as nb
import numpy as np
import trimesh
from scipy.spatial import cKDTree

import export
import rays

PROUD_MM = 0.03     # under this a peg is inside what polishing takes off
NEAR_MM = 0.10      # nearer a stone or a fitted part than this is on it
TOLD = 5            # places named in a line; the count is of all
CURE = 'let the two parts sink into each other by 0.05 mm'


def _solid(p) -> m3d.Manifold:
    a, b = np.asarray(p['a'], float), np.asarray(p['b'], float)
    ball = m3d.Manifold.sphere(p['r'] + 0.01, 24)
    return m3d.Manifold.batch_hull([ball.translate(a), ball.translate(b)])


def _mesh(man: m3d.Manifold) -> trimesh.Trimesh:
    out = man.to_mesh()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)


@nb.njit(cache=True, parallel=True)
def _nearest(points, a, b, c, low, high, out):
    """out: on entry each point's distance squared to some corner; on leaving, to the nearest of the triangles a b c. A
    triangle whose box is no nearer than what is already found is passed over, so nearly all of them cost one look."""
    for i in nb.prange(len(points)):
        x, y, z = points[i]
        best = out[i]
        for t in range(len(a)):
            dx = max(low[t, 0] - x, 0.0, x - high[t, 0])
            dy = max(low[t, 1] - y, 0.0, y - high[t, 1])
            dz = max(low[t, 2] - z, 0.0, z - high[t, 2])
            if dx * dx + dy * dy + dz * dz >= best:
                continue
            ab, ac, ap = b[t] - a[t], c[t] - a[t], points[i] - a[t]          # Ericson, Real-Time Collision Detection, 5.1.5
            d1, d2 = (ab * ap).sum(), (ac * ap).sum()
            bp, cp = points[i] - b[t], points[i] - c[t]
            d3, d4, d5, d6 = (ab * bp).sum(), (ac * bp).sum(), (ab * cp).sum(), (ac * cp).sum()
            va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
            if d1 <= 0 and d2 <= 0:
                v, w = 0.0, 0.0
            elif d3 >= 0 and d4 <= d3:
                v, w = 1.0, 0.0
            elif d6 >= 0 and d5 <= d6:
                v, w = 0.0, 1.0
            elif vc <= 0 and d1 >= 0 and d3 <= 0:
                v, w = d1 / (d1 - d3), 0.0
            elif vb <= 0 and d2 >= 0 and d6 <= 0:
                v, w = 0.0, d2 / (d2 - d6)
            elif va <= 0 and d4 - d3 >= 0 and d5 - d6 >= 0:
                w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
                v = 1.0 - w
            else:
                v, w = vb / (va + vb + vc), vc / (va + vb + vc)
            off = ap - v * ab - w * ac
            best = min(best, (off * off).sum())
        out[i] = best


def _off_surface(points: np.ndarray, tris: np.ndarray) -> np.ndarray:
    """Each point's distance to the nearest of the triangles."""
    points, tris = np.ascontiguousarray(points, float), np.ascontiguousarray(tris, float)
    tris = tris[trimesh.triangles.area(tris) > 0]                           # a flat one is the edge of its neighbours
    if not len(tris) or not len(points):
        return np.full(len(points), np.inf)
    out = cKDTree(tris.reshape(-1, 3)).query(points)[0] ** 2
    _nearest(points, *(np.ascontiguousarray(tris[:, i]) for i in range(3)), tris.min(1), tris.max(1), out)
    return np.sqrt(out)


def _segment(points, a, b):
    d = b - a
    t = np.clip((points - a) @ d / max(d @ d, 1e-12), 0, 1)
    return np.linalg.norm(points - a - t[:, None] * d, axis=1)


def measure(before: trimesh.Trimesh, written: trimesh.Trimesh, placed) -> list[dict]:
    """One row for each rod or ball that added metal: at (where it stands furthest out), proud (mm), size (its
    radius), points (of its new surface, those more than PROUD_MM out)."""
    fill = [p for p in placed if not p['cut']]
    if not fill:
        return []
    around = m3d.Manifold.batch_boolean([_solid(p) for p in fill], m3d.OpType.Add)
    added = (export._manifold(written) ^ around) - export._manifold(before)
    rows = [{'at': [round(float(v), 2) for v in (np.add(p['a'], p['b']) / 2)], 'proud': 0.0, 'size': p['r'],
             'points': np.zeros((0, 3))} for p in fill]
    if added.is_empty():
        return rows
    new = _mesh(added)
    v, f = trimesh.remesh.subdivide_to_size(new.vertices, new.faces, 0.06, max_iter=20)
    points = np.unique(np.round(np.vstack([v, v[f].mean(1)]), 5), axis=0)
    owner, nearest = np.zeros(len(points), int), np.full(len(points), np.inf)
    for i, p in enumerate(fill):                                            # one rod at a time: all at once took gigabytes
        away = _segment(points, np.asarray(p['a'], float), np.asarray(p['b'], float)) - p['r']
        closer = away < nearest
        owner[closer], nearest[closer] = i, away[closer]
    tris = np.asarray(before.triangles)
    low, high = tris.min(1), tris.max(1)
    for i, p in enumerate(fill):
        mine = points[owner == i]
        if not len(mine):
            continue
        reach = 2 * p['r'] + 0.3
        near = np.all((high >= mine.min(0) - reach) & (low <= mine.max(0) + reach), axis=1)
        off = _off_surface(mine, tris[near]) if near.any() else np.full(len(mine), reach)
        worst = int(off.argmax())
        rows[i].update(at=[round(float(v), 2) for v in mine[worst]], proud=float(off[worst]),
                       points=mine[off > PROUD_MM])
    return rows


def _outside_the_view(before: trimesh.Trimesh, points: np.ndarray, view) -> bool:
    """Whether any of the points, seen along `view`, has no metal in front of it or behind it, PROUD_MM round about."""
    z = np.asarray(view, float)
    z = z / np.linalg.norm(z)
    x = np.cross(z, [1.0, 0, 0] if abs(z[0]) < 0.9 else [0, 1.0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    bare = np.ones(len(points), bool)
    for off in (0 * x, x, -x, y, -y):
        for d in (z, -z):
            hit, _ = rays.first_hit(before, points + PROUD_MM * off, np.tile(d, (len(points), 1)))
            bare &= ~np.isfinite(hit)
    return bool(bare.any())


def _on(points: np.ndarray, solid: trimesh.Trimesh) -> bool:
    """Whether any point is inside the solid or nearer its surface than NEAR_MM."""
    near = np.all((points >= solid.bounds[0] - NEAR_MM) & (points <= solid.bounds[1] + NEAR_MM), axis=1)
    if not near.any():
        return False
    q = points[near]
    return bool((_off_surface(q, np.asarray(solid.triangles)) <= NEAR_MM).any() or solid.contains(q).any())


def _places(rows) -> str:
    told = ', '.join(f"{r['proud']:.2f} mm proud at {r['at']}" for r in rows[:TOLD])
    return told + (f' and {len(rows) - TOLD} more' if len(rows) > TOLD else '')


def remark(rows) -> str:
    rows = sorted(rows, key=lambda r: -r['proud'])
    return (f'stray pegs: {len(rows)} left by the cleaning where two surfaces only just touch, standing out of the '
            f'metal ({_places(rows)}); {CURE}')


def judge(before, written, placed, stones=(), fitted=(), view=(0.0, 0.0, 1.0), near=()) -> tuple[list, list, list]:
    """(failing, remarks, notes). stones: export.Stone; fitted: the solids of the bought parts (pins, wires, posts,
    rings); view: the direction the piece's front is seen from; near: (name, a, b, mm) places of the metal that work, such
    as a hinge's axis: a peg within mm of the line a-b is refused under that name."""
    rows = measure(before, written, placed)
    buried = [r for r in rows if r['proud'] <= PROUD_MM]
    proud = sorted((r for r in rows if r['proud'] > PROUD_MM), key=lambda r: -r['proud'])
    notes = [f'stray pegs: {len(buried)} rods or balls of the cleaning are inside the metal or under {PROUD_MM} mm '
             'proud'] if buried else []
    cuts = sum(bool(p['cut']) for p in placed)
    if cuts:
        notes.append(f'stray pegs: {cuts} pinches in the finger hole\'s wall were cut open')
    if not proud:
        return [], [], notes
    gems = [export.gem_mesh(s) for s in stones]
    where = {'on a stone\'s seat': lambda r: any(_on(r['points'], g) for g in gems),
             'on a fitted part': lambda r: any(_on(r['points'], f) for f in fitted),
             'breaking the outline or standing in an opening': lambda r: _outside_the_view(before, r['points'], view)}
    for name, a, b, reach in near:
        a, b = np.asarray(a, float), np.asarray(b, float)
        where[name] = lambda r, a=a, b=b, reach=reach: bool((_segment(r['points'], a, b) <= reach).any())
    refused, failing = [], []
    for name, hit in where.items():
        here = [r for r in proud if not any(r is x for x in refused) and hit(r)]
        if here:
            refused += here
            failing.append(f'stray pegs: {len(here)} {name} ({_places(here)}); {CURE}')
    rest = [r for r in proud if not any(r is x for x in refused)]
    return failing, [remark(rest)] if rest else [], notes
