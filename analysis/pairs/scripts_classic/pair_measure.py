"""Generic photo->STL pair gauge for classic rings.
usage: uv run python pair_measure.py <pair_id> <stl> [<stl2> ...]
Writes analysis/pairs/scripts_classic/out/<pair_id>_measure.json and PNGs:
  <id>_top.png   height map looking down onto the head (u = along circumference, v = finger axis)
  <id>_under.png underside map (lowest metal per pixel, top 40 % of ring only) -> hollow backs, galleries, holes
  <id>_sections.png  (ring_sections.plot) ring-plane + axial cuts through the head
Frame: finger axis = a, head direction = h, side = s.  height = h - r_in (mm above the finger line at top).
One STL in memory at a time; meshes decimated to <=120k faces for the frame/raster work.
"""
import gc
import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'D_classic_rings_sizing'))
import ring_sections as rs  # noqa: E402  (reuse the group-D gauge: MIC finger hole, profile, plots)

OUT = Path(__file__).parent / 'out'
PX = 0.05  # mm per pixel of the raster maps


def load(paths):
    ms = [trimesh.load(p, force='mesh') for p in paths]
    m = trimesh.util.concatenate(ms) if len(ms) > 1 else ms[0]
    if m.extents.max() < 8:  # Stark & co are in cm
        m.apply_scale(10)
    full_faces = len(m.faces)
    if full_faces > 120_000:
        import fast_simplification
        v, f = fast_simplification.simplify(m.vertices.astype(np.float32), m.faces, 1 - 120_000 / full_faces)
        m = trimesh.Trimesh(v, f, process=False)
    return m, full_faces


def frame(geo):
    ax, others, c, head_ang, apos = geo
    a = np.zeros(3); a[ax] = 1
    h = np.zeros(3); h[others[0]], h[others[1]] = math.cos(head_ang), math.sin(head_ang)
    o = np.zeros(3); o[others[0]], o[others[1]] = c; o[ax] = apos
    return o, a, h, np.cross(a, h)


def raster(u, v, z, reduce):
    iu = np.floor((u - u.min()) / PX).astype(int)
    iv = np.floor((v - v.min()) / PX).astype(int)
    img = np.full((iv.max() + 1, iu.max() + 1), np.nan)
    order = np.argsort(z) if reduce == 'max' else np.argsort(-z)
    img[iv[order], iu[order]] = z[order]  # last write wins -> max (or min)
    return img, u.min(), v.min()


def save(img, path, title, extent):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 10 * img.shape[0] / max(img.shape[1], 1) + 1))
    im = ax.imshow(img, origin='lower', cmap='viridis', extent=extent)
    fig.colorbar(im, ax=ax, shrink=0.7, label='mm above finger line')
    ax.set_title(title, fontsize=8)
    ax.set_xlabel('s: along circumference (mm)'); ax.set_ylabel('a: finger axis (mm)')
    ax.minorticks_on(); ax.grid(True, lw=0.3)
    fig.tight_layout(); fig.savefig(path, dpi=100); plt.close(fig)


def main(pid, paths):
    OUT.mkdir(exist_ok=True)
    m, full_faces = load(paths)
    res, geo = rs.analyse(m)
    rs.plot(m, geo, OUT / f'{pid}_sections.png', pid)
    o, a, h, s = frame(geo)
    r_in = res['inner_diameter_mm'] / 2
    pts = trimesh.sample.sample_surface(m, 1_500_000, seed=0)[0] - o
    P = np.c_[pts @ s, pts @ a, pts @ h]
    del pts; gc.collect()
    vol = None
    try:
        import manifold3d
        vol = manifold3d.Manifold(manifold3d.Mesh(m.vertices.astype(np.float32), m.faces.astype(np.uint32))).volume()
    except Exception as e:  # noqa: BLE001
        vol = f'manifold failed: {e}'
    up = P[:, 2] > 0.6 * r_in  # top 20 % of the ring = head zone
    U = P[up]
    top, u0, v0 = raster(U[:, 0], U[:, 1], U[:, 2] - r_in, 'max')
    und, _, _ = raster(U[:, 0], U[:, 1], U[:, 2] - r_in, 'min')
    ext = [u0, u0 + top.shape[1] * PX, v0, v0 + top.shape[0] * PX]
    save(top, OUT / f'{pid}_top.png', f'{pid} top height map (max)', ext)
    save(und, OUT / f'{pid}_under.png', f'{pid} underside map (min height of metal, top zone)', ext)
    np.savez_compressed(OUT / f'{pid}_maps.npz', top=top, under=und, ext=np.array(ext))
    # head = metal standing > shank-top + 0.3 above the finger at the top of the ring
    bottom_T = res['profile_deg_from_bottom']['0']['radial_extent'] if '0' in res['profile_deg_from_bottom'] else \
        res['profile_deg_from_bottom'][0]['radial_extent']
    head = U[U[:, 2] - r_in > bottom_T + 0.3]
    hd = dict(n=int(len(head)))
    if len(head):
        hd.update(len_s=round(float(np.ptp(head[:, 0])), 3), width_a=round(float(np.ptp(head[:, 1])), 3),
                  top=round(float(head[:, 2].max() - r_in), 3))
    # see-through holes: pixels inside the filled footprint with no metal from the top zone
    cov = ndimage.binary_closing(~np.isnan(top), iterations=1)
    filled = ndimage.binary_fill_holes(cov)
    holes = filled & ~cov
    lab, n = ndimage.label(holes)
    sizes = ndimage.sum(holes, lab, range(1, n + 1)) * PX * PX
    hole_list = sorted([round(float(x), 3) for x in sizes if x > 0.05], reverse=True)
    # prong/bead tips: local maxima of the top map that stand >= 0.25 above their 1 mm neighbourhood
    t = np.nan_to_num(top, nan=-9)
    mx = ndimage.maximum_filter(t, size=int(0.6 / PX))
    mn = ndimage.minimum_filter(np.where(t < -5, 99, t), size=int(1.0 / PX))
    pk = (t == mx) & (t - mn > 0.25) & (t > bottom_T + 0.2)
    pl, pn = ndimage.label(pk)
    peaks = [(round(float(ext[0] + c[1] * PX), 2), round(float(ext[2] + c[0] * PX), 2), round(float(t[int(c[0]), int(c[1])]), 2))
             for c in ndimage.center_of_mass(pk, pl, range(1, pn + 1))]
    out = dict(pair=pid, files=[str(p) for p in paths], faces_full=full_faces, faces_used=len(m.faces),
               volume_mm3_decimated=vol, ring=res, head=hd, see_through_holes_mm2=hole_list[:60],
               n_holes=len(hole_list), peaks_s_a_height=sorted(peaks), n_peaks=len(peaks), raster_extent=ext)
    (OUT / f'{pid}_measure.json').write_text(json.dumps(out, indent=1))
    pr = res['profile_deg_from_bottom']
    print(json.dumps({k: v for k, v in out.items() if k not in ('ring', 'peaks_s_a_height')}))
    print({k: res[k] for k in ('inner_diameter_mm', 'us_size', 'head_top_above_finger_mm', 'comfort_dome_mm')})
    print('T', {k: (v or {}).get('radial_extent') for k, v in pr.items()})
    print('W', {k: (v or {}).get('width') for k, v in pr.items()})
    print('peaks', sorted(peaks)[:40])


if __name__ == '__main__':
    main(sys.argv[1], [Path(p) for p in sys.argv[2:]])
