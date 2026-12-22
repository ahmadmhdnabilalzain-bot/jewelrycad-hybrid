"""Shape comparison of two meshes (Phase 0, analysis/PHASE0_RESULTS.md): `align`, `score`, `overlay`, `planar_sheet`,
and `load_target`, the one function that reads a holdout designer file (launch gate part C, after the engine's side is
finished). H1-H7 are spent (tools/holdout.py): what they score is a development number, never a blind test.
"""
import itertools
import zipfile
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ROOT / 'data' / 'holdout' / 'targets'  # from release blind-holdout-v1/holdout_targets.zip
TARGET = {'H1': 'Rng083A.stl', 'H2': '1 (165).stl', 'H3': '1 (240).stl', 'H4': 'GLBR-0023.stl',
          'H5': '12#10013P.stl', 'H6': 'princess-cut-diamond-engagement-ring-cad-model20260909-1-cvllzt.zip',
          'H7': '001.stl'}


def load_target(name):
    p = TARGETS / name
    if p.suffix == '.zip':
        with zipfile.ZipFile(p) as z:
            stl = next(n for n in z.namelist() if n.lower().endswith('.stl'))
            m = trimesh.load(trimesh.util.wrap_as_stream(z.read(stl)), file_type='stl', force='mesh')
    else:
        m = trimesh.load(p, force='mesh')
    if m.extents.max() < 0.3:
        m.apply_scale(1000)
    elif m.extents.max() < 8:
        m.apply_scale(10)
    return m


def rotations():
    """24 proper rotations mapping axes to axes."""
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product([1, -1], repeat=3):
            R = np.zeros((3, 3))
            for i, (j, s) in enumerate(zip(perm, signs)):
                R[i, j] = s
            if np.linalg.det(R) > 0:
                yield R


def principal(points):
    c = points.mean(0)
    _, _, vt = np.linalg.svd(points - c, full_matrices=False)
    if np.linalg.det(vt) < 0:
        vt[2] *= -1
    return c, vt


def align(src, dst):
    """src/dst point arrays → (aligned src, 4x4). PCA frames × 24 axis flips, then ICP."""
    cs, vs = principal(src)
    cd, vd = principal(dst)
    tree = cKDTree(dst)
    best = None
    for R in rotations():
        rot = vd.T @ R @ vs
        p = (src - cs) @ rot.T + cd
        d = tree.query(p[::20])[0].mean()
        if best is None or d < best[0]:
            best = (d, rot)
    rot = best[1]
    T0 = np.eye(4); T0[:3, :3] = rot; T0[:3, 3] = cd - rot @ cs
    T, moved, _ = trimesh.registration.icp(src, dst, initial=T0, max_iterations=60, scale=False)
    return moved, T


def score(a, b):
    da = cKDTree(b).query(a)[0]  # AI → target (precision)
    db = cKDTree(a).query(b)[0]  # target → AI (recall)
    out = {'chamfer_mm': round(float(da.mean() + db.mean()) / 2, 3),
           'hausdorff95_mm': round(float(max(np.percentile(da, 95), np.percentile(db, 95))), 3)}
    for t in (0.2, 0.5, 1.0):
        p, r = (da < t).mean(), (db < t).mean()
        out[f'f@{t}'] = round(float(2 * p * r / (p + r + 1e-9)), 3)
        out[f'precision@{t}'], out[f'recall@{t}'] = round(float(p), 3), round(float(r), 3)
    return out


def overlay(a, b, path, title):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 3, figsize=(15, 5))
    for ax, (i, j, name) in zip(axs, [(0, 1, 'XY'), (0, 2, 'XZ'), (1, 2, 'YZ')]):
        ax.scatter(b[::4, i], b[::4, j], s=0.3, c='tab:blue', label='designer target')
        ax.scatter(a[::4, i], a[::4, j], s=0.3, c='tab:orange', alpha=0.5, label='AI')
        ax.set_aspect('equal'); ax.set_title(name); ax.axis('off')
    axs[0].legend(markerscale=20, loc='upper left')
    fig.suptitle(title); fig.tight_layout(); fig.savefig(path, dpi=100); plt.close(fig)


def planar_sheet(mesh, n=60000, seed=0, iters=400):
    """The largest flat sheet in a mesh: RANSAC plane over area-weighted surface samples (inliers within 0.4%
    of the bbox diagonal and normals within ~25° of the plane normal). Phase 0's floor sheets (H2, H3) hold
    22-38% of the surface; clean rings 7-12% (their flat band sides). Shape-only, needs no target."""
    pts, fi = trimesh.sample.sample_surface(mesh, n, seed=seed)
    nrm = mesh.face_normals[fi]
    diag = float(np.linalg.norm(mesh.extents))
    rng = np.random.default_rng(seed)
    best, best_inl = 0, None
    for _ in range(iters):
        i = rng.integers(len(pts))
        inl = (np.abs((pts - pts[i]) @ nrm[i]) < 0.004 * diag) & (np.abs(nrm @ nrm[i]) > 0.9)
        if inl.sum() > best:
            best, best_inl = int(inl.sum()), inl
    c = pts[best_inl] - pts[best_inl].mean(0)
    span = np.ptp(c @ np.linalg.svd(c, full_matrices=False)[2][0]) / diag
    return {'sheet_area_frac': round(best / len(pts), 3), 'sheet_span': round(float(span), 3)}
