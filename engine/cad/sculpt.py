"""Track D of the full-CAD construction (analysis/FULL_CAD.md, issue #291): organic figures (mermaids, panthers,
dragons, animals, flowers) rebuilt as clean, jewelry-grade surfaces. The Tripo mesh is a 3D sketch: it is measured,
never delivered. A designer sculpts the form in ZBrush and finishes it in Rhino; `Sculpt` does the same in code:

1. **Clean volume** (`clean_volume`): the reference becomes a signed distance field (parity inside test, exact
   distances near the surface), meshed by marching cubes, specks dropped; under a relief zone, holes and pits
   narrower than ZONE_CLOSE_MM are closed (Tripo's random holes are not the design). When the reading
   says `mirror`, the field is averaged with its mirror image across the reference's best plane (engine/symmetry.py).
2. **Cage** (`decimate`, `relax`, `pair_quads`): the zero level set is reduced to a coarse control cage (edge ≈ CAGE_MM) by
   quadric decimation, which puts cage vertices on the form's edges; tangential relaxation evens it out, and pairs of
   triangles are merged into quads whose sides follow the principal directions of the form (`pair_quads`): a
   quad-dominant cage with flow along the form.
3. **Fit** (`fit_cage`): the cage's Catmull-Clark surface is fitted to the reference in the least-squares sense
   (symmetric point-to-plane ICP on the subdivided surface, a crease-aware fairness term on the cage), so the delivered
   surface is a subdivision surface: curvature-continuous everywhere except along the feature curves.
4. **Feature curves** (`find_creases`): where the fitted form turns sharply between two cage faces (fins, hair
   partings, scale borders, the rim of a signet face) the cage edge becomes a semi-sharp crease, kept as a chain and
   smoothed along its own length, and the fit is redone with the creases. Catmull-Clark with semi-sharp creases
   (DeRose et al. 1998) gives a crisp, even edge whose radius is set by the sharpness, not by Tripo's blur.
5. **Relief** (the plan's zones): repeated detail is regenerated, never copied. Where the plan (cad.intent, from the
   photo reading) puts scales, hair, feathers or plain polish, the base is faired smooth and Tripo's pits under it are
   closed; scales are evenly spaced (Lloyd), imbricated along the zone's flow, and each visible rim is a Ø 0.34 round
   wire swept on the surface and unioned exactly (`scale_rims`, `tube`): a CAD pipe on a curve, so the line is crisp
   and never aliased; strands and feathers are a stripe phase field ⟂ the flow with a band-limited parting. Where
   relief goes is design intent: `relief="auto"` only reports what the reference seems to carry
   (`analyse_relief`), because Tripo's lumpy form reads as relief almost everywhere.
6. **Exact symmetry and guards**: a `mirror` piece is cut at its plane and mirrored exactly; the result is one closed
   manifold3d solid (specks below SPECK_MM3 dropped) with its volume within 10 % of the reference's, else the build
   raises (escalate, never deliver).

    sc = Sculpt()
    params = sc.fit(ref, {"role": "figure", "symmetry": "none"})
    [part] = sc.build(params)          # Part(role="figure", shape=manifold3d.Manifold, meta={...})

Frame and units: engine/cad/types.py (canonical ring frame: finger axis Y, head +Z, mm). Pure and deterministic, no
network, no Tripo calls. The delivered surface is the subdivision surface at production resolution (#57/#280: edge
≤ FINAL_EDGE_MM, never decimated); nothing of the Tripo surface survives (`provenance` in the part's meta).
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
import trimesh
from scipy import ndimage
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

try:  # the shared contract (track A, #288); a local stub with the same names until it lands
    from cad.types import Part, Ref
except ImportError:  # pragma: no cover - only while engine/cad/types.py is not merged
    try:
        from .types import Part, Ref
    except ImportError:
        @dataclass
        class Ref:  # type: ignore[no-redef]
            spec: object
            mesh: object = None
            photo: str | None = None
            id_mm: float | None = None
            rec: object = None
            karat: int = 18
            extra: dict = field(default_factory=dict)

        @dataclass
        class Part:  # type: ignore[no-redef]
            name: str
            role: str
            shape: object
            stones: list = field(default_factory=list)
            cutters: list = field(default_factory=list)
            retainers: list = field(default_factory=list)
            meta: dict = field(default_factory=dict)

# --- Rules -----------------------------------------------------------------------------------------------------
PITCH_MM = 0.06           # volume grid: a tenth of the 0.5–0.6 mm detail Tripo resolves
MAX_VOXELS = 60_000_000
GAP_MM = 0.3              # optional closing of gaps narrower than this (CONVENTIONS §7.5); off by default: the
                          # closing also fills concave grooves (+8 % metal on the mermaid) and the cage bridges
                          # slits finer than CAGE_MM by itself
CAGE_MM = 0.20            # control cage edge: 0.4 mm lost every bead, strand and pave seat of a ring figure
FINAL_EDGE_MM = 0.05      # delivered edge length: a 0.25 mm feature spans ≥ 5 edges; chord ≪ 0.005 mm on R ≥ 1
CREASE_DEG = 38.0         # cage dihedral above this: a feature curve
CREASE_SHARPNESS = 3.0     # sharp through the delivered level (cage 0.2 → 0.05 mm): a crisp CAD edge
CREASE_RATIO = 2.5        # ... and turn this many times more than the other edges of its faces
FLANK_R = 0.5             # reference flanks are read within this radius of a cage edge
FLANK_DEG = 50.0          # ... and must meet at more than this
FLANK_TIGHT = 8.0         # ... each flat: half of its normals within this many degrees of its mean
RELAX_KEEP_DEG = 25.0     # cage vertices on an edge turning more than this are not relaxed
SNAP_MAX_MM = 0.15        # a designer edge Tripo rounded over 0.2–0.4 mm has its corner within this of the surface
ANCHOR_W = 20.0           # weight holding a crease vertex on the reference's feature line (× a vertex's data share)
FLANK_CAGE_DEG = 20.0     # cage edges turning less than this are never creases
MIN_CHAIN = 5             # short crease runs are lumps, not feature curves
MIN_FEATURE_MM = 0.25     # CONVENTIONS §4: the finest feature designers ship and casting holds
FIT_ITERS = 4
FAIR = 0.05               # fairness weight (relative to the data term): 0.3 kept 0 % of 0.14 mm beading on the
                          # test slab, 0.05 keeps half; the noise floor is test_fit_denoises
ZONE_FAIR = 250.0         # fairness multiplier under a relief / plain zone: a smooth base (Tripo's lumps gone)
ZONE_CLOSE_MM = 1.2       # holes and pits narrower than this are closed under a zone
ANALYSIS_FAIR = 2.0       # the relief is read against a fit this fair (the form at ~1 mm)
MIN_WALL_MM = 0.5         # thinnest sheet or wire delivered (CONVENTIONS §4 figure shell 0.45–0.6; castability
                          # fails a structural wall below 0.18)
CLASSIFY_SIMPLIFY_MM = 0.02  # the copy the back opening labels its faces on: the labels only need 0.02 mm
OPEN_BACK_VOXELS = 10e6      # back-opening grid: lighten meshes the cavity in Python; 27 M voxels took 9 min (CB05)
CUT_SEGMENTS = 1440       # facets of the exact finger hole: sag 0.02 µm at Ø 20
TOUCH_STEP_MM = 0.002       # how far each of two touching sheets steps back, so an STL keeps them apart
MAX_VOLUME_DRIFT = 0.10   # delivered volume against the clean reference volume


# =================================================================================================================
# Polygon meshes and Catmull-Clark with semi-sharp creases
# =================================================================================================================

@dataclass
class Poly:
    """A closed polygon mesh: V (n, 3), F (f, 4) with -1 in the last column for a triangle, and per-edge crease
    sharpness keyed by the sorted vertex pair (0 = smooth)."""
    V: np.ndarray
    F: np.ndarray
    sharp: dict = field(default_factory=dict)

    @property
    def sizes(self) -> np.ndarray:
        return np.where(self.F[:, 3] < 0, 3, 4)

    def triangles(self) -> np.ndarray:
        """Faces as triangles: a quad is split along its shorter diagonal."""
        F, V = self.F, self.V
        tri = F[F[:, 3] < 0, :3]
        q = F[F[:, 3] >= 0]
        d02 = np.linalg.norm(V[q[:, 0]] - V[q[:, 2]], axis=1)
        d13 = np.linalg.norm(V[q[:, 1]] - V[q[:, 3]], axis=1)
        a = d02 <= d13
        t1 = np.where(a[:, None], q[:, [0, 1, 2]], q[:, [0, 1, 3]])
        t2 = np.where(a[:, None], q[:, [0, 2, 3]], q[:, [1, 2, 3]])
        return np.vstack([tri, t1, t2])

    def to_trimesh(self) -> trimesh.Trimesh:
        return trimesh.Trimesh(self.V.copy(), self.triangles(), process=False)


def half_edges(F: np.ndarray):
    """Half-edges of a mixed tri/quad face array: (v0, v1, face, corner) in face order."""
    k = np.where(F[:, 3] < 0, 3, 4)
    fi = np.repeat(np.arange(len(F)), k)
    ci = _corner_index(k)
    v0 = F[fi, ci]
    v1 = F[fi, (ci + 1) % k[fi]]
    return v0, v1, fi, ci


def _corner_index(k):
    starts = np.cumsum(k) - k
    return np.arange(int(k.sum())) - np.repeat(starts, k)


def edge_table(F: np.ndarray):
    """Unique undirected edges of a closed manifold mesh: E (e, 2) sorted, edge id per half-edge, the two faces of
    each edge. Raises if an edge does not have exactly two faces."""
    v0, v1, fi, ci = half_edges(F)
    a, b = np.minimum(v0, v1), np.maximum(v0, v1)
    key = a.astype(np.int64) * (int(max(a.max(), b.max())) + 1) + b
    uniq, he_e, cnt = np.unique(key, return_inverse=True, return_counts=True)
    if not np.all(cnt == 2):
        raise ValueError(f"not a closed 2-manifold: {int(np.sum(cnt != 2))} edges with != 2 faces")
    order = np.argsort(he_e, kind="stable")
    ef = fi[order].reshape(-1, 2)
    first = order[::2]
    E = np.stack([a[first], b[first]], 1)
    return E, he_e, ef, (v0, v1, fi, ci)


def _sharp_array(poly: Poly, E: np.ndarray) -> np.ndarray:
    s = np.zeros(len(E))
    if poly.sharp:
        lut = {k: v for k, v in poly.sharp.items() if v > 0}
        for i, (a, b) in enumerate(E):
            v = lut.get((int(a), int(b)))
            if v:
                s[i] = v
    return s


def subdivide_step(poly: Poly):
    """One Catmull-Clark step with semi-sharp creases. Returns (child Poly, sparse matrix M with child V = M @ V)."""
    V, F = poly.V, poly.F
    n, nf = len(V), len(F)
    E, he_e, ef, (v0, v1, fi, ci) = edge_table(F)
    ne = len(E)
    k = np.where(F[:, 3] < 0, 3, 4)
    s = _sharp_array(poly, E)
    rows, cols, vals = [], [], []

    # face points: centroid of the face's corners
    rows.append(n + ne + fi)
    cols.append(v0)
    vals.append(1.0 / k[fi])

    # edge points: smooth = (v0 + v1 + fp_a + fp_b) / 4; crease = midpoint; blended by min(s, 1)
    al = np.minimum(s, 1.0)
    er = n + np.arange(ne)
    for j in (0, 1):
        rows.append(er)
        cols.append(E[:, j])
        vals.append((1 - al) * 0.25 + al * 0.5)
    for j in (0, 1):  # fp of each adjacent face, expanded over its corners
        f = ef[:, j]
        corners = F[f]
        kk = k[f]
        for c in range(4):
            ok = (c < kk)
            rows.append(er[ok])
            cols.append(corners[ok, c])
            vals.append(((1 - al) * 0.25 / kk)[ok])

    # vertex points
    deg = np.bincount(E.ravel(), minlength=n).astype(float)        # valence (= number of incident faces, closed)
    sharp_e = s > 0
    c_cnt = np.bincount(E[sharp_e].ravel(), minlength=n)
    vs = np.bincount(E[sharp_e].ravel(), weights=np.repeat(s[sharp_e], 2), minlength=n) / np.maximum(c_cnt, 1)
    alpha = np.where(c_cnt >= 2, np.minimum(vs, 1.0), 0.0)
    # smooth rule (Q + 2R + (n-3)S) / n with Q = mean face point, R = mean edge midpoint
    w_s = 1 - alpha
    # Q / n: every corner of every incident face, weight 1 / (n^2 k_f)
    vv = v0  # the vertex at each corner (half-edge origin)
    for c in range(4):
        ok = c < k[fi]
        r = vv[ok]
        rows.append(r)
        cols.append(F[fi[ok], c])
        vals.append(w_s[r] / (deg[r] ** 2 * k[fi[ok]]))
    # 2R / n = (1 / n^2) * sum over incident edges of (v + w)
    for a_, b_ in ((0, 1), (1, 0)):
        r = E[:, a_]
        for col in (E[:, a_], E[:, b_]):
            rows.append(r)
            cols.append(col)
            vals.append(w_s[r] / deg[r] ** 2)
    rows.append(np.arange(n))
    cols.append(np.arange(n))
    vals.append(w_s * (deg - 3) / deg)
    # crease vertex (2 sharp edges): (a + 6v + b) / 8; corner (> 2): v
    crease_v = c_cnt == 2
    corner_v = c_cnt > 2
    rows.append(np.arange(n))
    cols.append(np.arange(n))
    vals.append(alpha * np.where(crease_v, 0.75, np.where(corner_v, 1.0, 0.0)))
    se = np.nonzero(sharp_e)[0]
    for a_, b_ in ((0, 1), (1, 0)):
        r = E[se, a_]
        ok = crease_v[r]
        rows.append(r[ok])
        cols.append(E[se, b_][ok])
        vals.append(alpha[r[ok]] * 0.125)

    M = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                      shape=(n + ne + nf, n))

    # child faces: (corner, next edge point, face point, previous edge point)
    he_prev = _prev_half_edge(fi, ci, k)
    nF = np.stack([v0, n + he_e, np.full_like(v0, n + ne) + fi, n + he_e[he_prev]], 1)
    # child crease edges: each sharp parent edge -> two children with sharpness s - 1
    sharp = {}
    for e in np.nonzero(s > 1.0)[0]:
        for vtx in E[e]:
            a_, b_ = sorted((int(vtx), int(n + e)))
            sharp[(a_, b_)] = float(s[e] - 1.0)
    child = Poly(np.asarray(M @ V), nF.astype(np.int64), sharp)
    return child, M


def _prev_half_edge(fi, ci, k):
    starts = np.cumsum(k) - k
    return starts[fi] + (ci - 1) % k[fi]


def subdivide(poly: Poly, levels: int):
    """Catmull-Clark to `levels`; returns (Poly, S) with child V = S @ poly.V (S = None for 0 levels)."""
    S = None
    for _ in range(levels):
        poly, M = subdivide_step(poly)
        S = M if S is None else (M @ S).tocsr()
    return poly, S


# =================================================================================================================
# 1. Clean volume and 2. cage
# =================================================================================================================

def _engine(name):
    import importlib
    try:
        return importlib.import_module(name)
    except ImportError:  # pragma: no cover - package layout
        return importlib.import_module(f"engine.{name}")


def _pitch_for(mesh: trimesh.Trimesh, pitch: float) -> float:
    vol = float(np.prod(mesh.extents + 8 * pitch))
    return max(pitch, (vol / MAX_VOXELS) ** (1 / 3))


def thicken(sdf: np.ndarray, surface: trimesh.Trimesh, origin, pitch: float, floor: float):
    """Grow the sheets and wires thinner than `floor` to it. A surface vertex is thin when marching straight into
    the metal leaves it again before `floor` (a convex edge does not: the march goes into the body). A ball of the
    floor's diameter is then added at the middle of that chord, except within `floor` of metal at least `floor`
    thick (_backed): a raised or engraved line standing on the body is relief, and a ball there is a bead on it.
    `surface`: in grid coordinates, sdf's zero set.
    Returns (sdf, number of thin vertices)."""
    V = np.asarray(surface.vertices)
    N = np.asarray(surface.vertex_normals)
    step = 0.5 * pitch
    alive = np.arange(len(V))
    mids, thin_n = [], 0
    for k in range(1, int(math.ceil(floor / step)) + 1):
        depth = k * step
        ijk = ((V[alive] - N[alive] * depth - origin) / pitch).T
        out = ndimage.map_coordinates(sdf, ijk, order=1, mode="nearest") > 0
        # a chord of up to two voxels is a marching-cubes facet at a corner, not a sheet: the grid cannot hold one
        if depth > 2 * pitch and out.any():
            hit = alive[out]
            mids.append(V[hit] - N[hit] * (0.5 * depth))
            thin_n += len(hit)
        alive = alive[~out]
    if not mids:
        return sdf, 0
    ijk = np.round((np.vstack(mids) - origin) / pitch).astype(int)
    ijk = np.clip(ijk, 0, np.asarray(sdf.shape) - 1)
    ijk = ijk[~_backed(sdf, pitch, floor)[tuple(ijk.T)]]
    if not len(ijk):
        return sdf, 0
    seeds = np.ones(sdf.shape, bool)
    seeds[tuple(ijk.T)] = False
    ball = (ndimage.distance_transform_edt(seeds) * pitch - 0.5 * floor).astype(np.float32)
    return np.minimum(sdf, ball), thin_n


def _backed(sdf: np.ndarray, pitch: float, floor: float) -> np.ndarray:
    """Voxels within `floor` of the core of a part at least `floor` thick (metal floor / 2 deep or deeper)."""
    core = ndimage.distance_transform_edt(sdf < 0) * pitch >= 0.5 * floor
    if not core.any():
        return core
    return ndimage.distance_transform_edt(~core) * pitch <= floor


def _outside_region(sdf: np.ndarray, origin, pitch: float, to_model: np.ndarray, where) -> np.ndarray:
    """The solid cut to the region `where` keeps: metal outside it becomes empty, so the cut face is closed."""
    idx = np.argwhere(sdf < 0.5 * pitch)
    pts = np.c_[origin + idx * pitch, np.ones(len(idx))] @ to_model.T
    drop = idx[~np.asarray(where(pts[:, :3]), bool)]
    sdf[tuple(drop.T)] = pitch
    return sdf


def _line_hole(sdf: np.ndarray, origin, pitch: float, to_model: np.ndarray, radius: float, floor: float):
    """Keep a `floor` wall round the finger hole (radius about Y). Wherever the sketch has metal against the hole,
    cutting it exactly would otherwise leave a membrane under any hollow that sits closer than the floor. Openings
    that reach the hole in the sketch stay open. Returns (sdf, number of voxels filled)."""
    ix, iy, iz = np.indices(sdf.shape, sparse=True)
    to_grid = np.linalg.inv(to_model)
    frame = to_model[:3, :3]
    # model coordinates of every voxel, one axis at a time (a full (n, 3) array would be a few GB)
    grid = [origin[0] + ix * pitch, origin[1] + iy * pitch, origin[2] + iz * pitch]
    X, Y, Z = (sum((frame[a, b] * grid[b]).astype(np.float32) for b in range(3)) + np.float32(to_model[a, 3])
               for a in range(3))
    r = np.hypot(X, Z)
    shell = np.nonzero((r >= radius - pitch) & (r < radius + floor))
    foot = np.c_[X[shell], Y[shell], Z[shell]].astype(float)
    foot[:, [0, 2]] *= ((radius + pitch) / np.maximum(r[shell], 1e-6))[:, None]
    ijk = ((np.c_[foot, np.ones(len(foot))] @ to_grid.T)[:, :3] - origin) / pitch
    held = ndimage.map_coordinates(sdf, ijk.T, order=1, mode="nearest") < 0
    idx = tuple(a[held] for a in shell)
    liner = np.maximum(radius - pitch - r[idx], r[idx] - (radius + floor))
    added = int(np.count_nonzero((sdf[idx] > 0) & (liner < 0)))
    sdf[idx] = np.minimum(sdf[idx], liner)
    return sdf, added


def clean_volume(mesh: trimesh.Trimesh, pitch: float = PITCH_MM, gap: float = 0.0, plane=None, close=(),
                 region=None, floor: float = 0.0, hole_radius: float | None = None):
    """The reference as a clean closed surface: signed distance on a grid (engine/symmetry._sdf: parity inside test,
    exact distances in a band of 2 voxels), gaps narrower than `gap` closed, mirrored and averaged across `plane`
    (a symmetry.Plane) when given, cut to `region` (callable(points) → bool), a `floor` wall kept round the finger
    hole of `hole_radius` (about Y), walls thinner than `floor` grown to it,
    meshed by marching cubes, specks dropped. Returns (trimesh, info)."""
    from skimage.measure import marching_cubes
    Sy = _engine("symmetry")
    m = mesh.copy()
    T = np.eye(4)
    if plane is not None:
        T = Sy._frame(plane)
        m.apply_transform(T)
    pitch = _pitch_for(m, pitch)
    g_max = max([gap] + [g for _, g in close])
    sdf, origin = Sy._sdf(m, pitch, pad=int(math.ceil(max(g_max, floor) / pitch)) + 3)
    if plane is not None:
        sdf = 0.5 * (sdf + sdf[::-1])
    closed_n = 0
    Tinv = np.linalg.inv(T)
    jobs = ([(None, gap)] if gap > 0 else []) + [(w, g) for w, g in close if g > 0]
    for where, g in jobs:  # morphological closing by r = g / 2: dilate the solid, then erode it back (exact EDT)
        r = 0.5 * g
        grown = sdf < r
        d_out = ndimage.distance_transform_edt(grown).astype(np.float32) * pitch
        add = (d_out > r) & (sdf >= 0)
        if where is not None and add.any():
            idx = np.argwhere(add)
            pts = np.c_[origin + idx * pitch, np.ones(len(idx))] @ Tinv.T
            keep = np.asarray(where(pts[:, :3]), bool)
            add[:] = False
            add[tuple(idx[keep].T)] = True
        n_add = int(add.sum())
        closed_n += n_add
        if n_add:  # the closing's own distance (r - d) on the filled voxels (+1): elsewhere the exact field stays,
            # so no partial fill is cut off at the edge of a band (that left thin fins at the zone borders)
            near = ndimage.binary_dilation(add, iterations=1)
            c = np.where(grown, r - d_out, np.inf).astype(np.float32)
            sdf = np.where(near, np.minimum(sdf, c), sdf).astype(np.float32)
        del grown, d_out, add
    if region is not None:
        sdf = _outside_region(sdf, origin, pitch, Tinv, region)
    thin_n = lined_n = 0
    if floor > 0 and hole_radius:
        sdf, lined_n = _line_hole(sdf, origin, pitch, Tinv, hole_radius, floor)
    if floor > 0:
        v, f, _, _ = marching_cubes(sdf, 0.0, spacing=(pitch, pitch, pitch))
        skin = trimesh.Trimesh(v + origin, f, process=False)
        if skin.volume < 0:  # the march below needs outward normals
            skin.invert()
        sdf, thin_n = thicken(sdf, skin, origin, pitch, floor)
    sdf[np.abs(sdf) < 1e-4 * pitch] = 1e-4 * pitch
    v, f, _, _ = marching_cubes(sdf, 0.0, spacing=(pitch, pitch, pitch))
    out = trimesh.Trimesh(v + origin, f[:, ::-1], process=True)
    if out.volume < 0:
        out.invert()
    out = Sy._largest_parts(out)
    out.apply_transform(np.linalg.inv(T))
    Tfw = T.copy()

    def inside(q):
        """True where the clean volume holds metal (trilinear signed distance < 0)."""
        qq = np.c_[q, np.ones(len(q))] @ Tfw.T
        ijk = ((qq[:, :3] - origin) / pitch).T
        return ndimage.map_coordinates(sdf, ijk, order=1, mode="constant", cval=1.0) < 0

    return out, {"pitch_mm": round(pitch, 4), "gap_voxels_closed": closed_n, "mirrored": plane is not None,
                 "thin_vertices": thin_n,
                 "hole_liner_voxels": lined_n, "faces": len(out.faces), "inside": inside}


def _vertex_normals(V, F_tri):
    fn = np.cross(V[F_tri[:, 1]] - V[F_tri[:, 0]], V[F_tri[:, 2]] - V[F_tri[:, 0]])
    vn = np.zeros_like(V)
    for j in range(3):
        np.add.at(vn, F_tri[:, j], fn)
    return vn / (np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12)


def separate_touches(mesh: trimesh.Trimesh, step: float = TOUCH_STEP_MM) -> trimesh.Trimesh:
    """Move vertices that share one STL position (float32) apart, each into its own metal by `step` mm. They are
    where two sheets touch; an STL has no vertex ids, so it would weld them into an edge with four faces."""
    V = np.asarray(mesh.vertices, float).copy()
    _, inv, cnt = np.unique(V.astype(np.float32), axis=0, return_inverse=True, return_counts=True)
    twins = cnt[inv.ravel()] > 1
    if not twins.any():
        return mesh
    V[twins] -= step * _vertex_normals(V, np.asarray(mesh.faces))[twins]
    return trimesh.Trimesh(V, mesh.faces, process=False)


def decimate(mesh: trimesh.Trimesh, edge_mm: float = CAGE_MM):
    """Quadric decimation to a closed manifold cage of mean edge ≈ edge_mm (equilateral triangles: area √3/4 · e²
    each). Quadric error metrics keep vertices on the form's edges and corners, where the cage needs them."""
    import fast_simplification as fs
    target = max(200, int(mesh.area / (math.sqrt(3) / 4 * edge_mm ** 2)))
    red = 1.0 - min(1.0, target / len(mesh.faces))
    V, F = fs.simplify(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.int32), red, agg=5)
    out = trimesh.Trimesh(np.asarray(V, float), np.asarray(F), process=True)
    # two corners merged into one: the triangle is empty, its other two edges are one edge of its neighbours
    corners = np.sort(np.asarray(out.faces), axis=1)
    out.update_faces((corners[:, 1:] != corners[:, :-1]).all(axis=1))
    out.remove_unreferenced_vertices()
    V, F = split_pinches(np.asarray(out.vertices), np.asarray(out.faces))
    u, cnt = _edge_counts(F)
    if np.any(cnt != 2):
        raise ValueError(f"cage: {int(np.sum(cnt != 2))} of {len(u)} edges are not shared by two faces after "
                         "quadric decimation")
    return trimesh.Trimesh(V, F, process=False)


