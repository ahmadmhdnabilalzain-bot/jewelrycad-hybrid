"""Cuff TAKIM 6: inner opening, end gap, band profile per Y, lattice wire sizes, sampled thickness."""
import numpy as np, trimesh
from scipy.spatial import cKDTree
m = trimesh.load("C:/Users/Opera/Downloads/Designer STL/TAKIM 6.stl", force='mesh')
pts, fi = trimesh.sample.sample_surface(m, 600000, seed=2)
for yc in (-15, -8, 0, 8, 15):
    p = pts[np.abs(pts[:, 1] - yc) < 0.4][:, [0, 2]]
    t = cKDTree(p)
    g = np.stack(np.meshgrid(np.arange(-10, 10, 0.1), np.arange(-10, 15, 0.1)), -1).reshape(-1, 2)
    d, _ = t.query(g); i = d.argmax(); c = g[i]
    ang = np.degrees(np.arctan2(p[:, 1]-c[1], p[:, 0]-c[0])); r = np.hypot(*(p-c).T)
    # inner/outer radius at top (90), sides (0,180)
    def band(a0):
        k = np.abs(((ang - a0 + 180) % 360) - 180) < 3
        return (r[k].min().round(2), r[k].max().round(2)) if k.any() else None
    gapk = p[:, 1] < c[1] - 15
    lo = p[gapk]; 
    print(f"y={yc:4}: inscribed D={2*d[i]:.2f} @({c[0]:.1f},{c[1]:.1f}) X-extent {p[:,0].min():.2f}..{p[:,0].max():.2f} Z {p[:,1].min():.2f}..{p[:,1].max():.2f} band(r_in,r_out) top{band(90)} side0{band(0)} side180{band(180)}")
    # end gap: the two lowest tips' x
    ends = p[p[:, 1] < p[:, 1].min() + 1.0]
    if len(ends): print("    lowest tips x:", np.round(ends[ends[:,0]<0][:,0].max(),2) if (ends[:,0]<0).any() else None, np.round(ends[ends[:,0]>0][:,0].min(),2) if (ends[:,0]>0).any() else None)
# sampled thickness (chunked rays)
s, fi = trimesh.sample.sample_surface(m, 800, seed=0); n = m.face_normals[fi]; out = []
for k in range(0, 800, 40):
    loc, ri, _ = m.ray.intersects_location(s[k:k+40]-n[k:k+40]*1e-3, -n[k:k+40], multiple_hits=False)
    out.append(np.linalg.norm(loc - s[k:k+40][ri], axis=1))
d = np.concatenate(out); d = d[d > 0.01]
print("thickness p1/5/10/25/50/75/90", np.percentile(d, [1, 5, 10, 25, 50, 75, 90]).round(3), "frac<0.4", (d < 0.4).mean().round(3))
