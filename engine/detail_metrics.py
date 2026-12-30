"""Production detail of a delivered mesh (founder ledger #57, issue #280): is the STL as detailed as a designer's file,
or a sketch? The numbers a factory's printer sees, measured the same way on the engine's output and on the designer's
STL. Every length is in mm; lower is better unless stated.

    faces, stl_mb          size of the binary STL (84 + 50 bytes a face)
    faces_per_mm2          HIGHER is better: tessellation density over the whole surface
    chord_um               p95 / max chord error of the facets against the smooth surface they approximate, estimated
                           per pair of adjacent facets: curvature k = turning angle / centroid distance across the
                           shared edge, sag = k h^2 / 8 for the facet's extent h across that edge (exact on a faceted
                           cylinder; reads ~0.6x on a sphere's equilateral facets, so within 2x of chord_error_vs).
                           Designed creases (turn > CREASE_DEG) are not curvature and are left out.
    turn_deg               p95 turning angle between smooth neighbours: the tessellation's angular tolerance.
    turn_wide_deg          the same over facets wider across the curve than the printer's detail edge (PRINTER, 0.1 mm;
                           a flat facet cut into many triangles is as wide as the whole of it, not as one triangle):
                           the CAD standard lets a small radius (a bead) turn more between facets narrower than the
                           printer resolves. Under WIDE_MIN_SHARE of the pairs wide, it reads 0. The printer grade reads
                           it with and without the flat facets' width and takes the worse p95 (turn_surface_deg).
    turn_surface_deg       turn_wide_deg away from designed edges and boolean seams (#312): the printer bar grades this
                           one. A feature line is a chain of edges that turn more than SEAM_DEG and SEAM_RATIO x the
                           lower other edge of each face beside them (a ridge on two smooth sides), at least SEAM_MIN_MM
                           long, with few branches (SEAM_BRANCH) and smooth along its length (SEAM_BEND_DEG): a seat
                           rim, a bead's foot, a boolean seam. Pairs touching such a line are left out. Noise (a
                           Tripo skin's terracing) has no smooth sides and zigzags, so it stays in.
    features               the feature lines found: count, total length (mm) and the share of smooth pairs they leave
                           out of turn_surface_deg.
    detail_edge_mm         p95 / max facet size across the curvature on fine curved detail (local radius <= DETAIL_R_MM:
                           beads, prong tips, milgrain, scroll ends). A printer at 25-50 um resolves facets longer than
                           0.1 mm there. A long side along a straight ruling (a sweep's length) is not counted.
    resolvable_mm          the smallest feature the facets can carry: FEATURE_EDGES edges across at the p95 detail edge.
    regions                (with `regions={name: face mask}`) the numbers above per region, over the facet pairs inside
                           it; `printer_ready` grades each region too. `kept_mask(mesh, reference)` marks the faces a
                           paved sculpt kept from its Tripo reference, so the sculpt is graded apart from its CAD.
    faceting               creases of CREASE_DEG or more that are a curve cut coarsely rather than a designed edge:
                           both facets are over PRINTER's detail edge, alike in width (under FACET_LIKE), and each runs
                           on past another such crease to a like facet, in the same sense, turning alike (within
                           FACET_TURN_DEG) and under COARSE_MAX_DEG (5 sides or more
                           a turn), over FACET_OUTLINE of each one's outline. {n, places}. Geometry cannot say whether such facets were meant, so any of them
                           reads "faceting not proven". Square edges and narrow chamfers are designed edges, and so is a crease both of
                           whose faces are cut by one declared stone (`measure(stones=...)`): its seat has its facets.
    finest                 (with `spots=n`) where the finest curved detail is, for the 100 % zoom crops of the job sheet
                           (export.detail_crops): up to n places, densest fine detail first, each with its centre,
                           viewing normal, median radius and the detail edge there.
    chord_vs_um            (only with an exact surface: `chord_error_vs`) p95 / max distance from the facets to the
                           exact CAD surface, sampled on the faces.

`printer_ready(m)` grades a measurement against PRINTER (surface accuracy <= 10 um, no edge > 0.1 mm on curved detail,
engine/printers.py: 25-50 um XY); `not_worse(engine, designer)` is launch-gate part C's "detail" axis: the engine is
not worse than the designer's file of the same design on any detail metric. DESIGNER holds the calibration on the
designer STLs (analysis/DETAIL_RESULTS.md): their numbers are the floor.

usage:
    uv run python engine/detail_metrics.py MESH [MESH ...] [--json out.json]
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy import sparse

CREASE_DEG = 40.0      # adjacent facets turning more than this meet on a designed edge, not on a curve
COARSE_MAX_DEG = 80.0  # a crease turning CREASE_DEG to this may be a coarse curve; 90 deg is a box's edge
FACET_LIKE = 1.5        # facets of one curve: the wider under this many times the narrower ...
FACET_TURN_DEG = 10.0   # ... and the turns round one facet within this of each other; chamfers are not such a run
FACET_OUTLINE = 0.6     # ... and each of its two facets has this share of its outline on such creases
SEAT_PLAY_MM = 0.055    # a seat stands this far off its stone at most (seat = girdle + 0.03; a station's relief 0.05)
SEAT_PARALLEL_DEG = 2.0  # ... and its faces are parallel to the stone's facets (growing a cut by its fit tilts them < 1)
FLAT_DEG = 0.05        # below this the pair is flat (planar regions say nothing about chord error)
DETAIL_R_MM = 1.0      # local radius at or below this: fine curved detail (bead Ø0.35-0.65, prong tips, milgrain)
FEATURE_EDGES = 3      # edges across a feature for it to read as its shape and not a facet
# feature lines (designed edges, boolean seams) left out of turn_surface_deg, calibrated in DETAIL_RESULTS.md §9: the
# designer pave dome's seat rims and the seam of two unioned spheres are found; a jittered or marching-cubes skin keeps
# its turn within 0.5 deg
SEAM_DEG = 8.0         # a feature edge turns more than this (the CAD standard's 5 deg, plus margin)
SEAM_RATIO = 2.5       # ... and this many times the lower other edge of each face beside it: smooth on both sides
SEAM_MIN_MM = 0.3      # a feature line is at least this long
SEAM_BRANCH = 0.15     # at most this share of its vertices are branch points (3+ feature edges)
SEAM_BEND_DEG = 30.0   # 80 % of its vertices bend the line less than this: a curve, not a zigzag
SEAM_MAX_SHARE = 0.5   # lines touching more than half the smooth pairs are a regular tessellation's rows, not
                       # features (designer file 5 (7).stl: 85 %; the pave dome 25 %); turn_surface_deg then reads
                       # turn_wide_deg
PRINTER = {'chord_um': 10.0, 'detail_edge_mm': 0.10, 'turn_deg': 5.0}   # issue #280 item 2
GRADE_PCT = 95         # each printer grade reads this percentile over its facet pairs
WIDE_MIN_SHARE = 1e-3  # fewer wide pairs than this share of the smooth pairs are a few stretched facets, not a
                       # surface the printer sees: turn_wide_deg / turn_surface_deg read 0, as with none (#312: H2's
                       # finished skin has 3 wide pairs in 997 k, and their p95 of 20.5 deg failed the bar)
# tolerance on not_worse: two measurements of the same quality differ by sampling, not by detail
SLACK = {'faces_per_mm2': 0.9, 'chord_um': 1.25, 'detail_edge_mm': 1.15, 'resolvable_mm': 1.15}
# calibration on the 11 designer STLs of training-data-v1 (analysis/DETAIL_RESULTS.md): the MEDIAN designer file per
# metric (the worst one, a 198 mm bracelet at 15 faces/mm2, would make the floor a sketch). A blind job is held to it.
DESIGNER = {'faces_per_mm2': 142.2, 'chord_um': 18.46, 'detail_edge_mm': 0.2622, 'resolvable_mm': 0.786}
# face budget of every deliverable mesh (ledger #57: no decimation of deliverables). Designers ship up to 2.28 M faces
# (108 MB); a step only reduces a mesh above this, with repair.decimate_clean's guards (same shells, genus, volume).
DELIVER_FACES = 3_000_000
# tessellation of every CAD part of a deliverable (issue #280 item 1): facets sag at most CAD_CHORD_MM from the exact
# surface and turn at most CAD_ANG_DEG between neighbours, finer than a 25-50 um printer resolves
CAD_CHORD_MM = 0.005
CAD_ANG_DEG = 5.0
CAD_MIN_EDGE_MM = 0.05  # on small radii (beads, milgrain) the 5 deg bound may relax to facets this wide: half the
                        # printer's 0.1 mm detail edge, while the chord stays under CAD_CHORD_MM


def stl_mb(faces: int) -> float:
    return (84 + 50 * int(faces)) / 2**20


def segments(radius: float, sweep: float = 2 * math.pi, chord: float = CAD_CHORD_MM,
             ang_deg: float = CAD_ANG_DEG, multiple: int = 1) -> int:
    """Facets for an arc of `radius` (mm) over `sweep` (rad) at the CAD tessellation standard: each facet sags at
    most `chord` and turns at most ang_deg, or is at most CAD_MIN_EDGE_MM wide (a Ø0.4 milgrain grain is 28 facets
    round, not 72). Rounded up to a multiple of `multiple` (4 keeps a circle's quadrants)."""
    step = max(math.radians(ang_deg), CAD_MIN_EDGE_MM / max(radius, 1e-9))
    if radius > chord:
        step = min(step, 2 * math.acos(1 - chord / radius))
    n = max(1, math.ceil(abs(sweep) / step - 1e-9))
    return -(-n // multiple) * multiple


def cad_tess(radius: float) -> tuple[float, float]:
    """(chord mm, angle rad) to tessellate a small CAD part of one radius (a bead pin, a milgrain grain) at the CAD
    standard, as `segments` does for an arc: chord CAD_CHORD_MM, CAD_ANG_DEG relaxed to facets CAD_MIN_EDGE_MM wide.
    CadQuery's angular deflection alone ignores the relaxation: a Ø0.4 bead came out 72 facets round, 5770 faces."""
    return CAD_CHORD_MM, max(math.radians(CAD_ANG_DEG), CAD_MIN_EDGE_MM / max(radius, 1e-9))


def cad_quality():
    """Hold manifold3d's implicit circles (a sphere/cylinder/revolve or round offset without an explicit count) to
    the CAD standard: at most CAD_ANG_DEG a facet, and edges short enough that small radii (beads, prong tips) keep
    their chord far under CAD_CHORD_MM. Its defaults (10 deg, 1 mm edges) give a Ø0.4 bead 4 facets round."""
    import manifold3d as m3d
    m3d.set_min_circular_angle(CAD_ANG_DEG)
    m3d.set_min_circular_edge_length(CAD_MIN_EDGE_MM)


cad_quality()  # every engine module that builds CAD imports this one (seats, export, repair, parts, pave_dome, ...)


def _pct(x, q):
    return float(np.percentile(x, q)) if len(x) else 0.0


def measure(mesh: trimesh.Trimesh, spots: int = 0, regions: dict | None = None, stones=()) -> dict:
    """The detail numbers of one mesh (mm). Works on open or closed meshes, any number of shells. With spots > 0,
    also `finest`: where the finest curved detail is (see the module docstring). With `regions` ({name: boolean face
    mask}), also `regions`: the same numbers per region, over the facet pairs with both faces in it, so a coarse
    region (a Tripo-kept sculpt) can't hide behind a dense one (CAD beads) in the whole-mesh p95 (#280)."""
    m = mesh
    F = len(m.faces)
    area = float(m.area)
    out = {'faces': F, 'stl_mb': round(stl_mb(F), 2), 'area_mm2': round(area, 2),
           'faces_per_mm2': round(F / area, 3) if area > 0 else 0.0}
    adj = m.face_adjacency
    if len(adj) == 0:
        return out | _stats(*_EMPTY) | {'features': _NO_FEATURES} | ({'finest': []} if spots else {}) | (
            {'regions': {k: _region(m, np.asarray(v, bool), adj, None) for k, v in regions.items()}}
            if regions is not None else {})
    t, kappa, h, smooth, band, mid, feat, share, wide = _facet_pairs(m)
    pairs = (t, kappa, h, smooth, band, wide)
    out |= _stats(*_pair_view(pairs, np.ones(len(t), bool)))
    out['faceting'] = coarse_faceting(m, t, stones)
    out['features'] = feat | {'share': round(share, 4), 'used': share <= SEAM_MAX_SHARE}
    if spots:
        radius = np.full(len(t), np.inf)
        radius[smooth] = 1.0 / kappa[smooth]
        fine = smooth & (radius <= DETAIL_R_MM)
        nrm = m.face_normals[adj[fine, 0]] + m.face_normals[adj[fine, 1]]
        out['finest'] = finest_spots(mid[fine], nrm, radius[fine], h[fine], spots, m.centroid)
    if regions is not None:
        out['regions'] = {k: _region(m, np.asarray(v, bool), adj, pairs) for k, v in regions.items()}
    return out


def _facet_pairs(m: trimesh.Trimesh):
    """Per adjacent facet pair (rows of m.face_adjacency): turning angle t (rad), curvature kappa (1/mm) across the
    shared edge, facet extent h (mm) across it, `smooth` (a pair on a curve), `band` (touches a feature line) and the
    shared edge's midpoint; then the feature lines found, the share of smooth pairs they touch and, per pair, the width
    (mm) of the flat facets it joins (`_flat_width`, never under h)."""
    adj = m.face_adjacency
    t = m.face_adjacency_angles                                   # radians
    e = m.vertices[m.face_adjacency_edges]
    ev = e[:, 1] - e[:, 0]
    elen = np.linalg.norm(ev, axis=1)
    u = ev / np.maximum(elen, 1e-12)[:, None]
    c = m.triangles_center
    dv = c[adj[:, 0]] - c[adj[:, 1]]
    dperp = np.linalg.norm(dv - (dv * u).sum(axis=1)[:, None] * u, axis=1)   # across the edge, not along it
    smooth = (t > math.radians(FLAT_DEG)) & (t < math.radians(CREASE_DEG)) & (dperp > 0) & (elen > 0)
    kappa = np.zeros(len(t))
    kappa[smooth] = t[smooth] / dperp[smooth]                     # curvature across the shared edge (1/mm)
    fa = m.area_faces
    h = np.maximum(2 * fa[adj[:, 0]], 2 * fa[adj[:, 1]]) / np.maximum(elen, 1e-12)   # facet extent across the edge
    band, feat = feature_band(m, t)
    share = float((smooth & band).sum() / max(smooth.sum(), 1))
    if share > SEAM_MAX_SHARE:
        band[:] = False
    wide = np.maximum(h, _flat_width(m, t)[adj].max(axis=1))
    return t, kappa, h, smooth, band, e.mean(axis=1), feat, share, wide


def _flat_width(m: trimesh.Trimesh, t: np.ndarray) -> np.ndarray:
    """Per face, the width (mm) of the flat facet it is part of: the triangles joined across edges that turn at most
    FLAT_DEG, measured along the second of their principal axes (a strip's width, a square's side). 0 for a triangle
    that is a facet of its own: the pair's own extent measures it. Without this, cutting a coarse facet into fine
    triangles would take it out of the turn grade (PC-10)."""
    flat = m.face_adjacency[t <= math.radians(FLAT_DEG)]
    out = np.zeros(len(m.faces))
    if not len(flat):
        return out
    n = len(m.faces)
    g = sparse.coo_matrix((np.ones(len(flat)), (flat[:, 0], flat[:, 1])), shape=(n, n))
    _, patch = sparse.csgraph.connected_components(g, directed=False)
    joined = np.bincount(patch)[patch] > 1
    if not joined.any():
        return out
    ids, patch = np.unique(patch[joined], return_inverse=True)
    lab = np.repeat(patch.reshape(-1), 3)
    v = np.asarray(m.triangles)[joined].reshape(-1, 3)
    count = np.bincount(lab, minlength=len(ids))
    mean = np.stack([np.bincount(lab, v[:, i], len(ids)) for i in range(3)], axis=1) / count[:, None]
    d = v - mean[lab]
    cov = np.stack([np.bincount(lab, d[:, i] * d[:, j], len(ids)) for i in range(3) for j in range(3)], axis=1)
    axis = np.linalg.eigh(cov.reshape(-1, 3, 3))[1][:, :, 1]     # ascending: the normal, the width, the length
    along = (d * axis[lab]).sum(axis=1)
    low, high = np.full(len(ids), np.inf), np.full(len(ids), -np.inf)
    np.minimum.at(low, lab, along)
    np.maximum.at(high, lab, along)
    out[joined] = (high - low)[patch.reshape(-1)]
    return out


def _cut_by_stone(m: trimesh.Trimesh, pairs: np.ndarray, stones) -> np.ndarray:
    """Which face pairs are both the cut of one of these stones: each face parallel to a facet of the stone, facing it,
    and lying on the stone's surface within SEAT_PLAY_MM. Their creases are the stone's own, however they look."""
    cut = np.zeros(len(pairs), bool)
    if not len(pairs) or not len(stones):
        return cut
    import export                                            # here: export imports this module
    tri, normals = m.triangles, m.face_normals
    for stone in stones:
        gem = export.gem_mesh(stone.to_export() if hasattr(stone, 'to_export') else stone)
        lo, hi = gem.bounds[0] - SEAT_PLAY_MM, gem.bounds[1] + SEAT_PLAY_MM
        faces = np.unique(pairs[~cut])
        faces = faces[((tri[faces] >= lo) & (tri[faces] <= hi)).all(axis=(1, 2))]
        if not len(faces):
            continue
        _, far, _ = trimesh.proximity.closest_point(gem, tri[faces].reshape(-1, 3))
        faces = faces[far.reshape(-1, 3).max(axis=1) <= SEAT_PLAY_MM]
        facing = -(normals[faces] @ gem.face_normals.T).min(axis=1)          # 1: the face looks straight at a facet
        cut |= np.isin(pairs, faces[facing >= math.cos(math.radians(SEAT_PARALLEL_DEG))]).all(axis=1)
    return cut


def coarse_faceting(m: trimesh.Trimesh, t: np.ndarray, stones=()) -> dict:
    """`faceting` of the module docstring: {'n': creases that may be a curve cut coarsely, 'places': up to 5 of the
    2 mm cells holding the most, [{'at': [x, y, z], 'n': creases there}]}. `t`: m.face_adjacency_angles (rad).
    `stones`: the stones the builder declares (StonePlacement or export.Stone): the creases their seats cut are theirs."""
    adj = m.face_adjacency
    flat = adj[t <= math.radians(FLAT_DEG)]
    n = len(m.faces)
    g = sparse.coo_matrix((np.ones(len(flat)), (flat[:, 0], flat[:, 1])), shape=(n, n))
    count, patch = sparse.csgraph.connected_components(g, directed=False)
    width = np.zeros(count)
    width[patch] = _flat_width(m, t)
    tri = m.triangles                                     # a triangle that is a facet of its own: its least height
    longest = np.linalg.norm(tri - np.roll(tri, 1, axis=1), axis=2).max(axis=1)
    alone = np.bincount(patch)[patch] == 1
    width[patch[alone]] = (2 * m.area_faces / np.maximum(longest, 1e-12))[alone]
    band = (t >= math.radians(CREASE_DEG)) & (t < math.radians(COARSE_MAX_DEG))
    a, b = patch[adj[band, 0]], patch[adj[band, 1]]
    sense = m.face_adjacency_convex[band].astype(int)
    # per (facet, sense): the facets it meets on such a crease that are like it, and whether their turns agree
    deg = np.tile(np.degrees(t[band]), 2)
    ours, theirs, way = np.concatenate([a, b]), np.concatenate([b, a]), np.tile(sense, 2)
    alike = np.maximum(width[ours], width[theirs]) < FACET_LIKE * np.minimum(width[ours], width[theirs])
    ours, theirs, way, deg = ours[alike], theirs[alike], way[alike], deg[alike]
    met = np.unique(np.stack([ours, theirs, way], 1), axis=0)
    runs = np.zeros((count, 2), int)
    np.add.at(runs, (met[:, 0], met[:, 2]), 1)
    least, most = np.full((count, 2), np.inf), np.full((count, 2), -np.inf)
    np.minimum.at(least, (ours, way), deg)
    np.maximum.at(most, (ours, way), deg)
    runs[most - least > FACET_TURN_DEG] = 0
    # ... and how much of each facet's outline is such creases: a facet of a coarse curve is bounded by them
    length = np.linalg.norm(np.diff(m.vertices[m.face_adjacency_edges], axis=1)[:, 0], axis=1)
    turns = t > math.radians(FLAT_DEG)
    outline, creased = (np.bincount(patch[adj[sel]].ravel(), np.repeat(length[sel], 2), count) for sel in (turns, band))
    cut = creased >= FACET_OUTLINE * outline
    low, high = np.minimum(width[a], width[b]), np.maximum(width[a], width[b])
    coarse = ((runs[a, sense] >= 2) & (runs[b, sense] >= 2) & cut[a] & cut[b] & (low > PRINTER['detail_edge_mm'])
              & (high < FACET_LIKE * low))
    found = np.flatnonzero(band)[coarse]
    found = found[~_cut_by_stone(m, adj[found], stones)]
    mid = m.vertices[m.face_adjacency_edges[found]].mean(axis=1)
    if not len(mid):
        return {'n': 0, 'places': []}
    _, cell, held = np.unique(np.floor(mid / SPOT_CELL_MM), axis=0, return_inverse=True, return_counts=True)
    cell = cell.reshape(-1)
    return {'n': int(len(mid)), 'places': [{'at': [round(float(x), 2) for x in np.median(mid[cell == c], axis=0)],
                                            'n': int(held[c])} for c in np.argsort(-held)[:5]]}


def _wide(h) -> np.ndarray:
    """Pairs whose facets are wider than the printer's detail edge; none when they are too few to be a surface."""
    wide = h > PRINTER['detail_edge_mm']
    return wide if wide.sum() >= WIDE_MIN_SHARE * len(h) else np.zeros(len(h), bool)


def _turn_pairs(t, h, off, wide) -> np.ndarray:
    """The pairs the printer's turn grade reads: facets wide by their own extent `h`, or also by the flat facet they are
    part of (`wide`, PC-10), whichever p95 is worse. Counting more pairs must never make a surface read better: the flat
    facets' narrow triangles once thinned a ring's share of bad pairs from refused to passed."""
    return max((_wide(x) & off for x in (h, wide)), key=lambda sel: _pct(t[sel], GRADE_PCT))


def _graded(t, kappa, h, off, wide) -> dict:
    """What each printer grade reads over smooth pairs: {grade: (which pairs, a value per pair in PRINTER's unit)}."""
    return {'chord': (np.ones(len(h), bool), kappa * h ** 2 / 8.0 * 1e3),
            # facet size across the curvature: a long side along a straight ruling is not a print problem
            'edge': (kappa >= 1.0 / DETAIL_R_MM, h),
            'turn': (_turn_pairs(t, h, off, wide), np.degrees(t))}


def graded_pairs(m: trimesh.Trimesh) -> dict:
    """Where each printer grade of `measure` reads: {grade of PRINTER_GRADES: (edge midpoints (n, 3), values (n,))},
    the very pairs and values its p95 is taken over (um, mm, deg as in PRINTER)."""
    if not len(m.face_adjacency):
        return {g: (np.zeros((0, 3)), np.zeros(0)) for g in PRINTER_GRADES}
    t, kappa, h, smooth, band, mid, _, _, wide = _facet_pairs(m)
    graded = _graded(*_pair_view((t, kappa, h, smooth, band, wide), np.ones(len(t), bool)))
    return {g: (mid[smooth][sel], values[sel]) for g, (sel, values) in graded.items()}


def _pair_view(pairs, sel):
    """The smooth pairs among `sel`: their turn (rad), curvature (1/mm), facet extent across the edge (mm) and
    whether they lie off the feature lines; and the width of the flat facets they join (mm)."""
    t, kappa, h, smooth, band, wide = pairs
    s = smooth & sel
    return t[s], kappa[s], h[s], ~band[s], wide[s]


_EMPTY = (np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0, bool), np.zeros(0))
_NO_FEATURES = {'lines': 0, 'length_mm': 0.0, 'share': 0.0, 'used': True}


def _stats(t, kappa, h, off, wide=None) -> dict:
    """chord_um, turn_deg, turn_wide_deg, turn_surface_deg, detail_edge_mm, resolvable_mm over smooth facet pairs
    (module docstring); `off` marks the pairs off the feature lines. `wide`: the width of the flat facets each pair joins; None: h."""
    wide = h if wide is None else wide
    graded = _graded(t, kappa, h, off, wide)
    sag, de, turn = (values[sel] for sel, values in (graded[g] for g in ('chord', 'edge', 'turn')))
    return {'chord_um': {'p95': round(_pct(sag, GRADE_PCT), 2), 'max': round(float(sag.max(initial=0)), 2)},
            'turn_deg': round(math.degrees(_pct(t, GRADE_PCT)), 2),
            'turn_wide_deg': round(math.degrees(_pct(t[_wide(wide)], GRADE_PCT)), 2),
            'turn_surface_deg': round(_pct(turn, GRADE_PCT), 2),
            'detail_edge_mm': {'p95': round(_pct(de, GRADE_PCT), 4), 'max': round(float(de.max(initial=0)), 4),
                               'n': int(len(de))},
            'resolvable_mm': round(FEATURE_EDGES * _pct(de, GRADE_PCT), 3)}


def _region(m: trimesh.Trimesh, mask: np.ndarray, adj: np.ndarray, pairs) -> dict:
    """measure()'s numbers on the faces in `mask`: density over their own area, the rest over pairs inside it."""
    F = int(mask.sum())
    area = float(m.area_faces[mask].sum())
    out = {'faces': F, 'area_mm2': round(area, 2), 'faces_per_mm2': round(F / area, 3) if area > 0 else 0.0}
    if pairs is None or not F:
        return out | _stats(*_EMPTY)
    return out | _stats(*_pair_view(pairs, mask[adj[:, 0]] & mask[adj[:, 1]]))


def _lower_wing(m: trimesh.Trimesh, t: np.ndarray) -> np.ndarray:
    """Per adjacent pair: the larger, over its two faces, of the face's lower other edge turn (rad). A ridge on two
    smooth sides reads low; a sliver with a second edge on the same seam still reads its smooth edge."""
    adj = m.face_adjacency
    P, F = len(t), len(m.faces)
    slots = np.full((F, 3), P)                       # each face's pairs; P = no neighbour there (open edge)
    fill = np.zeros(F, int)
    for k in (0, 1):
        order = np.argsort(adj[:, k], kind='stable')
        f = adj[order, k]
        pos = np.arange(len(f)) - np.searchsorted(f, f) + fill[f]
        ok = pos < 3
        slots[f[ok], pos[ok]] = order[ok]
        np.add.at(fill, f, 1)
    tt = np.append(t, np.inf)
    out = np.zeros(P)
    for k in (0, 1):
        s = slots[adj[:, k]]
        w = np.where(s == np.arange(P)[:, None], np.inf, tt[s]).min(axis=1)
        out = np.maximum(out, np.where(np.isfinite(w), w, 0.0))
    return out


def feature_band(m: trimesh.Trimesh, t: np.ndarray | None = None) -> tuple[np.ndarray, dict]:
    """Pairs touching a feature line (a designed edge or a boolean seam; module docstring, `turn_surface_deg`), and
    {'lines', 'length_mm'} of the lines found. `t`: m.face_adjacency_angles (rad), when already computed."""
    t = m.face_adjacency_angles if t is None else t
    E = m.face_adjacency_edges
    nv = len(m.vertices)
    cand = (t > math.radians(SEAM_DEG)) & (t >= SEAM_RATIO * _lower_wing(m, t))
    ce = E[cand]
    if not len(ce):
        return np.zeros(len(t), bool), {'lines': 0, 'length_mm': 0.0}
    g = sparse.coo_matrix((np.ones(len(ce)), (ce[:, 0], ce[:, 1])), shape=(nv, nv))
    g = ((g + g.T) > 0).tocsr()
    deg = np.diff(g.indptr)
    nc, lab = sparse.csgraph.connected_components(g, directed=False)
    V = m.vertices
    length = np.bincount(lab[ce[:, 0]], weights=np.linalg.norm(V[ce[:, 0]] - V[ce[:, 1]], axis=1), minlength=nc)
    vs = np.unique(ce)
    nvert = np.bincount(lab[vs], minlength=nc)
    branch = np.bincount(lab[vs], weights=deg[vs] >= 3, minlength=nc)
    d2 = np.where(deg == 2)[0]                       # where the line runs on: how sharply does it bend there
    nb = g.indices[g.indptr[d2][:, None] + np.arange(2)]
    a, b = V[nb[:, 0]] - V[d2], V[nb[:, 1]] - V[d2]
    cosab = (a * b).sum(axis=1) / np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-15)
    straight = 180.0 - np.degrees(np.arccos(np.clip(cosab, -1, 1))) <= SEAM_BEND_DEG
    # (a line runs on through at least one vertex: a lone edge is a facet, not a feature)
    smooth_run = np.bincount(lab[d2], weights=straight, minlength=nc) >= 0.8 * np.maximum(
        np.bincount(lab[d2], minlength=nc), 1)
    line = (length >= SEAM_MIN_MM) & (branch <= SEAM_BRANCH * np.maximum(nvert, 1)) & smooth_run
    on = np.zeros(nv, bool)
    on[vs] = line[lab[vs]]
    return on[E].any(axis=1), {'lines': int(line[np.unique(lab[vs])].sum()), 'length_mm': round(float(length[line].sum()), 2)}


