"""Mirror symmetry of a mesh: find the mirror plane, score it, and mirror-average symmetric designs (PLAN §2 step 4).

Tripo output of a symmetric ring is lopsided: one shoulder fatter, the head leaning, the far side softer. Designers
build a symmetric piece symmetric, so after `canonicalise` (finger axis Y, head +Z, bore at the origin) the job
measures the left/right plane (x = 0) and, when the photo reading says `mirror` and the mesh agrees, replaces the
mesh with the average of itself and its mirror image.

- `find_plane(mesh, n0, axis)`: refine a plane n·x = d from a start normal (±10° tilt, any offset; or, for a ring,
  only the turn about the finger axis, the plane through the bore) by minimising the truncated distance from mirrored
  surface points to the surface; `score` = fraction of mirrored points within 0.1 mm-ish (surface agreement),
  `match` = fraction within 0.5 mm-ish (the same motifs on both sides: the gate).
- `detect(mesh, ring=True)`: ring (canonical frame) → planes x = 0 and y = 0; otherwise the three PCA axes.
- `mirror_average(mesh, plane)`: signed distance on a grid symmetric about the plane (parity inside test, then exact
  point-to-plane distance in a band around the surface), averaged with its mirror, marching cubes. Watertight by
  construction; a symmetric input comes back within a fraction of the pitch.
- `mirror_half(mesh, plane, keep)`: exact alternative: keep one half, mirror it, union (manifold3d).
- `should_symmetrize(spec_symmetry, match)`: the gate before averaging; `harm(mesh, out, plane)`: the guard after
  it (volume, lost surface, bodies). Averaging erases any feature whose mirror partner is more than its own width
  away, so the result is kept only when it did no harm. Calibrated on the designer STLs (analysis/SYMMETRY.md).
"""
from dataclasses import asdict, dataclass

import numpy as np
import trimesh
from scipy import ndimage, optimize
from scipy.spatial import cKDTree

from detail_metrics import DELIVER_FACES

THRESHOLD = 0.80        # Plane.match above which a `mirror` reading is applied (analysis/SYMMETRY.md)
THRESHOLD_NO_SPEC = 0.90  # with no photo reading, only a mesh that is already nearly symmetric
MAX_VOLUME_CHANGE = 0.06  # straightening a lopsided ring changes it 1–4 %; erasing motifs 8–67 % (analysis/SYMMETRY.md)
MAX_LOST = 0.01           # erased surface (> coarse/2 from the result): ≤ 0.04 % when straightening, ≥ 7.6 % when erasing
MAX_TILT = np.radians(10)
MAX_VOXELS = 60_000_000


@dataclass
class Plane:
    normal: tuple   # unit normal
    offset: float   # n·x = offset (mm)
    score: float    # fraction of mirrored surface points within tol of the surface (surface-level agreement)
    rms_mm: float   # RMS of the truncated mirror distance
    tol_mm: float
    match: float = 1.0  # fraction within coarse_mm: the same motifs on both sides, however lopsided (the gate)
    coarse_mm: float = 0.0

    def dict(self):
        d = asdict(self)
        d['normal'] = [round(float(v), 5) for v in self.normal]
        return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()}


def reflect(p, n, d):
    n = np.asarray(n, float)
    return p - 2.0 * ((p @ n) - d)[:, None] * n


def _scale(mesh):
    return float(np.max(mesh.extents))


def tolerance(mesh):
    """0.1 mm, or 1 % of the piece for large pieces: the size of a Tripo surface wobble, far below a motif."""
    return max(0.1, 0.01 * _scale(mesh))


def coarse_tolerance(mesh):
    """0.5 mm, or 4 % of the piece: Tripo's lopsidedness (a fatter shoulder, a leaning head) stays inside it; a real
    asymmetry (an offset head, a motif on one side only) lands millimetres away."""
    return max(0.5, 0.04 * _scale(mesh))


def _samples(mesh, n, seed=0):
    pts, fi = trimesh.sample.sample_surface(mesh, n, seed=seed)
    return np.asarray(pts), np.asarray(mesh.face_normals)[fi]


