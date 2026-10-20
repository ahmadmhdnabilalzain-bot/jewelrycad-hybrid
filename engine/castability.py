"""Castability analysis in software: the check that replaces a physical test cast (PLAN.md Phase 6).

usage: uv run python engine/castability.py <file.stl|.glb|.obj> [...] [--out DIR] [--scale K]
writes DIR/<stem>.json (report) and DIR/<stem>_heat.png (thickness heatmap)

Pipeline
1. Repair-lite: read triangles, cm→mm, split shells, drop debris, make every closed shell a manifold3d solid,
   union overlapping shells, keep inner (inverted, enclosed) shells as sealed cavities.
2. Surface samples + medial balls (shrinking-ball method, Ma et al. 2012) on the union surface.
   Local thickness at a surface point = diameter of the largest inscribed ball that contains it
   (Hildebrand & Rüegsegger "local thickness", as in BoneJ), so rounded prong tips and edge fillets read the
   thickness of the feature they belong to, not ~0.
3. Checks, each pass/warn/fail with numbers and offending locations:
   thickness (per region class), metal flow (transitions, isolated masses, feed paths, sprue points),
   print (min feature, sealed resin, islands, open skins), clearances (fusing gaps), weight.

Thresholds are the designer minimums from analysis/CONVENTIONS.md; see THRESHOLDS for each source.
Calibration on the production-proven designer files: analysis/CASTABILITY_CALIBRATION.md.
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

DENSITY = {'gold_24k': 19.32, 'gold_22k_yellow': 17.8, 'gold_18k_yellow': 15.5, 'gold_18k_white': 14.7,
           'gold_14k_yellow': 13.1, 'gold_10k_yellow': 11.5, 'silver_925': 10.36, 'platinum_950': 20.7,
           'palladium_950': 12.0, 'brass': 8.5}  # g/cm3 (CONVENTIONS uses 18k Y 15.5, 925 10.36)

# Each value cites where it comes from. "warn" = below the engine floor but inside what designers ship and cast;
# "fail" = below anything seen in a production-proven file.
THRESHOLDS = {
    # CONVENTIONS §4: engine floor filigree ≥ 0.25; designers ship 0.22-0.30, EE strands down to 0.18
    'wire': {'warn': 0.25, 'fail': 0.18},
    # CONVENTIONS §4: hollow-link walls 0.25-0.4, collet lip 0.25, pierced filigree sheet (122) 0.27 → the
    # filigree floors. The pavé plate gauge 0.40 is a setting requirement, reported under seats (PAVE_PLATE)
    'plate': {'warn': 0.25, 'fail': 0.18},
    # CONVENTIONS §3: claws 0.55-1.08 (waist 0.51); figurative pavé beads Ø0.35-0.45
    'prong': {'warn': 0.50, 'fail': 0.33},
    # CONVENTIONS §2: thin fashion shank 1.00 at the bottom (0.9 under the head); classic 1.7-2.1
    'shank': {'warn': 1.00, 'fail': 0.80},
    # lumps and everything else: the absolute filigree floors
    'structural': {'warn': 0.25, 'fail': 0.18},
    # CONVENTIONS §3: the sheet under pavé melee is 0.40 (50/51); thinner sheets cannot hold seats
    'pave_plate': 0.40,
    # castable resin print: 50 µm layers/pixels (3alola .3mf: 0.05 layers) → < 3 px is not resolved
    'print_min_feature': {'warn': 0.20, 'fail': 0.15},
    # CONVENTIONS §5: interlocked rings cast in place need ≥ 0.3 clearance (12#10010P ships 0.038 → fuses).
    # 0.20-0.30 warns: within tessellation/print tolerance of the rule (GLBR-0013 links measure 0.290)
    'clearance': {'warn': 0.30, 'fail': 0.20},
    # loose bits that print as separate floating islands (CONVENTIONS §7.3 debris: < 0.3 mm3)
    'island_volume_mm3': 0.3,
}
MIN_PATCH_AREA = 0.25   # mm2: a thin spot must cover at least this connected area to count (≈ 0.5 × 0.5)
FEED_RATIO = 1.3        # a section may be fed through a neck down to 1/1.3 of its own thickness
LARGE_WEB_MM2 = 2.0     # a thin patch this large fails even if nothing depends on it
SHAPE_K = np.array([0.25, 0.5, 1 / 6])   # modulus/thickness for rod, plate, lump
CLASS_SHAPE = np.array([0, 1, 2, 0, 1])   # wire→rod, plate, structural→lump, prong→rod, shank→plate
MASS_MIN_MM3 = 0.5      # a starved mass smaller than this is a bead/tip, not a porosity risk
SEVERE_RATIO, SEVERE_MM3 = 3.0, 20.0   # a big lump on a far thinner neck: reported as severe (needs a feeder)
MAX_FEEDERS = 16        # hot-spot feeders one part may need (2 x the 7-8 of designer sprue tree 122)
MIN_SOLID_MM3 = 0.01
HOT_MIN = 0.5           # mm: only sections at least this thick count as masses needing their own feed
UNIT_CM_EXTENT = 8.0    # CONVENTIONS §1: max extent < 8 → may be cm; engine/units.py decides (issue #89)


# ---------------------------------------------------------------------------------------------------------------
# 1. loading and repair-lite

def read_triangles(path):
    """(n,3,3) float64 triangles from binary/ASCII STL, OBJ, GLB/GLTF, 3MF."""
    path = str(path)
    if path.lower().endswith('.stl'):
        sz = os.path.getsize(path)
        with open(path, 'rb') as f:
            f.seek(80)
            n = int(np.frombuffer(f.read(4), '<u4')[0])
        if 84 + 50 * n == sz:
            dt = np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
            return np.fromfile(path, dtype=dt, offset=84, count=n)['v'].astype(np.float64)
    import trimesh
    m = trimesh.load(path, force='mesh', process=False)
    return np.asarray(m.triangles, np.float64)


def _manifold(verts, faces):
    import manifold3d as mf
    mesh = mf.Mesh(vert_properties=np.asarray(verts, np.float32), tri_verts=np.asarray(faces, np.uint32))
    return mf.Manifold(mesh)


def _ok(M):
    import manifold3d as mf
    return M.status() == mf.Error.NoError and not M.is_empty()


def _to_trimesh(M):
    import trimesh
    m = M.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3].astype(np.float64),
                           np.asarray(m.tri_verts, np.int64), process=False)


def _closed(faces):
    """Every edge used an even number of times (2, or 4 at a touching edge). manifold3d segfaults on some open
    inputs, so it is only called on surfaces that pass this."""
    if len(faces) < 4:
        return False
    e = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1).astype(np.int64)
    _, cnt = np.unique(e[:, 0] * (int(faces.max()) + 1) + e[:, 1], return_counts=True)
    return bool(np.all(cnt % 2 == 0))


def _classify_closed(c, solids, inverted):
    if not _closed(np.asarray(c.faces)):
        return False
    M = _manifold(c.vertices, c.faces)
    if not _ok(M):
        return False
    (solids if M.volume() > 0 else inverted).append((M, c))
    return True


def _cap_holes(V, F, max_loop=4000):
    """Close every simple boundary loop with a fan around its centroid. Seams whose two sides do not share
    vertices become two overlapping closed shells, which the union merges."""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]).astype(np.int64)
    key = np.minimum(e[:, 0], e[:, 1]) * len(V) + np.maximum(e[:, 0], e[:, 1])
    _, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    b = e[cnt[inv] == 1]
    if not len(b):
        return V, F, 0
    nxt = {}
    for a_, b_ in b:
        if a_ in nxt:
            nxt[a_] = -1      # branching boundary: not a simple loop
        else:
            nxt[a_] = b_
    newV, newF, seen, n = [V], [F], set(), 0
    base = len(V)
    for start in list(nxt):
        if start in seen or nxt[start] == -1:
            continue
        loop, v = [], start
        while v not in seen and v in nxt and nxt[v] != -1 and len(loop) <= max_loop:
            seen.add(v)
            loop.append(v)
            v = nxt[v]
        if v != start or len(loop) < 3:
            continue
        c = V[loop].mean(0)
        idx = base
        base += 1
        newV.append(c[None])
        lp = np.array(loop)
        newF.append(np.stack([np.roll(lp, -1), lp, np.full(len(lp), idx)], 1))
        n += 1
    return np.concatenate(newV), np.concatenate(newF), n


def _weld(V, F, tol):
    """Merge vertices closer than tol; drop faces that collapse."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    pairs = cKDTree(V).query_pairs(tol, output_type='ndarray')
    if len(pairs):
        g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(V), len(V)))
        _, lab = connected_components(g, directed=False)
        _, first = np.unique(lab, return_index=True)
        V, F = V[first], lab[F]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
    used = np.unique(F)
    remap = np.full(len(V), -1)
    remap[used] = np.arange(len(used))
    return V[used], remap[F]


