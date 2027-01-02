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
   print (min feature, sealed cavities, islands, open skins), clearances (fusing gaps), weight.

Thresholds are the designer minimums from analysis/CONVENTIONS.md; see THRESHOLDS for each source.
Calibration on the production-proven designer files: analysis/CASTABILITY_CALIBRATION.md.
"""
import gc
import heapq
import itertools
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import NamedTuple

import numpy as np
import shells as _canon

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
    # from a resin print: 50 µm layers/pixels (3alola .3mf: 0.05 layers), < 3 px is not resolved; not confirmed for wax
    'print_min_feature': {'warn': 0.20, 'fail': 0.15},
    # CONVENTIONS §5: interlocked rings cast in place need ≥ 0.3 clearance (12#10010P ships 0.038 → fuses).
    # 0.20-0.30 warns: within tessellation/print tolerance of the rule (GLBR-0013 links measure 0.290)
    'clearance': {'warn': 0.30, 'fail': 0.20},
    # loose bits that print as separate floating islands (CONVENTIONS §7.3 debris: < 0.3 mm3)
    'island_volume_mm3': 0.3,
}
DEBRIS_FACES = 4        # a shell of fewer faces closes no body: dropped as debris
SAMPLE_FACE_MM = 0.3    # longest triangle edge the sampler keeps: the spacing is chosen once per triangle, and one as
                        # large as CAD writes a flat face took a 0.15 wall's from the thick metal beside it (read 0.22)
MIN_PATCH_AREA = 0.25   # mm2: a thin spot must cover at least this connected area to count (≈ 0.5 × 0.5)
# A wall: two faces back to back, as far apart all over. Under THIN_WALL_MM no casting resin prints it
# (gold_production/printers.csv printer.heygears.pac10: 0.12 mm, the lowest a casting resin claims, not confirmed for wax; our pieces'
# table: handover/night/casting.md). Read by a ray through the metal (`through`): the thickness map lends a small
# membrane the thickness of the metal round it, and MIN_PATCH_AREA never saw one.
THIN_WALL_MM = 0.12
THIN_WALL_MM2 = 0.04        # one face of a 0.23 mm round membrane
SEAM_MM = 0.015             # two surfaces closer than the finest laser spot's radius (17 um) are a seam, not metal
FILM_DEG = 14.0             # faces nearer parallel than this make a film, not an edge (48 stored places read by eye)
PAPER_MM2 = 0.03            # both faces of a skin together: under this it is a crumb where two surfaces cross
WALL_EVEN_MM = 0.02         # the thickness may change this much within WALL_NEAR: a wedge's taper changes more
WALL_SLOPE = 0.23           # or the two faces are this near parallel (13 degrees)
WALL_NEAR = 0.1
CASTER_WALL_MM = 0.8        # wax_printed_minimums, wax_injected_minimums (grade C): a remark, never a refusal (ruled)
CASTER_JOIN_MM = 0.5        # wall patches this close are one place on the sheet (ours)
TAPER_DEG, TAPER_LONG_MM = 25.0, 0.2       # thin_tapers: our judgement, no source
WALL_REACH, WALL_SPACING = 0.2, 0.025      # thin_walls' own samples: how far round a thin place, how close
FEED_RATIO = 1.3        # a section may be fed through a neck down to 1/1.3 of its own thickness
LARGE_WEB_MM2 = 2.0     # a thin patch this large fails even if nothing depends on it
SHAPE_K = np.array([0.25, 0.5, 1 / 6])   # modulus/thickness for rod, plate, lump
CLASS_SHAPE = np.array([0, 1, 2, 0, 1])   # wire→rod, plate, structural→lump, prong→rod, shank→plate
MASS_MIN_MM3 = 0.5      # a starved mass smaller than this is a bead/tip, not a porosity risk
SEVERE_RATIO, SEVERE_MM3 = 3.0, 20.0   # a big lump on a far thinner neck: reported as severe (needs a feeder)
STEP_RATIO = 3.0        # a section this many times thinner than its neighbour is an abrupt step (CD-018)
MAX_FEEDERS = 16        # hot-spot feeders one part may need (2 x the 7-8 of designer sprue tree 122)
# the greedy hot-spot count depends on where the 0.3 mm cell grid falls (91.stl: 9-18 for one mesh, issue #66), so
# it is counted on grids shifted by these offsets (mm) and judged on the median, independent of pose
FLOW_POSES_FROM = 8      # a grid pose counting this many feeders or more is read in FLOW_POSES too
FLOW_POSES = ((0, 23), (1, 45), (2, 90))      # (axis, degrees) of the further grid poses
FLOW_GRID_OFFSETS = ((0, 0, 0), (0.1, 0, 0), (0, 0.1, 0), (0, 0, 0.1), (0.2, 0.2, 0), (0.2, 0, 0.2),
                     (0, 0.2, 0.2), (0.1, 0.1, 0.1), (0.2, 0.2, 0.2))
MIN_SOLID_MM3 = 0.01
FLOW_GRID_THREADS = 3   # shifted flow grids measured at once (memory: each holds its own cell graph)

# Founder rule #23 (CONVENTIONS §4): the designer training files are production-proven, so their extremes are
# floors too. PROVEN holds, per feature class, the most extreme value any proven file reaches, as measured by
# this module (generated by analysis/castability/proven_floors.py from the calibration reports). A feature
# below a THRESHOLDS 'fail' floor but within PROVEN_MARGIN of a proven file only WARNs, naming that file; FAIL
# is kept for what no proven file has. Proven extremes only ever relax a floor, never tighten it.
PROVEN_MARGIN = 0.15        # thickness / gap: fail below 85 % of the thinnest proven value; counts: above 115 %
THIN_SECTION = ('wire', 'plate', 'structural')   # filigree strands, link walls, bangle skins, lumps' rims
PROVEN_FILE = Path(__file__).with_name('castability_proven.json')
PROVEN = json.loads(PROVEN_FILE.read_text()) if PROVEN_FILE.exists() else {}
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


def _open_edges(F, n_vertices: int) -> int:
    """Edges on one face only. One int64 key an edge, sorted in place, and nothing kept: m.edges would stay cached."""
    k = np.empty(3 * len(F), np.int64)
    for i in range(3):
        a, b = F[:, i], F[:, (i + 1) % 3]
        part = k[i * len(F):(i + 1) * len(F)]
        np.minimum(a, b, out=part)
        part *= n_vertices
        part += np.maximum(a, b)
    k.sort()
    new = np.ones(len(k) + 1, bool)             # where a run of equal keys starts, and the end
    new[1:-1] = k[1:] != k[:-1]
    once = new[:-1] & new[1:]
    return int((once & (k // n_vertices != k % n_vertices)).sum()) if once.any() else 0     # not a collapsed face's own


def _split(V, F):
    """The shells of a surface, without the arrays trimesh keeps from finding them: a trimesh is part
    of a reference cycle, so those stay in memory until Python's collector happens to run, 0.7 GB for each split of
    1.6 M faces and four splits in one reading. The mesh is made here, so no caller's mesh loses its cache."""
    import trimesh
    whole = trimesh.Trimesh(V, F, process=False)
    adjacency = whole.face_adjacency
    whole._cache.clear()
    shells = _canon.split(whole, adjacency=adjacency)
    for mesh in (whole, *shells):
        mesh._cache.clear()
    return shells


def prepare(tris, scale=None, closed=False, designer_file=False):
    """Repair-lite. Returns a dict with the union solid and everything the repair had to drop or flag.
    Vertices are welded at 1e-5 mm (designer STLs: float32, small seams). When that leaves no solid or an open
    shell, the weld is retried on exact duplicates only, and kept if every shell then closes: an engine mesh
    from manifold3d booleans is a valid solid at full precision, but cutters grazing an AI surface leave
    distinct vertices closer than 1e-5 that the coarse weld pinches into non-manifold edges (complex seats).
    closed: the caller holds the triangles as one watertight mesh at full precision (finish.py's guard), so the
    exact-duplicate weld is tried first; the 1e-5 weld runs only if that leaves an open shell. On H6's finish
    input (1.22 M faces) the 1e-5 weld pinched 12 open shells in 56 s before the exact weld closed it in 20 s (#312)."""
    r9 = _prepare(tris, scale, 9, designer_file) if closed else None
    if r9 is not None and r9['ok'] and not r9['open_shells']:
        r9['weld'] = 'exact duplicates (a closed engine mesh)'
        return r9
    r = _prepare(tris, scale, 5, designer_file)
    if r['ok'] and not r['open_shells']:
        return r
    r9 = r9 or _prepare(tris, scale, 9, designer_file)
    if r9['ok'] and not r9['open_shells']:
        r9['weld'] = 'exact duplicates (the 1e-5 weld left an open shell)'
        return r9
    return r


def _prepare(tris, scale, weld_digits, designer_file=False):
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
    m.merge_vertices(digits_vertex=weld_digits)
    m.update_faces(m.unique_faces())
    m.remove_unreferenced_vertices()
    # counted before the split: trimesh's split fills a small hole unasked, so nothing later sees it
    n_open_edges = _open_edges(np.asarray(m.faces), len(m.vertices))
    comps = _split(m.vertices, m.faces)
    del m
    solids, inverted, opened, debris = [], [], [], []
    for c in comps:
        if len(c.faces) < DEBRIS_FACES:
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
            for c in _split(V, F):
                if len(c.faces) < DEBRIS_FACES:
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
                for sub in _canon.split(c, only_watertight=True):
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
        return {'ok': False, 'units': units, 'scale': scale or 1.0, 'reason': 'no closed solid shell',
                'open_shells': open_shells, 'n_input_faces': len(tris), 'n_degenerate': n_degen, 'debris': debris,
                'n_open_edges': n_open_edges}
    return _assemble(solids, inverted, {'units': units, 'scale': scale or 1.0, 'n_input_faces': len(tris),
                                        'n_degenerate': n_degen, 'n_shells': len(comps), 'debris': debris,
                                        'open_shells': open_shells, 'n_capped_holes': n_capped_holes[0],
                                        'n_open_edges': n_open_edges}, t0,
                     designer_file=designer_file)


def _vertex_mean(c):
    """Mean vertex of a shell held as a trimesh or as a manifold3d Manifold."""
    v = c.vertices if hasattr(c, 'vertices') else np.asarray(c.to_mesh().vert_properties)[:, :3]
    return np.asarray(v, np.float64).mean(0)


def _assemble(solids, inverted, base, t0, whole=None, designer_file=False):
    """The union solid from the closed shells: solids [(Manifold, shell)] of positive volume, inverted
    [(Manifold, trimesh)] of negative volume; nested shells, enclosed cavities and stone placeholders as below.
    designer_file: only an imported designer file holds inverted stone placeholders; in the engine's own metal the same
    shape is a sealed cavity (trapped print material, and weight that is not there).
    whole: the valid solid the shells were decomposed from. It is the union with its cavities already cut, so no
    boolean runs on it (every negative shell of a valid solid lies inside its metal); a stone placeholder is filled."""
    import manifold3d as mf
    if whole is not None:
        U = whole
    else:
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
                    nested.append({'volume_mm3': round(Mi.volume(), 4), 'centre': _vertex_mean(ci_).round(3).tolist()})
                    break
    # inverted shells: enclosed by the solid → sealed cavity in the design; else a stray placeholder (03.stl disc)
    cavities_in, placeholders = [], []
    for M, c in inverted:
        flipped = _manifold(c.vertices, c.faces[:, ::-1])
        if not _ok(flipped):
            continue
        inside = flipped.volume() if whole is not None else \
            mf.Manifold.batch_boolean([U, flipped], mf.OpType.Intersect).volume()
        ext = np.sort(np.ptp(c.vertices, 0))
        rec = {'volume_mm3': round(flipped.volume(), 4), 'centre': c.vertices.mean(0).round(3).tolist(),
               'extent_mm': ext.round(3).tolist()}
        if flipped.volume() < 1e-3:
            continue
        # stone placeholder (CONVENTIONS §7.7, 03.stl Ø1.9 disc): convex, flat like a stone, stone-sized
        convex = flipped.volume() >= 0.9 * float(c.convex_hull.volume)
        if designer_file and convex and ext[0] <= 0.65 * ext[2] and 0.8 <= ext[2] <= 12:
            rec['why'] = 'stone placeholder (inverted, convex, flat): removed'
            placeholders.append(rec)
            if whole is not None:
                U = U + flipped
        elif inside > 0.9 * flipped.volume():
            if whole is None:
                U = U - flipped
            cavities_in.append(rec)
        else:
            placeholders.append(rec)
    return {'ok': True, 'solid': U, **base, 'n_solid_shells': len(solids), 'summed_shell_volume_mm3': summed,
            'inverted_placeholders': placeholders, 'inverted_enclosed': cavities_in, 'nested_shells': nested,
            'prepare_s': round(time.time() - t0, 1)}


def prepare_solid(tris, solid, scale=None, designer_file=False):
    """Repair-lite for a caller's valid solid (lighten's versions, the job's own mesh: `analyse(solid=...)` with
    the triangles of that solid, in mm): its shells come from manifold3d's decompose, not from welding and splitting
    the triangles again, and go through the same nested-shell, cavity and placeholder rules (`_assemble`). On a closed
    4.4 M-face mesh this is 26 s and 1.5 GB instead of 94 s and 6.7 GB; CB18's 4.2 M-face textured earring crashed
    a 15 GB session in the full repair-lite (#376). None when the solid is not valid."""
    import manifold3d as mf
    t0 = time.time()
    if solid is None or solid.status() != mf.Error.NoError or solid.is_empty() or solid.volume() <= 0:
        return None
    tris = np.asarray(tris)
    area2 = np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1)
    n_degen = int((area2 <= 1e-12).sum())
    del area2
    comps = solid.decompose()
    solids = [(M, M) for M in comps if M.volume() > 0]
    inverted = [(M, _to_trimesh(M)) for M in comps if M.volume() < 0]
    if not solids:
        return None
    whole = solid
    if len(solids) > 1:     # manifold3d accepts overlapping shells as one valid solid and counts their metal twice
        united = mf.Manifold.batch_boolean([M for M, _ in solids], mf.OpType.Add)
        if united.volume() < sum(M.volume() for M, _ in solids) * (1 - 1e-6):
            whole = None
    out = _assemble(solids, inverted, {'units': 'mm' if scale is None else f'scaled ×{scale:g}', 'scale': 1.0, 'n_input_faces': len(tris),
                                        'n_degenerate': n_degen, 'n_shells': len(comps), 'debris': [],
                                        'open_shells': [], 'n_capped_holes': 0,
                                        'from_solid': "the caller's valid solid (no weld)"}, t0, whole=whole,
                    designer_file=designer_file)
    if out['solid'] is solid:
        out['_pieces'] = comps    # analyse's own decompose of the union: these parts (no second copy)
    return out


