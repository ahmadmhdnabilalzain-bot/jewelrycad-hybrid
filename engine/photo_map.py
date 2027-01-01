"""Photo ↔ mesh: the pose that matches the customer's photo, and the map between photo pixels and the surface.

Issues #69 and #75 need the same thing: where on the AI mesh is a region the photo shows (an eye, an enamel
stripe), and which parts of the mesh the photo never showed. Both start from the judge's photo-matched pose
(`judge.canonical_frame` + `judge.silhouette_match`), refined locally, and then map pixels exactly the way
`judge._mask_desc` normalises the two outlines: each outline's bounding box is centred and scaled by its longer
side. So a mesh point projects to a photo pixel with no fitting beyond the pose.

    pose = fit_pose(mesh, rgb, alpha)            # rgb float HxWx3, alpha HxW or None
    uv, depth = pose.project(points)             # photo pixel (col, row) and depth toward the camera
    vis = pose.visible(points)                   # on the photo's z-buffer (not hidden behind other metal)
    faces = pose.faces_in(mesh, region_mask)     # visible faces whose centre falls in a photo region

All lengths are mm; pixels are the photo's own.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import trimesh
from scipy import ndimage

import judge as J

REFINE_STEPS = (5.0, 2.5)  # degrees: local search around the coarse silhouette match (az, el, roll)
REFINE_RES = 128
FINE_STEPS = (1.0, 0.5, 0.25)  # degrees: last search at the photo's resolution


@dataclass
class PhotoPose:
    frame: np.ndarray        # 3x3, rows = canonical axes (judge.canonical_frame)
    centre: np.ndarray       # canonical origin in mesh coordinates
    view: tuple              # (azim, elev, roll) deg, as judge.view_rotation
    iou: float               # silhouette IoU at that view (judge descriptor resolution)
    mask: np.ndarray         # photo object mask (H x W bool)
    is_ring: bool
    bore: dict | None = None
    photo_iou: float | None = None  # IoU at the photo's resolution after the fine pass
    edge: float | None = None       # interior edge agreement with the photo (edge_score)
    alternatives: list = field(default_factory=list)
    _box: tuple = field(default=None, repr=False)  # (s px/mm, xmid, ymid, col_mid, row_mid)

    @property
    def R(self) -> np.ndarray:
        """Mesh → camera rotation (camera looks along -z; +z is toward the viewer)."""
        return J.view_rotation(*self.view) @ self.frame

    @property
    def view_dir(self) -> np.ndarray:
        """Unit vector in mesh coordinates pointing from the piece toward the camera."""
        return self.R[2]

    @property
    def px_per_mm(self) -> float:
        return self._box[0]

    def camera(self, pts: np.ndarray) -> np.ndarray:
        return (np.asarray(pts, float) - self.centre) @ self.R.T

    def project(self, pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Photo pixel coordinates (col, row) as floats, and the depth toward the camera."""
        p = self.camera(pts)
        s, xm, ym, cm, rm = self._box
        return np.stack([cm + (p[:, 0] - xm) * s, rm - (p[:, 1] - ym) * s], 1), p[:, 2]

    def unproject_dir(self, du: float, dv: float) -> np.ndarray:
        """A photo-plane direction (pixels) as a mesh-space direction (unit)."""
        d = self.R.T @ np.array([du, -dv, 0.0])
        return d / (np.linalg.norm(d) or 1.0)

    def zbuffer(self, pts: np.ndarray, cell_px: float = 2.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        uv, z = self.project(pts)
        h, w = self.mask.shape
        gw, gh = int(math.ceil(w / cell_px)), int(math.ceil(h / cell_px))
        gu = np.clip((uv[:, 0] / cell_px).astype(int), 0, gw - 1)
        gv = np.clip((uv[:, 1] / cell_px).astype(int), 0, gh - 1)
        zmax = np.full(gw * gh, -np.inf)
        np.maximum.at(zmax, gv * gw + gu, z)
        return zmax.reshape(gh, gw), uv, z

    def visible(self, pts: np.ndarray, tol: float = 0.25, cell_px: float | None = None,
                ref: np.ndarray | None = None) -> np.ndarray:
        """True where a point is the front-most metal along its photo ray (within tol mm). `ref` are the
        points that build the z-buffer (default: pts themselves; pass dense surface samples)."""
        cell = cell_px or max(1.0, 0.1 * self.px_per_mm)  # ≈ 0.1 mm cells (dense ref samples: ≥ 400/mm²)
        zb, _, _ = self.zbuffer(pts if ref is None else ref, cell)
        zb = ndimage.maximum_filter(zb, size=3)  # splat gaps between samples
        uv, z = self.project(pts)
        gh, gw = zb.shape
        gu = np.clip((uv[:, 0] / cell).astype(int), 0, gw - 1)
        gv = np.clip((uv[:, 1] / cell).astype(int), 0, gh - 1)
        return z >= zb[gv, gu] - tol

    def faces_in(self, mesh: trimesh.Trimesh, region: np.ndarray, tol: float = 0.25,
                 ref: np.ndarray | None = None, min_facing: float = 0.05) -> np.ndarray:
        """Indices of the faces that are visible in the photo and whose centre falls inside `region`."""
        c = mesh.triangles_center
        uv, _ = self.project(c)
        h, w = region.shape
        col, row = np.round(uv[:, 0]).astype(int), np.round(uv[:, 1]).astype(int)
        inside = (col >= 0) & (col < w) & (row >= 0) & (row < h)
        hit = np.zeros(len(c), bool)
        hit[inside] = region[row[inside], col[inside]]
        facing = mesh.face_normals @ self.view_dir > min_facing
        cand = np.nonzero(hit & facing)[0]
        if not len(cand):
            return cand
        if ref is None:
            ref, _ = J.sample_surface(mesh, 200_000, 3)
        return cand[self.visible(c[cand], tol, ref=ref)]


def _box(pts_cam: np.ndarray, mask: np.ndarray) -> tuple:
    x, y = pts_cam[:, 0], pts_cam[:, 1]
    ys, xs = np.nonzero(mask)
    h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    span = max(np.ptp(x), np.ptp(y)) or 1.0
    s = max(h, w) / span
    return (s, (x.max() + x.min()) / 2, (y.max() + y.min()) / 2, (xs.max() + xs.min() + 1) / 2,
            (ys.max() + ys.min() + 1) / 2)


def _sil_iou(pts_c: np.ndarray, view: tuple, target: np.ndarray, res: int) -> float:
    p = pts_c @ J.view_rotation(*view).T
    k = 2 * res
    x, y = p[:, 0], p[:, 1]
    span = max(np.ptp(x), np.ptp(y)) or 1.0
    ij = np.floor(np.stack([(x - x.min()) / span, (y.max() - y) / span], 1) * (k - 1)).astype(int)
    m = np.zeros((k, k), bool)
    m[ij[:, 1], ij[:, 0]] = True
    m = ndimage.binary_closing(m, iterations=2)
    d = J._mask_desc(m, res)
    return float((d & target).sum() / max(1, (d | target).sum()))


def photo_mask(rgb: np.ndarray, alpha: np.ndarray | None = None) -> np.ndarray:
    return J.object_mask(rgb, alpha)


def _refine_coarse(pc, view, target):
    sub = pc[:: max(1, len(pc) // 30000)]
    iou = _sil_iou(sub, view, target, REFINE_RES)
    for step in REFINE_STEPS:
        improved = True
        while improved:
            improved = False
            for d in [(a, b, r) for a in (-step, 0, step) for b in (-step, 0, step) for r in (-step, 0, step)]:
                v = (view[0] + d[0], max(-89.0, min(89.0, view[1] + d[1])), view[2] + d[2])
                s = _sil_iou(sub, v, target, REFINE_RES)
                if s > iou + 1e-4:
                    view, iou, improved = v, s, True
    return view, iou


def _refine_fine(pose, pts):
    sub = pts[:: max(1, len(pts) // 40000)]
    best = _photo_iou(pose, sub)
    for step in FINE_STEPS:
        improved = True
        while improved:
            improved = False
            v0 = pose.view
            for d in [(a, b, r) for a in (-step, 0, step) for b in (-step, 0, step) for r in (-step, 0, step)]:
                if d == (0, 0, 0):
                    continue
                pose.view = (v0[0] + d[0], max(-89.0, min(89.0, v0[1] + d[1])), v0[2] + d[2])
                pose._box = _box(pose.camera(pts), pose.mask)
                s = _photo_iou(pose, sub)
                if s > best + 1e-5:
                    best, improved, v0 = s, True, pose.view
            pose.view = v0
            pose._box = _box(pose.camera(pts), pose.mask)
    pose.photo_iou = round(float(best), 4)
    return pose


def _rot_angle(A: np.ndarray, B: np.ndarray) -> float:
    return math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(A @ B.T) - 1) / 2))))