def prepare(tris, scale=None):
    """Repair-lite. Returns a dict with the union solid and everything the repair had to drop or flag."""
    import manifold3d as mf
    import trimesh
    t0 = time.time()
    tris = np.asarray(tris, np.float64)
    units = 'mm'
    if scale is None:   # unknown external file: mm or cm from extent + mean wall (engine/units.py)
        from units import detect
        scale, units = detect(tris)
        scale = None if scale == 1.0 else scale
    else:
        units = f'scaled ×{scale:g}'
    if scale:
        tris = tris * scale
    # degenerate faces are counted, not dropped: removing a sliver opens the surface; manifold3d collapses them
    area2 = np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1)
    n_degen = int((area2 <= 1e-12).sum())
    m = trimesh.Trimesh(tris.reshape(-1, 3), np.arange(len(tris) * 3).reshape(-1, 3), process=False)
    m.merge_vertices(digits_vertex=5)
    m.update_faces(m.unique_faces())
    m.remove_unreferenced_vertices()
    comps = m.split(only_watertight=False)
    solids, inverted, opened, debris = [], [], [], []
    for c in comps:
        if len(c.faces) < 4:
            debris.append({'faces': len(c.faces), 'centre': c.vertices.mean(0).round(3).tolist()})
        elif not _classify_closed(c, solids, inverted):
            opened.append(c)
    # stitch open seams (mirrored half-shanks, panther body+shank): weld the open shells together at growing tolerance
    open_shells, n_capped_holes = [], [0]
    if opened:
        V = np.concatenate([c.vertices for c in opened])
        offs = np.cumsum([0] + [len(c.vertices) for c in opened])[:-1]
        F = np.concatenate([c.faces + o for c, o in zip(opened, offs)])
        for tol in (1e-4, 1e-3, 5e-3):
            V, F = _weld(V, F, tol)
            rest = []
            for c in trimesh.Trimesh(V, F, process=False).split(only_watertight=False):
                if len(c.faces) < 4:
                    debris.append({'faces': len(c.faces), 'centre': c.vertices.mean(0).round(3).tolist()})
                elif not _classify_closed(c, solids, inverted):
                    rest.append(c)
            if not rest:
                break
            V = np.concatenate([c.vertices for c in rest])
            offs = np.cumsum([0] + [len(c.vertices) for c in rest])[:-1]
            F = np.concatenate([c.faces + o for c, o in zip(rest, offs)])
        else:
            capped = []
            for c in rest:
                V2, F2, n = _cap_holes(np.asarray(c.vertices), np.asarray(c.faces))
                if n:
                    import trimesh as _t
                    c2 = _t.Trimesh(V2, F2, process=False)
                    if _classify_closed(c2, solids, inverted):
                        n_capped_holes[0] += n
                        continue
                capped.append(c)
            for c in capped:
                # last resort: closed sub-shells inside a component with stray open parts
                sub_area = 0.0
                for sub in c.split(only_watertight=True):
                    if _classify_closed(sub, solids, inverted):
                        sub_area += float(sub.area)
                area = float(c.area) - sub_area
                if area > 1e-6:
                    e = np.sort(np.asarray(c.edges), axis=1).astype(np.int64)
                    _, cnt = np.unique(e[:, 0] * (len(c.vertices) + 1) + e[:, 1], return_counts=True)
                    open_shells.append({'faces': len(c.faces), 'area_mm2': round(area, 3),
                                        'boundary_edges': int((cnt == 1).sum()), 'nonmanifold_edges': int((cnt > 2).sum()),
                                        'extent_mm': round(float(np.ptp(c.vertices, 0).max()), 3),
                                        'centre': c.vertices.mean(0).round(3).tolist(), '_mesh': c})
    # tiny closed debris (CONVENTIONS §7.3) is kept: if it overlaps the body the union absorbs it; else it is an island
    if not solids:
        return {'ok': False, 'units': units, 'reason': 'no closed solid shell', 'open_shells': open_shells,
                'n_input_faces': len(tris), 'n_degenerate': n_degen, 'debris': debris}
    U = mf.Manifold.batch_boolean([s[0] for s in solids], mf.OpType.Add) if len(solids) > 1 else solids[0][0]
    summed = sum(s[0].volume() for s in solids)
    # a closed shell wholly inside another, not touching it: the union reads it as solid, but even-odd
    # slicers print it as a sealed cavity (an inner wall exported with outward normals)
    nested = []
    if 1 < len(solids) <= 400:
        boxes = [(np.asarray(M.bounding_box()[:3]), np.asarray(M.bounding_box()[3:])) for M, _ in solids]
        for i, (Mi, ci_) in enumerate(solids):
            for j, (Mj, _) in enumerate(solids):
                if i == j or np.any(boxes[i][0] <= boxes[j][0]) or np.any(boxes[i][1] >= boxes[j][1]):
                    continue
                if mf.Manifold.batch_boolean([Mi, Mj], mf.OpType.Intersect).volume() > 0.99 * Mi.volume() and any(
                        sh.volume < 0 for sh in _to_trimesh(Mj - Mi).split(only_watertight=False)):
                    nested.append({'volume_mm3': round(Mi.volume(), 4), 'centre': ci_.vertices.mean(0).round(3).tolist()})
                    break
    # inverted shells: enclosed by the solid → sealed cavity in the design; else a stray placeholder (03.stl disc)
    cavities_in, placeholders = [], []
    for M, c in inverted:
        flipped = _manifold(c.vertices, c.faces[:, ::-1])
        if not _ok(flipped):
            continue
        inside = mf.Manifold.batch_boolean([U, flipped], mf.OpType.Intersect).volume()
        ext = np.sort(np.ptp(c.vertices, 0))
        rec = {'volume_mm3': round(flipped.volume(), 4), 'centre': c.vertices.mean(0).round(3).tolist(),
               'extent_mm': ext.round(3).tolist()}
        if flipped.volume() < 1e-3:
            continue
        # stone placeholder (CONVENTIONS §7.7, 03.stl Ø1.9 disc): convex, flat like a stone, stone-sized
        convex = flipped.volume() >= 0.9 * float(c.convex_hull.volume)
        if convex and ext[0] <= 0.65 * ext[2] and 0.8 <= ext[2] <= 12:
            rec['why'] = 'stone placeholder (inverted, convex, flat): removed'
            placeholders.append(rec)
        elif inside > 0.9 * flipped.volume():
            U = U - flipped
            cavities_in.append(rec)
        else:
            placeholders.append(rec)
    return {'ok': True, 'solid': U, 'units': units, 'scale': scale or 1.0,
            'n_input_faces': len(tris), 'n_degenerate': n_degen, 'n_shells': len(comps),
            'n_solid_shells': len(solids), 'summed_shell_volume_mm3': summed,
            'debris': debris, 'open_shells': open_shells, 'n_capped_holes': n_capped_holes[0], 'inverted_placeholders': placeholders,
            'inverted_enclosed': cavities_in, 'nested_shells': nested, 'prepare_s': round(time.time() - t0, 1)}


# ---------------------------------------------------------------------------------------------------------------
# 2. surface samples, medial balls, local thickness

def _sample_mesh(m, face_spacing, rng):
    fa = m.area_faces
    w = fa / face_spacing ** 2
    n = max(int(round(w.sum())), 20)
    f = rng.choice(len(fa), size=n, p=w / w.sum())
    u, v = rng.random((2, n))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    t = m.triangles[f]
    pts = t[:, 0] + u[:, None] * (t[:, 1] - t[:, 0]) + v[:, None] * (t[:, 2] - t[:, 0])
    return pts, m.face_normals[f], face_spacing[f]


