"""Openwork rings (011, 5 (7), 1.stl, TAKIM 6 R). Claims: solid sizing segment 3.3-3.4 x
1.4-1.5 over 6-7 mm of arc; TAKIM 6 R comfort dome ~0.6/side; ring IDs.
Own method:
 * axis from bbox (given), bore by iterative trimmed circle fit to slice points in
   planes normal to the axis (rejects struts/head parts);
 * bottom cross-sections through the axis, plotted to PNG;
 * unrolled inner-skin raster: triangles within 0.45 mm of the bore, mapped to
   (arc length, axial); a column is 'solid' when >= 95 % of the shank width is metal."""
import sys, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from alib import DS, OR, read_tris, slice_segments, densify, raster_proj

FILES = {"011": DS + "011.stl", "5(7)": DS + "5 (7).stl", "1.stl": OR + "1.stl", "TAKIM6R": DS + "TAKIM 6 R.stl"}
name = sys.argv[1]
t = read_tris(FILES[name]).astype(np.float64)
ax = 1  # all four have the finger axis on Y (smallest/odd extent, checked in a03)
o = [0, 2]
V = t.reshape(-1, 3)
amid = (V[:, ax].min() + V[:, ax].max()) / 2

# --- iterative trimmed circle fit on slices normal to the axis
pts = []
for da in np.linspace(-1.0, 1.0, 5):
    n = np.zeros(3); n[ax] = 1; org = np.zeros(3); org[ax] = amid + da
    P = densify(slice_segments(t, org, n), 0.02)[:, o]
    pts.append(P)
P = np.concatenate(pts)
lo, hi = P.min(0), P.max(0)
c = np.array([(lo[0] + hi[0]) / 2, lo[1] + 10.0]); r = 9.2  # bottom-anchored guess
for it in range(30):
    d = np.hypot(*(P - c).T)
    ang = np.arctan2(*(P - c).T[::-1])
    bins = np.digitize(ang, np.linspace(-np.pi, np.pi, 181))
    inner = []
    for b in np.unique(bins):
        m = (bins == b) & (np.abs(d - r) < (1.5 if it < 5 else 0.4))
        if m.any():
            k = np.argmin(np.where(m, d, np.inf)); inner.append(P[k])
    Q = np.array(inner)
    M = np.c_[2 * Q, np.ones(len(Q))]
    s = np.linalg.lstsq(M, (Q ** 2).sum(1), rcond=None)[0]
    c = s[:2]; r = np.sqrt(s[2] + (c ** 2).sum())
res = np.hypot(*(Q - c).T) - r
print(f"{name}: bore fit D = {2*r:.3f}  rms {res.std():.3f}  n_bins {len(Q)}  centre {c.round(3)}")

# --- head direction = farthest vertex from axis; bottom opposite
R = np.hypot(V[:, o[0]] - c[0], V[:, o[1]] - c[1])
TH = np.arctan2(V[:, o[1]] - c[1], V[:, o[0]] - c[0])
top = R > np.percentile(R, 99.5)
head = np.arctan2(np.sin(TH[top]).mean(), np.cos(TH[top]).mean()); bot = head + np.pi

fig, axs = plt.subplots(1, 5, figsize=(20, 4))
for i, dg in enumerate((0, 10, 20, 45, 90)):
    th = bot + np.deg2rad(dg)
    d3 = np.zeros(3); d3[o[0]], d3[o[1]] = np.cos(th), np.sin(th)
    n3 = np.zeros(3); n3[o[0]], n3[o[1]] = -np.sin(th), np.cos(th)
    c3 = np.zeros(3); c3[o[0]], c3[o[1]] = c
    S = densify(slice_segments(t, c3, n3), 0.005)
    rr = (S - c3) @ d3; aa = S[:, ax]
    k = (rr > r - 1.5) & (rr < r + 3)
    axs[i].plot(aa[k], rr[k] - r, ",k"); axs[i].set_aspect("equal"); axs[i].set_title(f"{name} {dg} deg from bottom")
    axs[i].axhline(0, color="r", lw=0.3)
    if k.sum():
        print(f"  cut {dg:3d} deg: axial extent {aa[k].max()-aa[k].min():.2f}, radial {rr[k].min()-r:+.2f}..{rr[k].max()-r:+.2f}")
plt.savefig(f"cuts_{name}.png", dpi=130); plt.close()

# --- unrolled inner skin within +-60 deg of the bottom
Tt = t
Rt = np.hypot(Tt[:, :, o[0]] - c[0], Tt[:, :, o[1]] - c[1])
Th = np.arctan2(Tt[:, :, o[1]] - c[1], Tt[:, :, o[0]] - c[0])
dth = np.angle(np.exp(1j * (Th - bot)))
keep = (Rt.max(1) < r + 0.45) & (Rt.min(1) > r - 0.3) & (np.abs(dth).max(1) < np.deg2rad(60)) & (np.ptp(dth, 1) < 0.5)
U = np.stack([dth[keep] * r, Tt[keep][:, :, ax]], -1)
res_ = 0.02
lo2 = U.reshape(-1, 2).min(0); hi2 = U.reshape(-1, 2).max(0)
img = raster_proj(U, lo2, res_, (int((hi2[1]-lo2[1])/res_)+1, int((hi2[0]-lo2[0])/res_)+1))
plt.figure(figsize=(14, 3)); plt.imshow(img, origin="lower", extent=[lo2[0], hi2[0], lo2[1], hi2[1]], cmap="gray_r")
plt.xlabel("arc length from bottom (mm)"); plt.title(f"{name} inner skin within 0.45 mm of bore"); plt.savefig(f"unroll_{name}.png", dpi=130); plt.close()
# coverage per column inside the shank band (rows that are metal at the bottom column)
col0 = int((0 - lo2[0]) / res_)
rows = np.where(img[:, max(col0-5,0):col0+5].any(1))[0]
band = img[rows.min():rows.max()+1]
cov = band.mean(0)
xs = lo2[0] + np.arange(img.shape[1]) * res_
solid = cov >= 0.95
# contiguous solid run containing (or nearest) arc 0
i0 = np.argmin(np.abs(xs))
if solid[i0]:
    a = i0; b = i0
    while a > 0 and solid[a-1]: a -= 1
    while b < len(solid)-1 and solid[b+1]: b += 1
    print(f"  solid run at bottom: arc {xs[a]:+.2f} .. {xs[b]:+.2f}  = {xs[b]-xs[a]:.2f} mm; band width {(rows.max()-rows.min())*res_:.2f}")
else:
    print(f"  bottom column not solid (coverage {cov[i0]:.2f}); band width {(rows.max()-rows.min())*res_:.2f}")
for x0 in (-6, -4, -3, -2, 0, 2, 3, 4, 6):
    j = np.argmin(np.abs(xs - x0)); print(f"   coverage at arc {x0:+d} mm: {cov[j]:.2f}")
