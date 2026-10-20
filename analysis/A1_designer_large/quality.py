"""Mesh-quality stats + splat renders (z-buffer of face centroids) for large non-manifold STLs.
usage: uv run python analysis/A1_designer_large/quality.py <file.stl> <out_dir>
measure_stl.py's decimated render and ray tests fail on these (MemoryError / garbage simplification).
"""
import json, sys
from pathlib import Path
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def splat(ax, cen, nrm, view, up, res=0.04, title=''):
    """Orthographic z-buffer of face centroids; res = mm per pixel."""
    view = np.asarray(view, float); view /= np.linalg.norm(view)
    up = np.asarray(up, float); right = np.cross(up, view); right /= np.linalg.norm(right); up = np.cross(view, right)
    u, v, d = cen @ right, cen @ up, cen @ view
    i = ((u - u.min()) / res).astype(int); j = ((v.max() - v) / res).astype(int)
    W, H = i.max() + 1, j.max() + 1
    order = np.argsort(d)  # far first, near overwrite (view points toward camera)
    img = np.ones((H, W))
    L = view * 0.7 + up * 0.5 + right * 0.3; L /= np.linalg.norm(L)
    img[j[order], i[order]] = 0.15 + 0.85 * np.clip(np.abs(nrm[order] @ L), 0, 1)
    ax.imshow(img, cmap='gray', vmin=0, vmax=1, extent=[0, W * res, H * res, 0]); ax.set_title(title, fontsize=8)


def main(stl, out):
    stl, out = Path(stl), Path(out)
    m = trimesh.load(stl, force='mesh')  # process=True merges duplicate verts
    rep = {'file': stl.name, 'faces': len(m.faces), 'verts': len(m.vertices),
           'bounds_min': m.bounds[0].round(3).tolist(), 'extents': m.extents.round(3).tolist()}
    e = m.edges_sorted
    _, cnt = np.unique(e, axis=0, return_counts=True)
    rep['edges_unique'] = int(len(cnt))
    rep['boundary_edges'] = int((cnt == 1).sum())
    rep['nonmanifold_edges_gt2'] = int((cnt > 2).sum())
    el = m.edges_unique_length
    rep['edge_len_mm_p1_p50_p99_max'] = [round(float(np.percentile(el, q)), 4) for q in (1, 50, 99)] + [round(float(el.max()), 3)]
    rep['degenerate_faces_area_lt_1e-8'] = int((m.area_faces < 1e-8).sum())
    rep['duplicate_faces'] = int(len(m.faces) - len(np.unique(np.sort(m.faces, 1), axis=0)))
    rep['surface_area_mm2'] = round(float(m.area), 2)
    rep['signed_volume_mm3_approx'] = round(float(m.volume), 2)  # meaningful only if near-closed
    comps = m.split(only_watertight=False)
    rep['components'] = len(comps)
    rep['component_summary'] = sorted([[len(c.faces), bool(c.is_watertight), round(float(c.volume), 2), c.extents.round(2).tolist()]
                                       for c in comps], key=lambda x: -x[0])[:40]
    json.dump(rep, open(out / f'{stl.stem}_quality.json', 'w'), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k != 'component_summary'}, indent=1))
    print('top comps', rep['component_summary'][:12])
    cen, nrm = m.triangles_center, m.face_normals
    fig, axs = plt.subplots(2, 3, figsize=(18, 12))
    for ax, (vw, up, t) in zip(axs.flat, [((0, -1, 0), (0, 0, 1), 'front -Y'), ((0, 1, 0), (0, 0, 1), 'back +Y'),
                                           ((1, 0, 0), (0, 0, 1), 'side +X'), ((0, 0, 1), (0, 1, 0), 'top +Z'),
                                           ((0, 0, -1), (0, 1, 0), 'bottom -Z'), ((1, -1, 1), (0, 0, 1), 'iso')]):
        splat(ax, cen, nrm, vw, up, res=max(m.extents) / 600, title=t)
    fig.suptitle(f'{stl.name} extents {m.extents.round(2)} mm'); fig.tight_layout()
    fig.savefig(out / f'{stl.stem}_splat.png', dpi=80); plt.close(fig)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