def thickness_field(bodies, fine=0.035, coarse=0.10, max_points=3_000_000, r_cap=3.0, seed=0):
    """Two-pass adaptive sampling: a coarse pass finds where the piece is thin, the fine pass samples at
    spacing ≈ thickness / 7 (0.035-0.12 mm) so a 0.2 mm wire gets ~18 samples round its circumference.
    Returns dict with points P, normals N, body label L, area per sample A, thickness T, medial radius R/centre C."""
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(seed)
    meshes = [_to_trimesh(b) for b in bodies]
    area = sum(float(m.area) for m in meshes)
    coarse = max(coarse, math.sqrt(area / (max_points / 3)))
    Pc, Nc = [], []
    for m in meshes:
        p, n, _ = _sample_mesh(m, np.full(len(m.faces), coarse), rng)
        Pc.append(p)
        Nc.append(n)
    Pc, Nc = np.concatenate(Pc), np.concatenate(Nc)
    tc = cKDTree(Pc)
    Rc, Cc = shrinking_ball(Pc, Nc, tc, r_cap)
    Tc = local_thickness(Pc, Cc, Rc, np.full(len(Pc), coarse), tc)
    P, N, L, S, M = [], [], [], [], []
    budget = []
    for m in meshes:
        _, j = tc.query(m.triangles_center, workers=-1)
        budget.append(np.clip(Tc[j] / 7, fine, max(0.12, coarse)))
    tot = sum(float((m.area_faces / sp ** 2).sum()) for m, sp in zip(meshes, budget))
    k = math.sqrt(max(1.0, tot / max_points))
    for i, (m, sp) in enumerate(zip(meshes, budget)):
        p, n, si = _sample_mesh(m, sp * k, rng)
        P.append(p)
        N.append(n)
        S.append(si)
        L.append(np.full(len(p), i, np.int32))
    P, N, S, L = np.concatenate(P), np.concatenate(N), np.concatenate(S), np.concatenate(L)
    tree = cKDTree(P)
    R, C = shrinking_ball(P, N, tree, r_cap)
    T, owner = local_thickness(P, C, R, S, tree, return_owner=True)
    A = S ** 2 * (area / float((S ** 2).sum()))   # area represented by each sample
    return {'P': P, 'N': N, 'L': L, 'S': S, 'A': A, 'T': T, 'R': R, 'C': C, 'owner': owner, 'tree': tree, 'meshes': meshes,
            'area': area}


def shrinking_ball(P, N, tree, r0, max_iter=40, k=8):
    """Largest empty ball tangent at each sample (centre = p - r n), Ma et al. 2012, taking the tightest of the
    k nearest samples to the current centre each step. Returns radii and centres."""
    n = len(P)
    r = np.full(n, float(r0))
    active = np.arange(n)
    for _ in range(max_iter):
        if not len(active):
            break
        p, nn = P[active], N[active]
        c = p - nn * r[active, None]
        d, j = tree.query(c, k=k, workers=-1)
        j = np.minimum(j, n - 1)
        q = P[j]                                   # (m,k,3)
        pq = p[:, None, :] - q
        den = 2 * np.einsum('mj,mkj->mk', nn, pq)
        num = np.einsum('mkj,mkj->mk', pq, pq)
        inside = (d < r[active, None] * (1 - 1e-9)) & (j != active[:, None]) & (den > 1e-15)
        rn = np.where(inside, num / np.where(den > 1e-15, den, 1.0), np.inf).min(1)
        upd = rn < r[active]
        r[active[upd]] = rn[upd]
        active = active[upd]
    return r, P - N * r[:, None]


def local_thickness(P, C, R, spacing, tree=None, return_owner=False):
    """Section thickness at each sample = 2 × the largest medial ball whose surface passes within
    δ = min(0.5 r, 0.25) of the sample. δ lets edge rounds and square corners read the thickness of the section
    they belong to; capping it at 0.25 keeps a thin neck next to a thick mass thin."""
    from scipy.spatial import cKDTree
    tree = tree or cKDTree(P)
    T = 2 * R.copy()
    owner = np.arange(len(R))
    # thin out balls: keep the biggest ball per cell of size 0.3 r, per radius band
    order = np.argsort(-R)
    band = np.floor(np.log(np.maximum(R[order], 1e-4)) / np.log(1.25)).astype(np.int64)
    spacing = np.broadcast_to(np.asarray(spacing, float), R.shape)
    cell = np.maximum(0.3 * R[order], spacing[order])
    key = np.floor(C[order] / cell[:, None]).astype(np.int64)
    k = np.column_stack([band, key])
    _, first = np.unique(k, axis=0, return_index=True)
    sel = order[np.sort(first)]
    sel = sel[R[sel] > 0.6 * spacing[sel]]
    rad = R[sel] + np.minimum(0.5 * R[sel], 0.25)
    for a in range(0, len(sel), 20000):
        idx = tree.query_ball_point(C[sel[a:a + 20000]], rad[a:a + 20000], workers=-1)
        lens = np.fromiter((len(j) for j in idx), int, len(idx))
        if not lens.sum():
            continue
        js = np.fromiter((x for j in idx for x in j), np.int64, int(lens.sum()))
        bi = np.repeat(sel[a:a + 20000], lens)
        np.maximum.at(T, js, 2 * R[bi])
        win = 2 * R[bi] >= T[js]
        owner[js[win]] = bi[win]
    if return_owner:
        return T, owner
    return T


def medial_class(P, C, R, T, owner=None, n_sub=40_000, seed=1):
    """Per-sample shape class from the local medial structure (the set of medial-ball centres near the
    sample's own centre, window clip(1.2 T, 0.75, 2.0) mm, PCA extents e = sqrt(12 λ)):
    0 wire/rod  = the medial set is a curve or a narrow strip (round wire, filigree ribbon, rod)
    1 plate     = the medial set is a sheet ≥ max(0.9, 1.5 T) wide (pavé plate, hollow wall, band)
    2 lump      = the medial set is nearly a point, e1 < max(0.5, T) (bead, head, knot)"""
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(seed)
    n = len(P)
    out = np.zeros(n, np.int8)
    kf = np.full(n, 0.25)
    good = np.flatnonzero(2 * R >= 0.85 * T)
    if len(good) < 8:
        return out, kf
    _, first = np.unique(np.floor(C[good] / 0.08).astype(np.int64), axis=0, return_index=True)
    cen = C[good[first]]
    ct = cKDTree(cen)
    sub = rng.choice(n, size=min(n, n_sub), replace=False)
    win = np.clip(1.2 * T[sub], 0.75, 2.0)
    qc = C[owner[sub]] if owner is not None else C[sub]   # centre of the ball that sets the sample's thickness
    cls_sub = np.zeros(len(sub), np.int8)
    k_sub = np.full(len(sub), 0.25)
    for a in range(0, len(sub), 4000):
        nb = ct.query_ball_point(qc[a:a + 4000], win[a:a + 4000], workers=-1)
        for i, js in enumerate(nb):
            t = T[sub[a + i]]
            if len(js) < 3:
                cls_sub[a + i] = 2
                k_sub[a + i] = 1 / 6
                continue
            if len(js) > 600:
                js = rng.choice(js, 600, replace=False)
            X = cen[js]
            X = X - X.mean(0)
            w = np.linalg.eigvalsh(X.T @ X / len(js))[::-1]
            e1, e2 = math.sqrt(12 * max(w[0], 0)), math.sqrt(12 * max(w[1], 0))
            # section modulus factor of a t × w bar, w = medial width + t: wire t/4 ... wide sheet t/2
            w_ = e2 + t
            k_sub[a + i] = w_ / (2 * (t + w_))
            if e1 < max(0.5, t):
                cls_sub[a + i] = 2
                k_sub[a + i] = 1 / 6
            elif e2 >= max(0.9, 1.5 * t):
                cls_sub[a + i] = 1
    _, j = cKDTree(P[sub]).query(P, workers=-1)
    return cls_sub[j], k_sub[j]


# ---------------------------------------------------------------------------------------------------------------
# 3. graph helpers

def sample_graph(F, k=10):
    """Symmetric kNN graph over samples: same body, short edges, not across a thin gap (normals not opposed)."""
    from scipy.sparse import coo_matrix
    P, N, L, S = F['P'], F['N'], F['L'], F['S']
    d, j = F['tree'].query(P, k=k + 1, workers=-1)
    i = np.repeat(np.arange(len(P)), k)
    j, d = j[:, 1:].ravel(), d[:, 1:].ravel()
    ok = (j < len(P))
    i, j, d = i[ok], j[ok], d[ok]
    ok = (L[i] == L[j]) & (d <= 3 * np.maximum(S[i], S[j])) & (np.einsum('ij,ij->i', N[i], N[j]) > -0.3)
    i, j, d = i[ok], j[ok], d[ok]
    g = coo_matrix((d, (i, j)), shape=(len(P), len(P))).tocsr()
    return g.maximum(g.T)


