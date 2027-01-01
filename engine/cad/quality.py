"""The CAD quality gate (analysis/FULL_CAD.md track G, issue #294): what a piece must pass before it is delivered.

A fail escalates (engine/escalate.py) and is never delivered (ledger #50). The gate composes the engine's calibrated
measures; it adds the stone geometry checks no other module made:

    stones      every stone sits in a real seat (export.gem_mesh's faceted body against the metal):
                - sunk: metal fills more than STONE['sunk'] of the stone's volume: no seat was cut (a "fake" stone
                  painted onto metal, the melted Tripo stone the founder saw);
                - floating: no metal within STONE['contact_mm'] of the stone: nothing holds it;
                - not cradled: the metal touches it from one side only (the contacts' widest angular gap about the
                  table normal is over STONE['max_gap_deg']: a stone a side wall touches falls out the other way);
                - not retained: the metal over the girdle (prong tip, bead, bezel lip, channel lip, tension notch)
                  leaves more than STONE['hold_gap_deg'] of the stone open, so it can lift out that side;
                - clash: two stone bodies overlap.
    gauges      engine/castability.py: a FAIL (thickness under the designer floors, open shells, debris, a nested
                shell) is not a castable piece. Flow WARNs stay warnings, as everywhere in the engine. #194's wall
                gate (a warn patch's thinnest point under its class's fail floor) is reported with places, not
                gated: it rejects proven designer files in every class (WALL_GATE_CLASSES).
    surface     lumpy surfaces: engine/finish_metrics.house_level (polish residual and normal jitter at the house
                bar) and engine/finish_surface's plain-metal wobble (`polish`, POLISH): the RMS residual of a local
                quadric within 0.12 mm on plain metal, at the bar of the designer set. That second number is what
                separates a Tripo skin from a designer's file (analysis/QUALITY_GATE.md); house_level alone does
                not (PART_C.md §2).
    detail      engine/detail_metrics: printer_ready (every region), and against the designer file of the same design
                when one exists (not_worse), else the median designer floor (floor_check) without the face density:
                exact CAD needs few facets on a flat face, so the density is read on curved detail (detail_edge_mm,
                resolvable_mm), not per mm² (#57).
    edges       soft edges where the intent is crisp: the delivered mesh's edge crispness against its own exact-CAD
                union (`intent`, e.g. Assembly.to_mesh() before finish / lighten / repair) and against the designer
                file's (PART_C.md: crispness is design-dependent, so it is only graded against the same design).

    provenance  no raw reference surface is delivered (ledger #59): the share of the delivered mesh's vertices that
                sit on a vertex of the Tripo reference (`reference`, in the job's frame) is at most
                PROVENANCE['max_share']. A CAD build shares none; the mesh path delivering the sketch shares ~all.
                Graded only when the caller passes the reference.

    content     the design is built (engine/cad/content.py, Phase 0 step 0.4): every element the reading asks for is
                present and substantial: the stones the reading counts, a head dense with metal where it names
                filigree / lattice / granulation, a motif, relief or pavé field, and (with the job's sketch) at least
                content.CONTENT['sketch_area'] of the sketch's head surface (`sketch`). Graded only when the caller
                passes the reading (`reading`); the other checks never saw whether the design was built (agent 15's plain band
                in place of a filigree sunflower passed them all).

    Missing seats: `expected_stones` (the design intent's stone count) fails the stones check when fewer stones
    were placed than the intent asks for (a seat the build dropped).

    Every reject names its check, the place (a point in the piece's frame, mm) and the number against its bar
    (`rejects`, `reject_text`; the founder's bar G4).

    gate(mesh, stones, ...) → {'verdict': 'pass' | 'escalate', 'failing': [check, ...], 'rejects': [...],
                               'checks': {...}, 'seconds': {...}}
    gate_assembly(asm, ...) → the same on an Assembly (its own union is the intent).

Every check can be skipped (checks=...) or given a precomputed report (castability=...), so a job that already ran
castability does not run it twice.

The job calls one hook, step_quality(...), in engine/job.py's Steps convention ((result, report) with a verdict):
'fail' escalates, never delivered. See its docstring for the call.
"""
from __future__ import annotations

import math

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, QhullError, cKDTree

STONE = {
    "sunk": 0.08,          # share of the stone's volume inside metal: prongs and beads bite the crown edge (≈ 1-4 %
    #                        on a designer pavé seat), a stone with no seat cut is ≈ 40-60 % in metal
    "culet": 0.005,        # ... and of its volume below the girdle: the pavilion's lower part stands free, a band or post
    #                        in it chips the culet as the stone is pressed home (STONES-02)
    "culet_below": 0.15,   # ... from this far under the girdle, x the stone's width (above it the seat bears on it)
    "contact_mm": 0.06,    # metal this close to the stone's surface touches it (a seat's fit tolerance)
    "max_gap_deg": 150.0,  # the contacts must surround the stone: their widest angular gap about its axis
    "spacing_mm": 0.01,    # sampling of the stone and the metal near it; at 0.02 a bead's shallow bite was hit or missed by chance
    "clash_mm3": 1e-3,     # two stone bodies overlapping by more than this clash
    "wall_rise_mm": 0.05,  # a wall setting's wall must rise this far past the girdle top to be closed over it
    "hold_places": 3,      # separate places a bead-set stone is held at
    "hold_gap_deg": 150.0,  # the widest bare arc of the metal over the girdle: see bare_arc_deg
}
GIRDLE = 0.03  # girdle thickness / W (export.CUTS)
WALL_SETTINGS = ("bezel", "flush", "channel", "tension")  # the wall past the girdle holds the stone
#                                                            (export names variants: halo_bezel, bezel_cup, ...)


def wall_setting(setting) -> bool:
    return any(w in str(setting or "") for w in WALL_SETTINGS)