def kept_mask(mesh: trimesh.Trimesh, reference: trimesh.Trimesh, tol: float = 1e-4) -> np.ndarray:
    """Faces of `mesh` that come unchanged from `reference` (all three vertices on a reference vertex, within `tol`
    mm): on a paved sculpt, the Tripo-kept surface as against the CAD seats and beads the booleans added. A boolean
    keeps the vertices it does not cut (manifold3d, float32 round trips well under 0.1 um); a reference triangle the
    cut split gets new vertices and reads as not kept, a sliver of the cut's seam."""
    from scipy.spatial import cKDTree
    d, _ = cKDTree(np.asarray(reference.vertices)).query(np.asarray(mesh.vertices), distance_upper_bound=tol)
    on = np.isfinite(d)
    return on[np.asarray(mesh.faces)].all(axis=1)


SPOT_CELL_MM = 2.0     # fine detail is grouped in cells this wide; one crop shows one cell
SPOT_MIN_R_MM = 0.1    # radii below this are boolean slivers and seams, not a feature a factory can see


def finest_spots(mid, nrm, r, h, n: int, centroid, cell: float = SPOT_CELL_MM) -> list[dict]:
    """Up to n places of finest curved detail from the fine pairs of `measure`: their edge midpoints `mid`, summed
    face normals `nrm`, radius `r` and facet size across the curve `h`. Pairs are grouped in `cell`-mm cells and the
    cells ranked by sum(1/r) (many small radii: beads, prong tips, milgrain, scroll ends). Cells next to a chosen one
    are skipped, so the crops show different places. A cell's view normal is its mean face normal, or the direction
    from the piece's centroid where the normals cancel."""
    keep = r >= SPOT_MIN_R_MM
    mid, nrm, r, h = mid[keep], nrm[keep], r[keep], h[keep]
    if not len(r):
        return []
    key = np.floor(mid / cell).astype(np.int64)
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    score = np.bincount(inv, weights=1.0 / r, minlength=len(uniq))
    out, taken = [], []
    for c in np.argsort(-score):
        if len(out) >= n:
            break
        if any(np.abs(uniq[c] - t).max() <= 1 for t in taken):
            continue
        sel = inv == c
        centre = np.median(mid[sel], axis=0)
        v = nrm[sel].sum(axis=0)
        if np.linalg.norm(v) < 0.2 * sel.sum():
            v = centre - np.asarray(centroid, float)
        v = v / max(np.linalg.norm(v), 1e-12)
        taken.append(uniq[c])
        out.append({'centre': [round(float(x), 4) for x in centre], 'normal': [round(float(x), 4) for x in v],
                    'radius_mm': round(float(np.median(r[sel])), 4), 'pairs': int(sel.sum()),
                    'detail_edge_mm': round(_pct(h[sel], 95), 4)})
    return out