def _components(g, mask):
    """Connected components of the subgraph induced by mask. Returns label array (-1 outside mask)."""
    from scipy.sparse.csgraph import connected_components
    idx = np.flatnonzero(mask)
    lab = np.full(g.shape[0], -1)
    if not len(idx):
        return lab, 0
    n, sub = connected_components(g[idx][:, idx], directed=False)
    lab[idx] = sub
    return lab, n


def _loc(F, sel, extra=None):
    p = F['P'][sel]
    d = {'centre': np.round(p.mean(0), 2).tolist(), 'bbox_min': np.round(p.min(0), 2).tolist(),
         'bbox_max': np.round(p.max(0), 2).tolist(), 'area_mm2': round(float(F['A'][sel].sum()), 3)}
    if extra:
        d.update(extra)
    return d


def _verdict(*vs):
    order = {'pass': 0, 'warn': 1, 'fail': 2}
    return max(vs, key=lambda v: order[v]) if vs else 'pass'


# ---------------------------------------------------------------------------------------------------------------
# 4. ring frame (finger hole) for shank classification

def ring_frame(P, res=0.1):
    """Find a finger hole: an enclosed empty region of the axial projection with inscribed radius 6-13 mm.
    Returns (axis, centre2d, r_in) or None."""
    from scipy import ndimage
    best = None
    for ax in range(3):
        o = [i for i in range(3) if i != ax]
        q = P[:, o]
        lo = q.min(0) - 1
        shape = tuple((np.ptp(q, 0) + 2) / res + 1)
        shape = (int(shape[1]), int(shape[0]))
        if shape[0] * shape[1] > 4e7 or min(shape) < 10:
            continue
        img = np.zeros(shape, bool)
        ij = ((q - lo) / res).astype(int)
        img[ij[:, 1], ij[:, 0]] = True
        img = ndimage.binary_closing(img, iterations=3)
        free = ~img
        lab, n = ndimage.label(free)
        border = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
        edt = ndimage.distance_transform_edt(free) * res
        for kk in range(1, n + 1):
            if kk in border:
                continue
            m = lab == kk
            r = edt[m].max()
            if 6 <= r <= 13 and (best is None or r > best[2]):
                iy, ix = np.unravel_index(np.argmax(np.where(m, edt, 0)), m.shape)
                best = (ax, lo + np.array([ix, iy]) * res, float(r))
    return best


# ---------------------------------------------------------------------------------------------------------------
# 5. checks

CLASS_NAMES = ['wire', 'plate', 'structural', 'prong', 'shank']   # 'structural' = lump / thick section


def classify_regions(F, g, ring):
    """Region class per sample: filigree wire / plate / structural from the medial structure; prongs = short,
    one-ended wire features; shank = the bottom sector of a ring band."""
    cls, F['K'] = medial_class(F['P'], F['C'], F['R'], F['T'], F.get('owner'))
    cls = cls.astype(np.int8)
    T, P = F['T'], F['P']
    # prongs: wire components 0.3-1.2 thick, ≤ 2.5 mm long, attached to the rest at one end only
    cand = ((cls == 0) | (cls == 2)) & (T >= 0.3) & (T <= 1.2)
    lab, n = _components(g, cand)
    prongs = []
    if n:
        gi, gj = g.nonzero()
        cross = (lab[gi] >= 0) & (lab[gj] < 0)
        att_by = {}
        for a, b in zip(lab[gi[cross]], gj[cross]):
            att_by.setdefault(a, []).append(b)
        for c in range(n):
            sel = np.flatnonzero(lab == c)
            if len(sel) < 10:
                continue
            ext = float(np.ptp(P[sel], 0).max())
            att = att_by.get(c)
            if ext > 2.5 or not att:
                continue
            span = float(np.ptp(P[np.unique(att)], 0).max())
            if span <= 0.6 * ext:
                cls[sel] = 3
                prongs.append(sel)
    shank = None
    if ring is not None:
        ax, c2, r_in = ring
        o = [i for i in range(3) if i != ax]
        u, w = P[:, o[0]] - c2[0], P[:, o[1]] - c2[1]
        r = np.hypot(u, w)
        th = np.arctan2(w, u)
        near = r < r_in + 6
        # head = direction of the largest outer radius
        bins = np.linspace(-np.pi, np.pi, 73)
        b = np.clip(np.digitize(th, bins) - 1, 0, 71)
        rmax = np.zeros(72)
        np.maximum.at(rmax, b[near], r[near])
        head = (bins[np.argmax(rmax)] + bins[np.argmax(rmax) + 1]) / 2
        bottom = head + np.pi
        dth = np.angle(np.exp(1j * (th - bottom)))
        zone = near & (np.abs(dth) <= np.radians(30))
        radial = np.stack([np.zeros_like(u), u, w], 1)
        radial = np.zeros((len(P), 3))
        radial[:, o[0]], radial[:, o[1]] = u / np.maximum(r, 1e-9), w / np.maximum(r, 1e-9)
        inner = zone & (r < r_in + 0.4) & (np.einsum('ij,ij->i', F['N'], radial) < -0.5)
        if inner.sum() > 20:
            a = P[inner, ax]
            ab = np.floor((a - a.min()) / 0.5).astype(int)
            tb = np.floor((dth[inner] + np.radians(30)) / np.radians(5)).astype(int)
            occ = len(set(zip(ab.tolist(), tb.tolist())))
            cover = occ / (max(ab.max() + 1, 1) * 12)
            solid = cover >= 0.7
            shank = {'axis': int(ax), 'bore_diameter_mm': round(2 * r_in, 2), 'inner_coverage': round(cover, 2),
                     'construction': 'solid' if solid else 'openwork',
                     'bottom_direction_deg': round(float(np.degrees(bottom)) % 360, 1),
                     'thickness_mm': round(float(np.median(T[inner])), 3) if solid else None,
                     'width_mm': round(float(np.ptp(a)), 2)}
            if solid:
                cls[zone & (cls != 3)] = 4
            shank['_inner'] = inner
    return cls, prongs, shank


def thin_patches(F, g, thr, min_area=MIN_PATCH_AREA, core_width=0.15):
    """Connected surface patches where T < thr (per-sample thresholds), keeping only patches that contain
    samples ≥ core_width from any non-thin sample (edge strips of thick sections drop out) and whose area
    ≥ min_area. Patch value = median T of its core samples."""
    from scipy.spatial import cKDTree
    thin = F['T'] < thr
    if not thin.any():
        return []
    if (~thin).any():
        dist = np.zeros(len(thin))
        for body in np.unique(F['L'][thin]):
            tb = thin & (F['L'] == body)
            ob = ~thin & (F['L'] == body)
            dist[tb] = cKDTree(F['P'][ob]).query(F['P'][tb], workers=-1)[0] if ob.any() else np.inf
        core = thin & (dist >= core_width)
    else:
        core = thin
    lab, n = _components(g, thin)
    out = []
    if not n:
        return out
    has_core = np.zeros(n, bool)
    has_core[np.unique(lab[core])] = True
    area = np.bincount(lab[thin], weights=F['A'][thin], minlength=n)
    for c in np.flatnonzero(has_core & (area >= min_area)):
        sel = np.flatnonzero(lab == c)
        cs = sel[core[sel]]
        out.append((sel, float(np.median(F['T'][cs]))))
    return out


