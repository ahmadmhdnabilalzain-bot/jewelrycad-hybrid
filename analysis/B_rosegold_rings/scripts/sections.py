"""Section views through the head: plane x=0 (YZ), plane y=yc (XZ), and horizontal slices z=const."""
import sys, numpy as np, trimesh, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
O = "C:/Users/Opera/OneDrive/Desktop/Jewelry cad/analysis/B_rosegold_rings/"
def draw(ax, sec, title, idx):
    ax.set_title(title, fontsize=8); ax.set_aspect("equal"); ax.grid(alpha=.3)
    if sec is None: return
    for e in sec.discrete:
        ax.plot(e[:, idx[0]], e[:, idx[1]], lw=.6)
for n in sys.argv[1:]:
    m = trimesh.load(f"C:/Users/Opera/jewelrycad-training-data/originals/1 ({n}).stl")
    top = m.vertices[m.vertices[:, 2] > 8.5]
    xc, yc = np.round(top[:, :2].mean(0), 2)
    zs = [8.8, 9.4, 9.9, 10.4, 10.9, 11.5]
    fig, ax = plt.subplots(2, 4, figsize=(20, 10))
    ax = ax.ravel()
    draw(ax[0], m.section([1, 0, 0], [xc, 0, 0]), f"{n} YZ @x={xc}", (1, 2)); ax[0].set_ylim(7, m.bounds[1, 2] + .3)
    draw(ax[1], m.section([0, 1, 0], [0, yc, 0]), f"{n} XZ @y={yc}", (0, 2)); ax[1].set_ylim(7, m.bounds[1, 2] + .3); ax[1].set_xlim(-6, 6)
    for i, z in enumerate(zs):
        draw(ax[2 + i], m.section([0, 0, 1], [0, 0, z]), f"{n} XY @z={z}", (0, 1))
    plt.tight_layout(); plt.savefig(O + f"sections_{n}.png", dpi=70); plt.close()
    print(n, "head centre", xc, yc)
