"""Finger-hole fit for open-work shanks: per-angle innermost vertex -> circle LSQ. Axis = Y."""
import glob, numpy as np, trimesh
m = trimesh.load(glob.glob("C:/Users/Opera/Downloads/Designer STL/TAKIM 6 R.stl")[0], force='mesh')
v = m.vertices[np.abs(m.vertices[:, 1]) < 1.0][:, [0, 2]]  # thin slab at shank centre
c = np.array([0.0, 0.0])
for it in range(6):
    d = v - c; a = np.arctan2(d[:, 1], d[:, 0]); r = np.hypot(*d.T)
    bins = np.digitize(a, np.linspace(-np.pi, np.pi, 73))
    inner = np.array([v[bins == b][np.argmin(r[bins == b])] for b in np.unique(bins)])
    A = np.c_[2*inner, np.ones(len(inner))]; sol = np.linalg.lstsq(A, (inner**2).sum(1), rcond=None)[0]
    c = sol[:2]; R = np.sqrt(sol[2] + c @ c)
ri = np.hypot(*(inner - c).T)
print(f"centre(x,z)={c.round(2)} fitted inner D={2*R:.2f}  inscribed D (min r)={2*ri.min():.2f}  inner r spread p10/p90 {np.percentile(ri,[10,90]).round(2)}")
D = 2*ri.min(); print("US size ~", round((D-11.63)/0.8128, 2), "EU circ", round(np.pi*D, 1))
# shank thickness at bottom: radial extent of verts in bottom +-10deg wedge
for ang in (-90, -60, -30, 0, 30):
    t = np.radians(ang); dirv = np.array([np.cos(t), np.sin(t)])
    d = m.vertices[:, [0, 2]] - c; r = d @ dirv; perp = np.abs(d @ np.array([-dirv[1], dirv[0]]))
    sel = (perp < 0.5) & (r > 0)
    ys = m.vertices[sel, 1]
    print(f"angle {ang:4d} (−90=bottom): radial {r[sel].min():.2f}..{r[sel].max():.2f} => thick {r[sel].max()-r[sel].min():.2f}  width(Y) {ys.max()-ys.min():.2f}")