# soft edges: the delivered piece may lose at most this share of its intent's / the designer's edge crispness
CRISP_KEEP = 0.85
EDGE_SHARE_MAX = 0.9
CHECKS = ("stones", "gauges", "surface", "detail", "edges", "provenance", "blemish", "content")
# lumpy surfaces: engine/finish_surface.curvature_noise's plain-metal wobble (µm), calibrated on 49 designer STLs and
# 15 raw Tripo GLBs (repaired, the mesh the job holds; analysis/finish/calibration.jsonl, analysis/QUALITY_GATE.md):
# - broad plain metal (plain_frac >= 0.25): designer max 0.345 (fivestone; 47 files), raw Tripo min 0.935 (CB09)
#   -> 0.40, the roughest designer file + 16 %. The finish's house bar (finish_surface.HOUSE, 0.6) let the engine's
#   finished-Tripo W2 (0.442, the founder's "horrible" sample) and W3 (0.401) through;
# - little plain metal (0.05 <= plain_frac < 0.25: filigree, pavé, figures): the plain points sit beside features and
#   read more residual; designer max 0.946 (KOCANLı filigree), raw Tripo min 1.30 (CB02) -> 1.1;
# - under 0.05 nothing plain to read (1.stl's 0.3 %, CB18's 0.03 %): not graded.
POLISH = {"plain_min": 0.05, "broad_plain": 0.25, "noise_um_broad": 0.40, "noise_um_narrow": 1.1}
PROVENANCE = {"tol_mm": 1e-3, "max_share": 0.01}
# #194's wall gate (gauge_check): the classes where a warn patch's minimum under the class fail floor fails. Empty:
# calibrated on the designer set it rejects proven files in every class (wire: 03; plate: 1 (154), 1 (158); shank:
# dragon's coils at 0.015-0.07 mm), so sub-floor walls are reported (`sub_floor_walls`, with places), not gated, and
# castability's grading against proven files (bridges, webs, the solid-shank floor) is the gauge floor.
WALL_GATE_CLASSES: tuple = ()
PLACE_MIN_SAMPLES = 12  # a 2 mm cell of fewer samples is no place to name (unless every cell is that small)


def _export_stone(s):
    return s.to_export() if hasattr(s, "to_export") else s


def stone_body(s) -> trimesh.Trimesh:
    """The faceted body of a StonePlacement (or export.Stone): girdle centre at `position`, table along `direction`."""
    import export
    return export.gem_mesh(_export_stone(s))


def export_frame(s):
    """(x, y, d): the stone's length axis, width axis and table normal, as export.gem_mesh builds it."""
    import export
    return export._frame(s)


def _metal_near(metal: trimesh.Trimesh, lo, hi, spacing: float, centres: cKDTree | None = None):
    """Surface samples of the metal in the box lo..hi (the faces whose centres fall in it). centres: a KD-tree of
    metal.triangles_center, so a piece with hundreds of stones does not scan every face per stone."""
    c = metal.triangles_center
    if centres is not None:
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        idx = np.asarray(centres.query_ball_point((lo + hi) / 2, float(np.linalg.norm(hi - lo)) / 2), int)
        idx = idx[np.all((c[idx] >= lo) & (c[idx] <= hi), axis=1)] if len(idx) else idx
    else:
        idx = np.nonzero(np.all((c >= lo) & (c <= hi), axis=1))[0]
    if not len(idx):
        return np.zeros((0, 3))
    sub = metal.submesh([idx], append=True)
    n = int(np.clip(sub.area / spacing ** 2, 200, 400_000))
    return np.asarray(trimesh.sample.sample_surface(sub, n, seed=0)[0]) if sub.area > 0 else np.zeros((0, 3))


def culet_in_metal(metal_man, stone_man, stone, rules: dict = STONE) -> float:
    """The volume (mm3) of the stone's lower pavilion inside the metal."""
    d = np.asarray(stone.direction, float)
    d /= np.linalg.norm(d)
    W = min(stone.dims)
    level = float(np.asarray(stone.position, float) @ d) - (0.5 * GIRDLE + rules["culet_below"]) * W
    return float((stone_man.trim_by_plane((-d).tolist(), -level) ^ metal_man).volume())


def within(surface: np.ndarray, points: np.ndarray, reach: float) -> np.ndarray:
    """Which `points` lie within `reach` of a sample of `surface`. The search stops just past `reach`: most of the
    metal round a stone is farther, and finding how much farther cost 30 times the whole answer."""
    return cKDTree(surface).query(points, distance_upper_bound=reach * (1 + 1e-9))[0] <= reach


def inside_volumes(metal_man, mans, centres) -> np.ndarray:
    """Each stone body's volume inside the metal, from ONE boolean: all stones (unioned) ∩ metal, its pieces
    assigned to the stone whose centre is nearest (a per-stone boolean against the whole piece costs ~0.15 s each,
    minutes on a 200-stone pavé piece)."""
    import manifold3d as m3d
    out = np.zeros(len(mans))
    inter = m3d.Manifold.batch_boolean(list(mans), m3d.OpType.Add) ^ metal_man
    if inter.volume() <= 0:
        return out
    boxes = np.array([np.r_[m.bounding_box()] for m in mans])  # (n, 6): min xyz, max xyz
    nearest = cKDTree(np.asarray(centres, float))
    V, F, piece_of, volumes, lo, hi = _pieces(inter)
    order = np.argsort(piece_of, kind="stable")
    ends = np.cumsum(np.bincount(piece_of, minlength=len(volumes)))
    for p, v in enumerate(volumes):
        near = np.nonzero(np.all(boxes[:, :3] <= hi[p], axis=1) & np.all(boxes[:, 3:] >= lo[p], axis=1))[0]
        if len(near) == 1 or (len(near) and v < SLIVER_MM3):  # a sliver at a seat's wall is not worth a split
            out[near[0]] += v
        elif len(near):  # a bead or wall touching several stones: split it exactly (a small piece, cheap booleans)
            f = F[order[ends[p - 1] if p else 0:ends[p]]]
            used, f = np.unique(f, return_inverse=True)
            piece = m3d.Manifold(m3d.Mesh64(V[used], f.reshape(-1, 3).astype(np.uint64)))
            if piece.status() != m3d.Error.NoError:
                raise ValueError(f"a piece of metal inside the stones is not a solid: {piece.status()}")
            for k in near:
                out[k] += float((piece ^ mans[k]).volume())
        else:
            out[nearest.query((lo[p] + hi[p]) / 2)[1]] += v
    return out