def _edge_counts(F):
    e = np.sort(np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1).reshape(-1, 2), axis=1)
    u, cnt = np.unique(e, axis=0, return_counts=True)
    return u, cnt


def _pair_faces(V, F: np.ndarray) -> list:
    """Per undirected edge, the half-edges (face, corner) paired two by two, opposite directions together. Where a
    collapse put four or more faces on one edge, faces that are neighbours in angle around it are paired."""
    halves: dict = {}
    for f, face in enumerate(F.tolist()):
        for k in range(3):
            u, w = face[k], face[(k + 1) % 3]
            halves.setdefault((min(u, w), max(u, w)), []).append((f, k, u < w))
    pairs = []
    for (a, b), hs in halves.items():
        if len(hs) == 2:
            pairs.append(((a, b), hs[0], hs[1]))
            continue
        axis = V[b] - V[a]
        axis = axis / (np.linalg.norm(axis) + 1e-12)
        e1 = np.cross(axis, np.eye(3)[np.argmin(np.abs(axis))])
        e1 /= np.linalg.norm(e1) + 1e-12
        e2 = np.cross(axis, e1)
        apex = np.array([V[F[f][(k + 2) % 3]] - V[a] for f, k, _ in hs])
        ring = [hs[i] for i in np.argsort(np.arctan2(apex @ e2, apex @ e1))]
        while ring:
            n = len(ring)
            i = next((i for i in range(n) if ring[i][2] and not ring[(i + 1) % n][2]), None)
            if i is None:
                raise ValueError(f"cage: the faces on edge {(a, b)} are not oriented as a solid's ({len(hs)} faces)")
            j = (i + 1) % n
            pairs.append(((a, b), ring[i], ring[j]))
            ring = [h for t, h in enumerate(ring) if t not in (i, j)]
    return pairs


