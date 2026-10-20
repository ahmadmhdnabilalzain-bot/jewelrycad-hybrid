"""Per-pair STL measurements for the rose-gold family (ring axis = Y, head at +Z).
Usage: uv run python measure.py N  -> prints JSON to stdout. One STL at a time (RAM)."""
import sys, json, numpy as np, trimesh
from scipy.optimize import least_squares
N = sys.argv[1]
m = trimesh.load(f"C:/Users/Opera/jewelrycad-training-data/originals/1 ({N}).stl")
scale = 10.0 if m.extents.max() < 8 else 1.0
m.apply_scale(scale)
v = m.vertices; x, y, z = v.T
# finger-hole circle from innermost vertices in the lower 3/4
ang = np.degrees(np.arctan2(x, -z)) % 360; r0 = np.hypot(x, z)
inner = []
for a in range(0, 360, 3):
    k = (z < 5) & (np.abs(((ang - a + 180) % 360) - 180) < 1.5)
    if k.any(): inner.append(v[k][np.argmin(r0[k])])
inner = np.array(inner)
cx, cz, R = least_squares(lambda p: np.hypot(inner[:,0]-p[0], inner[:,2]-p[1]) - p[2], [0,0,8.5]).x
xs, zs = x-cx, z-cz; r = np.hypot(xs, zs); ang = np.degrees(np.arctan2(xs, -zs)) % 360
# global min radius = max inscribed circle about that centre over the full width
rin_min = r.min()
b = np.abs(((ang + 180) % 360) - 180) < 3
bottom_t = r[b].max() - r[b].min(); bottom_w = np.ptp(y[b])
ROD = R + bottom_t
# head = everything outside the shank OD by >0.15 in the top half
h = (zs > 0) & (r > ROD + 0.15)
hv = v[h]
head = dict(x_width=float(np.ptp(hv[:,0])), y_width=float(np.ptp(hv[:,1])),
            top_above_finger=float(zs.max() - R), top_above_OD=float(zs.max() - ROD),
            x_range=[float(hv[:,0].min()), float(hv[:,0].max())], y_range=[float(hv[:,1].min()), float(hv[:,1].max())])
# components
parts = m.split(only_watertight=False)
big = [p for p in parts if p.extents.max() >= 0.3]
comps = []
for p in sorted(big, key=lambda p: -len(p.faces))[:40]:
    c = p.bounds.mean(0)
    comps.append(dict(faces=len(p.faces), closed=bool(p.is_watertight), ext=np.round(p.extents,3).tolist(), ctr=np.round(c,3).tolist()))
# axisymmetric post/tube near the top centre: r-z profile
tube = None
for p in parts:
    e = p.extents
    if 1.8 < e[0] < 2.3 and 1.8 < e[1] < 2.3 and p.bounds[1,2] > ROD:
        c = p.bounds.mean(0); pv = p.vertices - [c[0], c[1], 0]; pr = np.hypot(pv[:,0], pv[:,1])
        prof = []
        for zz in np.linspace(p.bounds[0,2]+0.01, p.bounds[1,2]-0.005, 14):
            k = np.abs(pv[:,2]-zz) < 0.03
            if k.any(): prof.append([round(float(zz),3), round(float(pr[k].min()),3), round(float(pr[k].max()),3)])
        tube = dict(ctr=np.round(c,3).tolist(), ext=np.round(e,3).tolist(), z=[round(float(p.bounds[0,2]),3), round(float(p.bounds[1,2]),3)], rz=prof)
        break
out = dict(file=f"1 ({N}).stl", scale_applied=scale, faces=len(m.faces), shells=len(parts), shells_ge_0p3=len(big),
           bbox=np.round(m.bounds,3).tolist(), ID=round(2*R,3), centre=[round(cx,3), round(cz,3)], min_r_any=round(float(rin_min),3),
           bottom_t=round(float(bottom_t),3), bottom_w=round(float(bottom_w),3), OD=round(2*ROD,3), head=head, tube=tube, comps=comps)
print(json.dumps(out))
