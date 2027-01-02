"""House-level finish metrics (founder ledger #54, issue #196): the numbers that tell a Van Cleef & Arpels-level
CAD file from a lumpy one, measured the same way on the engine's output, the designer's STL and a raw Tripo mesh.

Every metric works on a closed or open triangle mesh in millimetres and does not depend on how finely the mesh is
tessellated: the surface is re-sampled at a fixed physical spacing, and every neighbourhood has a fixed radius in
mm. Lower is better unless stated.

    surface_noise_um     mirror polish: RMS residual of the surface from a local quadric (r 0.25 mm), median over the
                         surface away from edges. A polished surface is a smooth quadric at 0.25 mm; Tripo's
                         marching-cube ripple and lumps are not.
    normal_jitter_deg    the same at the normal level: median spread of the normals within 0.05 mm away from edges (faceting and ripple both show in a polished render as broken reflections).
    edge_crispness       HIGHER is better, 0..1: of the surface within 0.2 mm of an edge (normals spread > 45 deg),
                         the share that already turns > 45 deg within 0.05 mm, divided by the ratio a knife edge gives
                         (0.05 / 0.2), so a perfect edge reads ~1. A crisp CAD edge turns in a narrow band; a blurred AI
                         edge is a wide rounded roll. crisp_edge_share: the crisp surface / all of it.
    symmetry_error_mm    mean mirror distance across the best mirror plane (engine/symmetry.find_plane), and the
                         plane's score. Only meaningful for a design that is meant to be symmetric (the designer file
                         says so: if the designer is symmetric the engine must be too).
    repeated             beads, milgrain and prong tips (near-spherical convex caps, Ø0.3–1.3 mm): count, size CV and
                         nearest-neighbour spacing CV (machine-even = low CV).
    seats                stone seat pits (judge.pave_seat_layout's detector): count, diameter CV and depth CV
                         (stone seat height consistency).
    sharp_edge_share     wearability: share of the surface that turns more than 45 deg within 0.05 mm on a convex
                         (outward) crease: knife edges that catch skin and cloth (read on the contact zone by part C).

`measure(mesh)` returns all of them; `house_level(m, castability=...)` grades them against HOUSE (set on the
calibration in analysis/launch_gate/PART_C.md §2: every designer file passes, every raw Tripo mesh fails; the surface
metrics alone do NOT separate them, because a raw Tripo surface is smooth at 0.25 mm: the castable-solid requirement
does, and part C judges finish against the designer file of the same design). #197 (engine/finish.py)
imports this module to check its own output.

usage:
    uv run python engine/finish_metrics.py MESH [MESH ...] [--scale-to MM] [--json out.json]
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

SPACING_MM = 0.03          # dense re-sampling spacing (target); grows on very large pieces, see MAX_POINTS
MAX_POINTS = 1_500_000
QUERY_N = 8000             # surface points the neighbourhood statistics are evaluated on
R_NOISE = 0.25             # quadric fit radius for the polish residual
R_FINE, R_COARSE = 0.05, 0.20
EDGE_DEG = 45.0            # 90th-percentile normal spread above this: an edge (at R_COARSE: near one; at R_FINE: crisp)
SMOOTH_DEG = 12.0          # spread at R_COARSE below this: smooth surface (reported as smooth_share)
CAP_SPACING = 0.035        # curvature field spacing for caps (beads, prong tips)
CAP_K = 32
CAP_R = (0.12, 0.5)        # cap curvature radius window, mm: beads Ø0.43–0.65 (CONVENTIONS §3), domed prong tips
CAP_ANISO = 3.0            # k1/k2 below this: a dome, not a rolled edge
CAP_D = (0.30, 1.30)       # cap patch diameter window, mm
CAP_RES = 0.004            # quadric residual (mm) below this: a smooth dome

# House-level bar (analysis/launch_gate/PART_C.md §2): no worse than the worst production-proven designer file on each
# design-independent metric (40 designer files: the 29 decoded pairs + training_designer_stl.zip), with a small margin,
# AND a castable closed solid (engine/castability.py not FAIL: 0 of 47 designer files, every raw Tripo mesh fails).
# The design-dependent metrics (edge crispness: 0.04 on 011's filigree, 1.0 on a plain band; seat and spacing CVs;
# sharp edges; symmetry) are not an absolute bar: part C grades them against the designer file of the SAME design.
HOUSE = {
    "surface_noise_um": 20.0,      # designer max 19.3 (the 2.38 M-face sunflower); next 11.7 (011)
    "normal_jitter_deg": 4.5,      # designer max 4.05 (sunflower)
    "repeated_size_cv": 0.35,      # designer max 0.336 (rg230's graduated curls)
}
RELATIVE = ("edge_crispness", "crisp_edge_share", "sharp_edge_share", "repeated_spacing_cv", "seat_d_cv",
            "seat_depth_cv", "symmetry_error_mm")
HIGHER_IS_BETTER = {"edge_crispness"}


# ---------------------------------------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------------------------------------

def load(path, scale_to: float | None = None) -> trimesh.Trimesh:
    """STL / GLB / OBJ / 3DM-free mesh in mm. scale_to: rescale so the largest extent is this many mm (a raw Tripo
    GLB has no units; calibration scales it to its designer file's size)."""
    m = trimesh.load(str(path), force="mesh", process=False)
    if isinstance(m, trimesh.Scene):
        m = m.dump(concatenate=True)
    m = trimesh.Trimesh(np.asarray(m.vertices, float), np.asarray(m.faces), process=True)
    if scale_to:
        m.apply_scale(float(scale_to) / float(np.max(m.extents)))
    else:
        try:
            import units
            s, _ = units.detect(m.triangles)
            if s != 1.0:
                m.apply_scale(s)
        except Exception:  # units is optional here: the caller passes mm
            pass
    return m


# ---------------------------------------------------------------------------------------------------------
# Sampling and local geometry
# ---------------------------------------------------------------------------------------------------------

def samples(mesh: trimesh.Trimesh, spacing: float = SPACING_MM, max_points: int = MAX_POINTS, seed: int = 0):
    """Dense surface points with their face normals at about `spacing` mm. Returns (P, N, spacing used)."""
    area = float(mesh.area)
    n = int(min(max_points, max(50_000, area / spacing ** 2)))
    P, fi = trimesh.sample.sample_surface(mesh, n, seed=seed)
    N = np.asarray(mesh.face_normals)[fi]
    return np.asarray(P, float), N, math.sqrt(area / n)


def _spread_deg(N, idx_lists, q_normals=None, pct=90):
    """Per query: the pct-th percentile angle between its neighbours' normals and their mean normal."""
    out = np.zeros(len(idx_lists))
    for i, ids in enumerate(idx_lists):
        if len(ids) < 4:
            out[i] = np.nan
            continue
        nn = N[ids]
        m = nn.sum(0)
        m /= np.linalg.norm(m) + 1e-12
        out[i] = np.degrees(np.percentile(np.arccos(np.clip(nn @ m, -1, 1)), pct))
    return out


def _frames(normals):
    """Orthonormal (u, v, n) per normal."""
    n = normals / (np.linalg.norm(normals, axis=-1, keepdims=True) + 1e-12)
    a = np.where(np.abs(n[..., :1]) < 0.9, np.array([1.0, 0, 0]), np.array([0, 1.0, 0]))
    u = np.cross(n, a)
    u /= np.linalg.norm(u, axis=-1, keepdims=True) + 1e-12
    v = np.cross(n, u)
    return u, v, n


def _quadric(local):
    """Batched least squares z = a x² + b xy + c y² + d x + e y + f on (B, K, 3) local coordinates.
    Returns coefficients (B, 6) and the RMS residual (B,)."""
    x, y, z = local[..., 0], local[..., 1], local[..., 2]
    A = np.stack([x * x, x * y, y * y, x, y, np.ones_like(x)], -1)
    AtA = np.einsum("bki,bkj->bij", A, A) + 1e-12 * np.eye(6)
    Atz = np.einsum("bki,bk->bi", A, z)
    coef = np.linalg.solve(AtA, Atz[..., None])[..., 0]
    res = z - np.einsum("bki,bi->bk", A, coef)
    return coef, np.sqrt(np.mean(res ** 2, axis=1))


def _principal(coef):
    """Principal curvatures (k1 <= k2) of the fitted height field at its origin (small-slope approximation),
    signed so that a cap bulging along +n (outward) is NEGATIVE."""
    a, b, c = coef[:, 0], coef[:, 1], coef[:, 2]
    tr, det = 2 * (a + c), 4 * a * c - b * b
    disc = np.sqrt(np.maximum(tr * tr / 4 - det, 0))
    return tr / 2 - disc, tr / 2 + disc


def noise_and_edges(P, N, tree, rng, query_n=QUERY_N) -> dict:
    """Polish residual, normal jitter, edge crispness and the sharp-edge share on a random query subset."""
    q = rng.choice(len(P), min(query_n, len(P)), replace=False)
    Q = P[q]
    fine = tree.query_ball_point(Q, R_FINE, workers=-1)
    coarse = tree.query_ball_point(Q, R_COARSE, workers=-1)
    s_fine, s_coarse = _spread_deg(N, fine), _spread_deg(N, coarse)
    smooth = s_coarse < SMOOTH_DEG
    edge = s_coarse > EDGE_DEG
    face = ~edge               # the polish is read away from edges (a rippled surface is never "smooth", so not
    crisp = s_fine > EDGE_DEG  # only where the normals barely turn: everywhere that is not an edge)
    # quadric residual on the face queries, at most 400 neighbours inside R_NOISE (a random subset when more)
    res = []
    for i in np.nonzero(face)[0][:3000]:
        ids = np.asarray(tree.query_ball_point(Q[i], R_NOISE), int)
        ids = ids[N[ids] @ N[q[i]] > 0]      # not the far face of a sheet thinner than the radius
        if len(ids) < 12:
            continue
        if len(ids) > 400:
            ids = rng.choice(ids, 400, replace=False)
        u, v, n = _frames(N[ids].sum(0)[None])
        d = P[ids] - Q[i]
        loc = np.stack([d @ u[0], d @ v[0], d @ n[0]], -1)[None]
        res.append(_quadric(loc)[1][0])
    # a convex crease (wearability): the neighbours' mean lies behind the normal (the surface falls away on both sides)
    convex = np.zeros(len(q), bool)
    for i in np.nonzero(crisp)[0]:
        convex[i] = float((P[fine[i]].mean(0) - Q[i]) @ N[q[i]]) < 0
    n_edge = int(edge.sum())
    return {
        "surface_noise_um": round(1000 * float(np.median(res)), 2) if res else None,
        "surface_noise_p90_um": round(1000 * float(np.percentile(res, 90)), 2) if res else None,
        "normal_jitter_deg": round(float(np.nanmedian(_spread_deg(N, [fine[i] for i in np.nonzero(face)[0]],
                                                                  pct=50))), 2) if face.any() else None,
        # an ideal (knife) edge turns in a band R_FINE / R_COARSE as wide as its R_COARSE band: that ratio reads 1.0
        "edge_crispness": round(min(1.0, float(crisp.sum() / n_edge) * R_COARSE / R_FINE), 3) if n_edge >= 20 else None,
        "crisp_edge_share": round(float(crisp.mean()), 4),
        "edge_share": round(n_edge / len(q), 3),
        "smooth_share": round(float(smooth.mean()), 3),
        "sharp_edge_share": round(float(np.mean(crisp & convex)), 4),
    }


def caps(mesh: trimesh.Trimesh, seed: int = 1) -> dict:
    """Beads, milgrain and prong tips: connected patches where the surface is a near-spherical convex cap
    (both principal curvature radii within CAP_R, anisotropy < CAP_ANISO). Size = the patch's equivalent diameter;
    spacing = nearest-neighbour distance between patch centres. On the designer rings rg154 / rg193 / pavedome the
    beads read Ø0.55 / 0.61 / 0.32 with size CV 0.09–0.13; their raw Tripo meshes 0.18–0.24 (or none: melted)."""
    P, N, s = samples(mesh, CAP_SPACING, max_points=1_200_000, seed=seed)
    tree = cKDTree(P)
    _, nb = tree.query(P, CAP_K, workers=-1)
    k1, k2, rr = np.zeros(len(P)), np.zeros(len(P)), np.zeros(len(P))
    for lo in range(0, len(P), 100_000):
        sl = slice(lo, lo + 100_000)
        u, v, n = _frames(N[nb[sl]].sum(1))
        d = P[nb[sl]] - P[sl][:, None]
        loc = np.stack([np.einsum("bkj,bj->bk", d, u), np.einsum("bkj,bj->bk", d, v),
                        np.einsum("bkj,bj->bk", d, n)], -1)
        coef, rr[sl] = _quadric(loc)
        k1[sl], k2[sl] = _principal(coef)
    # outward cap: both curvatures negative (bulging along +n), radii in the window, near-spherical, and a smooth
    # dome (a box corner also bends both ways, but no quadric fits it)
    cap = (k2 < -1.0 / CAP_R[1]) & (k1 > -1.0 / CAP_R[0]) & (k1 / np.minimum(k2, -1e-9) < CAP_ANISO) \
        & (rr < CAP_RES)
    idx = np.nonzero(cap)[0]
    none = {"count": 0, "size_cv": None, "spacing_cv": None, "median_d_mm": None}
    if len(idx) < 4:
        return none
    pairs = cKDTree(P[idx]).query_pairs(2.5 * s, output_type="ndarray")  # random samples: gaps of 2 s occur
    g = sparse.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(idx), len(idx)))
    nc, lab = connected_components(g, directed=False)
    cnt = np.bincount(lab, minlength=nc)
    d = 2 * np.sqrt(cnt * float(mesh.area) / len(P) / math.pi)
    cen = np.stack([np.bincount(lab, P[idx][:, j], nc) / cnt for j in range(3)], 1)
    ok = (d >= CAP_D[0]) & (d <= CAP_D[1])
    if ok.sum() < 4:
        return none | {"count": int(ok.sum())}
    d, cen = d[ok], cen[ok]
    nn = cKDTree(cen).query(cen, 2)[0][:, 1]
    return {"count": int(ok.sum()), "median_d_mm": round(float(np.median(d)), 3),
            "size_cv": round(float(np.std(d) / np.mean(d)), 3),
            "spacing_cv": round(float(np.std(nn) / np.mean(nn)), 3)}


