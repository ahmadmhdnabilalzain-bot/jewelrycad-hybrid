"""Audit helpers: raw STL reading, planar slicing, ring frame, manifold volume.
Written fresh for the audit; does not import any analyst script."""
import os, numpy as np

DS = "C:/Users/Opera/Downloads/Designer STL/"
OR = "C:/Users/Opera/jewelrycad-training-data/originals/"
EX = "C:/Users/Opera/jewelrycad-training-data/extracted/"
BAN = "blind_holdout"


def read_tris(path):
    """(n,3,3) float32 triangles. Binary STL via numpy, ASCII via trimesh."""
    assert BAN not in path
    sz = os.path.getsize(path)
    with open(path, "rb") as f:
        f.seek(80)
        n = int(np.frombuffer(f.read(4), "<u4")[0])
    if 84 + 50 * n == sz:
        dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        return np.fromfile(path, dtype=dt, offset=84, count=n)["v"].copy()
    import trimesh
    m = trimesh.load(path, force="mesh", process=False)
    return m.triangles.astype(np.float32)


def tmesh(tris, merge=True):
    import trimesh
    v = tris.reshape(-1, 3).astype(np.float64)
    f = np.arange(len(v)).reshape(-1, 3)
    m = trimesh.Trimesh(v, f, process=False)
    if merge:
        m.merge_vertices(digits_vertex=5)
    return m


def slice_segments(tris, origin, normal):
    """Intersect triangles with a plane. Returns (k,2,3) segment endpoints."""
    t = tris.astype(np.float64)
    d = (t - origin) @ normal  # (n,3)
    s = np.sign(d)
    keep = (s.min(1) < 0) & (s.max(1) > 0)
    t, d = t[keep], d[keep]
    out = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        cross = (d[:, i] * d[:, j]) < 0
        w = d[:, i] / np.where(cross, d[:, i] - d[:, j], 1)
        p = t[:, i] + w[:, None] * (t[:, j] - t[:, i])
        out.append(np.where(cross[:, None], p, np.nan))
    P = np.stack(out, 1)  # (k,3,3) two valid
    ok = ~np.isnan(P[:, :, 0])
    idx = np.argsort(~ok, axis=1, kind="stable")[:, :2]
    segs = np.take_along_axis(P, idx[:, :, None], 1)
    return segs[ok.sum(1) >= 2]


def densify(segs, step=0.01):
    """Points along segments (for profiles)."""
    a, b = segs[:, 0], segs[:, 1]
    L = np.linalg.norm(b - a, axis=1)
    n = np.maximum(1, np.ceil(L / step).astype(int))
    reps = np.repeat(np.arange(len(a)), n + 1)
    tt = np.concatenate([np.linspace(0, 1, k + 1) for k in n])
    return a[reps] + tt[:, None] * (b[reps] - a[reps])


def raster_proj(pts2d_tris, lo, res, shape):
    """Rasterise 2D triangles (n,3,2) into a bool image (row=y, col=x)."""
    from PIL import Image, ImageDraw
    img = Image.new("1", (shape[1], shape[0]), 0)
    dr = ImageDraw.Draw(img)
    q = (pts2d_tris - lo) / res
    for tri in q:
        dr.polygon([tuple(p) for p in tri], fill=1, outline=1)
    return np.array(img, dtype=bool)


def ring_frame(tris, axial_band=None, res=0.02):
    """Find ring axis (0/1/2), bore centre (2D in the other two coords) and
    max-inscribed bore radius from the axial projection.
    axial_band: (lo,hi) on the axis to restrict triangles (openwork rings)."""
    from scipy import ndimage
    best = None
    for ax in range(3):
        o = [i for i in range(3) if i != ax]
        T = tris
        if axial_band is not None:
            c = T[:, :, ax].mean(1)
            T = T[(c > axial_band[0]) & (c < axial_band[1])]
        P = T[:, :, o]
        lo = P.reshape(-1, 2).min(0) - 1
        hi = P.reshape(-1, 2).max(0) + 1
        shape = (int((hi[1] - lo[1]) / res) + 1, int((hi[0] - lo[0]) / res) + 1)
        if shape[0] * shape[1] > 6e7:
            continue
        occ = raster_proj(P, lo, res, shape)
        free = ~occ
        lab, n = ndimage.label(free)
        border = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
        edt = ndimage.distance_transform_edt(free) * res
        for k in range(1, n + 1):
            if k in border:
                continue
            m = lab == k
            r = edt[m].max()
            if 5 < r < 40 and (best is None or r > best[2]):
                iy, ix = np.unravel_index(np.argmax(np.where(m, edt, 0)), m.shape)
                best = (ax, lo + np.array([ix, iy]) * res, r)
    return best  # axis, centre(2d), r_in


def cyl(tris, ax, c):
    """Per-vertex (axial, r, theta) for the ring frame."""
    o = [i for i in range(3) if i != ax]
    V = tris.reshape(-1, 3).astype(np.float64)
    u, w = V[:, o[0]] - c[0], V[:, o[1]] - c[1]
    return V[:, ax], np.hypot(u, w), np.arctan2(w, u)


def manifold_volume(m):
    import manifold3d as mf
    mesh = mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                   tri_verts=np.asarray(m.faces, np.uint32))
    M = mf.Manifold(mesh)
    return M.volume(), str(M.status())


def components(m):
    return m.split(only_watertight=False)