def check_thickness(F, g, cls, prongs, shank):
    warn = np.array([THRESHOLDS[c]['warn'] for c in CLASS_NAMES])[cls]
    fail = np.array([THRESHOLDS[c]['fail'] for c in CLASS_NAMES])[cls]
    # the shank zone carries the solid-shank floor only through the shank measurement below; locally the
    # map uses the structural floors (edge rounds and engraving sit in the same zone)
    warn = np.where(cls == 4, THRESHOLDS['structural']['warn'], warn)
    fail = np.where(cls == 4, THRESHOLDS['structural']['fail'], fail)
    T = F['T']
    res = {'thickness_mm': {'p1': round(float(np.percentile(T, 1)), 3), 'p5': round(float(np.percentile(T, 5)), 3),
                            'p50': round(float(np.median(T)), 3), 'p95': round(float(np.percentile(T, 95)), 3),
                            'max': round(float(T.max()), 3)},
           'class_area_mm2': {}, 'class_thickness_p5_p50': {}}
    for k, name in enumerate(CLASS_NAMES):
        m = cls == k
        if m.any():
            res['class_area_mm2'][name] = round(float(F['A'][m].sum()), 1)
            res['class_thickness_p5_p50'][name] = [round(float(np.percentile(T[m], 5)), 3),
                                                   round(float(np.median(T[m])), 3)]
    fails = thin_patches(F, g, fail)
    warns = thin_patches(F, g, warn)
    locs, n_fail, in_fail = [], 0, np.zeros(len(T), bool)
    for sel, v_ in fails:
        c = CLASS_NAMES[np.bincount(cls[sel], minlength=5).argmax()]
        role, cut = patch_role(F, sel)
        area = float(F['A'][sel].sum())
        # a thin bridge starves everything beyond it; a large thin web will not fill; a small thin tip or rim
        # (tapered tail, seat lip) only risks its own last fraction of a millimetre: cosmetic, warn
        level = 'fail' if role == 'bridge' or area >= LARGE_WEB_MM2 else 'warn'
        n_fail += level == 'fail'
        in_fail[sel] = True
        locs.append(_loc(F, sel, {'level': level, 'class': c, 'role': role, 'thickness_mm': round(v_, 3),
                                  'floor_mm': THRESHOLDS[c]['fail'], 'below': 'fail floor',
                                  'area_beyond_mm2': round(cut, 2)}))
    for sel, v_ in warns:
        if in_fail[sel].any():
            continue
        c = CLASS_NAMES[np.bincount(cls[sel], minlength=5).argmax()]
        locs.append(_loc(F, sel, {'level': 'warn', 'class': c, 'thickness_mm': round(v_, 3),
                                  'floor_mm': THRESHOLDS[c]['warn'], 'below': 'engine floor'}))
    locs.sort(key=lambda d: (d['level'] != 'fail', d['thickness_mm']))
    v = 'fail' if n_fail else ('warn' if locs else 'pass')
    res['thin_area_mm2'] = {'below_fail': round(sum(float(F['A'][s_].sum()) for s_, _ in fails), 2),
                            'below_warn': round(sum(float(F['A'][s_].sum()) for s_, _ in warns), 2)}
    pl = (cls == 1) & (T < THRESHOLDS['pave_plate'])
    res['plate_below_pave_gauge_mm2'] = round(float(F['A'][pl].sum()), 1)
    res['tips_below_fail_floor'] = sum(1 for l in locs if l.get('role') == 'tip' and l['level'] == 'warn')
    # prongs / beads
    if prongs:
        pt = [float(np.median(T[s])) for s in prongs]
        res['prongs'] = {'count': len(prongs), 'thickness_min_p50': [round(min(pt), 3), round(float(np.median(pt)), 3)]}
    # shank
    if shank is not None:
        sh = {k: v_ for k, v_ in shank.items() if not k.startswith('_')}
        if shank['construction'] == 'solid':
            t = shank['thickness_mm']
            sh['verdict'] = 'fail' if t < THRESHOLDS['shank']['fail'] else ('warn' if t < THRESHOLDS['shank']['warn'] else 'pass')
            if sh['verdict'] != 'pass':
                sel = np.flatnonzero(shank['_inner'])
                locs.insert(0, _loc(F, sel, {'level': sh['verdict'], 'class': 'shank', 'thickness_mm': t,
                                             'floor_mm': THRESHOLDS['shank'][sh['verdict']]}))
            v = _verdict(v, sh['verdict'])
        res['shank'] = sh
    res['verdict'] = v
    res['locations'] = locs[:25]
    res['n_locations'] = len(locs)
    return res


def fill_length(t):
    """Fill distance a section of thickness t is trusted to run from a feeder. Calibrated on the designer sprue
    study (122: 0.27 lace, every point ≤ about 6 mm of flow from a feeder) and proportional to thickness above."""
    return np.maximum(6.0, 22.0 * t)