def seats(P: np.ndarray) -> dict:
    """Stone seat pits (the detector of judge.pave_seat_layout, every pit kept): count, diameter CV, depth CV."""
    import judge as J
    ext = np.ptp(P, axis=0).max()
    if not J.MM_SPAN_RANGE[0] <= ext <= J.MM_SPAN_RANGE[1]:
        return {"count": 0, "d_cv": None, "depth_cv": None}
    best = []
    for _name, uv, h, wrap in J._pit_fields(P):
        pits = [p for p in J._pits(J._height_grid(uv, h, wrap, J.PIT_PX_MM), wrap, J.PIT_PX_MM) if J._is_seat_pit(p)]
        if len(pits) > len(best):
            best = pits
    if len(best) < 3:
        return {"count": len(best), "d_cv": None, "depth_cv": None}
    d = np.array([p["d_mm"] for p in best])
    z = np.array([p["depth_mm"] for p in best])
    return {"count": len(best), "median_d_mm": round(float(np.median(d)), 3),
            "d_cv": round(float(np.std(d) / np.mean(d)), 3), "depth_cv": round(float(np.std(z) / np.mean(z)), 3)}


def symmetry(mesh: trimesh.Trimesh, ring: bool | None = None) -> dict:
    """Best mirror plane: its score (share within 0.1 mm) and mean mirror distance (mm). Rings are measured in their
    canonical frame when they are already canonical (finger axis Y); otherwise the PCA candidates are used."""
    import symmetry as S
    try:
        cands = S.detect(mesh, ring=bool(ring))
    except Exception as e:  # a degenerate mesh: no plane
        return {"error": f"{type(e).__name__}: {e}"[:200]}
    name, p = cands[0]
    return {"plane": name, "score": round(p.score, 3), "match": round(p.match, 3),
            "error_mm": round(p.rms_mm, 4)}