# ---------------------------------------------------------------------------------------------------------------
# 2. surface samples, medial balls, local thickness

NEAR_MM, NEAR_TIMES = 0.8, 8      # a second look round a thin place: faces this near it, this many times the samples
R2 = np.array([0.7548776662466927, 0.5698402909980532])   # the plastic-number (R2) low-discrepancy steps


def _sample_mesh(m, face_spacing, rng):
    """Surface samples at the given per-face spacing, stratified so that counts and positions carry almost no
    sampling noise: systematic sampling along the cumulative face weights (every face gets the floor or the ceiling
    of its expected count, never a Poisson draw) and R2 low-discrepancy points inside each face. The rng only
    shifts both patterns (one offset each), so a seed moves the samples, not how many fall in a patch: the area of a
    thin patch, graded against LARGE_WEB_MM2, no longer flips with the seed (H1's 0.076 knife edge: 2.017 mm2 at
    seed 0, under 2.0 at seed 1, so FAIL / WARN)."""
    fa = m.area_faces
    w = fa / face_spacing ** 2
    n = max(int(round(w.sum())), 20)
    cw = np.cumsum(w)
    f = np.minimum(np.searchsorted(cw, (np.arange(n) + rng.random()) * (cw[-1] / n), side='right'), len(fa) - 1)
    uv = (rng.random(2) + np.arange(1, n + 1)[:, None] * R2) % 1.0
    u, v = uv[:, 0], uv[:, 1]
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    t = m.triangles[f]
    pts = t[:, 0] + u[:, None] * (t[:, 1] - t[:, 0]) + v[:, None] * (t[:, 2] - t[:, 0])
    return pts, m.face_normals[f], face_spacing[f]


class _Cut(NamedTuple):
    """A body's triangles cut for sampling and rays: bare pieces, not a mesh (they share no vertices)."""
    triangles: np.ndarray
    face_normals: np.ndarray

    @property
    def triangles_center(self):
        return self.triangles.mean(1)

    @property
    def area_faces(self):
        t = self.triangles
        return np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2

    def take(self, faces):
        return _Cut(self.triangles[faces], self.face_normals[faces])


def fine_triangles(mesh):
    """The mesh's triangles with no edge over SAMPLE_FACE_MM, cut so a needle costs its length and not the square of it:
    cut in four (or halved at the longest edge, which leaves a second long edge) the lightened comb's 100 x 0.02 mm needles
    made hundreds of millions of pieces. A long triangle under half that edge high is sliced across its longest edge;
    a higher one has its longest edge halved until it is either. The pieces need not share edges, since they are only
    sampled and struck by rays, and each keeps the normal of the triangle it came from."""
    todo, of = np.array(mesh.triangles, np.float64), np.arange(len(mesh.faces))
    done, whose = [], []
    while len(todo):
        edge = np.linalg.norm(todo - np.roll(todo, -1, axis=1), axis=2)      # edge i: corner i to corner i + 1
        first, longest = edge.argmax(1), edge.max(1)
        row = np.arange(len(todo))
        a, b, c = (todo[row, (first + i) % 3] for i in range(3))             # a to b is the longest edge
        along = (b - a) / np.maximum(longest, 1e-300)[:, None]
        foot = a + along * ((c - a) * along).sum(1)[:, None]
        short = longest <= SAMPLE_FACE_MM
        flat = ~short & (np.linalg.norm(c - foot, axis=1) <= SAMPLE_FACE_MM / 2)
        done.append(todo[short])
        whose.append(of[short])
        for end in (a, b):                                                   # the two right triangles beside the height
            tri, parent = _sliced(end[flat], foot[flat], c[flat])
            done.append(tri)
            whose.append(of[flat][parent])
        high = ~short & ~flat
        a, b, c, of = a[high], b[high], c[high], of[high]
        mid = (a + b) / 2
        todo = np.concatenate([np.stack([a, mid, c], 1), np.stack([mid, b, c], 1)])
        of = np.concatenate([of, of])
    return _Cut(np.concatenate(done), np.asarray(mesh.face_normals)[np.concatenate(whose)])


def _sliced(end, foot, top):
    """Right triangles (sharp corner `end`, right angle at `foot`, third corner `top`), each cut across into strips short
    enough that no edge of their two halves passes SAMPLE_FACE_MM, when foot to top is at most half of it.
    Returns (triangles, the index of the triangle each came from)."""
    length = np.linalg.norm(foot - end, axis=1)
    n = np.where(length > 1e-9, np.ceil(length / (0.8 * SAMPLE_FACE_MM)), 0).astype(int)
    parent = np.repeat(np.arange(len(n)), n)
    k = np.arange(len(parent)) - np.repeat(np.cumsum(n) - n, n)              # which strip of its triangle
    u0, u1 = (k / n[parent])[:, None], ((k + 1) / n[parent])[:, None]
    p, base, side = end[parent], (foot - end)[parent], (top - end)[parent]
    b0, b1, t0, t1 = p + base * u0, p + base * u1, p + side * u0, p + side * u1
    upper = k > 0                                                            # the first strip is a triangle already
    return (np.concatenate([np.stack([b0, b1, t1], 1), np.stack([b0, t1, t0], 1)[upper]]),
            np.concatenate([parent, parent[upper]]))


def skin_samples(bodies, fine=0.035, coarse=0.10, max_points=3_000_000, r_cap=3.0, seed=0, near=None):
    """Two-pass adaptive sampling: a coarse pass finds where the piece is thin, the fine pass samples at
    spacing ≈ thickness / 7 (0.035-0.12 mm) so a 0.2 mm wire gets ~18 samples round its circumference.
    Returns (field, start): the field holds points P, normals N, body label L, spacing S, area per sample A, their tree
    and the whole area; start is the radius that each sample's medial ball may start from (`thickness_field`).
    near: points; the faces within NEAR_MM of one are sampled NEAR_TIMES as closely."""
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(seed)
    meshes = [_canon.canonical(_to_trimesh(b)) for b in bodies]     # the samples follow the face order
    area = sum(float(m.area) for m in meshes)
    coarse = max(coarse, math.sqrt(area / (max_points / 3)))
    Pc, Nc, Lc = [], [], []
    for i, m in enumerate(meshes):
        p, n, _ = _sample_mesh(m, np.full(len(m.faces), coarse), rng)
        Pc.append(p)
        Nc.append(n)
        Lc.append(np.full(len(p), i))
    Pc, Nc = np.concatenate(Pc), np.concatenate(Nc)
    tc = cKDTree(Pc)
    Rc, Cc = shrinking_ball(Pc, Nc, tc, r_cap)
    Tc = local_thickness(Pc, Cc, Rc, np.full(len(Pc), coarse), tc, body=np.concatenate(Lc))
    P, N, L, S = [], [], [], []
    budget = []
    meshes = [fine_triangles(m) for m in meshes]
    for m in meshes:
        _, j = tc.query(m.triangles_center, workers=-1)
        budget.append(np.clip(Tc[j] / 7, fine, max(0.12, coarse)))
        if near is not None:
            d = cKDTree(near).query(m.triangles_center, distance_upper_bound=NEAR_MM, workers=-1)[0]
            budget[-1] = np.where(np.isfinite(d), budget[-1] / math.sqrt(NEAR_TIMES), budget[-1])
    tot = sum(float((m.area_faces / sp ** 2).sum()) for m, sp in zip(meshes, budget))
    k = math.sqrt(max(1.0, tot / max_points))
    for i, (m, sp) in enumerate(zip(meshes, budget)):
        p, n, si = _sample_mesh(m, sp * k, rng)
        P.append(p)
        N.append(n)
        S.append(si)
        L.append(np.full(len(p), i, np.int32))
    # finer samples where a ball is under the printer's feature, for free_hair alone: T lets the root of a hair borrow
    # the body's thickness, and the grades are calibrated on the sampling above, which stays as it is
    thin_at = np.flatnonzero(Rc < THRESHOLDS['print_min_feature']['fail'] / 2)
    thin_at = Pc[thin_at[_goes_round(Cc[thin_at], Nc[thin_at], THRESHOLDS['print_min_feature']['fail'])]]
    more = [], [], []
    if len(thin_at):
        hairlike = cKDTree(thin_at)
        for m, sp in zip(meshes, budget):
            near = np.flatnonzero((sp * k > 1.5 * fine) &
                                  (hairlike.query(m.triangles_center, workers=-1)[0] < SAMPLE_FACE_MM / 2))
            if len(near):
                for keep, got in zip(more, _sample_mesh(m.take(near), np.full(len(near), fine), rng)):
                    keep.append(got)
    P, N, S, L = np.concatenate(P), np.concatenate(N), np.concatenate(S), np.concatenate(L)
    # the per-body meshes (with trimesh's cached triangles, normals, centres: 1-2 GB on CB18's 4.2 M faces) are
    # not needed past sampling; their caches hold reference cycles, so they go only when collected (#376)
    del meshes, budget, m
    gc.collect()
    tree = cKDTree(P)
    # each ball starts at 3 x its nearest coarse ball + 0.5 mm instead of r_cap: the coarse (sparser) balls are
    # never smaller, so the shrink ends at the same ball (TAKIM 6 R: every radius equal), but the first k-NN query is
    # no longer from 3 mm out past a 0.25 mm sheet (2.7x faster, #368)
    start = np.minimum(r_cap, 3 * Rc[tc.query(P, workers=-1)[1]] + 0.5)
    A = S ** 2 * (area / float((S ** 2).sum()))   # area represented by each sample
    extra = tuple(np.concatenate(x) for x in more) if more[0] else None
    return {'P': P, 'N': N, 'L': L, 'S': S, 'A': A, 'tree': tree, 'area': area, 'extra': extra}, start


def _goes_round(C, N, limit, chunk=20_000):
    """Which of these thin medial centres have surface round them: among the normals of the samples whose centres lie
    within `limit`, at least three of the four quarters across. A sharp edge or a blade has two faces only."""
    from scipy.spatial import cKDTree
    out = np.zeros(len(C), bool)
    tree = cKDTree(C) if len(C) else None
    for a in range(0, len(C), chunk):
        near = tree.query_ball_point(C[a:a + chunk], limit, workers=-1)
        lens = np.fromiter(map(len, near), int, len(near))
        j = np.fromiter(itertools.chain.from_iterable(near), np.int64, int(lens.sum()))
        k = np.repeat(np.arange(len(near)), lens)
        M = np.stack([np.bincount(k, N[j, x] * N[j, y], len(near)) for x in range(3) for y in range(3)], 1)
        ways = np.linalg.eigh(M.reshape(-1, 3, 3))[1]
        du, dv = (N[j] * ways[k, :, 1]).sum(1), (N[j] * ways[k, :, 2]).sum(1)
        sides = np.zeros(len(near), int)
        np.bitwise_or.at(sides, k, 1 << ((du > 0) + 2 * (dv > 0)))
        out[a:a + chunk] = np.isin(sides, (7, 11, 13, 14, 15))
    return out


def thickness_field(bodies, fine=0.035, coarse=0.10, max_points=3_000_000, r_cap=3.0, seed=0, near=None):
    """`skin_samples` with the metal behind each of them: thickness T, medial radius R / centre C, and the sample whose
    ball sets the thickness (owner)."""
    F, start = skin_samples(bodies, fine, coarse, max_points, r_cap, seed, near)
    R, C = shrinking_ball(F['P'], F['N'], F['tree'], start)
    T, owner = local_thickness(F['P'], C, R, F['S'], F['tree'], return_owner=True, body=F['L'])
    F = {**F, 'T': T, 'R': R, 'C': C, 'owner': owner}
    return {**F, 'hair': _hair_field(F, F.pop('extra'), r_cap)}


def _hair_field(F, extra, r_cap):
    """F with the extra fine samples, as `free_hair` reads it."""
    from scipy.spatial import cKDTree
    if extra is None:
        return {k: F[k] for k in ('P', 'N', 'S', 'R', 'C', 'tree')}
    p, n, s = extra
    P, N = np.concatenate([F['P'], p]), np.concatenate([F['N'], n])
    tree = cKDTree(P)
    R = np.concatenate([F['R'], np.full(len(p), r_cap)])
    R, C = shrinking_ball(P, N, tree, R, only=np.arange(len(F['P']), len(P)))
    return {'P': P, 'N': N, 'S': np.concatenate([F['S'], s]), 'R': R, 'C': C, 'tree': tree}


def _shrink_step(P, N, tree, r, act, k):
    """One shrinking-ball step for the samples act: their new radius (inf where no sample is inside)."""
    n = len(P)
    p, nn = P[act], N[act]
    c = p - nn * r[act, None]
    d, j = tree.query(c, k=k, workers=1)
    j = np.minimum(j, n - 1)
    q = P[j]                                   # (m,k,3)
    pq = p[:, None, :] - q
    den = 2 * np.einsum('mj,mkj->mk', nn, pq)
    num = np.einsum('mkj,mkj->mk', pq, pq)
    inside = (d < r[act, None] * (1 - 1e-9)) & (j != act[:, None]) & (den > 1e-15)
    return np.where(inside, num / np.where(den > 1e-15, den, 1.0), np.inf).min(1)


