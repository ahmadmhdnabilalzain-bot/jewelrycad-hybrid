"""Stark ring 5-size comparison: is the size series a uniform scale? usage: uv run python stark_sizing.py"""
import numpy as np, trimesh, json
D = 'C:/Users/Opera/jewelrycad-training-data/extracted/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_%d.stl'
S = (175, 185, 195, 205, 215)
M = {}
for s in S:
    m = trimesh.load(D % s, force='mesh', process=False); m.apply_scale(10)  # cm -> mm
    M[s] = m
ref = M[175]
cref = ref.triangles_center
out = {}
for s in S:
    c = M[s].triangles_center
    # full affine fit c ~ cref @ A + t (faces share order: identical face counts)
    X = np.c_[cref, np.ones(len(cref))]
    sol, *_ = np.linalg.lstsq(X, c, rcond=None)
    A, t = sol[:3], sol[3]
    res = np.linalg.norm(X @ sol - c, axis=1)
    sv = np.linalg.svd(A, compute_uv=False)
    # uniform-scale model: isotropic scale about centroid
    k = np.sqrt(((c - c.mean(0))**2).sum() / ((cref - cref.mean(0))**2).sum())
    res_u = np.linalg.norm((cref - cref.mean(0)) * k + c.mean(0) - c, axis=1)
    out[s] = dict(affine_singular_values=sv.round(5).tolist(), affine_offdiag_max=float(np.abs(A - np.diag(np.diag(A))).max().round(6)),
                  affine_resid_max_mm=float(res.max().round(4)), uniform_k=round(float(k), 5), label_ratio=round(s / 175, 5),
                  uniform_resid_p50_mm=float(np.median(res_u).round(4)), uniform_resid_p99_mm=float(np.percentile(res_u, 99).round(4)),
                  uniform_resid_max_mm=float(res_u.max().round(4)), extents=M[s].extents.round(3).tolist(),
                  area_mm2=round(float(M[s].area), 2))
print(json.dumps(out, indent=1))