def chord_error_vs(mesh: trimesh.Trimesh, sdf, n: int = 200_000, seed: int = 0) -> dict:
    """Distance (um) from the facets to an exact surface given as a signed distance function sdf(points) -> (n,):
    p95 and max over `n` area-uniform samples. For CAD parts whose exact surface is known (tests, CadQuery solids)."""
    pts, _ = trimesh.sample.sample_surface(mesh, n, seed=seed)
    dist = np.abs(np.asarray(sdf(pts), dtype=float))
    return {'p95': round(_pct(dist, 95) * 1e3, 2), 'max': round(float(dist.max()) * 1e3, 2)}


def printer_ready(m: dict, bar: dict = PRINTER) -> dict:
    """Grade against printer resolution (issue #280 item 2): {'pass': bool, 'fails': [...]}."""
    fails = []
    if m['chord_um']['p95'] > bar['chord_um']:
        fails.append(f"chord p95 {m['chord_um']['p95']} um > {bar['chord_um']}")
    if m['detail_edge_mm']['p95'] > bar['detail_edge_mm']:
        fails.append(f"detail edge p95 {m['detail_edge_mm']['p95']} mm > {bar['detail_edge_mm']}")
    # measurements stored before turn_surface_deg / turn_wide_deg: the stricter number they have
    turn = m.get('turn_surface_deg', m.get('turn_wide_deg', m['turn_deg']))
    if turn > bar['turn_deg']:
        fails.append(f"turn p95 {turn} deg > {bar['turn_deg']}")
    f = m.get('faceting') or {}
    if f.get('n'):
        where = ', '.join(f"{p['n']} at ({p['at'][0]}, {p['at'][1]}, {p['at'][2]})" for p in f['places'])
        fails.append(f"faceting not proven: {f['n']} creases of {CREASE_DEG:g} to {COARSE_MAX_DEG:g} deg run on "
                     f"like a curve cut coarsely: {where}")
    for name, r in (m.get('regions') or {}).items():   # every region on its own: dense beads can't buy a coarse sculpt
        if r.get('faces'):
            fails += [f'{name}: {f}' for f in printer_ready(r, bar)['fails']]
    return {'pass': not fails, 'fails': fails}