def shrinking_ball(P, N, tree, r0, max_iter=40, k=8, chunk=100_000, only=None):
    """Largest empty ball tangent at each sample (centre = p - r n), Ma et al. 2012, taking the tightest of the
    k nearest samples to the current centre each step. r0: the start radius, one or per sample; only: the samples to
    shrink, the others keep r0. Returns radii and centres. Each step runs in chunks on every core: a sample's step reads only its own radius, so the result is
    the same as one pass (the single-threaded numpy half of it was 19 of EE1's 31 s, #368)."""
    from concurrent.futures import ThreadPoolExecutor
    n = len(P)
    r = np.broadcast_to(np.asarray(r0, float), (n,)).copy()
    active = np.arange(n) if only is None else only
    with ThreadPoolExecutor(os.cpu_count() or 1) as ex:
        for _ in range(max_iter):
            if not len(active):
                break
            parts = [active[a:a + chunk] for a in range(0, len(active), chunk)]
            rn = np.concatenate(list(ex.map(lambda act: _shrink_step(P, N, tree, r, act, k), parts)))
            upd = rn < r[active]
            r[active[upd]] = rn[upd]
            active = active[upd]
    return r, P - N * r[:, None]


def _unique_rows_first(K):
    """np.unique(K, axis=0, return_index=True)[1] for an integer matrix: the first row of each distinct row, in the
    rows' lexicographic order, through one mixed-radix int64 key (a row-wise unique on 3 M rows took 4 s, #368)."""
    K = np.asarray(K, np.int64)
    K = K - K.min(0)
    dims = K.max(0) + 1
    if float(np.prod(dims.astype(float))) >= 2.0 ** 62:
        return np.unique(K, axis=0, return_index=True)[1]
    key = K[:, 0].copy()
    for c in range(1, K.shape[1]):
        key = key * dims[c] + K[:, c]
    return np.unique(key, return_index=True)[1]


BALL_HITS = 4_000_000       # samples in one batch of balls: each is a Python int until it is counted, about 40 bytes


def _ball_batches(tree, centres, radii):
    """Slices of the balls that hold at most BALL_HITS samples together. By number of balls alone one batch of a big finely
    sampled piece filled 8 GB: a 3 mm ball holds thousands of samples where a wire's holds twenty."""
    held = np.cumsum(tree.query_ball_point(centres, radii, workers=-1, return_length=True))
    a = 0
    while a < len(held):
        b = max(a + 1, int(np.searchsorted(held, (held[a - 1] if a else 0) + BALL_HITS, side='right')))
        yield slice(a, b)
        a = b


def local_thickness(P, C, R, spacing, tree=None, return_owner=False, body=None):
    """Section thickness at each sample = 2 × the largest medial ball whose surface passes within
    δ = min(0.5 r, 0.25) of the sample. δ lets edge rounds and square corners read the thickness of the section
    they belong to; capping it at 0.25 keeps a thin neck next to a thick mass thin.
    body: a label per sample; a ball then counts only for samples of its own body, so a thin casting does not read its
    thick neighbour's metal across the play between them."""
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
    first = _unique_rows_first(k)
    sel = order[np.sort(first)]
    sel = sel[R[sel] > 0.6 * spacing[sel]]
    rad = R[sel] + np.minimum(0.5 * R[sel], 0.25)
    for batch in _ball_batches(tree, C[sel], rad):
        idx = tree.query_ball_point(C[sel[batch]], rad[batch], workers=-1)
        lens = np.fromiter((len(j) for j in idx), int, len(idx))
        if not lens.sum():
            continue
        js = np.fromiter(itertools.chain.from_iterable(idx), np.int64, int(lens.sum()))
        bi = np.repeat(sel[batch], lens)
        if body is not None:
            own = body[js] == body[bi]
            js, bi = js[own], bi[own]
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
    first = _unique_rows_first(np.floor(C[good] / 0.08).astype(np.int64))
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
            # a lump (1/6) turns into a bar gradually, over e1 0.75..1.25 of the threshold: with a hard switch a 3.6 mm
            # disc, whose window stops at 2 mm, flipped with the sampling and its feeder count went 6..18
            z = min(max((e1 / max(0.5, t) - 0.75) / 0.5, 0.0), 1.0)
            k_sub[a + i] = z * w_ / (2 * (t + w_)) + (1 - z) / 6
            if e1 < max(0.5, t):
                cls_sub[a + i] = 2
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
    i = np.repeat(np.arange(len(P), dtype=np.int32), k)        # 32 bits: 33 M edges of a big piece are 1 GB in 64
    j, d = j[:, 1:].astype(np.int32).ravel(), d[:, 1:].ravel()
    ok = (j < len(P))
    i, j, d = i[ok], j[ok], d[ok]

    def keep(a):    # in 2 M-edge chunks on every core: 11 s single-threaded on 33 M edges, 1.3 s so (#368)
        b = slice(a, a + 2_000_000)
        ib, jb = i[b], j[b]
        return (L[ib] == L[jb]) & (d[b] <= 3 * np.maximum(S[ib], S[jb])) & (np.einsum('ij,ij->i', N[ib], N[jb]) > -0.3)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(os.cpu_count() or 1) as ex:
        ok = np.concatenate(list(ex.map(keep, range(0, len(i), 2_000_000)))) if len(i) else np.zeros(0, bool)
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
    d = {'centre': (np.round(p.mean(0), 2) + 0.0).tolist(), 'bbox_min': np.round(p.min(0), 2).tolist(),
         'bbox_max': np.round(p.max(0), 2).tolist(), 'area_mm2': round(float(F['A'][sel].sum()), 3)}
    if extra:
        d.update(extra)
    return d


def _verdict(*vs):
    order = {'pass': 0, 'warn': 1, 'fail': 2}
    return max(vs, key=lambda v: order[v]) if vs else 'pass'


def _ref(e):
    return f"{e['file']} {e['value']}" if e else None


def proven_min(key, design_fail):
    """(fail floor, proven entry) for a 'thinner is worse' feature: the lower of the design floor and the
    thinnest proven value minus PROVEN_MARGIN."""
    e = PROVEN.get(key)
    if not e:
        return design_fail, None
    return min(design_fail, round(e['value'] * (1 - PROVEN_MARGIN), 4)), e


def proven_max(key, design_limit):
    """(fail limit, proven entry) for a 'larger is worse' feature."""
    e = PROVEN.get(key)
    if not e:
        return design_limit, None
    return max(design_limit, e['value'] * (1 + PROVEN_MARGIN)), e


def grade_patch(check, cls_name, role, t, area):
    """Level of a patch below the design fail floor of its class. check: 'thickness' or 'print'.
    Returns (level, kind, proven reference or None). kind: 'bridge', 'web' or 'tip'."""
    if role == 'bridge':
        kind = 'bridge'
    elif area >= LARGE_WEB_MM2:
        kind = 'web'
    else:
        return 'warn', 'tip', None          # a small dead end only risks its own last fraction of a mm
    e_t = PROVEN.get(f'{check}.{kind}_t.{cls_name}')
    if not e_t and cls_name in THIN_SECTION:
        # the medial classifier flickers between wire and plate on thin flat ribbons (calibration §2.5, §2.8),
        # so a thin section without its own proven entry is held to the closest proven thin-section class
        alt = [c for c in THIN_SECTION if PROVEN.get(f'{check}.{kind}_t.{c}')]
        if alt:
            c = min(alt, key=lambda c: PROVEN[f'{check}.{kind}_t.{c}']['value'])
            e_t = PROVEN[f'{check}.{kind}_t.{c}']
    if not e_t:
        return 'fail', kind, None           # no proven file has this feature below the design floor
    # thickness only: a patch's area depends on how neighbouring thin spots connect, which any remesh changes
    # (repair merges EE's 13 mm2 scallop webs into 32 mm2 patches), so it is reported, not graded
    return ('warn' if t >= e_t['value'] * (1 - PROVEN_MARGIN) else 'fail'), kind, e_t


def _extreme(d, key, value, mode):
    if value is None:
        return
    if key not in d or (value < d[key] if mode == 'min' else value > d[key]):
        d[key] = value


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


def _patch_reasons(locs):
    """One reason per class and kind of sub-floor web/bridge: failing, or within the proven range of a named file."""
    out = []
    for c in CLASS_NAMES:
        for kind in ('web', 'bridge'):
            ls = [l for l in locs if l.get('kind') == kind and l['class'] == c]
            if not ls:
                continue
            bad = [l for l in ls if l['level'] == 'fail']
            l0 = (bad or ls)[0]
            if bad:
                why = (f"beyond every proven file (thinnest proven {kind}: {l0['proven_ref']})" if l0['proven_ref']
                       else f'no proven file has a {c} {kind} below {THRESHOLDS[c]["fail"]}')
                out.append(f"{len(bad)} {c} {kind}s fail, thinnest {l0['thickness_mm']} mm: {why}")
            else:
                out.append(f"{len(ls)} {c} {kind}s below {THRESHOLDS[c]['fail']} (min {l0['thickness_mm']} mm), "
                           f"within the proven range of {l0['proven_ref']}")
    return out


def _shank_grade(t):
    floor, ref = proven_min('thickness.shank_solid', THRESHOLDS['shank']['fail'])
    return ('fail' if t < floor else ('warn' if t < THRESHOLDS['shank']['warn'] else 'pass')), floor, ref


# casting_rules.csv cast.wall.abs_min (cook_claw the same): the thinnest a casting service takes. The designer files go
# down to 0.18 mm, so this is told, never failed (metals_casting/README.md: designer gauges win, flagged RISKY)
SERVICE_WALL_MM = 0.5
TRUE_WALL_MM, TRUE_WALL_DEG, TRUE_JOIN_MM = 0.25, 20.0, 0.15                            # true_walls
RIM_WALL_MM, WALL_SUM_MM2, WALL_TOL_MM = 0.20, 0.25, 0.005                             # judge_true_walls
LEDGE_PLACES = 400          # _ledge looks from this many places, evenly over the samples
LEDGE_SHARE = 0.95           # ... and a step as high as it is thick is a wall already (test_wall_seeds: .20 high, .20 thick)
TRUE_STEP_MM, TRUE_MAX_POINTS, _BIN_DEG = 0.05, 2_000_000, 28.0                          # wall_field


TIP_LONG_MM = 1.0             # a thin place shorter than this is told as a tip (ours)
TOLD_PER_KIND = 12


