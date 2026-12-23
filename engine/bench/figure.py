"""A figure read from one photo: its camera, where each landmark sits in mm, and its inner lines against the photo's.

    cam = ring_from_rims(mask, 17.35, near, far, row)[0]     # when the outline alone cannot give the camera
    elbow = place(cam, (515, 258), y=4.6)                    # one known coordinate turns a pixel into a point
    head = pose(cam, HEAD_POINTS, PHOTO_PX)                  # a head modelled on its own, set where the photo has it
    line = on_surface(cam, work, brow_px)                    # a line of the photo laid on the clay, ready to be carved
    rep = compare_lines(photo, cam, metal, TRACED)           # mm between the photo's inner lines and the build's

An outline can match while the face is on the wrong side of the head: `bench.look` compares outlines, this compares what
lies inside them.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from . import camera, forms
from .trace import Finger, _photo

WALL_MM = 1.0                # a cast shank's floor (castability.py, shank)
LENS_MM = (100, 150, 220)    # distances tried: one photo hardly tells them apart, so none is allowed to run away
RAY_STEP = 0.05              # mm between tests along a ray; the crossing is then halved down to a micrometre
SEE_BATCH = 2_000_000        # surface samples drawn at once
SURFACE_PX = 0.7             # a surface sample at least every so many photo pixels, so that the picture has no holes
FOLD_DEG = 32.0              # two neighbouring pixels whose surfaces differ by this much stand on an inner line
STEP_MM = 0.25               # ... or whose depths differ by this much


# ---------------------------------------------------------------- the camera from the finger hole's two rims

def _harmonics(a, th) -> np.ndarray:
    return a[0] + a[1] * np.cos(th) + a[2] * np.cos(2 * th)


def _row_points(q, n: int) -> np.ndarray:
    """n stones across a domed band: q = angle from the head, radius at the middle, dome radius, pitch."""
    a = (np.arange(n) - (n - 1) / 2) * q[3] / q[2]
    r = q[1] - q[2] * (1 - np.cos(a))
    return np.stack([r * np.sin(q[0]), q[2] * np.sin(a), r * np.cos(q[0])], 1)


def _miss(cam, line, px) -> np.ndarray:
    """Signed px from each traced pixel to the drawn line."""
    u = cam.project(line)[0]
    t = np.gradient(u, axis=0)
    n = np.stack([-t[:, 1], t[:, 0]], 1) / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    d = px[:, None] - u[None]
    i = (d ** 2).sum(-1).argmin(1)
    return (d[np.arange(len(px)), i] * n[i]).sum(1)


def ring_from_rims(mask: np.ndarray, bore_mm: float, near_px, far_px, row_px=()) -> list:
    """The camera of a ring whose outline a figure hides. mask: the piece (camera.photo_mask); near_px: points traced on the
    finger hole's rim at the end that faces the lens; far_px: on the other rim; row_px: the middles of equal stones set
    across the band, from one edge to the other (they fix the ring's middle and its turn). The band is at least WALL_MM
    thick and lies inside the outline. +Y points at the lens, +Z at the widest place of the band. Returns the cameras
    found, best first; `overlap` stays None, `band['rim_px']` is the mean miss."""
    from scipy.optimize import least_squares
    near, far, row = (np.asarray(q, float).reshape(-1, 2) for q in (near_px, far_px, row_px))
    if len(near) < 6 or len(far) < 5:
        raise ValueError(f'{len(near)} near and {len(far)} far rim points: at least 6 and 5 are needed')
    mask = ndi.binary_fill_holes(mask)
    size, outside = mask.shape[::-1], ndi.distance_transform_edt(~mask)
    r, th = bore_mm / 2, np.linspace(0, 2 * np.pi, 361)
    rim = np.stack([r * np.sin(th), 0 * th, r * np.cos(th)], 1)
    c0 = np.concatenate([near, far]).mean(0)
    scale = np.ptp(near, 0).max() / bore_mm

    def make(p, dist):
        return camera.Camera(camera._rotation(p[0], p[1], p[2]), dist, p[3] * dist, p[4], p[5], *size)

    def miss(p, dist):
        cam, w = make(p, dist), _harmonics(p[6:9], th)[:, None] * [0, 1, 0]
        out = [_miss(cam, rim + w, near), _miss(cam, rim - w, far)]
        if len(row):
            out.append((cam.project(_row_points(p[9:], len(row)))[0] - row).ravel())
        wall = np.concatenate([rim * (r + WALL_MM) / r + side * w for side in (1, -1)])[::8]
        out.append(ndi.map_coordinates(outside, cam.project(wall)[0][:, ::-1].T, order=1, mode='nearest') / 2)
        return np.concatenate([*out, [p[8], (p[11] - 8) / 6]])
    found = []
    low, high = [.2, -7, -7, scale / 2, *(c0 - 200), 1, 0, -.6, .2, r, 3, .8], [1.45, 7, 7, scale * 2, *(c0 + 200), 7, 3, .6, 2.6, r + 4, 40, 4]
    for dist in LENS_MM:
        for turn in np.radians(range(0, 360, 45)):
            for lean in np.radians([-20, 160]):
                p0 = [.95, lean, turn, scale, *c0, 3, 1, 0, 1, r + 2, 8, 1.8]
                s = least_squares(miss, p0, args=(dist,), bounds=(low, high), loss='soft_l1', max_nfev=120,
                                  x_scale=np.maximum(np.abs(p0), .1))
                found.append((s.cost, dist, s.x))
    found.sort(key=lambda q: q[0])
    out = []
    for _, dist, p in found:
        cam = make(p, dist)
        if all(np.linalg.norm(cam.rot - o.rot) > .1 for o in out):
            band = dict(rim_px=round(float(np.abs(miss(p, dist)[:len(near) + len(far)]).mean()), 2),
                        half_width_mm=p[6:9].round(3).tolist(), row=p[9:].round(3).tolist() if len(row) else None)
            out.append(camera.Camera(cam.rot, dist, cam.focal, cam.cx, cam.cy, *size, None, band))
    return out


# ---------------------------------------------------------------- landmarks

def place(cam, pixel, **known) -> np.ndarray:
    """The point on a pixel's line of sight at one known coordinate: x=, y=, z= (mm) or r= (mm from the finger's axis,
    the side towards the lens)."""
    if len(known) != 1 or next(iter(known)) not in ('x', 'y', 'z', 'r'):
        raise ValueError(f'give exactly one of x, y, z, r, not {sorted(known)}')
    (axis, value), = known.items()
    o, d = cam.rays(np.asarray(pixel, float))
    if axis == 'r':
        p = Finger(value).hit(o, d[None])[0]
        if not np.isfinite(p).all():
            raise ValueError(f'pixel {tuple(pixel)} passes the cylinder of radius {value} mm')
        return p
    k = 'xyz'.index(axis)
    if abs(d[k]) < 1e-3:
        raise ValueError(f'pixel {tuple(pixel)} is seen along {axis}: give another coordinate')
    return o + d * (value - o[k]) / d[k]


@dataclass(frozen=True)
class Pose:
    """Where a part modelled on its own stands: point = origin + scale * local @ axes (rows: its own x, y, z)."""
    origin: np.ndarray
    axes: np.ndarray
    scale: float
    miss_px: dict

    def __call__(self, local) -> np.ndarray:
        return self.origin + self.scale * np.asarray(local, float) @ self.axes


def pose(cam, model: dict, pixels: dict, near, scale=(0.5, 4.0), start=(0.0, 0.0, 0.0), hold: float = 0.2) -> Pose:
    """Turn, size and place of a part from named landmarks: `model` in its own coordinates, `pixels` on the photo.
    near: the part's origin as a point in mm that you believe (`place`), held weakly (`hold` px per 0.1 mm), because one
    photo cannot tell a small near head from a large far one. start: first turn, degrees about x, y, z."""
    from scipy.optimize import least_squares
    from scipy.spatial.transform import Rotation
    names = sorted(set(model) & set(pixels))
    if len(names) < 5:
        raise ValueError(f'5 landmarks at least, found {names}')
    m, px = np.array([model[n] for n in names], float), np.array([pixels[n] for n in names], float)

    def at(q):
        return q[3:6], Rotation.from_rotvec(q[:3]).as_matrix(), q[6]

    def miss(q):
        o, a, s = at(q)
        return np.concatenate([(cam.project(o + s * m @ a)[0] - px).ravel(), 10 * hold * (o - near)])
    q0 = np.r_[Rotation.from_euler('xyz', start, degrees=True).as_rotvec(), near, np.mean(scale)]
    s = least_squares(miss, q0, bounds=(np.r_[[-7.] * 3, [-40.] * 3, scale[0]], np.r_[[7.] * 3, [40.] * 3, scale[1]]),
                      loss='soft_l1', f_scale=3)
    o, a, k = at(s.x)
    d = np.linalg.norm(cam.project(o + k * m @ a)[0] - px, axis=1)
    return Pose(o, a, float(k), {n: round(float(v), 1) for n, v in zip(names, d)})


def on_surface(cam, work, pixels, lift: float = 0.0, beside: bool = False,
               reach: float = 40.0) -> np.ndarray:
    """Where the lines of sight of `pixels` first meet the clay (a list of forms.Stroke), or come `lift` mm near it: the
    middle of a toe that lies on a band. beside: a line of sight that passes by takes its nearest point to the clay (a toe
    that hangs over the band's far edge); otherwise that raises."""
    px = np.atleast_2d(np.asarray(pixels, float))
    o, d = cam.rays(px)
    t = np.arange(cam.dist - reach / 2, cam.dist + reach / 2, RAY_STEP)
    p = o + d[:, None] * t[None, :, None]
    f = forms.distance(work, p.reshape(-1, 3)).reshape(p.shape[:2]) - lift
    hit, meets = (f < 0).argmax(1), (f < 0).any(1)
    if not beside and not meets.all():
        raise ValueError(f'these pixels pass beside the clay: {px[~meets].astype(int).tolist()}')
    a, b = t[np.maximum(hit - 1, 0)], t[hit]
    for _ in range(16):
        c = (a + b) / 2
        inside = forms.distance(work, o + d * c[:, None]) < lift
        a, b = np.where(inside, a, c), np.where(inside, c, b)
    return o + d * np.where(meets, b, t[f.argmin(1)])[:, None]


def through(cam, polygon_px, box) -> forms.Shape:
    """What lies behind an outline of the photo, as a form: cut with it, an opening has the photo's own outline. box: the
    part of the piece it may cut (mm), so that it goes through the near wall and not through the far one."""
    poly = np.asarray(polygon_px, float)
    if len(poly) < 3:
        raise ValueError(f'an opening needs three corners, got {len(poly)}')
    a, e = poly, np.roll(poly, -1, 0) - poly
    lo, hi = np.asarray(box, float)

    def of(p):
        u, z = cam.project(p)
        w = u[:, None] - a
        t = np.clip((w * e).sum(-1) / (e ** 2).sum(-1), 0, 1)
        away = np.linalg.norm(w - t[..., None] * e, axis=-1).min(1)
        up = (a[:, 1] > u[:, None, 1]) != (np.roll(a, -1, 0)[:, 1] > u[:, None, 1])
        cross = w[..., 0] < w[..., 1] * e[:, 0] / np.where(e[:, 1] == 0, 1e-9, e[:, 1])
        inside = (up & cross).sum(1) % 2 == 1
        flat = np.where(inside, -away, away) * (cam.dist - z) / cam.focal
        return np.maximum(flat, np.maximum(lo - p, p - hi).max(1))
    return forms.Shape(of, np.stack([lo, hi]))


# ---------------------------------------------------------------- what the lens sees of the build

@dataclass(frozen=True)
class Seen:
    """The build as the photo's lens sees it, at `k` times the photo's size: depth (mm, NaN: nothing), normals."""
    depth: np.ndarray
    normal: np.ndarray
    k: float

    def shaded(self) -> Image.Image:
        """A quick grey look, lit from the lens's upper left, without Blender."""
        n, on = self.normal, np.isfinite(self.depth)
        light = np.array([-.45, .65, .61])
        v = 60 + 150 * np.clip(n @ light, 0, 1) + 60 * np.clip(n[..., 2], 0, 1) ** 8
        return Image.fromarray(np.where(on, v, 255).clip(0, 255).astype(np.uint8))

    def lines(self) -> np.ndarray:
        """Inner lines: folds and steps of the surface that the lens sees, its outline included."""
        on, out = np.isfinite(self.depth), np.zeros(self.depth.shape, bool)
        z = np.where(on, self.depth, -1e3)
        limit = np.cos(np.radians(FOLD_DEG))
        for ax in (0, 1):
            a, b = (np.moveaxis(q, ax, 0) for q in (z, self.normal))
            jump = np.abs(a[2:] - a[:-2]) > STEP_MM * 2
            fold = ((b[2:] * b[:-2]).sum(-1) < limit) & (a[2:] > -900) & (a[:-2] > -900)
            np.moveaxis(out, ax, 0)[1:-1] |= jump | fold
        return out


def see(cam, mesh: trimesh.Trimesh, k: float = 2.0) -> Seen:
    """Depth and normals from the photo's camera, by drawing a dense cloud of surface points (no Blender, seconds)."""
    shape = (round(cam.height * k), round(cam.width * k))
    gap = SURFACE_PX / (cam.px_per_mm * k)
    tri, n = mesh.triangles, mesh.face_normals @ cam.rot.T
    facing = n[:, 2] > -0.05
    tri, n = tri[facing], n[facing]
    m = np.ceil(np.linalg.norm(np.roll(tri, 1, 1) - tri, axis=2).max(1) / gap).astype(int).clip(1, 400)
    depth, best = np.full(shape[0] * shape[1], -np.inf), np.zeros((shape[0] * shape[1], 3), np.float32)
    for size in np.unique(m):
        a, b = np.meshgrid(np.arange(size) + 1 / 3, np.arange(size) + 1 / 3)
        w = np.stack([a.ravel(), b.ravel()], 1)
        w = np.vstack([w[w.sum(1) < size], (np.stack([a.ravel(), b.ravel()], 1) + 1 / 3)[(a + b).ravel() + 2 / 3 < size]]) / size
        w = np.c_[w, 1 - w.sum(1)]
        of_size = np.flatnonzero(m == size)
        step = max(SEE_BATCH // len(w), 1)
        for part in (of_size[i:i + step] for i in range(0, len(of_size), step)):     # memory: a CAD mesh has big triangles
            p = np.einsum('wk,tkc->twc', w, tri[part]).reshape(-1, 3)
            u, z = cam.project(p)
            ij = np.floor(u * k).astype(int)
            ok = (ij >= 0).all(1) & (ij[:, 0] < shape[1]) & (ij[:, 1] < shape[0])
            flat, z, q = ij[ok, 1] * shape[1] + ij[ok, 0], z[ok], np.repeat(n[part], len(w), 0)[ok]
            order = np.lexsort((z, flat))
            last = np.r_[flat[order][1:] != flat[order][:-1], True] if len(order) else np.zeros(0, bool)
            top = order[last]
            win = z[top] > depth[flat[top]]
            depth[flat[top[win]]], best[flat[top[win]]] = z[top[win]], q[top[win]]
    depth = np.where(np.isfinite(depth), depth, np.nan).reshape(shape)
    return Seen(depth, best.reshape(*shape, 3), k)


def _dense(px, step: float = 1.0) -> np.ndarray:
    px = np.asarray(px, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(px, axis=0), axis=1))]
    t = np.arange(0, s[-1] + step / 2, step)
    return np.stack([np.interp(t, s, px[:, k]) for k in (0, 1)], 1)


