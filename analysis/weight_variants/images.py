"""Before/after images for analysis/WEIGHT_VARIANTS.md: designer STL | recommended | lightest (18k).

Rows: front 3/4 render (the visible design must not change), back render (the concealed side, where metal is
removed), and a section through the head (removed metal in red).

    uv run python analysis/weight_variants/images.py <repaired_dir> <cal_out_dir> <png_dir> key [key...]
"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402
from matplotlib.patches import PathPatch  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import judge as J  # noqa: E402
import lighten as L  # noqa: E402
from calibrate_lighten import FILES  # noqa: E402


def frame_rotation(fr: L.Frame, mesh: trimesh.Trimesh) -> np.ndarray:
    """Rows = new axes. Ring: y = head, z = finger axis. Flat: z = toward the viewer (front), x = longest."""
    if fr.kind == "ring":
        x = np.cross(fr.up, fr.axis)
        return np.stack([x, fr.up, fr.axis])
    z = -fr.axis
    _, _, vt = np.linalg.svd(mesh.vertices[:: max(1, len(mesh.vertices) // 20000)] - mesh.vertices.mean(0),
                             full_matrices=False)
    x = vt[0] - (vt[0] @ z) * z
    x /= np.linalg.norm(x)
    return np.stack([x, np.cross(z, x), z])


def section(man, R, c, plane_axis):
    """Polygons of the section through c, normal = row `plane_axis` of R, in the other two frame axes."""
    rows = [i for i in range(3) if i != plane_axis]
    M = np.stack([R[rows[0]], R[rows[1]], R[plane_axis]])  # new z = plane normal
    t = -M @ c
    return [np.asarray(p) for p in man.transform(np.column_stack([M, t])).slice(0.0).to_polygons()]


def draw(ax, polys, color, alpha=1.0, edge="none"):
    if not polys:
        return
    verts, codes = [], []
    for p in polys:
        verts += list(p) + [p[0]]
        codes += [MPath.MOVETO] + [MPath.LINETO] * (len(p) - 1) + [MPath.CLOSEPOLY]
    ax.add_patch(PathPatch(MPath(verts, codes), facecolor=color, edgecolor=edge, lw=0.6, alpha=alpha))


def main():
    rep, cal, png = sys.argv[1:4]
    os.makedirs(png, exist_ok=True)
    for key in sys.argv[4:]:
        cat = FILES[key][0]
        meshes = [trimesh.load(p, force="mesh") for p in
                  (os.path.join(rep, key + ".stl"), os.path.join(cal, "stl", key + "_rec.stl"),
                   os.path.join(cal, "stl", key + "_light.stl"))]
        fr = L.detect_frame(meshes[0], cat)
        R = frame_rotation(fr, meshes[0])
        c = fr.center
        mans = [L.as_manifold(m) for m in meshes]
        vols = [m.volume() for m in mans]
        views = [(35, 25, 0), (180 + 30, -30, 0)] if fr.kind == "ring" else [(0, 0, 0), (180, 0, 0)]
        fig, axs = plt.subplots(4, 3, figsize=(10, 13))
        pts0 = None
        for j, (m, title) in enumerate(zip(meshes, ["designer", "recommended", "lightest"])):
            pts, nrm = J.sample_surface(m, 1_500_000, 0)
            pts = (pts - c) @ R.T
            nrm = nrm @ R.T
            if pts0 is None:
                pts0 = pts
            for i, v in enumerate(views):
                Rv = J.view_rotation(*v)
                q = pts0 @ Rv.T
                lo, hi = q[:, :2].min(0), q[:, :2].max(0)
                frame = (*((lo + hi) / 2), max(hi - lo) / 2)
                img, _ = J.render_points(pts, nrm, Rv, 420, frame=frame)
                axs[i, j].imshow(img)
                axs[i, j].axis("off")
            axs[0, j].set_title(f"{title}\n{vols[j]:.0f} mm³ = {vols[j] / 1000 * 15.5:.2f} g 18k", fontsize=10)
            # ring: through the head and the axis, then across both sides; flat: two orthogonal cuts
            for i, plane in ((2, 0), (3, 1)):
                ax = axs[i, j]
                base = section(mans[0], R, c, plane)
                if not base:
                    ax.axis("off")
                    continue
                draw(ax, base, "#d62728")
                draw(ax, section(mans[j], R, c, plane), "#c9a227", edge="black")
                allp = np.concatenate(base)
                if fr.kind == "ring" and plane == 1:  # zoom on one side of the shank
                    allp = allp[allp[:, 0] < 0]
                ax.set_xlim(allp[:, 0].min() - 1, allp[:, 0].max() + 1)
                ax.set_ylim(allp[:, 1].min() - 1, allp[:, 1].max() + 1)
                ax.set_aspect("equal")
                ax.tick_params(labelsize=7)
        axs[1, 0].set_ylabel("back (concealed side)")
        axs[2, 0].set_ylabel("section 1, red = removed (mm)")
        axs[3, 0].set_ylabel("section 2, red = removed (mm)")
        fig.suptitle(f"{key}: front · back · section", fontsize=12)
        fig.tight_layout()
        fig.savefig(os.path.join(png, f"{key}.png"), dpi=80)
        plt.close(fig)
        print(key, [round(v, 1) for v in vols], flush=True)


if __name__ == "__main__":
    main()
