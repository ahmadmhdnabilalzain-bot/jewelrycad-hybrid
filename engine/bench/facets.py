"""Why does the sign-off say `turn p95 .. deg > 5`? Which facets, how deep are their steps, and where are they?

    from bench import facets
    print(facets.report(metal))                       # or: python engine/bench/facets.py piece.stl

The check (detail_metrics, `turn_surface_deg`) reads the angle between neighbouring facets that are wider than the printer's
0.1 mm and lie on no designed edge. `report` splits that reading: `share_over` of those pairs turn more than the bar;
`share_deep` of them also stand more than detail_metrics.CAD_CHORD_MM off the curve they replace. Only the second kind can
be seen. `places` lists the 2 mm cells that hold the most of them, so that the cause can be looked at:

  - along the edges of cells, grooves or letters: cut them as exact solids on the finished mesh, not in the clay grid;
  - all over the skin, share_deep small: thinned too hard; deliver at clay.SIMPLIFY_MM, or `even_skin.even` before the seats;
  - slivers in lines along the rounds, after a `simplify`: use `thin` on the grid's skin instead;
  - all over the skin, share_deep large: the skin itself is rough; iron or smooth the clay, more faces will not help.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.signal import savgol_filter
from scipy.sparse import coo_matrix, diags
from scipy.spatial import cKDTree

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detail_metrics as D  # noqa: E402

CELL_MM = 2.0
TOOTH_DEG = 60             # edges turned further than this: saw teeth where no sharp edge was meant
MEND_DEG = 35              # `mend` settles to here: on a render, zigzags between the two still show as dark triangles
# Our judgement, not a standard: the sculptor's head at .08 mm, mended, keeps none. The designer's own files cannot set it, their
# creases are meant: 40 000 to 74 000 such edges each.
TEETH_PER_CM2 = .5
SLIVER_DEG = 7.0           # `thin`: two faces of a grid's smooth skin lean less than this from each other (6.8 on a plain band)
THIN_MM = .0004            # `thin`: how far the skin may move, as the pieces have it


_owed = set()                  # sculpting done in this run whose hand-over has not: `locks.lay` owes it, `locks.finish` pays


def unfinished() -> list[str]:
    """For the sign-off: a head laid with locks that never went through `locks.finish` is refused."""
    return ['sculpted skin not handed over: pass it through locks.finish(form) before the CAD cuts'] if _owed else []


def _sharp(mesh: trimesh.Trimesh, over: float, wanted) -> np.ndarray:
    """The edges turned more than `over` degrees, less those within a `wanted` crease: [(place, radius mm)]."""
    sharp = mesh.face_adjacency_angles > math.radians(over)
    mid = mesh.vertices[mesh.face_adjacency_edges].mean(1)
    for place, radius in wanted:
        sharp &= np.linalg.norm(mid - place, axis=1) > radius
    return sharp


def teeth(mesh: trimesh.Trimesh, over: float = TOOTH_DEG, places: int = 5, wanted=()) -> dict:
    """Count the saw teeth: {'count': edges turned more than `over` degrees, 'places': [(at, n)]}, the 2 mm cells that
    hold the most. wanted: [(place, radius mm)] round creases that are meant, not counted."""
    sharp = _sharp(mesh, over, wanted)
    at = mesh.vertices[mesh.face_adjacency_edges[sharp]].mean(1)
    cells, inverse, n = np.unique(np.floor(at / CELL_MM).astype(int), axis=0, return_inverse=True, return_counts=True)
    found = [(np.median(at[inverse.reshape(-1) == c], 0).round(2).tolist(), int(n[c])) for c in np.argsort(-n)[:places]]
    return {'count': int(sharp.sum()), 'places': found}


def mend(mesh: trimesh.Trimesh, reach: float, wanted=(), rounds: int = 60) -> trimesh.Trimesh:
    """Settles the points on the saw teeth on to the line of their valley: each moves half way to the middle of its
    neighbours until no edge is turned more than MEND_DEG, but never further than `reach` mm from where it was, so that a
    real edge stays an edge (and is refused unless wanted). No other point moves, and the faces stay as they are."""
    out = mesh.copy()
    e, n = mesh.edges_unique, len(mesh.vertices)
    near = coo_matrix((np.ones(2 * len(e)), (e.ravel('F'), e[:, ::-1].ravel('F'))), (n, n)).tocsr()
    count = np.asarray(near.sum(1)).ravel()
    for _ in range(rounds):
        sharp = _sharp(out, MEND_DEG, wanted)
        if not sharp.any():
            break
        on = np.unique(out.faces[out.face_adjacency[sharp]])
        v = np.array(out.vertices)
        v[on] += .5 * (near[on] @ v / count[on, None] - v[on])
        moved = v[on] - mesh.vertices[on]
        far = np.linalg.norm(moved, axis=1, keepdims=True)
        v[on] = mesh.vertices[on] + moved * np.minimum(1, reach / np.maximum(far, 1e-12))
        out.vertices = v
    return out


PLANE_DEG, FIRM_DEG = 3.0, 20.0         # the skin round a point: leaning less than this from its own mean, a plane; more, firm


def planes(mesh: trimesh.Trimesh, over_mm: float = .5, n: int = 20000) -> dict:
    """How faceted the skin is: the share of it that is `plane` and the share that turns `firm`ly (edges, small forms),
    read within `over_mm` round n points spread evenly over it. A swell has neither."""
    pts, face = trimesh.sample.sample_surface(mesh, n, seed=0)
    normal = mesh.face_normals[face]
    near = cKDTree(pts).query_ball_point(pts, over_mm)
    lean = np.empty(n)
    for i, k in enumerate(near):
        mean = normal[k].sum(0)
        lean[i] = np.degrees(np.arccos(np.clip(normal[k] @ (mean / max(np.linalg.norm(mean), 1e-9)), -1, 1))).mean()
    return {'plane': round(float((lean < PLANE_DEG).mean()), 3), 'firm': round(float((lean > FIRM_DEG).mean()), 3)}


def even(mesh: trimesh.Trimesh, form, hold=False, rounds: int = 5) -> trimesh.Trimesh:
    """Each point slid along the form's surface to the middle of its neighbours, and at most one step of the form's grid.
    Marching cubes lays its triangles along the grid, their lean alternating; polished gold shows that as a zigzag,
    though the surface is within a micron of the form. The form does not move: the points stay on it. `hold`: per point, leave it (one `mend` moved off the form)."""
    e, n = mesh.edges_unique, len(mesh.vertices)
    near = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    near = diags(1 / np.maximum(np.asarray(near.sum(1)).ravel(), 1)) @ near
    was, v = mesh.vertices.view(np.ndarray), mesh.vertices.view(np.ndarray).copy()
    free = ~(np.zeros(n, bool) | hold)                                      # a point on a crisp edge holds its line
    free[mesh.face_adjacency_edges[mesh.face_adjacency_angles > np.radians(MEND_DEG)]] = False
    for _ in range(rounds):
        normal = form.normal(v)
        slide = near @ v - v
        v = v + slide - normal * (slide * normal).sum(1)[:, None]
        v = v - form.distance(v)[:, None] * form.normal(v)
        moved = v - was
        v = was + moved * (free * np.minimum(1, form.step / np.maximum(np.linalg.norm(moved, axis=1), 1e-12)))[:, None]
    crisp = mesh.face_adjacency_angles > np.radians(MEND_DEG)
    beside, normals = mesh.face_adjacency, np.zeros((len(mesh.faces), 3))
    while True:                                                             # where a slide folded the skin, undo it
        # no Trimesh a round: each holds itself in a cycle, and a head of some million faces filled 14 GB with them
        unit, there = trimesh.triangles.normals(v[mesh.faces])
        normals[:] = 0
        normals[there] = unit
        folded = (trimesh.geometry.vector_angle(normals[beside]) > np.radians(MEND_DEG)) & ~crisp
        back = mesh.faces[beside[folded]].ravel()
        if np.array_equal(v[back], was[back]):
            return trimesh.Trimesh(v, mesh.faces, process=False)
        v[back] = was[back]


def _turned(v: np.ndarray, faces: np.ndarray, gap_mm: float, rounds: int = 30) -> np.ndarray:
    """The same skin over the same points: where two faces lean over SLIVER_DEG from each other, the edge they share is laid
    across the other way, if that makes the sharpest of the five edges there softer and moves the metal at most `gap_mm`."""
    f, n = np.array(faces, np.int64), len(v)
    unit = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-15)
    angle = lambda a, b: np.arccos(np.clip((a * b).sum(-1), -1, 1))
    following, before = (lambda k: k - k % 3 + (k + 1) % 3), (lambda k: k - k % 3 + (k + 2) % 3)
    for _ in range(rounds):
        half, face, across = f[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), np.repeat(np.arange(len(f)), 3), f[:, [2, 0, 1]].ravel()
        key = half[:, 0] * n + half[:, 1]
        order = np.argsort(key)
        twin = order[np.searchsorted(key[order], half[:, 1] * n + half[:, 0])]
        normal = unit(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]))
        lean = angle(normal[face], normal[face[twin]])
        one = np.flatnonzero((lean > np.radians(SLIVER_DEG)) & (half[:, 0] < half[:, 1]))
        two = twin[one]
        a, b, c, d = half[one, 0], half[one, 1], across[one], across[two]
        by_b, by_a = np.cross(v[d] - v[c], v[b] - v[c]), np.cross(v[c] - v[d], v[a] - v[d])      # faces (c, d, b) and (d, c, a)
        sides = [twin[k] for k in (following(one), before(two), before(one), following(two))]    # b-c, d-b, c-a, a-d
        beyond = [normal[face[k]] for k in sides]
        old = np.max([lean[one], *(lean[k] for k in sides)], 0)
        now = np.max([angle(unit(by_b), unit(by_a)), *(angle(unit(by_b if i < 2 else by_a), beyond[i]) for i in range(4))], 0)
        gap = np.abs(((v[c] - v[a]) * unit(np.cross(v[b] - v[a], v[d] - v[c]))).sum(-1))
        there = np.isin(c * n + d, key) | np.isin(d * n + c, key)
        good = (now < old - 1e-3) & (gap <= gap_mm) & ~there & (c != d)
        good &= np.minimum(np.linalg.norm(by_b, axis=1), np.linalg.norm(by_a, axis=1)) > 1e-12
        touched, laid = np.zeros(len(f), bool), set()
        for i in np.flatnonzero(good)[np.argsort((now - old)[good])]:                            # the worst first, none beside another
            ring = [face[one[i]], face[two[i]], *(face[k[i]] for k in sides)]
            pair = (min(c[i], d[i]), max(c[i], d[i]))
            if touched[ring].any() or pair in laid:
                continue
            touched[ring] = True
            laid.add(pair)
            f[ring[0]], f[ring[1]] = (c[i], d[i], b[i]), (d[i], c[i], a[i])
        if not laid:
            break
    return f


def thin(skin: trimesh.Trimesh, mm: float = THIN_MM):
    """A grid's skin with the faces it does not need taken out, as a manifold3d solid for the exact cuts that follow.
    Use it in place of `seats.trimesh_to_manifold(skin).simplify(mm)`: that takes points out where a flat runs into a round
    and leaves slivers there, leaning up to 180 degrees on a plain band, which `nicks` refuses and a polish shows."""
    import seats
    few = seats.manifold_to_trimesh(seats.trimesh_to_manifold(skin).simplify(mm))
    v = np.array(few.vertices)
    return seats.trimesh_to_manifold(trimesh.Trimesh(v, _turned(v, few.faces, 2 * mm), process=False))


def refuse_teeth(mesh: trimesh.Trimesh, wanted=()) -> None:
    """For a sculpted skin before any CAD cut: more than TEETH_PER_CM2 is refused, with the places."""
    said = teeth(mesh, wanted=wanted)
    allowed = TEETH_PER_CM2 * mesh.area / 100
    if said['count'] > allowed:
        raise ValueError(f"{said['count']} saw teeth (edges over {TOOTH_DEG} degrees), {allowed:.0f} allowed on this skin; "
                         f"the most at {said['places']}. Evened by `locks.on(even=1.0)`? A meant crease goes in `wanted`")


def wobble(mesh: trimesh.Trimesh, line, reach: float, over_mm: float = 1.0, step: float = .1) -> np.ndarray:
    """How an edge wanders along itself. line: points roughly along a valley (mm), followed every `step` mm; at each place
    the skin is cut across and its sharpest inward kink within `reach` mm taken. Returns how far each lies, in mm, from the
    edge's own smooth curve over `over_mm`: the small steps a polish shows, which no angle between two faces tells."""
    line = np.asarray(line, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    at = np.arange(0, s[-1], step)
    pts = np.stack([np.interp(at, s, line[:, k]) for k in range(3)], 1)
    tangents = np.gradient(pts, axis=0)
    tree, spots = cKDTree(mesh.triangles_center), []
    normals, areas = mesh.face_normals, mesh.area_faces
    for p, t in zip(pts, tangents / np.linalg.norm(tangents, axis=1, keepdims=True)):
        near = np.array(tree.query_ball_point(p, reach + 1.0), int)
        close = near[np.linalg.norm(mesh.triangles_center[near] - p, axis=1) < reach + .15] if len(near) else near
        if not len(close):
            spots.append(np.full(3, np.nan))
            continue
        up = (normals[close] * areas[close, None]).sum(0)                 # the way out of the skin at the edge
        up -= t * (up @ t)
        up /= np.linalg.norm(up)
        faces = mesh.faces[near[normals[near] @ up > -.1]]                # not the far side of a thin part
        side = np.cross(t, up)
        used, faces = np.unique(faces, return_inverse=True)
        here = trimesh.Trimesh(mesh.vertices[used], faces.reshape(-1, 3), process=False)
        cut = trimesh.intersections.mesh_plane(here, t, p).reshape(-1, 3)
        u, h = (cut - p) @ side, (cut - p) @ up
        fine = np.arange(-reach - .1, reach + .1, .01)
        use = (np.abs(u) < reach + .2) & (np.abs(h) < 1.5)
        if use.sum() < 8:
            continue
        order = np.argsort(u[use])
        profile = np.interp(fine, u[use][order], h[use][order])
        arm = 8                                                          # the kink: slope 0.08 mm after less slope before
        kink = np.arctan((profile[2 * arm:] - profile[arm:-arm]) / .08) - np.arctan((profile[arm:-arm] - profile[:-2 * arm]) / .08)
        kink[np.abs(fine[arm:-arm]) > reach] = 0
        best = int(kink.argmax())
        if kink[best] > math.radians(20):
            near_it = slice(max(best - 3, 0), best + 4)                  # the middle of the kink, finer than the sampling
            w = np.clip(kink[near_it], 0, None)
            spots.append(p + side * float(fine[arm:-arm][near_it] @ w / w.sum()))
        else:
            spots.append(np.full(3, np.nan))
    spots = np.array(spots).reshape(-1, 3)
    out, k = [], over_mm / step / 2
    found = np.isfinite(spots[:, 0])
    at_ = np.flatnonzero(found)
    leaps = np.linalg.norm(np.diff(spots[at_], axis=0), axis=1) > 2 * step       # another edge beside it, not a wobble
    for run in np.split(at_, np.flatnonzero((np.diff(at_) > 1) | leaps) + 1):
        if len(run) < over_mm / step:
            continue
        q = spots[run]
        smooth = savgol_filter(q, 2 * int(k) + 1, 2, axis=0)
        off = q - smooth
        along = np.gradient(smooth, axis=0)
        along /= np.linalg.norm(along, axis=1, keepdims=True)
        off -= along * (off * along).sum(1, keepdims=True)
        out.extend(np.linalg.norm(off, axis=1))
    if not out:
        raise ValueError(f'no edge {over_mm} mm long within {reach} mm of this line')
    return np.array(out)


def _graded(mesh: trimesh.Trimesh):
    """The pairs the check reads: (turn deg, extent mm, step um, midpoints)."""
    turn = mesh.face_adjacency_angles
    ends = mesh.vertices[mesh.face_adjacency_edges]
    length = np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1)
    extent = 2 * mesh.area_faces[mesh.face_adjacency].max(1) / np.maximum(length, 1e-12)
    on_line, _ = D.feature_band(mesh, turn)
    use = (turn > math.radians(D.FLAT_DEG)) & (turn < math.radians(D.CREASE_DEG)) & (length > 0) & ~on_line
    use &= extent > D.PRINTER['detail_edge_mm']
    return np.degrees(turn[use]), extent[use], turn[use] * extent[use] / 8 * 1000, ends[use].mean(1)