def _pieces(man):
    """A manifold's separate shells: vertices, faces, the shell of each face, and per shell its signed volume and its
    box. Manifold.decompose() rebuilds a whole solid per shell: on the thousands of slivers of 290 pavé seats it did
    not finish in 7 minutes."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    mesh = man.to_mesh64()
    V, F = np.asarray(mesh.vert_properties, float)[:, :3], np.asarray(mesh.tri_verts, np.int64)
    n = len(V)
    a, b = np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]]
    count, shell = connected_components(coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(n, n)), directed=False)
    piece_of = shell[F[:, 0]]
    T = V[F] - V.mean(axis=0)
    volumes = np.bincount(piece_of, np.einsum("ij,ij->i", T[:, 0], np.cross(T[:, 1], T[:, 2])) / 6, minlength=count)
    lo, hi = np.full((count, 3), np.inf), np.full((count, 3), -np.inf)
    np.minimum.at(lo, shell, V)
    np.maximum.at(hi, shell, V)
    return V, F, piece_of, volumes, lo, hi


def inside_convex(body: trimesh.Trimesh, pts, tol: float = 1e-6) -> np.ndarray:
    """Points inside a convex body (a faceted gem): behind every face plane. A ray test (trimesh.contains) on the
    metal points near a centre stone took minutes on H1."""
    pts = np.asarray(pts, float)
    if not len(pts):
        return np.zeros(0, bool)
    n = body.face_normals
    d = np.einsum("ij,ij->i", n, body.triangles[:, 0])
    out = np.ones(len(pts), bool)
    for c in range(0, len(pts), 200_000):
        out[c:c + 200_000] = np.all(pts[c:c + 200_000] @ n.T <= d + tol, axis=1)
    return out


SLIVER_MM3 = 1e-6  # a shell of metal inside a stone smaller than this is the boolean's dust
ON_EDGE_MM = 0.0002 # metal ending at the girdle's upper edge is over nothing; rounding puts it a hair above (ours)
SQUARE_CUTS = ("princess", "emerald", "asscher", "radiant", "baguette", "square", "trillion")


def girdle_rho(shape, u, v):
    """Where (u, v) = (x / half-length, y / half-width) sits against the cut's girdle outline: < 1 inside it, 1 on
    it. Rounds and ovals are ellipses; square cuts are rectangles, so a corner claw over a princess's corner (an
    ellipse would put it outside, at 1.41) holds it; a cushion is a rounded square (the 4-norm); a lozenge is its own
    four sides (the 1-norm); pears and marquises use the ellipse, an envelope of their outline."""
    signed_u = np.asarray(u, float)
    u, v = np.abs(signed_u), np.abs(np.asarray(v, float))
    if shape in SQUARE_CUTS:
        return np.maximum(u, v)
    if shape == "cushion":
        return (u ** 4 + v ** 4) ** 0.25
    if shape == "wedge":  # the cushion's rounded square, narrowed towards -x as seats.stone_outline draws it
        import seats
        v = v / seats.wedge_taper(np.clip(signed_u, -1.0, 1.0))
        return (u ** 4 + v ** 4) ** 0.25
    if shape == "lozenge":
        return u + v
    return np.hypot(u, v)


def girdle_depth(body: trimesh.Trimesh, position, x, y, u, v) -> np.ndarray:
    """How far (mm) inside the stone's own girdle outline each point (u, v) lies, negative outside: the outline is
    the hull of the faceted body seen down its axis. girdle_rho's ellipse for a pear put the claws of its broad end
    outside the stone."""
    rel = body.vertices - np.asarray(position, float)
    edges = ConvexHull(np.c_[rel @ x, rel @ y]).equations  # (n, 3): unit normal outwards, offset
    return -(np.c_[u, v] @ edges[:, :2].T + edges[:, 2]).max(axis=1, initial=-np.inf)


def holding_points(body: trimesh.Trimesh, stone, points: np.ndarray, rules: dict = STONE) -> np.ndarray:
    """Of the metal touching the stone, what reaches over it: above the girdle and more than contact_mm inside the
    girdle outline."""
    x, y, d = export_frame(stone)
    rel = points - np.asarray(stone.position, float)
    over = (rel @ d > 0.5 * GIRDLE * min(stone.dims) + ON_EDGE_MM) & (
        girdle_depth(body, stone.position, x, y, rel @ x, rel @ y) > rules["contact_mm"])
    return points[over]


def hold_places(body: trimesh.Trimesh, stone, points: np.ndarray, rules: dict = STONE) -> int:
    """How many separate places hold the stone: clusters of the same metal bare_arc_deg measures."""
    held = holding_points(body, stone, points, rules)
    if not len(held):
        return 0
    _, first = np.unique(np.round(held / 0.02).astype(np.int64), axis=0, return_index=True)  # thinned: speed only
    held = held[first]
    pairs = cKDTree(held).query_pairs(0.05, output_type="ndarray")
    graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(held), len(held)))
    return int(connected_components(graph, directed=False)[0])


def bare_arc_deg(body: trimesh.Trimesh, stone, points: np.ndarray, rules: dict = STONE) -> float:
    """The widest arc (deg, about the stone's axis) with no metal over the girdle: the one measure of retention,
    for every checker. `points`: surface points of the metal touching the stone (n, 3); those above the girdle and
    more than contact_mm inside the girdle outline hold, edge to edge of the metal. `body`, `stone`: the faceted
    stone and its export.Stone. When all holding metal lies within a half turn the stone can slide or tip out of the
    open side, so the arc must stay under 180; STONE['hold_gap_deg'] = 150 keeps a margin (CC-01)."""
    x, y, _d = export_frame(stone)
    rel = holding_points(body, stone, points, rules) - np.asarray(stone.position, float)
    u, v = rel @ x, rel @ y
    L, W = stone.dims
    if stone.shape == "round":
        return max_angular_gap(np.arctan2(v / W, u / L))
    outline = (body.vertices - np.asarray(stone.position, float)) @ np.c_[x, y]
    return _outline_arc_deg(outline, np.c_[u, v])


def _outline_arc_deg(outline: np.ndarray, held: np.ndarray) -> float:
    """A stone that is not round, where an angle from the middle says little: join the holding points by straight
    lines; the nearest of these lines to the stone's axis, as a share of the stone's half width that way (negative: the
    axis lies outside them), told as the bare arc a round stone has at that share, cos(arc / 2)."""
    try:
        lines = ConvexHull(held).equations  # (n, 3): unit normal outwards, offset
    except (QhullError, ValueError):  # no three points off one line: nothing closes round the stone
        return 360.0
    reach = (outline @ lines[:, :2].T).max(axis=0)
    share = float(np.min(-lines[:, 2] / reach))
    return float(2 * np.degrees(np.arccos(np.clip(share, -1.0, 1.0))))


def rho_per_mm(shape: str, L: float, W: float) -> float:
    """How much girdle_rho changes over 1 mm square to the girdle's side: one over the side's distance from the axis,
    which is half the width, but nearer on a lozenge."""
    return 2 * math.hypot(L, W) / (L * W) if shape == "lozenge" else 2 / W


def max_angular_gap(angles_rad) -> float:
    """The widest gap (degrees) between angles on the circle; 360 for none or one."""
    a = np.sort(np.mod(np.asarray(angles_rad, float), 2 * math.pi))
    if len(a) < 2:
        return 360.0
    gaps = np.diff(np.r_[a, a[0] + 2 * math.pi])
    return float(np.degrees(gaps.max()))


def _xyz(p) -> list:
    return [round(float(v), 2) + 0.0 for v in p]           # + 0.0: a place just under zero reads 0, not -0


def reject(check: str, what: str, where, value, bar, unit: str = "") -> dict:
    """One reason a piece is not delivered (founder bar G4): the check, what failed, the place (a point in the
    piece's frame, mm, or 'whole piece') and the number against its bar."""
    return {"check": check, "what": what, "where": _xyz(where) if where is not None and not isinstance(where, str)
            else (where or "whole piece"), "value": value, "bar": bar, "unit": unit}


def reject_text(r: dict) -> str:
    w = r["where"]
    at = f"at ({w[0]:g}, {w[1]:g}, {w[2]:g}) mm" if isinstance(w, list) else f"on the {w}"
    return f"{r['check']}: {r['what']} {r['value']}{r['unit']} vs bar {r['bar']}{r['unit']} {at}"


def worst_cell(P, vals, higher_is_worse: bool = True, cell: float = 2.0, min_n: int = PLACE_MIN_SAMPLES):
    """The cell-mm cube whose median value is worst: (its points' median position, that median)."""
    P, vals = np.asarray(P, float), np.asarray(vals, float)
    ok = np.isfinite(vals)
    P, vals = P[ok], vals[ok]
    if not len(vals):
        return None, None
    key = np.floor(P / cell).astype(np.int64)
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    best, at = None, None
    counts = np.bincount(inv)
    need = min(min_n, int(counts.max()))  # a coarse mesh has few samples per cell: its fullest cells count
    for c in range(len(uniq)):
        sel = inv == c
        if counts[c] < need:
            continue
        m = float(np.median(vals[sel]))
        if best is None or (m > best if higher_is_worse else m < best):
            best, at = m, np.median(P[sel], axis=0)
    return at, best


def wobble_map(mesh: trimesh.Trimesh, radius: float = 0.12, seed: int = 0):
    """finish_surface's plain-metal wobble per query point: (points, residual µm), plain metal only."""
    import finish_surface as FS
    P, N, _ = FS.samples(mesh, radius / 6.5, seed)
    tree = cKDTree(P)
    qi = FS._queries(len(P))
    Pc, Nc, _ = FS.samples(mesh, FS.PLAIN_R / 6.5, seed + 3)
    tc = cKDTree(Pc)
    rms, plain = np.empty(len(qi)), np.zeros(len(qi), bool)
    for c in FS._chunks(len(qi)):
        q, qn = P[qi[c]], N[qi[c]]
        _, idx, ok = FS._neighbours(tree, q, 128, radius)
        coef, res, w, _, _ = FS.quadric_fit(q, qn, P, N, idx, ok)
        rms[c] = np.sqrt((w * res ** 2).sum(1) / np.maximum(w.sum(1), 1)) * 1000
        _, idc, okc = FS._neighbours(tc, q, 128, FS.PLAIN_R)
        d_, e_, f_ = coef[:, 3], coef[:, 4] / 2, coef[:, 5]
        kmax = 2 * (np.abs(d_ + f_) / 2 + np.sqrt(((d_ - f_) / 2) ** 2 + e_ ** 2))
        plain[c] = (FS._spread(qn, Nc, idc, okc) <= FS.FEATURE_DEG) & (kmax <= 1 / (2 * radius))
    return P[qi][plain], rms[plain]


def soft_edge_map(mesh: trimesh.Trimesh, spacing: float = 0.03, seed: int = 0):
    """finish_surface.edge_crispness per feature point: (points, turn radius mm)."""
    import finish_surface as FS
    P, N, s = FS.samples(mesh, spacing, seed)
    tree = cKDTree(P)
    N = FS.denoised_normals(P, N, tree, 1.6 * s)
    qi = FS._queries(len(P))
    rad, spread = np.full(len(qi), np.inf), np.empty(len(qi))
    for c in FS._chunks(len(qi)):
        q, qn = P[qi[c]], N[qi[c]]
        d, idx, ok = FS._neighbours(tree, q, 128, 6 * s)
        spread[c] = FS._spread(qn, N, idx, ok)
        dots = np.einsum("nkj,nj->nk", N[idx], qn)
        use = ok & (dots > -0.5) & (d >= 2.0 * s)
        rate = np.where(use, np.arccos(np.clip(dots, -1, 1)) / np.where(use, d, 1.0), 0.0).max(1)
        rad[c] = 1.0 / np.maximum(rate, 1e-6)
    feat = spread > FS.FEATURE_DEG
    return P[qi][feat], rad[feat]


def coarse_map(mesh: trimesh.Trimesh):
    """detail_metrics' chord error per smooth facet pair: (edge midpoints, sag µm)."""
    import detail_metrics as DM
    m = mesh
    if not len(m.face_adjacency):
        return np.zeros((0, 3)), np.zeros(0)
    t, adj = m.face_adjacency_angles, m.face_adjacency
    e = m.vertices[m.face_adjacency_edges]
    ev = e[:, 1] - e[:, 0]
    elen = np.linalg.norm(ev, axis=1)
    u = ev / np.maximum(elen, 1e-12)[:, None]
    dv = m.triangles_center[adj[:, 0]] - m.triangles_center[adj[:, 1]]
    dperp = np.linalg.norm(dv - (dv * u).sum(axis=1)[:, None] * u, axis=1)
    sm = (t > math.radians(DM.FLAT_DEG)) & (t < math.radians(DM.CREASE_DEG)) & (dperp > 0) & (elen > 0)
    fa = m.area_faces
    h = np.maximum(2 * fa[adj[:, 0]], 2 * fa[adj[:, 1]]) / np.maximum(elen, 1e-12)
    sag = (t / np.maximum(dperp, 1e-12)) * h ** 2 / 8.0 * 1000
    return e.mean(axis=1)[sm], sag[sm]


def stone_checks(metal_man, stones, rules: dict = STONE, expected: int | None = None) -> dict:
    """Every stone against the metal (a manifold3d Manifold). {'pass', 'stones', 'problems', 'rows'}.
    expected: the design intent's stone count; fewer placed stones is a missing seat."""
    import seats
    stones = list(stones)
    missing, rejects = [], []
    if expected is not None and len(stones) < expected:
        missing = [f"missing seats: {len(stones)} of the intent's {expected} stones placed"]
        rejects.append(reject("stones", "missing seats: stones placed", None, len(stones), expected))
    if not stones:
        return {"pass": not missing, "stones": 0, "problems": missing, "rows": [], "rejects": rejects}
    metal = seats.manifold_to_trimesh(metal_man)
    bodies = [stone_body(s) for s in stones]
    mans = [seats.trimesh_to_manifold(b) for b in bodies]
    insides = inside_volumes(metal_man, mans, [b.centroid for b in bodies])
    centres = cKDTree(metal.triangles_center)
    rows, problems = [], []
    for k, (s, b, sm) in enumerate(zip(stones, bodies, mans)):
        se = _export_stone(s)
        vol = float(sm.volume())
        inside = float(min(insides[k], vol)) if vol > 0 else 0.0
        lo, hi = b.bounds[0] - 0.5, b.bounds[1] + 0.5
        M = _metal_near(metal, lo, hi, rules["spacing_mm"], centres)
        n = int(np.clip(b.area / rules["spacing_mm"] ** 2, 300, 60_000))
        S = np.asarray(trimesh.sample.sample_surface(b, n, seed=0)[0])
        # the metal touching the stone: within contact_mm of its surface, or inside it (a prong tip biting the crown)
        touch = np.zeros(len(M), bool)
        if len(M):
            touch = within(S, M, rules["contact_mm"])
            if inside > 0:
                touch |= inside_convex(b, M)
        T = M[touch]
        x, y, d = export_frame(se)
        rel = T - np.asarray(se.position, float)
        L, W = se.dims
        rho = girdle_rho(se.shape, (rel @ x) / (L / 2), (rel @ y) / (W / 2))  # 1 on the girdle outline
        gap = max_angular_gap(np.arctan2(rel @ y, rel @ x)[rho > 0.3]) if len(T) else 360.0
        # retained: metal over the crown, inside the girdle outline (prong tip, bead, a lip over the crown). A seat
        # wall standing beside the girdle (rho >= 1) holds nothing up, except in a wall setting (bezel, flush,
        # channel, tension), where the CAD wall rising past the girdle is what the setter burnishes or closes over it.
        # That wall stands off the sloping crown until it is burnished (H1's collet: 0.04 mm off the girdle, rising
        # 0.4 mm past it, yet ~0.2 mm from the crown), so it is read on all the metal near the stone, not only on the
        # metal touching it, and it must go round the stone (a wall on one side holds nothing).
        girdle_half = 0.5 * GIRDLE * W
        per_mm = rho_per_mm(se.shape, L, W)
        hold_gap = bare_arc_deg(b, se, T, rules)
        retained = hold_gap <= rules["hold_gap_deg"]
        if not retained and wall_setting(se.setting) and len(M):
            rm = M - np.asarray(se.position, float)
            rho_m = girdle_rho(se.shape, (rm @ x) / (L / 2), (rm @ y) / (W / 2))
            wall = (rm @ d > girdle_half + rules["wall_rise_mm"]) & (rho_m < 1.0 + (rules["contact_mm"] + 0.1) * per_mm)
            retained = bool(wall.any()) and max_angular_gap(np.arctan2(rm[wall] @ y, rm[wall] @ x)) <= rules[
                "max_gap_deg"]
        places = hold_places(b, se, T, rules) if se.setting == "pave" else None
        row = {"stone": k, "shape": se.shape, "size_mm": list(se.size_mm), "setting": se.setting,
               "metal_share": round(inside / vol, 4) if vol > 0 else None, "contacts": int(touch.sum()),
               "max_gap_deg": round(gap, 1), "hold_gap_deg": round(hold_gap, 1),
               "retained": retained}
        why = []
        tag = f"stone {k} ({se.shape} {'×'.join(f'{x:g}' for x in se.size_mm)} {se.setting})"
        pos = se.position
        if vol > 0 and inside / vol > rules["sunk"]:
            why.append(f"sunk: {100 * inside / vol:.0f} % of the stone inside metal (no seat cut)")
            rejects.append(reject("stones", f"{tag} sunk, share inside metal", pos, round(100 * inside / vol, 1),
                                  round(100 * rules["sunk"], 1), " %"))
        deep = culet_in_metal(metal_man, sm, se, rules) / vol if vol > 0 and inside / vol > rules["culet"] else 0.0
        if deep > rules["culet"]:
            why.append(f"culet buried: {100 * deep:.1f} % of the stone, below its girdle, inside metal")
            rejects.append(reject("stones", f"{tag} culet buried, share inside metal", pos, round(100 * deep, 2),
                                  round(100 * rules["culet"], 2), " %"))
        if not touch.any():
            why.append("floating: no metal touches it")
            # the gap to the nearest metal: its surface points near the stone, else the nearest vertex of the piece
            dmin = float(cKDTree(S).query(M)[0].min()) if len(M) else float(cKDTree(S).query(metal.vertices)[0].min())
            rejects.append(reject("stones", f"{tag} floating, nearest metal", pos, round(dmin, 3),
                                  rules["contact_mm"], " mm"))
        else:
            if gap > rules["max_gap_deg"]:
                why.append(f"not cradled: the metal touches one side only (gap {gap:.0f}°)")
                rejects.append(reject("stones", f"{tag} not cradled, contact gap", pos, round(gap, 1),
                                      rules["max_gap_deg"], "°"))
            if not retained:
                why.append(f"not retained: no metal over the girdle round {hold_gap:.0f}° of it")
                rejects.append(reject("stones", f"{tag} not retained, gap in the metal over the girdle", pos,
                                      round(hold_gap, 1), rules["hold_gap_deg"], "°"))
        if places is not None and 0 < places < rules["hold_places"]:  # none at all is "not retained"
            why.append(f"held at {places} places, {rules['hold_places']} are needed: add a bead on its open side")
            rejects.append(reject("stones", f"{tag} held at too few places", pos, places, rules["hold_places"]))
        row["problems"] = why
        rows.append(row)
        problems += [f"stone {k} ({se.shape} {'×'.join(f'{x:g}' for x in se.size_mm)} {se.setting}): {w}" for w in why]
    # clashes: stone bodies overlapping each other (neighbours only)
    P = np.array([b.centroid for b in bodies])
    R = np.array([0.5 * float(np.max(b.extents)) for b in bodies])
    clashes = []
    for i, j in sorted(cKDTree(P).query_pairs(2 * float(R.max()))):
        if np.linalg.norm(P[i] - P[j]) >= R[i] + R[j]:
            continue
        ov = float((mans[i] ^ mans[j]).volume())
        if ov > rules["clash_mm3"]:
            clashes.append((i, j, round(ov, 4)))
            problems.append(f"stones {i} and {j} overlap ({ov:.3f} mm³)")
            rejects.append(reject("stones", f"stones {i} and {j} overlap", (P[i] + P[j]) / 2, round(ov, 4),
                                  rules["clash_mm3"], " mm³"))
    problems = missing + problems
    return {"pass": not problems, "stones": len(stones), "problems": problems, "rows": rows,
            "clashes": clashes, "rejects": rejects}


def gauge_check(mesh: trimesh.Trimesh, kind=None, karat=None, report=None, solid=None, stones=()) -> dict:
    """castability's verdict: FAIL is not castable; WARN passes (flow warnings, as in every engine step)."""
    if report is None:
        import castability as CA
        report, _ = CA.analyse(np.asarray(mesh.triangles), kind=kind, karat=karat, solid=solid, scale=1.0, stones=stones)
    checks = report.get("checks") or {}
    fails = [k for k, c in checks.items() if (c or {}).get("verdict") == "fail"]
    if report.get("verdict") == "fail" and not fails:
        fails = [report.get("reason") or "fail"]
    rejects = []
    # the wall gate of #194 (job.step_wall_gate, dropped from PR #199 into this track): castability grades a thin
    # patch by its median and reports its minimum, so a 0.11 mm skin over H3's finger graded 'warn' (#194 run 4).
    # Every warn patch whose minimum is under its class's fail floor is reported with its place (`sub_floor_walls`);
    # it fails only in WALL_GATE_CLASSES, which the designer calibration left empty (see there). Tips are never
    # counted: designer files ship them far thinner (p1 0.08-0.38 mm, analysis/D_classic_rings_sizing).
    import castability as CA
    floor = {c: v["fail"] for c, v in CA.THRESHOLDS.items() if isinstance(v, dict) and "fail" in v}
    t = checks.get("thickness") or {}
    thin = [x for x in (t.get("locations") or []) if x.get("kind") != "tip" and x.get("level") != "fail"
            and x.get("class") in floor and x.get("thickness_mm") is not None
            and float(x["thickness_mm"]) < floor[x["class"]]]
    walls = [x for x in thin if x.get("class") in WALL_GATE_CLASSES]
    if walls and "thickness" not in fails:
        fails.append("thickness")
    for x in walls[:5]:
        rejects.append(reject("gauges", f"wall: {x.get('class')} {x.get('kind') or 'patch'} under its fail floor",
                              x.get("centre"), x["thickness_mm"], floor[x["class"]], " mm"))
    for k in fails:
        c = checks.get(k) or {}
        locs = [x for x in (c.get("locations") or []) if x.get("level") == "fail"]
        for key in ("open_surfaces", "islands", "nested_shells", "fusing_pairs", "thin_prongs", "sealed_cavities"):
            locs += [x for x in (c.get(key) or []) if isinstance(x, dict)]
        reasons = c.get("reasons") or [report.get("reason") or k]
        if locs:
            for x in locs[:5]:
                where = x.get("centre") or x.get("point") or x.get("center")
                val = x.get("thickness_mm", x.get("gap_mm", x.get("area_mm2", x.get("volume_mm3"))))
                rejects.append(reject("gauges", f"{k}: {x.get('class') or reasons[0]}", where, val,
                                      x.get("floor_mm", x.get("fail_floor_mm", "castable")), " mm"
                                      if "thickness_mm" in x or "gap_mm" in x else ""))
        else:
            ex = {e: v for e, v in (report.get("extremes") or {}).items() if e.startswith(k)}
            rejects.append(reject("gauges", f"{k}: {reasons[0]}", None, next(iter(ex.values()), report.get("reason")),
                                  "not fail"))
    return {"pass": not fails, "verdict": report.get("verdict"), "failing": fails,
            "reason": report.get("reason"), "rejects": rejects,
            "sub_floor_walls": [{k: x.get(k) for k in ("class", "kind", "thickness_mm", "centre")} for x in thin]}


def polish_check(mesh: trimesh.Trimesh, noise: dict | None = None, rules: dict = POLISH) -> dict:
    """The plain-metal wobble against POLISH (the bar depends on how much plain metal there is to read it on)."""
    import finish_surface as FS
    n = noise or FS.curvature_noise(mesh, coarse=None)
    v, plain = n.get("noise_um"), float(n.get("plain_frac") or 0.0)
    if v is None or plain < rules["plain_min"]:
        return {"pass": True, "graded": False, "noise_um": v, "plain_frac": round(plain, 4)}
    bar = rules["noise_um_broad"] if plain >= rules["broad_plain"] else rules["noise_um_narrow"]
    ok = v <= bar
    return {"pass": ok, "graded": True, "noise_um": v, "plain_frac": round(plain, 4), "bar_um": bar,
            "failing": [] if ok else [f"plain-metal wobble {v:g} um > {bar:g} um (plain {100 * plain:.0f} %): a lumpy "
                                      f"skin, not a polished CAD surface"]}


def surface_check(mesh: trimesh.Trimesh, measured: dict | None = None, polish: dict | None = None) -> dict:
    import finish_metrics as FM
    m = measured or FM.measure(mesh, parts=("surface",))
    h = FM.house_level(m)
    failing = list(h["failing"])
    # house_level skips what it cannot measure; a surface that is edge nearly everywhere has no face to read the
    # polish on: a crumpled mesh, not a CAD piece (designer files read edge on 4-40 % of the surface)
    if m.get("surface_noise_um") is None and (m.get("edge_share") or 0) > EDGE_SHARE_MAX:
        failing.append(f"edge_share {m.get('edge_share')} > {EDGE_SHARE_MAX}: no smooth surface to polish")
    pol = polish if polish is not None else polish_check(mesh)
    failing += pol.get("failing", [])
    rejects = []
    if failing:
        P, v = wobble_map(mesh)
        at, worst = worst_cell(P, v)
        bad = {k: r for k, r in h["metrics"].items() if not r.get("ok", True)} if isinstance(h.get("metrics"), dict) \
            else {}
        for k, r in bad.items():
            rejects.append(reject("surface", f"lumpy surface: {k}", at, r.get("value"), r.get("bar"),
                                  " um" if k.endswith("_um") else "°" if k.endswith("_deg") else ""))
        if not pol["pass"]:
            rejects.append(reject("surface", f"lumpy skin: plain-metal wobble (worst 2 mm cell {worst:.2f} um)"
                                  if worst is not None else "lumpy skin: plain-metal wobble", at, pol["noise_um"],
                                  pol["bar_um"], " um"))
        if any(f.startswith("edge_share") for f in failing):
            rejects.append(reject("surface", "crumpled: edge share", None, m.get("edge_share"), EDGE_SHARE_MAX))
    return {"pass": not failing, "failing": failing, "metrics": h["metrics"], "measured": m, "polish": pol,
            "rejects": rejects}


def provenance_check(mesh: trimesh.Trimesh, reference: trimesh.Trimesh | None, rules: dict = PROVENANCE,
                     sketched: bool = False) -> dict:
    """Raw reference (Tripo) surface in the delivered mesh: the share of its vertices on a reference vertex.
    sketched: the piece was designed from a sketch, so a missing reference is a warning, not a check without a case."""
    if reference is None:
        warn = "a sketch exists, but not in the piece's frame: not checked for raw reference surface"
        return {"pass": True, "graded": False, **({"warning": warn} if sketched else {})}
    d, _ = cKDTree(np.asarray(reference.vertices)).query(np.asarray(mesh.vertices),
                                                         distance_upper_bound=rules["tol_mm"])
    on = np.isfinite(d)
    share = float(on.mean()) if len(d) else 0.0
    ok = share <= rules["max_share"]
    rejects = [] if ok else [reject("provenance", "raw reference (Tripo) surface: share of vertices",
                                    np.median(np.asarray(mesh.vertices)[on], axis=0), round(100 * share, 1),
                                    round(100 * rules["max_share"], 1), " %")]
    return {"pass": ok, "graded": True, "share": round(share, 4), "rejects": rejects,
            "failing": [] if ok else [f"{100 * share:.1f} % of the vertices are the raw reference's (ledger #59: "
                                      f"Tripo is a reference only)"]}


def detail_check(mesh: trimesh.Trimesh, designer: trimesh.Trimesh | None = None, measured: dict | None = None,
                 regions: dict | None = None, stones=()) -> dict:
    """stones: the piece's own, so that the creases their seats cut are not read as a coarse curve."""
    import detail_metrics as DM
    m = measured or DM.measure(mesh, regions=regions, stones=stones)
    pr = DM.printer_ready(m)
    out = {"printer": pr, "measured": {k: v for k, v in m.items() if k != "regions"}}
    fails = list(pr["fails"])
    if designer is not None:
        nw = DM.not_worse(m, DM.measure(designer))
        out["vs_designer"] = nw
        fails += [f"{k} {a:g} vs designer {b:g}" for k, (a, b) in nw["worse"].items()]
    else:
        fl = DM.floor_check(m, {k: v for k, v in DM.DESIGNER.items() if k != "faces_per_mm2"})
        out["designer_floor"] = fl
        fails += [f"{k} {a:g} vs the median designer {b:g}" for k, (a, b) in fl["worse"].items()]
    rejects = []
    if fails:
        P, sag = coarse_map(mesh)
        at, worst = worst_cell(P, sag)
        for f in fails:
            if f.startswith("faceting"):      # its own place and count, not the coarsest chord cell (PC-10)
                seen = m["faceting"]
                rejects.append(reject("detail", f"less detail: {f}", seen["places"][0]["at"], seen["n"], 0))
                continue
            val, bar = _value_bar(f)
            if "turn" in f:           # where facets turn most (bench.facets): not the coarsest chord, a smooth place
                from bench import facets
                if places := facets.report(mesh, 1)["places"]:
                    here = places[0]
                    rejects.append(reject("detail", f"less detail: {f} ({here['pairs']} turned facet pairs in one 2 mm "
                                          f"cell, median {here['turn_deg']:g} deg)", here["at"], val, bar))
                    continue
            rejects.append(reject("detail", f"less detail: {f} (coarsest 2 mm cell: chord {worst:.1f} um)"
                                  if worst is not None else f"less detail: {f}", at, val, bar))
    return out | {"pass": not fails, "failing": fails, "rejects": rejects}


def _value_bar(text: str):
    """(value, bar) of a detail fail text: 'chord p95 57.8 um > 10.0', 'chord_um 30 vs designer 18.46'."""
    import re
    nums = re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", re.sub(r"p\d+", "", text))
    return (float(nums[0]), float(nums[-1])) if len(nums) >= 2 else (text, "pass")


def edge_check(mesh: trimesh.Trimesh, intent: trimesh.Trimesh | None = None,
               designer: trimesh.Trimesh | None = None, keep: float = CRISP_KEEP, measured: dict | None = None) -> dict:
    """Soft edges where the intent is crisp: crispness at least `keep` × the intent's (the piece's own exact CAD)
    and the designer's. With neither, nothing to grade against (crispness is design-dependent): pass, ungraded."""
    import finish_metrics as FM
    if intent is None and designer is None:
        return {"pass": True, "graded": False}
    m = measured or FM.measure(mesh, parts=("surface",))
    got = m.get("edge_crispness")
    out, fails = {"graded": True, "edge_crispness": got}, []
    for tag, ref in (("intent", intent), ("designer", designer)):
        if ref is None:
            continue
        want = FM.measure(ref, parts=("surface",)).get("edge_crispness")
        out[tag] = want
        if want is not None and (got is None or got < keep * want):
            fails.append(f"edge crispness {got} under {keep:g} × the {tag}'s {want}")
    rejects = []
    if fails:
        P, rad = soft_edge_map(mesh)
        at, worst = worst_cell(P, rad)
        if at is None:  # rounded off so far that no edge is left: the place is where the reference's crispest edge is
            ref = intent if intent is not None else designer
            at, _ = worst_cell(*soft_edge_map(ref), higher_is_worse=False)
        for tag in ("intent", "designer"):
            if out.get(tag) is not None and (got is None or got < keep * out[tag]):
                rejects.append(reject("edges", f"soft edges: crispness vs the {tag}'s (softest 2 mm cell turns over "
                                      f"{worst:.3f} mm)" if worst is not None else f"soft edges vs the {tag}'s",
                                      at, got if got is not None else 0.0, round(keep * out[tag], 3)))
    return out | {"pass": not fails, "failing": fails, "rejects": rejects}


def gate(mesh: trimesh.Trimesh, stones=(), *, metal=None, kind=None, karat=None, intent=None, designer=None,
         castability=None, regions=None, reference=None, expected_stones=None, reading=None, sketch=None, claims=None,
         rebuilt_from=None, checks=CHECKS, cut_by=None) -> dict:
    """Grade a delivered piece. mesh: the metal (trimesh, mm); stones: StonePlacements / export.Stones; metal: its
    manifold3d Manifold when the caller has one; reference: the Tripo sketch in the job's frame (provenance);
    expected_stones: the intent's stone count (missing seats); reading: the DesignSpec the piece was designed from
    (content); rebuilt_from: the framed sketch a general-body piece was rebuilt from (blemish; None: an exact build,
    not graded for it); claims: the reading's fields the build answers (cad.plan report); sketch: the Tripo sketch at any pose and scale (content: its head surface). Returns {'verdict': 'pass' | 'escalate', 'failing',
    'checks'}."""
    import time

    import seats
    out, secs, t0 = {}, {}, time.time()
    # castability gets the caller's exact CAD solid only: a Manifold made here from a shipped multi-shell mesh is
    # not castability's own repair of it (a designer ring, 1 (188), read clearance FAIL through it, WARN without)
    solid = metal
    if metal is None and "stones" in checks:
        metal = seats.trimesh_to_manifold(mesh)
    def timed(name, fn, *a, **kw):
        t = time.time()
        out[name] = fn(*a, **kw)
        secs[name] = round(time.time() - t, 2)

    if "stones" in checks:
        timed("stones", stone_checks, metal, stones, expected=expected_stones)
    if "gauges" in checks:
        timed("gauges", gauge_check, mesh, kind, karat, castability, solid=solid, stones=cut_by or stones)
    if "surface" in checks or "edges" in checks:
        import finish_metrics as FM
        t = time.time()
        fm = FM.measure(mesh, parts=("surface",))
        secs["finish_measure"] = round(time.time() - t, 2)
        if "surface" in checks:
            timed("surface", surface_check, mesh, fm)
        if "edges" in checks:
            timed("edges", edge_check, mesh, intent, designer, measured=fm)
    if "detail" in checks:
        timed("detail", detail_check, mesh, designer, regions=regions, stones=stones if cut_by is None else cut_by)
    if "provenance" in checks:
        timed("provenance", provenance_check, mesh, reference, sketched=sketch is not None)
    if "blemish" in checks:
        from cad import freeform_blemish as BL
        timed("blemish", BL.check, mesh, rebuilt_from, stones)
    if "content" in checks:
        from cad import content as CT
        timed("content", CT.check, mesh, stones, reading, sketch=sketch, claims=claims)
    secs["total"] = round(time.time() - t0, 2)
    failing = [k for k, c in out.items() if not c["pass"]]
    rejects = [r for k in failing for r in (out[k].get("rejects") or [])]
    for k in failing:  # never a reject without its reason (G4)
        if not out[k].get("rejects"):
            why = out[k].get("problems") or out[k].get("failing") or ["fail"]
            rejects.append(reject(k, str(why[0]), None, "fail", "pass"))
    return {"verdict": "escalate" if failing else "pass", "failing": failing, "rejects": rejects, "checks": out,
            "seconds": secs}


def gate_assembly(asm, **kw) -> dict:
    """gate() on an engine/cad Assembly: its mesh at production tessellation, its stones; the intent is its own union
    unless the caller passes the processed mesh as `mesh` (then the assembly's union is the intent)."""
    mesh = kw.pop("mesh", None)
    union = asm.to_mesh()
    if mesh is None:
        return gate(union, asm.stones(), **kw)
    kw.setdefault("intent", union)
    return gate(mesh, asm.stones(), **kw)


def step_quality(mesh, stones=(), kind="ring", karat=None, intent=None, designer=None, castability=None,
                 reference=None, expected_stones=None, metal=None, checks=CHECKS, reading=None, sketch=None, claims=None,
                 rebuilt_from=None):
    """The job's hook (engine/job.py Steps convention): (gate report, step report). The step's verdict is 'fail'
    when the gate escalates, so the job's escalation takes it and the piece is never delivered (ledger #50).

    Track A (cad_geometry, after step_cad_build and any castfix / weigh, before export and renders):

        q = steps.run('quality', Q.step_quality, mesh, gems, 'ring', karat, cad_mesh, None, cast_rep, sketch,
                      len(d['stones']), required=False, module_name='cad.quality')

    i.e. positional (mesh, stones, kind, karat, intent, designer, castability, reference, expected_stones). With
    `intent` the build's own Assembly mesh (edges graded against it), `reference` the sketch in the job's frame
    (step_cad_reference's repaired, canonicalised mesh), `castability` a report the job already holds. When the
    record's verdict is 'fail', the job escalates as on any failed required step."""
    karat = int(str(karat).lower().rstrip("k")) if karat is not None else None
    rep = gate(mesh, stones, metal=metal, kind=kind, karat=karat, intent=intent, designer=designer,
               castability=castability, reference=reference, expected_stones=expected_stones, reading=reading,
               sketch=sketch, claims=claims, rebuilt_from=rebuilt_from, checks=checks)
    record = {"verdict": "pass" if rep["verdict"] == "pass" else "fail", "gate": rep["verdict"],
              "failing": rep["failing"], "summary": summary(rep), "rejects": rep["rejects"][:20],
              "seconds": rep["seconds"],
              "checks": _brief(rep["checks"])}
    st = rep["checks"].get("stones")
    if st is not None:  # what verify.stone_seats reads for a full-CAD ring (it has no mesh-path seats step)
        record["stones"] = {"pass": st["pass"], "placed": st.get("stones"), "expected": expected_stones,
                            "problems": list(st.get("problems") or [])[:10],
                            "rows": [{k: r.get(k) for k in ("stone", "shape", "size_mm", "setting", "metal_share",
                                                            "max_gap_deg", "retained")} for r in st.get("rows") or []]}
    return rep, record


def _brief(checks: dict) -> dict:
    """The per-check verdicts and reasons, without the bulky measured dicts (for job reports)."""
    out = {}
    for k, c in checks.items():
        why = c.get("problems") or c.get("failing") or []
        out[k] = {"pass": c["pass"], **({"graded": c["graded"]} if "graded" in c else {}),
                  **({"why": list(map(str, why[:5]))} if why else {}),
                  **({"warning": c["warning"]} if c.get("warning") else {})}
    return out


def summary(rep: dict) -> str:
    if rep["verdict"] == "pass":
        return "quality gate: pass"
    rs = rep.get("rejects") or []
    return "quality gate: escalate (" + " | ".join(reject_text(r) for r in rs[:4]) + \
        (f" | +{len(rs) - 4} more" if len(rs) > 4 else "") + ")"
