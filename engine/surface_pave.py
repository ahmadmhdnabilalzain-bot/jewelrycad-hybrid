"""Pavé over freeform sculpted surfaces: a mermaid tail, a panther body, a bombé dome.

`seats.pave_field` fills flat and cylindrical patches. A figure from image-to-3D is neither: Tripo
gives the form right at about 1 mm but melts the stones into bumps (PHASE0_RESULTS). This module lays
calibrated melee over any region of a mesh and rebuilds the pavé crisply on it:

1. A smooth reference surface S under the region: a robust local quadric fit to dense surface samples
   (it bridges seat holes, beads and melted bumps up to about 1 mm across).
2. Geodesic hex packing at stone pitch D + 0.05 (CONVENTIONS §3): a hex lattice grown over S from a
   seed, its direction carried from stone to stone, then gaps filled greedily. Every stone keeps at
   least the pitch to every other one, and girdles that would touch on concave parts are dropped.
3. Each seat oriented to the local normal of S, cut with `seats.round_seat_cutter` (cone 0.74 × D,
   through-hole 0.45 × D; 0.3–0.5 measured).
4. Shared domed beads (`seats.bead_pin`, Ø0.35–0.45 as on the figurative pairs) at the triangle
   centroids of the packing, 3–4 per stone, plus edge beads for stones on the region border.
5. A skin of 0.6–0.9 under the pavé (the figurative rule from a1 / mermaid, GROUP_figurative §4.6):
   metal is added up to the skin and, with back='open', the solid behind it is cut away towards the
   back of the piece, so the holes go through and nothing sealed remains (CONVENTIONS §1).

Everything is returned as a `seats.Setting`, so `seats.apply_settings` does the booleans (manifold3d)
and `seats.stone_solids` gives the gem bodies for the 3DM. Nothing here re-implements a seat, bead or
stone: the cutters and pins come from seats.py.

    region = SurfaceRegion(mesh, face_mask)              # or a predicate on points
    st = surface_pave(region, 1.0, skin=0.9)              # stones, beads, seats, skin, open back
    metal = seats.apply_settings(mesh, [st])
    print(st.meta['report'])

All dimensions are mm.
"""

from __future__ import annotations

import math
import os

import fast_simplification
import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial import cKDTree

import seats
import stone_policy
from cad.quality import STONE
from seats import RULES, Setting, StoneSlot

# --- Measured rules -------------------------------------------------------------------------------

SURFACE_RULES = {
    # CONVENTIONS §3 "Pavé on figurative/curved surfaces": skin 0.6–0.9, a through-hole per stone.
    # GROUP_figurative §4.6: pavé skin 0.6 (pavedome tiles) to 0.9 (mermaid figure).
    "skin": 0.9,
    "skin_range": (0.6, 0.9),
    # Tripo's surface over melted pavé is the stone tops, not the metal: the crown of a round
    # brilliant rises ≈ 0.33 × D above its seat plane (girdle 0.15 D + 0.02 D + crown 0.15 D).
    "seat_depth_ratio_ai": 0.33,
    # Stone border: centre ≥ D/2 + 0.35 from the region edge, a bead rim. Calibrated on pavedome
    # (analysis/COMPLEX_CONSTRUCTION.md): + 0.15 packed 117 stones on its 12 tiles, + 0.35 packs 60
    # (designer 55–60); the decode's tile rule "width = n columns × 0.9 + 2 × rim" with 1.6-wide
    # one-column tiles gives the same 0.35 rim.
    "edge_margin_add": 0.35,
    # Cell radius of the skin pucks and clearance caps: covers the hex Voronoi cell (p/√3 = 0.577 p)
    # with overlap, so no melted metal survives between stones.
    "cell_ratio": 0.70,
    # Cavity radius behind the skin (per stone, open back): see surface_pave.
    "cavity_ratio": 0.60,
    # Least metal between an open-back cavity and any other face of the piece (designer walls 0.4–0.5).
    "cavity_wall": 0.45,
    # Two open backs closer than this are joined: a thinner web is under the casting floor (0.25 mm).
    "web_min": 0.30,
    # CONVENTIONS §3 "Pavé on figurative/curved surfaces": beads Ø0.35–0.45 (a1, mermaid), smaller
    # than the 0.43–0.65 of flat pavé plates; 0.4 × D clamped to that range.
    "bead_ratio": 0.40,
    "bead_d_range": (0.35, 0.45),
    "cavity_sag": 0.05,
    # Clearance above S that the region shell clears: the melted stones and beads stand ≈ 0.3–0.4
    # proud of S. Kept low so a layer crossing above the pavé (an arm over a ribbon) is not clipped;
    # each seat cutter still clears its own stone (Ø D, 1.0 high).
    "clearance": 0.45,
    # Open back: cut away solid deeper than the skin when the back is within this depth.
    "back_max": 4.0,
    # Girdle-to-girdle gap over the whole girdle, tilted or not: the sign-off's floor (bench.stone_gap).
    "girdle_gap_min": stone_policy.SEAT["setter_girdle_gap_mm"],
    # A convex form brings the girdles closer than the lay: the pitch widens in steps, up to stone + pitch_gap_max.
    "pitch_step": 0.025,
    "pitch_gap_max": 0.25,
    "clash_share": 0.02,  # up to this share of the stones is left out instead of widening the whole field
}


# --- Regions --------------------------------------------------------------------------------------

def grow_region(mesh: trimesh.Trimesh, seed_point, radius: float, crease_deg: float = 35.0,
                max_turn_deg: float = 75.0) -> np.ndarray:
    """Face mask of a smooth patch around a seed: grown across face adjacency, within `radius` of
    the seed, never across a crease sharper than `crease_deg` (the edge of a ribbon, a rim, a
    claw), and never turning more than `max_turn_deg` from the seed normal. This is how a region is
    picked on an AI mesh (from a click, or from the understanding step's motif location); a box in
    space would also take the layers stacked under the patch."""
    seed_point = np.asarray(seed_point, float)
    c = mesh.triangles_center
    f0 = int(np.argmin(np.linalg.norm(c - seed_point, axis=1)))
    n0 = mesh.face_normals[f0]
    ok = (np.linalg.norm(c - seed_point, axis=1) <= radius) & (mesh.face_normals @ n0 > math.cos(math.radians(max_turn_deg)))
    adj = mesh.face_adjacency
    smooth = mesh.face_adjacency_angles < math.radians(crease_deg)
    a, b = adj[smooth, 0], adj[smooth, 1]
    import scipy.sparse as sps
    from scipy.sparse.csgraph import breadth_first_order
    keep = ok[a] & ok[b]
    g = sps.coo_matrix((np.ones(keep.sum()), (a[keep], b[keep])), shape=(len(c), len(c)))
    order = breadth_first_order(g, f0, directed=False, return_predecessors=False)
    mask = np.zeros(len(c), bool)
    mask[order] = True
    return mask


# --- Reference surface ----------------------------------------------------------------------------

def _masked_median(r, m, cnt):
    """Row medians of r over the mask m (cnt = m.sum(1) >= 1), exactly np.median of each row's masked values.
    The unmasked slots of a row are split between -inf and +inf, so every row's middle values sit at one of a
    few common positions, and one np.partition finds them all."""
    K = r.shape[1]
    lo = (K - cnt) // 2
    pad = np.cumsum(~m, axis=1)
    v = np.where(m, r, np.where(pad <= lo[:, None], -np.inf, np.inf))
    i1, i2 = lo + (cnt - 1) // 2, lo + cnt // 2
    part = np.partition(v, np.unique(np.concatenate([i1, i2])), axis=1)
    rows = np.arange(len(r))
    return 0.5 * (part[rows, i1] + part[rows, i2])


# the quadric basis 1, x, y, x², xy, y² as powers (i, j) of x^i y^j, and the moments its normal matrix needs
_BASIS = ((0, 0), (1, 0), (0, 1), (2, 0), (1, 1), (0, 2))
_MOMENTS = tuple(sorted({(a[0] + b[0], a[1] + b[1]) for a in _BASIS for b in _BASIS}))
_M_IDX = np.array([[_MOMENTS.index((a[0] + b[0], a[1] + b[1])) for b in _BASIS] for a in _BASIS])


def _wls(A, Mon, z, w, rcond, cond_max: float = 1e8):
    """Batched weighted least squares min ||sqrt(w) (A^T c - z)|| (A: n x 6 x K, the basis per sample): the 6 x 6
    normal equations (built from the 15 weighted moments sum w x^i y^j, Mon: n x 15 x K) where they are well conditioned, else the SVD minimum-norm solution with
    lstsq's cutoff (np.linalg.lstsq(..., rcond=None))."""
    M = (Mon @ w[..., None])[:, _M_IDX, 0]
    b = (A @ (w * z)[..., None])[..., 0]
    coef = np.zeros(b.shape)
    with np.errstate(all="ignore"):
        cond = np.linalg.cond(M)
    fine = np.isfinite(cond) & (cond < cond_max)
    if fine.any():
        coef[fine] = np.linalg.solve(M[fine], b[fine][..., None])[..., 0]
    if (~fine).any():
        sw = np.sqrt(w[~fine])
        At = A[~fine].transpose(0, 2, 1)
        coef[~fine] = np.einsum("ijk,ik->ij", np.linalg.pinv(At * sw[..., None], rcond=rcond[~fine]),
                                z[~fine] * sw)
    return coef


def sample_host(mesh: trimesh.Trimesh, spacing: float, seed: int = 0):
    """(points, normals, face indices, KD-tree) of a host sampled about `spacing` apart."""
    n = int(min(4_000_000, max(20_000, mesh.area / spacing ** 2)))
    pts, fid = trimesh.sample.sample_surface(mesh, n, seed=seed)
    pts = np.asarray(pts)
    return pts, np.asarray(mesh.face_normals[fid]), fid, cKDTree(pts)