def measure(mesh: trimesh.Trimesh, ring: bool | None = None, seed: int = 0, parts=("surface", "caps", "seats",
                                                                                     "symmetry")) -> dict:
    """Every finish metric of one mesh (mm)."""
    rng = np.random.default_rng(seed)
    out: dict = {"faces": int(len(mesh.faces)), "area_mm2": round(float(mesh.area), 1),
                 "extent_mm": round(float(np.max(mesh.extents)), 2)}
    P, N, s = samples(mesh, seed=seed)
    out["spacing_mm"] = round(s, 4)
    if "surface" in parts:
        out |= noise_and_edges(P, N, cKDTree(P), rng)
    if "caps" in parts:
        c = caps(mesh, seed + 1)
        out |= {"repeated_count": c["count"], "repeated_d_mm": c["median_d_mm"], "repeated_size_cv": c["size_cv"],
                "repeated_spacing_cv": c["spacing_cv"]}
    if "seats" in parts:
        st = seats(P[:: max(1, len(P) // 400_000)])
        out |= {"seat_count": st["count"], "seat_d_cv": st["d_cv"], "seat_depth_cv": st["depth_cv"]}
    if "symmetry" in parts:
        sy = symmetry(mesh, ring)
        out |= {"symmetry_" + k: v for k, v in sy.items()}
    return out


def house_level(m: dict, house: dict = HOUSE, castability: str | None = None) -> dict:
    """Grade measured metrics against the house bar: {metric: {value, bar, ok}} and `passed` (every graded metric
    that could be measured is at the bar; an unmeasurable one, e.g. no beads on a plain band, is not graded; None when
    nothing at all was measured: nobody looked).
    castability: the piece's engine/castability.py verdict when known; FAIL fails the bar (not a castable solid)."""
    rows = {}
    if castability is not None:
        rows["castability"] = {"value": castability, "bar": "not fail", "ok": castability != "fail"}
    for k, bar in house.items():
        v = m.get(k)
        if v is None or bar is None:
            continue
        ok = v >= bar if k in HIGHER_IS_BETTER else v <= bar
        rows[k] = {"value": v, "bar": bar, "ok": bool(ok)}
    return {"metrics": rows, "passed": all(r["ok"] for r in rows.values()) if rows else None,
            "failing": [k for k, r in rows.items() if not r["ok"]]}


def main(argv=None):
    import argparse
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    ap = argparse.ArgumentParser(description="House-level finish metrics (ledger #54).")
    ap.add_argument("meshes", nargs="+")
    ap.add_argument("--scale-to", type=float)
    ap.add_argument("--ring", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    rows = {}
    for p in a.meshes:
        m = measure(load(p, a.scale_to), ring=a.ring)
        rows[p] = m | {"house": house_level(m)}
        print(json.dumps({p: rows[p]}, default=str))
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
