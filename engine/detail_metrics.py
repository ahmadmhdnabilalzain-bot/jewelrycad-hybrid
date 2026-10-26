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
    turn_wide_deg          the same over facets wider across the curve than the printer's detail edge (PRINTER, 0.1 mm):
                           the CAD standard lets a small radius (a bead) turn more between facets narrower than the
                           printer resolves, so the printer bar grades this one.
    detail_edge_mm         p95 / max facet size across the curvature on fine curved detail (local radius <= DETAIL_R_MM:
                           beads, prong tips, milgrain, scroll ends). A printer at 25-50 um resolves facets longer than
                           0.1 mm there. A long side along a straight ruling (a sweep's length) is not counted.
    resolvable_mm          the smallest feature the facets can carry: FEATURE_EDGES edges across at the p95 detail edge.
    regions                (with `regions={name: face mask}`) the numbers above per region, over the facet pairs inside
                           it; `printer_ready` grades each region too. `kept_mask(mesh, reference)` marks the faces a
                           paved sculpt kept from its Tripo reference, so the sculpt is graded apart from its CAD.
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

CREASE_DEG = 40.0      # adjacent facets turning more than this meet on a designed edge, not on a curve
FLAT_DEG = 0.05        # below this the pair is flat (planar regions say nothing about chord error)
DETAIL_R_MM = 1.0      # local radius at or below this: fine curved detail (bead Ø0.35-0.65, prong tips, milgrain)
FEATURE_EDGES = 3      # edges across a feature for it to read as its shape and not a facet
PRINTER = {'chord_um': 10.0, 'detail_edge_mm': 0.10, 'turn_deg': 5.0}   # issue #280 item 2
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


def measure(mesh: trimesh.Trimesh, spots: int = 0, regions: dict | None = None) -> dict:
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
        return out | _stats(np.zeros(0), np.zeros(0), np.zeros(0)) | ({'finest': []} if spots else {}) | (
            {'regions': {k: _region(m, np.asarray(v, bool), adj, None) for k, v in regions.items()}}
            if regions is not None else {})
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
    pairs = (t, kappa, h, smooth)
    out |= _stats(*_pair_view(pairs, np.ones(len(t), bool)))
    if spots:
        radius = np.full(len(t), np.inf)
        radius[smooth] = 1.0 / kappa[smooth]
        fine = smooth & (radius <= DETAIL_R_MM)
        mid = e.mean(axis=1)[fine]
        nrm = m.face_normals[adj[fine, 0]] + m.face_normals[adj[fine, 1]]
        out['finest'] = finest_spots(mid, nrm, radius[fine], h[fine], spots, m.centroid)
    if regions is not None:
        out['regions'] = {k: _region(m, np.asarray(v, bool), adj, pairs) for k, v in regions.items()}
    return out


def _pair_view(pairs, sel):
    """The smooth pairs among `sel`: their turn (rad), curvature (1/mm) and facet extent across the edge (mm)."""
    t, kappa, h, smooth = pairs
    s = smooth & sel
    return t[s], kappa[s], h[s]


def _stats(t, kappa, h) -> dict:
    """chord_um, turn_deg, turn_wide_deg, detail_edge_mm, resolvable_mm over smooth facet pairs (module docstring)."""
    sag = kappa * h ** 2 / 8.0
    fine = kappa >= 1.0 / DETAIL_R_MM
    de = h[fine]   # facet size across the curvature: a long side along a straight ruling is not a print problem
    wide = h > PRINTER['detail_edge_mm']
    return {'chord_um': {'p95': round(_pct(sag, 95) * 1e3, 2), 'max': round(float(sag.max(initial=0)) * 1e3, 2)},
            'turn_deg': round(math.degrees(_pct(t, 95)), 2),
            'turn_wide_deg': round(math.degrees(_pct(t[wide], 95)), 2),
            'detail_edge_mm': {'p95': round(_pct(de, 95), 4), 'max': round(float(de.max(initial=0)), 4),
                               'n': int(fine.sum())},
            'resolvable_mm': round(FEATURE_EDGES * _pct(de, 95), 3)}


def _region(m: trimesh.Trimesh, mask: np.ndarray, adj: np.ndarray, pairs) -> dict:
    """measure()'s numbers on the faces in `mask`: density over their own area, the rest over pairs inside it."""
    F = int(mask.sum())
    area = float(m.area_faces[mask].sum())
    out = {'faces': F, 'area_mm2': round(area, 2), 'faces_per_mm2': round(F / area, 3) if area > 0 else 0.0}
    if pairs is None or not F:
        return out | _stats(np.zeros(0), np.zeros(0), np.zeros(0))
    return out | _stats(*_pair_view(pairs, mask[adj[:, 0]] & mask[adj[:, 1]]))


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
    turn = m.get('turn_wide_deg', m['turn_deg'])  # measurements stored before turn_wide_deg: the stricter number
    if turn > bar['turn_deg']:
        fails.append(f"turn p95 {turn} deg > {bar['turn_deg']}")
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
