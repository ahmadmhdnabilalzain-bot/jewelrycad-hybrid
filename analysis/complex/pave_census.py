"""Pavé census in 3D, the same code for the designer STL and for ours.

Over a region (engine/surface_pave.SurfaceRegion) the plate surface S is fitted (robust local quadric,
seat pits and beads drop out). Every surface sample gets its residual r to S along the local normal:
- seat holes: samples on walls (normal ⟂ S) in the band 0.25–0.55 below S (deeper than any seat
  cone, 0.11–0.2; shallower than the bottom of a 0.6–0.9 skin, where the walls of a hollow tile or an
  open back would merge with the hole), clustered;
  the hole Ø is a least-squares circle through the wall samples (≥ 9 of 12 sectors covered);
- beads: samples proud of S (r > 0.25), clustered; the bead Ø is a least-squares circle through the
  cluster's wall samples (normal within 53° of ⟂ S);
- pitch: median distance to the 1st–3rd nearest hole centres (the minimum alone reads low when
  centres are noisy); beads per hole: beads within
  (pitch/√3 + 0.25) of each hole centre.
"""
import math

import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree


def _clusters(X, link):
    if len(X) == 0:
        return []
    pairs = np.array(list(cKDTree(X).query_pairs(link)))
    import scipy.sparse as sp
    n = len(X)
    if len(pairs):
        g = sp.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
    else:
        g = sp.coo_matrix((n, n))
    _, lab = connected_components(g, directed=False)
    return [np.where(lab == k)[0] for k in range(lab.max() + 1)]


def _circle(X, n, coverage=False):
    """Least-squares circle (Kåsa) of points projected on the plane ⟂ n: centre (3D) and Ø
    (and, with coverage=True, the fraction of 12 angular sectors around the centre holding points)."""
    e1 = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    c0 = X.mean(0)
    x, y = (X - c0) @ e1, (X - c0) @ e2
    A = np.stack([x, y, np.ones_like(x)], 1)
    a, b, c = np.linalg.lstsq(A, x * x + y * y, rcond=None)[0]
    cx, cy = a / 2, b / 2
    out = (c0 + cx * e1 + cy * e2, 2 * math.sqrt(max(c + cx * cx + cy * cy, 0.0)))
    if coverage:
        sec = np.floor((np.arctan2(y - cy, x - cx) + math.pi) / (2 * math.pi) * 12).astype(int) % 12
        out += (len(np.unique(sec)) / 12,)
    return out


def census(region, outward=None, anchor_spacing=0.25, hole_band=(-0.55, -0.25), bead_cut=0.25, link=0.08,
           bead_max=1.6):
    """region: a SurfaceRegion over the mesh to count. outward(points) -> rough outward unit vectors
    (the ring radial); anchors facing away from it (the inner face of a thin skin) are dropped so S
    is the outer plate. Returns a dict of counts and percentiles."""
    P, Nn = region.rpts, region.rnrm
    # anchors on S, then each sample's residual against its nearest anchor's tangent plane
    keys = np.floor(P / anchor_spacing).astype(np.int64)
    _, first = np.unique(keys, axis=0, return_index=True)
    out_dir = outward(P[first]) if outward is not None else None
    A, AN = [], []
    for c, i in enumerate(first):
        # hint: the mean normal over 0.7 mm (pins, cones and holes average out), of the outer-facing
        # samples only, so the inner face of a thin skin never enters the fit
        nb = region.tree.query_ball_point(P[i], 0.7)
        nb_n = Nn[nb]
        if out_dir is not None:
            nb_n = nb_n[nb_n @ out_dir[c] > 0]
        hint = nb_n.sum(0) / max(len(nb_n), 1)
        if np.linalg.norm(hint) < 0.3:
            continue
        hint /= np.linalg.norm(hint)
        pr = region.project(P[i], hint)
        if pr is not None:
            A.append(pr[0]), AN.append(pr[1])
    A, AN = np.array(A), np.array(AN)
    j = cKDTree(A).query(P)[1]
    r = np.einsum('ij,ij->i', P - A[j], AN[j])
    cosn = np.abs(np.einsum('ij,ij->i', Nn, AN[j]))
    out = {'samples': int(len(P)), 'anchors': int(len(A))}

    wall = np.where((r > hole_band[0]) & (r < hole_band[1]) & (cosn < 0.5))[0]
    holes = []
    for c in _clusters(P[wall], link * 1.5):
        idx = wall[c]
        if len(idx) < 15:
            continue
        n = AN[j[idx]].mean(0)
        n /= np.linalg.norm(n)
        ctr, d, cov = _circle(P[idx], n, coverage=True)
        if 0.15 <= d <= 1.2 and cov >= 0.75:
            # up the axis by the wall's mean depth, so the centre lies on S (on a curved S the
            # centres of the wall samples sit closer together than the seats)
            holes.append((ctr - np.mean(r[idx]) * n, d))
    proud = np.where(r > bead_cut)[0]
    beads = []
    for c in _clusters(P[proud], link * 1.5):
        idx = proud[c]
        if len(idx) < 10:
            continue
        n = AN[j[idx]].mean(0)
        n /= np.linalg.norm(n)
        k = idx[np.argmax(r[idx])]
        top = P[k]
        base = top - r[k] * AN[j[k]]  # the bead axis foot on S
        side = idx[cosn[idx] < 0.6]  # the bead's own wall above the cut
        if len(side) < 8:
            continue
        ctr, d = _circle(P[side], n)
        if 0.15 <= d <= bead_max:
            beads.append((base, d))
    out['holes'] = len(holes)
    out['beads'] = len(beads)
    if holes:
        H = np.array([h[0] for h in holes])
        hd = np.array([h[1] for h in holes])
        out['hole_d_p10_p50_p90'] = np.percentile(hd, [10, 50, 90]).round(3).tolist()
        if len(H) > 1:
            k = min(4, len(H))
            dd = cKDTree(H).query(H, k)[0][:, 1:]
            out['nn_p10_p50_p90'] = np.percentile(dd[:, 0], [10, 50, 90]).round(3).tolist()
            # pitch: the 1st–3rd neighbours (the minimum alone reads low on noisy centres)
            pitch = float(np.median(dd))
            out['pitch_p50'] = round(pitch, 3)
            if beads:
                B = np.array([b[0] for b in beads])
                near = cKDTree(B).query_ball_point(H, pitch / math.sqrt(3) + 0.25)
                out['beads_per_hole_p10_p50_p90'] = np.percentile([len(x) for x in near], [10, 50, 90]).tolist()
    if beads:
        out['bead_d_p10_p50_p90'] = np.percentile([b[1] for b in beads], [10, 50, 90]).round(3).tolist()
    out['_holes'], out['_beads'] = holes, beads
    return out