def cell_graph(F, g, cell=0.3):
    """Coarse graph of the surface: cells of ≈ 0.3 mm per body, value = median local thickness."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    P, T, A, L = F['P'], F['T'], F['A'], F['L']
    key = np.column_stack([L, np.floor(P / cell).astype(np.int64)])
    _, cid, counts = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    cid = cid.ravel()
    nc = len(counts)
    order = np.lexsort((T, cid))
    starts = np.r_[0, np.cumsum(counts)[:-1]]
    Tc = T[order][starts + counts // 2]
    # section modulus V/A per sample from its shape class (rod t/4, plate t/2, lump t/6), median per cell
    Mi = T * F['K']
    o2 = np.lexsort((Mi, cid))
    Mc = Mi[o2][starts + counts // 2]
    Kc = CLASS_SHAPE[F['cls']][o2][starts + counts // 2]
    Pc = np.zeros((nc, 3))
    np.add.at(Pc, cid, P)
    Pc /= counts[:, None]
    Ac = np.bincount(cid, weights=A, minlength=nc)
    Vc = np.bincount(cid, weights=A * T / 2, minlength=nc)   # half-thickness slab under each surface patch
    Lc = L[order][starts]
    gi, gj = g.nonzero()
    ci, cj = cid[gi], cid[gj]
    m = ci != cj
    e = np.unique(np.column_stack([np.minimum(ci[m], cj[m]), np.maximum(ci[m], cj[m])]), axis=0)
    ci, cj = e[:, 0], e[:, 1]
    length = np.linalg.norm(Pc[ci] - Pc[cj], axis=1) + 1e-6
    G_len = coo_matrix((length, (ci, cj)), shape=(nc, nc)).tocsr()
    G_len = G_len.maximum(G_len.T).tocsr()
    ncomp, comp = connected_components(G_len, directed=False)
    # smooth the modulus over ≈ 1 mm (3 area-weighted neighbour passes): the rod/plate class can flicker from
    # cell to cell along a frame, which would otherwise read as a chain of necks
    adj = (G_len > 0).astype(float)
    for _ in range(3):
        Mc = (adj @ (Mc * Ac) + Mc * Ac) / (adj @ Ac + Ac)
    return {'cid': cid, 'Tc': Tc, 'Mc': Mc, 'Kc': Kc, 'Pc': Pc, 'Ac': Ac, 'Vc': Vc, 'Lc': Lc, 'ci': ci, 'cj': cj, 'length': length,
            'G_len': G_len, 'comp': comp, 'ncomp': ncomp, 'cell': cell}


def patch_role(F, sel, min_split_area=1.0):
    """'bridge' if removing the patch cuts off ≥ 1 mm2 of the part (everything beyond feeds through it),
    else 'tip' (a dead end, rim or web the rest of the part does not depend on)."""
    from scipy.sparse.csgraph import connected_components
    G = F['cells']
    pc = np.unique(G['cid'][sel])
    part = np.flatnonzero(G['comp'] == G['comp'][pc[0]])
    rest = np.setdiff1d(part, pc)
    if not len(rest):
        return 'tip', 0.0
    n, lab = connected_components(G['G_len'][rest][:, rest], directed=False)
    if n < 2:
        return 'tip', 0.0
    area = np.bincount(lab, weights=G['Ac'][rest])
    cut = float(area.sum() - area.max())
    return ('bridge' if np.sort(area)[-2] >= min_split_area else 'tip'), cut


def check_flow(F, g, ring=None):
    """Metal flow on a coarse cell graph of the surface (cells ≈ 0.3 mm, value = median local thickness).
    - feed paths: widest-path bottleneck B(v) from a sprue (maximum spanning tree); v is fed if T(v) ≤ 1.3 B(v)
    - isolated thick masses: greedy sprues at the thickest unfed cell until every cell is fed; each extra
      sprue marks a mass fed only through a thinner neck, with a modulus (V/A) comparison against the neck
    - thick-to-thin transitions: ratio and gradient across adjacent cells
    - sprue suggestions: hot-spot sprues plus fill-length coverage (designer study 122)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components, dijkstra
    G = F['cells']
    cid, Tc, Pc, Ac, Vc, ci, cj, length, G_len, comp, ncomp = (G[k] for k in (
        'cid', 'Tc', 'Pc', 'Ac', 'Vc', 'ci', 'cj', 'length', 'G_len', 'comp', 'ncomp'))
    L = F['L']
    nc = len(Tc)
    e = np.column_stack([ci, cj])
    Mc, Kc = G['Mc'], G['Kc']
    bott = np.minimum(Mc[ci], Mc[cj])
    # widest-path bottlenecks by threshold sweep: at level τ keep edges with bottleneck ≥ τ; B_s(v) is the
    # highest τ at which v and s are still connected (5 % steps)
    taus = np.exp(np.arange(np.log(max(float(Mc.min()), 0.005)), np.log(float(Mc.max())) + 0.05, np.log(1.05)))
    labs = np.empty((len(taus), nc), np.int32)
    for li, tau in enumerate(taus):
        k_ = bott >= tau
        gl = coo_matrix((np.ones(k_.sum()), (ci[k_], cj[k_])), shape=(nc, nc))
        labs[li] = connected_components(gl, directed=False)[1]

    def bottleneck(src):
        cnt = (labs == labs[:, src:src + 1]).sum(0)
        b = np.where(cnt > 0, taus[np.maximum(cnt - 1, 0)], 0.0)
        b[comp != comp[src]] = 0.0
        b[src] = np.inf
        return b

    # transitions
    ratio = np.maximum(Tc[ci], Tc[cj]) / np.maximum(np.minimum(Tc[ci], Tc[cj]), 1e-3)
    grad = np.abs(Tc[ci] - Tc[cj]) / length
    abrupt = (ratio >= 3.0) & (np.maximum(Tc[ci], Tc[cj]) >= 1.5)
    trans = {'ratio_p99': round(float(np.percentile(ratio, 99)), 2) if len(ratio) else 0,
             'ratio_max': round(float(ratio.max()), 2) if len(ratio) else 0,
             'gradient_p99': round(float(np.percentile(grad, 99)), 2) if len(grad) else 0,
             'abrupt_count': int(abrupt.sum()),
             'abrupt_locations': [{'thick_mm': round(float(max(Tc[a], Tc[b])), 3),
                                   'thin_mm': round(float(min(Tc[a], Tc[b])), 3),
                                   'centre': np.round((Pc[a] + Pc[b]) / 2, 2).tolist()}
                                  for a, b in e[abrupt][np.argsort(-ratio[abrupt])][:10]]}

    concealed = np.zeros(nc)
    if ring is not None:
        ax, c2, r_in = ring
        o = [i for i in range(3) if i != ax]
        rr = np.hypot(Pc[:, o[0]] - c2[0], Pc[:, o[1]] - c2[1])
        concealed = (rr < r_in + 0.6).astype(float)          # inner (finger-side) surface
    sprues, masses = [], []
    max_hot = 0
    for k in range(ncomp):
        nodes = np.flatnonzero(comp == k)
        if Ac[nodes].sum() < 0.5:
            continue
        fed = np.zeros(nc, bool)
        hot, hot_b = [], []
        while True:
            un = nodes[~fed[nodes]]
            if hot:
                un = un[Tc[un] >= HOT_MIN]          # thinner unfed cells are covered by the fill-length pass
            if not len(un):
                break
            mmax = Mc[un].max()
            cand = un[Mc[un] >= 0.85 * mmax]
            s = cand[np.argmax(concealed[cand] * 10 + Mc[cand])]
            b = bottleneck(s)
            newly = nodes[(b[nodes] * FEED_RATIO >= Mc[nodes]) & ~fed[nodes]]
            if hot:
                # an extra sprue = a mass the earlier sprues reach only through a neck of lower modulus: the
                # neck freezes first and the mass shrinks without feed metal (porosity)
                neck = float(max(bb[s] for bb in hot_b))
                mass = newly[Mc[newly] > neck * FEED_RATIO]
                if len(mass):
                    masses.append({'centre': np.round(Pc[s], 2).tolist(), 'mass_thickness_mm': round(float(Tc[s]), 3),
                                   'mass_shape': ['rod', 'plate', 'lump'][Kc[s]],
                                   'modulus_mass_mm': round(float(Mc[s]), 3), 'modulus_neck_mm': round(neck, 3),
                                   'mass_volume_mm3': round(float(np.sum(Ac[mass] * Mc[mass])), 2),
                                   'porosity_risk': bool(np.sum(Ac[mass] * Mc[mass]) >= MASS_MIN_MM3)})
            fed[newly] = True
            fed[s] = True
            if hot and float(np.sum(Ac[newly] * Mc[newly])) < MASS_MIN_MM3:
                continue                            # a bead or knob: too small to need its own feeder
            hot.append(s)
            hot_b = hot_b + [b] if len(hot) > 1 else [b]
            if len(hot) > 40:
                break
        max_hot = max(max_hot, len(hot))
        # fill-length coverage from the hot-spot sprues
        srcs = list(hot)
        dist = dijkstra(G_len, indices=srcs, min_only=True)
        L_ok = fill_length(Tc)
        extra = []
        while len(extra) < 30:
            far = nodes[dist[nodes] > L_ok[nodes]]
            if not len(far):
                break
            # next feeder: the thickest (70th percentile) cell among the farthest-unfilled region
            worst = far[np.argmax(dist[far] - L_ok[far])]
            dw = dijkstra(G_len, indices=int(worst), limit=3.0)
            near = nodes[(dw[nodes] <= 3.0)]
            near = near[Tc[near] >= np.percentile(Tc[near], 70)]
            s = near[np.argmax(concealed[near] * 10 + Tc[near])] if len(near) else worst
            extra.append(s)
            dist = np.minimum(dist, dijkstra(G_len, indices=int(s)))
        for s in hot:
            sprues.append({'point': np.round(Pc[s], 3).tolist(), 'thickness_mm': round(float(Tc[s]), 3),
                           'reason': 'hot spot', 'concealed': bool(concealed[s]), 'body': int(G['Lc'][s])})
        for s in extra:
            sprues.append({'point': np.round(Pc[s], 3).tolist(), 'thickness_mm': round(float(Tc[s]), 3),
                           'reason': 'fill length', 'concealed': bool(concealed[s]), 'body': int(G['Lc'][s])})
    risky = [m_ for m_ in masses if m_['porosity_risk']]
    v = 'pass'
    if risky or trans['abrupt_count']:
        v = 'warn'
    # a starved mass is castable with its own feeder (warn, with the feeder point); a part that needs more
    # hot-spot feeders than a sprue tree carries is not (designer 122: 7-8 feeders per piece; limit 2x)
    severe = [m_ for m_ in risky if m_['modulus_mass_mm'] >= SEVERE_RATIO * m_['modulus_neck_mm']
              and m_['mass_volume_mm3'] >= SEVERE_MM3]
    for m_ in masses:
        m_['severe'] = m_ in severe
    if max_hot > MAX_FEEDERS:
        v = 'fail'
    return {'verdict': v, 'cells': int(nc), 'cell_mm': G['cell'], 'parts': int(ncomp),
            'hot_spot_sprues_max_per_part': int(max_hot), 'isolated_masses': masses[:25], 'n_isolated_masses': len(masses),
            'n_porosity_risk': len(risky), 'n_severe': len(severe), 'transitions': trans, 'suggested_sprues': sprues[:60],
            'n_suggested_sprues': len(sprues)}


