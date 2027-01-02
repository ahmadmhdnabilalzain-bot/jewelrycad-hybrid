"""Straight creases of 5 to 20 degrees that stand alone on a smooth face. A table to look at; it refuses nothing.

    PYTHONPATH=engine python handover/night/creases.py               # the planted cases
    PYTHONPATH=engine python handover/night/creases.py a.stl b.stl   # the table

An edge counts when the surface turns there and hardly at all beside it (0.2 to 0.6 mm off, on both sides), so the
facets of a coarse round are not it. Edges are chained, and a chain is told when it is straight and 1.5 mm or longer.
`curved`: the faces beside it bend too (a fold in a curve). Flat beside it may be a design, or a curve cut in wide flats.
facets.report cannot see these: it leaves straight creases out as designed lines, and reads the 95th percentile.
"""
import sys

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

TURN = (5.0 - 0.1, 20.0)
LONG_MM, STRAIGHT_MM = 1.5, 0.08       # a chain this long that leaves its own best line by less than this
NEAR, FAR = 0.2, 0.6                   # mm beside the edge where the surface is asked how it turns
SAMPLES = 24


def _angle(a, b):
    return np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', a, b), -1, 1)))


def _down(man, points, ups, reach):
    """Where a ray from `reach` above each point to `reach` below it first meets the metal: (how far off, normal)."""
    gap, normal = np.full(len(points), np.inf), np.zeros((len(points), 3))
    for k, (p, n) in enumerate(zip(points, ups)):
        hits = man.ray_cast(tuple(p + reach * n), tuple(p - reach * n))
        if hits:
            h = min(hits, key=lambda h: np.linalg.norm(np.asarray(h.position) - p))      # the nearest to the point
            gap[k], normal[k] = np.linalg.norm(np.asarray(h.position) - p), h.normal
    return gap, normal


def creases(m: trimesh.Trimesh) -> list[dict]:
    turn = np.degrees(m.face_adjacency_angles)
    pick = np.flatnonzero((turn >= TURN[0]) & (turn <= TURN[1]))
    if not len(pick):
        return []
    edges = m.face_adjacency_edges[pick]
    ends = m.vertices[edges]
    way = ends[:, 1] - ends[:, 0]
    length = np.linalg.norm(way, axis=1)
    keep = length > 1e-6
    pick, edges, ends, way, length = pick[keep], edges[keep], ends[keep], way[keep] / length[keep, None], length[keep]
    # two edges are one chain where they meet at a vertex and run on within 12 degrees of each other
    n = len(pick)
    at = coo_matrix((np.ones(2 * n), (np.repeat(np.arange(n), 2), edges.ravel())), (n, len(m.vertices))).tocsr()
    i, j = (at @ at.T).nonzero()
    on = (i < j) & (np.abs(np.einsum('ij,ij->i', way[i], way[j])) > np.cos(np.radians(12)))
    _, label = connected_components(coo_matrix((np.ones(on.sum()), (i[on], j[on])), (n, n)), directed=False)
    man = m3d.Manifold(m3d.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))
    out = []
    order = np.argsort(label, kind='stable')
    for rows in np.split(order, np.flatnonzero(np.diff(label[order])) + 1):
        if length[rows].sum() < LONG_MM:
            continue
        points = ends[rows].reshape(-1, 3)
        _, _, axes = np.linalg.svd(points - points.mean(0), full_matrices=False)
        along = (points - points.mean(0)) @ axes[0]
        off = np.linalg.norm(points - points.mean(0) - along[:, None] * axes[0], axis=1)
        if np.ptp(along) < LONG_MM or np.sqrt((off ** 2).mean()) > STRAIGHT_MM:
            continue
        # places spread evenly by length: by edge, a stub of 0.04 mm would have the same say as an edge of 3 mm
        order_ = rows[np.argsort((ends[rows].mean(1) - points.mean(0)) @ axes[0])]
        run = np.cumsum(length[order_])
        want = (np.arange(SAMPLES) + 0.5) / SAMPLES * run[-1]
        k = np.searchsorted(run, want)
        some = order_[k]
        share = np.clip((want - (run[k] - length[some])) / length[some], 0, 1)[:, None]
        backward = ((ends[some, 1] - ends[some, 0]) @ axes[0] < 0)[:, None]
        mid = np.where(backward, ends[some, 1], ends[some, 0])
        mid = mid + share * (np.where(backward, ends[some, 0], ends[some, 1]) - mid)
        normals = m.face_normals[m.face_adjacency[pick[some]]]
        alone, bent = np.ones(len(some), bool), np.zeros(len(some))
        across_all = []
        for side in (0, 1):
            face = m.face_adjacency[pick[some], side]
            centre = m.triangles_center[face]
            into = centre - mid
            into -= np.einsum('ij,ij->i', into, way[some])[:, None] * way[some]
            into /= np.maximum(np.linalg.norm(into, axis=1), 1e-12)[:, None]
            got = []
            for d in (NEAR, FAR):
                up = normals.sum(1) / np.maximum(np.linalg.norm(normals.sum(1), axis=1), 1e-12)[:, None]
                gap, normal = _down(man, mid + d * into, up, d)
                got.append(normal)
                alone &= gap < 0.35 * d          # the surface is still there: not over an edge of the part
            change = _angle(*got)
            alone &= change < turn[pick[some]] / 2
            bent += change / 2
            across_all.append(got[0])
        alone &= _angle(*across_all) > 0.6 * _angle(normals[:, 0], normals[:, 1])    # the turn is there at 0.2 mm too
        if alone.mean() < 0.7:
            continue
        out.append({'deg': round(float(np.median(turn[pick[rows]])), 1), 'mm': round(float(np.ptp(along)), 1),
                    'curved': bool(np.median(bent[alone]) > 0.5), 'at': np.round(points.mean(0), 1).tolist()})
    return sorted(out, key=lambda c: -c['mm'])