def _gray_edges(img: np.ndarray) -> np.ndarray:
    g = ndimage.gaussian_filter(img, 1.0)
    return np.hypot(ndimage.sobel(g, 0), ndimage.sobel(g, 1))


def edge_score(pose: PhotoPose, rgb: np.ndarray, pts: np.ndarray, nrm: np.ndarray, scale: int = 2) -> float:
    """Agreement of the photo's interior edges with the mesh's at this pose: correlation of the edge maps of the
    photo's luminance and of a normal-shaded render, inside the eroded object mask. Silhouettes cannot tell a
    pose from its mirror on a near-symmetric outline; the interior (eye sockets, ridges, creases) can."""
    h, w = pose.mask.shape
    hs, ws = (h + scale - 1) // scale, (w + scale - 1) // scale
    uv, z = pose.project(pts)
    c = np.floor(uv / scale).astype(int)
    ok = (c[:, 0] >= 0) & (c[:, 0] < ws) & (c[:, 1] >= 0) & (c[:, 1] < hs)
    buf, _ = J._zbuffer(c[ok, 0], c[ok, 1], z[ok], max(hs, ws))
    buf = buf[:hs, :ws]
    idx = np.nonzero(ok)[0]
    have = buf >= 0
    n_cam = nrm @ pose.R.T
    light = np.array([-0.4, 0.6, 0.7])
    light /= np.linalg.norm(light)
    shade = np.zeros((hs, ws))
    shade[have] = np.abs(n_cam[idx[buf[have]]]) @ np.abs(light)
    lum = rgb[::scale, ::scale][:hs, :ws].mean(-1)
    inner = ndimage.binary_erosion(pose.mask[::scale, ::scale][:hs, :ws], iterations=3) & have
    if inner.sum() < 100:
        return 0.0
    a, b = _gray_edges(shade)[inner], _gray_edges(lum)[inner]
    a, b = a - a.mean(), b - b.mean()
    return float((a @ b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


EDGE_STEPS = (2.0, 1.0)  # degrees: how far round a candidate its interior edges are looked for


def _edges_near(pose: PhotoPose, rgb: np.ndarray, pts: np.ndarray, dense: tuple) -> float:
    """`edge_score` at its best within a few degrees of the pose. Interior edges blur out a few degrees off, and the
    outline leaves a pose that far off: scored where it lies, the right pose can lose to a wrong one. The pose itself
    stays where its outline put it."""
    import copy
    dense = tuple(a[::2] for a in dense)        # every second point: half the time, and the right pose still leads
    best, view = edge_score(pose, rgb, *dense), pose.view
    for step in EDGE_STEPS:
        improved = True
        while improved:
            improved = False
            for axis, sign in [(a, s) for a in range(3) for s in (1, -1)]:
                near = copy.copy(pose)
                near.view = tuple(v + sign * step * (k == axis) for k, v in enumerate(view))
                near._box = _box(near.camera(pts), near.mask)
                score = edge_score(near, rgb, *dense)
                if score > best + 1e-3:
                    best, view, improved = score, near.view, True
                    break
    return best


POSE_ROLLS = list(range(-90, 91, 15))  # wider than judge.SIL_ROLLS: customer photos are not always upright


def _bank(pc: np.ndarray, res: int = 64) -> tuple[np.ndarray, list]:
    """judge.silhouette_bank over judge.SIL_VIEWS with POSE_ROLLS."""
    sub = pc[:: max(1, len(pc) // 60000)]
    descs, params = [], []
    k = 2 * res
    for az, el in J.SIL_VIEWS:
        p = sub @ J.view_rotation(az, el).T
        for rl in POSE_ROLLS:
            c, s_ = math.cos(math.radians(rl)), math.sin(math.radians(rl))
            x = c * p[:, 0] - s_ * p[:, 1]
            y = s_ * p[:, 0] + c * p[:, 1]
            span = max(np.ptp(x), np.ptp(y)) or 1.0
            ij = np.floor(np.stack([(x - x.min()) / span, (y.max() - y) / span], 1) * (k - 1)).astype(int)
            m = np.zeros((k, k), bool)
            m[ij[:, 1], ij[:, 0]] = True
            m = ndimage.binary_closing(m, iterations=2)
            descs.append(J._mask_desc(m, res))
            params.append((az, el, rl))
    return np.stack(descs), params


def _partners(view: tuple):
    """The views whose outline may pass for this one's, on a piece near its own image: turned half round about one of
    its axes, or mirrored in one of its planes and seen from behind (without perspective the depth does not show)."""
    R = J.view_rotation(*view)
    behind = np.diag((1.0, 1.0, -1.0))
    for axis in range(3):
        mirror = np.eye(3)
        mirror[axis, axis] = -1.0
        for M in (R @ -mirror, behind @ R @ mirror):
            az = math.degrees(math.atan2(M[2, 0], M[2, 2]))
            el = max(-89.0, min(89.0, math.degrees(math.asin(max(-1.0, min(1.0, M[2, 1]))))))
            flat = M @ J.view_rotation(az, el).T
            yield az, el, math.degrees(math.atan2(flat[1, 0], flat[0, 0]))


def fit_pose(mesh: trimesh.Trimesh, rgb: np.ndarray, alpha: np.ndarray | None = None,
             mask: np.ndarray | None = None, refine: bool = True, seed: int = 0, candidates: int = 6) -> PhotoPose:
    """The judge's photo-matched pose (judge.silhouette_match over judge.canonical_frame), refined by a local
    search over (az, el, roll) and, among the distinct silhouette matches that fit about as well, the one whose
    interior edges agree best with the photo's (`_edges_near`). The partners of the good ones (`_partners`) are tried
    too: which of a pose and its mirror the outline picks is luck of the sample points."""
    pts, nrm = J.sample_surface(mesh, 60_000, seed)
    feats_ring = J.find_bore(pts)
    bore = feats_ring if J.classify_bore(pts, feats_ring).startswith("ring") else None
    F = J.canonical_frame(pts, bore)
    c = bore["center"] if bore is not None else pts.mean(0)
    pc = (pts - c) @ F.T
    mask = photo_mask(rgb, alpha) if mask is None else mask
    descs, params = _bank(pc)
    t = J._mask_desc(mask, descs.shape[1])
    ious = (descs & t).sum((1, 2)) / np.maximum((descs | t).sum((1, 2)), 1)
    order = np.argsort(-ious)
    picks = []
    for i in order:
        if ious[i] < ious[order[0]] - 0.08 or len(picks) >= (candidates if refine else 1):
            break
        Rv = J.view_rotation(*params[i])
        if all(_rot_angle(Rv, J.view_rotation(*params[j])) > 25 for j in picks):
            picks.append(i)
    fine = J._mask_desc(mask, REFINE_RES)

    def settle(view: tuple, iou: float) -> PhotoPose:
        if refine:
            view, iou = _refine_coarse(pc, view, fine)
        pose = PhotoPose(frame=F, centre=c, view=tuple(float(v) for v in view), iou=round(float(iou), 4),
                         mask=mask, is_ring=bore is not None, bore=bore)
        pose._box = _box(pose.camera(pts), mask)
        if refine:
            _refine_fine(pose, pts)
        return pose

    poses = [settle(tuple(params[i]), float(ious[i])) for i in picks]
    if refine:
        top = max(p.photo_iou for p in poses)
        for p in [p for p in poses if p.photo_iou >= top - 0.03]:
            for view in _partners(p.view):
                Rv = J.view_rotation(*view)
                if any(_rot_angle(Rv, J.view_rotation(*q.view)) <= 25 for q in poses):
                    continue
                iou = _sil_iou(pc[:: max(1, len(pc) // 30000)], view, fine, REFINE_RES)
                if iou >= ious[order[0]] - 0.08:
                    poses.append(settle(view, iou))
    dense = None
    if len(poses) == 1:
        return poses[0]
    best_iou = max(p.photo_iou for p in poses)
    if dense is None:
        dense = J.sample_surface(mesh, 300_000, seed + 1)
    scored = {}
    for p in poses:
        if p.photo_iou >= best_iou - 0.03:
            if p.view not in scored:        # two picks often settle on one view
                scored[p.view] = _edges_near(p, rgb, pts, dense)
            p.edge = scored[p.view]
        else:
            p.edge = -1.0
    best = max(poses, key=lambda p: (p.edge, p.photo_iou))
    best.alternatives = [{"view": p.view, "photo_iou": p.photo_iou, "edge": round(p.edge, 4)} for p in poses]
    return best


def pose_at(pose: PhotoPose, mesh: trimesh.Trimesh, view: tuple, seed: int = 0) -> PhotoPose:
    """The same frame, photo and pixel map at another (az, el, roll): one of `pose.alternatives`."""
    import copy
    pts, _ = J.sample_surface(mesh, 60_000, seed)
    p = copy.copy(pose)
    p.view = tuple(float(v) for v in view)
    p._box = _box(p.camera(pts), p.mask)
    p.alternatives = []
    alt = next((a for a in pose.alternatives if tuple(a["view"]) == tuple(view)), {})
    p.photo_iou, p.edge = alt.get("photo_iou"), alt.get("edge")
    return p


def mesh_iou(pose: PhotoPose, mesh: trimesh.Trimesh, scale: int = 2, n: int = 120_000) -> float:
    """Silhouette IoU of another mesh (a completed candidate in the same frame) against the photo, at this pose
    and with this pose's pixel map, so only what the candidate adds or removes changes the score."""
    # ≥ 3 samples per pixel of the grid, or the rasterised outline has holes
    n = int(np.clip(3 * mesh.area * (pose.px_per_mm / scale) ** 2, n, 3_000_000))
    pts, _ = J.sample_surface(mesh, n, 23)
    return _photo_iou(pose, pts, scale)


def _photo_iou(pose: PhotoPose, pts: np.ndarray, scale: int = 4) -> float:
    """IoU of the projected mesh and the photo mask at 1/scale of the photo's resolution."""
    h, w = pose.mask.shape
    hs, ws = (h + scale - 1) // scale, (w + scale - 1) // scale
    uv, _ = pose.project(pts)
    c = np.floor(uv / scale).astype(int)
    ok = (c[:, 0] >= 0) & (c[:, 0] < ws) & (c[:, 1] >= 0) & (c[:, 1] < hs)
    m = np.zeros((hs, ws), bool)
    m[c[ok, 1], c[ok, 0]] = True
    m = ndimage.binary_closing(m, iterations=2) | m
    t = pose.mask[::scale, ::scale][:hs, :ws]
    return float((m & t).sum() / max(1, (m | t).sum()))


def load_photo(path) -> tuple[np.ndarray, np.ndarray | None]:
    return J.load_rgb(str(path))