def _weld_corners(F: np.ndarray, pairs: list, V: np.ndarray):
    """Vertices rebuilt from the pairing: face corners joined across a paired edge are one vertex, so a vertex where
    two sheets only touch gets one copy per sheet."""
    from scipy.sparse.csgraph import connected_components
    rows, cols = [], []
    for _, (f, k, _), (g, m, _) in pairs:
        rows += [3 * f + k, 3 * f + (k + 1) % 3]
        cols += [3 * g + (m + 1) % 3, 3 * g + m]
    n = F.size
    graph = sp.coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
    count, label = connected_components(graph, directed=False)
    newV = np.zeros((count, 3))
    newV[label] = V[F.ravel()]
    return newV, label.reshape(F.shape)


def split_pinches(V: np.ndarray, F: np.ndarray):
    """A collapse can press two sheets of a thin wall onto one edge (four faces on it). The faces are paired by angle
    and the vertices rebuilt from the pairs, so the sheets touch but are separate and the fit pulls them apart.
    Where both pairs still share both end vertices, one pair gets its own midpoint. Every edge ends with two faces."""
    V, F = np.asarray(V, float), np.asarray(F, np.int64).copy()
    for _ in range(8):
        V, F = _weld_corners(F, _pair_faces(V, F), V)
        u, cnt = _edge_counts(F)
        if not np.any(cnt > 2):
            break
        V, F = list(V), list(F.tolist())
        done: set = set()
        for a, b in u[cnt > 2].tolist():
            on = [(f, k) for f, face in enumerate(F) for k in range(3)
                  if {face[k], face[(k + 1) % 3]} == {a, b}]
            first = next(h for h in on if F[h[0]][h[1]] == a)
            second = next(h for h in on if F[h[0]][h[1]] == b)
            if {first[0], second[0]} & done:
                continue
            V.append(0.5 * (V[a] + V[b]))
            mid = len(V) - 1
            for f, k in (first, second):
                x, y, z = (F[f][(k + i) % 3] for i in range(3))
                F[f] = [x, mid, z]
                F.append([mid, y, z])
                done.add(f)
        V, F = np.asarray(V, float), np.asarray(F, np.int64)
    return V, F


def is_closed_manifold(F: np.ndarray) -> bool:
    try:
        edge_table(F)
        return True
    except ValueError:
        return False


def relax(cage: trimesh.Trimesh, ref_pts: np.ndarray, ref_n: np.ndarray, iters: int = 3, step: float = 0.5,
          keep=None) -> trimesh.Trimesh:
    """Tangential relaxation: each vertex moves toward its neighbours' centroid within its tangent plane and is put
    back on the reference's local plane, so the triangles even out without the form moving. `keep`: vertices that
    stay (corners of the form)."""
    V = np.asarray(cage.vertices, float).copy()
    F = np.asarray(cage.faces)
    E = cage.edges_unique
    deg = np.bincount(E.ravel(), minlength=len(V)).astype(float)
    tree = cKDTree(ref_pts)
    for _ in range(iters):
        c = np.zeros_like(V)
        np.add.at(c, E[:, 0], V[E[:, 1]])
        np.add.at(c, E[:, 1], V[E[:, 0]])
        c /= np.maximum(deg, 1)[:, None]
        n = _vertex_normals(V, F)
        d = c - V
        d -= (d * n).sum(1, keepdims=True) * n
        if keep is not None:
            d[keep] = 0
        V = V + step * d
        _, j = tree.query(V, workers=-1)
        V -= ((V - ref_pts[j]) * ref_n[j]).sum(1, keepdims=True) * ref_n[j]
    out = trimesh.Trimesh(V, F, process=False)
    return out


def _corner_angles(P):
    """Interior angles (deg) of quads given as (q, 4, 3) corner arrays."""
    a = np.roll(P, 1, axis=1) - P
    b = np.roll(P, -1, axis=1) - P
    cos = (a * b).sum(-1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1) + 1e-12)
    return np.degrees(np.arccos(np.clip(cos, -1, 1)))


def principal_field(V, F_tri, radius: float):
    """A smooth direction field along the form: per vertex, the direction of minimum curvature from the covariance of
    the normals within `radius` (the normals vary least along the minimum-curvature direction). Returns (dirs,
    anisotropy 0..1); on a sphere or a plane the anisotropy is ~0 and the direction is meaningless."""
    vn = _vertex_normals(V, F_tri)
    tree = cKDTree(V)
    nb = tree.query_ball_point(V, radius, workers=-1)
    dirs = np.zeros_like(V)
    aniso = np.zeros(len(V))
    for i, ids in enumerate(nb):
        if len(ids) < 4:
            continue
        N = vn[ids]
        C = (N - N.mean(0)).T @ (N - N.mean(0))
        w, U = np.linalg.eigh(C)  # ascending: U[:, 0] ≈ the vertex normal direction, U[:, 1] min curvature
        t = U[:, 1] - (U[:, 1] @ vn[i]) * vn[i]
        dirs[i] = t / (np.linalg.norm(t) + 1e-12)
        aniso[i] = (w[2] - w[1]) / (w[2] + 1e-12)
    return dirs, aniso


