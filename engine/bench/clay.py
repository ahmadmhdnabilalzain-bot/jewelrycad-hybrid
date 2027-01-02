"""Clay on the bench: a generated form fitted to the photo, made mirror-true, carved along lines traced on the photo.

    sketch = load('form.glb')                                      # its own units, open edges and all
    view = look_from(sketch, (0, 0, 1)); picture(sketch.rough, view)       # look at it, read pixels off its ruler
    at = pick(sketch.rough, view, clay_px)                         # places on the clay ...
    pose = fit(sketch, cam, at, photo_px, bore_mm, find_hole(sketch, axis))    # ... and where the photo shows them
    clay = model(sketch, pose, step=.05)                           # mm, piece frame, one distance field
    clay = smooth(clay, part, .15)                                 # melted stones and noise off; part = Ball(centre, radius)
    clay = mirror(clay, find_mirror(clay, part, across), keep=good_side, part=part)
    clay = carve(clay, trace_line(clay, cam, line_px), width=.35, depth=.2, profile='v')
    clay = sharpen(clay, trace_line(clay, cam, edge_px), reach=.6)
    clay = crisp(clay, spikes, reach=.35, spare=(face,))           # a faceted part: all its edges at once
    clay = join(clay, RingBand(bore_mm, width, thickness), fillet=.4)
    metal, report = finish(clay, bore_mm)                          # one closed solid, finger hole cut exactly

Clay is a signed distance field (mm, negative in metal) on a grid, so nothing done to it can open it. It never carries
seats, holes or moving parts: those are exact CAD, cut after `finish`. Every step gives a new Clay; the old one stays.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import cached_property
from pathlib import Path

import manifold3d as m3d
import numba as nb
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

import castability
import repair
import symmetry
from cad import freeform_walls as walls

from . import facets
from .camera import Camera
from .trace import _ruler
from .wires import MAX_CELLS, blend, finger_hole

ROUGH_CELLS = 220            # grid cells along the longest side of the rough clay that is looked at and picked on
MARGIN = 6                   # empty cells round the clay
LEFT_MM = 0.6                # metal left under a cut: designers' skin on figures 0.6 to 0.9 (bench.know "skin figures")
MAX_ASPECT = 1.0             # depth / width of a cut or a ridge that casts: rules_casting_design.csv CD-039
MIN_CELLS_WIDE = 3           # a stroke narrower than this many steps is not drawn by the grid
ENGRAVE_STEP_MM = 0.08
INLAY_GAP_MM = 0.02          # glue gap round an inlaid stone
STEEP = 2                    # grid steps that a crisp drop takes: a steeper one comes out as a saw
JUMP_MM = 0.5                # neighbouring points of a traced line further apart than this lie on two surfaces
TUNE_PX = 400                # the outlines are compared at this size
MISS_MM = 1.0                # a click further off than this after the fit is a wrong click, or clay of another shape
HOLE_WEIGHT = 10.0           # 0.1 mm off the finger hole costs as much as 1 mm at a click: the hole is ordered, not seen
LUMPS = 0.5                  # percent of the hole's rim that may reach further in: noise that the exact cut takes away
THICKER = 0.004              # another axis is taken only if the finger through it is this much thicker
TILT_DEG = 14                # how far from the axis read off the walls a thicker finger is looked for
HOLE_SKIN = 0.2              # mm that `true_hole` leaves inside the finger hole, so that the exact cut is seen all round
HOLE_WAVES = 3               # a hole is made round over the whole turn (off centre, oval, three-cornered): shorter bumps are detail,
                             # and following them would put a wobble on the shank's outside
MIN_EDGE_DEG = 15.0          # flanks closer to one plane than this have no edge between them
FLATS_NEAR = 48              # flats that a facet of the skin may choose from (`crisp`)
FLAT_COS = 0.985             # skin turned further than 10 degrees from a flat is not part of it
FLAT_OFF = 0.25              # nor is skin that lies this share of `reach` off its plane
FLAT_SHARE = 0.85            # of the discs round one of a flat's own, how many must be on it too
NO_FLAT = 1.6                # skin further from every flat than this (1 = `reach` off it, or square to it) is left alone
HOLD = 0.02                  # what keeps a corner from sliding along its flats
ASIDE = (.013, .009, .017)   # steps the grid moves before a changed skin is read again: no ray may run through a corner
SIMPLIFY_MM = 0.0002         # facets merged on the finished mesh; more makes facets over 0.1 mm, which `sign_off` refuses
PATCH_DEEP = 1.0             # mm in front of and behind the skin seen that belong to a patch
PATCH_PAD = 20               # px round a patch's outline
PROFILES = ('round', 'v', 'flat', 'step')


# ---------------------------------------------------------------- the clay

@dataclass(frozen=True)
class Clay:
    field: np.ndarray        # float32, mm to the surface, negative in metal
    lo: np.ndarray           # place of field[0, 0, 0]
    step: float
    edges: tuple = ()        # (places along a cut edge, mm from them that the cut reaches): later smoothing leaves them

    @property
    def bounds(self) -> np.ndarray:
        return np.stack([self.lo, self.lo + (np.array(self.field.shape) - 1) * self.step])

    def distance(self, points) -> np.ndarray:
        p = np.asarray(points, float)
        q = np.clip(p, *self.bounds)                 # past the grid: on to its edge, and from there
        i = np.moveaxis((q - self.lo) / self.step, -1, 0)
        return ndimage.map_coordinates(self.field, i, order=1, mode='nearest') + np.linalg.norm(p - q, axis=-1)

    def normal(self, points) -> np.ndarray:
        """Outward unit normals, read over one step each way."""
        p = np.asarray(points, float)
        g = np.stack([self.distance(p + e) - self.distance(p - e) for e in np.eye(3) * self.step], -1)
        return _unit(g)

    def mesh(self) -> trimesh.Trimesh:
        """Its skin, every loose bit included."""
        from skimage.measure import marching_cubes
        tiny = 1e-3 * self.step       # a surface through a grid point makes slivers that weld into bare edges
        v, f, _, _ = marching_cubes(np.where(np.abs(self.field) < tiny, np.float32(tiny), self.field), 0,
                                    spacing=(self.step,) * 3)
        return trimesh.Trimesh(v + self.lo, f, process=False)


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


@dataclass(frozen=True)
class Sketch:
    """A generated form as it came, in its own units."""
    mesh: trimesh.Trimesh

    @cached_property
    def rough(self) -> Clay:
        """Coarse clay in the sketch's units: to look at and to pick places on."""
        return _from_mesh(self.mesh, float(self.mesh.extents.max()) / ROUGH_CELLS, None)


def load(path) -> Sketch:
    mesh = repair.load_mesh(Path(path))
    mesh.merge_vertices(merge_tex=True, merge_norm=True)
    return Sketch(trimesh.Trimesh(mesh.vertices, mesh.faces, process=False))


@dataclass(frozen=True)
class _Grid:
    """What the kernels of cad/freeform_walls.py ask of a grid."""
    lo: np.ndarray
    pitch: float
    shape: tuple[int, int, int]


def _grid(bounds: np.ndarray, step: float) -> _Grid:
    shape = tuple(int(n) for n in np.ceil(np.ptp(bounds, axis=0) / step).astype(int) + 2 * MARGIN + 1)
    if np.prod(shape, dtype=float) > MAX_CELLS:
        raise ValueError(f'{np.prod(shape, dtype=float):,.0f} grid cells, {MAX_CELLS:,} fit: use a step larger than {step} mm, '
                         'or give `box` round the sculpted part only and build the rest in CAD')
    off_edges = step * np.array([.000271, .000123, .000234])       # no grid line runs along an edge of the mesh
    return _Grid(bounds[0] - MARGIN * step + off_edges, step, shape)


def _field(mesh: trimesh.Trimesh, g: _Grid) -> np.ndarray:
    """The mesh as a field: rays vote on what is inside, so open edges and crossing shells do no harm; closed hollows are
    filled, they cannot be cast."""
    inside = _inside(mesh, g)
    walls._fill_voids(inside)
    if not inside.any():
        raise ValueError('the mesh encloses no metal here: it is an open sheet, or `box` misses it')
    tri = np.ascontiguousarray(mesh.triangles, dtype=float)
    near = walls._near_distance(tri, np.array(mesh.face_normals), g.lo, g.pitch, g.shape, 1.5 * g.pitch)
    return walls._signed(inside, near, g.pitch)


def _inside(mesh: trimesh.Trimesh, g: _Grid) -> np.ndarray:
    """walls._inside for a grid that may hold only a part of the mesh: its kernel writes past a grid that the mesh sticks
    out of sideways, so for each direction of rays the mesh is cut to the grid's width across them."""
    lo, hi = g.lo + g.pitch / 2, g.lo + (np.array(g.shape) - 1.5) * g.pitch
    votes = np.zeros(g.shape, np.uint8)
    for axis in range(3):
        part = mesh
        for k in {0, 1, 2} - {axis}:
            for origin, way in ((lo, 1), (hi, -1)):
                if (way * (part.vertices[:, k] - origin[k])).min() < 0:
                    part = trimesh.intersections.slice_mesh_plane(part, way * np.eye(3)[k], origin)
                if not len(part.faces):
                    raise ValueError('`box` misses the mesh: give its corners in the piece\'s mm')
        count = np.zeros(g.shape, np.int8)
        walls._count_crossings(np.ascontiguousarray(part.triangles, dtype=float), g.lo, g.pitch, g.shape, axis, count)
        lines = np.zeros(count.swapaxes(0, axis).shape, np.uint8)
        walls._add_votes(np.ascontiguousarray(count.swapaxes(0, axis)), lines)
        votes += lines.swapaxes(0, axis)
    return votes >= walls.INSIDE_VOTES


def _from_mesh(mesh: trimesh.Trimesh, step: float, box) -> Clay:
    mesh = trimesh.Trimesh(mesh.vertices, mesh.faces, process=False)
    mesh.update_faces(mesh.area_faces > 1e-14 * mesh.extents.max() ** 2)
    g = _grid(np.asarray(mesh.bounds if box is None else box, float), step)
    if box is None:
        return Clay(_field(mesh, g), g.lo, step)
    field = _field(mesh, g)
    ends = [np.minimum(np.arange(n), np.arange(n)[::-1]) - MARGIN for n in g.shape]     # the cut faces of the box
    for axis, cells in enumerate(ends):
        wall = (-cells * step).astype(np.float32)
        np.maximum(field, wall.reshape([-1 if k == axis else 1 for k in range(3)]), out=field)
    return Clay(field, g.lo, step)