def place_kind(F, sel, t: float) -> str:
    """'blade', 'bar' or 'tip', by the shape of the metal: the centres of the balls that set the thickness lie on a sheet
    in a blade or a thin wall, on a line in a bar or wire."""
    from scipy.spatial import cKDTree
    if np.ptp(F['P'][sel], axis=0).max() < TIP_LONG_MM:
        return 'tip'
    Q = F['C'][F['owner'][sel]]
    tree = cKDTree(Q)
    sheet = []
    for q in Q[::max(1, len(Q) // 300)]:
        near = Q[tree.query_ball_point(q, 1.5 * t)]
        if len(near) > 3:
            spread = np.linalg.eigvalsh(np.cov(near.T))
            sheet.append(spread[1] > 0.16 * spread[2])      # across its longest way it is more than 0.4 as wide
    return 'blade' if sheet and np.mean(sheet) > 0.5 else 'bar'


def patch_place(F, sel, t: float) -> np.ndarray:
    """Where to send a reader of a thin patch: the middle of its faces, if that lies in the wall. For a patch that goes
    round something (a rim about a seat) the middle is in the air: then its thin face nearest that middle."""
    P = F['P'][sel]
    middle = P.mean(0)
    if ((P - middle) ** 2).sum(1).min() <= t ** 2:
        return middle
    P = P[F['T'][sel] <= t + 1e-9] if (F['T'][sel] <= t + 1e-9).any() else P
    return P[np.argmin(((P - middle) ** 2).sum(1))]


def risky_walls(F, g) -> list[str]:
    """The places under the thinnest wall a casting service takes: how many and the thinnest, then each kind with its
    places, blades first, thinnest first."""
    patches = thin_patches(F, g, np.full(len(F['T']), SERVICE_WALL_MM))
    if not patches:
        return []
    said = [f'RISKY: {len(patches)} patches under the {SERVICE_WALL_MM} mm a casting service takes '
            f'(cast.wall.abs_min), thinnest {min(t for _, t in patches):.2f} mm: the designer gauges allow it, '
            'the factory may refuse it']
    places = sorted((t, np.round(patch_place(F, sel, t), 2).tolist(), place_kind(F, sel, t)) for sel, t in patches)
    for kind in ('blade', 'bar', 'tip'):
        of = [f'{t:.2f} mm at {at}' for t, at, k in places if k == kind]
        if of:
            rest = f', and {len(of) - TOLD_PER_KIND} thicker ones' if len(of) > TOLD_PER_KIND else ''
            said.append(f'RISKY: {len(of)} {kind}{"s" if len(of) > 1 else ""}, thinnest first: '
                        + ', '.join(of[:TOLD_PER_KIND]) + rest)
    return said


MIN_OPENING_MM = 0.4          # casting_rules.csv cast.hole.min_stuller: a narrower opening fills in the casting
GAP_SAMPLES = 300_000         # surface samples looked outward from, spread evenly over a large piece


def narrow_gaps(F, solid=None) -> list[str]:
    """Where two faces of one casting stand closer than MIN_OPENING_MM: the empty ball on the outside of a sample is
    that small and touches a face turned the other way, or (solid given) the sample's own normal meets such a face that
    close: a hole under 0.2 mm has too few samples to find each other. Told, not failed: an engraved line may be meant."""
    every = max(1, len(F['P']) // GAP_SAMPLES)
    at = np.arange(0, len(F['P']), every)
    P, N = F['P'], F['N']
    R, C = shrinking_ball(P, -N, F['tree'], MIN_OPENING_MM)
    at = at[2 * R[at] < MIN_OPENING_MM]
    if not len(at):
        return []
    d, near = F['tree'].query(C[at], k=16, workers=-1)
    facing = (np.einsum('ijk,ik->ij', N[near], N[at]) < -0.9) & (F['L'][near] == F['L'][at, None]) \
        & (d < 1.1 * R[at, None] + 0.02)
    found = facing.any(1)
    if solid is not None:
        for i in np.flatnonzero(~found):
            a = P[at[i]] + 1e-3 * N[at[i]]
            hit = solid.ray_cast(tuple(a), tuple(a + MIN_OPENING_MM * N[at[i]]))
            found[i] = bool(hit) and float(np.dot(hit[0].normal, N[at[i]])) < -0.9
    at = at[found]
    area = float(F['A'][at].sum()) * every
    if area < MIN_PATCH_AREA:
        return []
    return [f'narrow gap: {area:.1f} mm2 of faces stand under {MIN_OPENING_MM} mm apart (cast.hole.min_stuller), '
            f'narrowest {2 * float(np.percentile(R[at], 5)):.2f} mm: it may fill in the casting']


def _reach(R, limit):
    """How far from a medial centre the surface round it is looked for: its own ball and a little, so that the face of
    the body a hair stands on does not outweigh the hair."""
    return np.minimum(1.8 * R + .02, limit)


def _section(F, c, limit, reach):
    """(axis, diameter) of the metal round centre c, cut across: its connected samples in a slab; None when they reach
    further than `limit` across (a blade, a strand against its neighbour, a hair on a surface) or do not go round."""
    P, N, S, tree = F['P'], F['N'], F['S'], F['tree']
    near = np.asarray(tree.query_ball_point(c, reach), int)
    if len(near) < 4:
        return None
    turn, ways = np.linalg.eigh(N[near].T @ N[near])
    if turn[1] < .2 * turn.sum():       # faces back to back and no more: a sheet or an edge, with no axis to cut across
        return None
    axis = ways[:, 0]                   # the way the surface does not turn
    u = np.cross(axis, np.eye(3)[np.argmin(np.abs(axis))])
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    flat = np.stack([u, v])
    d = P[near] - c
    ring = near[np.abs(d @ axis) <= S[near]]
    if not len(ring):
        return None
    seen = {int(ring[np.argmin(np.linalg.norm((P[ring] - c) @ flat.T, axis=1))])}
    todo = [(0.0, i) for i in seen]
    while todo:         # the farthest out first: what runs on past `limit` is then refused in a few steps
        i = heapq.heappop(todo)[1]
        # generous reach: a chain broken by sparse samples would cut a blade's tip off and call it a wire
        for j in tree.query_ball_point(P[i], 2.5 * S[i]):
            # never wider than the floor: a coarsely sampled body would reach up a short hair and widen its root
            if j in seen or abs((P[j] - c) @ axis) > min(1.5 * max(S[i], S[j]), limit / 2):
                continue
            out = float(np.linalg.norm((P[j] - c) @ flat.T))
            if out > limit:
                return None
            seen.add(j)
            heapq.heappush(todo, (-out, j))
    q = (P[list(seen)] - c) @ flat.T
    a = np.linspace(0, np.pi, 8, endpoint=False)
    width = np.ptp(q @ np.stack([np.cos(a), np.sin(a)]), axis=0).max()
    round_ = np.arctan2(q[:, 1] - q[:, 1].mean(), q[:, 0] - q[:, 0].mean())
    if width >= limit or len(np.unique(np.floor(round_ / (np.pi / 2)))) < 4:
        return None
    return axis, float(width)


def _surrounded(F, at, limit, chunk=20_000):
    """Which of the samples `at` could be a free piece's: the surface by its medial centre turns two ways and lies on
    all four sides of it. `_section` asks the same of one centre at a time and then walks it; this is the quick no."""
    keep = np.zeros(len(at), bool)
    for a in range(0, len(at), chunk):
        c = F['C'][at[a:a + chunk]]
        near = F['tree'].query_ball_point(c, _reach(F['R'][at[a:a + chunk]], limit), workers=-1)
        lens = np.fromiter(map(len, near), int, len(near))
        j = np.fromiter(itertools.chain.from_iterable(near), np.int64, int(lens.sum()))
        k = np.repeat(np.arange(len(c)), lens)
        N = F['N'][j]
        M = np.stack([np.bincount(k, N[:, x] * N[:, y], len(c)) for x in range(3) for y in range(3)], 1)
        turn, ways = np.linalg.eigh(M.reshape(-1, 3, 3))
        axis, u, v = ways[:, :, 0], ways[:, :, 1], ways[:, :, 2]
        d = F['P'][j] - c[k]
        slab = np.abs((d * axis[k]).sum(1)) <= np.minimum(1.5 * F['S'][j], limit / 2)
        side = ((d * u[k]).sum(1) > 0) + 2 * ((d * v[k]).sum(1) > 0)
        sides = np.zeros(len(c), int)
        np.bitwise_or.at(sides, k[slab], 1 << side[slab])
        keep[a:a + chunk] = (turn[:, 1] >= .2 * turn.sum(1)) & (sides == 15)
    return keep


def free_hair(F, limit):
    """[(points, mm)]: metal standing free that is under `limit` both ways across, over at least three times that
    thickness; one or both ends may be held."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    P_ = F['P']
    thin = np.flatnonzero(F['R'] < limit / 2)
    if not len(thin):
        return []
    _, first = np.unique(np.floor(F['C'][thin] / (limit / 3)).astype(np.int64), axis=0, return_index=True)
    at, wide = [], []
    stations = thin[np.sort(first)]
    for i in stations[_surrounded(F, stations, limit)]:
        got = _section(F, F['C'][i], limit, _reach(F['R'][i], limit))
        if got:
            at.append(int(i))
            wide.append(got[1])
    if not at:
        return []
    at, wide = np.asarray(at), np.asarray(wide)
    C = F['C'][at]
    pairs = cKDTree(C).query_pairs(limit, output_type='ndarray')
    joined = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(at), len(at)))
    _, label = connected_components(joined, directed=False)
    out = []
    for k in range(label.max() + 1):
        m = label == k
        mm = float(np.median(wide[m]))
        along = np.linalg.svd(C[m] - C[m].mean(0), full_matrices=False)[2][0] if m.sum() > 1 else np.zeros(3)
        if np.ptp(C[m] @ along) + mm >= 3 * mm:      # the metal reaches half its thickness past the end stations
            out.append((P_[at[m]], mm))
    return out


PAIRS_AT_ONCE = 2_000_000   # ray and triangle pairs one batch holds: finely cut metal has over a thousand a sample


def _batches(count, chunk):
    """Where to cut samples into batches: none longer than `chunk`, none with more than PAIRS_AT_ONCE pairs beside the
    last sample's own. count: the pairs of each sample."""
    run = np.cumsum(count)
    by_pairs = np.searchsorted(run, np.arange(PAIRS_AT_ONCE, run[-1], PAIRS_AT_ONCE))
    return np.union1d(by_pairs, np.arange(chunk, len(count), chunk))


def through(bodies, F, limit, cos=-0.9, chunk=50_000, facing=None):
    """The metal straight behind each sample: the distance along its inward normal to a face turned the other way;
    inf where none is within `limit`. Exact on the triangles, so it does not depend on how densely they were sampled.
    `facing`: an array to fill with the cosine between the sample's normal and that of the face found."""
    from scipy.spatial import cKDTree
    P, N, L = F['P'], F['N'], F['L']
    out = np.full(len(P), np.inf)
    for b, body in enumerate(bodies):
        idx = np.flatnonzero(L == b)
        if not len(idx):
            continue
        tri, fn = fine_triangles(_to_trimesh(body))
        centre = tri.mean(1)
        rad = np.linalg.norm(tri - centre[:, None], axis=2).max(1)
        low = -1.0
        for high in (0.04, 0.08, 0.13, np.inf):     # triangles by size: one large one must not widen every search
            sub = np.flatnonzero((rad > low) & (rad <= high))
            low = high
            if not len(sub):
                continue
            tree, reach = cKDTree(centre[sub]), float(rad[sub].max())
            wide = limit / 2 + reach + 1e-3
            count = tree.query_ball_point(P[idx] - N[idx] * (limit / 2), wide, return_length=True, workers=-1)
            for s in np.split(idx, _batches(count, chunk)):
                near = tree.query_ball_point(P[s] - N[s] * (limit / 2), wide, workers=-1)
                lens = np.fromiter(map(len, near), int, len(near))
                f = sub[np.fromiter(itertools.chain.from_iterable(near), np.int64, int(lens.sum()))]
                k = np.repeat(np.arange(len(s)), lens)
                keep = np.einsum('ij,ij->i', fn[f], N[s][k]) < cos
                f, k = f[keep], k[keep]
                o, d = P[s][k], -N[s][k]
                e1, e2 = tri[f, 1] - tri[f, 0], tri[f, 2] - tri[f, 0]
                h = np.cross(d, e2)
                det = np.einsum('ij,ij->i', e1, h)
                ok = np.abs(det) > 1e-14
                inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
                sv = o - tri[f, 0]
                u = np.einsum('ij,ij->i', sv, h) * inv
                q = np.cross(sv, e1)
                v = np.einsum('ij,ij->i', d, q) * inv
                dist = np.einsum('ij,ij->i', e2, q) * inv
                hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (dist > 1e-4) & (dist < limit)
                best = out[s]
                np.minimum.at(best, k[hit], dist[hit])
                out[s] = best
                if facing is not None:
                    won = np.flatnonzero(hit)[dist[hit] == best[k[hit]]]
                    facing[s[k[won]]] = np.einsum('ij,ij->i', fn[f[won]], N[s][k[won]])
    return out


def _even_walls(bodies, F, limit=THIN_WALL_MM, min_area=THIN_WALL_MM2, t=None):
    """[(samples, mm)]: places where the metal is a wall of even thickness under `limit` over at least `min_area`.
    Even: within WALL_EVEN_MM over WALL_NEAR, so the taper of a knife edge or a pointed tip is not one (those are
    graded as tips)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    P, N, L, A = F['P'], F['N'], F['L'], F['A']
    t = through(bodies, F, limit + 0.05) if t is None else t
    thin = np.flatnonzero((t < limit) & (t >= SEAM_MM))
    if not len(thin):
        return []
    low, high, seen = t[thin].copy(), t[thin].copy(), np.zeros(len(thin), int)
    for a in range(0, len(thin), 20_000):
        s = thin[a:a + 20_000]
        near = F['tree'].query_ball_point(P[s], WALL_NEAR, workers=-1)
        lens = np.fromiter(map(len, near), int, len(near))
        j = np.fromiter(itertools.chain.from_iterable(near), np.int64, int(lens.sum()))
        k = np.repeat(np.arange(len(s)), lens)
        same = (L[j] == L[s][k]) & (np.einsum('ij,ij->i', N[j], N[s][k]) > 0.9) & (j != s[k]) & (t[j] < limit + 0.05)
        j, k = j[same], k[same]
        np.minimum.at(low, a + k, t[j])
        np.maximum.at(high, a + k, t[j])
        seen[a:a + len(s)] += np.bincount(k, minlength=len(s))
    sel = thin[(seen >= 2) & (high - low <= WALL_EVEN_MM)]
    if not len(sel):
        return []
    pairs = cKDTree(P[sel]).query_pairs(1.5 * WALL_NEAR, output_type='ndarray')
    i, j = sel[pairs[:, 0]], sel[pairs[:, 1]]
    pairs = pairs[(L[i] == L[j]) & (np.einsum('ij,ij->i', N[i], N[j]) > 0.7)]       # one face, not across the wall
    joined = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(sel), len(sel)))
    _, label = connected_components(joined, directed=False)
    area = np.bincount(label, weights=A[sel])
    return [(sel[label == c], float(np.median(t[sel[label == c]]))) for c in np.flatnonzero(area >= min_area)]


def caster_walls(bodies, F):
    """{'places': n, 'thinnest': up to three (mm, [x, y, z])}: the walls under CASTER_WALL_MM, thinnest first. A place is
    a run of wall patches that touch (both faces, and the pieces a face was split into), not one patch."""
    from scipy import ndimage
    # the reading on F's own samples only: `thin_walls` resamples every thin place 0.025 mm apart, which at this limit took
    # 92 s and more than the machine's memory on a ring. A remark can do without it
    # in small batches: a 0.85 mm reach holds thousands of faces on a finely meshed piece, and 50,000 samples at once
    # took over 13 GB (bench/part_library/test_rope.py). The answers are the same at any batch size
    t = through(bodies, F, CASTER_WALL_MM + 0.05, chunk=2_000)
    found = _even_walls(bodies, F, CASTER_WALL_MM, MIN_PATCH_AREA, t=t)
    if not found:
        return {'places': 0, 'thinnest': []}
    cells = [np.floor(F['P'][samples] / CASTER_JOIN_MM).astype(int) for samples, _ in found]
    low = np.min([c.min(0) for c in cells], 0)
    grid = np.zeros(np.max([c.max(0) for c in cells], 0) - low + 1, bool)
    for c in cells:
        grid[tuple((c - low).T)] = True
    label, n = ndimage.label(grid, np.ones((3, 3, 3)))
    thinnest = {}
    for (samples, mm), c in zip(found, cells):
        place = label[tuple(c[0] - low)]
        if place not in thinnest or mm < thinnest[place][0]:
            thinnest[place] = (mm, samples)
    out = []
    for mm, samples in sorted(thinnest.values(), key=lambda w: w[0])[:3]:
        P = F['P'][samples]
        at = P[np.argmin(((P - P.mean(0)) ** 2).sum(1))]           # a sample of the wall, not a point in the air
        out.append((round(mm, 2), np.round(at, 2).tolist()))
    return {'places': n, 'thinnest': out}


def caster_lines(rep):
    """The one line on the sheet for the caster, or none."""
    walls = rep.get('checks', {}).get('thickness', {}).get('caster_walls')
    if not walls or not walls['places']:
        return []
    said = '; '.join(f'{mm:.2f} mm at ({x:g}, {y:g}, {z:g})' for mm, (x, y, z) in walls['thinnest'])
    more = walls['places'] - len(walls['thinnest'])
    return [f'walls under {CASTER_WALL_MM:g} mm, ask the caster or cast a test coupon (printed or injected wax; a remark, '
            f'not a refusal): {said}' + (f'; and {more} more places' if more else '')]
def paper_skins(bodies, F) -> list[str]:
    """Places where the metal behind a face is thinner than a seam (SEAM_MM). `thin_walls` leaves those out, as two
    surfaces that only meet, and the feather check wants a wedge 1 mm long: a ring of paper 0.5 mm across round the foot
    of a dome passed both. Told, not failed, by how the two faces stand: within FILM_DEG of parallel a film or a flap,
    to be mended or accepted by a judge; steeper, the last of an edge that was drawn."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    facing = np.zeros(len(F['P']))
    t = through(bodies, F, SEAM_MM, facing=facing)
    thin = np.flatnonzero(t < SEAM_MM)
    if not len(thin):
        return []
    P = F['P'][thin]
    pairs = cKDTree(P).query_pairs(3 * WALL_NEAR, output_type='ndarray')
    joined = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(P), len(P)))
    label = connected_components(joined, directed=False)[1]
    area = np.bincount(label, weights=F['A'][thin])
    places = sorted(((area[c], thin[label == c]) for c in np.flatnonzero(area >= PAPER_MM2)), key=lambda p: -p[0])
    angle = np.degrees(np.arccos(np.clip(-facing, -1.0, 1.0)))
    film = [p for p in places if np.median(angle[p[1]]) <= FILM_DEG]
    edge = [p for p in places if np.median(angle[p[1]]) > FILM_DEG]

    def where(found) -> str:
        first = found[0][1]
        return (f'under {SEAM_MM} mm at {len(found)} place{"s" if len(found) > 1 else ""}, the largest '
                f'{found[0][0]:.2f} mm2 of faces, {float(np.median(t[first])):.3f} mm thick, at '
                f'{np.round(patch_place(F, first, SEAM_MM), 2).tolist()}')

    said = []
    if film:
        said.append(f'RISKY: film or flap, metal {where(film)} (faces within {FILM_DEG:.0f} degrees of parallel): mend '
                    'it, or a judge measures and accepts it before the piece is recorded')
    if edge:
        said.append(f'drawn edge: metal {where(edge)}')
    return said


def _facing_walls(bodies, F, limit, min_area):
    """[(samples of F, mm)]: `_face_patches` whose two faces are within WALL_SLOPE of parallel: a wall."""
    return [(p['idx'], p['mm']) for p in _face_patches(bodies, F, limit, min_area, [(0.0, _wall_deg())])[0]]


def _wall_deg():
    return float(np.degrees(np.arctan(WALL_SLOPE)))


def _face_patches(bodies, F, limit, min_area, bands, across=None):
    """For each (from_deg, to_deg) of `bands`, the patches under `limit` whose face and the face behind meet at that
    angle (25 degrees at most: `through`), read off the two faces themselves: {idx: the samples of F there, at, mm:
    typical thickness, deg: typical angle, long: longest extent}. The area is measured on samples of its own,
    WALL_SPACING apart wherever F saw something thin: F's are too far apart on a large piece, and the same solid was
    refused or passed as they happened to fall. Sampled and measured once, whatever the number of bands."""
    import trimesh
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    nothing = [[] for _ in bands]
    near = np.flatnonzero((through(bodies, F, limit + 0.05) if across is None else across) < limit + 0.05)
    if not len(near):
        return nothing
    parts, total = [], 0.0
    for b, body in enumerate(bodies):
        mine = near[F['L'][near] == b]
        if not len(mine):
            continue
        m = fine_triangles(_to_trimesh(body))
        centre = m.triangles_center
        rad = np.linalg.norm(m.triangles - centre[:, None], axis=2).max(1)
        keep = np.flatnonzero(cKDTree(F['P'][mine]).query(centre, workers=-1)[0] <= WALL_REACH + rad)
        part = trimesh.Trimesh(m.triangles[keep].reshape(-1, 3), np.arange(3 * len(keep)).reshape(-1, 3),
                               face_normals=m.face_normals[keep], process=False)
        parts.append((b, part))
        total += float(part.area)
    if not parts:
        return nothing
    each = max(WALL_SPACING ** 2, total / 600_000)
    P, N, L = [], [], []
    for b, part in parts:
        points, face = trimesh.sample.sample_surface(part, max(1, int(part.area / each)), seed=0)
        P.append(np.asarray(points))
        N.append(np.asarray(part.face_normals)[face])
        L.append(np.full(len(face), b))
    P, N, L = np.concatenate(P), np.concatenate(N), np.concatenate(L)
    facing = np.zeros(len(P))
    t = through(bodies, {'P': P, 'N': N, 'L': L}, limit + 0.05, facing=facing)
    angle = np.degrees(np.arccos(np.clip(-facing, -1.0, 1.0)))
    found = []
    for from_deg, to_deg in bands:
        found.append([])
        sel = np.flatnonzero((t < limit) & (t >= SEAM_MM) & (angle >= from_deg) & (angle <= to_deg))
        if not len(sel):
            continue
        pairs = cKDTree(P[sel]).query_pairs(2.5 * np.sqrt(each), output_type='ndarray')
        i, j = sel[pairs[:, 0]], sel[pairs[:, 1]]
        pairs = pairs[(L[i] == L[j]) & (np.einsum('ij,ij->i', N[i], N[j]) > 0.7)]   # one face, not across the wall
        joined = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(sel), len(sel)))
        _, label = connected_components(joined, directed=False)
        area = np.bincount(label) * total / len(P)
        for c in np.flatnonzero(area >= min_area):
            patch = sel[label == c]
            u = P[patch] - P[patch].mean(0)
            along = np.linalg.svd(u, full_matrices=False)[2][0]
            found[-1].append({'idx': np.unique(F['tree'].query(P[patch], workers=-1)[1]), 'at': P[patch].mean(0),
                              'mm': float(np.median(t[patch])), 'deg': float(np.median(angle[patch])),
                              'long': float(np.ptp(u @ along))})
    return found