def pair_quads(cage: trimesh.Trimesh, max_dev_deg: float = 35.0, max_dihedral_deg: float = 25.0, flow=None):
    """Merge pairs of triangles into quads (greedy, best first): the quad's corner angles must stay within
    max_dev_deg of 90° and the two triangles within max_dihedral_deg of coplanar. With `flow` (per-vertex
    (dirs, anisotropy)), quads whose sides follow the field are preferred, so the quad rows run along the form.
    Returns a Poly (mixed quads and the triangles left over)."""
    V = np.asarray(cage.vertices, float)
    T = np.asarray(cage.faces)
    adj = cage.face_adjacency
    ae = cage.face_adjacency_edges
    t0, t1 = adj[:, 0], adj[:, 1]
    # quad corners: (a, d, b, c) where t0 = (a, b, c) holds the directed edge a -> b
    a = np.zeros(len(adj), np.int64)
    b = np.zeros(len(adj), np.int64)
    for k in range(3):
        u, w = T[t0, k], T[t0, (k + 1) % 3]
        m = ((u == ae[:, 0]) & (w == ae[:, 1])) | ((u == ae[:, 1]) & (w == ae[:, 0]))
        a[m], b[m] = u[m], w[m]
    c = T[t0].sum(1) - a - b
    d = T[t1].sum(1) - a - b
    Q = np.stack([a, d, b, c], 1)
    P = V[Q]
    dev = np.abs(_corner_angles(P) - 90).max(1)
    dih = np.degrees(cage.face_adjacency_angles)
    score = dev + 0.5 * dih
    if flow is not None:
        dirs, an = flow
        sides = np.roll(P, -1, axis=1) - P
        sides /= np.linalg.norm(sides, axis=-1, keepdims=True) + 1e-12
        fd = dirs[Q].mean(1)
        fd /= np.linalg.norm(fd, axis=-1, keepdims=True) + 1e-12
        cosang = np.abs((sides * fd[:, None]).sum(-1))           # 1 = along the flow, 0 = across: both are good
        mis = np.minimum(cosang, np.sqrt(np.maximum(0, 1 - cosang ** 2))).max(1)  # 0 when every side is on the cross
        score = score + 40.0 * mis * an[Q].mean(1)
    ok = (dev < max_dev_deg) & (dih < max_dihedral_deg)
    used = np.zeros(len(T), bool)
    quads = []
    for i in np.argsort(score):
        if not ok[i] or used[t0[i]] or used[t1[i]]:
            continue
        used[t0[i]] = used[t1[i]] = True
        quads.append(Q[i])
    tris = T[~used]
    F = np.vstack([np.asarray(quads, np.int64).reshape(-1, 4),
                   np.c_[tris, -np.ones(len(tris), np.int64)]]) if len(tris) else np.asarray(quads, np.int64)
    return Poly(V.copy(), F)


# =================================================================================================================
# 3. Fit and 4. feature curves
# =================================================================================================================

def poly_normals(V, F):
    """Per-vertex normals of a mixed tri/quad mesh (area-weighted, Newell)."""
    k = np.where(F[:, 3] < 0, 3, 4)
    n = np.zeros((len(F), 3))
    for c in range(4):
        cur = F[:, c]
        nxt = np.where(c + 1 < k, F[:, (c + 1) % 4], F[:, 0])
        ok = c < k
        n[ok] += np.cross(V[cur[ok]], V[nxt[ok]])
    vn = np.zeros_like(V)
    for c in range(4):
        ok = c < k
        np.add.at(vn, F[ok, c], n[ok])
    return vn / (np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12), n


def fairness(poly: Poly) -> sp.csr_matrix:
    """Crease-aware umbrella operator of the cage: a smooth vertex against the mean of its neighbours, a crease
    vertex against the mean of its two crease neighbours (the feature curve is faired along itself), a corner (> 2
    creases) is free."""
    E, _, _, _ = edge_table(poly.F)
    n = len(poly.V)
    s = _sharp_array(poly, E) > 0
    c_cnt = np.bincount(E[s].ravel(), minlength=n)
    use = np.where(c_cnt[E[:, 0]] >= 2, s, True), np.where(c_cnt[E[:, 1]] >= 2, s, True)
    rows, cols = [], []
    for side, (a, b) in enumerate(((0, 1), (1, 0))):
        m = use[a]
        rows.append(E[m, a])
        cols.append(E[m, b])
    r, c = np.concatenate(rows), np.concatenate(cols)
    deg = np.bincount(r, minlength=n).astype(float)
    W = sp.csr_matrix((1.0 / np.maximum(deg[r], 1), (r, c)), shape=(n, n))
    L = sp.identity(n, format="csr") - W
    free = (c_cnt > 2) | (deg == 0)
    return sp.diags((~free).astype(float)) @ L


def _sample(mesh: trimesh.Trimesh, spacing: float, seed: int = 0, cap: int = 3_000_000):
    n = int(min(cap, max(20_000, mesh.area / spacing ** 2)))
    P, fi = trimesh.sample.sample_surface_even(mesh, n, radius=None, seed=seed) if False else \
        trimesh.sample.sample_surface(mesh, n, seed=seed)
    return np.asarray(P, float), np.asarray(mesh.face_normals)[fi]


def fit_cage(poly: Poly, ref_pts, ref_n, levels: int = 2, iters: int = FIT_ITERS, fair: float = FAIR,
             max_dist: float = 0.6, ref_tree=None, log=None, fair_w=None, anchors=None) -> Poly:
    """Least-squares fit of the cage's Catmull-Clark surface (at `levels`) to the reference samples. Each iteration:
    forward correspondences (every surface vertex → the nearest reference sample with a compatible normal, target its
    tangent-plane projection) and backward ones (reference samples → the nearest surface vertex), then the cage that
    minimises |S X - T|² + fair · m/n · |L X - (L X)_t|² (L: the crease-aware fairness, (L X)_t its tangential part
    at the current cage: only curvature is penalised), solved per axis by one sparse LU.
    Projected targets let the surface slide along the reference, so the point-to-point system acts point-to-plane."""
    tree = ref_tree or cKDTree(ref_pts)
    X = poly.V.copy()
    child, S = subdivide(poly, levels)
    L = fairness(poly)
    if fair_w is not None:  # per cage vertex: a relief zone is fitted as a smooth base under its regenerated relief
        L = sp.diags(np.sqrt(np.asarray(fair_w, float))) @ L
    m, n = S.shape
    rng = np.random.default_rng(0)
    back_idx = rng.choice(len(ref_pts), min(len(ref_pts), m), replace=False)
    Bp, Bn = ref_pts[back_idx], ref_n[back_idx]
    for it in range(iters):
        Y = np.asarray(S @ X)
        Yn, _ = poly_normals(Y, child.F)
        d, j = tree.query(Y, workers=-1)
        okf = (d < max_dist) & ((Yn * ref_n[j]).sum(1) > 0.5)
        Tf = Y + ((ref_pts[j] - Y) * ref_n[j]).sum(1, keepdims=True) * ref_n[j]
        # backward: each reference sample pulls its nearest surface vertex onto its own tangent plane
        yt = cKDTree(Y)
        db, i = yt.query(Bp, workers=-1)
        okb = (db < max_dist) & ((Yn[i] * Bn).sum(1) > 0.5)
        Tb = Y[i] + ((Bp - Y[i]) * Bn).sum(1, keepdims=True) * Bn
        rows = np.concatenate([np.nonzero(okf)[0], i[okb]])
        Tall = np.vstack([Tf[okf], Tb[okb]])
        A = S[rows]
        w = fair * len(rows) / n
        M = (A.T @ A + w * (L.T @ L)).tocsc()
        # fairness acts on the shape, not the parametrisation: only the normal part of L X (the curvature) is
        # penalised; its tangential part (an irregular cage's vertex not at its neighbours' centroid, even on a plane)
        # is kept as it is. Penalising all of it drags cage vertices sideways, across edges (3.8 mm spikes)
        cn, _ = poly_normals(X, poly.F)
        LX = np.asarray(L @ X)
        Lt = LX - (LX * cn).sum(1, keepdims=True) * cn
        R = A.T @ Tall + w * (L.T @ Lt)
        if anchors is not None:  # (cage vertex ids, targets): feature-line vertices held on their line
            ai, at = anchors
            wa = ANCHOR_W * len(rows) / n
            M = M + sp.csc_matrix((np.full(len(ai), wa), (ai, ai)), shape=(n, n))
            R = R + sp.csr_matrix((np.ones(len(ai)), (ai, np.arange(len(ai)))), shape=(n, len(ai))) @ (wa * at)
        lu = sp.linalg.splu(M + 1e-9 * sp.identity(n, format="csc"))
        X = np.column_stack([lu.solve(np.asarray(R[:, k]).ravel()) for k in range(3)])
        if log is not None:
            log.append({"iter": it, "fwd_ok": round(float(okf.mean()), 3), "bwd_ok": round(float(okb.mean()), 3),
                        "rms_fwd_um": round(1000 * float(np.sqrt(np.mean(d[okf] ** 2))), 1)})
    return Poly(X, poly.F.copy(), dict(poly.sharp))


def dihedral_edges(poly: Poly):
    """Per cage edge: (E, dihedral angle in degrees between its two faces)."""
    E, _, ef, _ = edge_table(poly.F)
    _, fn = poly_normals(poly.V, poly.F)
    fn = fn / (np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12)
    cos = (fn[ef[:, 0]] * fn[ef[:, 1]]).sum(1)
    return E, np.degrees(np.arccos(np.clip(cos, -1, 1)))


def _two_flanks(pts, nn, tight_cos):
    """2-means of the normals of a reference patch → (a, b, lab) when it is two flat flanks, else None. Seeded on the
    main axis of the normals' spread; each flank flat when half of its normals lie within `tight` of its mean (the
    rounded band between two flanks is the outlier, not the rule)."""
    mu = nn.mean(0)
    _, _, vt = np.linalg.svd(nn - mu, full_matrices=False)
    lab = (nn - mu) @ vt[0] > 0
    for _ in range(4):
        if lab.all() or (~lab).all():
            return None
        a, b = nn[lab].mean(0), nn[~lab].mean(0)
        a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
        lab = (nn @ a) > (nn @ b)
    if lab.all() or (~lab).all() or min(lab.mean(), 1 - lab.mean()) < 0.2:
        return None
    if np.median(nn[lab] @ a) <= tight_cos or np.median(nn[~lab] @ b) <= tight_cos:
        return None
    return a, b, lab


def ref_flanks(mid, ref_pts, ref_n, tree, radius: float = FLANK_R, min_deg: float = FLANK_DEG,
               tight: float = FLANK_TIGHT) -> np.ndarray:
    """Per point: does the reference around it consist of two flat flanks meeting at an edge (2-means of the normals
    within `radius`, the mean normals more than min_deg apart, each flank flat within `tight` degrees)? Tripo rounds
    a designer's crisp edge over 0.2–0.4 mm, so a cage edge next to it turns gently; its flanks still say it is an
    edge."""
    out = np.zeros(len(mid), bool)
    cos_min, tc = math.cos(math.radians(min_deg)), math.cos(math.radians(tight))
    for i, ids in enumerate(tree.query_ball_point(mid, radius, workers=-1)):
        if len(ids) >= 12:
            f = _two_flanks(ref_pts[ids], ref_n[ids], tc)
            out[i] = f is not None and (f[0] @ f[1]) < cos_min
    return out


def feature_targets(V, ref_pts, ref_n, tree, radius: float = FLANK_R, min_deg: float = FLANK_DEG,
                    tight: float = FLANK_TIGHT) -> np.ndarray:
    """Per crease vertex: the nearest point of the reference's feature line, i.e. the intersection of its two flank
    planes (each plane through the median of its flank's samples). NaN where the reference is not two flanks (a
    corner, a fading edge). The crease is a B-spline of its cage vertices, so cage vertices on the line make the
    delivered edge exactly straight where the designer's is straight, and exactly where the flanks meet."""
    out = np.full_like(np.asarray(V, float), np.nan)
    cos_min, tc = math.cos(math.radians(min_deg)), math.cos(math.radians(tight))
    for i, ids in enumerate(tree.query_ball_point(V, radius, workers=-1)):
        if len(ids) < 12:
            continue
        P, nn = ref_pts[ids], ref_n[ids]
        f = _two_flanks(P, nn, tc)
        # near-opposite flanks are the two sides of a thin sheet: their planes never meet, there is no feature line
        if f is None or not -0.999 < (f[0] @ f[1]) < cos_min:
            continue
        a, b, lab = f
        da, db = np.median(P[lab] @ a), np.median(P[~lab] @ b)
        v = V[i]
        G = np.array([[1.0, a @ b], [a @ b, 1.0]])
        al, be = np.linalg.solve(G, [da - a @ v, db - b @ v])
        x = v + al * a + be * b
        if np.linalg.norm(x - v) < SNAP_MAX_MM:  # farther: a rounded organic turn, not a CAD edge Tripo rounded
            out[i] = x
    return out