class SurfaceRegion:
    """Dense samples of a host mesh, a region on it, and a smooth reference surface S over that region.

    region: a boolean face mask (len = n faces) or a predicate f(points (n, 3)) -> bool array.
    smooth: radius of the local quadric fit; it must exceed the features to bridge (seat holes
    0.4–0.7, beads 0.4–0.65, melted stones ≈ D).
    outward: optional f(points) -> rough outward unit vectors (or one vector). Samples facing away
    are left out, so a positional region never takes the inner face of a thin skin (0.6 under the
    top of a hollow tile).
    samples: `sample_host(mesh, …)`, to share one sampling between the regions of a mesh."""

    def __init__(self, mesh: trimesh.Trimesh, region, spacing: float = 0.08, smooth: float = 1.0,
                 seed: int = 0, outward=None, samples=None):
        self.mesh, self.smooth = mesh, float(smooth)
        self.pts, self.nrm, fid, self.all_tree = samples or sample_host(mesh, spacing, seed)
        self.packs, self.shells = {}, {}  # results that repeat when a field is paved again (surface_pave, region_shell)
        if callable(region):
            self.predicate, self.mask = region, None
            self.lab = np.asarray(region(self.pts), bool)
        else:
            self.predicate, self.mask = None, np.asarray(region, bool)
            if len(self.mask) != len(mesh.faces):
                raise ValueError("face mask length differs from the mesh face count")
            self.lab = self.mask[fid]
        self.outward = outward
        if outward is not None:
            o = outward(self.pts) if callable(outward) else np.broadcast_to(np.asarray(outward, float), self.pts.shape)
            self.lab &= np.einsum("ij,ij->i", self.nrm, o) > 0.0
        if self.lab.sum() < 50:
            raise ValueError("region is empty or too small to sample")
        self.rpts, self.rnrm = self.pts[self.lab], self.nrm[self.lab]
        self.tree = cKDTree(self.rpts)
        self.area = mesh.area * self.lab.mean()

    def interior_order(self, margin: float, n_max: int = 400):
        """Region samples ordered from the most interior (distance to the nearest outside sample of
        the same facing) down to `margin`, for picking a packing seed."""
        sub = self.rpts[::max(1, len(self.rpts) // 4000)]
        subn = self.rnrm[::max(1, len(self.rpts) // 4000)]
        out_pts, out_n = self.pts[~self.lab], self.nrm[~self.lab]
        if len(out_pts) == 0:
            depth = -np.linalg.norm(sub - sub.mean(0), axis=1)
        else:
            tree = cKDTree(out_pts)
            d, idx = tree.query(sub, k=16, distance_upper_bound=4 * margin + 2)
            ok = np.isfinite(d)
            idx = np.where(ok, idx, 0)
            agree = np.einsum('ijk,ik->ij', out_n[idx], subn) > 0.3
            d = np.where(ok & agree, d, np.inf)
            depth = d.min(1)
            depth = np.where(np.isfinite(depth), depth, 4 * margin + 2)
        c = self.rpts.mean(0)
        order = np.lexsort((np.linalg.norm(sub - c, axis=1), -np.round(depth, 1)))
        order = [i for i in order if depth[i] >= margin * 0.9][:n_max]
        return sub[order]

    def inside(self, p, n) -> bool:
        """Whether a point of S lies in the region (normal-consistent nearest samples vote)."""
        if self.predicate is not None:
            return bool(self.predicate(np.asarray(p, float)[None])[0])
        d, idx = self.all_tree.query(p, k=12, distance_upper_bound=0.6)
        idx = idx[np.isfinite(d)]
        idx = idx[self.nrm[idx] @ n > 0.3]
        return len(idx) > 0 and self.lab[idx].mean() > 0.5

    def project(self, q, n_hint=None):
        """Foot point and unit normal of S near q, or None off the region. Weighted quadric fit in the
        local frame, iteratively reweighted (Tukey) so pits (seat holes) and bumps (beads) drop out.
        Compiled (engine/surface_fit.py, the same fit to rounding, #361) when numba is there; `_project_py` is
        the reference and decides an ill-conditioned fit."""
        import surface_fit
        r = surface_fit.project_one(self, q, n_hint)
        return self._project_py(q, n_hint) if r is False else r

    def _project_py(self, q, n_hint=None):
        """project, in numpy (the reference)."""
        q = np.asarray(q, float)
        for _ in range(2):
            idx = self.tree.query_ball_point(q, self.smooth)
            if len(idx) < 12:
                return None
            X, N = self.rpts[idx], self.rnrm[idx]
            if n_hint is not None:
                keep = N @ n_hint > 0.35
                X, N = X[keep], N[keep]
                if len(X) < 12:
                    return None
            n0 = N.mean(0)
            if np.linalg.norm(n0) < 1e-6:
                return None
            n0 /= np.linalg.norm(n0)
            e1 = np.cross(n0, [1.0, 0, 0] if abs(n0[0]) < 0.9 else [0, 1.0, 0])
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(n0, e1)
            rel = X - q
            x, y, z = rel @ e1, rel @ e2, rel @ n0
            A = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], 1)
            w = np.exp(-(x * x + y * y) / (0.5 * self.smooth) ** 2)
            coef = None
            for _it in range(4):
                sw = np.sqrt(w)
                coef = np.linalg.lstsq(A * sw[:, None], z * sw, rcond=None)[0]
                r = z - A @ coef
                s = max(0.04, 1.4826 * np.median(np.abs(r - np.median(r))))
                u = np.clip(r / (4.0 * s), -1, 1)
                w = np.exp(-(x * x + y * y) / (0.5 * self.smooth) ** 2) * (1 - u * u) ** 2
            foot = q + coef[0] * n0
            nn = n0 - coef[1] * e1 - coef[2] * e2
            nn /= np.linalg.norm(nn)
            # the quadric's slope is noisy where beads, pits or melted bumps crowd a small ball: keep
            # the mean normal (they average out) unless the fit agrees with it within 20°
            if nn @ n0 < math.cos(math.radians(20)):
                nn = n0
            if np.linalg.norm(foot - q) < 1e-4:
                return foot, nn
            q, n_hint = foot, nn  # second pass centred on the foot point
        return foot, nn

    def project_many(self, Q, hints=None, max_rows: int = 600_000, workers: int | None = None, jit: bool = True):
        """`project` for many points at once (the same fit, batched; #361): → (feet, normals, ok). Each item
        follows project's steps exactly: the weighted least squares is the 6 x 6 normal equations (the SVD
        minimum-norm solution of lstsq where they are ill conditioned) and the Tukey scale the same medians, so the
        result matches project to rounding (engine/test_surface_pave_batch.py). Chunks of about max_rows samples
        run on `workers` threads (numpy releases the GIL). With numba (jit), the compiled parallel fit of
        engine/surface_fit.py does the same in one call."""
        from concurrent.futures import ThreadPoolExecutor
        if jit:
            import surface_fit
            res = surface_fit.project_all(self, Q, hints)
            if res is not None:
                return res
        Q = np.asarray(Q, float).reshape(-1, 3)
        H = None if hints is None else np.asarray(hints, float).reshape(-1, 3)
        n = len(Q)
        P, N, ok = Q.copy(), np.zeros_like(Q), np.zeros(n, bool)
        act, q = np.arange(n), Q.copy()
        h = np.zeros_like(Q) if H is None else H.copy()
        workers = workers or min(4, os.cpu_count() or 1)
        for pas in range(2):
            if len(act) == 0:
                break
            hinted = H is not None or pas == 1  # the second pass is hinted by the first pass's normal
            balls = self.tree.query_ball_point(q[act], self.smooth, workers=workers)
            lens = np.fromiter((len(b) for b in balls), int, len(balls))
            order = np.argsort(lens, kind="stable")  # ascending ball sizes: little padding per chunk
            chunks, lo = [], 0
            while lo < len(order):
                hi = min(len(order), lo + max(1, max_rows // max(int(lens[order[lo]]), 1)))
                hi = min(hi, lo + max(1, max_rows // max(int(lens[order[hi - 1]]), 1)))
                chunks.append(order[lo:hi])
                lo = hi

            def fit(sel, hinted=hinted, last=pas == 1, act=act, balls=balls, lens=lens):
                return sel, self._fit_batch(q[act[sel]], h[act[sel]] if hinted else None,
                                            [balls[s] for s in sel], lens[sel], last)

            with ThreadPoolExecutor(workers) as ex:
                results = list(ex.map(fit, chunks))
            nxt = []
            for sel, (foot, nn, good, done) in results:
                ii = act[sel]
                P[ii[done]], N[ii[done]], ok[ii[done]] = foot[done], nn[done], True
                go = good & ~done  # second pass centred on the foot point, hinted by its normal
                q[ii[go]], h[ii[go]] = foot[go], nn[go]
                nxt.append(ii[go])
            act = np.concatenate(nxt) if nxt else np.zeros(0, int)
        return P, N, ok

    def _fit_batch(self, qq, hh, balls, ls, last: bool):
        """One pass of project's fit for a batch of centres qq (hints hh or None) with their sample balls."""
        K = max(int(ls.max()), 1)
        m = np.arange(K)[None] < ls[:, None]
        idx = np.zeros((len(qq), K), int)
        idx[m] = np.concatenate(balls)
        if getattr(self, "_rpn", None) is None:
            self._rpn = np.hstack([self.rpts, self.rnrm])
        XN = np.take(self._rpn, idx, axis=0)
        X, Nr = XN[..., :3], XN[..., 3:]
        if hh is not None:
            m &= np.einsum("ijk,ik->ij", Nr, hh) > 0.35
        cnt = m.sum(1)
        n0 = (Nr * m[..., None]).sum(1) / np.maximum(cnt, 1)[:, None]
        ln = np.linalg.norm(n0, axis=1)
        good = (ls >= 12) & (cnt >= 12) & (ln >= 1e-6)
        n0 = n0 / np.where(ln > 0, ln, 1)[:, None]
        ref = np.where((np.abs(n0[:, 0]) < 0.9)[:, None], [1.0, 0, 0], [0, 1.0, 0])
        e1 = np.cross(n0, ref)
        e1 /= np.maximum(np.linalg.norm(e1, axis=1), 1e-300)[:, None]
        e2 = np.cross(n0, e1)
        x, y, z = ((X - qq[:, None]) @ np.stack([e1, e2, n0], 2)).transpose(2, 0, 1)
        Mon = np.empty((len(qq), len(_MOMENTS), K))  # x^i y^j per sample, i + j <= 4: (n, 15, K)
        for k, (i, j) in enumerate(_MOMENTS):
            if i + j == 0:
                Mon[:, k] = 1.0
            elif j == 0:
                np.multiply(Mon[:, _MOMENTS.index((i - 1, 0))], x, out=Mon[:, k])
            else:
                np.multiply(Mon[:, _MOMENTS.index((i, j - 1))], y, out=Mon[:, k])
        A = Mon[:, [_MOMENTS.index(p) for p in _BASIS]]  # (n, 6, K): the basis, transposed
        g = np.exp(-(x * x + y * y) / (0.5 * self.smooth) ** 2) * m
        w = g
        rcond = np.finfo(float).eps * np.maximum(cnt, 6)
        c1 = np.maximum(cnt, 1)
        coef = None
        for _it in range(4):
            coef = _wls(A, Mon, z, w, rcond)
            r = z - (coef[:, None, :] @ A)[:, 0, :]
            med = _masked_median(r, m, c1)
            mad = _masked_median(np.abs(r - med[:, None]), m, c1)
            s = np.maximum(0.04, 1.4826 * mad)
            u = np.clip(r / (4.0 * s[:, None]), -1, 1)
            w = g * (1 - u * u) ** 2
        foot = qq + coef[:, :1] * n0
        nn = n0 - coef[:, 1:2] * e1 - coef[:, 2:3] * e2
        nn /= np.maximum(np.linalg.norm(nn, axis=1), 1e-300)[:, None]
        nn = np.where((np.einsum("ij,ij->i", nn, n0) < math.cos(math.radians(20)))[:, None], n0, nn)
        done = good & ((np.linalg.norm(foot - qq, axis=1) < 1e-4) | last)
        return foot, nn, good, done

    def normal_at(self, p, radius: float, hint):
        """Normal at p of a least-squares quadric through the region samples within `radius` whose
        normals agree with the hint: positions, not face normals, so bumps, voxel steps and pits
        average out over a ball wider than they are."""
        idx = self.tree.query_ball_point(p, radius)
        if len(idx) < 12:
            return hint
        X, Nn = self.rpts[idx], self.rnrm[idx]
        X = X[Nn @ hint > 0.0]
        if len(X) < 12:
            return hint
        n = np.linalg.svd(X - X.mean(0), full_matrices=False)[2][2]
        n = n if n @ hint > 0 else -n
        # a one-sided ball (the region border) gives the plane of its centroid: take the slope of a
        # least-squares quadric at p instead
        e1 = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(n, e1)
        rel = X - p
        x, y, z = rel @ e1, rel @ e2, rel @ n
        A = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], 1)
        coef = np.linalg.lstsq(A, z, rcond=None)[0]
        nq = n - coef[1] * e1 - coef[2] * e2
        return nq / np.linalg.norm(nq)

    def metal_intervals(self, origins, dirs, reach: float = 8.0):
        """Metal intervals [t_in, t_out] of the host mesh along each ray, up to `reach`."""
        if not hasattr(self, "_centres"):
            self._centres = cKDTree(self.mesh.triangles_center)
        return metal_intervals(self.mesh, origins, dirs, reach, self._centres)


def metal_intervals(mesh, origins, dirs, reach: float = 8.0, centres=None, chunk: int = 64):
    """Metal intervals [t_in, t_out] of a closed mesh along each ray (entry/exit by face normal), up
    to `reach`. Only the faces in a thin tube around the ray segments take part (one submesh, one
    ray tree), so a large mesh costs neither the memory nor the time of the multi-hit query."""
    origins, dirs = np.asarray(origins, float), np.asarray(dirs, float)
    out = [[] for _ in range(len(origins))]
    if len(origins) == 0:
        return out
    centres = centres if centres is not None else cKDTree(mesh.triangles_center)
    # long faces (the sides of a deep cavity prism, up to 16 mm) always take part; the gathering ball uses the
    # short edges only, else one long edge makes every probe gather the whole mesh (CB16: MemoryError)
    el = mesh.edges_unique_length if len(mesh.faces) else np.zeros(1)
    short = el[el <= 1.0]
    edge = float(np.percentile(short, 99.9)) if len(short) else 0.0
    long_f = np.nonzero(np.asarray(mesh.edges_unique_length)[mesh.faces_unique_edges].max(1) > 1.0)[0] \
        if len(mesh.faces) and len(short) < len(el) else np.zeros(0, int)
    steps = np.arange(0.0, reach + 0.25, 0.25)
    probe = (origins[:, None, :] + steps[None, :, None] * dirs[:, None, :]).reshape(-1, 3)
    near = centres.query_ball_point(probe, 0.25 + edge)
    idx = np.unique(np.concatenate([np.fromiter((j for js in near for j in js), int), long_f]))
    if len(idx) == 0:
        return out
    sub = trimesh.Trimesh(mesh.vertices, mesh.faces[idx], process=False)
    for c0 in range(0, len(origins), chunk):
        o, d = origins[c0:c0 + chunk], dirs[c0:c0 + chunk]
        locs, ray_idx, tri = sub.ray.intersects_location(o, d, multiple_hits=True)
        if len(locs) == 0:
            continue
        t = np.einsum("ij,ij->i", locs - o[ray_idx], d[ray_idx])
        enter = np.einsum("ij,ij->i", sub.face_normals[tri], d[ray_idx]) < 0
        for i in np.unique(ray_idx):
            sel = np.where((ray_idx == i) & (t <= reach))[0]
            order = sel[np.argsort(t[sel])]
            cur = None
            for k in order:
                if enter[k]:
                    cur = t[k] if cur is None else cur
                elif cur is not None:
                    out[c0 + i].append((cur, t[k]))
                    cur = None
    return out
    centres = centres if centres is not None else cKDTree(mesh.triangles_center)
    for c0 in range(0, len(origins), chunk):
        o, d = origins[c0:c0 + chunk], dirs[c0:c0 + chunk]
        near = set()
        for a in o:
            near.update(centres.query_ball_point(a, reach))
        if not near:
            continue
        idx = np.fromiter(near, int)
        sub = trimesh.Trimesh(mesh.vertices, mesh.faces[idx], process=False)
        locs, ray_idx, tri = sub.ray.intersects_location(o, d, multiple_hits=True)
        if len(locs) == 0:
            continue
        t = np.einsum("ij,ij->i", locs - o[ray_idx], d[ray_idx])
        enter = np.einsum("ij,ij->i", sub.face_normals[tri], d[ray_idx]) < 0
        for i in np.unique(ray_idx):
            sel = np.where((ray_idx == i) & (t <= reach))[0]
            order = sel[np.argsort(t[sel])]
            cur = None
            for k in order:
                if enter[k]:
                    cur = t[k] if cur is None else cur
                elif cur is not None:
                    out[c0 + i].append((cur, t[k]))
                    cur = None
    return out


def region_faces(region: SurfaceRegion, outward=None) -> np.ndarray:
    """Face indices of the host inside the region (mask, or predicate on face centres; with
    `outward`, only the faces facing it)."""
    m = region.mesh
    sel = region.mask.copy() if region.mask is not None else np.asarray(region.predicate(m.triangles_center), bool)
    if outward is not None:
        o = outward(m.triangles_center) if callable(outward) else np.broadcast_to(np.asarray(outward, float),
                                                                                  m.triangles_center.shape)
        sel &= np.einsum("ij,ij->i", m.face_normals, o) > 0.0
    return np.where(sel)[0]


def _border_loops(F):
    """Border loops of a triangle patch as vertex index lists, oriented with the faces."""
    Eo = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    key = np.sort(Eo, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    nxt = {}
    for a, b in Eo[cnt[inv.ravel()] == 1]:
        nxt.setdefault(int(a), int(b))
    loops, seen = [], set()
    for s0 in list(nxt):
        if s0 in seen:
            continue
        loop, v = [], s0
        while v not in seen and v in nxt:
            seen.add(v)
            loop.append(v)
            v = nxt[v]
        if len(loop) > 2 and v == s0:
            loops.append(loop)
    return loops


def _fill_small_loops(region, P, Nn, F, max_hole: float):
    """Close the patch's holes with a perimeter under `max_hole` (seat holes, openings of a lattice
    the AI kept, sampling gaps) by a fan from the loop centroid projected onto S, so the region is
    the envelope: one chart, one shell, a frame only on the true border. Outer borders (wound the
    other way) stay open."""
    loops = _border_loops(F)
    if not loops:
        return P, Nn, F
    per = [float(np.linalg.norm(P[l] - np.roll(P[l], -1, 0), axis=1).sum()) for l in loops]
    order = np.argsort(per)[::-1]  # the longest loop overall is a border and stays open
    newP, newN, newF = [P], [Nn], [F]
    n = len(P)
    for k in order[1:]:
        if per[k] >= max_hole:
            continue
        lp = loops[k]
        c = P[lp].mean(0)
        nc = Nn[lp].sum(0)
        nc /= max(np.linalg.norm(nc), 1e-12)
        # with the patch on the left of its border edges, an outer border winds counter-clockwise
        # about the normal and a hole clockwise: only holes are closed (a small separate piece keeps
        # its own border)
        q = P[lp] - c
        if np.cross(q, np.roll(q, -1, 0)).sum(0) @ nc >= 0:
            continue
        pr = region.project(c, nc)
        if pr is not None:
            c, nc = pr
        newP.append(c[None])
        newN.append(nc[None])
        # border edges run a→b with the patch on their left; the fan b→a→centre closes the hole
        newF.append(np.array([[b, a, n] for a, b in zip(lp, np.roll(lp, -1))]))
        n += 1
    return np.concatenate(newP), np.concatenate(newN), np.concatenate(newF)


PATCH_EDGE = 0.11  # mm: a patch denser than this is thinned before its vertices are projected onto S. S is a fit over a
#                    ≥ 0.8 mm ball, so a 0.11 mm triangle sags 0.11² / 8R = 1.5 µm from it at R 1


def _thin_patch(V, F):
    """The patch at about PATCH_EDGE, its border kept; as it is when it is not at least twice as dense."""
    area = trimesh.triangles.area(V[F]).sum()
    target = int(area / (math.sqrt(3) / 4 * PATCH_EDGE ** 2))
    if len(F) < 2 * max(target, 200):
        return V, F
    v, f = fast_simplification.simplify(V.astype(np.float32), F.astype(np.int64), target_count=target,
                                        preserve_border=True)
    return np.asarray(v, float), np.asarray(f, np.int64)


def _shell_patch(region: SurfaceRegion, faces=None, max_hole: float = 20.0):
    """The region's faces projected onto S: (points, normals, local faces), or None, with holes
    under `max_hole` perimeter closed (_fill_small_loops). Cached on the region, since the skin and
    the clearance shell share it."""
    cache = faces is None
    if cache and getattr(region, "_patch", None) is not None:
        return region._patch
    m = region.mesh
    faces = region_faces(region, getattr(region, "outward", None)) if faces is None else faces
    if len(faces) == 0:
        return None
    # project the patch onto S; keep the faces that still lie along S (folded ones would fold the
    # offsets) and drop faces on non-manifold edges
    F = m.faces[faces]
    used, Fl = np.unique(F, return_inverse=True)
    Fl = Fl.reshape(-1, 3)
    V, Fl = _thin_patch(m.vertices[used].astype(float), Fl)
    vn = trimesh.Trimesh(V, Fl, process=False).vertex_normals
    P, Nn, ok = region.project_many(V, vn)  # region.project on every vertex, batched (#361)
    Nn = np.where(ok[:, None], Nn, vn)
    fsn = Nn[Fl].sum(1)
    fsn /= np.linalg.norm(fsn, axis=1, keepdims=True)
    # after projection a melted bump's sides lie flat on S; only triangles that fold over (steep
    # walls of ribs or rims inside the region) point away from S and are dropped
    tn = np.cross(P[Fl[:, 1]] - P[Fl[:, 0]], P[Fl[:, 2]] - P[Fl[:, 0]])
    tl = np.linalg.norm(tn, axis=1)
    along = np.einsum("ij,ij->i", tn, fsn) > 0.5 * np.maximum(tl, 1e-12)
    F = Fl[along & ok[Fl].all(1)]
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    _, inv, cnt = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    bad = (cnt[inv.ravel()] > 2).reshape(3, -1).any(0)
    F = F[~bad]
    if len(F) == 0:
        return None
    keep_v, Fl = np.unique(F, return_inverse=True)
    Fl = Fl.reshape(-1, 3)
    P, Nn, V = P[keep_v], Nn[keep_v], V[keep_v]
    n0 = len(P)
    P, Nn, Fl = _fill_small_loops(region, P, Nn, Fl, max_hole)
    V = np.concatenate([V, P[n0:]])  # a closed hole's centre has no original point: S itself
    out = (P, Nn, Fl, V)
    if cache:
        region._patch = out
    return out


def region_shell(region: SurfaceRegion, z0: float, z1: float, faces=None, normal_iters: int = 3,
                 above_original: bool = False):
    """Solid between the offsets z0 < z1 of S along its normal, over the region's faces: the region
    patch is projected onto S (vertex by vertex), offset both ways and closed by side walls along its
    border. It follows the curved surface, so a skin or a clearance built from it leaves no terraces
    (flat per-stone discs do). Returns a manifold3d.Manifold, or None if the patch is not a clean
    manifold surface (then the caller falls back to per-stone cells).
    above_original: the bottom never goes below the original mesh, so the shell removes only what
    stands above it. Not for clearing melted bumps (their tops are original too).
    Remembered on the region for the whole region (faces None)."""
    if faces is not None:
        return _offset_shell(region, z0, z1, faces, normal_iters, above_original)
    key = (float(z0), float(z1), normal_iters, above_original)
    if key not in region.shells:
        region.shells[key] = _offset_shell(region, z0, z1, None, normal_iters, above_original)
    return region.shells[key]


def _offset_shell(region: SurfaceRegion, z0: float, z1: float, faces, normal_iters: int, above_original: bool):
    patch = _shell_patch(region, faces)
    if patch is None:
        return None
    P, Nn, Fl, V = patch
    # smooth the normals over the patch, so the offsets do not cross
    E = np.concatenate([Fl[:, [0, 1]], Fl[:, [1, 2]], Fl[:, [2, 0]]])
    for _ in range(normal_iters):
        acc = Nn.copy()
        np.add.at(acc, E[:, 0], Nn[E[:, 1]])
        np.add.at(acc, E[:, 1], Nn[E[:, 0]])
        Nn = acc / np.linalg.norm(acc, axis=1, keepdims=True)
    n = len(P)
    zb = np.full(len(P), float(z0))
    if above_original:
        zb = np.maximum(zb, np.einsum("ij,ij->i", V - P, Nn))
    zt = np.maximum(float(z1), zb + 0.05)
    top, bot = P + zt[:, None] * Nn, P + zb[:, None] * Nn
    Eo = np.concatenate([Fl[:, [0, 1]], Fl[:, [1, 2]], Fl[:, [2, 0]]])  # oriented edges
    key = np.sort(Eo, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    border = Eo[cnt[inv.ravel()] == 1]
    a, b = border[:, 0], border[:, 1]
    sides = np.concatenate([np.stack([b, a, a + n], 1), np.stack([b, a + n, b + n], 1)])
    tri = np.concatenate([Fl, Fl[:, ::-1] + n, sides])
    mesh = m3d.Mesh(vert_properties=np.concatenate([top, bot]).astype(np.float32),
                    tri_verts=tri.astype(np.uint32))
    man = m3d.Manifold(mesh)
    if man.status() != m3d.Error.NoError or man.volume() <= 0:
        return None
    # a folded offset (normals crossing over a narrow or sharply curved patch) shows as a volume far
    # from area × thickness: refuse it, the caller falls back to per-stone cells
    area = 0.5 * np.linalg.norm(np.cross(P[Fl[:, 1]] - P[Fl[:, 0]], P[Fl[:, 2]] - P[Fl[:, 0]]), axis=1).sum()
    if not above_original and abs(man.volume() / max(area * (z1 - z0), 1e-9) - 1) > 0.25:
        return None
    return man


# --- Packing --------------------------------------------------------------------------------------

def _rotate(v, axis, ang):
    return v * math.cos(ang) + np.cross(axis, v) * math.sin(ang) + axis * np.dot(axis, v) * (1 - math.cos(ang))


def _tangent(v, n):
    v = v - n * np.dot(v, n)
    nv = np.linalg.norm(v)
    return v / nv if nv > 1e-9 else None


def hex_pack(region: SurfaceRegion, pitch: float, margin: float, seed_point=None, seed_dir=None,
             fill: bool = True, max_stones: int = 5000, tol: float = 0.005, row_offset: float = 0.0):
    """Hex packing on S by an advancing front: each new stone sits at exactly `pitch` (chord) from
    both ends of a front edge, so the packing is the hex lattice on flat S and closes on curved S with
    the few defects the curvature forces. A greedy gap fill follows. Returns positions (n, 3),
    normals (n, 3), lattice directions (n, 3) and the front count. Every pair keeps ≥ pitch − tol;
    every centre is ≥ margin inside the region border. row_offset (× pitch) moves the seed across seed_dir,
    so the lattice's rows shift sideways: on a narrow field (a petal blade) a seed on the centreline sets one
    row where two staggered rows fit (offset √3/4, the rows then straddle it). An offset seed outside the
    margin packs nothing."""
    probes = [(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)]

    def admissible(p, n):
        if not region.inside(p, n):
            return False
        u = _tangent(np.array([1.0, 0.3, 0.1]), n)
        v = np.cross(n, u)
        return all(region.inside(p + margin * (a * u + b * v), n) for a, b in probes)

    if seed_point is None:  # the most interior admissible point, nearest the centroid on ties
        seed = None
        for q in region.interior_order(margin):
            pr = region.project(q)
            if pr is not None and admissible(*pr):
                seed = pr
                break
        if seed is None:
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)), 0
        p0, n0 = seed
    else:
        pr = region.project(seed_point)
        if pr is None:
            raise ValueError("seed point is not on the region")
        p0, n0 = pr
        if not admissible(p0, n0):
            raise ValueError("seed point is closer than the margin to the region border")
    d0 = _tangent(np.asarray(seed_dir, float), n0) if seed_dir is not None else None
    if d0 is None:
        d0 = _tangent(np.linalg.svd(region.rpts - region.rpts.mean(0), full_matrices=False)[2][0], n0)
        if d0 is None:
            d0 = _tangent(np.array([1.0, 0.3, 0.1]), n0)
    if row_offset:
        pr = region.project(p0 + row_offset * pitch * _tangent(np.cross(n0, d0), n0), n0)
        if pr is None or not admissible(*pr):
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)), 0
        p0, n0 = pr
        d0 = _tangent(d0, n0)

    lim = pitch - tol

    P, N, D = [], [], []

    def too_close(p, skip=()):
        if not P:
            return False
        d = np.linalg.norm(np.asarray(P) - p, axis=1)
        if skip:
            d[list(skip)] = np.inf
        return d.min() < lim

    def apex(i, j, side):
        """Point of S at `pitch` from stones i and j, on one side of the edge."""
        m, n = (P[i] + P[j]) / 2, N[i] + N[j]
        n = n / np.linalg.norm(n)
        e = P[j] - P[i]
        half = np.linalg.norm(e) / 2
        if half >= pitch:
            return None
        t = _tangent(np.cross(n, e), n)
        q = m + side * math.sqrt(pitch ** 2 - half ** 2) * t
        for _ in range(5):  # project onto S, then a Newton step on both chords in the tangent plane
            pr = region.project(q, n)
            if pr is None:
                return None
            q, nq = pr
            ui, uj = q - P[i], q - P[j]
            li, lj = np.linalg.norm(ui), np.linalg.norm(uj)
            f = np.array([li - pitch, lj - pitch])
            if np.abs(f).max() < 2e-4:
                break
            a = _tangent(np.array([1.0, 0.3, 0.1]), nq)
            b = np.cross(nq, a)
            J = np.array([[ui @ a / li, ui @ b / li], [uj @ a / lj, uj @ b / lj]])
            if abs(np.linalg.det(J)) < 1e-6:
                return None
            dx = np.linalg.solve(J, -f)
            q, n = q + dx[0] * a + dx[1] * b, nq
        return q, nq

    P.append(p0), N.append(n0), D.append(d0)
    front = []
    for k in range(6):  # second stone: the first admissible hex direction
        dk = _rotate(d0, n0, k * math.pi / 3)
        pr = region.project(p0 + pitch * dk, n0)
        if pr is None:
            continue
        q, nq = pr
        q = p0 + pitch * (q - p0) / np.linalg.norm(q - p0)
        pr = region.project(q, nq)
        if pr is not None and admissible(*pr):
            P.append(pr[0]), N.append(pr[1]), D.append(_tangent(d0, pr[1]))
            front.append((0, 1))
            break
    head = 0
    while head < len(front) and len(P) < max_stones:
        i, j = front[head]
        head += 1
        for side in (1, -1):
            r = apex(i, j, side)
            if r is None:
                continue
            q, nq = r
            if too_close(q) or not admissible(q, nq):
                continue
            k = len(P)
            dq = _tangent(D[i], nq)
            P.append(q), N.append(nq), D.append(dq if dq is not None else _tangent(np.array([1.0, 0.3, 0.1]), nq))
            front += [(i, k), (j, k)]
    n_front = len(P)
    if fill:  # greedy gap fill from region samples, nearest the seed first
        cand = region.rpts[::max(1, len(region.rpts) // 40_000)]
        order = np.argsort(np.linalg.norm(cand - p0, axis=1))
        for i in order:
            if len(P) >= max_stones:
                break
            c = cand[i]
            if np.min(np.linalg.norm(np.asarray(P) - c, axis=1)) < pitch * 0.9:
                continue
            pr = region.project(c, region.rnrm[region.tree.query(c)[1]])
            if pr is None:
                continue
            q, nq = pr
            if too_close(q) or not admissible(q, nq):
                continue
            j = int(np.argmin(np.linalg.norm(np.asarray(P) - q, axis=1)))
            dq = _tangent(D[j], nq)
            P.append(q), N.append(nq), D.append(dq if dq is not None else _tangent(np.array([1.0, 0.3, 0.1]), nq))
    return np.array(P), np.array(N), np.array(D), n_front


def fill_smaller(region: SurfaceRegion, P, N, Dirs, sizes, fill_sizes, gap: float, edge_add: float,
                 tol: float = 0.005, size_at=None):
    """Fill the gaps the curvature leaves with smaller calibrated melee (designers mix sizes: the
    mermaid tail runs 1.0–1.5). A stone of Ø d at q keeps (d + d_j)/2 + gap from every stone j and
    d/2 + edge_add from the border; with a size field (size_at), never larger than the field there.
    Returns the extended P, N, Dirs, sizes."""
    P, N, Dirs, sizes = list(P), list(N), list(Dirs), list(sizes)
    cand = region.rpts[::max(1, len(region.rpts) // 40_000)]
    probes = [(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)]
    for d in sorted(fill_sizes, reverse=True):
        for c in cand:
            A, S = np.asarray(P), np.asarray(sizes)
            dist = np.linalg.norm(A - c, axis=1)
            if np.any(dist < (d + S) / 2 + gap - 0.15):
                continue
            pr = region.project(c, region.rnrm[region.tree.query(c)[1]])
            if pr is None:
                continue
            q, nq = pr
            dist = np.linalg.norm(A - q, axis=1)
            if np.any(dist < (d + S) / 2 + gap - tol) or not region.inside(q, nq):
                continue
            if size_at is not None and d > float(size_at(q[None])[0]) + 1e-9:
                continue
            u = _tangent(np.array([1.0, 0.3, 0.1]), nq)
            v = np.cross(nq, u)
            if not all(region.inside(q + (d / 2 + edge_add) * (a * u + b * v), nq) for a, b in probes):
                continue
            j = int(np.argmin(dist))
            dq = _tangent(Dirs[j], nq)
            P.append(q), N.append(nq), Dirs.append(dq if dq is not None else u), sizes.append(d)
    return np.array(P), np.array(N), np.array(Dirs), np.array(sizes, float)


class _Zone(SurfaceRegion):
    """One size of a graded field: the region where size_at(p) == d, grown by `reach` (the stone's radius plus
    its border add), minus discs around the stones already placed. hex_pack keeps every centre `reach` inside
    what it is given, so a centre lands where the field asks for d, a girdle may run over into the next size's
    band, and every stone placed before keeps (d + d_j)/2 + gap. S and its projection stay the whole region's."""

    def __init__(self, region: SurfaceRegion, size_at, d: float, reach: float, placed, gap: float):
        self.__dict__.update(region.__dict__)
        self.parent, self.size_at, self.d, self.reach = region, size_at, d, reach
        self.placed = np.asarray(placed, float).reshape(-1, 4)  # x, y, z, Ø
        self.gap = gap
        self.lab = region.lab.copy()
        self.lab[self.lab] = self._keep(region.pts[self.lab], region.nrm[self.lab])
        self.zpts, self.znrm = region.pts[self.lab], region.nrm[self.lab]
        self.area = region.mesh.area * self.lab.mean()

    def _keep(self, p, n):
        p, n = np.atleast_2d(p), np.atleast_2d(n)
        ok = np.zeros(len(p), bool)
        a = np.cross(n, [1.0, 0.3, 0.1])
        u = a / np.linalg.norm(a, axis=1, keepdims=True)
        v = np.cross(n, u)
        for t in [None] + list(np.linspace(0, 2 * math.pi, 12, endpoint=False)):
            q = p if t is None else p + self.reach * (math.cos(t) * u + math.sin(t) * v)
            ok |= np.abs(np.asarray(self.size_at(q), float) - self.d) < 5e-4
        if len(self.placed):
            # a probe at `reach` from a new centre must stay off a disc that gives the girdle gap
            r = self.placed[:, 3] / 2 + self.gap + self.d / 2 - self.reach
            dist = np.linalg.norm(p[:, None] - self.placed[None, :, :3], axis=2)
            ok &= (dist >= r[None]).all(1)
        return ok

    def inside(self, p, n) -> bool:
        return self.parent.inside(p, n) and bool(self._keep(np.asarray(p, float), np.asarray(n, float))[0])

    def interior_order(self, margin: float, n_max: int = 400):
        full = (self.rpts, self.rnrm)
        self.rpts, self.rnrm = self.zpts, self.znrm  # the zone's own samples (projection keeps the full set)
        try:
            return SurfaceRegion.interior_order(self, margin, n_max)
        finally:
            self.rpts, self.rnrm = full


def best_hex_pack(region: SurfaceRegion, pitch: float, margin: float, seed_point=None, seed_dir=None,
                  fill: bool = True, row_offsets=(0.0,)):
    """hex_pack at each lattice row offset (× pitch, across seed_dir); the one that sets the most stones (the
    first on ties)."""
    best = None
    for off in row_offsets:
        r = hex_pack(region, pitch, margin, seed_point, seed_dir, fill, row_offset=off)
        if best is None or len(r[0]) > len(best[0]):
            best = r
    return best


def graded_pack(region: SurfaceRegion, size_at, margin_add: float, seed_dir=None, min_samples: int = 50,
                row_offsets=(0.0,)):
    """Graded pavé (designers grade the melee along a blade: larger where it is wide, smaller toward the
    tips). size_at(points) gives the calibrated Ø wanted at each point. Each size is hex-packed at its own
    pitch, largest first, on its _Zone, so the sizes keep the pavé gap between them and each centre sits where
    the field asks for its size. row_offsets: lattice row offsets tried per size (best_hex_pack). Returns P, N,
    Dirs, sizes and the lattice count."""
    want = np.round(np.asarray(size_at(region.rpts), float), 3)
    P, N, Dirs, sizes, n_lat = [], [], [], [], 0
    for d in sorted(set(want.tolist()), reverse=True):
        if (np.abs(want - d) < 5e-4).sum() < min_samples:
            continue
        gap = seats.pave_pitch(d) - d
        placed = [list(p) + [s] for p, s in zip(P, sizes)]
        try:
            zone = _Zone(region, size_at, d, d / 2 + margin_add, placed, gap)
        except ValueError:
            continue
        if zone.lab.sum() < min_samples:
            continue
        p_, n_, dirs_, k = best_hex_pack(zone, seats.pave_pitch(d), d / 2 + margin_add, None, seed_dir, True,
                                         row_offsets)
        P += list(p_)
        N += list(n_)
        Dirs += list(dirs_)
        sizes += [d] * len(p_)
        n_lat += k
    if not P:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0), 0
    return np.array(P), np.array(N), np.array(Dirs), np.array(sizes, float), n_lat


def girdle_clashes(P, N, stone_d, gap: float = SURFACE_RULES["girdle_gap_min"],
                   seat_depth: float = 0.0, pavilion_deg: float = seats.GEM["pavilion_deg"]):
    """Indices to drop so no two girdles (tilted with their normals) come closer than `gap`.
    stone_d: one Ø or one per stone."""
    sizes = np.broadcast_to(np.asarray(stone_d, float), (len(P),))
    ang = np.linspace(0, 2 * math.pi, 24, endpoint=False)
    rings = []
    for p, n, d in zip(P, N, sizes):
        u = _tangent(np.array([1.0, 0.3, 0.1]), n)
        v = np.cross(n, u)
        rim = d / 2 * (np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * v)
        # the girdle's bottom and top edge: on a convex form the bottoms are the nearer, in a hollow the tops
        rings.append(np.vstack([p + (z - seat_depth) * n + rim for z in
                                (seats.girdle_height(d, "seat", pavilion_deg), seats.girdle_top(d, pavilion_deg))]))
    tree = cKDTree(P)
    drop = set()
    for i, j in sorted(tree.query_pairs(sizes.max() + 0.5)):
        if i in drop or j in drop:
            continue
        dmin = np.min(np.linalg.norm(rings[i][:, None] - rings[j][None], axis=2))
        # sampled ring points: allow the chord sagitta of 24 samples
        if dmin < gap - max(sizes[i], sizes[j]) / 2 * (1 - math.cos(math.pi / 24)):
            drop.add(j)
    return sorted(drop)


def smooth_normals(region: SurfaceRegion, P, N, pitch: float, radius: float, outlier_deg: float = 15.0):
    """Seat normals: the quadric normal over `radius` (SurfaceRegion.normal_at); a seat that still
    disagrees with its packing neighbours by more than `outlier_deg` (a lone bump tipped it) takes
    their mean. Plain averaging is not used: on a curved surface it tips the border stones inward."""
    N = np.array([region.normal_at(p, radius, n) for p, n in zip(P, N)])
    if len(P) < 3:
        return N
    nbr = cKDTree(P).query_ball_point(P, pitch * 1.3)
    out = N.copy()
    for i, js in enumerate(nbr):
        js = [j for j in js if j != i]
        if len(js) < 2:
            continue
        m = N[js].sum(0)
        m /= np.linalg.norm(m)
        if N[i] @ m < math.cos(math.radians(outlier_deg)):
            out[i] = m
    return out


# --- Beads ----------------------------------------------------------------------------------------

BEAD_HOLD = 0.064  # mm a bead must reach over a stone's girdle to hold it: past the 0.06 cad.quality.stone_checks asks, so that
                   # no hold hangs on the sampling; at 0.066 a tight dome loses stones, at 0.07 beads sink one
BEAD_REACH = 0.075  # mm a bead laid for one border stone reaches over it, however wide the field's gaps are
HELD_BY = 3        # separate places without which a stone is not set at all (bench.pave.BEADS, the same gate)


HOLD_MARGIN_DEG = 20.0  # the layout closes a stone this much tighter than the rule: the cut metal reads wider; none under 1 mm, where it sinks the stone
BEAD_MOST = 0.18   # mm a bead may reach over another girdle than its own: one set mid-gap is shared by both
BEAD_MOST_SMALL = 0.11  # ... and over a girdle under 1 mm. Designers: median about 0.1; Stuller: 15 % (0.12 at 0.8). See fix-05


def own_place(c, holders, bead_d: float) -> bool:
    """Whether a bead at c holds beside the beads already on a stone: one that touches another holds as one with it
    (bench.pave.held_beads counts separate places), and the third of a straight line leaves the stone to tip."""
    if any(np.linalg.norm(c - h) < bead_d for h in holders):
        return False
    if len(holders) != 2:
        return True
    a, b = holders
    return bool(np.linalg.norm(np.cross(c - a, b - a)) / np.linalg.norm(b - a) >= bead_d / 2)


def bead_sites(P, N, pitch: float, stone_d: float, bead_d: float, region: SurfaceRegion | None = None,
               min_beads: int = 3, sizes=None):
    """Shared bead sites: centroids of packing triangles chosen so each stone gets 3 (up to 4) beads,
    then edge beads for border stones. Returns (sites (m, 3), normals (m, 3), per-stone counts). A bead counts for a
    stone only when it reaches BEAD_HOLD over its girdle, at the girdle's height: on a domed field the beads lean away
    from the stones, and between three stones spread by a curved or uneven field one can miss a stone."""
    sizes = np.full(len(P), stone_d) if sizes is None else np.asarray(sizes, float)
    gap = pitch - stone_d
    girdle_top = np.array([seats.girdle_level("round", d) + seats.girdle_half("round", d) for d in sizes.tolist()])
    tree = cKDTree(P)
    nbr = {i: set() for i in range(len(P))}
    for i, j in tree.query_pairs(pitch * 1.3):
        if np.linalg.norm(P[i] - P[j]) <= ((sizes[i] + sizes[j]) / 2 + gap) * 1.3:
            nbr[i].add(j), nbr[j].add(i)
    tris = sorted({tuple(sorted((i, j, k))) for i in nbr for j in nbr[i] for k in nbr[i] & nbr[j]})
    # most equilateral first, so the hex 'up' pattern wins over the stretched defect triangles
    def stretch(t):
        e = [np.linalg.norm(P[t[0]] - P[t[1]]), np.linalg.norm(P[t[0]] - P[t[2]]), np.linalg.norm(P[t[1]] - P[t[2]])]
        return max(e) / min(e)
    tris.sort(key=stretch)
    count = np.zeros(len(P), int)
    used_edges, sites, normals = set(), [], []
    holders: list[list] = [[] for _ in P]  # per stone, the beads that reach it, each a place of its own

    def far_from_sites(c, dmin):
        return not sites or np.min(np.linalg.norm(np.array(sites) - c, axis=1)) >= dmin

    def held(c, n):
        """The stones a bead at c along n reaches over: its axis is followed up to each stone's girdle."""
        rel, lean = c - P, np.maximum(N @ n, 0.5)
        at = rel + ((girdle_top - np.einsum("ij,ij->i", rel, N)) / lean)[:, None] * n
        aside = np.linalg.norm(at - np.einsum("ij,ij->i", at, N)[:, None] * N, axis=1)
        return (np.linalg.norm(rel, axis=1) < pitch * 1.3) & (aside <= sizes / 2 + bead_d / 2 - BEAD_HOLD)

    def lay(c, n):
        for i in np.flatnonzero(held(c, n)):
            if own_place(c, holders[i], bead_d):
                holders[i].append(c)
                count[i] += 1
        sites.append(c), normals.append(n)

    def recount():
        """holders and count from the beads as they stand now."""
        for i in range(len(P)):
            holders[i], count[i] = [], 0
        for c, n in zip(sites, normals):
            for i in np.flatnonzero(held(c, n)):
                if own_place(c, holders[i], bead_d):
                    holders[i].append(c)
                    count[i] += 1

    def add(t, c):
        n = N[list(t)].sum(0)
        n /= np.linalg.norm(n)
        lay(c, n)
        used_edges.update({(t[0], t[1]), (t[0], t[2]), (t[1], t[2])})

    def centre(t):
        # the point equidistant from the three girdles (the triangle centroid for equal stones)
        w = 1.0 / sizes[list(t)]
        return (P[list(t)] * w[:, None]).sum(0) / w.sum()

    # pass 1: the 'up' triangles of a hex lattice (no shared edge with a chosen triangle)
    for t in tris:
        edges = {(t[0], t[1]), (t[0], t[2]), (t[1], t[2])}
        if edges & used_edges or any(count[a] >= 3 for a in t):
            continue
        c = centre(t)
        if far_from_sites(c, bead_d + 0.1):
            add(t, c)
    # pass 2: stones still short of 3 take any triangle, up to 4 beads per stone
    for t in tris:
        if all(count[a] >= min_beads for a in t) or any(count[a] >= 4 for a in t):
            continue
        c = centre(t)
        if far_from_sites(c, bead_d + 0.1):
            add(t, c)
    # pass 3: stones still short (border, defects): beads in the free directions around the stone,
    # as far from the girdle as a triangle-centroid bead but never out of reach; they may touch a neighbour's bead
    # pass 4: a stone still under HELD_BY beads takes them closer still
    for need, apart in ((min_beads, 0.8 * bead_d), (HELD_BY, 0.6 * bead_d)):
        for i in np.where(count < need)[0]:
            n = N[i]
            u = _tangent(np.array([1.0, 0.3, 0.1]), n)
            v = np.cross(n, u)
            r = min((sizes[i] + gap) / math.sqrt(3), (sizes[i] + bead_d) / 2 - BEAD_REACH)
            for a in np.linspace(0, 2 * math.pi, 36, endpoint=False):
                if count[i] >= need:
                    break
                c = P[i] + r * (math.cos(a) * u + math.sin(a) * v)
                d_st = np.linalg.norm(P - c, axis=1) - (sizes + gap) / math.sqrt(3)
                d_st[i] = np.inf
                if d_st.min() < -0.03 or not far_from_sites(c, apart) or not own_place(c, holders[i], bead_d):
                    continue
                if region is not None and not region.inside(c, n):
                    continue
                lay(c, n)
    # pass 5: a stone held from one side only (cad.quality.STONE's hold_gap_deg) takes a bead on its open side; one
    # that has no place for it counts as unheld, and the caller leaves it out and says how many
    loose = set()
    for i in range(len(P)):
        n = N[i]
        u = _tangent(np.array([1.0, 0.3, 0.1]), n)
        v = np.cross(n, u)
        r = (sizes[i] + bead_d) / 2 - BEAD_REACH
        while count[i] >= HELD_BY - 1:  # a stone on two places gets its third here too
            turns = np.sort([math.atan2((c - P[i]) @ v, (c - P[i]) @ u) for c, m in zip(sites, normals)
                             if held(c, m)[i]])
            gaps = np.diff(np.r_[turns, turns[0] + 2 * math.pi])
            k = int(np.argmax(gaps))
            if count[i] >= HELD_BY and math.degrees(gaps[k]) <= STONE["hold_gap_deg"] - (HOLD_MARGIN_DEG if sizes[i] >= 1.0 else 0.0):
                break
            middle = turns[k] + gaps[k] / 2
            for off in sorted(np.radians(np.arange(-60, 61, 10)), key=abs):
                c = P[i] + r * (math.cos(middle + off) * u + math.sin(middle + off) * v)
                into = sizes / 2 + bead_d / 2 - np.linalg.norm(P - c, axis=1)  # over each girdle, seen from above
                into[i] = 0.0
                if (into - np.where(sizes < 1.0, BEAD_MOST_SMALL, BEAD_MOST)).max() > 0 or not held(c, n)[i] or not (region is None or region.inside(c, n)):
                    continue
                # a neighbour's bead just short of this stone is moved in, if it still holds what it held
                near = [j for j, q in enumerate(sites) if np.linalg.norm(q - c) < bead_d / 2]
                if any((held(sites[j], normals[j]) & ~held(c, n)).any() for j in near):
                    continue
                stay = [h for h in holders[i] if np.linalg.norm(h - c) >= bead_d / 2]
                if count[i] < HELD_BY and not own_place(c, stay, bead_d):  # it must be the third, not one more of two
                    continue
                for j in reversed(near):
                    del sites[j], normals[j]
                sites.append(c), normals.append(n)
                recount()
                break
            else:
                loose.add(i)
                break
    count[list(loose)] = 0
    return np.array(sites), np.array(normals), count


# --- The setting ----------------------------------------------------------------------------------

def _prism(radius, z0, z1, frame, seg=24):
    cyl = m3d.Manifold.cylinder(z1 - z0, radius, radius, seg).translate([0, 0, z0])
    return seats.place(cyl, frame)


def surface_pave(region: SurfaceRegion, stone_d: float, skin: float = SURFACE_RULES["skin"],
                 seat_depth: float | None = None, pitch: float | None = None,
                 hole_ratio: float = RULES["hole_ratio"], bead_d: float | None = None,
                 bead_height: float | None = None, back: str = "open",
                 margin: float | None = None, seed_point=None, seed_dir=None,
                 back_max: float = SURFACE_RULES["back_max"], clearance: float = SURFACE_RULES["clearance"],
                 cone_half_angle_deg: float = RULES["cone_half_angle_deg"],
                 stone_type: str = "diamond", pavilion_deg: float = seats.GEM["pavilion_deg"],
                 crown_deg: float = seats.GEM["crown_deg"], fill: bool = True,
                 fill_sizes=None, conform: bool = True, back_exit_ok=None,
                 back_max_hidden: float = 16.0, closed_near=None, closed_r: float = 2.5,
                 exclude_near=None, size_at=None, row_offsets=(0.0,),
                 max_stones: int | None = None, nearest=None, outlier_deg: float = 15.0, karat: int = 18) -> Setting:
    """Pavé over the region's reference surface S. Returns a seats.Setting (apply with
    seats.apply_settings); meta['report'] has the counts and measured rule numbers.

    seat_depth: seat plane below S. None → 0.33 × D, for an AI surface whose bumps are the stone
    tops; pass 0 when S is already the metal (a designer surface or a cleaned skin).
    clearance: height above S that is cleared over the whole region (melted bumps, old beads).
    back: 'open' cuts the solid behind the skin away to the back of the piece where the back is
    within back_max (no sealed hollow, the holes go through); 'keep' only guarantees the skin.
    fill_sizes: smaller calibrated sizes for the curvature gaps. None → the calibrated melee
    from 0.8 × D up to D (seats.MELEE_MM); () → one size only.
    conform: skin and clearance as shells that follow S over the whole region (region_shell);
    False, or a patch that is not a clean manifold, uses per-stone cells (flat discs).
    back_exit_ok: optional f(points (n, 3)) -> bool array: where the open back may exit the piece although
    the back is deeper than back_max (up to back_max_hidden): a solid sculpted figure hollowed from a hidden
    side (a ring's finger side, a pendant's back), never through the visible far side of the figure.
    closed_near: points (n, 3) where the back stays closed (no cavity) for stones within closed_r (one radius
    or one per point): a casting defect found there on an earlier build (a thin web left between two
    cavities), or a seat whose plate measured under 0.40.
    exclude_near: seat points (n, 3) where no stone is placed (within 0.3): the AI form has no plate there.
    size_at: optional size field f(points) -> calibrated Ø per point (graded pavé, graded_pack); stone_d
    is then its largest size, and margin is read as the girdle-to-border add (margin − stone_d/2).
    row_offsets: lattice row offsets (× pitch, across seed_dir) tried, the most stones kept (best_hex_pack);
    (0, √3/4) puts two staggered rows on a narrow blade where a centred seed sets one.
    max_stones: keep at most this many stones, the ones nearest `nearest` (a point, or a k x 3 point set: the
    nearest of them; default: the packing seed), so a covering field stops at its stone count where it should (the head first, not wherever the gap fill reached).
    outlier_deg: smooth_normals' own: 180 on clean skin, where a border stone on a tight curve rightly leans away from
    its neighbours, who all stand on one side of it."""
    lo, hi = SURFACE_RULES["skin_range"]
    if not lo - 1e-9 <= skin <= hi + 1e-9:
        raise ValueError(f"skin {skin} outside the designer range {lo}–{hi}")
    rlo, rhi = RULES["hole_ratio_range"]
    if not rlo - 1e-9 <= hole_ratio <= rhi + 1e-9:
        raise ValueError(f"hole ratio {hole_ratio} outside the measured {rlo}–{rhi}")
    if back not in ("open", "keep"):
        raise ValueError("back must be 'open' or 'keep'")
    D = float(stone_d)
    p = pitch or seats.pave_pitch(D)
    bead_height = seats.pave_bead_height(D) if bead_height is None else float(bead_height)  # curved skin, not a plate
    if p < D + 0.05 - 1e-9:
        raise ValueError(f"pitch {p} below stone + 0.05 (girdles would touch)")
    sd = SURFACE_RULES["seat_depth_ratio_ai"] * D if seat_depth is None else float(seat_depth)
    blo, bhi = SURFACE_RULES["bead_d_range"]
    bd = seats.pave_bead(D, karat, bead_d, usual=min(bhi, max(blo, SURFACE_RULES["bead_ratio"] * D)))
    mg = D / 2 + SURFACE_RULES["edge_margin_add"] if margin is None else float(margin)

    asked_fill = fill_sizes
    while True:
        fill_sizes = asked_fill
        # paving a field again with another back or closed spot starts from the same lattice: remembered on the region
        key = (D, p, mg, bool(fill), None if fill_sizes is None else tuple(fill_sizes), tuple(row_offsets))
        known = region.packs.get(key) if size_at is None and seed_point is None and seed_dir is None else None
        if known is not None:
            P, N, Dirs, sizes, n_lattice, n_main = known
        elif size_at is None:
            P, N, Dirs, n_lattice = best_hex_pack(region, p, mg, seed_point, seed_dir, fill, row_offsets)
            sizes = np.full(len(P), D)
        else:
            P, N, Dirs, sizes, n_lattice = graded_pack(region, size_at, mg - D / 2, seed_dir, row_offsets=row_offsets)
        if len(P) == 0:  # the region is narrower than one stone and its border
            return Setting(kind="surface_pave", stone_d=D,
                           meta={"seat_frames": [], "sizes": [], "bead_frames": [], "pitch": p, "skin": skin,
                                 "report": {"stones": 0, "stone_d": D, "beads": 0, "sizes": {}, "left_out_at": [],
                                            "beads_per_stone": {}, "pitch_nn_p10_p50_p90": [None] * 3,
                                            "bead_d": round(bd, 3), "hole_d": round(hole_ratio * D, 3),
                                            "hole_ratio": hole_ratio, "skin": skin,
                                            "region_area_mm2": round(float(region.area), 2)}})
        if known is None:
            n_main = len(P)
            if fill_sizes is None:
                lo_d = D if size_at is None else float(sizes.min())
                fill_sizes = [s for s in seats.MELEE_MM if 0.8 * lo_d - 1e-9 <= s < D - 1e-9]
            if fill and len(fill_sizes):
                P, N, Dirs, sizes = fill_smaller(region, P, N, Dirs, sizes, fill_sizes, p - D,
                                                 mg - D / 2, size_at=size_at)
            if size_at is None and seed_point is None and seed_dir is None:
                region.packs[key] = (P, N, Dirs, sizes, n_lattice, n_main)
        if max_stones is not None and len(P) > max_stones:
            ref = P[0] if nearest is None else np.asarray(nearest, float)
            dist = cKDTree(ref).query(P)[0] if ref.ndim == 2 else np.linalg.norm(P - ref, axis=1)
            near = np.sort(np.argsort(dist, kind="stable")[:max(0, int(max_stones))])
            n_lattice, n_main = int(np.sum(near < n_lattice)), int(np.sum(near < n_main))
            P, N, Dirs, sizes = P[near], N[near], Dirs[near], sizes[near]
        # probed with the lay's own normals; the stones left out are decided below, on the smoothed ones
        drop = girdle_clashes(P, N, sizes, seat_depth=sd, pavilion_deg=pavilion_deg)
        if (len(drop) <= SURFACE_RULES["clash_share"] * len(P) or size_at is not None
                or p + SURFACE_RULES["pitch_step"] > D + SURFACE_RULES["pitch_gap_max"] + 1e-9):
            break
        p = round(p + SURFACE_RULES["pitch_step"], 3)
    n_total = len(P)
    N = smooth_normals(region, P, N, p, max(region.smooth, 1.5 * D), outlier_deg)
    Dirs = np.array([_tangent(d, n) if _tangent(d, n) is not None else _tangent(np.array([1.0, 0.3, 0.1]), n)
                     for d, n in zip(Dirs, N)])
    # at the girdles' real height: the seats go sd under S, where on a convex form (a snout, R ≈ 2) the
    # girdles are closer together than on S itself
    drop = girdle_clashes(P, N, sizes, seat_depth=sd, pavilion_deg=pavilion_deg)
    keep = np.setdiff1d(np.arange(len(P)), drop)
    if exclude_near is not None and len(exclude_near):  # seats a finished build found without a plate
        ex = np.asarray(exclude_near, float).reshape(-1, 3)
        far = np.linalg.norm((P[keep] - sd * N[keep])[:, None] - ex[None], axis=2).min(1) > 0.3
        keep = keep[far]
    P, N, Dirs, sizes = P[keep], N[keep], Dirs[keep], sizes[keep]
    # no stone without beads: one that no pass can hold is left out, and its neighbours' beads are laid again
    unheld = []  # where a stone was left out, and its size
    # the sign-off's own gap, on the gem bodies as they will stand (bench.stone_gap): of a close pair the larger takes
    # the next melee size down; only a stone already at the smallest is left out
    import export
    from bench import stone_gap
    sizes = np.array(np.broadcast_to(sizes, len(P)), float)
    gone: set[int] = set()
    for _round in range(12):
        alive = [i for i in range(len(P)) if i not in gone]
        gems = [export.Stone("round", (float(sizes[i]),),
                             tuple(P[i] + N[i] * (seats.girdle_level("round", sizes[i], pavilion_deg) - sd)),
                             tuple(N[i])) for i in alive]
        pairs = stone_gap.close_pairs(gems, stone_gap.FLOOR_MM)
        if not pairs:
            break
        done: set[int] = set()
        for c in pairs:
            i, j = alive[c.i], alive[c.j]
            if i in done or j in done:
                continue
            k = i if sizes[i] >= sizes[j] else j
            smaller = [m for m in seats.MELEE_MM if m < sizes[k] - 1e-9]
            if smaller:
                sizes[k] = smaller[-1]
            else:
                gone.add(k)
            done.add(k)
    if gone:
        unheld += [{"at": np.round(P[i], 2).tolist(), "size_mm": float(sizes[i])} for i in sorted(gone)]
        keep = np.setdiff1d(np.arange(len(P)), sorted(gone))
        P, N, Dirs, sizes = P[keep], N[keep], Dirs[keep], sizes[keep]
    while True:
        seats_pts = P - sd * N
        sites, snorm, per_stone = bead_sites(seats_pts, N, p, D, bd, None, sizes=sizes)
        ok = per_stone >= HELD_BY
        if ok.all():
            break
        unheld += [{"at": np.round(x, 2).tolist(), "size_mm": float(d)}
                   for x, d in zip(P[~ok], np.broadcast_to(sizes, len(P))[~ok])]
        P, N, Dirs, sizes = P[ok], N[ok], Dirs[ok], sizes[ok]
    frames = [seats.frame_at(s, n, d) for s, n, d in zip(seats_pts, N, Dirs)]

    # skin and back from the host along each normal: the metal interval holding the skin middle
    lift = 1.0 + sd
    ivs = region.metal_intervals(P + lift * N, -N,
                                 reach=max(8.0, back_max_hidden + lift + 1.0) if back_exit_ok is not None else 8.0)
    back_depth = []  # depth of the back face below the seat plane (inf: no back within reach)
    for iv in ivs:
        mid = lift + sd + skin / 2
        hit = [b for a, b in iv if a <= mid + 0.05 and b >= mid - skin / 2]
        back_depth.append(hit[0] - lift - sd if hit else np.inf)
    back_depth = np.array(back_depth)
    deep_ok = np.zeros(len(back_depth), bool)
    if back == "open" and back_exit_ok is not None:
        far = (back_depth > back_max) & (back_depth <= back_max_hidden)
        if far.any():
            exits = seats_pts[far] - N[far] * back_depth[far][:, None]
            deep_ok[np.nonzero(far)[0]] = np.asarray(back_exit_ok(exits), bool)

    bases, cutters, holes_depth, n_open, n_blind = [], [], [], 0, 0
    # skin and clearance follow S when both shells are sound; otherwise both are per-stone cells (a
    # conforming clearance over flat skin discs splits thin hollow tiles, as on pavedome)
    skin_shell = region_shell(region, -sd - skin, -sd) if conform else None
    clear_shell = region_shell(region, -sd, clearance) if skin_shell is not None else None
    shells = skin_shell is not None and clear_shell is not None
    if shells:
        bases.append(skin_shell)
        cutters.append(clear_shell)
    # local radius of S at each stone from its neighbours' normals: the flat cavity top must sag by the
    # cap height of its disc (rc² / 2R), not only the rule's 0.05 for R ≥ 3 (a 2 mm snout needs ≈ 0.1)
    R_loc = np.full(len(P), np.inf)
    if len(P) > 2:
        dn, jn = cKDTree(P).query(P, k=min(4, len(P)))
        for i in range(len(P)):
            # the tightest convex direction (a saddle is convex one way): normals diverging along P_j − P_i
            r_i = [dn[i, a] / max(math.acos(max(-1.0, min(1.0, float(N[i] @ N[jn[i, a]])))), 1e-6)
                   for a in range(1, dn.shape[1])
                   if (N[jn[i, a]] - N[i]) @ (P[jn[i, a]] - P[i]) > 0]
            R_loc[i] = float(min(r_i)) if r_i else np.inf
    closed = np.zeros(len(frames), bool)
    if closed_near is not None and len(closed_near):
        cn = np.asarray(closed_near, float).reshape(-1, 3)
        cr = np.broadcast_to(np.asarray(closed_r, float), (len(cn),))
        closed = (np.linalg.norm(seats_pts[:, None, :] - cn[None], axis=2) <= cr[None]).any(1)
    # which stones get a cavity, decided for all first: a cavity disc (0.7 pitch) reaches under its
    # neighbours, so next to a stone whose back stays closed (a thin tile, a kept-closed spot) or whose seat
    # plane sits more than 0.2 off its own, it shrinks to half a pitch and never eats that stone's skin
    cav = np.array([back == "open" and not shut and skin + 0.05 < bdp and (bdp <= back_max or ok_deep)
                    for bdp, ok_deep, shut in zip(back_depth, deep_ok, closed)], bool)
    # 0.6 pitch: covers the triangle centroid (0.577 p, no needle of metal left under a bead) without reaching
    # under the neighbouring seats, whose plate a 0.7 p disc thinned on curved forms (CB01)
    cav_r = np.array([SURFACE_RULES["cavity_ratio"] * (d + p - D) for d in sizes])
    if len(frames) > 1:
        tree_s = cKDTree(seats_pts)
        for i, nb in enumerate(tree_s.query_ball_point(seats_pts, 1.3 * p)):
            for j in nb:
                if j != i and cav[i] and (not cav[j] or abs((seats_pts[j] - seats_pts[i]) @ N[i]) > 0.2):
                    cav_r[i] = min(cav_r[i], 0.5 * p)
    # cavity walls: every point of a cavity's side stays ≥ cavity_wall from any other face of the piece (the
    # sides of a cuff, a tile's edge, a neighbouring part), else the cavity shrinks (0.8, 0.6) or the back
    # stays closed; thin walls left there were the 0.08 mm webs castability failed (CB21, CB16)
    wall = SURFACE_RULES["cavity_wall"]
    cav_frames = list(frames)
    for i in np.nonzero(cav)[0]:
        f, bdp = frames[i], back_depth[i]
        top, bot = skin + 0.15, (min(bdp, back_max_hidden) - 0.3 if np.isfinite(bdp) else skin + 1.0)
        if bot <= top:
            continue
        ang = np.linspace(0, 2 * math.pi, 12, endpoint=False)
        zs = np.linspace(top, bot, max(2, int((bot - top) / 0.4) + 1))
        ok_r = 0.0
        for frac in (1.0, 0.8, 0.6):
            r = frac * cav_r[i]
            if _cavity_thin(region, f, r, zs, ang, wall) is None:
                ok_r = r
                break
        if not ok_r:
            # off-centre: a seat by a side wall (the edge of a cuff's arm) keeps an open back with its cavity
            # moved away from that wall, as long as the cavity still holds the seat's through-hole (CB21's
            # arm: 26 of 81 seats were blind over 1.7–2.4 mm of metal, skin median 1.55, #67)
            for frac in (1.0, 0.8, 0.6):
                r = frac * cav_r[i]
                room = min(0.35 * p, r - hole_ratio * sizes[i] / 2 - 0.1)
                g = _cavity_off_wall(region, f, r, zs, ang, wall, room) if room > 0.05 else None
                if g is not None:
                    ok_r, cav_frames[i] = r, g
                    break
        if ok_r:
            cav_r[i] = ok_r
        else:
            cav[i] = False
    pockets = []  # (frame, radius, top, bottom) of each open back, depths below the seat plane
    for f, fc, bdp, d, R_i, open_i, rcav in zip(frames, cav_frames, back_depth, sizes, R_loc, cav, cav_r):
        rc = SURFACE_RULES["cell_ratio"] * (d + p - D)
        if not shells:
            bases.append(_prism(rc, -skin, 0.0, f))
            cutters.append(_prism(rc, 0.0, clearance + sd, f))
        if open_i:
            # flat cavity top under a curved skin: start it a little deeper so the skin between the
            # stones never drops below the rule (sag of a 0.7 p disc on R ≥ 3)
            sag = max(SURFACE_RULES["cavity_sag"], rcav * rcav / (2 * R_i) + 0.02 if np.isfinite(R_i) else 0.0)
            cutters.append(_prism(rcav, -bdp - 0.3, -skin - sag, fc))
            pockets.append((fc, float(rcav), float(skin + sag), float(bdp + 0.3)))
            n_open += 1
            depth = skin + sag + 0.05  # the hole reaches the (sagged) cavity top: no membrane left
        elif bdp <= skin + 0.05:
            n_open += 1
            depth = skin + 0.05
        else:
            depth = min(bdp + 0.1, 1.25 + skin) if np.isfinite(bdp) else skin + 0.05
            n_blind += int(depth < bdp)
        depth = math.ceil(depth * 20) / 20  # quantised so the cutter cache is shared
        holes_depth.append(depth)
        # melee tessellation (#101): at the default every copy is a ~126-gon and a 150-stone field
        # passes 4 M triangles
        cutters.append(seats.place(seats._cached("seat_cutter", float(d), depth, hole_ratio, 1.0,
                                                 cone_half_angle_deg, tess=seats.MELEE_TESS), f))

    cutters += _joined_pockets(pockets, region)
    # melee tessellation as seats.pave_field (#85): at the default 0.05 rad a bead is ~17 k faces and a paved
    # Tripo head reached 3–11 M faces (#68)
    bead = seats._cached("bead", bd, bead_height, RULES["bead_embed"], tess=seats.bead_tess(bd))
    bead_frames = [seats.frame_at(s, n) for s, n in zip(sites, snorm)]
    retainers = [m3d.Manifold.batch_boolean([seats.place(bead, f) for f in bead_frames], m3d.OpType.Add)] \
        if bead_frames else []

    pitch = [None] * 3  # one stone alone has none
    if len(P) > 1:
        pitch = np.round(np.percentile(cKDTree(P).query(P, 2)[0][:, 1], [10, 50, 90]), 3).tolist()
    report = {
        "stones": int(len(P)), "stone_d": D, "pitch_rule": round(p, 3),
        "pitch_nn_p10_p50_p90": pitch,
        "front_stones": int(n_lattice), "gap_fill_stones": int(n_main - n_lattice),
        "smaller_fill_stones": int(n_total - n_main),
        "sizes": {f"{k:g}": int(v) for k, v in zip(*np.unique(sizes, return_counts=True))},
        "girdle_clash_dropped": len(drop),
        "beads": int(len(sites)), "bead_d": round(bd, 3), "bead_height": bead_height,
        "left_out_unheld": len(unheld), "left_out_at": unheld,
        "beads_per_stone": {str(k): int(v) for k, v in zip(*np.unique(per_stone, return_counts=True))},
        "hole_d": round(hole_ratio * D, 3), "hole_ratio": hole_ratio,
        "skin": skin, "seat_depth": round(sd, 3), "conforming_shells": shells, "open_back_or_through": n_open, "blind_holes": n_blind,
        "region_area_mm2": round(float(region.area), 2),
        "density_stones_per_mm2": round(len(P) / max(region.area, 1e-9), 3),
    }
    return Setting(kind="surface_pave", stone_d=D, bases=bases, cutters=cutters, retainers=retainers,
                   stones=[StoneSlot(float(d), f, "seat", stone_type, pavilion_deg, crown_deg)
                           for d, f in zip(sizes, frames)],
                   meta={"seat_frames": frames, "sizes": sizes.tolist(), "bead_frames": bead_frames, "bead_d": bd,
                         "bead_height": bead_height, "pitch": p, "skin": skin, "hole_d": hole_ratio * D,
                         "hole_depths": holes_depth, "back_depth": back_depth.tolist(), "closed": closed.tolist(),
                         "cone_half_angle_deg": cone_half_angle_deg, "beads_per_stone": per_stone.tolist(),
                         "stone_type": stone_type, "pavilion_deg": pavilion_deg, "crown_deg": crown_deg,
                         "pockets": pockets,
                         "report": report})


def _joined_pockets(pockets, region=None, angles: int = 16) -> list:
    """Cutters that take out what would stand thinner than the casting floor between two open backs: the hull of the
    two, for every pair whose sides come within `web_min` somewhere in the metal. pockets: (frame, radius, top, bottom),
    depths below the seat plane. A hull reaches no higher than the two tops, so the skin stays; a pair is left alone
    when one top stands over the other (the hull would climb into the lower one's skin), or when the hull's side would
    come within cavity_wall of another face of the piece."""
    if len(pockets) < 2:
        return []
    axes = [f[:3, 3] - np.linspace(top, max(top, bot - 0.3), 12)[:, None] * f[:3, 2] for f, r, top, bot in pockets]
    tops = np.array([f[:3, 3] - top * f[:3, 2] for f, r, top, bot in pockets])
    web, rmax = SURFACE_RULES["web_min"], max(p[1] for p in pockets)
    out = []
    for i, j in sorted(cKDTree([a[0] for a in axes]).query_pairs(2 * rmax + web + 0.5)):
        (fi, ri, ti, bi), (fj, rj, tj, bj) = pockets[i], pockets[j]
        if cKDTree(axes[i]).query(axes[j])[0].min() - ri - rj >= web:
            continue
        d = tops[j] - tops[i]
        if d @ fi[:3, 2] > 0.15 or -d @ fj[:3, 2] > 0.15:
            continue
        hull = m3d.Manifold.batch_hull([_prism(ri, -bi, -ti, fi), _prism(rj, -bj, -tj, fj)])
        if region is not None and _join_thin(region, axes[i], axes[j], fi, min(ri, rj), angles):
            continue
        out.append(hull)
    return out


def _join_thin(region, a, b, f, r, angles: int) -> bool:
    """Whether the side of the join between two pocket axes comes within cavity_wall of a side wall of the piece."""
    mid = (a + b) / 2
    ang = np.linspace(0, 2 * math.pi, angles, endpoint=False)
    ring = r * (np.cos(ang)[:, None] * f[:3, 0] + np.sin(ang)[:, None] * f[:3, 1])
    pts = (mid[:, None] + ring[None]).reshape(-1, 3)
    dist, idx = region.all_tree.query(pts)
    return bool(((dist < SURFACE_RULES["cavity_wall"]) & (np.abs(region.nrm[idx] @ f[:3, 2]) <= 0.7)).any())


def _cavity_thin(region, f, r, zs, ang, wall):
    """The side points of a cavity disc (radius r at frame f, depths zs) that come within `wall` of another
    face of the piece, with their nearest samples: (points, sample indices, distances), or None when every
    side point keeps the wall. Only side walls count: not the skin above (normal along the seat) nor the
    back the cavity opens into (normal against it)."""
    pts = np.array([f[:3, 3] + r * (math.cos(a) * f[:3, 0] + math.sin(a) * f[:3, 1]) - z * f[:3, 2]
                    for a in ang for z in zs])
    dist, idx = region.all_tree.query(pts)
    bad = ~((dist >= wall) | (np.abs(region.nrm[idx] @ f[:3, 2]) > 0.7))
    return (pts[bad], idx[bad], dist[bad]) if bad.any() else None


def _cavity_off_wall(region, f, r, zs, ang, wall, room: float, steps: int = 3):
    """A copy of frame f moved in its seat plane, at most `room`, away from the side walls its cavity comes
    too close to, so the cavity keeps `wall` everywhere; None when no such move fits (walls on both sides)."""
    x, y = f[:3, 0], f[:3, 1]
    g, moved = f.copy(), np.zeros(3)
    for _ in range(steps):
        thin = _cavity_thin(region, g, r, zs, ang, wall)
        if thin is None:
            return g
        pts, idx, dist = thin
        away = pts - region.pts[idx]
        away = np.outer(away @ x, x) + np.outer(away @ y, y)
        n = np.linalg.norm(away, axis=1)
        if not (n > 1e-9).any():
            return None
        u = (away[n > 1e-9] / n[n > 1e-9, None]).sum(0)
        if np.linalg.norm(u) < 1e-6:
            return None
        u /= np.linalg.norm(u)
        moved = moved + (float((wall - dist).max()) + 0.02) * u
        if np.linalg.norm(moved) > room:
            return None
        g = f.copy()
        g[:3, 3] = f[:3, 3] + moved
    return g if _cavity_thin(region, g, r, zs, ang, wall) is None else None


def skin_under(metal: trimesh.Trimesh, setting: Setting, offset: float | None = None) -> np.ndarray:
    """Measured metal thickness under the seat plane, between the stones (at each seat frame shifted
    `offset` sideways, default half the pitch along the lattice direction, so the hole is missed)."""
    off = setting.meta["pitch"] / 2 if offset is None else offset
    o, d = [], []
    for f in setting.meta["seat_frames"]:
        x, z = f[:3, 0], f[:3, 2]
        o.append(f[:3, 3] + off * x + 0.05 * z)  # just above the plate top between stones
        d.append(-z)
    out = np.full(len(o), np.nan)
    for i, iv in enumerate(metal_intervals(metal, np.array(o), np.array(d), reach=4.0)):
        if iv and iv[0][0] < 0.3:  # the first metal met is the plate itself
            out[i] = iv[0][1] - iv[0][0]
    return out


def apply(metal, settings: list[Setting], min_chip_mm3: float = 0.5):
    """seats.apply_settings, then drop the floating chips the region cells leave when they cut through
    old metal at the region border (melted bumps of an AI mesh, a designer's old beads): disconnected
    bodies under `min_chip_mm3` go; the main body and real separate parts stay. Returns (metal, n_dropped)."""
    is_tm = isinstance(metal, trimesh.Trimesh)
    man = seats.apply_settings(seats.trimesh_to_manifold(metal) if is_tm else metal, settings)
    parts = man.decompose()
    keep = [p for p in parts if p.volume() >= min_chip_mm3] or [max(parts, key=lambda p: p.volume())]
    if len(keep) < len(parts):
        man = m3d.Manifold.batch_boolean(keep, m3d.OpType.Add) if len(keep) > 1 else keep[0]
    out = seats.manifold_to_trimesh(man) if is_tm else man
    return out, len(parts) - len(keep)