# ---------------------------------------------------------------- looking and picking

@nb.njit(cache=True, parallel=True)
def _march(field, lo, step, origins, dirs):
    """Distance along each ray to the first metal, NaN where it passes."""
    n = np.array(field.shape)
    out = np.full(len(dirs), np.nan)
    for r in nb.prange(len(dirs)):
        o, d = (origins[r] - lo) / step, dirs[r]
        a, b = 0.0, np.inf
        for k in range(3):
            if abs(d[k]) < 1e-12:
                if o[k] < 0 or o[k] > n[k] - 1:
                    b = -1.0
                continue
            u, v = -o[k] / d[k], (n[k] - 1 - o[k]) / d[k]
            a, b = max(a, min(u, v)), min(b, max(u, v))
        t, before, last = a, 0.0, a
        while t < b:
            i, j, k = int(o[0] + t * d[0]), int(o[1] + t * d[1]), int(o[2] + t * d[2])
            i, j, k = min(max(i, 0), n[0] - 2), min(max(j, 0), n[1] - 2), min(max(k, 0), n[2] - 2)
            x, y, z = o[0] + t * d[0] - i, o[1] + t * d[1] - j, o[2] + t * d[2] - k
            f = 0.0
            for p in range(2):
                for q in range(2):
                    for s in range(2):
                        f += ((x if p else 1 - x) * (y if q else 1 - y) * (z if s else 1 - z)) * field[i + p, j + q, k + s]
            if f <= 0:
                out[r] = (last + (t - last) * before / (before - f) if before > 0 else t) * step
                break
            before, last = f, t
            t += max(0.35 * f / step, 0.5)       # carved clay changes faster than distance does
    return out


def _hits(clay: Clay, cam: Camera, pixels) -> np.ndarray:
    """Where the photo's pixels meet the clay; NaN where they pass it."""
    lens, d = cam.rays(np.asarray(pixels, float).reshape(-1, 2))
    d = np.ascontiguousarray(d)
    t = _march(clay.field, np.asarray(clay.lo, float), float(clay.step), np.ascontiguousarray(np.broadcast_to(lens, d.shape)), d)
    return lens + d * t[:, None]


def pick(clay: Clay, cam: Camera, pixels) -> np.ndarray:
    """The places on the clay under these pixels of the photo, or of a `picture` taken with the same camera."""
    pixels = np.asarray(pixels, float).reshape(-1, 2)
    p = _hits(clay, cam, pixels)
    lost = ~np.isfinite(p).all(1)
    if lost.any():
        raise ValueError(f'these pixels miss the clay: {pixels[lost].tolist()}; look at `picture` with the same camera, then '
                         'fit the clay better there, or trace inside its outline')
    return p


def look_from(sketch: Sketch, towards, up=(0, 1, 0), size: int = 900) -> Camera:
    """A camera far off in direction `towards` (sketch axes), `up` upwards in the picture, the whole sketch in it."""
    z = _unit(np.asarray(towards, float))
    x = np.cross(up, z)
    if np.linalg.norm(x) < 0.1:
        raise ValueError(f'`up` {up} runs along the direction of view: give another')
    x = _unit(x)
    rot = np.stack([x, np.cross(z, x), z])
    seen = sketch.mesh.vertices @ rot.T
    scale = 0.9 * size / np.ptp(seen[:, :2], axis=0).max()
    dist = 200 * float(sketch.mesh.extents.max())
    middle = (seen.min(0) + seen.max(0)) / 2
    return Camera(rot, dist, scale * dist, size / 2 - middle[0] * scale, size / 2 + middle[1] * scale, size, size)


