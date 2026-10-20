"""r-z vertex scatter (about own vertical axis) for axisymmetric seat cups / posts / prongs."""
import numpy as np, trimesh, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
O = "C:/Users/Opera/OneDrive/Desktop/Jewelry cad/analysis/B_rosegold_rings/"
# (file, centre xy, max extent window) -> pick the component whose bbox centre is nearest
picks = [("180", (1.28, 0.73)), ("180", (0, 0)), ("188", (0.12, 1.49)), ("188", (0.12, 0.1)),
         ("193", (0, 1.58)), ("193", (0, 0)), ("173", (0, 0)), ("154", (0, 0))]
fig, ax = plt.subplots(2, 4, figsize=(18, 9)); ax = ax.ravel()
cache = {}
for i, (n, xy) in enumerate(picks):
    if n not in cache:
        cache[n] = [p for p in trimesh.load(f"C:/Users/Opera/jewelrycad-training-data/originals/1 ({n}).stl").split(only_watertight=False) if 0.9 < p.extents.max() < 2.7 and p.bounds[0, 2] > 8]
    cand = sorted(cache[n], key=lambda p: np.linalg.norm(p.bounds.mean(0)[:2] - xy) + 0.01 * (p.extents.max() < 1.3))
    p = cand[0]; c = p.bounds.mean(0)
    v = p.vertices - [c[0], c[1], 0]
    r = np.hypot(v[:, 0], v[:, 1])
    ax[i].scatter(r, v[:, 2], s=1); ax[i].set_aspect("equal"); ax[i].grid(alpha=.4)
    ax[i].set_title(f"{n} @({c[0]:.2f},{c[1]:.2f}) ext={np.round(p.extents,2).tolist()}", fontsize=8)
    zs = np.round(np.unique(np.round(v[:, 2], 2)), 2)
    print(n, xy, "ext", np.round(p.extents, 3).tolist(), "z", round(p.bounds[0,2],3), round(p.bounds[1,2],3))
    for z in zs[:: max(1, len(zs)//14)]:
        k = np.abs(v[:, 2] - z) < 0.006
        print(f"   z={z:.3f} r_in={r[k].min():.3f} r_out={r[k].max():.3f}")
plt.tight_layout(); plt.savefig(O + "cups_rz.png", dpi=70)