def thin_walls(bodies, F, limit=THIN_WALL_MM, min_area=THIN_WALL_MM2):
    """[(samples of F, mm)]: places where the metal is a wall under `limit` over at least `min_area`."""
    return walls_and_tapers(bodies, F, limit, min_area)[0]


def walls_and_tapers(bodies, F, limit=THIN_WALL_MM, min_area=THIN_WALL_MM2, across=None):
    """(walls, tapers), read in one pass over one field.
    walls: [(samples of F, mm)]. Two readings, and either refuses: the thickness holding still over F's own samples
    (`_even_walls`: reaches blades that taper up to about 15 degrees, but hangs on where the samples fell), and the two
    faces themselves on samples of their own (`_face_patches`: a true wall is found however the solid was meshed).
    tapers: [{at, mm, deg, long}], thinnest first: edges tapering between a wall's angle and TAPER_DEG that run under
    `limit` for more than TAPER_LONG_MM and are no wall. Told, never refused. `limit` for a taper and TAPER_DEG are our
    judgement, no source (knowledge/open_questions.yaml: the thinnest tapered edge that fills)."""
    walls = _even_walls(bodies, F, limit, min_area, across)
    seen = set(np.concatenate([sel for sel, _ in walls]).tolist()) if walls else set()
    flat, sloped = _face_patches(bodies, F, limit, min_area, [(0.0, _wall_deg()), (_wall_deg(), TAPER_DEG)], across)
    walls = walls + [(p['idx'], p['mm']) for p in flat if seen.isdisjoint(p['idx'].tolist())]
    refused = set(np.concatenate([sel for sel, _ in walls]).tolist()) if walls else set()
    tapers = [{'at': [round(float(v), 3) for v in p['at']], 'mm': p['mm'], 'deg': p['deg'], 'long': p['long']}
              for p in sloped if p['long'] > TAPER_LONG_MM and refused.isdisjoint(p['idx'].tolist())]
    return walls, sorted(tapers, key=lambda p: p['mm'])


def thin_tapers(tris):
    """`walls_and_tapers`' tapers of bare triangles. A sign-off takes them from `analyse`'s report instead."""
    prep, bodies, _ = _read_solid(np.asarray(tris), 1.0, None, False, False)
    return walls_and_tapers(bodies, thickness_field(bodies))[1] if prep['ok'] else []


def check_thickness(F, g, cls, prongs, shank, walls=(), designer_file=False):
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
    locs, n_fail, in_fail, ext, reasons = [], 0, np.zeros(len(T), bool), {}, []
    for sel, v_ in fails:
        c = CLASS_NAMES[np.bincount(cls[sel], minlength=5).argmax()]
        role, cut = patch_role(F, sel)
        area = float(F['A'][sel].sum())
        # a thin bridge starves everything beyond it; a large thin web may not fill; a small thin tip or rim
        # (tapered tail, seat lip) only risks its own last fraction of a millimetre: cosmetic, warn.
        # Bridges and webs fail only beyond what a proven designer file has (grade_patch, PROVEN)
        level, kind, ref = grade_patch('thickness', c, role, v_, area)
        if kind != 'tip':
            _extreme(ext, f'{kind}_t.{c}', round(v_, 3), 'min')
        n_fail += level == 'fail'
        in_fail[sel] = True
        locs.append(_loc(F, sel, {'level': level, 'class': c, 'role': role, 'kind': kind,
                                  'thickness_mm': round(v_, 3), 'floor_mm': THRESHOLDS[c]['fail'],
                                  'below': 'fail floor', 'area_beyond_mm2': round(cut, 2),
                                  'proven_ref': _ref(ref)}))
    for sel, v_ in warns:
        if in_fail[sel].any():
            continue
        c = CLASS_NAMES[np.bincount(cls[sel], minlength=5).argmax()]
        locs.append(_loc(F, sel, {'level': 'warn', 'class': c, 'thickness_mm': round(v_, 3),
                                  'floor_mm': THRESHOLDS[c]['warn'], 'below': 'engine floor'}))
    floor = THRESHOLDS['print_min_feature']['fail']
    hair = free_hair(F['hair'], floor)
    for points, mm in hair:
        sel = np.unique(np.fromiter(itertools.chain.from_iterable(F['tree'].query_ball_point(points, floor)), np.int64))
        in_fail[sel] = True
        locs.append(_loc(F, sel, {'level': 'fail', 'class': CLASS_NAMES[np.bincount(cls[sel], minlength=5).argmax()],
                                  'kind': 'hair', 'thickness_mm': round(mm, 3), 'floor_mm': floor,
                                  'below': 'printer floor'}))
    if hair:
        n_fail += len(hair)
        reasons.append(f'{len(hair)} places of metal standing free under {floor} mm both ways across, thinnest '
                       f'{min(mm for _, mm in hair):.3f} mm: it will not print or cast')
    # a designer file's own walls of this kind are told, not refused: its geometry is proven in a factory's hands
    for sel, mm in walls:
        locs.append(_loc(F, sel, {'level': 'warn' if designer_file else 'fail',
                                  'class': CLASS_NAMES[np.bincount(cls[sel], minlength=5).argmax()], 'kind': 'wall',
                                  'thickness_mm': round(mm, 3), 'floor_mm': THIN_WALL_MM, 'below': 'printable wall'}))
    if walls:
        n_fail += 0 if designer_file else len(walls)
        reasons.append(f'{len(walls)} walls under {THIN_WALL_MM} mm, thinnest {min(mm for _, mm in walls):.3f} mm: '
                       + ('as a designer file carries them' if designer_file else 'under what a casting resin prints; not confirmed for wax'))
    locs.sort(key=lambda d: (d['level'] != 'fail', d['thickness_mm']))
    v = 'fail' if n_fail else ('warn' if locs else 'pass')
    reasons += _patch_reasons(locs)
    n_tips = sum(1 for l in locs if l.get('kind') == 'tip')
    if n_tips:
        reasons.append(f'{n_tips} small thin tips/rims (cosmetic)')
    n_eng = sum(1 for l in locs if l.get('below') == 'engine floor')
    if n_eng:
        reasons.append(f'{n_eng} patches under the engine floor, above the fail floor (designer gauges 0.18-0.25)')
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
            _extreme(ext, 'shank_solid', t, 'min')
            sh['verdict'], floor, ref = _shank_grade(t)
            sh['fail_floor_mm'], sh['proven_ref'] = floor, _ref(ref)
            if sh['verdict'] != 'pass':
                sel = np.flatnonzero(shank['_inner'])
                locs.insert(0, _loc(F, sel, {'level': sh['verdict'], 'class': 'shank', 'thickness_mm': t,
                                             'floor_mm': floor if sh['verdict'] == 'fail' else THRESHOLDS['shank']['warn'],
                                             'proven_ref': _ref(ref)}))
                reasons.insert(0, f"solid shank {t} mm < {THRESHOLDS['shank']['warn']}"
                               + (f' (thinnest proven: {_ref(ref)})' if ref else ''))
            v = _verdict(v, sh['verdict'])
        res['shank'] = sh
    res['verdict'] = v
    res['reasons'] = reasons
    res['extremes'] = ext
    res['locations'] = locs[:25]
    res['n_locations'] = len(locs)
    return res


def fill_length(t):
    """Fill distance a section of thickness t is trusted to run from a feeder. Calibrated on the designer sprue
    study (122: 0.27 lace, every point ≤ about 6 mm of flow from a feeder) and proportional to thickness above."""
    return np.maximum(6.0, 22.0 * t)


def _graph_edges(F, g):
    """The sample graph's edges (i < j, each once: g is symmetric), computed once per graph for the 9 flow grids."""
    c = F.get('_edges')
    if c is None or c[0] is not g:
        gi, gj = sp_triu_nonzero(g)
        F['_edges'] = c = (g, gi, gj)
    return c[1], c[2]


def sp_triu_nonzero(g):
    from scipy.sparse import triu
    u = triu(g, k=1).tocoo()
    nz = u.data != 0          # as g.nonzero(): an explicit zero (two samples at one point) is no edge
    return u.row[nz].astype(np.int64), u.col[nz].astype(np.int64)


def without_paper(F, g, across):
    """F and g for the flow and feeding sums: without the samples on skins under SEAM_MM (`paper_skins` tells them).
    across: `through` of every sample. Behind such a skin there is no metal to feed through, yet its balls find no face
    across and fill the hollow beside it: a .005 film read as a 3 mm rod mass in empty space and 21 abrupt steps."""
    from scipy.spatial import cKDTree
    keep = ~(across < SEAM_MM)
    if keep.all():
        return F, g
    G = {k: v[keep] for k, v in F.items() if isinstance(v, np.ndarray) and len(v) == len(keep)}
    G['tree'] = cKDTree(G['P'])
    G['T'], G['owner'] = local_thickness(G['P'], G['C'], G['R'], G['S'], G['tree'], return_owner=True, body=G['L'])
    g = g[keep][:, keep]
    G['cells'] = cell_graph(G, g)
    return G, g


