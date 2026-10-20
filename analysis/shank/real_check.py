"""Real-data check of engine/shank.py: resize training rings to US 5, 7, 9 and 12.

usage: uv run python analysis/shank/real_check.py <rings_dir>
  <rings_dir> holds Ring021.stl, ADCAD-323.stl and rg154.stl (= "1 (154).stl"), from release
  training-data-v1 (training_originals.zip; ADCAD-323 is inside the emerald-cut zip in it).
Writes analysis/shank/results.json and analysis/shank/<ring>_*.png. Run in the cloud, not on a laptop.

Per ring and size:
- achieved ID (engine measure_id: max inscribed circle over the full width) and its error
- head Hausdorff outside the blend zone: head-sector faces of the input vs the output, after removing the
  translation between their area centroids (independent of the lift the resizer reports), exact
  point-to-surface distances both ways on 20k samples each
- watertightness (trimesh) and whether manifold3d accepts the mesh (shell union where it does)
- shank section at the bottom (W along the finger axis, T radial) before/after
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import shank as S  # noqa: E402

OUT = Path(__file__).resolve().parent
RINGS = {'Ring021': 'Ring021.stl', 'ADCAD-323': 'ADCAD-323.stl', 'rg154 (1 (154).stl)': 'rg154.stl'}
SIZES = (5, 7, 9, 12)
BLEND = 35.0  # resize_ring default


def load(p):
    m = trimesh.load(p, force='mesh')
    if m.extents.max() < 8:  # cm files (CONVENTIONS §1)
        m.apply_scale(10)
    return m


def sub(m, faces):
    return trimesh.Trimesh(m.vertices, m.faces[faces], process=False)


def hausdorff(a, b, n=20_000):
    pa = trimesh.sample.sample_surface(a, n, seed=1)[0]
    pb = trimesh.sample.sample_surface(b, n, seed=2)[0]
    d1 = trimesh.proximity.closest_point(b, pa)[1]
    d2 = trimesh.proximity.closest_point(a, pb)[1]
    return float(max(d1.max(), d2.max()))


def manifold_ok(m):
    """manifold3d accepts every shell (then the union is the watertight casting body)."""
    try:
        parts = m.split(only_watertight=False)
        S.union(parts)
        return True
    except Exception:
        return False


def bottom_section(m, hole):
    phi, r, z, _ = S._polar(m.vertices, hole)
    sl = np.abs(np.abs(phi) - np.pi) < np.radians(1.0)
    return float(np.ptp(z[sl])), float(r[sl].max() - r[sl].min())


def render(meshes, titles, path, hole):
    """Shaded views looking down the finger axis and from 3/4, plus an overlay of bore silhouettes."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    a, h = hole.axis, hole.head
    s = np.cross(a, h)
    R = np.c_[s, h, a]  # ring frame: x = side, y = head, z = finger axis
    fig = plt.figure(figsize=(4.2 * len(meshes), 8.4))
    lim = max(np.abs((m.vertices - hole.center) @ R).max() for m in meshes)
    light = np.array([0.4, 0.6, 0.7]) / np.linalg.norm([0.4, 0.6, 0.7])
    for row, (elev, azim) in enumerate(((90, -90), (25, -60))):
        for i, (m, t) in enumerate(zip(meshes, titles)):
            if len(m.faces) > 60_000:
                import fast_simplification
                v, f = fast_simplification.simplify(m.vertices.astype(np.float32), m.faces, 1 - 60_000 / len(m.faces))
                m = trimesh.Trimesh(v, f, process=False)
            V = (m.vertices - hole.center) @ R
            tri = V[m.faces]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
            shade = 0.35 + 0.65 * np.abs(n @ light)
            ax = fig.add_subplot(2, len(meshes), row * len(meshes) + i + 1, projection='3d')
            pc = Poly3DCollection(tri, facecolors=np.c_[shade * 0.95, shade * 0.78, shade * 0.45, np.ones_like(shade)],
                                  edgecolor='none')
            ax.add_collection3d(pc)
            ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.set_zlim(-lim, lim)
            ax.set_box_aspect((1, 1, 1), zoom=1.5)
            ax.view_init(elev=elev, azim=azim)
            ax.set_axis_off()
            if row == 0:
                ax.set_title(t, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=90)
    plt.close(fig)