def find_creases(poly: Poly, deg: float = CREASE_DEG, min_chain: int = MIN_CHAIN,
                 sharpness: float = CREASE_SHARPNESS, exclude=None, ref=None) -> dict:
    """Feature curves of the fitted cage: edges whose faces meet at more than `deg`, kept when they belong to a
    chain of at least `min_chain` edges (an isolated sharp edge is a sliver, not a fin). Returns {(a, b): s}."""
    E, ang = dihedral_edges(poly)
    # a feature curve concentrates its turn on one edge between two flat flanks: the edge must turn CREASE_RATIO
    # times more than the other edges of its two faces (a tight but smooth bend turns evenly and stays smooth)
    _, he_e, ef, (v0, v1, fi, ci) = edge_table(poly.F)
    f_sum = np.bincount(fi, weights=ang[he_e], minlength=len(poly.F))
    f_cnt = np.bincount(fi, minlength=len(poly.F)).astype(float)
    others = (f_sum[ef[:, 0]] + f_sum[ef[:, 1]] - 2 * ang) / np.maximum(f_cnt[ef[:, 0]] + f_cnt[ef[:, 1]] - 2, 1)
    ok = (ang > deg) & (ang > CREASE_RATIO * others)
    if ref is not None:  # (ref_pts, ref_n, tree): a gently turning cage edge on a rounded-off Tripo edge
        soft = np.nonzero(~ok & (ang > FLANK_CAGE_DEG))[0]
        if len(soft):
            mid = 0.5 * (poly.V[E[soft, 0]] + poly.V[E[soft, 1]])
            ok[soft[ref_flanks(mid, *ref)]] = True
    if exclude is not None:  # no feature curves inside regenerated relief: its own borders are its crisp lines
        ok &= ~(exclude[E[:, 0]] | exclude[E[:, 1]])
    cand = np.nonzero(ok)[0]
    if len(cand) == 0:
        return {}
    from scipy.sparse.csgraph import connected_components
    n = len(poly.V)
    g = sp.coo_matrix((np.ones(len(cand)), (E[cand, 0], E[cand, 1])), shape=(n, n))
    _, lab = connected_components(g, directed=False)
    # no corners: a vertex with more than two creases is pinned by Catmull-Clark's corner rule at its cage position,
    # which lies off the fitted surface, so it pokes out as a spike. An organic figure has curves, not corners: each
    # vertex keeps its two most turned creases
    order = cand[np.argsort(-ang[cand])]
    cnt = np.zeros(n, int)
    kept = []
    for e in order:
        a, b = E[e]
        if cnt[a] < 2 and cnt[b] < 2:
            kept.append(e)
            cnt[a] += 1
            cnt[b] += 1
    cand = np.asarray(sorted(kept), int)
    g = sp.coo_matrix((np.ones(len(cand)), (E[cand, 0], E[cand, 1])), shape=(n, n))
    _, lab = connected_components(g, directed=False)
    comp = lab[E[cand, 0]]
    size = np.bincount(comp)
    keep = cand[size[comp] >= min_chain]
    return {(int(a), int(b)): float(sharpness) for a, b in E[keep]}


# =================================================================================================================
# 5. Relief: repeated detail regenerated as exact procedural geometry
# =================================================================================================================

RELIEF = {
    "zone_rms_mm": 0.03,        # residual RMS above this (Tripo's skin wobble is 3–8 µm): the reference has relief
    "zone_min_mm2": 2.0,        # smaller relief patches are plain metal
    "smooth_mm": 0.8,           # analysis scale of the zone energy and the structure tensor
    "strand_aniso": 0.45,       # structure-tensor anisotropy above this: oriented ridges (hair, feathers, fins)
    "fade_mm": 0.5,             # relief fades in over this distance from a zone's border
    "min_peaks": 8,             # a zone is repeated relief only with at least this many bumps / ridges
    "scales": {"pitch": (0.9, 2.5), "depth": (0.08, 0.22)},
    "strands": {"pitch": (0.35, 1.0), "depth": (0.06, 0.18)},
    "feathers": {"pitch": (0.6, 1.4), "depth": (0.08, 0.2)},
    "behind_mm": 0.45,          # metal kept behind the deepest relief (CONVENTIONS §4 figure shell 0.45–0.6)
}


def mesh_adjacency(F_tri: np.ndarray, n: int) -> sp.csr_matrix:
    e = np.vstack([F_tri[:, [0, 1]], F_tri[:, [1, 2]], F_tri[:, [2, 0]]])
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    A = ((A + A.T) > 0).astype(float)
    return A


def diffuse(A: sp.csr_matrix, x: np.ndarray, sigma_mm: float, h_mm: float) -> np.ndarray:
    """Gaussian-like smoothing of a per-vertex field by repeated neighbour averaging on the mesh graph (k steps of
    a lazy random walk spread about h·sqrt(k/2))."""
    k = max(1, int(round(2 * (sigma_mm / max(h_mm, 1e-6)) ** 2)))
    deg = np.asarray(A.sum(1)).ravel()
    W = sp.diags(0.5 / np.maximum(deg, 1)) @ A
    y = x.astype(float).copy()
    for _ in range(k):
        y = 0.5 * y + W @ y
    return y


def face_gradients(V, F_tri, f):
    """Per-face gradient (3D, in the face plane) of a piecewise-linear vertex field f; returns (grad, area, normal)."""
    a, b, c = V[F_tri[:, 0]], V[F_tri[:, 1]], V[F_tri[:, 2]]
    n = np.cross(b - a, c - a)
    A2 = np.linalg.norm(n, axis=1) + 1e-18
    nu = n / A2[:, None]
    g = (np.cross(nu, c - b) * f[F_tri[:, 0], None] + np.cross(nu, a - c) * f[F_tri[:, 1], None]
         + np.cross(nu, b - a) * f[F_tri[:, 2], None]) / A2[:, None]
    return g, 0.5 * A2, nu


def to_vertices(F_tri, n, X, w):
    out = np.zeros((n,) + X.shape[1:])
    wsum = np.zeros(n)
    for j in range(3):
        np.add.at(out, F_tri[:, j], X * w.reshape((-1,) + (1,) * (X.ndim - 1)))
        np.add.at(wsum, F_tri[:, j], w)
    return out / np.maximum(wsum, 1e-18).reshape((-1,) + (1,) * (X.ndim - 1))


def residual(V, Vn, ref_pts, ref_n, tree=None, max_dist: float = 0.4):
    """Signed height of the reference above the surface along its normal (0 where there is no compatible match)."""
    tree = tree or cKDTree(ref_pts)
    d, j = tree.query(V, workers=-1)
    r = ((ref_pts[j] - V) * Vn).sum(1)
    ok = (d < max_dist) & ((ref_n[j] * Vn).sum(1) > 0.5)
    return np.where(ok, r, 0.0)


def analyse_relief(V, F_tri, r, h_mm: float, rules: dict = RELIEF) -> dict:
    """Read the relief the reference carries above the fitted form. Per vertex: zone label (0 plain, 1 scales,
    2 strands), the relief RMS, the ridge direction (strands run along it) and the pitch, estimated as
    2π · rms(r) / rms(|∇r|) (exact for a sinusoid; × √2 for isotropic bumps). Zones smaller than zone_min_mm2 are plain."""
    n = len(V)
    A = mesh_adjacency(F_tri, n)
    rl = r - diffuse(A, r, 2.0 * rules["smooth_mm"], h_mm)            # band-pass: no long-wave fit bias
    e = np.sqrt(np.maximum(diffuse(A, rl ** 2, rules["smooth_mm"], h_mm), 0))
    g, area, fn = face_gradients(V, F_tri, rl)
    T = to_vertices(F_tri, n, g[:, :, None] * g[:, None, :], area)
    T = diffuse(A, T.reshape(n, 9), rules["smooth_mm"], h_mm).reshape(n, 3, 3)
    gg = np.sqrt(np.maximum(np.trace(T, axis1=1, axis2=2), 1e-18))
    w, U = np.linalg.eigh(T)                                          # ascending; the normal direction is ~0
    aniso = (w[:, 2] - w[:, 1]) / (w[:, 2] + w[:, 1] + 1e-18)
    across = U[:, :, 2]                                                # the gradient direction: across the ridges
    vn = to_vertices(F_tri, n, fn, area)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12
    along = np.cross(vn, across)
    along /= np.linalg.norm(along, axis=1, keepdims=True) + 1e-12
    pitch = 2 * np.pi * e / gg * np.sqrt(2 - np.clip(aniso, 0, 1))   # 2D bumps split |∇r| over two axes: × √2
    zone = np.where(e > rules["zone_rms_mm"], np.where(aniso > rules["strand_aniso"], 2, 1), 0)
    # drop small patches (connected components of each label on the mesh graph)
    from scipy.sparse.csgraph import connected_components
    varea = to_vertices(F_tri, n, np.ones(len(F_tri)), np.ones(len(F_tri))) * 0 + \
        np.bincount(F_tri.ravel(), weights=np.repeat(area / 3, 3), minlength=n)
    tree = cKDTree(V)
    zpitch = np.zeros(n)
    stats = []
    for lab in (1, 2):
        m = zone == lab
        if not m.any():
            continue
        sub = A[m][:, m]
        nc, cl = connected_components(sub, directed=False)
        za = np.bincount(cl, weights=varea[m], minlength=nc)
        idx = np.nonzero(m)[0]
        for c in range(nc):
            mem = idx[cl == c]
            p = float(np.median(pitch[mem]))
            # repeated relief, not a one-off form feature (a face, a paw): many peaks of one size over the zone
            nb = tree.query_ball_point(V[mem], 0.35 * p, workers=-1)
            peaks = sum(1 for v, ids in zip(mem, nb) if rl[v] > 0 and rl[v] >= rl[ids].max())
            rep = za[c] >= max(rules["zone_min_mm2"], 4 * p * p) and peaks >= rules["min_peaks"]
            if not rep:
                zone[mem] = 0
                continue
            zpitch[mem] = p
            stats.append({"kind": ("scales", "strands")[lab - 1], "area_mm2": round(float(za[c]), 1),
                          "pitch_mm": round(p, 3), "peaks": int(peaks),
                          "rms_mm": round(float(np.median(e[mem])), 4)})
    return {"zone": zone, "zones": stats, "zone_pitch": zpitch, "rms": e, "aniso": aniso, "along": along, "pitch": pitch, "normal": vn,
            "area": {k: round(float(varea[zone == i].sum()), 1) for i, k in ((0, "plain"), (1, "scales"),
                                                                             (2, "strands"))}}