def check_print(F, g, prep, bodies_info, U_mesh):
    """Castable-resin print: minimum feature, sealed (trapped-resin) cavities, loose islands, open skins."""
    thr = np.full(len(F['T']), THRESHOLDS['print_min_feature']['fail'])
    fails = thin_patches(F, g, thr)
    warns = thin_patches(F, g, np.full(len(F['T']), THRESHOLDS['print_min_feature']['warn']))
    locs, n_fail, in_fail = [], 0, np.zeros(len(F['T']), bool)
    for sel, v_ in fails:
        role, _ = patch_role(F, sel)
        level = 'fail' if role == 'bridge' or F['A'][sel].sum() >= LARGE_WEB_MM2 else 'warn'
        n_fail += level == 'fail'
        in_fail[sel] = True
        locs.append(_loc(F, sel, {'level': level, 'role': role, 'thickness_mm': round(v_, 3)}))
    locs += [_loc(F, sel, {'level': 'warn', 'thickness_mm': round(v_, 3)}) for sel, v_ in warns if not in_fail[sel].any()]
    # sealed cavities: inner (negative-volume) shells of the union solid, plus enclosed inverted input shells
    cav = []
    for c in U_mesh.split(only_watertight=False):
        vol = float(c.volume)
        if vol < 0:
            cav.append({'volume_mm3': round(-vol, 4), 'centre': np.round(c.vertices.mean(0), 2).tolist(),
                        'extent_mm': round(float(np.ptp(c.vertices, 0).max()), 3)})
    cav.sort(key=lambda d: -d['volume_mm3'])
    big_cav = [c for c in cav if c['volume_mm3'] >= 0.01]
    islands = [b for b in bodies_info if b['volume_mm3'] < THRESHOLDS['island_volume_mm3'] and not b['touching']]
    open_area = sum(o['area_mm2'] for o in prep['open_shells'])
    v = 'pass'
    reasons = []
    if locs:
        v, _ = 'warn', reasons.append('features below 0.20 mm (tips/rims below 0.15 print short)')
    if islands:
        v, _ = 'warn', reasons.append(f'{len(islands)} loose islands < 0.3 mm3')
    if open_area > 0:
        v, _ = 'warn', reasons.append(f'open (zero-thickness) surfaces {open_area:.1f} mm2 excluded')
    if prep['nested_shells']:
        v, _ = _verdict(v, 'warn'), reasons.append(f"{len(prep['nested_shells'])} closed shells nested inside the solid "
                                                   "(even-odd slicers print them as sealed cavities)")
    if prep['debris']:
        reasons.append(f"{len(prep['debris'])} debris triangles/fragments dropped")
    if n_fail:
        v, _ = 'fail', reasons.append('bridges or webs below 0.15 mm do not print')
    if big_cav:
        v, _ = 'fail', reasons.append(f'{len(big_cav)} sealed cavities trap resin')
    elif cav:
        v = _verdict(v, 'warn')
        reasons.append(f'{len(cav)} sealed micro-cavities < 0.01 mm3')
    return {'verdict': v, 'reasons': reasons, 'min_feature_locations': locs[:15], 'n_min_feature_locations': len(locs),
            'sealed_cavities': cav[:20], 'n_sealed_cavities': len(cav),
            'sealed_cavity_volume_mm3': round(sum(c['volume_mm3'] for c in cav), 4),
            'islands': islands[:20], 'n_islands': len(islands), 'nested_shells': prep['nested_shells'][:10],
            'open_surfaces': [{k: v_ for k, v_ in o.items() if k != '_mesh'} for o in prep['open_shells']][:20],
            'open_surface_area_mm2': round(open_area, 2), 'debris_dropped': len(prep['debris']),
            'inverted_placeholders_removed': prep['inverted_placeholders'][:10]}


def body_pairs(bodies, F, clearance=THRESHOLDS['clearance']['warn']):
    """Gaps between separate bodies (manifold3d min_gap), with the closest sample pair as location."""
    from scipy.spatial import cKDTree
    bb = []
    for b in bodies:
        lo, hi = b.bounding_box()[:3], b.bounding_box()[3:]
        bb.append((np.array(lo), np.array(hi)))
    pairs = []
    for i in range(len(bodies)):
        for j in range(i + 1, len(bodies)):
            if np.any(bb[i][0] - clearance > bb[j][1]) or np.any(bb[j][0] - clearance > bb[i][1]):
                continue
            gap = bodies[i].min_gap(bodies[j], clearance)
            if gap >= clearance:
                continue
            pi, pj = F['P'][F['L'] == i], F['P'][F['L'] == j]
            loc = None
            if len(pi) and len(pj):
                d, k = cKDTree(pj).query(pi, workers=-1)
                a = int(np.argmin(d))
                loc = np.round((pi[a] + pj[k[a]]) / 2, 3).tolist()
            pairs.append({'bodies': [i, j], 'gap_mm': round(float(gap), 4), 'location': loc})
    return pairs


def check_clearance(pairs, thickness):
    """Separate parts closer than 0.3 mm fuse in print/cast (CONVENTIONS §5). Parts that touch (gap < 0.005)
    are one casting. Seats/prongs that are too thin are reported from the thickness map."""
    close = [p for p in pairs if 0.005 <= p['gap_mm'] < THRESHOLDS['clearance']['warn']]
    for p in close:
        p['level'] = 'fail' if p['gap_mm'] < THRESHOLDS['clearance']['fail'] else 'warn'
    close.sort(key=lambda p: p['gap_mm'])
    touching = [p for p in pairs if p['gap_mm'] < 0.005]
    pr = thickness.get('prongs')
    thin_prongs = [l for l in thickness['locations'] if l['class'] == 'prong']
    v = _verdict('pass', *(p['level'] for p in close))
    if thin_prongs:
        v = _verdict(v, max((l['level'] for l in thin_prongs), key=lambda x: x == 'fail'))
    return {'verdict': v, 'fusing_pairs': close[:20], 'n_fusing_pairs': len(close),
            'min_gap_mm': min((p['gap_mm'] for p in close), default=None), 'touching_pairs': len(touching),
            'prongs': pr, 'thin_prongs': thin_prongs[:10],
            'seats_note': f"sheet thinner than the 0.40 pavé-plate gauge: {thickness.get('plate_below_pave_gauge_mm2', 0)} mm2 "
                          "(only a problem where stones are set in it)"}


def check_weight(U, prep, n_bodies):
    vol = float(U.volume())
    return {'verdict': 'pass', 'volume_mm3': round(vol, 2), 'surface_mm2': round(float(U.surface_area()), 1),
            'summed_shell_volume_mm3': round(prep['summed_shell_volume_mm3'], 2),
            'shell_overlap_pct': round(100 * (prep['summed_shell_volume_mm3'] / vol - 1), 1) if vol else None,
            'bodies': n_bodies, 'grams': {k: round(vol * d / 1000, 2) for k, d in DENSITY.items()},
            'note': 'union volume; sacrificial sprues/supports in the file are included'}


# ---------------------------------------------------------------------------------------------------------------
# 6. driver

def analyse(src, kind=None, scale=None, max_points=3_000_000, karat=None, parts=None):
    """Run every check. src: path or (n,3,3) triangles. kind: 'ring' forces the shank rule, anything else
    (e.g. 'earring', 'pendant') disables it; None = auto (finger hole 12-26 mm found).
    karat: the ordered karat (18/21/22/14) → rep['karat_warnings'] (SOFT_KARAT etc., engine/karat.py); parts:
    extra known parts for those warnings, e.g. [{'part': 'bezel_wall', 'measured_mm': 0.5}]. They never change
    a verdict: the designer floors stay the floors."""
    import trimesh  # noqa: F401
    t0 = time.time()
    tris = read_triangles(src) if isinstance(src, (str, Path)) else np.asarray(src, np.float64)
    prep = prepare(tris, scale=scale)
    rep = {'file': str(src) if isinstance(src, (str, Path)) else None, 'units': prep['units'],
           'input_faces': prep['n_input_faces'], 'degenerate_faces': prep.get('n_degenerate', 0)}
    if prep['ok'] and not any(b.volume() > MIN_SOLID_MM3 for b in prep['solid'].decompose()):
        prep['ok'], prep['reason'] = False, 'no closed solid larger than 0.01 mm3'
    if not prep['ok']:
        rep.update({'verdict': 'fail', 'reason': prep['reason'],
                    'open_surfaces': [{k: v for k, v in o.items() if k != '_mesh'} for o in prep['open_shells']][:10],
                    'debris_dropped': len(prep['debris']),
                    'checks': {'print': {'verdict': 'fail', 'reasons': ['no closed solid: zero-thickness surfaces only'],
                                         'open_surface_area_mm2': round(sum(o['area_mm2'] for o in prep['open_shells']), 2)}}})
        return rep, None
    U = prep['solid']
    bodies = [b for b in U.decompose() if b.volume() > 1e-4]       # zero-volume slivers drop out
    bodies.sort(key=lambda b: -b.volume())
    rep['repair'] = {'shells_in': prep['n_shells'], 'closed_shells': prep['n_solid_shells'],
                     'holes_capped': prep['n_capped_holes'], 'open_shells': len(prep['open_shells']),
                     'debris_dropped': len(prep['debris']), 'inverted_placeholders': len(prep['inverted_placeholders']),
                     'enclosed_inverted_shells': len(prep['inverted_enclosed']), 'bodies': len(bodies),
                     'seconds': prep['prepare_s']}
    F = thickness_field(bodies, max_points=max_points)
    g = sample_graph(F)
    pairs = body_pairs(bodies, F)
    touching = {i for p in pairs if p['gap_mm'] < 0.005 for i in p['bodies']}
    binfo = []
    for i, b in enumerate(bodies):
        bx = b.bounding_box()
        binfo.append({'body': i, 'volume_mm3': round(b.volume(), 4), 'touching': i in touching,
                      'centre': np.round((np.array(bx[:3]) + np.array(bx[3:])) / 2, 2).tolist()})
    ring = None
    if kind is None or kind == 'ring':
        ring = ring_frame(F['P'][F['L'] == 0] if len(bodies) > 1 else F['P'])
    cls, prongs, shank = classify_regions(F, g, ring)
    F['cls'] = cls
    F['cells'] = cell_graph(F, g)
    thick = check_thickness(F, g, cls, prongs, shank)
    flow = check_flow(F, g, ring)
    U_mesh = _to_trimesh(U)
    prn = check_print(F, g, prep, binfo, U_mesh)
    clr = check_clearance(pairs, thick)
    wt = check_weight(U, prep, len(bodies))
    checks = {'thickness': thick, 'flow': flow, 'print': prn, 'clearance': clr, 'weight': wt}
    rep['kind'] = kind or ('ring' if shank is not None else 'auto')
    rep['bbox_mm'] = np.round(np.ptp(F['P'], 0), 2).tolist()
    rep['samples'] = int(len(F['T']))
    rep['checks'] = {k: {kk: vv for kk, vv in v.items() if not kk.startswith('_')} for k, v in checks.items()}
    rep['verdict'] = _verdict(*(v['verdict'] for v in checks.values()))
    if karat is not None:
        rep['karat'] = int(karat)
        rep['karat_warnings'] = karat_warnings(rep, karat, parts)
    rep['seconds'] = round(time.time() - t0, 1)
    F['cls'] = cls
    F['flow'] = flow
    F['report'] = rep
    return rep, F