def overlay(orig, outs, labels, path, hole, head_deg, blend):
    """Projection along the finger axis: input vs each resized ring, head sector and blend zone marked."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    a, h = hole.axis, hole.head
    s = np.cross(a, h)
    fig, ax = plt.subplots(figsize=(7, 7))
    cols = plt.cm.viridis(np.linspace(0, 0.9, len(outs)))
    for m, lab, c in [(orig, 'input', 'k')] + list(zip(outs, labels, cols)):
        p = trimesh.sample.sample_surface(m, 40_000, seed=0)[0] - hole.center
        ax.scatter(p @ s, p @ h, s=0.05, color=c, label=lab, rasterized=True)
    for side, sg in ((head_deg[0], 1), (head_deg[1], -1)):
        for ang, ls in ((side, '-'), (side + blend, ':')):
            t = np.radians(ang) * sg
            ax.plot([0, 16 * np.sin(t)], [0, 16 * np.cos(t)], ls, color='r', lw=0.8)
    ax.set_aspect('equal'); ax.grid(True, lw=0.3)
    ax.set_xlabel('mm (side)'); ax.set_ylabel('mm (head direction)')
    ax.set_title('looking down the finger axis; red: head sector (solid), blend zone end (dotted)', fontsize=8)
    ax.legend(markerscale=40, fontsize=7, loc='lower right')
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)


def main(rings_dir):
    rings_dir = Path(rings_dir)
    results = {}
    for name, fn in RINGS.items():
        m = load(rings_dir / fn)
        t0 = time.time()
        hole = S.find_finger_hole(m)
        left, right, tb, hdir = S.detect_head(m, hole)
        hole = S.FingerHole(hole.id_mm, hole.axis, hole.center, hdir)
        w0, t0s = bottom_section(m, hole)
        rec = dict(file=fn, faces=len(m.faces), id_before=hole.id_mm, us_before=S.id_to_us(hole.id_mm),
                   head_deg=[left, right], blend_deg=BLEND, bottom_W_T_before=[w0, t0s],
                   watertight_before=bool(m.is_watertight), manifold3d_before=manifold_ok(m),
                   sizes={})
        print(f'{name}: ID {hole.id_mm:.3f} (US {S.id_to_us(hole.id_mm):.2f}), head ±{left:.0f}/{right:.0f} deg, '
              f'bottom W {w0:.3f} T {t0s:.3f}, watertight {m.is_watertight}', flush=True)
        outs = []
        for us in SIZES:
            target = S.ring_size_to_id(us=us)
            t = time.time()
            r = S.resize_ring(m, target, hole=hole, blend_deg=BLEND)
            info = r.metadata['resize']
            got = S.measure_id(r)
            mask = info['head_vertex_mask']
            hf = mask[m.faces].all(1)
            A, B = sub(m, hf), sub(r, hf)
            shift = B.centroid - A.centroid  # area-weighted surface centroids
            A2 = A.copy(); A2.apply_translation(shift)
            hd = hausdorff(A2, B)
            w1, t1 = bottom_section(r, S.FingerHole(target, hole.axis, hole.center, hdir))
            rec['sizes'][f'US{us}'] = dict(
                target_id=target, id=got, id_err=got - target, lift=info['lift'], dr=info['dr'],
                bore_relief_under_head=info['lift'] - info['dr'], head_hausdorff=hd,
                head_faces=int(hf.sum()), bottom_W_T=[w1, t1], watertight=bool(r.is_watertight),
                manifold3d=manifold_ok(r), seconds=time.time() - t)
            print(f'  US{us}: ID {got:.4f} err {got - target:+.4f}  head Hausdorff {hd:.2e}  lift {info["lift"]:.3f} '
                  f'(dr {info["dr"]:.3f})  W {w1:.3f} T {t1:.3f}  watertight {r.is_watertight}  '
                  f'manifold3d {rec["sizes"][f"US{us}"]["manifold3d"]}', flush=True)
            outs.append(r)
        key = fn.replace('.stl', '')
        overlay(m, outs, [f'US{u}' for u in SIZES], OUT / f'{key}_overlay.png', hole, (left, right), BLEND)
        render([m, outs[0], outs[-1]], [f'input ID {hole.id_mm:.2f}', 'US 5 (ID 15.69)', 'US 12 (ID 21.38)'],
               OUT / f'{key}_render.png', hole)
        results[name] = rec
    (OUT / 'results.json').write_text(json.dumps(results, indent=1, default=float))


if __name__ == '__main__':
    main(sys.argv[1])