def wall_field(bodies, thr, step=None):
    """The samples the judges' wall rule is read on, over every triangle that can have metal under `thr` behind it:
    {P, N, L, A, tree}. No random number is used: each such triangle is cut into equal ones of edge `step` or less
    and read at their middles, so one mesh gives one answer whatever seed drew the other samples, and a patch's area
    is short or over by no more than `step` along its border. None where no triangle has a face within `thr` behind."""
    from scipy.spatial import cKDTree
    step = step or TRUE_STEP_MM
    turned = np.cos(np.radians(TRUE_WALL_DEG))
    ways = np.array([d for d in itertools.product((-1, 0, 1), repeat=3) if any(d)], float)
    ways /= np.linalg.norm(ways, axis=1, keepdims=True)
    kept, total = [], 0.0
    for b, body in enumerate(bodies):
        m = fine_triangles(_to_trimesh(body))           # cut in four, a flat plate's needles took over 9 GB
        tri, fn = np.asarray(m.triangles), np.asarray(m.face_normals)
        del m
        centre = tri.mean(1)
        rad = np.linalg.norm(tri - centre[:, None], axis=2).max(1)
        # A face `d` behind a point of triangle k has its centre within rad_k + d + rad_j of k's. Which faces are near
        # is asked by direction: the 26 directions of a cube, and no normal lies further than _BIN_DEG from its own, so
        # a face turned within TRUE_WALL_DEG of k's back lies within both of the direction's back. It takes too many,
        # never too few; `through` then says which have metal behind them.
        big = float(rad.max())
        own = np.concatenate([(fn[a:a + 100_000] @ ways.T).argmax(1) for a in range(0, len(fn), 100_000)])   # not all at once
        near = np.zeros(len(tri), bool)
        for w in np.unique(own):
            mine = np.flatnonzero(own == w)
            back = np.flatnonzero(fn @ ways[w] <= -np.cos(np.radians(TRUE_WALL_DEG + _BIN_DEG)))
            if not len(back):
                continue
            far = cKDTree(centre[back]).query(centre[mine], distance_upper_bound=thr + float(rad[mine].max()) + big,
                                              workers=-1)[0]
            near[mine[far <= rad[mine] + thr + big]] = True
        if near.any():
            t = tri[near]
            kept.append((b, t, fn[near]))
            total += float(np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2)
    if not kept:
        return None
    step = max(step, math.sqrt(total / (0.4 * TRUE_MAX_POINTS)))
    P, N, L, A = [], [], [], []
    for b, t, n in kept:
        edge = np.max([np.linalg.norm(t[:, i] - t[:, i - 1], axis=1) for i in range(3)], axis=0)
        cuts = np.maximum(1, np.ceil(edge / step).astype(int))
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
        for k in np.unique(cuts):
            sel = np.flatnonzero(cuts == k)
            i, j = np.meshgrid(np.arange(k), np.arange(k), indexing='ij')
            up, down = (i + j) < k, (i + j) < k - 1
            uv = np.concatenate([np.column_stack([i[up] + 1 / 3, j[up] + 1 / 3]),
                                 np.column_stack([i[down] + 2 / 3, j[down] + 2 / 3])]) / k
            o, e1, e2 = t[sel, 0], t[sel, 1] - t[sel, 0], t[sel, 2] - t[sel, 0]
            P.append((o[:, None] + uv[:, 0, None] * e1[:, None] + uv[:, 1, None] * e2[:, None]).reshape(-1, 3))
            N.append(np.repeat(n[sel], k * k, axis=0))
            A.append(np.repeat(area[sel] / (k * k), k * k))
            L.append(np.full(len(sel) * k * k, b, np.int32))
    P, N, L, A = (np.concatenate(x) for x in (P, N, L, A))
    # a fine mesh has many faces to a step: those of one cell facing one way are read as one, with all their area
    cell = np.floor(P / step).astype(np.int64)
    cell -= cell.min(0)
    dims = cell.max(0) + 1
    key = (((L.astype(np.int64) * 26 + (N @ ways.T).argmax(1)) * dims[0] + cell[:, 0]) * dims[1] + cell[:, 1]) * dims[2] + cell[:, 2]
    _, first, same = np.unique(key, return_index=True, return_inverse=True)
    A = np.bincount(same.ravel(), weights=A)
    P, N, L = P[first], N[first], L[first]
    return {'P': P, 'N': N, 'L': L, 'A': A, 'tree': cKDTree(P)}


def read_walls(bodies, thr):
    """(wall_field, across, facing) for `true_walls` and `judge_true_walls`; None where there is nothing to read."""
    W = wall_field(bodies, thr)
    if W is None:
        return None
    facing = np.zeros(len(W['P']))
    across = through(bodies, W, thr, facing=facing, chunk=500)   # a finely meshed file has 1000 faces in reach
    W['T'] = np.minimum(across, thr)        # what `patch_place` reads
    W['bodies'] = bodies
    return W, across, facing


def true_walls(F, across, facing, thr=TRUE_WALL_MM):
    """[(area mm2, mm, samples)], largest first: metal under `thr` straight across between two faces within
    TRUE_WALL_DEG of parallel; further out of parallel is a sharp edge. Under SEAM_MM is `paper_skins`' own: one
    constant ends the one reading and starts the other, so no skin falls between them.
    Patches nearer than TRUE_JOIN_MM are one, and so are a face and the face behind it, so a place is a wall; one
    under THIN_WALL_MM2 is a crumb. The judges' wall rule; the figures are the lead's."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    idx = np.flatnonzero((across < thr) & (across >= SEAM_MM) & (facing <= -np.cos(np.radians(TRUE_WALL_DEG))))
    if not len(idx):
        return []
    pairs = cKDTree(F['P'][idx]).query_pairs(TRUE_JOIN_MM, output_type='ndarray')
    where = np.full(len(across), -1)
    where[idx] = np.arange(len(idx))
    behind = where[F['tree'].query(F['P'][idx] - F['N'][idx] * across[idx][:, None], workers=-1)[1]]
    both = np.column_stack([np.arange(len(idx)), behind])[behind >= 0]
    pairs = np.concatenate([pairs, both])
    pairs = pairs[F['L'][idx[pairs[:, 0]]] == F['L'][idx[pairs[:, 1]]]]
    joined = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(idx), len(idx)))
    label = connected_components(joined, directed=False)[1]
    area = np.bincount(label, weights=F['A'][idx])
    order = np.argsort(label, kind='stable')
    groups = np.split(idx[order], np.cumsum(np.bincount(label))[:-1])
    found = [(float(area[c]), float(np.median(across[sel])), sel) for c, sel in enumerate(groups) if area[c] >= THIN_WALL_MM2]
    return sorted((w for w in found if not _ledge(F, w[2], w[1])), key=lambda w: -w[0])


def _ledge(F, sel, mm) -> bool:
    """Is this place a step that stands out from thicker metal by less than `LEDGE_SHARE` of its own thickness, such as
    the lip over a channel's groove (.06 out, .18 thick)? It is no wall: the metal it stands on fills it. Read from the middle of the
    metal, in the plane between its two faces: every place on a step has its free end that near, and
    metal at least twice as far the other way. A bridge, a ribbon or a longer lip has places that do not."""
    body = F['bodies'][F['L'][sel[0]]]
    turn = np.arange(24) * (2 * math.pi / 24)
    for i in sel[np.linspace(0, len(sel) - 1, min(len(sel), LEDGE_PLACES)).astype(int)]:
        n = F['N'][i]
        u = np.cross(n, np.eye(3)[np.abs(n).argmin()])
        u /= np.linalg.norm(u)
        o = F['P'][i] - n * mm / 2
        ways = [math.cos(a) * u + math.sin(a) * np.cross(n, u) for a in turn]
        if not any(body.ray_cast(o, o + LEDGE_SHARE * mm * w) and not body.ray_cast(o, o - 2 * mm * w) for w in ways):
            return False
    return True


def thinnest_across(tris, limit, stones=()) -> tuple | None:
    """(mm, point): the thinnest metal straight across in any direction under `limit`, on a patch that is no crumb
    (`true_walls`); None where there is none. Metal at a stone's rim is left out (`stone_rims`); claws and wires are
    not."""
    prep, bodies, _ = _read_solid(np.asarray(tris, np.float64), 1.0, None, False, False)
    if not prep['ok']:
        return None
    got = read_walls(bodies, limit)
    if got is None:
        return None
    F, across, facing = got
    across[stone_rims(F['P'], stones)] = np.inf
    lo, hi, found = SEAM_MM, limit, None
    while hi - lo > .005:
        mid = (lo + hi) / 2
        walls = true_walls(F, across, facing, mid)
        if walls:
            hi, found = mid, min(walls, key=lambda w: w[1])
        else:
            lo = mid
    if found is None:
        return None
    _, mm, sel = found
    return mm, patch_place(F, sel, mm)


def stone_rims(P, stones) -> np.ndarray:
    """Which points are the metal a setter works over a stone: over or round its edge, from .1 mm under the
    girdle plane up (bezel lips, cup rims, claw tips). stones: anything with position (girdle centre), direction (out of the seat) and size_mm."""
    rim = np.zeros(len(P), bool)
    for stone in stones or ():
        size = np.atleast_1d(np.asarray(stone.size_mm, float))
        axis = np.asarray(stone.direction, float)
        axis = axis / np.linalg.norm(axis)
        rel = P - np.asarray(stone.position, float)
        up = rel @ axis
        out = np.linalg.norm(rel - up[:, None] * axis, axis=1)
        rim |= (up > -.1) & (up < .5 * size.min()) & (out > .35 * size.min()) & (out < .5 * size.max() + .4)
    return rim


def _mm2(area: float) -> str:
    """An area as the wall line says it. One decimal from 1 mm2: the built mesh and its STL differ in the second."""
    return f'{area:.1f}' if area >= 1 else f'{area:.2f}'


def judge_true_walls(F, across, facing, stones=()) -> dict | None:
    """The true walls under TRUE_WALL_MM (RIM_WALL_MM at a stone's rim), added up over the piece: {'area', 'refused',
    'line', 'places': [(samples, mm, floor)]}, None where there is none. A reading within WALL_TOL_MM of its limit
    reaches it: a wall drawn at the limit is not failed by its facets. The figures are the lead's ruling."""
    limit = np.where(stone_rims(F['P'], stones), RIM_WALL_MM, TRUE_WALL_MM)
    walls = true_walls(F, np.where(across < limit - WALL_TOL_MM, across, np.inf), facing)
    if not walls:
        return None
    total = sum(w[0] for w in walls)
    places = [(sel, mm, float(np.median(limit[sel]))) for _, mm, sel in walls[:3]]
    said = ', '.join(f'{mm:.2f} mm over {_mm2(area)} mm2 at {np.round(patch_place(F, sel, mm), 2).tolist()}'
                     for area, mm, sel in walls[:3])
    line = (f'walls under {TRUE_WALL_MM} mm ({RIM_WALL_MM} at a stone\'s rim): {_mm2(total)} mm2 of faces on {len(walls)} '
            f'place{"s" if len(walls) > 1 else ""}, thinnest {min(w[1] for w in walls):.2f} mm; the largest: {said}')
    return {'area': total, 'refused': total >= WALL_SUM_MM2, 'line': line, 'places': places}


