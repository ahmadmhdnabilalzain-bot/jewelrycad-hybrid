"""Shank measurement for B family (ring axis = Y, finger hole centred near x=z=0).
Fits the centre from the inner surface, then reports ID, US size, radial thickness and
Y-width per angle (0 deg = bottom, 180 = top/head)."""
import sys, numpy as np, trimesh
from scipy.optimize import least_squares
SRC = "C:/Users/Opera/jewelrycad-training-data/originals/1 ({}).stl"
def us_size(d):  # US size from inner diameter (mm): d = 11.63 + 0.8128*size
    return (d - 11.63) / 0.8128
for n in sys.argv[1:]:
    m = trimesh.load(SRC.format(n))
    v = m.vertices
    x, y, z = v.T
    r0 = np.hypot(x, z)
    # inner surface candidates: lower 3/4 of ring, inner-most vertices per angle bin
    ang = np.degrees(np.arctan2(x, -z)) % 360  # 0 = bottom
    sel = (z < 5)
    inner = []
    for a in range(0, 360, 3):
        k = sel & (np.abs(((ang - a + 180) % 360) - 180) < 1.5)
        if k.sum(): inner.append(v[k][np.argmin(r0[k])])
    inner = np.array(inner)
    f = lambda p: np.hypot(inner[:,0]-p[0], inner[:,2]-p[1]) - p[2]
    cx, cz, R = least_squares(f, [0, 0, 8.5]).x
    xs, zs = x - cx, z - cz
    r = np.hypot(xs, zs); ang = np.degrees(np.arctan2(xs, -zs)) % 360
    print(f"== {n}: centre=({cx:.3f},{cz:.3f}) fitID={2*R:.3f} US={us_size(2*R):.2f} rms={np.std(f([cx,cz,R])):.3f}")
    prof = []
    for a in [0, 15, 30, 45, 60, 75, 90, 105, 120, 135, 150, 165, 180, 195, 210, 225, 240, 255, 270, 285, 300, 315, 330, 345]:
        k = np.abs(((ang - a + 180) % 360) - 180) < 2
        if not k.any(): continue
        rin, rout = r[k].min(), r[k][r[k] < R + 4].max() if (r[k] < R + 4).any() else np.nan
        yy = y[k & (r < R + 2.5)]
        prof.append(f"{a}:{rout-rin:.2f}t/{(yy.max()-yy.min()) if len(yy) else 0:.2f}w")
    print("   angle:thick/width ", " ".join(prof))
    b = (np.abs(((ang + 180) % 360) - 180) < 3)
    print(f"   bottom: rin={r[b].min():.3f} rout={r[b].max():.3f} thick={r[b].max()-r[b].min():.3f} ywidth={y[b].max()-y[b].min():.3f} y=[{y[b].min():.3f},{y[b].max():.3f}]")
