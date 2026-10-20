"""Max inscribed finger circle for TAKIM 6 R via 2D point slab (no rays). Axis = Y."""
import glob, numpy as np, trimesh
from scipy.spatial import cKDTree
m = trimesh.load(glob.glob("C:/Users/Opera/Downloads/Designer STL/TAKIM 6 R.stl")[0], force='mesh')
for half in (0.5, 2.0):
    pts, _ = trimesh.sample.sample_surface_even(m, 400000, seed=1) if False else trimesh.sample.sample_surface(m, 400000, seed=1)
    p = pts[np.abs(pts[:, 1]) < half][:, [0, 2]]
    t = cKDTree(p)
    g = np.stack(np.meshgrid(np.arange(-3, 3, 0.05), np.arange(-3, 5, 0.05)), -1).reshape(-1, 2)
    d, _ = t.query(g); i = d.argmax()
    print(f"slab |y|<{half}: max inscribed D={2*d[i]:.2f} at x={g[i,0]:.2f} z={g[i,1]:.2f}  (US {(2*d[i]-11.63)/0.8128:.2f})")
    c = g[i]
    # bottom shank (min z side) and head underside
    col = p[np.abs(p[:, 0] - c[0]) < 0.3]
    below = col[col[:, 1] < c[1]]; above = col[col[:, 1] > c[1]]
    print("  bottom shank z range", below[:, 1].min().round(2), below[:, 1].max().round(2), "-> thickness", (below[:,1].max()-below[:,1].min()).round(2))
    print("  above-hole first metal z", above[:, 1].min().round(2), "top z", above[:, 1].max().round(2), "-> head height above hole", (above[:,1].max()-above[:,1].min()).round(2))