def compare_lines(photo, cam, mesh: trimesh.Trimesh, traced: dict, k: float = 2.0) -> dict:
    """For each inner line traced on the photo (name → pixels), how far the nearest line of the build is: mean and 90th
    percentile in mm. 'chance_mm' is the same distance from any pixel of the build: a build covered in lines is near every
    traced line, so `mean_mm` says something only when it is well under it. 'image': build lines blue, traced lines red."""
    seen = see(cam, mesh, k)
    lines = seen.lines()
    if not lines.any():
        raise ValueError('the build shows no line at all from this camera')
    away = ndi.distance_transform_edt(~lines) / (k * cam.px_per_mm)
    out = {}
    for name, px in traced.items():
        q = _dense(px)
        d = ndi.map_coordinates(away, (q * k)[:, ::-1].T, order=1, mode='nearest')
        out[name] = dict(mean_mm=round(float(d.mean()), 3), p90_mm=round(float(np.percentile(d, 90)), 3))
    im = np.asarray(_photo(photo).resize(lines.shape[::-1], Image.BICUBIC)).copy()
    im[lines] = (30, 60, 255)
    im = Image.fromarray(im)
    draw = ImageDraw.Draw(im)
    for px in traced.values():
        draw.line([tuple(v) for v in np.asarray(px, float) * k], fill=(230, 0, 0), width=2)
    worst = max(out, key=lambda n: out[n]['mean_mm'])
    return dict(lines=out, mean_mm=round(float(np.mean([v['mean_mm'] for v in out.values()])), 3), worst=worst, image=im,
                chance_mm=round(float(away[np.isfinite(seen.depth)].mean()), 3))


def landmark_table(cam, built: dict, pixels: dict) -> dict:
    """mm (in the picture's plane) between each landmark of the build and its place on the photo."""
    missing = sorted(set(pixels) - set(built))
    if missing:
        raise ValueError(f'the build has no {missing}')
    return {n: round(float(np.linalg.norm(cam.project(np.asarray(built[n], float))[0] - pixels[n]) / cam.px_per_mm), 3)
            for n in pixels}