def _basis(n):
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 1.0, 0])
    u = np.cross(n, a)
    u /= np.linalg.norm(u)
    return n, u, np.cross(n, u)


def _mirror_dist(pts, tree, tn, n, d):
    """Point-to-plane distance from each mirrored point to its nearest surface sample."""
    q = reflect(pts, n, d)
    _, i = tree.query(q, workers=-1)
    return np.abs(np.einsum('ij,ij->i', q - tree.data[i], tn[i]))


def head_points(pts, axis, min_points=1000):
    """A ring's band is symmetric under any plane through its axis, so it says nothing about the design: keep the
    points of the upper half (head +Z) that stand out of the band (radius from the axis beyond the 95th percentile of
    the lower half's, + 2 % of the piece); the whole upper half when there are too few (a plain band)."""
    r = np.linalg.norm(pts - np.outer(pts @ axis, axis), axis=1)
    low, up = pts[:, 2] < 0, pts[:, 2] > 0
    if low.sum() < 100:
        return pts
    head = up & (r > np.percentile(r[low], 95) + 0.02 * float(np.ptp(pts, axis=0).max()))
    if head.sum() >= min_points:
        return pts[head]
    return pts[up] if up.sum() >= min_points else pts


def find_plane(mesh, n0, n_samples=20000, seed=0, tol=None, axis=None) -> Plane:
    """Refine the mirror plane nearest to normal n0. axis=None: tilt ≤ 10° and a free offset. axis given (a ring's
    finger axis in the canonical frame): the plane must contain that line through the origin (a ring's mirror plane
    contains its finger axis, and the bore is the one feature the job makes exact), so only the turn about it is
    free, ≤ 10°, and only the head (`head_points`) is scored."""
    tol = tol or tolerance(mesh)
    surf, sn = _samples(mesh, 4 * n_samples, seed)
    tree = cKDTree(surf)
    pts = surf[:: 4]
    n0, u, v = _basis(n0)
    cap = max(5 * tol, 2 * coarse_tolerance(mesh))
    if axis is not None:
        axis = np.asarray(axis, float) / np.linalg.norm(axis)
        n0 = n0 - (n0 @ axis) * axis
        n0 /= np.linalg.norm(n0)
        w = np.cross(axis, n0)
        pts = head_points(pts, axis)

    def plane(x):
        if axis is not None:
            a = float(np.clip(x[0], -MAX_TILT, MAX_TILT))
            return np.cos(a) * n0 + np.sin(a) * w, 0.0
        a, b = np.clip(x[:2], -MAX_TILT, MAX_TILT)
        n = n0 + np.tan(a) * u + np.tan(b) * v
        return n / np.linalg.norm(n), x[2]

    def cost(x):
        n, d = plane(x)
        return float(np.mean(np.minimum(_mirror_dist(pts, tree, sn, n, d), cap)))
    if axis is not None:
        grid = np.linspace(-MAX_TILT, MAX_TILT, 21)
        a0 = grid[int(np.argmin([cost([a]) for a in grid]))]
        res = optimize.minimize_scalar(lambda a: cost([a]), bounds=(a0 - 0.05, a0 + 0.05), method='bounded',
                                       options={'xatol': 1e-4})
        x = [res.x]
    else:
        d0 = float(np.median(pts @ n0))
        # coarse offset scan first: a lopsided AI mesh can have its centroid off the true plane
        span = 0.1 * _scale(mesh)
        ds = d0 + np.linspace(-span, span, 21)
        d0 = ds[int(np.argmin([cost([0, 0, d]) for d in ds]))]
        step = max(tol, 0.01 * _scale(mesh))
        x = optimize.minimize(cost, [0.0, 0.0, d0], method='Nelder-Mead',
                              options={'initial_simplex': [[0, 0, d0], [0.05, 0, d0], [0, 0.05, d0],
                                                           [0, 0, d0 + step]],
                                       'xatol': 1e-4, 'fatol': 1e-5, 'maxiter': 300}).x
    n, d = plane(x)
    dist = _mirror_dist(pts, tree, sn, n, d)
    coarse = coarse_tolerance(mesh)
    return Plane(tuple(n), float(d), float(np.mean(dist <= tol)), float(np.sqrt(np.mean(np.minimum(dist, cap) ** 2))),
                 float(tol), float(np.mean(dist <= coarse)), float(coarse))