def cell_graph(F, g, cell=0.3, offset=(0, 0, 0), turn=None):
    """Coarse graph of the surface: cells of ≈ 0.3 mm per body, value = median local thickness. offset (mm)
    shifts the cell grid; turn (3x3) lays it on the piece as if the piece were turned."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    P, T, A, L = F['P'], F['T'], F['A'], F['L']
    # one int64 code per (body, cell), ordered as the rows (L, ix, iy, iz): a 1-D unique, not a row-wise one
    # (np.unique(axis=0) on 2.8 M rows x 9 grids was most of 91.stl's flow time, #368)
    Q = P if turn is None else P @ np.asarray(turn, float).T
    ijk = np.floor((Q + np.asarray(offset, float)) / cell).astype(np.int64)
    ijk -= ijk.min(0)
    dims = ijk.max(0) + 1
    key = ((L.astype(np.int64) * dims[0] + ijk[:, 0]) * dims[1] + ijk[:, 1]) * dims[2] + ijk[:, 2]
    _, cid, counts = np.unique(key, return_inverse=True, return_counts=True)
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
    Pc = np.column_stack([np.bincount(cid, weights=P[:, a], minlength=nc) for a in range(3)]) / counts[:, None]
    Ac = np.bincount(cid, weights=A, minlength=nc)
    Vc = np.bincount(cid, weights=A * T / 2, minlength=nc)   # half-thickness slab under each surface patch
    Lc = L[order][starts]
    gi, gj = _graph_edges(F, g)
    ci, cj = cid[gi], cid[gj]
    m = ci != cj
    # unique (min, max) cell pairs in row-major order, as np.unique would give them, by CSR's counting sort
    E = coo_matrix((np.ones(int(m.sum()), np.int32), (np.minimum(ci[m], cj[m]), np.maximum(ci[m], cj[m]))),
                   shape=(nc, nc)).tocsr()
    E.sum_duplicates()
    ci, cj = np.repeat(np.arange(nc), np.diff(E.indptr)), E.indices.astype(np.int64)
    del E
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


def _feeder_reasons(max_hot):
    limit, ref = proven_max('flow.hot_feeders', MAX_FEEDERS)
    if max_hot > limit:
        return [f'one part needs {max_hot} hot-spot feeders, more than any proven file'
                + (f' (most proven: {_ref(ref)})' if ref else '')]
    if max_hot > MAX_FEEDERS:
        return [f'{max_hot} hot-spot feeders on one part, within the proven range of {_ref(ref)}']
    return []


def _thin_sections(F, g, G, pairs):
    """Per abrupt cell pair: is its thin side a section, and not the corner of the thick side? An inscribed ball is small
    near any corner however thick the metal is (a dimple across a band's edge), but in a corner over 53 degrees no
    point thinner than t lies t away from metal thicker than t; a thin section reaches further than that. t is a
    third of the pair's thick side, in steps of 1.25."""
    T = G['Tc'][pairs]
    step = np.floor(np.log(T.max(1) / 1.5) / np.log(1.25)).astype(int)
    out = np.zeros(len(pairs), bool)
    for k in np.unique(step):
        t = 1.5 * 1.25 ** (k + 1) / STEP_RATIO
        section = np.zeros(len(G['Tc']), bool)
        for sel, _ in thin_patches(F, g, np.full(len(F['T']), t), min_area=0.0, core_width=t):
            section[G['cid'][sel]] = True
        m = step == k
        out[m] = section[np.where(T[m, 0] <= T[m, 1], pairs[m, 0], pairs[m, 1])]
    return out


def _turn(axis, degrees):
    """3x3 rotation about a world axis (0 x, 1 y, 2 z)."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    i, j = [a for a in range(3) if a != axis]
    R = np.eye(3)
    R[i, i], R[i, j], R[j, i], R[j, j] = c, -s, s, c
    return R


def check_flow(F, g, ring=None, G=None, hot_only=False):
    """Metal flow on a coarse cell graph of the surface (cells ≈ 0.3 mm, value = median local thickness).
    - feed paths: widest-path bottleneck B(v) from a sprue (maximum spanning tree); v is fed if T(v) ≤ 1.3 B(v)
    - isolated thick masses: greedy sprues at the thickest unfed cell until every cell is fed; each extra
      sprue marks a mass fed only through a thinner neck, with a modulus (V/A) comparison against the neck
    - thick-to-thin transitions: ratio and gradient across adjacent cells
    - sprue suggestions: hot-spot sprues plus fill-length coverage (designer study 122).
    The hot-spot count of one grid pose is its median over FLOW_GRID_OFFSETS; from FLOW_POSES_FROM up the FLOW_POSES
    are read too and the worst pose counts. G (a cell graph) with hot_only=True returns just the count of that grid."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components, dijkstra
    G = F['cells'] if G is None else G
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
    abrupt = (ratio >= STEP_RATIO) & (np.maximum(Tc[ci], Tc[cj]) >= 1.5)
    if abrupt.any() and not hot_only:
        abrupt[abrupt] = _thin_sections(F, g, G, e[abrupt])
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
        if hot_only:
            continue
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
    if hot_only:
        return max_hot
    # the shifted grids are independent; numpy's sorts and scipy's graph code release the GIL, so they run on
    # FLOW_GRID_THREADS threads (91.stl: 9 x 3 s; each grid's temporaries are ~0.5 GB at 3 M samples, #368)
    from concurrent.futures import ThreadPoolExecutor
    _graph_edges(F, g)               # cached once, before the threads read it
    with ThreadPoolExecutor(FLOW_GRID_THREADS) as ex:
        def grids(offsets, turn=None):
            return list(ex.map(lambda o: check_flow(F, g, ring, cell_graph(F, g, G['cell'], o, turn), hot_only=True),
                               offsets))

        counts = [max_hot] + grids(FLOW_GRID_OFFSETS[1:])
        poses = [int(np.ceil(np.median(counts)))]
        # a count on a grid has a spread: near the limit the piece is read on turned grids as well
        if poses[0] >= FLOW_POSES_FROM:
            poses += [int(np.ceil(np.median(grids(FLOW_GRID_OFFSETS, _turn(*p))))) for p in FLOW_POSES]
    hot_grid = {'median': float(np.median(counts)), 'min': int(min(counts)), 'max': int(max(counts)),
                'counts': [int(c) for c in counts], 'poses': poses}
    max_hot = max(poses)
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
    limit, ref = proven_max('flow.hot_feeders', MAX_FEEDERS)
    reasons = []
    if risky:
        reasons.append(f'{len(risky)} masses need their own feeder ({len(severe)} severe)')
    if trans['abrupt_count']:
        reasons.append(f"{trans['abrupt_count']} abrupt thick-to-thin steps")
    if max_hot > limit:
        v = 'fail'
    if len(poses) > 1:
        reasons.append(f'hot-spot feeders {min(poses)} to {max(poses)} over {len(poses)} grid poses; the worst counts')
    reasons += _feeder_reasons(max_hot)
    return {'verdict': v, 'reasons': reasons, 'hot_feeder_limit': limit,
            'extremes': {'hot_feeders': int(max_hot)}, 'cells': int(nc), 'cell_mm': G['cell'], 'parts': int(ncomp),
            'hot_spot_sprues_max_per_part': int(max_hot), 'hot_spot_grid': hot_grid, 'isolated_masses': masses[:25], 'n_isolated_masses': len(masses),
            'n_porosity_risk': len(risky), 'n_severe': len(severe), 'transitions': trans, 'suggested_sprues': sprues[:60],
            'n_suggested_sprues': len(sprues)}


def _print_patch_reasons(locs):
    sub = [l for l in locs if l.get('kind') in ('web', 'bridge')]
    bad = [l for l in sub if l['level'] == 'fail']
    floor = THRESHOLDS['print_min_feature']['fail']
    if bad:
        l0 = min(bad, key=lambda l: l['thickness_mm'])
        return [f"{len(bad)} bridges/webs below {floor} mm (thinnest {l0['thickness_mm']}) beyond every proven file"
                + (f" (proven: {l0['proven_ref']})" if l0['proven_ref'] else '')]
    if sub:
        return [f"{len(sub)} webs below {floor} mm (min {min(l['thickness_mm'] for l in sub)}), "
                f"within the proven range of {sub[0]['proven_ref']}"]
    return []


def check_print(F, g, prep, bodies_info, inner):
    """The printed pattern (limits from resin, not confirmed for wax): minimum feature, sealed cavities, loose islands, open skins."""
    thr = np.full(len(F['T']), THRESHOLDS['print_min_feature']['fail'])
    fails = thin_patches(F, g, thr)
    warns = thin_patches(F, g, np.full(len(F['T']), THRESHOLDS['print_min_feature']['warn']))
    locs, n_fail, in_fail = [], 0, np.zeros(len(F['T']), bool)
    ext = {}
    for sel, v_ in fails:
        role, _ = patch_role(F, sel)
        area = float(F['A'][sel].sum())
        level, kind, ref = grade_patch('print', 'any', role, v_, area)
        if kind != 'tip':
            _extreme(ext, f'{kind}_t.any', round(v_, 3), 'min')
        n_fail += level == 'fail'
        in_fail[sel] = True
        locs.append(_loc(F, sel, {'level': level, 'role': role, 'kind': kind, 'thickness_mm': round(v_, 3),
                                  'proven_ref': _ref(ref)}))
    locs += [_loc(F, sel, {'level': 'warn', 'thickness_mm': round(v_, 3)}) for sel, v_ in warns if not in_fail[sel].any()]
    # sealed cavities: inner (negative-volume) shells of the union solid, plus enclosed inverted input shells
    cav = []
    for c in inner:     # the negative-volume parts of the union's decompose: its inner shells
        v = np.asarray(c.to_mesh().vert_properties, np.float64)[:, :3]
        cav.append({'volume_mm3': round(-float(c.volume()), 4), 'centre': np.round(v.mean(0), 2).tolist(),
                    'extent_mm': round(float(np.ptp(v, 0).max()), 3)})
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
    if prep.get('n_open_edges'):
        v, _ = _verdict(v, 'warn'), reasons.append(f"{prep['n_open_edges']} open edges in the file as read: "
                                                   "a hole or an unjoined seam")
    if prep['debris']:
        reasons.append(f"{len(prep['debris'])} debris triangles/fragments dropped (under 4 faces each: 0 mm3 of metal)")
    if n_fail:
        v = 'fail'
    reasons += _print_patch_reasons(locs)
    if cav:
        ext['cavity_mm3'] = cav[0]['volume_mm3']
    if big_cav:
        v, _ = 'fail', reasons.append(f'{len(big_cav)} sealed cavities trap resin or support wax and keep investment out')
    elif cav:
        v = _verdict(v, 'warn')
        reasons.append(f'{len(cav)} sealed micro-cavities < 0.01 mm3')
    return {'verdict': v, 'reasons': reasons, 'extremes': ext, 'min_feature_locations': locs[:15], 'n_min_feature_locations': len(locs),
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


def _gap_reasons(close):
    if not close:
        return []
    floor, ref = proven_min('clearance.gap', THRESHOLDS['clearance']['fail'])
    g = close[0]['gap_mm']
    if g < floor:
        return [f'gap {g} mm between separate parts, closer than any proven file'
                + (f' (closest proven: {_ref(ref)})' if ref else '')]
    if g < THRESHOLDS['clearance']['fail']:
        return [f'{len(close)} gaps, min {g} mm: the parts fuse into one casting, as in the proven '
                f'file {_ref(ref)}; open to >= 0.3 if they must move']
    return [f'{len(close)} gaps, min {g} mm, under the 0.3 rule']


def check_clearance(pairs, thickness):
    """Separate parts closer than 0.3 mm fuse in print/cast (CONVENTIONS §5). Parts that touch (gap < 0.005)
    are one casting. Seats/prongs that are too thin are reported from the thickness map."""
    close = [p for p in pairs if 0.005 <= p['gap_mm'] < THRESHOLDS['clearance']['warn']]
    floor, ref = proven_min('clearance.gap', THRESHOLDS['clearance']['fail'])
    for p in close:
        p['level'] = 'fail' if p['gap_mm'] < floor else 'warn'
    close.sort(key=lambda p: p['gap_mm'])
    reasons = _gap_reasons(close)
    touching = [p for p in pairs if p['gap_mm'] < 0.005]
    pr = thickness.get('prongs')
    thin_prongs = [l for l in thickness['locations'] if l['class'] == 'prong']
    v = _verdict('pass', *(p['level'] for p in close))
    if thin_prongs:
        v = _verdict(v, max((l['level'] for l in thin_prongs), key=lambda x: x == 'fail'))
    if thin_prongs:
        reasons.append(f'{len(thin_prongs)} thin prongs')
    return {'verdict': v, 'reasons': reasons, 'fail_floor_mm': floor,
            'extremes': {'gap': min((p['gap_mm'] for p in close), default=None)},
            'fusing_pairs': close[:20], 'n_fusing_pairs': len(close),
            'min_gap_mm': min((p['gap_mm'] for p in close), default=None), 'touching_pairs': len(touching),
            'prongs': pr, 'thin_prongs': thin_prongs[:10],
            'seats_note': f"sheet thinner than the 0.40 pavé-plate gauge: {thickness.get('plate_below_pave_gauge_mm2', 0)} mm2 "
                          "(only a problem where stones are set in it)"}


def check_weight(U, prep, n_bodies):
    from weight import densities
    vol = float(U.volume())
    return {'verdict': 'pass', 'volume_mm3': round(vol, 2), 'surface_mm2': round(float(U.surface_area()), 1),
            'summed_shell_volume_mm3': round(prep['summed_shell_volume_mm3'], 2),
            'shell_overlap_pct': round(100 * (prep['summed_shell_volume_mm3'] / vol - 1), 1) if vol else None,
            'bodies': n_bodies, 'grams': {k: round(vol * d / 1000, 2) for k, d in densities().items()},
            'note': 'union volume; sacrificial sprues/supports in the file are included'}


def regrade(rep):
    """Re-apply the current PROVEN floors to a stored report, in place: the measurements stay, only the levels,
    verdicts and reasons of the proven-graded features (sub-floor webs and bridges, solid shank, feeder count,
    gaps) change. analysis/castability/proven_floors.py runs it after it regenerates PROVEN, so committed reports
    never carry verdicts from an older table. A check whose levels do not change keeps its reasons (the stored
    location lists are truncated, so counts rebuilt from them would be lower). Reports without checks (no closed
    solid) stay as they are."""
    c = rep.get('checks') or {}
    if 'thickness' not in c:
        return rep
    th, pr, fl, cl = c['thickness'], c['print'], c['flow'], c['clearance']
    graded = (' webs below ', ' bridges below ', ' webs fail', ' bridges fail', 'bridges/webs', 'solid shank',
              'hot-spot feeders', 'gap', 'thin prongs')

    def keep(ck):
        return [r for r in ck.get('reasons', []) if not any(k in r for k in graded)]

    for l in th['locations'] + pr.get('min_feature_locations', []):
        if 'kind' not in l and 'role' in l:     # reports from before the proven floors: derive the kind
            l['kind'] = 'bridge' if l['role'] == 'bridge' else ('web' if l['area_mm2'] >= LARGE_WEB_MM2 else 'tip')
    # thickness
    before = [l['level'] for l in th['locations']]
    for l in th['locations']:
        if l.get('below') == 'fail floor' and 'kind' in l:
            l['level'], _, ref = grade_patch('thickness', l['class'], l['role'], l['thickness_mm'], l['area_mm2'])
            l['proven_ref'] = _ref(ref)
    sh = th.get('shank') or {}
    shank_reason = []
    if sh.get('construction') == 'solid':
        sh['verdict'], sh['fail_floor_mm'], ref = _shank_grade(sh['thickness_mm'])
        sh['proven_ref'] = _ref(ref)
        for l in th['locations']:
            if l['class'] == 'shank' and 'below' not in l:
                l['level'] = 'warn' if sh['verdict'] == 'pass' else sh['verdict']
        if sh['verdict'] != 'pass':
            shank_reason = [f"solid shank {sh['thickness_mm']} mm < {THRESHOLDS['shank']['warn']}"
                            + (f' (thinnest proven: {_ref(ref)})' if ref else '')]
    if [l['level'] for l in th['locations']] != before:
        th['reasons'] = shank_reason + _patch_reasons(th['locations']) + keep(th)
    lv = [l['level'] for l in th['locations']]
    th['verdict'] = 'fail' if 'fail' in lv else ('warn' if th.get('n_locations') or lv else 'pass')
    # print
    locs = pr.get('min_feature_locations', [])
    before = [l['level'] for l in locs]
    for l in locs:
        if l.get('kind') in ('web', 'bridge'):
            l['level'], _, ref = grade_patch('print', 'any', l['role'], l['thickness_mm'], l['area_mm2'])
            l['proven_ref'] = _ref(ref)
    if [l['level'] for l in locs] != before:
        pr['reasons'] = keep(pr) + _print_patch_reasons(locs)
    big_cav = any(cv['volume_mm3'] >= 0.01 for cv in pr.get('sealed_cavities', []))
    if big_cav or any(l['level'] == 'fail' for l in locs):
        pr['verdict'] = 'fail'
    elif pr['verdict'] == 'fail':
        pr['verdict'] = 'warn'
    # flow
    hot = fl.get('hot_spot_sprues_max_per_part', 0)
    limit, _ = proven_max('flow.hot_feeders', MAX_FEEDERS)
    if limit != fl.get('hot_feeder_limit'):
        fl['hot_feeder_limit'] = limit
        fl['reasons'] = keep(fl) + _feeder_reasons(hot)
    if hot > limit:
        fl['verdict'] = 'fail'
    elif fl['verdict'] == 'fail':
        fl['verdict'] = 'warn'
    # clearance
    floor, _ = proven_min('clearance.gap', THRESHOLDS['clearance']['fail'])
    pairs = cl.get('fusing_pairs', [])
    before = [p['level'] for p in pairs] + [l['level'] for l in cl.get('thin_prongs', [])]
    for p in pairs:
        p['level'] = 'fail' if p['gap_mm'] < floor else 'warn'
    cl['fail_floor_mm'] = floor
    prongs = [l for l in th['locations'] if l['class'] == 'prong'][:10]
    if [p['level'] for p in pairs] + [l['level'] for l in prongs] != before:
        cl['thin_prongs'] = prongs
        cl['reasons'] = _gap_reasons(pairs) + ([f'{len(prongs)} thin prongs'] if prongs else [])
    cl['verdict'] = _verdict('pass', *(p['level'] for p in pairs), *(l['level'] for l in cl.get('thin_prongs', [])))
    rep['verdict'] = _verdict(*(v['verdict'] for v in c.values()))
    return rep


# ---------------------------------------------------------------------------------------------------------------
# 6. driver

def _solid_fallback(prep, solid):
    """repair-lite lost metal that `solid` (an already valid manifold of the same triangles, in mm) has: use it.
    The 10 µm weld in `prepare` fuses the coincident pinch-point vertices manifold3d keeps apart, so a dense,
    high-genus manifold (the 2.38 M-face sunflower, genus ≈ 2,300) gets edges shared by 4–6 faces and its body is
    rejected as NotManifold: a false 'no closed solid' FAIL. Only the solid is replaced; nothing was dropped."""
    U = prep.get('solid') if prep.get('ok') else None
    v_rl = U.volume() if U is not None else 0.0
    if prep.get('scale', 1.0) != 1.0 or solid.volume() <= 0 or abs(v_rl - solid.volume()) <= 0.01 * solid.volume():
        return prep
    return {**prep, 'ok': True, 'solid': solid, 'scale': 1.0, 'n_shells': len(solid.decompose()),
            'n_solid_shells': len(solid.decompose()), 'summed_shell_volume_mm3': solid.volume(),
            'debris': [], 'open_shells': [], 'n_capped_holes': 0, 'inverted_placeholders': [],
            'inverted_enclosed': [], 'nested_shells': [], 'prepare_s': prep.get('prepare_s', 0.0),
            'solid_fallback': f'repair-lite kept {v_rl:.3f} of {solid.volume():.3f} mm3 (weld broke the manifold)'}


def solid_of(mesh):
    """The manifold3d solid of a trimesh's own vertices and faces when they form a valid one (an engine mesh), else
    None: a caller passes it to `analyse(solid=...)` so the triangles skip repair-lite (`prepare_solid`). texture's
    guard on CB18's 4.2 M-face result spent 59 s and 4.2 GB in repair-lite on a mesh that was already a solid (#376)."""
    import manifold3d as mf
    try:
        man = mf.Manifold(mf.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                  tri_verts=np.asarray(mesh.faces, np.uint32)))
    except Exception:
        return None
    return man if man.status() == mf.Error.NoError and man.volume() > 0 else None


def exact_solid(tris):
    """The manifold3d solid of triangles (n,3,3) whose vertices are shared exactly (no weld tolerance), or None
    when they do not form a valid one. An engine mesh exported or passed as triangles keeps its exact vertex
    sharing, so this recovers the manifold the 10 µm weld can break (the CB02 whole-figure pavé, #136)."""
    import manifold3d as mf
    tris = np.asarray(tris, np.float64)
    if not len(tris):
        return None
    V, inv = np.unique(tris.reshape(-1, 3), axis=0, return_inverse=True)
    F = inv.reshape(-1, 3)
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    try:
        man = mf.Manifold(mf.Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32)))
    except Exception:
        return None
    return man if man.status() == mf.Error.NoError and man.volume() > 0 else None