def report(mesh: trimesh.Trimesh, places: int = 5) -> dict:
    said = D.measure(mesh)
    turn, extent, step, at = _graded(mesh)
    out = {'faces': len(mesh.faces), 'turn_p95_deg': said['turn_surface_deg'], 'bar_deg': D.PRINTER['turn_deg'],
           'chord_p95_um': said['chord_um']['p95'], 'pairs': len(turn), 'share_over': 0.0, 'share_deep': 0.0, 'places': []}
    over = turn > D.PRINTER['turn_deg']
    if not over.any():
        return out
    deep = over & (step > D.CAD_CHORD_MM * 1000)
    out |= {'share_over': round(float(over.mean()), 4), 'share_deep': round(float(deep.mean()), 4),
            'over': {'extent_mm': round(float(np.median(extent[over])), 3), 'step_um': round(float(np.median(step[over])), 1)}}
    cells, inverse, count = np.unique(np.floor(at[over] / CELL_MM).astype(int), axis=0, return_inverse=True, return_counts=True)
    for c in np.argsort(-count)[:places]:
        here = np.flatnonzero(over)[inverse.reshape(-1) == c]
        out['places'].append({'at': np.median(at[here], 0).round(2).tolist(), 'pairs': int(count[c]),
                              'turn_deg': round(float(np.median(turn[here])), 1), 'step_um': round(float(np.median(step[here])), 1)})
    return out


if __name__ == '__main__':
    print(report(trimesh.load(sys.argv[1])))