def karat_warnings(rep, karat, parts=None):
    """SOFT_KARAT and other soft-gold warnings from the measured prongs and solid shank plus caller parts."""
    from karat import soft_karat_warnings
    th = rep['checks']['thickness']
    measured = []
    if 'prongs' in th:
        measured.append({'part': 'prong', 'measured_mm': th['prongs']['thickness_min_p50'][0],
                         'source': f"thinnest of {th['prongs']['count']} prongs/beads (median local thickness)"})
    sh = th.get('shank') or {}
    if sh.get('construction') == 'solid':
        measured.append({'part': 'shank_fashion', 'measured_mm': sh['thickness_mm'], 'source': 'solid shank bottom'})
    return soft_karat_warnings(measured + list(parts or []), karat)


def _splat(P, N, S, val, axes, view, px, lo, shape):
    """z-buffered, shaded splat render of front-facing samples. Returns (rgb-index image of values, shade)."""
    a, b = axes
    front = N @ view < -0.05
    p, n, s_, v = P[front], N[front], S[front], val[front]
    depth = p @ view
    o = np.argsort(-depth)                      # far first, near last → near wins
    p, n, s_, v = p[o], n[o], s_[o], v[o]
    ij = np.floor((p[:, [a, b]] - lo) / px).astype(int)
    img = np.full(shape, np.nan)
    shade = np.zeros(shape)
    sh = 0.35 + 0.65 * np.abs(n @ view)
    rad = np.clip(np.ceil(0.8 * s_ / px).astype(int), 0, 6)
    for r in range(0, rad.max() + 1):
        m = rad >= r
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if max(abs(dx), abs(dy)) != r:
                    continue
                x, y = ij[m, 0] + dx, ij[m, 1] + dy
                ok = (x >= 0) & (y >= 0) & (x < shape[1]) & (y < shape[0])
                # only fill pixels a nearer sample has not claimed at a smaller radius
                fill = ok.copy()
                if r:
                    fill[ok] = np.isnan(img[y[ok], x[ok]])
                img[y[fill], x[fill]] = v[m][fill]
                shade[y[fill], x[fill]] = sh[m][fill]
    return img, shade


def heatmap(F, path, title="", tmin=0.15, tmax=1.5, width_px=700):
    """Thickness heatmap in three orthographic views (shaded, z-buffered); marks thin patches (x) and
    suggested sprues (o)."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    rep = F['report']
    P, N, S, T = F['P'], F['N'], F['S'], F['T']
    cmap = plt.get_cmap('turbo_r')
    views = [((0, 1), np.array([0, 0, -1.0]), 'top (x-y)'), ((0, 2), np.array([0, 1.0, 0]), 'front (x-z)'),
             ((1, 2), np.array([-1.0, 0, 0]), 'side (y-z)')]
    ext = np.ptp(P, 0)
    px = max(ext) / width_px
    fig, axs = plt.subplots(1, 3, figsize=(18, 6.6), constrained_layout=True)
    for ax, ((a, b), view, name) in zip(axs, views):
        lo = P[:, [a, b]].min(0) - 2 * px
        shape = (int(ext[b] / px) + 5, int(ext[a] / px) + 5)
        img, shade = _splat(P, N, S, T, (a, b), view, px, lo, shape)
        rgb = cmap((np.clip(img, tmin, tmax) - tmin) / (tmax - tmin))[..., :3] * shade[..., None]
        rgb[np.isnan(img)] = 0.13
        extent = [lo[0], lo[0] + shape[1] * px, lo[1], lo[1] + shape[0] * px]
        ax.imshow(rgb, origin='lower', extent=extent, interpolation='nearest')
        for l in rep['checks']['thickness'].get('locations', [])[:25]:
            ax.plot(l['centre'][a], l['centre'][b], 'x', color='k' if l['level'] == 'fail' else 'm', ms=10, mew=2.2)
        for sp in rep['checks']['flow'].get('suggested_sprues', [])[:40]:
            ax.plot(sp['point'][a], sp['point'][b], 'o', mfc='none', mec='lime' if sp['reason'] == 'hot spot' else 'w',
                    ms=9, mew=1.8)
        for c in rep['checks']['clearance'].get('fusing_pairs', [])[:10]:
            if c['location']:
                ax.plot(c['location'][a], c['location'][b], 's', mfc='none', mec='r', ms=12, mew=2)
        ax.set_title(name)
        ax.set_xlabel('xyz'[a] + ' mm')
        ax.set_ylabel('xyz'[b] + ' mm')
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(tmin, tmax))
    cb = fig.colorbar(sm, ax=axs, shrink=0.85, label='local thickness, mm (red = thin)')
    for y in (0.18, 0.25):
        cb.ax.axhline(y, color='k', lw=1)
    ck = rep['checks']
    fig.suptitle(f"{title}: {rep['verdict'].upper()}   (thickness {ck['thickness']['verdict']}, flow {ck['flow']['verdict']}, "
                 f"print {ck['print']['verdict']}, clearance {ck['clearance']['verdict']})\n"
                 "x black = thin fail patch · x magenta = thin warn patch · o green = hot-spot sprue · "
                 "o white = fill-length sprue · red square = fusing gap", fontsize=11)
    fig.savefig(path, dpi=90)
    plt.close(fig)


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    raise TypeError(type(o))


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('files', nargs='+')
    ap.add_argument('--out', default='castability_out')
    ap.add_argument('--scale', type=float, default=None, help='unit scale (Tripo GLB: ai_scale_factor)')
    ap.add_argument('--kind', default=None, help='ring | earring | pendant | bracelet | ... (default auto)')
    ap.add_argument('--karat', type=int, default=None, help='ordered karat → SOFT_KARAT warnings (never failures)')
    ap.add_argument('--no-png', action='store_true')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    for f in a.files:
        rep, F = analyse(f, kind=a.kind, scale=a.scale, karat=a.karat)
        stem = Path(f).stem
        with open(os.path.join(a.out, stem + '.json'), 'w') as fh:
            json.dump(rep, fh, indent=1, default=_json_default)
        if F is not None and not a.no_png:
            heatmap(F, os.path.join(a.out, stem + '_heat.png'), stem)
        print(f"{stem}: {rep['verdict'].upper()}  " + '  '.join(f"{k} {v['verdict']}" for k, v in rep['checks'].items()))


if __name__ == '__main__':
    main(sys.argv[1:])