def _align_signs(A: sp.csr_matrix, D: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Make a line field a vector field inside `mask` (breadth-first from each component's first vertex)."""
    from scipy.sparse.csgraph import breadth_first_order
    D = D.copy()
    seen = ~mask.copy()
    Am = A.multiply(mask[:, None]).multiply(mask[None, :]).tocsr()
    for s in np.nonzero(mask)[0]:
        if seen[s]:
            continue
        order, pred = breadth_first_order(Am, s, directed=False, return_predecessors=True)
        for v in order[1:]:
            if (D[v] @ D[pred[v]]) < 0:
                D[v] = -D[v]
        seen[order] = True
    return D


def stripe_phase(V, F_tri, along, mask, pitch):
    """A scalar phase φ on the masked region whose gradient is ⟂ `along` with |∇φ| = 1 / pitch (least squares
    Poisson solve), so frac(φ) cuts strands that run along the field at an even pitch."""
    n = len(V)
    A = mesh_adjacency(F_tri, n)
    D = _align_signs(A, along, mask)
    g, area, fn = face_gradients(V, F_tri, np.zeros(n))
    Df = D[F_tri].mean(1)
    pf = pitch[F_tri].mean(1)
    target = np.cross(fn, Df) / (np.linalg.norm(Df, axis=1, keepdims=True) + 1e-12) / pf[:, None]
    fm = mask[F_tri].all(1)
    # gradient operator G (3 rows per face) for the masked faces
    Fm = F_tri[fm]
    a, b, c = V[Fm[:, 0]], V[Fm[:, 1]], V[Fm[:, 2]]
    nn = np.cross(b - a, c - a)
    A2 = np.linalg.norm(nn, axis=1) + 1e-18
    nu = nn / A2[:, None]
    cols = [np.cross(nu, c - b) / A2[:, None], np.cross(nu, a - c) / A2[:, None], np.cross(nu, b - a) / A2[:, None]]
    sw = np.sqrt(0.5 * A2)
    rows, cc, vals = [], [], []
    for k in range(3):
        for j in range(3):
            rows.append(3 * np.arange(len(Fm)) + k)
            cc.append(Fm[:, j])
            vals.append(cols[j][:, k] * sw)
    G = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cc))), shape=(3 * len(Fm), n))
    rhs = (target[fm] * sw[:, None]).ravel()
    used = np.unique(Fm)
    G = G[:, used]
    M = (G.T @ G + 1e-8 * sp.identity(len(used))).tocsc()
    phi = np.zeros(n)
    phi[used] = spsolve(M, G.T @ rhs)
    return phi


def poisson_centres(P, spacing: float, seed: int = 0):
    """Dart-throwing Poisson-disk subset of the points P at `spacing` (cell centres for scales)."""
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(P))
    tree = cKDTree(P)
    taken = np.zeros(len(P), bool)
    blocked = np.zeros(len(P), bool)
    for i in order:
        if blocked[i]:
            continue
        taken[i] = True
        blocked[tree.query_ball_point(P[i], spacing)] = True
    return np.nonzero(taken)[0]


def strand_profile(u, kind: str = "strands", k: float = 6.0):
    """Height 0..1 across one strand (u = frac(φ) in [0, 1)): a full round crown and a narrow parting with a small
    rounded bottom (1 − |cos πu|^k: half depth at 0.3 of the pitch for k = 6), band-limited so the parting line stays
    clean on a 0.05 mm mesh instead of aliasing into a jagged V. Feathers lean their barbs one way."""
    h = 1 - np.abs(np.cos(np.pi * u)) ** k
    if kind == "feathers":
        h = h * (1 - 0.35 * u)
    return h


def scale_profile(b, w):
    """Height 0..1 of a scale at distance b inside its rim: a rounded rise over w into a domed crown."""
    t = np.clip(b / w, 0, 1)
    return 1 - (1 - t) ** 2


def lloyd_centres(P, spacing: float, iters: int = 6, seed: int = 0):
    """Evenly spaced cell centres on a point-sampled surface patch: Poisson-disk darts, then Lloyd relaxation
    (each centre moves to the mean of the samples nearest to it, snapped back onto the samples)."""
    sub = P if len(P) <= 150_000 else P[np.random.default_rng(seed).choice(len(P), 150_000, replace=False)]
    C = sub[poisson_centres(sub, spacing, seed)]
    st = cKDTree(sub)
    for _ in range(iters):
        _, a = cKDTree(C).query(sub, workers=-1)
        cnt = np.bincount(a, minlength=len(C))
        M = np.stack([np.bincount(a, sub[:, k], len(C)) for k in range(3)], 1) / np.maximum(cnt, 1)[:, None]
        C = np.where(cnt[:, None] > 0, sub[st.query(M, workers=-1)[1]], C)
    return C


def imbricated_scales(V, mask, pitch: float, along=None, seed: int = 0):
    """Fish / dragon scales (height 0..1 per vertex): evenly spaced centres, each scale a disk of radius 0.62·pitch;
    where disks overlap the scale further along the flow lies on top, so every scale shows as a crescent whose rim
    is a crisp arc and whose body rises behind it (the designer mermaid's tail). Without a flow the cells are
    domed Voronoi scales."""
    h = np.zeros(len(V))
    idx = np.nonzero(mask)[0]
    C = lloyd_centres(V[idx], pitch, seed=seed)
    k = min(6, len(C))
    d, j = cKDTree(C).query(V[idx], k, workers=-1)
    d, j = d.reshape(len(idx), k), j.reshape(len(idx), k)
    R = 0.62 * pitch
    if along is None or k < 2:
        b = 0.5 * (d[:, 1] - d[:, 0]) if k >= 2 else R - d[:, 0]
        h[idx] = scale_profile(np.maximum(b, 0), 0.3 * pitch)
        return h
    t = along[idx]
    fwd_raw = np.einsum("ikj,ij->ik", C[j], t)                   # how far along the flow each candidate centre is
    fwd = np.where(d < R, fwd_raw, -np.inf)
    top = np.argmax(fwd, axis=1)
    top[~np.isfinite(fwd.max(1))] = 0
    ii = np.arange(len(idx))
    rim = np.maximum(R - d[ii, top], 0)                          # distance inside the visible scale's rim
    # the rim of a scale further along (lying over this one) is a groove, not a cliff: dip to 0 within g of it
    g = max(0.12 * pitch, 2 * FINAL_EDGE_MM)
    ahead = fwd_raw > fwd_raw[ii, top][:, None]
    near = np.where(ahead, np.maximum(d - R, 0), np.inf).min(1)
    seam = np.clip(near / g, 0, 1)
    h[idx] = scale_profile(rim, 0.45 * pitch) * (seam * (2 - seam))
    return h


# --- feature curves as swept wire (crisp, alias-free: the mesh follows the curve, as a CAD pipe does) ----------

WIRE = {"radius": 0.17,          # Ø 0.34: the designer mermaid's scale rims; ≥ the 0.25 mm finest feature (CONVENTIONS §4)
        "sides": 12, "step": 0.03, "dish": 0.06,
        "sink": 0.04,            # mm the wire's centre sits below the surface (it stands 0.13 proud)
        "max_turn_cos": 0.9,     # the rim follows the scale's face only within 26° of its normal
        "taper": 0.2}            # mm: wire ends thin and dive under the surface over this length


def tube(pts: np.ndarray, nrm: np.ndarray, r: float, sides: int = WIRE["sides"], cap_rings: int = 4,
         taper: float = 0.0):
    """A closed round wire of radius r swept along a polyline (frames from the surface normals), with hemispherical
    end caps (a flat cap is a 90° knife edge: it catches skin and cloth). taper (mm): over this length at each end the
    wire thins to 30 % and dives under the surface, so it goes in like a designer's wire instead of ending in a bead."""
    if len(pts) < 2:
        return None
    if taper > 0:
        seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        u = np.clip(np.minimum(seg, seg[-1] - seg) / taper, 0, 1)
        f = 0.3 + 0.7 * u * u * (3 - 2 * u)                      # smoothstep 0.3 → 1
        nn = nrm / (np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12)
        pts = pts - nn * (2 * r * (1 - f))[:, None]               # dive as it thins: the end lies 1.1 r under the
        # surface, so where the surface falls away (an edge) the end goes into the metal, not out into the air
        return _tube(pts, nrm, r * f, sides, cap_rings)
    return _tube(pts, nrm, np.full(len(pts), r), sides, cap_rings)


def _tube(pts, nrm, rad, sides, cap_rings):
    r0, r1 = float(rad[0]), float(rad[-1])
    t = np.gradient(pts, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
    n = nrm - (nrm * t).sum(1, keepdims=True) * t
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    # hemispheres: extra rings beyond each end, shrinking to a pole
    phi = np.linspace(0, np.pi / 2, cap_rings + 2)[1:-1]
    C = [pts[0] - t[0] * r0 * np.sin(f) for f in phi[::-1]] + list(pts) + [pts[-1] + t[-1] * r1 * np.sin(f) for f in phi]
    Rr = [r0 * np.cos(f) for f in phi[::-1]] + list(rad) + [r1 * np.cos(f) for f in phi]
    T = np.vstack([np.repeat(t[:1], cap_rings, 0), t, np.repeat(t[-1:], cap_rings, 0)])
    Nn = np.vstack([np.repeat(n[:1], cap_rings, 0), n, np.repeat(n[-1:], cap_rings, 0)])
    C, Rr = np.asarray(C), np.asarray(Rr)
    B = np.cross(T, Nn)
    ph = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    ring = C[:, None] + Rr[:, None, None] * (np.cos(ph)[None, :, None] * Nn[:, None] + np.sin(ph)[None, :, None] * B[:, None])
    k = len(C)
    poles = np.vstack([pts[0] - t[0] * r0, pts[-1] + t[-1] * r1])
    V = np.vstack([ring.reshape(-1, 3), poles])
    i = np.arange(k - 1)[:, None] * sides
    j = np.arange(sides)[None]
    a, bb = i + j, i + (j + 1) % sides
    c, d = a + sides, bb + sides
    F = [np.stack([a, c, bb], -1).reshape(-1, 3), np.stack([bb, c, d], -1).reshape(-1, 3)]
    s0, s1 = k * sides, k * sides + 1
    F.append(np.c_[np.full(sides, s0), j[0], (j[0] + 1) % sides])
    F.append(np.c_[np.full(sides, s1), (k - 1) * sides + (j[0] + 1) % sides, (k - 1) * sides + j[0]])
    m = trimesh.Trimesh(V, np.vstack(F), process=False)
    if m.volume < 0:
        m.invert()
    return m


SCALE_R = 0.8   # scale radius / centre spacing: neighbours overlap, so each scale shows as a crescent


def scale_rims(V, Vn, mask, pitch: float, along, seed: int = 0, keep=None, tree=None):
    """The visible rim arcs of imbricated scales on the surface (V, Vn) inside mask: evenly spaced centres (Lloyd),
    each scale a disk of radius SCALE_R·pitch in its tangent plane (overlapping its neighbours by half); an arc point is visible unless a scale further
    along the flow covers it. Returns (polylines [(points, normals)], centres, dish height per vertex 0..1).
    keep(points) → bool clips the arcs (e.g. to where the zone has fully faded in)."""
    idx = np.nonzero(mask)[0]
    tree = tree or cKDTree(V)
    C = lloyd_centres(V[idx], pitch, seed=seed)
    _, ci = tree.query(C, workers=-1)
    Cn, Ct = Vn[ci], along[ci]
    Ct = Ct - (Ct * Cn).sum(1, keepdims=True) * Cn
    Ct /= np.linalg.norm(Ct, axis=1, keepdims=True) + 1e-12
    Cb = np.cross(Cn, Ct)
    R = SCALE_R * pitch
    ct = cKDTree(C)
    m = max(24, int(np.ceil(2 * np.pi * R / WIRE["step"])))
    th = np.linspace(0, 2 * np.pi, m, endpoint=False)
    lines = []
    for k in range(len(C)):
        Q = C[k] + R * (np.cos(th)[:, None] * Ct[k] + np.sin(th)[:, None] * Cb[k])
        nb = [o for o in ct.query_ball_point(C[k], 2 * R) if o != k and (C[o] - C[k]) @ Ct[k] > 1e-9]
        vis = np.ones(m, bool)
        for o in nb:
            vis &= np.linalg.norm(Q - C[o], axis=1) >= R
        # project onto the surface: nearest vertex, then its tangent plane
        dq, j = tree.query(Q, workers=-1)
        Qp = Q - ((Q - V[j]) * Vn[j]).sum(1, keepdims=True) * Vn[j]
        vis &= mask[j] & (np.linalg.norm(Qp - V[j], axis=1) < 0.25)   # the surface is there (no flying arcs)
        # the rim stays on the scale's own face: an arc running over an edge onto a side face would overhang it
        # and leave a thin web and trapped voids under the wire (castability)
        vis &= (Vn[j] @ Cn[k]) > WIRE["max_turn_cos"]
        if keep is not None:
            vis &= np.asarray(keep(Qp), bool)
        if not vis.any():
            continue
        if vis.all():
            runs = [np.r_[np.arange(m), 0]]
        else:  # runs of visible samples, wrapping around the circle
            start = int(np.nonzero(~vis)[0][0])
            order = np.roll(np.arange(m), -start)
            v = vis[order]
            cuts = np.split(order, np.nonzero(np.diff(v.astype(int)))[0] + 1)
            runs = [c for c in cuts if vis[c[0]]]
        for rr in runs:
            if len(rr) >= 4:  # the wire sits sunk into the base, so it fuses along its whole length
                lines.append((Qp[rr] - WIRE["sink"] * Vn[j[rr]], Vn[j[rr]]))
    # the field inside each scale dishes slightly toward its centre (where the designer seats a stone)
    d, _ = ct.query(V[idx], workers=-1)
    dish = np.zeros(len(V))
    dish[idx] = np.clip(1 - (d / R) ** 2, 0, 1)
    return lines, C, dish


SPECK_MM3 = 0.5   # union slivers below this are not metal anyone designed


def _drop_specks(man):
    import manifold3d as m3d
    parts = man.decompose()
    keep = [q for q in parts if q.volume() >= SPECK_MM3]
    if len(keep) == len(parts) or not keep:
        return man
    return m3d.Manifold.batch_boolean(keep, m3d.OpType.Add) if len(keep) > 1 else keep[0]


def wires_manifold(lines, r: float = WIRE["radius"]):
    """All wires as one manifold3d solid (each tube a closed manifold, unioned in one batch)."""
    import manifold3d as m3d
    parts = []
    for pts, nrm in lines:
        t = tube(pts, nrm, r, taper=WIRE["taper"])
        if t is None:
            continue
        mm = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(t.vertices, np.float32),
                                   tri_verts=np.asarray(t.faces, np.uint32)))
        if mm.status().name == "NoError" and not mm.is_empty():
            parts.append(mm)
    if not parts:
        return None
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)


