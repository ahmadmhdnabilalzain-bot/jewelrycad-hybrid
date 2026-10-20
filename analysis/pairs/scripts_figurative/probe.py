"""Generic ring probe for photo->STL decoding (low memory, one STL per run).
usage: uv run python probe.py <stl> <label> [max_faces]
Writes analysis/pairs/scripts_figurative/out/<label>_probe.json and <label>_views.png
 - finger axis = smallest extent; head direction = side of the tall axis farthest from the hole centre
 - ID = largest empty circle in the projection of ALL surface samples onto the ring plane (full-width inscribed)
 - polar profile (10 deg bins): inner r, outer r, axial width, radial thickness
 - ray wall thickness (inward normal rays, chunked)
 - 4 shaded orthographic views (front along axis, top, side, back/inside) for comparison with the photo
"""
import gc, json, math, sys
from pathlib import Path
import numpy as np
import trimesh
from scipy.spatial import cKDTree
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = Path(__file__).parent / 'out'
OUT.mkdir(exist_ok=True)


def load(path, max_faces):
    m = trimesh.load(path, force='mesh', process=False)
    m.merge_vertices()
    if len(m.faces) > max_faces:
        import fast_simplification
        v, f = fast_simplification.simplify(m.vertices.astype(np.float32), m.faces.astype(np.int32),
                                            target_reduction=1 - max_faces / len(m.faces))
        m = trimesh.Trimesh(v, f, process=False)
    if m.extents.max() < 8:
        m.apply_scale(10)
    return m


def frame(m, pts):
    ax = int(np.argmin(m.extents))
    others = [i for i in range(3) if i != ax]
    P = Pc = pts[:, others]
    if len(sys.argv) > 4 and sys.argv[4] == 'core':
        # ponytail: overhanging head skirts (dragon) intrude into the projection; use only the central 4 mm of width
        wq0 = pts[:, ax] - (pts[:, ax].min() + pts[:, ax].max()) / 2
        Pc = P[np.abs(wq0) < 2.0]
    # largest empty circle by grid search around bbox centre
    tree = cKDTree(Pc)
    c0 = (Pc.min(0) + Pc.max(0)) / 2
    best = (0, c0)
    for step, span in ((0.5, 8.0), (0.05, 0.6)):
        g = np.arange(-span, span + 1e-9, step)
        G = np.stack(np.meshgrid(g, g), -1).reshape(-1, 2) + best[1]
        d, _ = tree.query(G)
        i = int(np.argmax(d))
        best = (d[i], G[i])
    r_id, c = best
    # head direction: the in-plane direction where material reaches farthest from c
    rel = P - c
    ang = np.arctan2(rel[:, 1], rel[:, 0])
    r = np.hypot(rel[:, 0], rel[:, 1])
    bins = np.linspace(-np.pi, np.pi, 37)
    rmax = np.array([r[(ang >= bins[k]) & (ang < bins[k + 1])].max(initial=0) for k in range(36)])
    wq = pts[:, ax]
    wid = np.array([np.ptp(wq[(ang >= bins[k]) & (ang < bins[k + 1])]) if ((ang >= bins[k]) & (ang < bins[k + 1])).any() else 0 for k in range(36)])
    score = rmax * wid
    score = sum(np.roll(score, s) for s in range(-4, 5))  # 90 deg circular window: head = widest+tallest region
    head_ang = (bins[:-1] + 5 * np.pi / 180)[int(np.argmax(score))]
    return ax, others, c, 2 * r_id, head_ang