def detect(mesh, ring=True, n_samples=20000):
    """Candidate mirror planes, best first. ring: the mesh is canonical (finger axis Y, head +Z), so the candidates
    are x = 0 (left/right shoulders) and y = 0 (front/back of the finger); otherwise the PCA axes."""
    if ring:
        starts = {'x': (1.0, 0, 0), 'y': (0, 1.0, 0)}
    else:
        c = mesh.vertices - mesh.vertices.mean(0)
        _, _, vt = np.linalg.svd(c[:: max(1, len(c) // 50000)], full_matrices=False)
        starts = {f'pca{i}': tuple(vt[i]) for i in range(3)}
    axis = {'x': (0, 1.0, 0)} if ring else {}
    out = [(k, find_plane(mesh, n, n_samples, axis=axis.get(k))) for k, n in starts.items()]
    return sorted(out, key=lambda kp: -kp[1].score)


def should_symmetrize(spec_symmetry, match) -> bool:
    """Only a design the photo reads as mirror-symmetric, and only when the AI mesh has the same motifs on both sides
    (Plane.match; a low match means the mesh, or the reading, shows a real asymmetry: bypass, a one-sided motif);
    never `none`."""
    if spec_symmetry is None:
        return match >= THRESHOLD_NO_SPEC
    return spec_symmetry == 'mirror' and match >= THRESHOLD


def _frame(plane):
    """4x4 transform taking the plane to x = 0 (normal → +X)."""
    n, u, v = _basis(plane.normal)
    T = np.eye(4)
    T[:3, :3] = np.stack([n, u, v])
    T[0, 3] = -plane.offset
    return T


def _inside(tris, x0, y0, z0, p, shape):
    """Parity inside test on voxel centres: rays along +X through each (y, z) column."""
    nx, ny, nz = shape
    yz = tris[:, :, 1:]
    lo, hi = yz.min(1), yz.max(1)
    j0 = np.ceil((lo[:, 0] - y0) / p).astype(np.int64)
    j1 = np.floor((hi[:, 0] - y0) / p).astype(np.int64)
    k0 = np.ceil((lo[:, 1] - z0) / p).astype(np.int64)
    k1 = np.floor((hi[:, 1] - z0) / p).astype(np.int64)
    nj, nk = np.maximum(0, j1 - j0 + 1), np.maximum(0, k1 - k0 + 1)
    cnt = nj * nk
    toggles = np.zeros(((nx + 1) * ny * nz,), np.uint8)
    keep = np.flatnonzero(cnt)
    for chunk in np.array_split(keep, max(1, int(cnt[keep].sum() // 4_000_000) + 1)):
        c = cnt[chunk]
        t = np.repeat(chunk, c)
        local = np.arange(int(c.sum())) - np.repeat(np.cumsum(c) - c, c)
        j = j0[t] + local // nk[t]
        k = k0[t] + local % nk[t]
        py, pz = y0 + j * p, z0 + k * p
        a, b, cc = tris[t, 0], tris[t, 1], tris[t, 2]
        # barycentric in the YZ plane
        d = (b[:, 1] - a[:, 1]) * (cc[:, 2] - a[:, 2]) - (cc[:, 1] - a[:, 1]) * (b[:, 2] - a[:, 2])
        ok = np.abs(d) > 1e-18
        d = np.where(ok, d, 1.0)
        w1 = ((py - a[:, 1]) * (cc[:, 2] - a[:, 2]) - (cc[:, 1] - a[:, 1]) * (pz - a[:, 2])) / d
        w2 = ((b[:, 1] - a[:, 1]) * (pz - a[:, 2]) - (py - a[:, 1]) * (b[:, 2] - a[:, 2])) / d
        hit = ok & (w1 >= 0) & (w2 >= 0) & (w1 + w2 <= 1)
        x = a[hit, 0] + w1[hit] * (b[hit, 0] - a[hit, 0]) + w2[hit] * (cc[hit, 0] - a[hit, 0])
        i = np.clip(np.ceil((x - x0) / p).astype(np.int64), 0, nx)
        np.add.at(toggles, (i * ny + j[hit]) * nz + k[hit], 1)
    return (np.cumsum(toggles.reshape(nx + 1, ny, nz), axis=0, dtype=np.uint8)[:nx] & 1).astype(bool)


def _sdf(mesh, pitch, pad=3):
    """Signed distance (mm, negative inside) on a grid whose X coordinates are symmetric about 0."""
    b = mesh.bounds
    hx = max(abs(b[0, 0]), abs(b[1, 0])) + pad * pitch
    nx = 2 * int(np.ceil(hx / pitch)) + 1
    x0 = -(nx - 1) / 2 * pitch
    jitter = pitch * np.array([0.000123457, 0.000234568])   # keeps grid columns off mesh edges and vertices
    y0, z0 = b[0, 1] - pad * pitch + jitter[0], b[0, 2] - pad * pitch + jitter[1]
    ny = int(np.ceil((b[1, 1] + pad * pitch - y0) / pitch)) + 1
    nz = int(np.ceil((b[1, 2] + pad * pitch - z0) / pitch)) + 1
    inside = _inside(np.asarray(mesh.triangles), x0, y0, z0, pitch, (nx, ny, nz))
    sdf = np.where(inside, -(ndimage.distance_transform_edt(inside) - 0.5),
                   ndimage.distance_transform_edt(~inside) - 0.5).astype(np.float32) * pitch
    # sub-voxel: exact point-to-plane distance to the nearest dense surface sample within 2 voxels of the surface
    band = np.argwhere(np.abs(sdf) < 2 * pitch)
    q = np.array([x0, y0, z0]) + band * pitch
    n = int(min(4_000_000, max(200_000, 9 * mesh.area / pitch ** 2)))
    surf, sn = _samples(mesh, n, seed=1)
    _, i = cKDTree(surf).query(q, workers=-1)
    exact = np.abs(np.einsum('ij,ij->i', q - surf[i], sn[i]))
    sdf[tuple(band.T)] = np.sign(sdf[tuple(band.T)]) * np.minimum(exact, 2 * pitch)
    return sdf, np.array([x0, y0, z0])


def pitch_for(mesh, pitch=None):
    """0.05 mm (a tenth of the 0.5 mm detail Tripo resolves), coarser only if the grid would exceed MAX_VOXELS."""
    pitch = pitch or 0.05
    vol = float(np.prod(mesh.extents + 6 * pitch)) * 1.3
    return max(pitch, (vol / MAX_VOXELS) ** (1 / 3))


def mirror_average(mesh, plane, pitch=None, max_faces=None):
    """The average of the mesh and its mirror image across `plane`, as one watertight mesh."""
    from skimage.measure import marching_cubes
    T = _frame(plane)
    m = mesh.copy()
    m.apply_transform(T)
    pitch = pitch_for(m, pitch)
    sdf, origin = _sdf(m, pitch)
    avg = 0.5 * (sdf + sdf[::-1])
    # an exact 0 on a grid node makes marching cubes emit zero-area, non-manifold faces: nudge it outward
    avg[np.abs(avg) < 1e-4 * pitch] = 1e-4 * pitch
    v, f, _, _ = marching_cubes(avg, 0.0, spacing=(pitch, pitch, pitch))
    out = trimesh.Trimesh(v + origin, f[:, ::-1], process=False)
    if out.volume < 0:
        out.invert()
    out = _largest_parts(out)
    max_faces = max_faces or DELIVER_FACES  # a deliverable: no decimation below the designer scale (ledger #57)
    if len(out.faces) > max_faces:  # repair's guarded decimation: same shells, genus and volume, stays manifold
        import repair
        man = repair.to_manifold(out)
        if repair._ok(man):
            out = repair.from_manifold(repair.decimate_clean(man, max_faces)[0])
    out.apply_transform(np.linalg.inv(T))
    return out


def _largest_parts(m, min_frac=1e-4):
    """Drop marching-cubes specks (< 0.01 % of the volume); keep every real part."""
    parts = m.split(only_watertight=False)
    if len(parts) <= 1:
        return m
    vols = np.array([abs(p.volume) for p in parts])
    keep = [p for p, vol in zip(parts, vols) if vol >= min_frac * vols.max()]
    return trimesh.util.concatenate(keep)


def mirror_half(mesh, plane, keep=+1):
    """Exact symmetrisation: keep the half on the `keep` side of the plane, mirror it and union."""
    import manifold3d as m3
    man = m3.Manifold(m3.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                              tri_verts=np.asarray(mesh.faces, np.uint32)))
    n = np.asarray(plane.normal, float) * keep
    half = man.trim_by_plane(tuple(n), float(plane.offset * keep))
    mirrored = half.mirror(tuple(n)).translate(tuple(2 * plane.offset * keep * n))
    o = (half + mirrored).to_mesh()
    return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)


def surface_distances(a, b, n=20000, seed=0):
    """Point-to-plane distances a → b and b → a (mm) on dense surface samples, concatenated."""
    out = []
    for p, q in ((a, b), (b, a)):
        pts, _ = _samples(p, n, seed)
        surf, sn = _samples(q, 8 * n, seed + 1)
        _, i = cKDTree(surf).query(pts, workers=-1)
        out.append(np.abs(np.einsum('ij,ij->i', pts - surf[i], sn[i])))
    return np.concatenate(out)


def surface_distance(a, b, n=20000, seed=0):
    """Symmetric mean surface distance a ↔ b (mm)."""
    return float(np.mean(surface_distances(a, b, n, seed)))


def lost_fraction(src, out, dist_mm, n=20000, seed=0):
    """Fraction of src's surface farther than dist_mm from out: a wire, prong or motif with no mirror partner is
    erased by the average (both signed distances must agree), which a mean distance hides."""
    pts, _ = _samples(src, n, seed)
    surf, sn = _samples(out, 8 * n, seed + 1)
    _, i = cKDTree(surf).query(pts, workers=-1)
    return float(np.mean(np.abs(np.einsum('ij,ij->i', pts - surf[i], sn[i])) > dist_mm))


def harm(mesh, out, plane):
    """What the average took away: volume change, lost surface, extra bodies. `ok` when it only straightened the
    piece (MAX_VOLUME_CHANGE, MAX_LOST; analysis/SYMMETRY.md)."""
    dv = float(out.volume / mesh.volume - 1)
    lost = lost_fraction(mesh, out, 0.5 * plane.coarse_mm)
    bodies = (len(mesh.split(only_watertight=False)), len(out.split(only_watertight=False)))
    return {'volume_change': round(dv, 5), 'lost_frac': round(lost, 5), 'bodies': list(bodies),
            'ok': bool(abs(dv) <= MAX_VOLUME_CHANGE and lost <= MAX_LOST and bodies[1] <= bodies[0]
                       and out.is_watertight)}


def symmetrize(mesh, spec_symmetry=None, ring=True, mode='average', pitch=None):
    """The job step: measure the left/right plane (rings: x = 0 of the canonical frame), gate it, average, and keep
    the result only if it did no harm (`harm`). Returns (mesh, report); the mesh is unchanged when either says no."""
    if ring:
        cands = [('x', find_plane(mesh, (1.0, 0, 0), axis=(0, 1.0, 0)))]
    else:
        cands = detect(mesh, ring=False)
    name, pl = cands[0]
    rep = {'plane': name, **pl.dict(), 'spec_symmetry': spec_symmetry}
    if not should_symmetrize(spec_symmetry, pl.match):
        rep['applied'] = False
        return mesh, rep
    out = mirror_average(mesh, pl, pitch) if mode == 'average' else mirror_half(mesh, pl)
    h = harm(mesh, out, pl)
    rep |= {'mode': mode, 'moved_mm': round(surface_distance(mesh, out), 4), 'faces': len(out.faces),
            'watertight': bool(out.is_watertight), 'harm': h}
    if not h['ok']:
        rep |= {'applied': False, 'why': 'the average would erase or move metal (features with no mirror partner)'}
        return mesh, rep
    after = find_plane(out, pl.normal, axis=(0, 1.0, 0) if ring else None)
    rep |= {'applied': True, 'score_after': round(after.score, 4), 'match_after': round(after.match, 4)}
    return out, rep