PRINTER_GRADES = {'chord': 'chord p95', 'edge': 'detail edge p95', 'turn': 'turn p95'}


def printer_regressions(before: dict, after: dict, bar: dict = PRINTER) -> list[str]:
    """The printer bar no worse: the grades (chord, detail edge, turn; whole mesh) the `before` measure passed and
    the `after` one fails, as fail texts. A step may not turn a deliverable that passed into one that fails (#312
    finish, #351 lighten: CB08's scoop read turn 4.49° → 20.07°)."""
    def grades(m):
        fails = printer_ready({k: v for k, v in m.items() if k != 'regions'}, bar)['fails']
        return {g: next((f for f in fails if f.startswith(p)), None) for g, p in PRINTER_GRADES.items()}
    b, a = grades(before), grades(after)
    return [f'printer {a[g]} (passed before)' for g in PRINTER_GRADES if b[g] is None and a[g] is not None]


def _scalar(m: dict, key: str) -> float:
    v = m[key]
    return float(v['p95'] if isinstance(v, dict) else v)


def not_worse(engine: dict, designer: dict, slack: dict = SLACK) -> dict:
    """Launch-gate part C axis 'detail': the engine's file against the designer's file of the same design. Density
    may not fall below the designer's (times slack); chord error, detail edge and resolvable feature may not exceed
    it (times slack). {'pass': bool, 'worse': {metric: (engine, designer)}}."""
    worse = {}
    for k, s in slack.items():
        a, b = _scalar(engine, k), _scalar(designer, k)
        bad = a < b * s if k == 'faces_per_mm2' else a > b * s and a > 0
        if bad:
            worse[k] = (a, b)
    return {'pass': not worse, 'worse': worse}


def floor_check(m: dict, floor: dict = DESIGNER) -> dict:
    """A blind job (no designer file) against the median designer file of the calibration (DESIGNER)."""
    worse = {}
    for k, ref in floor.items():
        if ref is None:
            continue
        a = _scalar(m, k)
        if (a < ref) if k == 'faces_per_mm2' else (a > ref):
            worse[k] = (a, ref)
    return {'pass': not worse, 'worse': worse}


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    out = None
    if '--json' in args:
        i = args.index('--json')
        out = Path(args[i + 1])
        del args[i:i + 2]
    res = {}
    for p in args:
        mesh = trimesh.load(p, force='mesh')
        res[Path(p).name] = m = measure(mesh)
        print(Path(p).name, json.dumps(m), 'printer', printer_ready(m))
    if out:
        out.write_text(json.dumps(res, indent=1))
    return res


if __name__ == '__main__':
    main()