# ---- the planted cases -------------------------------------------------------------------------------------------

def _slab(xs, zs):
    import manifold3d as m3d
    poly = [(float(xs[0]), -4.0), (float(xs[-1]), -4.0)] + [(float(x), float(z)) for x, z in zip(xs, zs)][::-1]
    got = m3d.CrossSection([poly]).extrude(8.0).to_mesh()
    m = trimesh.Trimesh(np.asarray(got.vert_properties)[:, :3], np.asarray(got.tri_verts))
    return trimesh.Trimesh(*trimesh.remesh.subdivide_to_size(m.vertices, m.faces, 0.3, max_iter=20))


def plants():
    xs = np.linspace(-4, 4, 107)
    round_ = np.sqrt(144 - xs ** 2) - 12
    fold = lambda deg: -np.abs(xs) * np.tan(np.radians(deg) / 2)
    top = lambda m: [c for c in creases(m) if abs(c['at'][0]) < 0.3 and c['at'][1] > -1]
    assert not top(_slab(xs, round_)), 'one curve read as creased'
    for deg in (8, 12, 18):
        got = top(_slab(xs, round_ + fold(deg)))
        assert len(got) == 1 and abs(got[0]['deg'] - deg) < 1.5 and got[0]['curved'] and got[0]['mm'] > 7, (deg, got)
    got = top(_slab(xs, fold(12)))
    assert len(got) == 1 and not got[0]['curved'], got
    coarse = np.linspace(-4, 4, 9)                               # a round of 1 mm facets, 4.8 degrees and up apart
    got = creases(_slab(coarse, np.sqrt(36 - coarse ** 2) - 6))
    on_top = [c for c in got if c['at'][1] > -1]                   # each is a straight crease a judge would see, flat beside
    assert len(on_top) == 7 and not any(c['curved'] for c in on_top), on_top
    print('creases: plants OK')


if __name__ == '__main__':
    if len(sys.argv) == 1:
        plants()
    for path in sys.argv[1:]:
        got = creases(trimesh.load(path))
        curved = [c for c in got if c['curved']]
        print(path.rsplit('/', 1)[-1], 'creases', len(got), 'on curved faces', len(curved), 'longest', curved[:3], flush=True)