def main():
    path, label = sys.argv[1], sys.argv[2]
    max_faces = int(sys.argv[3]) if len(sys.argv) > 3 else 1_200_000
    m = load(path, max_faces)
    res = dict(file=path, faces=len(m.faces), extents=m.extents.round(2).tolist())
    pts, fi = trimesh.sample.sample_surface(m, 400_000, seed=1)
    nrm = m.face_normals[fi]
    ax, others, c, ID, head_ang = frame(m, pts)
    res['inscribed_mode'] = sys.argv[4] if len(sys.argv) > 4 else 'full_width'
    res.update(axis=int(ax), hole_centre=c.round(3).tolist(), ID_inscribed=round(float(ID), 2),
               US_size=round((ID - 11.63) / 0.8128, 1),  # US approx: 17.32 -> 7.0
               head_angle_deg=round(math.degrees(head_ang), 1))
    # ring-local coords: u along head dir, v perpendicular in-plane, w along axis
    hd = np.array([math.cos(head_ang), math.sin(head_ang)])
    pd = np.array([-hd[1], hd[0]])
    rel = pts[:, others] - c
    u, v = rel @ hd, rel @ pd
    w = pts[:, ax] - (pts[:, ax].min() + pts[:, ax].max()) / 2
    r = np.hypot(u, v)
    th = np.degrees(np.arctan2(v, u))  # 0 = top/head, +-180 = bottom of shank
    res['head_top_above_ID_top'] = round(float(u.max() - ID / 2), 2)
    res['axial_width_total'] = round(float(w.max() - w.min()), 2)
    prof = []
    for a0 in range(-180, 180, 10):
        s = (th >= a0) & (th < a0 + 10)
        if s.sum() < 20:
            continue
        rs, ws = r[s], w[s]
        prof.append(dict(theta=a0 + 5, r_in=round(float(np.percentile(rs, 0.5)), 2), r_out=round(float(np.percentile(rs, 99.5)), 2),
                         t_radial=round(float(np.percentile(rs, 99.5) - np.percentile(rs, 0.5)), 2),
                         width=round(float(np.percentile(ws, 99.5) - np.percentile(ws, 0.5)), 2)))
    res['polar_profile'] = prof
    # ray thickness
    from trimesh.ray.ray_triangle import RayMeshIntersector
    rm = RayMeshIntersector(m)
    rng = np.random.default_rng(2)
    idx = rng.choice(len(pts), 3000, replace=False)
    o = pts[idx] - nrm[idx] * 1e-3
    dvec = -nrm[idx]
    th_out = np.full(len(idx), np.nan)
    for k in range(0, len(idx), 250):
        loc, ri, _ = rm.intersects_location(o[k:k + 250], dvec[k:k + 250], multiple_hits=False)
        if len(ri):
            th_out[k + ri] = np.linalg.norm(loc - o[k + ri], axis=1)
        gc.collect()
    t = th_out[np.isfinite(th_out) & (th_out < 15)]
    res['ray_thickness'] = {f'p{q}': round(float(np.percentile(t, q)), 2) for q in (5, 10, 25, 50, 75, 90, 95)}
    res['ray_thickness']['frac_lt_0.4'] = round(float((t < 0.4).mean()), 3)
    res['ray_thickness']['frac_lt_0.8'] = round(float((t < 0.8).mean()), 3)
    # local frame arrays for later scripts
    np.savez_compressed(OUT / f'{label}_samples.npz', u=u.astype(np.float32), v=v.astype(np.float32), w=w.astype(np.float32),
                        nu=(nrm[:, others] @ hd).astype(np.float32), nv=(nrm[:, others] @ pd).astype(np.float32),
                        nw=nrm[:, ax].astype(np.float32), ID=ID)
    # views: shaded point splats with z-buffer
    L = np.array([0.4, 0.5, 0.77])
    N = np.stack([nrm[:, others] @ hd, nrm[:, others] @ pd, nrm[:, ax]], 1)
    X = np.stack([u, v, w], 1)
    views = {'front (along axis)': (1, 0, 2, 1), 'top (looking down at head)': (1, 2, 0, 1),
             'side (from +v)': (2, 0, 1, 1), 'bottom/inside (from -u)': (1, 2, 0, -1)}
    fig, axs = plt.subplots(1, 4, figsize=(20, 5.5))
    for a_, (name, (ix, iy, iz, sgn)) in zip(axs, views.items()):
        res_px = 0.1
        xi = ((X[:, ix] + 16) / res_px).astype(int)
        yi = ((X[:, iy] + 16) / res_px).astype(int)
        depth = sgn * X[:, iz]
        H = int(32 / res_px)
        img = np.full((H, H), np.nan)
        zb = np.full((H, H), -1e9)
        ok = (xi >= 0) & (xi < H) & (yi >= 0) & (yi < H)
        order = np.argsort(depth[ok])
        xs, ys, ds = xi[ok][order], yi[ok][order], depth[ok][order]
        nn = N[ok][order]
        light = sgn * nn[:, iz] * 0.7 + 0.3 * nn[:, iy]
        img[ys, xs] = np.clip(light, -0.2, 1)
        a_.imshow(img, origin='lower', cmap='gray', extent=(-16, 16, -16, 16))
        a_.set_title(name)
        a_.grid(alpha=0.2)
    fig.suptitle(f'{label}: ID {ID:.2f}  extents {m.extents.round(1).tolist()}')
    fig.tight_layout()
    fig.savefig(OUT / f'{label}_views.png', dpi=80)
    (OUT / f'{label}_probe.json').write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != 'polar_profile'}, indent=1))
    for p_ in prof[::3]:
        print(p_)


if __name__ == '__main__':
    main()