def _read_solid(tris, scale=None, solid=None, closed=False, designer_file=False):
    """(prep, bodies, inner) of triangles as every reading here takes them: repair-lite or the caller's `solid`
    (`analyse`), its bodies from the largest down, and its sealed cavities. prep['ok'] is False, and both lists empty,
    where there is no closed solid."""
    prep = prepare_solid(tris, solid, scale, designer_file) if solid is not None and scale in (None, 1.0) else None
    if prep is not None:
        solid = None            # the solid itself is the union: nothing for _solid_fallback to recover
    else:
        prep = prepare(tris, scale=scale, closed=closed, designer_file=designer_file)
    if solid is None and prep.get('scale', 1.0) == 1.0 and not (prep.get('ok') and not prep.get('open_shells')):
        solid = exact_solid(tris)   # only when repair-lite lost something: the weld may have broken a valid solid
    if solid is not None:
        prep = _solid_fallback(prep, solid)
    pieces = prep.pop('_pieces', None) or (prep['solid'].decompose() if prep['ok'] else [])
    if prep['ok'] and not any(b.volume() > MIN_SOLID_MM3 for b in pieces):
        prep['ok'], prep['reason'] = False, 'no closed solid larger than 0.01 mm3'
    if not prep['ok']:
        return prep, [], []
    bodies = [b for b in pieces if b.volume() > 1e-4]       # zero-volume slivers drop out
    # sealed cavities for the print check, from the same decompose: no trimesh split of the whole union (12 of
    # 011.stl's 14 s print check; a full-size copy of CB18's 4.2 M faces, #368, #376)
    # (a flat, double-sided sliver decomposes as a shell of ±1e-18 mm3: noise, not a cavity; trimesh's split of the
    # union, which this replaces, read those signs as >= 0)
    inner = [b for b in pieces if b.volume() < -1e-15]
    bodies.sort(key=lambda b: -b.volume())
    return prep, bodies, inner


def solid_bodies(tris):
    """The bodies that `analyse` measures for triangles in mm: read once, they can be sampled with many seeds
    (`skin_samples`)."""
    prep, bodies, _ = _read_solid(np.asarray(tris, np.float64), 1.0)
    if not bodies:
        raise ValueError(f"castability: {len(tris)} triangles hold no closed solid to measure: {prep['reason']}")
    return bodies


def analyse(src, kind=None, scale=None, max_points=3_000_000, karat=None, parts=None, solid=None, closed=False, seed=0,
            designer_file=False, stones=()):
    """Run every check. src: path or (n,3,3) triangles. kind: 'ring' forces the shank rule, anything else
    (e.g. 'earring', 'pendant') disables it; None = auto (finger hole 12-26 mm found).
    karat: the ordered karat (18/21/22/14) → rep['karat_warnings'] (SOFT_KARAT etc., engine/karat.py); parts:
    extra known parts for those warnings, e.g. [{'part': 'bezel_wall', 'measured_mm': 0.5}]. They never change
    a verdict: the designer floors stay the floors.
    solid: the manifold3d Manifold the triangles came from (in mm), when the caller has one (engine/lighten.py, the
    job). A valid one is the union itself (`prepare_solid`: no weld, no re-split of the triangles); an invalid one
    sends the triangles through repair-lite, and is used only if that differs from it by more than 1 % of the volume
    (`_solid_fallback`).
    designer_file: src is an imported designer file, which may hold inverted stone placeholders (`_assemble`).
    seed: the sample pattern's offset (`_sample_mesh`); the verdict does not depend on it.
    closed: the triangles are one watertight mesh at full precision; the exact weld runs first (`prepare`)."""
    import trimesh  # noqa: F401
    t0 = time.time()
    tris = read_triangles(src) if isinstance(src, (str, Path)) else np.asarray(src, np.float64)
    prep, bodies, inner = _read_solid(tris, scale, solid, closed, designer_file)
    rep = {'file': str(src) if isinstance(src, (str, Path)) else None, 'units': prep['units'],
           'input_faces': prep['n_input_faces'], 'degenerate_faces': prep.get('n_degenerate', 0)}
    if not prep['ok']:
        rep.update({'verdict': 'fail', 'reason': prep['reason'], 'risky': [],
                    'open_surfaces': [{k: v for k, v in o.items() if k != '_mesh'} for o in prep['open_shells']][:10],
                    'debris_dropped': len(prep['debris']),
                    'checks': {'print': {'verdict': 'fail', 'reasons': ['no closed solid: zero-thickness surfaces only'],
                                         'open_surface_area_mm2': round(sum(o['area_mm2'] for o in prep['open_shells']), 2)}}})
        return rep, None
    U = prep['solid']
    rep['repair'] = {'shells_in': prep['n_shells'], 'closed_shells': prep['n_solid_shells'],
                     'open_edges_as_read': prep.get('n_open_edges', 0),     # 0 for a solid handed in by the caller
                     'holes_capped': prep['n_capped_holes'], 'open_shells': len(prep['open_shells']),
                     'debris_dropped': len(prep['debris']), 'inverted_placeholders': len(prep['inverted_placeholders']),
                     'enclosed_inverted_shells': len(prep['inverted_enclosed']), 'bodies': len(bodies),
                     'seconds': prep['prepare_s']}
    for k in ('solid_fallback', 'from_solid'):
        if prep.get(k):
            rep['repair'][k] = prep[k]
    F = thickness_field(bodies, max_points=max_points, seed=seed)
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
    facing = np.zeros(len(F['T']))
    across = through(bodies, F, SERVICE_WALL_MM, facing=facing)    # read once, for the walls
    walls, tapers = walls_and_tapers(bodies, F, across=across)
    thick = check_thickness(F, g, cls, prongs, shank, walls, designer_file)
    got = read_walls(bodies, TRUE_WALL_MM)        # its own samples: the verdict owes nothing to the seed
    walled = judge_true_walls(*got, stones) if got else None
    if walled:
        VF = got[0]
        VF['cls'] = cls[F['tree'].query(VF['P'], workers=-1)[1]]
    if walled and walled['refused'] and not designer_file:      # a designer file's own are proven in a factory's hands
        thick['verdict'] = 'fail'
        thick['reasons'].insert(0, walled['line'] + ': it will not cast; thicken each to its limit or more')
        found = [_loc(VF, sel, {'level': 'fail', 'class': CLASS_NAMES[np.bincount(VF['cls'][sel], minlength=5).argmax()],
                               'kind': 'wall', 'thickness_mm': round(mm, 3), 'floor_mm': floor, 'below': 'wall floor'})
                 for sel, mm, floor in walled['places']]
        # a wall another reading has failed already is one place, not two: the gate's line has room for four
        failed = [np.array(x['centre']) for x in thick['locations'] if x['level'] == 'fail']
        found = [d for d in found if not any(((c >= np.array(d['bbox_min']) - .2) & (c <= np.array(d['bbox_max']) + .2)).all()
                                             for c in failed)]
        thick['locations'] = sorted(thick['locations'] + found, key=lambda d: d['level'] != 'fail')     # stable
        walled = None
    thick['caster_walls'] = caster_walls(bodies, F)
    if kind == 'ring' and ring is None:
        thick['verdict'] = _verdict(thick['verdict'], 'warn')
        thick['reasons'].append('no finger hole along a world axis: the shank was not graded')
    flow = check_flow(*without_paper(F, g, across), ring)
    prn = check_print(F, g, prep, binfo, inner)
    clr = check_clearance(pairs, thick)
    wt = check_weight(U, prep, len(bodies))
    checks = {'thickness': thick, 'flow': flow, 'print': prn, 'clearance': clr, 'weight': wt}
    rep['kind'] = kind or ('ring' if shank is not None else 'auto')
    rep['bbox_mm'] = np.round(np.ptp(F['P'], 0), 2).tolist()
    rep['samples'] = int(len(F['T']))
    rep['checks'] = {k: {kk: vv for kk, vv in v.items() if not kk.startswith('_')} for k, v in checks.items()}
    rep['verdict'] = _verdict(*(v['verdict'] for v in checks.values()))
    rep['risky'] = (risky_walls(F, g) + ([f'RISKY: {walled["line"]}'] if walled else []) + narrow_gaps(F, U)
                    + paper_skins(bodies, F))
    rep['thin_tapers'] = tapers
    # the extreme value of every graded feature, independent of the floors: analysis/castability/proven_floors.py
    # turns the designer files' extremes into PROVEN
    rep['extremes'] = {f'{k}.{kk}': vv for k, v in checks.items() for kk, vv in v.get('extremes', {}).items()
                       if vv is not None}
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
    ap.add_argument('--engine-mesh', action='store_true', help="the engine's own metal: every sealed cavity counts")
    ap.add_argument('--no-png', action='store_true')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    for f in a.files:
        rep, F = analyse(f, kind=a.kind, scale=a.scale, karat=a.karat, designer_file=not a.engine_mesh)
        stem = Path(f).stem
        with open(os.path.join(a.out, stem + '.json'), 'w') as fh:
            json.dump(rep, fh, indent=1, default=_json_default)
        if F is not None and not a.no_png:
            heatmap(F, os.path.join(a.out, stem + '_heat.png'), stem)
        print(f"{stem}: {rep['verdict'].upper()}  " + '  '.join(f"{k} {v['verdict']}" for k, v in rep['checks'].items()))


if __name__ == '__main__':
    main(sys.argv[1:])