def picture(clay: Clay, cam: Camera, box=None, scale: float = 1.0, every: int = 100) -> Image.Image:
    """The clay as the camera sees it, lit from the upper left with a weak light from the lower right, and with the photo's own pixel numbers: `trace.zoom` of the
    photo with the same box lies exactly over it. No Blender; about a second."""
    x0, y0, x1, y1 = box or (0, 0, cam.width, cam.height)
    w, h = round((x1 - x0) * scale), round((y1 - y0) * scale)
    u = np.stack(np.meshgrid(x0 + (np.arange(w) + .5) / scale, y0 + (np.arange(h) + .5) / scale), -1).reshape(-1, 2)
    p = _hits(clay, cam, u)
    seen = np.isfinite(p).all(1)
    img = np.full((len(u), 3), (120, 170, 255), float)
    n = clay.normal(p[seen]) @ cam.rot.T
    light = np.clip(n @ _unit(np.array([-.5, .7, .6])), 0, 1)
    fill = np.clip(n @ _unit(np.array([.6, -.5, .6])), 0, 1)
    img[seen] = (40 + 130 * light + 50 * fill + 45 * np.clip(n[:, 2], 0, 1) ** 8)[:, None] * [1, .97, .9]
    im = Image.fromarray(np.clip(img, 0, 255).reshape(h, w, 3).astype(np.uint8))
    lines = [[(m, (m - a) * scale) for m in range(int(-(-a // every) * every), int(b), every)] for a, b in ((x0, x1), (y0, y1))]
    return _ruler(im, *lines, str)


def sheet(photos: dict, clays: dict, cams: dict, box: dict) -> Image.Image:
    """The quick look: one row a view, the photo and then each clay as `picture` draws it, over the same box of photo
    pixels. photos, cams, box: by the view's name; clays: by the column's. Seconds, no mesh and no Blender."""
    rows = [[photos[v].convert('RGB').crop(box[v])] + [picture(c, cams[v], box[v]) for c in clays.values()] for v in photos]
    wide, high = max(r[0].width for r in rows), sum(r[0].height + 30 for r in rows)
    out = Image.new('RGB', ((wide + 10) * (len(clays) + 1) - 10, high), 'white')
    draw, y = ImageDraw.Draw(out), 0
    for view, row in zip(photos, rows):
        for i, (name, im) in enumerate(zip([f'photo, {view}', *clays], row)):
            draw.text((i * (wide + 10) + 4, y + 8), name, fill='black')
            out.paste(im.crop((0, 0, *row[0].size)), (i * (wide + 10), y + 30))
        y += row[0].height + 30
    return out


# ---------------------------------------------------------------- fitting to the photo

@dataclass(frozen=True)
class Pose:
    """Where the sketch stands in the piece: point = scale * rot @ sketch_point + shift."""
    scale: float
    rot: np.ndarray
    shift: np.ndarray
    miss_mm: np.ndarray      # each click, across the line of sight

    def place(self, points) -> np.ndarray:
        return self.scale * np.asarray(points, float) @ self.rot.T + self.shift


@dataclass(frozen=True)
class Hole:
    """The sketch's finger hole, sketch units."""
    centre: np.ndarray
    axis: np.ndarray
    radius: float


def find_hole(sketch: Sketch, axis) -> Hole:
    """The finger hole of a ring's or bangle's sketch. axis: its rough direction (within about 20 degrees), read off a
    `picture`. A split shank is fine, a hole hidden by a solid plate is not."""
    from scipy.optimize import least_squares
    pts, tri = trimesh.sample.sample_surface(sketch.mesh, 60_000, seed=0)
    nrm = sketch.mesh.face_normals[tri]
    z, u, v = symmetry._basis(axis)
    centre, radius = _widest_circle(pts, z)
    size = float(sketch.mesh.extents.max())

    def frame(x):
        return centre + x[2] * u + x[3] * v, _unit(z + x[0] * u + x[1] * v)

    def out_of(x):
        c, a = frame(x)
        r = pts - c
        return r - (r @ a)[:, None] * a

    def past(x, use):
        """How far the normal of each place passes the axis: 0 all round a hole, whatever its section."""
        c, a = frame(x)
        turn = np.cross(a, nrm[use])
        return ((pts[use] - c) * turn).sum(1) / np.linalg.norm(turn, axis=1)
    x = np.zeros(4)
    for band in (.15, .1, .06, .06):
        r = out_of(x)
        far = np.linalg.norm(r, axis=1)
        use = ((r * nrm).sum(1) < -.8 * far) & (far < radius + band * size)
        if use.sum() < 200:
            raise ValueError(f'no finger hole along {np.round(z, 2).tolist()}: give the axis the finger goes through')
        x = least_squares(past, x, args=(use,), loss='soft_l1', f_scale=.005 * size).x
        radius = _widest_circle(pts, frame(x)[1])[1]
    return _thickest_finger(pts, frame(x)[1])


def _thickest_finger(pts: np.ndarray, a: np.ndarray) -> Hole:
    """The hole along `a`, or along an axis near it that lets a clearly thicker finger through: a head or paws that hang
    over one end of the hole tilt the axis read off its walls (8.6 degrees on a hedgehog ring). A hole that widens to its
    ends lets the same finger through over a few degrees: the middle of them is taken."""
    c, radius = _widest_circle(pts, a)
    _, u, v = symmetry._basis(a)
    steps = np.tan(np.radians(np.arange(-TILT_DEG, TILT_DEG + 1, 2)))
    tilts = [x for x in np.stack(np.meshgrid(steps, steps), -1).reshape(-1, 2) if np.linalg.norm(x) <= steps[-1] + 1e-9]
    radii = np.array([_widest_circle(pts, _unit(a + x[0] * u + x[1] * v))[1] for x in tilts])
    if radii.max() < (1 + THICKER) * radius:
        return Hole(c, a, radius)
    x = np.mean([t for t, r in zip(tilts, radii) if r > (1 - THICKER) * radii.max()], axis=0)
    a = _unit(a + x[0] * u + x[1] * v)
    c, radius = _widest_circle(pts, a)
    return Hole(c, a, radius)


def _widest_circle(pts: np.ndarray, z: np.ndarray) -> tuple[np.ndarray, float]:
    """The largest circle across z that no metal enters and that metal surrounds."""
    from scipy.optimize import minimize
    _, u, v = symmetry._basis(z)
    q = np.stack([pts @ u, pts @ v], 1)
    lo, cell = q.min(0), np.ptp(q, axis=0).max() / 300
    n = np.ceil(np.ptp(q, axis=0) / cell).astype(int) + 1
    free = np.ones(n, bool)
    free[tuple(((q - lo) / cell).astype(int).T)] = False
    free = np.pad(free, 1, constant_values=False)       # outside the sketch's own outline no hole is looked for
    room = ndimage.distance_transform_edt(free)
    i = np.array(np.unravel_index(room.argmax(), room.shape))
    c, r = lo + (i - .5) * cell, float(room.max() * cell)
    rim = q[np.abs(np.linalg.norm(q - c, axis=1) - r) < 6 * cell]

    def tight(x):
        return -np.percentile(np.linalg.norm(rim - x, axis=1), LUMPS)
    best = minimize(tight, c, method='Nelder-Mead', options={'initial_simplex': c + cell * np.array([[0, 0], [2, 0], [0, 2]])})
    return best.x[0] * u + best.x[1] * v + (pts @ z).mean() * z, float(-best.fun)


def fit(sketch: Sketch, cam: Camera, clay_points, photo_px, bore_mm: float | None = None, hole: Hole | None = None) -> Pose:
    """The scale and place that bring places on the sketch (`pick`) under the photo's pixels that show them.

    4 clicks or more, spread over the piece and over its depth: tips, corners, inner eye corners. A ring or bangle gives
    `hole` (find_hole) and `bore_mm`: then the scale and the finger axis are exact and the clicks only turn the sketch and
    slide it along the finger. Without them one photo cannot tell large-and-far from small-and-near: the piece's origin is
    taken as the middle of the clicks' depth."""
    from scipy.optimize import least_squares
    p, px = np.asarray(clay_points, float).reshape(-1, 3), np.asarray(photo_px, float).reshape(-1, 2)
    if len(p) != len(px) or len(p) < 4:
        raise ValueError(f'{len(p)} places on the clay for {len(px)} on the photo: give 4 or more, in the same order')
    if (hole is None) != (bore_mm is None):
        raise ValueError('give `hole` and `bore_mm` together: the sketch\'s finger hole and the ordered size')
    mm = cam.px_per_mm
    spread = np.linalg.norm(px - px.mean(0), axis=1).mean() / np.linalg.norm(p - p.mean(0), axis=1).mean() / mm
    start_scale = spread * 1.2 if hole is None else bore_mm / 2 / hole.radius

    def place(x, q):
        return np.exp(x[6]) * q @ Rotation.from_rotvec(x[:3]).as_matrix().T + x[3:6]

    def miss(x):
        q = place(x, p)
        across = (cam.project(q)[0] - px) / mm
        if hole is None:
            return np.append(across.ravel(), (q @ cam.towards_viewer).mean())
        c, a = place(x, hole.centre), Rotation.from_rotvec(x[:3]).apply(hole.axis)
        off = [c[0], c[2], a[0] * bore_mm / 2, a[2] * bore_mm / 2, np.exp(x[6]) * hole.radius - bore_mm / 2]
        return np.append(across.ravel(), HOLE_WEIGHT * np.array(off))
    best = None
    for r in _starts(hole):
        middle = start_scale * p.mean(0) if hole is None else start_scale * hole.centre
        x0 = np.r_[r.as_rotvec(), -r.apply(middle), np.log(start_scale)]
        run = least_squares(miss, x0, loss='soft_l1', f_scale=.3, max_nfev=200)
        best = run if best is None or run.cost < best.cost else best
    x = best.x
    off = np.linalg.norm(cam.project(place(x, p))[0] - px, axis=1) / mm
    if off.max() > MISS_MM:
        worst = int(off.argmax())
        raise ValueError(f'click {worst} at {px[worst].tolist()} lands {off[worst]:.2f} mm off (all: {off.round(2).tolist()}): '
                         'check that it is the same place on the clay; if it is, the clay has another shape there, leave it out '
                         'and pull that part with `bend`')
    return Pose(float(np.exp(x[6])), Rotation.from_rotvec(x[:3]).as_matrix(), x[3:6], off)


def _starts(hole: Hole | None) -> list[Rotation]:
    if hole is None:
        return list(Rotation.create_group('O'))
    out = []
    for way in (1, -1):
        onto, _ = Rotation.align_vectors([[0, way, 0]], [hole.axis])
        out += [Rotation.from_euler('y', a, degrees=True) * onto for a in range(0, 360, 30)]
    return out


def stand(sketch: Sketch, hole: Hole, bore_mm: float, head) -> Pose:
    """The sketch in the piece's frame from its finger hole alone: ordered size, finger axis +Y, `head` (a place on the
    sketch) over +Z. For `find_camera`, where no band can be read off the photo."""
    scale = bore_mm / 2 / hole.radius
    up = np.asarray(head, float) - hole.centre
    up = _unit(up - (up @ hole.axis) * hole.axis)
    rot = np.stack([np.cross(hole.axis, up), hole.axis, up])
    return Pose(scale, rot, -scale * rot @ hole.centre, np.zeros(0))


def find_camera(points_mm, photo_px, size_px) -> tuple[Camera, np.ndarray]:
    """The photo's camera from places in the piece's frame and the pixels that show them, and each click's miss in mm.

    For a photo that `camera.fit_ring` cannot read (open or strongly flared band) and clay that is true to it. 7 clicks or
    more, near and far ones: the clay's errors go into the camera, so a miss over 0.3 mm says that it is not true enough."""
    from scipy.optimize import least_squares
    p, px = np.asarray(points_mm, float).reshape(-1, 3), np.asarray(photo_px, float).reshape(-1, 2)
    if len(p) != len(px) or len(p) < 7:
        raise ValueError(f'{len(p)} places for {len(px)} pixels: a camera needs 7 or more, in the same order')
    size = float(np.linalg.norm(np.ptp(p, axis=0)))
    scale = np.linalg.norm(px - px.mean(0), axis=1).mean() / np.linalg.norm(p - p.mean(0), axis=1).mean()

    def camera(x) -> Camera:
        dist = size * np.exp(x[3])
        return Camera(Rotation.from_rotvec(x[:3]).as_matrix(), dist, dist * scale * np.exp(x[4]), x[5], x[6], *size_px)

    def miss(x):
        return ((camera(x).project(p)[0] - px) / scale).ravel()
    runs = [least_squares(miss, np.r_[r.as_rotvec(), np.log(8), 0, px.mean(0)], loss='soft_l1', f_scale=.3, x_scale=np.r_[np.ones(5), 100, 100],
                          bounds=(np.r_[[-np.inf] * 3, np.log(1.5), -2, [-np.inf] * 2], np.r_[[np.inf] * 3, np.log(100), 2, [np.inf] * 2]))
            for r in Rotation.create_group('O')]
    cam = replace(camera(min(runs, key=lambda r: r.cost).x), marks=len(p),
                  points=tuple((*map(float, a), *map(float, b)) for a, b in zip(p, px)))
    return cam, np.linalg.norm(cam.project(p)[0] - px, axis=1) / cam.px_per_mm


def tune_camera(clay: Clay, cam: Camera, mask: np.ndarray, points_mm, photo_px) -> Camera:
    """`find_camera`'s answer drawn onto the photo's outline (camera.photo_mask), the clicks still held. Coarse clay
    (step 0.1 to 0.15) is fine enough. `cam.overlap` says how well the outlines agree: under 0.93 the clay is another shape."""
    from scipy.optimize import least_squares
    mask = np.asarray(mask, bool)
    k = max(mask.shape) / TUNE_PX
    h, w = (round(n / k) for n in mask.shape)
    small = np.asarray(Image.fromarray(mask).resize((w, h)))
    grid = np.stack(np.meshgrid(np.arange(w) + .5, np.arange(h) + .5), -1).reshape(-1, 2) * k
    line = np.argwhere(small ^ ndimage.binary_erosion(small))
    line = line[:: max(len(line) // 600, 1)]
    p, px = np.asarray(points_mm, float).reshape(-1, 3), np.asarray(photo_px, float).reshape(-1, 2)
    mm = cam.px_per_mm

    def moved(x) -> Camera:
        rot, dist = Rotation.from_rotvec(x[:3]).as_matrix() @ cam.rot, cam.dist * np.exp(x[3])
        return replace(cam, rot=rot, dist=dist, focal=mm * dist * np.exp(x[4]), cx=cam.cx + x[5] * mm, cy=cam.cy + x[6] * mm)

    def seen(c: Camera) -> np.ndarray:
        return np.isfinite(_hits(clay, c, grid)[:, 0]).reshape(h, w)

    def miss(x):
        c = moved(x)
        s = seen(c)
        if not s.any() or s.all():
            raise ValueError('the clay does not lie on the photo with this camera: check the clicks given to `find_camera`')
        off = np.where(s, 1 - ndimage.distance_transform_edt(s), ndimage.distance_transform_edt(~s))    # 0 on its last pixel
        edge = off[tuple(line.T)] * k / mm
        click = (c.project(p)[0] - px) / mm
        return np.r_[edge / np.sqrt(len(edge)), click.ravel() / np.sqrt(len(p))]
    # solved in shares of the widest move, about 1: least_squares takes its difference steps relative to the value
    widest = np.array([.5, .5, .5, 3, .5, 9, 9])
    y = least_squares(lambda y: miss((y - 1) * widest), np.ones(7), loss='soft_l1', f_scale=.05, diff_step=.01,
                      bounds=(0, 2), max_nfev=15).x
    x = (y - 1) * widest
    cam = moved(x)
    s = seen(cam)
    return replace(cam, overlap=round(float((s & small).sum() / (s | small).sum()), 4))


def bend(sketch: Sketch, pose: Pose, cam: Camera, clay_points, photo_px, hold) -> Sketch:
    """The sketch pulled gently, across the line of sight, until the clicked places lie under their pixels: a head that
    leans, a tail too long. hold: places on the sketch that must not move (the shank, the far side); 4 or more."""
    from scipy.interpolate import RBFInterpolator
    p, held = np.asarray(clay_points, float).reshape(-1, 3), np.asarray(hold, float).reshape(-1, 3)
    px = np.asarray(photo_px, float).reshape(-1, 2)
    if len(p) != len(px) or len(held) < 4:
        raise ValueError(f'{len(p)} places, {len(px)} pixels, {len(held)} held places: as many pixels as places, 4 or more held')
    now = pose.place(p)
    lens, d = cam.rays(px)
    along = ((now - lens) @ cam.towards_viewer) / (d @ cam.towards_viewer)          # the same depth, under the right pixel
    pull = (lens + d * along[:, None] - now) @ pose.rot / pose.scale
    field = RBFInterpolator(np.vstack([p, held]), np.vstack([pull, np.zeros_like(held)]), kernel='thin_plate_spline')
    v = sketch.mesh.vertices
    moved = np.concatenate([part + field(part) for part in np.array_split(v, len(v) // 100_000 + 1)])
    return Sketch(trimesh.Trimesh(moved, sketch.mesh.faces, process=False))


def true_hole(sketch: Sketch, pose: Pose, bore_mm: float) -> Sketch:
    """The sketch with its finger hole pulled round and to size. Generated holes are oval by some tenths of a mm, and an
    exact cut would then touch them on one side only. Each part of the shank moves in or out whole, so walls keep their
    thickness and the outside keeps its detail. After `stand` or `fit`, before `find_camera` and `model`."""
    p = pose.place(sketch.mesh.vertices)
    r, turn = np.hypot(p[:, 0], p[:, 2]), np.degrees(np.arctan2(p[:, 0], p[:, 2]))
    n = sketch.mesh.vertex_normals @ pose.rot.T
    inner = (n[:, 0] * p[:, 0] + n[:, 2] * p[:, 2] < -.5 * r) & (r < .65 * bore_mm)
    bins = np.arange(-180, 180, 5)
    where = np.digitize(turn[inner], bins) - 1
    rim = np.array([np.percentile(r[inner][where == k], 2) if (where == k).sum() > 20 else np.nan for k in range(len(bins))])
    known = np.isfinite(rim)
    if known.sum() < len(bins) / 2:
        raise ValueError(f'the finger hole\'s skin is found on {known.mean():.0%} of the circle: check `find_hole` and `bore_mm`')
    middle = bins + 2.5
    rim = np.interp(middle, middle[known], rim[known], period=360)
    waves = np.fft.rfft(rim)
    waves[HOLE_WAVES + 1:] = 0
    rim = np.fft.irfft(waves, len(rim))
    move = bore_mm / 2 - HOLE_SKIN - np.interp(turn, middle, rim, period=360)
    if np.abs(move).max() > .1 * bore_mm:
        raise ValueError(f'the hole is {np.abs(move).max():.1f} mm off its size somewhere: a wrong axis, or not a finger hole')
    p[:, [0, 2]] *= 1 + (move / np.maximum(r, bore_mm / 4))[:, None]
    return Sketch(trimesh.Trimesh((p - pose.shift) @ pose.rot / pose.scale, sketch.mesh.faces, process=False))


def model(sketch: Sketch, pose: Pose, step: float = 0.05, box=None) -> Clay:
    """The fitted sketch as clay in the piece's frame. step: 0.05 mm draws a 0.15 mm line. box: (lo, hi) corners in mm of
    the part that is sculpted, where the whole piece is too large for one grid; the clay ends flat at the box."""
    return _from_mesh(trimesh.Trimesh(pose.place(sketch.mesh.vertices), sketch.mesh.faces, process=False), step, box)


# ---------------------------------------------------------------- parts of the piece

@dataclass(frozen=True)
class Ball:
    """A part of the clay: all of it within `radius` mm of `centre`, fading out over the outer `soft` mm."""
    centre: object
    radius: float
    soft: float = 0.8

    @property
    def bounds(self) -> np.ndarray:
        return np.asarray(self.centre, float) + self.radius * np.array([[-1], [1]])

    def weight(self, points) -> np.ndarray:
        return _fade((self.radius - np.linalg.norm(points - np.asarray(self.centre, float), axis=-1)) / self.soft)


@dataclass(frozen=True)
class Box:
    """A part between two corners (mm), fading out over the outer `soft` mm: a face up to its collar, a shank."""
    lo: object
    hi: object
    soft: float = 0.3

    @property
    def bounds(self) -> np.ndarray:
        return np.array([self.lo, self.hi], float)

    def weight(self, points) -> np.ndarray:
        lo, hi = self.bounds
        return _fade(np.minimum(points - lo, hi - points).min(-1) / self.soft)


@dataclass(frozen=True)
class Patch:
    """The skin inside an outline drawn on the photo (`patch`): an eye plate, a nose, a cheek, a petal's face."""
    cam: Camera
    corner: np.ndarray       # photo pixel of inside[0, 0]
    inside: np.ndarray       # mm in from the outline, negative outside it
    height: np.ndarray       # towards the viewer, of the skin seen at that pixel
    bounds: np.ndarray
    soft: float
    skin: Line               # places on it, for the wall check

    def weight(self, points) -> np.ndarray:
        px, z = self.cam.project(points)
        at = np.moveaxis(px - .5 - self.corner, -1, 0)[::-1]
        inside = ndimage.map_coordinates(self.inside, at, order=1, mode='constant', cval=-1e3)
        height = ndimage.map_coordinates(self.height, at, order=0, mode='nearest')
        return _fade(inside / self.soft + .5) * _fade(2 * (1 - np.abs(z - height) / PATCH_DEEP))


def patch(clay: Clay, cam: Camera, outline_px, soft: float = 0.1) -> Patch:
    """The part of the clay inside a closed outline traced on the photo. soft: mm over which it begins, centred on the
    outline."""
    from shapely import contains_xy, distance, points
    from shapely.geometry import Polygon
    poly = Polygon(np.asarray(outline_px, float))
    if not poly.is_valid or poly.area < 16:
        raise ValueError('the outline crosses itself or is only a line: trace its corners in order, once round')
    pad = PATCH_PAD
    x0, y0, x1, y1 = np.array(poly.bounds) + [-pad, -pad, pad, pad]
    corner = np.floor([x0, y0])
    xy = np.stack(np.meshgrid(np.arange(corner[0], x1), np.arange(corner[1], y1)), -1) + .5
    p = _hits(clay, cam, xy).reshape(xy.shape[:2] + (3,))
    seen, inner = np.isfinite(p[..., 0]), contains_xy(poly, xy[..., 0], xy[..., 1])
    if not (seen & inner).any():
        raise ValueError('no clay inside this outline: look at `picture` with the same camera')
    hollow = ndimage.distance_transform_edt(~(seen & inner), return_indices=True)[1]
    height = (p @ cam.towards_viewer)[tuple(hollow)]                       # beside the clay: the nearest skin seen
    far = distance(points(xy), poly.exterior) * np.where(inner, 1, -1) / cam.px_per_mm
    q = p[seen & inner]
    q = q[:: max(len(q) // 2000, 1)]
    box = np.stack([q.min(0), q.max(0)]) + PATCH_DEEP * np.array([[-1], [1]])
    return Patch(cam, corner, far, height, box, soft, Line(q, clay.normal(q)))


def press(clay: Clay, part: Patch, depth: float, leave: float = LEFT_MM) -> Clay:
    """A patch sunk by `depth` mm with its form kept (eye plate, bed of a pave field), or raised where depth is negative.
    The wall round it is as steep as the patch's `soft`."""
    if abs(depth) > PATCH_DEEP / 2:
        raise ValueError(f'{depth} mm: a patch moves by {PATCH_DEEP / 2} mm at most; build a taller part in CAD and join it')
    if depth > 0:
        _wall_under(clay, part.skin, np.full(len(part.skin.points), float(depth)), leave)
    at, p = _near_surface(clay, part.bounds, abs(depth) + 4 * clay.step)
    return _moved(clay, at, (clay.field[at] + depth * part.weight(p)).astype(np.float32))


def _fade(t) -> np.ndarray:
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def _window(clay: Clay, bounds) -> tuple[slice, slice, slice]:
    i = np.stack([np.floor((bounds[0] - clay.lo) / clay.step), np.ceil((bounds[1] - clay.lo) / clay.step) + 1]).astype(int)
    i = np.clip(i, 0, clay.field.shape)
    if (i[1] <= i[0]).any():
        raise ValueError(f'the part {np.round(bounds, 1).tolist()} lies outside the clay {np.round(clay.bounds, 1).tolist()}')
    return tuple(slice(a, b) for a, b in i.T)


def _near_surface(clay: Clay, bounds, within: float) -> tuple[tuple, np.ndarray]:
    """Grid cells in `bounds` that lie within a distance of the skin: (index into the field, their places)."""
    win = _window(clay, bounds)
    at = np.nonzero(np.abs(clay.field[win]) < within)
    at = tuple(i + s.start for i, s in zip(at, win))
    return at, clay.lo + np.stack(at, -1) * clay.step


def _skin(clay: Clay, p: np.ndarray, reach: float) -> tuple[np.ndarray, np.ndarray]:
    """For places near the skin: their distance from it, measured on the skin itself, and its outward normal there. The
    grid's own values away from the skin are off by some 0.03 mm and ripple with the grid."""
    from skimage.measure import marching_cubes
    win = _window(clay, np.stack([p.min(0) - reach, p.max(0) + reach]))
    v, f, _, _ = marching_cubes(clay.field[win], 0, spacing=(clay.step,) * 3)
    skin = trimesh.Trimesh(v + clay.lo + np.array([w.start for w in win]) * clay.step, f, process=False)
    _, i = cKDTree(skin.vertices).query(p, workers=-1)
    normals = skin.vertex_normals[i]
    distance = ((p - skin.vertices[i]) * normals).sum(1)
    way = np.sign((distance * clay.distance(p)).sum() or 1)          # whichever way round the mesh came out
    return distance * way, normals * way


def _distances(clay: Clay, at: tuple, p: np.ndarray, reach: float) -> np.ndarray:
    """The field at these cells, measured again from the skin: whatever moves cells far from it out to be the new skin
    must, or it prints the grid's ripple on the metal."""
    true, _ = _skin(clay, p, reach)
    old = clay.field[at]
    # next to the skin the grid is exact, and in a sharp fold the nearest vertex's plane is not the distance
    blend = np.clip(np.abs(old) / clay.step - .5, 0, 1) * (np.abs(true - old) < clay.step)
    return (old + blend * (true - old)).astype(np.float32)


def _moved(clay: Clay, at: tuple, new: np.ndarray) -> Clay:
    field = clay.field.copy()
    field[at] = new
    return replace(clay, field=field)


def _held(clay: Clay, radius_mm: float, edges) -> np.ndarray:
    """1 on every cell that smoothing by `radius_mm` must leave as it is, so that no cut edge is worn: round the edges."""
    held = np.zeros(clay.field.shape, np.float32)
    for points, deep in edges:
        far = deep + 3 * radius_mm
        win = _window(clay, np.stack([points.min(0) - far, points.max(0) + far]))
        d = cKDTree(points).query(_places(clay, win), distance_upper_bound=far, workers=-1)[0]
        held[win] = np.maximum(held[win], _fade((far - d) / radius_mm))
    return held


def smooth(clay: Clay, part: Ball | Box | Patch, radius_mm: float, spare=()) -> Clay:
    """Bumps and pits smaller than about 2 x `radius_mm` ironed out of a part: melted pave, noise. Before carving, never
    after. The edges that `carve`, `raise_` ('v', 'flat', 'step') and `sharpen` made are left as cut. spare: patches inside
    it that stay as they are (an eye), and lines whose edge stays (one that no tool here made)."""
    win = _window(clay, part.bounds)
    old = clay.field[win]
    p = _places(clay, win)
    w = part.weight(p).astype(np.float32)
    for keep in spare:
        if not isinstance(keep, Line):
            w *= 1 - keep.weight(p).astype(np.float32)
    named = tuple((k.points, 0.0) for k in spare if isinstance(k, Line))
    if clay.edges or named:
        w *= 1 - _held(clay, radius_mm, clay.edges + named)[win]
    field = clay.field.copy()
    field[win] = old + w * (ndimage.gaussian_filter(old, radius_mm / clay.step) - old)
    return replace(clay, field=field)


def polish(clay: Clay, part: Ball | Box | Patch, radius_mm: float, spare=()) -> Clay:
    """The wheel: ridges and points are worn round to about `radius_mm`, metal only comes off, and valleys stay as sharp as
    they were cut (`smooth` fills those too). After carving; edges and spare: as in `smooth`."""
    worn = smooth(clay, part, radius_mm, spare)
    return replace(clay, field=np.maximum(clay.field, worn.field))


def _places(clay: Clay, win) -> np.ndarray:
    axes = [clay.lo[k] + np.arange(s.start, s.stop) * clay.step for k, s in enumerate(win)]
    return np.stack(np.meshgrid(*axes, indexing='ij'), -1)


# ---------------------------------------------------------------- mirror

def find_mirror(clay: Clay, part: Ball, across) -> symmetry.Plane:
    """The plane that a part is a mirror pair about. across: its rough normal (within 10 degrees), such as the line from
    one eye to the other. Look at `match` (1 = the same forms on both sides)."""
    win = _window(clay, part.bounds)
    skin = Clay(clay.field[win], clay.lo + np.array([s.start for s in win]) * clay.step, clay.step).mesh()
    inside = part.weight(skin.triangles_center) > .5
    if inside.sum() < 1000:
        raise ValueError(f'the part holds {int(inside.sum())} facets of skin: give a larger ball, centred on the metal')
    skin.update_faces(inside)
    plane = symmetry.find_plane(skin, across)
    if plane.match < symmetry.THRESHOLD:
        raise ValueError(f'only {plane.match:.0%} of the part has a partner on the other side: move the ball so that it holds '
                         'both halves and no neck or shank, or correct `across`')
    return plane


def mirror(clay: Clay, plane: symmetry.Plane, keep, part: Ball) -> Clay:
    """One half of a part made the exact mirror image of the other. keep: any place on the good half (the one the photo
    shows). The part is centred on the plane first, so that both halves reach as far."""
    n = np.asarray(plane.normal, float)
    side = np.sign(np.asarray(keep, float) @ n - plane.offset)
    if side == 0:
        raise ValueError('`keep` lies on the mirror plane: give a place on the good half')
    centre = np.asarray(part.centre, float)
    part = replace(part, centre=centre - (centre @ n - plane.offset) * n)
    field = clay.field.copy()
    x, y, z = _window(clay, part.bounds)
    for i in range(x.start, x.stop, 40):                                   # slabs: the places alone are 6 x the field
        win = (slice(i, min(i + 40, x.stop)), y, z)
        p = _places(clay, win).reshape(-1, 3)
        w = part.weight(p)
        do = ((p @ n - plane.offset) * side < 0) & (w > 0)
        cut = field[win].reshape(-1)
        cut[do] += w[do] * (clay.distance(symmetry.reflect(p[do], n, plane.offset)) - cut[do])
        field[win] = cut.reshape(field[win].shape)
    twins = tuple((symmetry.reflect(points, n, plane.offset), deep) for points, deep in clay.edges)
    return replace(clay, field=field, edges=clay.edges + twins)


# ---------------------------------------------------------------- lines traced on the photo

@dataclass(frozen=True)
class Line:
    """A line on the clay: its points, evenly spaced, and the clay's outward normal at each."""
    points: np.ndarray
    normals: np.ndarray
    closed: bool = False

    @property
    def at_mm(self) -> np.ndarray:
        return np.append(0, np.cumsum(np.linalg.norm(np.diff(self.points, axis=0), axis=1)))

    def mirrored(self, plane: symmetry.Plane) -> Line:
        """The same line on the other half, drawn so that its left and right are mirrored with it."""
        return Line(symmetry.reflect(self.points, plane.normal, plane.offset)[::-1],
                    symmetry.reflect(self.normals, plane.normal, 0)[::-1], self.closed)


def trace_line(clay: Clay, cam: Camera, pixels, closed: bool = False) -> Line:
    """Photo pixels → a smooth line on the clay through all of them. Read them off `trace.zoom`."""
    from scipy.interpolate import splev, splprep
    px = np.asarray(pixels, float).reshape(-1, 2)
    if len(px) < (3 if closed else 2):
        raise ValueError(f'{len(px)} pixels: a line needs 2 or more, a closed one 3')
    pick(clay, cam, px)                                     # names the traced pixels that miss
    if closed:
        px = np.vstack([px, px[:1]])
    tck, _ = splprep(px.T, s=0, k=min(3, len(px) - 1), per=closed)
    length = np.linalg.norm(np.diff(px, axis=0), axis=1).sum() / cam.px_per_mm
    dense = np.stack(splev(np.linspace(0, 1, max(int(4 * length / clay.step), 50)), tck), 1)
    p = pick(clay, cam, dense)
    gap = np.linalg.norm(np.diff(p, axis=0), axis=1)
    if gap.max() > JUMP_MM:
        i = int(gap.argmax())
        raise ValueError(f'at pixel {dense[i].round().tolist()} the line falls {gap.max():.1f} mm to another surface behind: keep it '
                         'inside the outline of the part it belongs to, or trace it in two lines')
    s = np.append(0, np.cumsum(gap))
    even = np.linspace(0, s[-1], max(int(s[-1] / (.5 * clay.step)), 8))
    p = np.stack([np.interp(even, s, p[:, k]) for k in range(3)], 1)
    n = ndimage.gaussian_filter1d(clay.normal(p), .15 / (.5 * clay.step), axis=0, mode='wrap' if closed else 'nearest')
    return Line(p, _unit(n), closed)


def carve(clay: Clay, line: Line, width, depth, profile: str = 'round', sharp: float = 1.0, taper: float = 0.0,
          lower: str = 'right', leave: float = LEFT_MM) -> Clay:
    """A cut along a line. width, depth: mm, one number or one per point spread evenly along the line.

    profile: 'round' (ball burr), 'v' (graver), 'flat' (square), or 'step': the line itself is a crisp edge and the metal
    on its `lower` side ('left' or 'right' of the way the line was drawn, as the photo shows it) sinks by `depth` and comes
    back over `width` (eyelid over eye, lip, petal over petal). sharp: 1 = crisp edges as the tool leaves them, 0 = all
    soft. taper: mm over which both ends run out to a point. leave: metal that must stay under the cut."""
    return _stroke(clay, line, width, depth, profile, sharp, taper, lower, leave)


def raise_(clay: Clay, line: Line, width, height, profile: str = 'round', sharp: float = 1.0, taper: float = 0.0) -> Clay:
    """A ridge along a line: whisker, vein, rim, brow. As `carve`, upwards."""
    if profile == 'step':
        raise ValueError('a raised step is a carved one seen from the other side: use carve(..., profile=\'step\')')
    return _stroke(clay, line, width, -np.asarray(height, float), profile, sharp, taper, 'right', 0.0)


def _stroke(clay, line, width, depth, profile, sharp, taper, lower, leave) -> Clay:
    if profile not in PROFILES or lower not in ('left', 'right') or not 0 <= sharp <= 1:
        raise ValueError(f'profile {profile!r} is one of {PROFILES}, lower {lower!r} left or right, sharp {sharp} from 0 to 1')
    w, h = _along(line, width), _along(line, depth)
    if w.min() < MIN_CELLS_WIDE * clay.step:
        raise ValueError(f'a stroke {w.min():.2f} mm wide on a {clay.step} mm grid: model the clay with step={w.min() / MIN_CELLS_WIDE:.3f}')
    if (np.abs(h) > MAX_ASPECT * w + 1e-9).any():
        raise ValueError(f'{np.abs(h).max():.2f} mm deep or high and {w[np.abs(h).argmax()]:.2f} wide: more than its width does not cast')
    s = line.at_mm
    mode = 'wrap' if line.closed else 'nearest'                           # the tool does not wobble over bumps it is wider than
    line = replace(line, normals=_unit(ndimage.gaussian_filter1d(line.normals, w.mean() / s[1], axis=0, mode=mode)))
    if taper and not line.closed:
        run = _fade(np.minimum(s, s[-1] - s) / taper)
        w, h = np.maximum(w * run, clay.step), h * run
    if h.max() > 0:
        _wall_under(clay, line, h, leave)
    most = np.abs(h).max()
    full, reach = most + 4 * clay.step, 3 * most + 8 * clay.step          # moved whole near the skin, fading out behind it
    pad = w.max() * (1 if profile == 'step' else .5) + clay.step
    at, p = _near_surface(clay, np.stack([line.points.min(0) - pad - reach, line.points.max(0) + pad + reach]), reach)
    d, i = cKDTree(line.points).query(p, distance_upper_bound=float(np.hypot(pad, reach)), workers=-1)
    ok = np.isfinite(d)
    at, p, i, d = tuple(k[ok] for k in at), p[ok], i[ok], d[ok]
    same = (clay.normal(p) * line.normals[i]).sum(1) > -.5                # not the far side of a thin wall
    at, p, i = tuple(k[same] for k in at), p[same], i[same]
    old = _distances(clay, at, p, reach)
    off = p - line.points[i]
    flat = np.linalg.norm(off - (off * line.normals[i]).sum(1)[:, None] * line.normals[i], axis=1)
    round_ = np.sqrt(np.maximum(d[same] ** 2 - old ** 2, 0))              # along the skin where it turns a corner;
    across = np.maximum(flat, round_ - 1.5 * clay.step)                   # the field is that uncertain deep in the metal
    if profile == 'step':
        right = np.cross(np.gradient(line.points, axis=0), line.normals)
        past = (off * _unit(right)[i]).sum(1) * (1 if lower == 'right' else -1)
        amount = _step_section(past, across, w[i], sharp, clay.step)
    else:
        amount = _section(across, w[i], profile, sharp, clay.step)
    amount = amount * h[i] * np.clip((reach - np.abs(old)) / (reach - full), 0, 1)
    was = clay.field[at]
    # only what the stroke moves, and only where the new skin will be, takes the measured distance: the rest stays
    taken = np.clip(np.abs(amount) / clay.step, 0, 1) * np.clip(2 - np.abs(was + amount) / clay.step, 0, 1)
    new = _moved(clay, at, (was + taken * (old - was) + amount).astype(np.float32))
    return new if profile == 'round' or not sharp else replace(new, edges=clay.edges + ((line.points, float(most)),))


def _along(line: Line, value) -> np.ndarray:
    v = np.atleast_1d(np.asarray(value, float))
    return np.interp(np.linspace(0, 1, len(line.points)), np.linspace(0, 1, len(v)), v)


def _section(across: np.ndarray, width: np.ndarray, profile: str, sharp: float, step: float) -> np.ndarray:
    """Depth across a stroke, 1 on the line, 0 half a width away."""
    u = np.clip(2 * across / width, 0, 1)
    crisp = {'round': np.sqrt(1 - u ** 2), 'v': 1 - u, 'flat': np.clip((width / 2 - across) / (STEEP * step) + .5, 0, 1)}[profile]
    return sharp * crisp + (1 - sharp) * (1 + np.cos(np.pi * u)) / 2


def _step_section(past: np.ndarray, across: np.ndarray, width: np.ndarray, sharp: float, step: float) -> np.ndarray:
    """0 on the high side, 1 just past the line, back to 0 a width away. past: mm beyond the line towards the low side."""
    ramp = np.maximum((1 - sharp) * width / 2, STEEP * step)
    return np.clip(past / ramp + .5, 0, 1) * (1 + np.cos(np.pi * np.clip(across / width, 0, 1))) / 2


def _wall_under(clay: Clay, line: Line, depth: np.ndarray, leave: float) -> None:
    deep = np.arange(1.5 * clay.step, depth.max() + leave + clay.step, clay.step)
    metal = clay.distance(line.points[:, None] - deep[:, None] * line.normals[:, None]) < 0
    out = ~metal & np.logical_or.accumulate(metal, 1)       # past the first metal: in a fold a line lies a little off the skin
    wall = np.where(out.any(1), deep[out.argmax(1)], np.where(metal.any(1), np.inf, 0))
    short = wall - depth - leave
    if short.min() < 0:
        i = int(short.argmin())
        raise ValueError(f'the metal is {wall[i]:.2f} mm thick at {line.points[i].round(1).tolist()}: a {depth[i]:.2f} mm cut leaves less '
                         f'than {leave} mm. Cut shallower, raise the metal beside the line instead, or thicken the clay there')


@dataclass(frozen=True)
class Mass:
    """One domed body of a sculpted form (a lock, a cheek, a brow, a lobe) from its closed outline traced on the photo.

    height: mm at the crest. crest: photo pixels of its own crest line, else it is highest furthest from the edge.
    flank: 'full', steep at the edge and round on top, or 'flat', a plate with rounded shoulders. open_at: (i, j), the
    outline's points from i to j are no edge in the photo: there it runs out softly into the skin. A lock of hair is
    not one of these: `bench.locks`."""
    outline: object
    height: float
    crest: object = None
    flank: str = 'full'
    open_at: tuple[int, int] | None = None


FLANKS = {'full': 3, 'flat': 6}
FOOT_MM = .1                 # over this a flank turns into the skin, as a chaser leaves it: no crease
RUN_OUT_MM = 1.5             # over this an open end fades
VALLEY = 3.0                 # how fast a mass falls towards one that lies over it, in that one's heights per mm


def _drawn(outline_px) -> tuple[np.ndarray, np.ndarray]:
    """A smooth closed curve through the traced pixels, and where each of them lies on it (0..1)."""
    from scipy.interpolate import splev, splprep
    p = np.asarray(outline_px, float)
    tck, u = splprep(np.vstack([p, p[:1]]).T, s=0, per=True)
    t = np.linspace(0, 1, 400)
    return np.stack(splev(t, tck), 1), u


def masses(clay: Clay, cam: Camera, parts) -> Clay:
    """Raise overlapping masses, given from the lowest to the highest: where outlines cross, the later one lies over, and
    the earlier one falls to the skin along its edge, so they meet in a crisp valley. Widths are read across the line of
    sight: a face turned far from the camera comes out wider."""
    from shapely import contains_xy, distance, points
    from shapely.geometry import LineString, Polygon
    mm = cam.px_per_mm
    curves, edges, fades = [], [], []
    for part in parts:
        if part.flank not in FLANKS:
            raise ValueError(f'flank {part.flank!r} is one of {tuple(FLANKS)}')
        curve, u = _drawn(part.outline)
        if not Polygon(curve).is_valid:
            raise ValueError('the outline crosses itself: trace it once round')
        if part.open_at is None:
            edges.append(LineString(np.vstack([curve, curve[:1]])))
            fades.append(None)
        else:
            a, b = (int(round(u[k] * (len(curve) - 1))) for k in part.open_at)
            edges.append(LineString(np.roll(curve, -b, 0)[:(a - b) % len(curve) + 1]))       # the firm run, j round to i
            fades.append(LineString(np.roll(curve, -a, 0)[:(b - a) % len(curve) + 1]))
        curves.append(curve)
    pick(clay, cam, np.concatenate([Polygon(c).representative_point().coords for c in curves]))    # names a miss
    rim = _hits(clay, cam, np.concatenate(curves + [c.mean(0) + .5 * (c - c.mean(0)) for c in curves]))
    rim = rim[np.isfinite(rim[:, 0])]
    top = max(part.height for part in parts)
    if min(part.height for part in parts) <= 0:
        raise ValueError('a mass stands out of the skin: its height is above 0 (`press` sinks a patch)')
    reach = top + 4 * clay.step
    at, p = _near_surface(clay, np.stack([rim.min(0) - top - .5, rim.max(0) + top + .5]), reach + 4 * clay.step)
    old = _distances(clay, at, p, reach + 4 * clay.step)
    true, normal = _skin(clay, p, reach + 4 * clay.step)
    foot = p - true[:, None] * normal
    xy, depth = cam.project(foot)
    # how far towards the viewer the skin seen at each pixel lies: a mass stays on it, however the form curves away
    box = np.stack([np.min([c.min(0) for c in curves], 0) - mm, np.max([c.max(0) for c in curves], 0) + mm])
    grid = np.stack(np.meshgrid(np.arange(box[0, 0], box[1, 0], 2.), np.arange(box[0, 1], box[1, 1], 2.)), -1)
    skin = _hits(clay, cam, grid).reshape(grid.shape[:2] + (3,))
    hole = ndimage.distance_transform_edt(~np.isfinite(skin[..., 0]), return_indices=True)[1]
    height = (skin @ cam.towards_viewer)[tuple(hole)]
    there = ndimage.map_coordinates(height, ((xy - box[0]) / 2)[:, ::-1].T, order=1, mode='nearest')
    facing = (normal @ cam.towards_viewer > .05) & (np.abs(foot @ cam.towards_viewer - there) < PATCH_DEEP)
    rise = np.zeros(len(p))
    for part, curve, edge, fade in zip(parts, curves, edges, fades):
        poly = Polygon(curve)
        lo, hi = curve.min(0) - mm, curve.max(0) + mm
        near = np.nonzero(facing & (xy > lo).all(1) & (xy < hi).all(1))[0]
        here = points(xy[near])
        inside = contains_xy(poly, xy[near, 0], xy[near, 1])
        # what lies under this one falls to the skin at its edge
        falls = np.where(inside, 0, distance(here, poly.exterior) / mm) * VALLEY * part.height
        rise[near] = np.minimum(rise[near], falls)
        d = distance(here, edge)[inside] / mm
        half = distance(here, poly.exterior)[inside].max(initial=0) / mm      # of the whole outline, open or not
        c = None if part.crest is None else distance(here, LineString(np.asarray(part.crest, float)))[inside] / mm
        # measured from the edge as if the last mm were shorter: the flank leaves the skin level, then rises. A body
        # under half a mm wide gets none: the grid cannot draw it and the tip would go missing
        foot_mm = np.clip((half if c is None else d + c) - 3 * clay.step, 1e-9, FOOT_MM)
        d = np.where(d < foot_mm, d ** 2 / (2 * foot_mm), d - foot_mm / 2)
        if c is None:
            u = d / (half - np.clip(half - 3 * clay.step, 0, FOOT_MM) / 2)
        else:
            u = d / np.maximum(d + c, 1e-9)
        h = part.height * (1 - (1 - np.clip(u, 0, 1)) ** FLANKS[part.flank])
        if fade is not None:
            h *= _fade(distance(here, fade)[inside] / mm / min(RUN_OUT_MM, half))
        rise[near[inside]] = h
    rise = rise * np.clip((reach + 4 * clay.step - np.abs(old)) / (4 * clay.step), 0, 1)
    was = clay.field[at]
    taken = np.clip(rise / clay.step, 0, 1)
    return _moved(clay, at, (was + taken * (old - was) - rise).astype(np.float32))


def sleeve(clay: Clay, a, b, radius: float, blend: float = .4) -> Clay:
    """A round sleeve with flat ends from a to b (mm) joined to the clay, soft over `blend`: where a bore enters a form
    (a hoop, a clasp, a pin) and the wall beside it would be thin, `radius` = the bore's radius and the wall wanted."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    long = np.linalg.norm(b - a)
    w = (b - a) / long
    win = _window(clay, np.stack([np.minimum(a, b) - radius - 2 * blend, np.maximum(a, b) + radius + 2 * blend]))
    g = np.stack(np.meshgrid(*(clay.lo[k] + clay.step * np.arange(clay.field.shape[k])[win[k]] for k in range(3)),
                             indexing='ij'), -1)
    t = (g - a) @ w
    tube = np.maximum(np.linalg.norm(g - a - t[..., None] * w, axis=-1) - radius, np.maximum(-t, t - long))
    field = clay.field.copy()
    was = field[win]
    field[win] = np.minimum(was, tube) - np.maximum(blend - np.abs(was - tube), 0) ** 2 / (4 * blend)
    return replace(clay, field=field)


def plane(clay: Clay, points, radius: float = .1, bend: float | None = None, reach: float | None = None) -> Clay:
    """The swell standing proud of these points cut off to one flat facet, met by what is beside it in a round edge of
    `radius` mm (.05 to .3: gold's firm edge; under the grid's step it comes out about a step). points: three or more on
    the skin round the facet (`pick`), not in a line. bend: mm, the facet domed to this radius instead of flat. reach:
    mm from the points' middle that may be cut (1.3 times their spread); a facet that runs on past it is refused."""
    pts = np.asarray(points, float)
    mid = pts.mean(0)
    _, s, vt = np.linalg.svd(pts - mid)
    if len(pts) < 3 or s[1] < .05:
        raise ValueError('a facet needs three points or more, not in a line')
    n = vt[2] * (1 if vt[2] @ clay.normal(pts).mean(0) > 0 else -1)
    reach = reach or 1.3 * np.linalg.norm(pts - mid, axis=1).max()
    win = _window(clay, (mid - reach, mid + reach))
    at = _places(clay, win)
    past = (at - mid) @ n if bend is None else np.linalg.norm(at - (mid - n * bend), axis=-1) - bend
    far = np.linalg.norm(at - mid, axis=-1)
    f = clay.field[win]
    g = np.minimum(past, reach - far)                                       # past the reach the facet is not there
    # the two surfaces cut into each other with a circle's edge between them, whatever angle they meet at
    across = np.stack(np.gradient(f, clay.step), -1)
    facet = n if bend is None else _unit(at - (mid - n * bend))
    c = np.clip((_unit(across) * facet).sum(-1), -.99, .99)                  # cosine of the angle between them
    u, v = f + radius, g + radius
    corner = (u - c * v > 0) & (v - c * u > 0)
    new = np.where(corner, np.sqrt(np.maximum(u * u + v * v - 2 * c * u * v, 0) / (1 - c * c)) - radius, np.maximum(f, g))
    if ((past > clay.step) & (f < 0) & (np.abs(far - reach) < clay.step)).any():
        raise ValueError(f'the facet runs on past its reach of {reach:.2f} mm and would leave a wall there: '
                         'give points further out on the swell, or a larger reach')
    field = clay.field.copy()
    field[win] = new
    return replace(clay, field=field)


def _nicked(clay: Clay, a: np.ndarray, b: np.ndarray, radius: float) -> Clay:
    """Round cuts from a[i] to b[i] with a tool of this radius; a = b: a punched dimple."""
    field = clay.field.copy()
    for p, q in zip(a, b):
        win = _window(clay, np.stack([np.minimum(p, q) - radius - 3 * clay.step, np.maximum(p, q) + radius + 3 * clay.step]))
        g = np.stack(np.meshgrid(*(clay.lo[k] + clay.step * np.arange(field.shape[k])[win[k]] for k in range(3)), indexing='ij'), -1)
        w = q - p
        t = np.clip(((g - p) @ w) / max(w @ w, 1e-12), 0, 1)
        field[win] = np.maximum(field[win], radius - np.linalg.norm(g - p - t[..., None] * w, axis=-1))
    return replace(clay, field=field)


def _tool(wide: float, deep: float) -> float:
    """The radius of the round tool that cuts `wide` mm across when it is `deep` mm in."""
    return (wide ** 2 / 4 + deep ** 2) / (2 * deep)


def punch(clay: Clay, only: Clay, apart: float = .33, wide: float = .3, deep: float = .028, rim: float = .45,
          seed: int = 0) -> Clay:
    """A matt ground of close punching: dimples at least `apart` mm from one another wherever the clay's skin is the skin
    of `only` (the form to be matted, alone: a crown's own lock), so all of it from every side, and none within `rim` mm
    of skin that is something else, so the rim stays crisp and bright. The sizes are the sculptor's crown."""
    skin = clay.mesh().triangles_center
    own = np.abs(only.distance(skin)) < clay.step / 2
    if own.any() and not own.all():
        own &= cKDTree(skin[~own]).query(skin, workers=-1)[0] > rim + wide / 2
    skin = skin[own]
    if not len(skin):
        raise ValueError(f'no skin of `only` further than {rim} mm from the rest: a smaller rim, or is it under other forms?')
    tree, free, chosen = cKDTree(skin), np.ones(len(skin), bool), []
    for i in np.random.default_rng(seed).permutation(len(skin)):
        if free[i]:
            chosen.append(i)
            free[tree.query_ball_point(skin[i], apart)] = False
    radius = _tool(wide, deep)
    p = skin[chosen] + clay.normal(skin[chosen]) * (radius - deep)
    return _nicked(clay, p, p, radius)


def sharpen(clay: Clay, line: Line, reach: float, radius: float = 0.0) -> Clay:
    """The edge or the crease under a line made crisp: the surfaces on both sides, read `reach` mm away from it, are run on
    until they meet. radius: rounding left on the edge, mm. An edge grows, a crease deepens; nothing else moves."""
    right = _unit(np.cross(np.gradient(line.points, axis=0), line.normals))
    mode = 'wrap' if line.closed else 'nearest'
    flanks = []
    for side in (1, -1):
        q = line.points + side * reach * right
        for _ in range(6):
            q = q - clay.distance(q)[:, None] * clay.normal(q)
        n = _unit(ndimage.gaussian_filter1d(clay.normal(q), 6, axis=0, mode=mode))
        flanks.append((ndimage.gaussian_filter1d(q, 6, axis=0, mode=mode), n))
    turn = np.degrees(np.arccos(np.clip((flanks[0][1] * flanks[1][1]).sum(1), -1, 1)))
    if np.median(turn) < MIN_EDGE_DEG:
        raise ValueError(f'the surfaces beside the line turn only {np.median(turn):.0f} degrees: there is no edge to sharpen. Move the '
                         'line onto it, read further out (`reach`), or make one with carve(..., profile=\'step\')')
    above = np.stack([((line.points - q) * n).sum(1) for q, n in flanks])
    way = 1.0 if np.median(above.mean(0)) < 0 else -1.0                    # an edge lies under both surfaces, a crease above
    at, p = _near_surface(clay, np.stack([line.points.min(0) - 2 * reach, line.points.max(0) + 2 * reach]), 2 * reach)
    d, i = cKDTree(line.points).query(p, distance_upper_bound=reach, workers=-1)
    ok = np.isfinite(d)
    at, p, i, d = tuple(k[ok] for k in at), p[ok], i[ok], d[ok]
    a, b = (way * ((p - q[i]) * n[i]).sum(1) for q, n in flanks)
    crisp = -way * blend(-a, -b, max(radius, 1e-6))
    keep = _fade(2 * (1 - d / reach))
    old = clay.field[at]
    return replace(_moved(clay, at, (old + keep * (crisp - old)).astype(np.float32)), edges=clay.edges + ((line.points, 0.0),))


def crisp(clay: Clay, part: Ball | Box | Patch, reach: float, spare=()) -> Clay:
    """Every melted edge, valley and tip of a faceted part made sharp at once: spikes, pyramids, rock faces, cut planes.
    One plane is laid through each flat and the planes are run on until they meet, so every edge comes out straight.
    reach: the width of the melted edges, and under half of the smallest flat's width. Round forms come out faceted and
    small ones flattened: `spare` faces, paws, lettering and a plain shank. One edge alone: `sharpen`."""
    if reach < 3 * clay.step:
        raise ValueError(f'reach {reach} mm is under 3 grid steps of {clay.step} mm: model the clay finer')
    skin = clay.mesh()
    corners, tri = np.array(skin.vertices), np.array(skin.faces)
    weight = part.weight(corners)
    for keep in spare:
        weight = weight * (1 - keep.weight(corners))
    use = (weight[tri] > 0).any(1)
    if not use.any():
        raise ValueError('no skin inside the part: give a larger ball, centred on the metal')
    tri, mid, turn = tri[use], skin.triangles_center[use], np.array(skin.face_normals)[use]
    place, normal, flat = _flats(mid, turn, skin.area_faces[use], reach)
    # each facet of the skin takes the flat that it lies on and is turned like, among those near it
    far, near = cKDTree(place).query(mid, k=min(FLATS_NEAR, len(place)), distance_upper_bound=2.5 * reach, workers=-1)
    lost = ~np.isfinite(far)
    lost[:, 0] = False
    near = flat[np.where(np.isfinite(far), near, near[:, :1] % len(place))]
    n = normal[near]
    away = np.abs((n * mid[:, None]).sum(2) - (normal * _middles(place, flat, len(normal))).sum(1)[near])
    cost = 1 - np.einsum('ijk,ik->ij', n, turn) + away / reach
    cost[lost] = np.inf
    mine = near[np.arange(len(mid)), cost.argmin(1)]
    n = normal[mine]
    off = (n * _middles(place, flat, len(normal))[mine]).sum(1)
    round_ = cost.min(1) > NO_FLAT                                         # no flat of its own here: the skin stays as it is
    n[round_], off[round_] = turn[round_], (turn * mid).sum(1)[round_]
    # every corner goes where the flats of the facets round it meet; HOLD keeps it still along them
    pull, push = np.zeros((len(corners), 3, 3)), np.zeros((len(corners), 3))
    for k in tri.T:
        miss = off - (n * corners[k]).sum(1)
        for a in range(3):
            push[:, a] += np.bincount(k, n[:, a] * miss, len(corners))
            for b in range(3):
                pull[:, a, b] += np.bincount(k, n[:, a] * n[:, b], len(corners))
    move = np.linalg.solve(pull + HOLD * np.eye(3), push[..., None])[..., 0]
    move *= np.minimum(1, reach / np.maximum(np.linalg.norm(move, axis=1), 1e-9))[:, None]
    new = trimesh.Trimesh(corners + weight[:, None] * move, skin.faces, process=False)
    clay = _grown(clay, np.asarray(new.bounds))
    # on a grid moved a hair: the skin's corners lie on the old grid lines, where a ray counts them twice
    lo = clay.lo + clay.step * np.array(ASIDE)
    return replace(clay, lo=lo, field=_field(new, _Grid(lo, clay.step, clay.field.shape)))


def _middles(place: np.ndarray, flat: np.ndarray, n: int) -> np.ndarray:
    count = np.maximum(np.bincount(flat, minlength=n), 1)
    return np.stack([np.bincount(flat, place[:, k], n) for k in range(3)], 1) / count[:, None]


def _flats(mid: np.ndarray, turn: np.ndarray, area: np.ndarray, reach: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The flats of a skin: (places of small discs of skin that lie on one, the normal of each flat, the flat of each disc).
    Grown from the flattest disc outwards, until the skin turns away or leaves the plane."""
    _, first = np.unique(np.floor(mid / (reach / 4)).astype(np.int64), axis=0, return_index=True)
    hits = cKDTree(mid).query_ball_point(mid[first], .4 * reach, workers=-1)
    disc, facet = np.repeat(np.arange(len(first)), [len(h) for h in hits]), np.concatenate(hits).astype(np.int64)
    same = (turn[facet] * turn[first][disc]).sum(1) > 0                    # not the far side of a thin wall
    disc, facet = disc[same], facet[same]
    total = np.bincount(disc, area[facet], len(first))[:, None]

    def mean(v):
        return np.stack([np.bincount(disc, area[facet] * v[facet, k], len(first)) for k in range(3)], 1) / total
    place, normal = mean(mid), mean(turn)
    even = np.linalg.norm(normal, axis=1)
    normal = _unit(normal)
    beside = cKDTree(place).query_ball_point(place, .45 * reach, workers=-1)
    flat, planes = np.full(len(place), -1), []
    for seed in np.argsort(-even):
        if flat[seed] >= 0:
            continue
        members, edge, n, c = [seed], [seed], normal[seed], place[seed]
        flat[seed] = len(planes)
        while edge:
            ring = [j for i in edge for j in beside[i] if flat[j] < 0]
            edge = []
            for j in dict.fromkeys(ring):
                if normal[j] @ n > FLAT_COS and abs((place[j] - c) @ n) < FLAT_OFF * reach:
                    flat[j] = len(planes)
                    edge.append(j)
            members += edge
            n, c = _unit(normal[members].mean(0)), place[members].mean(0)
        planes.append(n)
    # a melted edge is a flat too, only a narrow one: a true flat holds a round disc of radius `reach`
    tree = cKDTree(place)
    wide = np.zeros(len(planes), bool)
    hits = tree.query_ball_point(place, reach, workers=-1)
    for f, h in zip(flat, hits):
        wide[f] = wide[f] or (flat[h] == f).mean() > FLAT_SHARE
    if not wide.any():
        raise ValueError('no flats found: this part is round, or `reach` is larger than its flats')
    on = wide[flat]
    return place[on], np.array(planes)[wide], (np.cumsum(wide) - 1)[flat[on]]


# ---------------------------------------------------------------- into the shank, and out as one solid

def trim(clay: Clay, at, away) -> Clay:
    """Everything past the plane through `at` in direction `away` cut off: the clay's own melted shank."""
    n = _unit(np.asarray(away, float))
    axes = [(clay.lo[k] - np.asarray(at, float)[k] + np.arange(m) * clay.step) * n[k] for k, m in enumerate(clay.field.shape)]
    plane = (axes[0][:, None, None] + axes[1][:, None] + axes[2]).astype(np.float32)
    return replace(clay, field=np.maximum(clay.field, plane))


def _grown(clay: Clay, bounds) -> Clay:
    """The same clay on a grid that also holds `bounds`."""
    before = np.maximum(np.ceil((clay.lo - bounds[0]) / clay.step).astype(int) + MARGIN, 0)
    after = np.maximum(np.ceil((bounds[1] - clay.bounds[1]) / clay.step).astype(int) + MARGIN, 0)
    shape = np.array(clay.field.shape) + before + after
    if np.prod(shape, dtype=float) > MAX_CELLS:
        raise ValueError(f'clay and shank together need {np.prod(shape, dtype=float):,.0f} grid cells, {MAX_CELLS:,} fit: model the clay '
                         'with a larger step, or finish both apart and unite them in CAD')
    far = np.float32(np.abs(np.ptp(clay.bounds, axis=0)).max())
    field = np.pad(clay.field, list(zip(before, after)), constant_values=far)
    return replace(clay, field=field, lo=clay.lo - before * clay.step)


def join(clay: Clay, shank, fillet: float = 0.3) -> Clay:
    """Clay and shank as one metal, with a fillet of about `fillet` mm where they meet. shank: a bench.wires.RingBand, or a
    closed mesh in mm (engine/cad/shanks.py: to_mesh(solid))."""
    clay = _grown(clay, np.asarray(shank.bounds))
    field = np.empty_like(clay.field)
    if isinstance(shank, trimesh.Trimesh):
        if not shank.is_watertight:
            raise ValueError('the shank is not closed: build it with engine/cad/shanks.py or bench.wires')
        other = _field(shank, _Grid(clay.lo, clay.step, clay.field.shape))
        return replace(clay, field=blend(clay.field, other, fillet).astype(np.float32))
    for i in range(0, len(field), 40):                                     # slabs: the places alone are 6 x the field
        win = (slice(i, min(i + 40, len(field))), slice(0, field.shape[1]), slice(0, field.shape[2]))
        field[win] = blend(clay.field[win], shank.distance(_places(clay, win)).astype(np.float32), fillet)
    return replace(clay, field=field)


def morph(clay: Clay, form, part: Ball | Box) -> Clay:
    """Inside a part the clay runs over into another form, with no seam: a wobbly generated shank into an exact band. form:
    anything with `distance(points)` in mm, such as bench.wires.RingBand or a bench.forms shape. The part's `soft` is the
    length of the run-over (2 mm for a shank); both must have about the same width and thickness there."""
    field = clay.field.copy()
    x, y, z = _window(clay, part.bounds)
    for i in range(x.start, x.stop, 40):
        win = (slice(i, min(i + 40, x.stop)), y, z)
        p = _places(clay, win)
        w = part.weight(p).astype(np.float32)
        field[win] += w * (np.asarray(form.distance(p), np.float32) - field[win])
    return replace(clay, field=field)


def finish(clay: Clay, bore_mm: float | None = None, rounds: int = 2) -> tuple[trimesh.Trimesh, dict]:
    """The clay as one closed solid, the finger hole cut exactly. Crumbs under castability's debris volume are dropped and
    counted; a loose part above it raises. rounds: of `facets.even`; 0 for a caller that evens the skin itself."""
    man = repair.to_manifold(facets.even(clay.mesh(), clay, rounds=rounds))   # the grid's slivers show on polished gold
    if not repair._ok(man):
        raise ValueError(f'the skin is not closed ({man.status().name}): the clay runs out of its grid, give `model` a larger box')
    if bore_mm:
        man = man - finger_hole(bore_mm)
    parts = sorted(man.decompose(), key=lambda m: -m.volume())
    crumb = castability.THRESHOLDS['island_volume_mm3']
    loose = [m for m in parts[1:] if m.volume() >= crumb]
    if loose:
        where = '; '.join(f'{m.volume():.1f} mm3 at {repair.from_manifold(m).centroid.round(1).tolist()}' for m in loose[:5])
        raise ValueError(f'{len(loose) + 1} separate bodies, loose: {where}. Join them to the shank or trim them off')
    metal = repair.from_manifold(parts[0].simplify(SIMPLIFY_MM))
    return metal, {'crumbs': len(parts) - 1, 'crumbs_mm3': round(sum(m.volume() for m in parts[1:]), 3),
                   'volume_mm3': round(float(metal.volume), 2), 'faces': len(metal.faces)}


# ---------------------------------------------------------------- on the finished solid: finer than the grid

def engrave(metal: trimesh.Trimesh, lines: list[Line], width: float, depth: float) -> trimesh.Trimesh:
    """V lines too fine for the clay (under three grid steps wide), cut into the solid of `finish`: lashes, hair, hatching.
    They run out to nothing at both ends."""
    if not 0 < depth <= width:
        raise ValueError(f'engrave {depth} mm deep, {width} mm wide: a graver cuts no deeper than it is wide')
    cuts = []
    for line in lines:
        i = np.unique(np.linspace(0, len(line.points) - 1, max(int(line.at_mm[-1] / ENGRAVE_STEP_MM), 4)).astype(int))
        p, n = line.points[i], line.normals[i]
        side = _unit(np.cross(n, np.gradient(p, axis=0)))
        run_out = np.sin(np.pi * np.linspace(.04, .96, len(i)))[:, None] ** .5
        lift = depth                                         # the V goes on above the skin, so that it cuts clean through it
        wide = run_out * width / 2 * (1 + lift / depth)
        ribs = np.stack([p - run_out * depth * n, p + lift * n - wide * side, p + lift * n + wide * side], 1)
        cuts += [m3d.Manifold.hull_points(np.vstack([a, b])) for a, b in zip(ribs[:-1], ribs[1:])]
    return repair.from_manifold(repair.to_manifold(metal) - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add))


def inlay(metal: trimesh.Trimesh, line: Line, depth: float, dome: float) -> tuple[trimesh.Trimesh, trimesh.Trimesh]:
    """A straight-walled pocket along a closed convex line, and the stone cut to fit it: (metal, stone). dome: mm that the
    stone rises over the line. For eyes, noses and coloured inlays with an outline of their own."""
    if not line.closed:
        raise ValueError('an inlay needs a closed line: trace_line(..., closed=True)')
    n = _unit(line.normals.mean(0))
    c = line.points.mean(0)
    flat = line.points - ((line.points - c) @ n)[:, None] * n
    rim = float(((line.points - c) @ n).max())               # the pocket opens above the highest point of its rim
    pocket = m3d.Manifold.hull_points(np.vstack([flat - depth * n, flat + (rim + 1) * n]))
    rise = np.linspace(0, np.pi / 2, 9)
    stone = m3d.Manifold.hull_points(np.vstack(
        [c + (flat - c) * (1 - INLAY_GAP_MM / np.linalg.norm(flat - c, axis=1).min()) * k + h * n
         for k, h in [(1, -depth)] + list(zip(np.cos(rise), dome * np.sin(rise)))]))
    return repair.from_manifold(repair.to_manifold(metal) - pocket), repair.from_manifold(stone)