def synthesize_relief(V, F_tri, Vn, zones: list[dict], A=None, seed: int = 0, inside=None):
    """Per-vertex displacement along Vn for the given zones. Each zone: {kind, mask (bool per vertex), pitch
    (scalar or per vertex), depth, along (n, 3) for strands/feathers, fade (0..1 per vertex)}. The relief is
    centred on the fitted surface (crowns above, partings below) so the volume and the silhouette stay.
    `inside`: callable(points) → True where there is metal (the clean volume), so no relief cuts through a wall."""
    n = len(V)
    disp = np.zeros(n)
    for z in zones:
        m = z["mask"]
        if not m.any():
            continue
        depth = float(z["depth"])
        pitch = np.broadcast_to(np.asarray(z["pitch"], float), (n,)).copy()
        fade = z.get("fade", np.ones(n))
        if z["kind"] in ("strands", "feathers"):
            phi = stripe_phase(V, F_tri, z["along"], m, pitch)
            h = strand_profile(phi - np.floor(phi), z["kind"])
            h -= float(np.mean(strand_profile(np.linspace(0, 1, 101), z["kind"])))
        else:
            h = imbricated_scales(V, m, float(np.median(pitch[m])), z.get("along"), seed) - 0.6
        disp += np.where(m, depth * h * fade, 0.0)
    if inside is not None:  # never cut deeper than the wall allows: metal must remain behind the deepest point
        deep = disp < 0
        if deep.any():
            q = V[deep] + Vn[deep] * (disp[deep] - RELIEF["behind_mm"])[:, None]
            ok = inside(q)
            dd = disp[deep]
            dd[~ok] = 0.0
            disp[deep] = dd
    return disp


# =================================================================================================================
# The pipeline and the Component
# =================================================================================================================

def _levels_for(cage_edge: float, final_edge: float) -> int:
    return max(1, int(math.ceil(math.log2(max(cage_edge / final_edge, 1.0)))))


def _flow_on(V_target, V_src, dirs):
    _, j = cKDTree(V_src).query(V_target, workers=-1)
    return dirs[j]


def sculpt_mesh(ref: trimesh.Trimesh, symmetry: str | None = None, relief: str | list = "none",
                cage_mm: float = CAGE_MM, final_edge: float = FINAL_EDGE_MM, pitch: float = PITCH_MM,
                ring: bool = True, seed: int = 0, fair: float = FAIR, where=None, bore_mm: float | None = None,
                min_wall: float = MIN_WALL_MM, bodies: int = 1):
    """The reference (mm, FRAME) → a clean jewelry-grade surface. Returns (trimesh, report).
    symmetry: 'mirror' makes the piece exactly mirror-symmetric across the reference's best plane.
    relief: a list of zones from the plan (cad.intent / cad.fit): {kind: scales|strands|hair|feathers,
    where: callable(points) -> bool, pitch, depth, direction: callable(points) -> (n, 3) (optional; default the form's
    flow)}; the base under each zone is faired smooth and the relief regenerated on it. 'none' (default): the clean
    polished form. where: callable(points) → bool keeps only that part of the reference, closed at the cut.
    bore_mm: the finger hole, cut as an exact cylinder along Y. min_wall: thinner sheets and wires are grown to it.
    bodies: how many separate pieces the design has (2 for a pair). 'auto': also read the relief the reference carries and report it in `relief_suggested`; it is
    NOT applied, because where scales, hair or plain polish go is design intent, and Tripo's lumpy form reads as
    relief almost everywhere (the mermaid: 1285 of 2186 mm²)."""
    t0 = time.time()
    rep: dict = {"stages": {}}

    def stage(name, **kw):
        rep["stages"][name] = {"s": round(time.time() - t0, 1), **kw}

    plane = None
    if symmetry == "mirror":
        Sy = _engine("symmetry")
        name, plane = Sy.detect(ref, ring=ring)[0]
        rep["mirror_plane"] = {"name": name, "match": round(float(plane.match), 3)}
    zones = relief if isinstance(relief, (list, tuple)) else []
    close = [(z["where"], z.get("close", ZONE_CLOSE_MM)) for z in zones]
    clean, cinfo = clean_volume(ref, pitch=pitch, plane=plane, close=close, region=where, floor=min_wall,
                                hole_radius=bore_mm / 2 if bore_mm else None)
    inside = cinfo.pop("inside")
    stage("clean_volume", **cinfo)
    # the fit's targets are the clean volume, not the raw sketch: it carries the closed cut, the thickened walls,
    # the closed pits and the mirroring, none of which the sketch has
    P, N = _sample(clean, 0.03, seed)
    tree = cKDTree(P)
    cage = decimate(clean, cage_mm)
    # relaxation evens the triangles but would slide the vertices QEM put on the form's edges off them, onto one
    # flank (a 12 mm box came out with wavy, lumpy edges): those stay where they are
    ang = np.degrees(cage.face_adjacency_angles)
    on_edge = np.zeros(len(cage.vertices), bool)
    on_edge[np.unique(cage.face_adjacency_edges[ang > RELAX_KEEP_DEG])] = True
    cage = relax(cage, P, N, iters=5, keep=on_edge)
    cv, cf = np.asarray(cage.vertices), np.asarray(cage.faces)
    flow = principal_field(cv, cf, 2.5 * cage_mm)
    poly = pair_quads(cage, max_dev_deg=40.0, flow=flow)
    k = poly.sizes
    stage("cage", vertices=len(poly.V), quads=int((k == 4).sum()), triangles=int((k == 3).sum()))
    log: list = []
    poly = fit_cage(poly, P, N, levels=2, iters=3, ref_tree=tree, log=log, fair=fair)
    stage("fit_form", **log[-1])

    if relief == "auto":  # read, never applied: where relief goes is design intent (the plan's zones)
        base = fit_cage(poly, P, N, levels=2, iters=2, ref_tree=tree, fair=ANALYSIS_FAIR)
        an, _ = subdivide(base, 2)
        avn, _ = poly_normals(an.V, an.F)
        ana = analyse_relief(an.V, an.triangles(), residual(an.V, avn, P, N, tree), cage_mm / 4)
        rep["relief_suggested"] = ana["zones"]
        stage("relief_analysis", zones=len(ana["zones"]))
    relief_mask_cage = np.zeros(len(poly.V), bool)
    fair_w = None
    if zones:
        # the base under regenerated relief is a smooth form: a relief zone (+ a margin) is faired hard
        an, _ = subdivide(poly, 2)
        aT = an.triangles()
        zmask = np.zeros(len(an.V), bool)
        for z in zones:
            zmask |= np.asarray(z["where"](an.V), bool)
        soft = diffuse(mesh_adjacency(aT, len(an.V)), zmask.astype(float), 0.4, cage_mm / 4)
        relief_mask_cage = soft[: len(poly.V)] > 0.2           # the first vertices of a subdivision are the cage's
        fair_w = 1.0 + ZONE_FAIR * np.clip(soft[: len(poly.V)] * 2, 0, 1)
        log = []
        poly = fit_cage(poly, P, N, levels=2, iters=2, ref_tree=tree, log=log, fair_w=fair_w, fair=fair)
        stage("fit_base", **log[-1])
    poly.sharp = find_creases(poly, exclude=relief_mask_cage, ref=(P, N, tree))
    cv_ids = np.unique(np.asarray(list(poly.sharp.keys()), int).ravel()) if poly.sharp else np.zeros(0, int)
    anchors = None
    if len(cv_ids):
        tg = feature_targets(poly.V[cv_ids], P, N, tree)
        ok = np.isfinite(tg).all(1)
        anchors = (cv_ids[ok], tg[ok])
        poly.V[cv_ids[ok]] = tg[ok]
    log = []
    poly = fit_cage(poly, P, N, levels=2, iters=2, ref_tree=tree, log=log, fair_w=fair_w, fair=fair, anchors=anchors)
    stage("fit_creases", creases=len(poly.sharp), feature_anchors=0 if anchors is None else len(anchors[0]),
          **log[-1])

    L = _levels_for(cage_mm, final_edge)
    fin, _ = subdivide(poly, L)
    V, T = fin.V, fin.triangles()
    Vn, _ = poly_normals(V, fin.F)
    stage("subdivide", levels=L, faces=len(T))
    if zones:
        A = mesh_adjacency(T, len(V))
        base_tree = cKDTree(V)  # the fitted surface before any relief: one tree for every zone
        flow_dirs = _flow_on(V, cv, flow[0])
        zl, zones_out = [], []
        wire_lines: list = []
        dish_disp = np.zeros(len(V))
        for z in zones:
            kind = z["kind"]
            rule = RELIEF.get("strands" if kind == "hair" else kind, RELIEF["scales"])
            m = np.asarray(z["where"](V), bool)
            if not m.any():
                continue
            fade = np.clip(diffuse(A, m.astype(float), RELIEF["fade_mm"], final_edge) * 2 - 0.5, 0, 1)
            pz = float(np.clip(z.get("pitch", np.mean(rule["pitch"])), *rule["pitch"]))
            depth = float(np.clip(z.get("depth", np.mean(rule["depth"])), *rule["depth"]))
            d = z.get("direction")
            along = np.asarray(d(V), float) if callable(d) else flow_dirs
            along = along - (along * Vn).sum(1, keepdims=True) * Vn
            along /= np.linalg.norm(along, axis=1, keepdims=True) + 1e-12
            if not callable(d):
                along = _align_signs(A, along, m)
            if kind == "plain":  # a smooth polished base, nothing added
                continue
            if kind == "scales":  # rims as swept wire + a shallow dish per scale
                ln, cen, dish = scale_rims(V, Vn, m, pz, along, seed, tree=base_tree,
                                           keep=lambda Q, f=fade: f[base_tree.query(Q)[1]] > 0.5)
                wire_lines += ln
                dish_disp -= WIRE["dish"] * dish * fade
                zones_out.append({"kind": kind, "pitch_mm": round(pz, 3), "scales": len(cen), "rim_arcs": len(ln),
                                  "wire_d_mm": 2 * WIRE["radius"]})
                continue
            zl.append({"kind": "strands" if kind == "hair" else kind, "mask": m, "pitch": pz, "depth": depth,
                       "along": along, "fade": fade})
            zones_out.append({"kind": kind, "pitch_mm": round(pz, 3), "depth_mm": round(depth, 3),
                              "area_mm2": round(float(m.mean() * fin.to_trimesh().area), 1)})
        disp = synthesize_relief(V, T, Vn, zl, seed=seed, inside=inside) + dish_disp
        V = V + Vn * disp[:, None]
        stage("relief", zones=zones_out)
    out = trimesh.Trimesh(V, T, process=False)
    if zones and wire_lines:
        import manifold3d as m3d
        wm = wires_manifold(wire_lines)
        base = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(V, np.float32), tri_verts=np.asarray(T, np.uint32)))
        u = base + wm
        parts = u.decompose()
        if len(parts) > len(base.decompose()):  # a wire that does not touch the figure is dropped, never shipped
            keep = [q for q in parts if not (q ^ base).is_empty()]
            u = m3d.Manifold.batch_boolean(keep, m3d.OpType.Add) if len(keep) > 1 else keep[0]
        u = _drop_specks(u).to_mesh()
        out = trimesh.Trimesh(np.asarray(u.vert_properties)[:, :3], np.asarray(u.tri_verts), process=False)
        stage("wires", arcs=len(wire_lines), faces=len(out.faces))
    if plane is not None:
        Sy = _engine("symmetry")
        out = Sy.mirror_half(out, plane)
        stage("mirror")
    out = _as_solid(out)
    if bore_mm:
        out = cut_bore(out, bore_mm)
        stage("bore", diameter_mm=round(float(bore_mm), 3))
    out = separate_touches(out)
    rep["guards"] = guards(out, clean, bodies)
    rep["provenance"] = ("rebuilt: Catmull-Clark subdivision surface of a fitted cage + procedural relief; "
                         "no reference vertex or face is delivered")
    rep["seconds"] = round(time.time() - t0, 1)
    rep["cage"] = poly
    return out, rep


def _as_solid(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """The delivered mesh as manifold3d sees the solid: welded, specks dropped, one consistent closed surface."""
    import manifold3d as m3d
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    if man.status().name != "NoError":
        return mesh
    o = _drop_specks(man).to_mesh()
    return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)


def cut_bore(mesh: trimesh.Trimesh, diameter: float) -> trimesh.Trimesh:
    """The finger hole as exact CAD: a cylinder of `diameter` along the finger axis (Y) is cut out, so the size is
    the ordered one however lumpy the sketch's hole is."""
    import manifold3d as m3d
    length = 2 * float(np.abs(mesh.bounds[:, 1]).max()) + 2.0
    drill = m3d.Manifold.cylinder(length, diameter / 2, circular_segments=CUT_SEGMENTS, center=True).rotate([90, 0, 0])
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    if man.status().name != "NoError":
        raise ValueError(f"finger hole: the figure is not a solid ({man.status().name})")
    o = _drop_specks(man - drill).to_mesh()
    return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)


def guards(out: trimesh.Trimesh, ref: trimesh.Trimesh, bodies: int = 1) -> dict:
    """Closed, consistently oriented, a manifold3d solid of exactly `bodies` pieces, volume close to the clean
    reference's (when the reference is closed)."""
    import manifold3d as m3d
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(out.vertices, np.float32),
                                tri_verts=np.asarray(out.faces, np.uint32)))
    vol_ref = abs(float(ref.volume)) if ref.is_watertight else None
    as_stl = trimesh.Trimesh(np.asarray(out.vertices, np.float32), out.faces, process=True)  # welded by position
    g = {"watertight": bool(out.is_watertight and as_stl.is_watertight), "winding_consistent": bool(out.is_winding_consistent),
         "manifold": man.status().name, "volume_mm3": round(float(man.volume()), 2),
         "volume_vs_ref": round(float(man.volume()) / vol_ref, 4) if vol_ref else None,
         "bodies": len(man.decompose())}
    g["ok"] = g["watertight"] and g["winding_consistent"] and g["manifold"] == "NoError" and \
        g["bodies"] == bodies and \
        (g["volume_vs_ref"] is None or abs(g["volume_vs_ref"] - 1) < MAX_VOLUME_DRIFT)
    return g


def _classify_on_copy(tm: trimesh.Trimesh, frame, man):
    """lighten.classify_faces casts two rays per inward face in Python: many minutes on a 2 M-face figure. The labels
    are read on a copy simplified by CLASSIFY_SIMPLIFY_MM and carried to each face from the nearest copy face; walls
    are still measured from the full surface."""
    import lighten
    small_man = man.simplify(CLASSIFY_SIMPLIFY_MM)
    small = lighten.to_trimesh(small_man)
    concealed, side = lighten.classify_faces(small, frame, small_man)
    near = cKDTree(small.triangles_center).query(tm.triangles_center)[1]
    return concealed[near], side[near]


def _castability_worse(solid: trimesh.Trimesh, opened: trimesh.Trimesh, ring: bool) -> tuple[bool, dict]:
    """Whether the opened figure fails a castability check the solid one passes (lighten's rule), each read from
    exactly the triangles its STL holds (float32, same order). Near the feeder limit the count moves with the last
    bits and the face order: a reading of the in-memory solid gave CB05 'warn' where its file failed with 18.
    Returns (worse, both verdicts)."""
    import castability
    import lighten

    def verdict(mesh: trimesh.Trimesh) -> dict:
        tris = np.asarray(mesh.vertices, np.float32)[np.asarray(mesh.faces)].astype(np.float64)
        rep, _ = castability.analyse(tris, kind="ring" if ring else None)
        return {"verdict": rep["verdict"], "checks": {n: c.get("verdict") for n, c in rep["checks"].items()}}

    before, after = verdict(solid), verdict(opened)
    return lighten.castability_regression(before, after), {"solid": before["checks"], "opened": after["checks"]}


def open_heavy_back(mesh: trimesh.Trimesh, karat: int, ring: bool) -> tuple[trimesh.Trimesh, dict]:
    """Open a heavy figure from its concealed side to save gold (KNOWDATA-08; GROUP_figurative §4.5): the finger
    side of a ring, the flat back of anything else. lighten.open_back keeps the karat's recommended wall (1.25 mm in
    18k) under every visible face, leaves the sizing segment solid and never makes a sealed hollow. `mesh` must be
    the whole piece: a cavity cut into one region of it could be sealed by the union. An opening that castability
    rates worse than the solid figure is not made: thick pads joined by the thin roof each need their own feeder
    (CB05: 19 against 9). Returns (mesh, report)."""
    import lighten
    pitch = max(lighten.RULES["pitch"], (np.prod(mesh.extents) / OPEN_BACK_VOXELS) ** (1 / 3))
    field_ = lighten.prepare(mesh, "ring" if ring else None, pitch=pitch, classify=_classify_on_copy)
    res = lighten.lighten(field_, "open_back", karat=f"{karat}k", version="recommended")
    opened = not res.checks.get("fallback") and res.volume_mm3 < res.volume_in_mm3
    scooped = lighten.to_trimesh(res.manifold) if opened else None
    rejected, verdicts = _castability_worse(mesh, scooped, ring) if opened else (False, None)
    opened = opened and not rejected
    report = {"opened": opened, "rejected_for_castability": rejected, "castability": verdicts,
              "wall_floor_mm": res.params["wall"], "least_wall_mm": res.checks.get("min_wall_mm"),
              "saved_frac": round(res.saved_frac, 3) if opened else 0.0, "checks": res.checks}
    return (scooped if opened else mesh), report


class Sculpt:
    """The sculpt component (track D). fit(ref, region) reads what to build; build(params) returns the figure Part.
    The finger hole is cut exactly at ref.id_mm. A whole figure (no "where") is opened from the back
    (open_heavy_back) unless region["open_back"] is False.
    region: {"bodies": separate pieces in the design (default 1), "symmetry": "mirror"|"none", "relief": "none"|"auto"|[zones] (see sculpt_mesh), "name": ..., "where": callable(points) ->
    bool to sculpt only part of the reference (the rest is built by the other tracks)}."""
    name = "sculpt"

    def fit(self, ref, region: dict | None = None) -> dict:
        region = dict(region or {})
        mesh = ref.mesh
        if mesh is None:
            raise ValueError("sculpt needs a reference mesh (a 3D sketch of the figure)")
        sym = region.get("symmetry") or _spec_symmetry(ref.spec)
        return {"mesh": mesh, "symmetry": sym, "relief": region.get("relief", "none"),
                "name": region.get("name", "figure"), "ring": ref.id_mm is not None or region.get("ring", True),
                "where": region.get("where"), "bore_mm": ref.id_mm, "bodies": region.get("bodies", 1),
                "karat": getattr(ref, "karat", 18), "open_back": region.get("open_back", True)}

    def build(self, params: dict) -> list:
        import manifold3d as m3d
        out, rep = sculpt_mesh(params["mesh"], symmetry=params.get("symmetry"), relief=params.get("relief", "none"),
                               ring=params.get("ring", True), where=params.get("where"),
                               bore_mm=params.get("bore_mm"), bodies=params.get("bodies", 1))
        if not rep["guards"]["ok"]:
            raise ValueError(f"sculpt guards failed for {params.get('name', 'figure')}: {rep['guards']}")
        meta = {k: v for k, v in rep.items() if k != "cage"}
        if params.get("open_back") and params.get("where") is None:
            out, meta["back_opening"] = open_heavy_back(out, params.get("karat", 18), params.get("ring", True))
        man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(out.vertices, np.float32),
                                    tri_verts=np.asarray(out.faces, np.uint32)))
        return [Part(name=params.get("name", "figure"), role="figure", shape=man, meta=meta)]


def _spec_symmetry(spec):
    if spec is None:
        return None
    v = spec.get("symmetry") if isinstance(spec, dict) else getattr(spec, "symmetry", None)
    return str(v) if v else None
