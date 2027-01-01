"""Where a lighter version shows that metal is gone: standard against lighter, by geometry, never by pictures.

    found = shown_loss.find(piece, lighter)         # [Loss('photo', patches=2, area_mm2=1.9, deepest_mm=1.4, ..)], [] = alike
    [loss.report() for loss in found]               # for the sign-off: no place on the model
    lighten.keep_visible(field, found[0].points)    # the places themselves, to leave that metal in (bench.versions)

Every ray of a view stops at the first thing it cannot pass. Where the lighter piece stops it more than DEPTH_MM further
off (or nearer), or meets something else than metal, over at least AREA_MM2, a reader sees the change; that the ray first went
through an openwork head or a hole makes no difference. What changed behind a grille is one patch, not one per hole (JOIN_MM).
Spots too small to be a patch are added up over the view, however far apart, where each is at least two rays both ways
(0.1 mm, over what an eye tells apart): together AREA_MM2 of them is a loss. A plain band that only got slimmer, evenly and by at most SLIM_SHARE, is no loss (`_slimmer_band`).
An edge that moved sideways by one ray, or a gap one ray wide in a skin, is no change, however deep it falls off behind it.

Views: the photo's own camera with all it sees, the inside of a band too, for that picture is what the buyer compares. Then
from far away along the piece's axes (frames: bench/__init__, cad/pendants, cad/bracelets), as it is worn:
    ring                         finger +Y, head +Z     both band faces, both ends and the top; not from -Z, the palm
    pendant, earrings, chain     face +Z, hangs +Y      the front and its four edges; not from -Z, the side on the body
    bangle, cuff                 turns on the wrist     from all six: it has no back
In these a finger (a wrist) fills the opening, so the finger side, where an open back belongs, is never judged: past a narrow
shank one looks straight onto the inside of a wide head. It is the bore that lighten cuts from, as wide as the metal lets it be.
The two earrings of a pair are worn apart, so each is looked at alone; the links of one chain or bangle are not (_worn).

What stops a ray besides the metal: enamel, opaque stones (onyx, pearl, coral ..) and bought parts, for nothing shows through
them. A transparent stone stops a ray only where it is proven to: the ray is traced through the cut stone (_returned) and is
stopped when total internal reflection brings it out again above the girdle, towards the viewer. Where it can leave through a
facet on the far side (a window, a tilted or shallow stone, the sides) the metal behind counts as seen and is kept.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numba as nb
import numpy as np
import trimesh
from scipy import ndimage
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import lighten

from . import finish
from .camera import Camera
from .piece import Piece, _castings, as_photographed, nearest_casting
from .stones_seen import nearest_face

STEP_MM = 0.05            # between two rays: under the 0.07 mm (1 arc minute) an eye tells apart at 25 cm
# The skin moved by more than 0.05 mm, measured square to it, and 0.01 for the facets of two meshes of one curved skin
DEPTH_MM = 0.06
# A round spot of 0.36 mm, as large as a pave bead: 14 px on the 1200 px pictures of bench.judging of a 30 mm piece, and five
# times what an eye tells apart at 25 cm. CB06's channel, called bars behind the nose, showed 3.8 mm2 in two patches.
AREA_MM2 = 0.10
# Spots nearer than this are one patch: 0.6 is the wider side of cast scrollwork's thinnest wire (agent/CHECKLIST.md, Metal), so
# the holes of one grille add up. A hole of the smallest castable size, 0.4 mm, is over AREA_MM2 by itself.
JOIN_MM = 0.60
BESIDE = [(y, x) for y in (-1, 0, 1) for x in (-1, 0, 1) if (y, x) != (0, 0)]        # the rays round a ray
# A slimmer plain band (agent/JUDGE.md: an eye does not see a band 10 % thin at this size). The share is of the band's own
# thickness and width where the change is, both sides together. The camera adds nothing: two renders of one piece (rg173,
# 900 px, both matt lights) differ in 0 of 115851 pixels.
SLIM_SHARE = 0.10
BIN_DEG = 3               # the band is measured in sections this far apart round the finger
EVEN_MM = 0.02            # and may not lose this much more in one section than in the next: a step is not a slimmer band
TIE_MM = 0.001            # enamel or a bought part flush with the metal: the metal is what one sees, in both versions
FINGER_SIDES = 256
FAR_MM = 1e5                      # a lens so far off that its rays run parallel
BOUNCES = 8               # reflections followed inside a stone; a ray still inside then is taken to see through
AXES = {'+Z': (0, 0, 1), '-X': (-1, 0, 0), '+X': (1, 0, 0), '-Y': (0, -1, 0), '+Y': (0, 1, 0)}
UNDER = {'-Z': (0, 0, -1)}
CLEAR_ENAMEL = 'enamel_clear_flux'        # the gold is seen through it (bench.finish)


@dataclass(frozen=True)
class Loss:
    """What one view sees gone. points: where its rays met the standard piece, in the delivered piece's frame."""
    view: str
    patches: int
    area_mm2: float
    deepest_mm: float
    points: np.ndarray

    def report(self) -> dict:
        """For a sign-off that may be public: how much, never where on the model."""
        return {'view': self.view, 'patches': self.patches, 'area_mm2': round(self.area_mm2, 2),
                'deepest_mm': round(self.deepest_mm, 2)}


@dataclass(frozen=True)
class _Scene:
    """What one view looks at: metal, and what else stops a ray."""
    castings: list
    covers: list
    glass: list                 # (cut stone, refractive index, girdle point, table normal) of every transparent stone
    closing: list = ()          # (casting it is part of, mesh): the declared closing plates, seen as that casting's metal


@dataclass(frozen=True)
class _Seen:
    """What the rays of a view meet first, and the plane of the skin there. near: one over the distance to the lens, which runs
    straight across a triangle in a picture (the distance itself does not); right, down: how it changes from ray to ray;
    square: the cosine that turns a step away from the lens into one square to the skin; casting: which casting of the metal,
    -1 where the ray stops at something else or at nothing."""
    near: np.ndarray
    right: np.ndarray
    down: np.ndarray
    square: np.ndarray
    casting: np.ndarray


def _along(direction) -> Camera:
    """From far away, looking against `direction`, one pixel per STEP_MM."""
    z = np.asarray(direction, float)
    up = np.array([0, 0, 1.0]) if z[2] == 0 else np.array([0, 1.0, 0])
    return Camera(np.stack([np.cross(up, z), up, z]), FAR_MM, FAR_MM / STEP_MM, 0.0, 0.0, 0, 0)


def views(order) -> dict[str, Camera]:
    """The free views for this kind of piece, by name."""
    return {name: _along(d) for name, d in (AXES | (UNDER if order.bangle else {})).items()}


def _fine(cam: Camera) -> Camera:
    """The photo's camera with one pixel per STEP_MM."""
    k = 1 / (STEP_MM * cam.px_per_mm)
    return replace(cam, focal=cam.focal * k, cx=cam.cx * k, cy=cam.cy * k, width=round(cam.width * k),
                   height=round(cam.height * k))


def _opaque(name: str) -> bool:
    return name != CLEAR_ENAMEL and 'Transmission Weight' not in finish.material(name)


def judged(piece: Piece) -> dict[str, list[str]]:
    """Which views `find` takes, and which it cannot and why: for versions.json."""
    free = list(views(piece.order))
    if piece.camera is None:
        return {'judged': free, 'not_judged': ['photo: the piece has no camera']}
    return {'judged': ['photo', *free], 'not_judged': []}


def _covers(piece: Piece) -> list[trimesh.Trimesh]:
    """What is no casting and lets no light through."""
    from .look import gems
    stones = gems([s for s in piece.stones if _opaque(s.material)])
    return [*stones, *(m for name, m in piece.fills if _opaque(name)),
            *(m for name, m in piece.findings if not _closes(piece.order, name, m))]


def _closes(order, name: str, mesh: trimesh.Trimesh) -> bool:
    """A bought part that is the casting's skin: declared welded in and dressed flush (Order.closed_by), and of the casting's
    own karat and colour, which a part that names no metal is (split.bought_parts). On two colours of gold it is not known
    which casting it closes, so none counts."""
    said = mesh.metadata.get('metal')
    return (name in dict(order.closed_by) and not order.second_colour
            and (said is None or said.startswith(f'gold_{order.karat}_{order.colour}')))


def _closing(piece: Piece) -> list[trimesh.Trimesh]:
    return [m for name, m in piece.findings if _closes(piece.order, name, m)]


def _glass(piece: Piece) -> list[tuple]:
    """The stones that are not covers: each as cut, with what `_returned` needs."""
    from .look import gems
    clear = [s for s in piece.stones if not _opaque(s.material)]
    return [(m, float(finish.material(s.material)['IOR']), np.asarray(s.position, float),
             np.asarray(s.direction, float) / np.linalg.norm(s.direction)) for m, s in zip(gems(clear), clear)]


LEAF = 4                  # facets in a box of a stone's tree that is not split further
PAD_MM = 1e-6             # a box is this much wider than its facets: `_hit` takes a ray 1e-9 of a facet outside it


def _tree(tris: np.ndarray) -> tuple:
    """A stone's facets in boxes within boxes, halved at the middle one along the box's longest side: a ray then tries the few
    facets whose boxes it crosses instead of all 400. (boxes (n, 2, 3); nodes (n, 2): the two boxes in it, or, where the first
    is -1 - k, the facets order[k : k + second]; order)."""
    middles, order = tris.mean(1), np.arange(len(tris))
    boxes, nodes = [None], [None]
    todo = [(0, 0, len(tris))]
    while todo:
        node, first, end = todo.pop()
        mine = order[first:end]
        corners = tris[mine].reshape(-1, 3)
        boxes[node] = corners.min(0) - PAD_MM, corners.max(0) + PAD_MM
        if len(mine) <= LEAF:
            nodes[node] = -1 - first, len(mine)
            continue
        axis = int(np.argmax(np.ptp(middles[mine], axis=0)))
        order[first:end] = mine[np.argsort(middles[mine, axis], kind='stable')]
        half, new = (first + end) // 2, len(nodes)
        nodes[node] = new, new + 1
        boxes += [None, None]
        nodes += [None, None]
        todo += [(new, first, half), (new + 1, half, end)]
    return np.asarray(boxes, float), np.asarray(nodes, np.int64), order


@nb.njit(cache=True)
def _crosses(o, d, box, best):
    """Whether the ray goes through the box before `best`."""
    near, far = 0.0, best
    for k in range(3):
        if d[k] == 0.0:
            if o[k] < box[0, k] or o[k] > box[1, k]:
                return False
            continue
        one, two = (box[0, k] - o[k]) / d[k], (box[1, k] - o[k]) / d[k]
        near, far = max(near, min(one, two)), min(far, max(one, two))
    return near <= far


@nb.njit(cache=True)
def _hit(o, d, corner, e1, e2, boxes, nodes, order, skip):
    """(distance, face, facets tried) of the nearest triangle ahead on the ray, face -1 where there is none; of two met at
    the same distance, the one that comes first. corner, e1, e2: each triangle's first corner and its two edges from it."""
    best, face, tried = np.inf, -1, 0
    stack = np.empty(64, np.int64)
    stack[0], top = 0, 1
    while top:
        top -= 1
        node = stack[top]
        if not _crosses(o, d, boxes[node], best):
            continue
        if nodes[node, 0] >= 0:
            stack[top], stack[top + 1] = nodes[node, 0], nodes[node, 1]
            top += 2
            continue
        first = -1 - nodes[node, 0]
        for k in order[first:first + nodes[node, 1]]:
            if k == skip:
                continue
            tried += 1
            ux, uy, uz, vx, vy, vz = e1[k, 0], e1[k, 1], e1[k, 2], e2[k, 0], e2[k, 1], e2[k, 2]
            hx, hy, hz = d[1] * vz - d[2] * vy, d[2] * vx - d[0] * vz, d[0] * vy - d[1] * vx
            det = ux * hx + uy * hy + uz * hz
            if abs(det) < 1e-12:
                continue
            sx, sy, sz = o[0] - corner[k, 0], o[1] - corner[k, 1], o[2] - corner[k, 2]
            u = (sx * hx + sy * hy + sz * hz) / det
            qx, qy, qz = sy * uz - sz * uy, sz * ux - sx * uz, sx * uy - sy * ux
            v = (d[0] * qx + d[1] * qy + d[2] * qz) / det
            t = (vx * qx + vy * qy + vz * qz) / det
            if u >= -1e-9 and v >= -1e-9 and u + v <= 1 + 1e-9 and 1e-7 < t and (t < best or (t == best and k < face)):
                best, face = t, k
    return best, face, tried


def _returned(origins, dirs, tris, normals, n, girdle, up):
    """True for every ray that total internal reflection sends back out of the stone above its girdle. normals: outward."""
    return _traced(origins, dirs, tris, normals, n, girdle, up)[0]


def _traced(origins, dirs, tris, normals, n, girdle, up):
    """`_returned`, with the facets tried and the stretches of ray searched."""
    facets = tris[:, 0].copy(), tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    return _bounced(origins, dirs, (*facets, *_tree(tris)), normals, n, girdle, up)


@nb.njit(cache=True)
def _bounced(origins, dirs, stone, normals, n, girdle, up):
    out = np.zeros(len(dirs), np.bool_)
    tried, segments = 0, 0
    corner, e1, e2, boxes, nodes, order = stone
    for i in range(len(dirs)):
        view = dirs[i] / np.linalg.norm(dirs[i])
        t, face, count = _hit(origins[i], view, corner, e1, e2, boxes, nodes, order, -1)
        tried, segments = tried + count, segments + 1
        if face < 0:
            continue
        o = origins[i] + t * view
        m = normals[face]
        cos = -view.dot(m)
        if cos <= 0:
            continue
        d = view / n + (cos / n - np.sqrt(1 - (1 - cos * cos) / (n * n))) * m
        for _ in range(BOUNCES):
            t, face, count = _hit(o, d, corner, e1, e2, boxes, nodes, order, face)
            tried, segments = tried + count, segments + 1
            if face < 0:
                break
            o = o + t * d
            m = normals[face]
            cos = d.dot(m)
            if n * n * (1 - cos * cos) >= 1:           # past the critical angle: all of it stays inside
                d = d - 2 * cos * m
                continue
            leaving = n * d + (np.sqrt(1 - n * n * (1 - cos * cos)) - n * cos) * m
            out[i] = leaving.dot(view) < 0 and (o - girdle).dot(up) >= 0
            break
    return out, tried, segments


def _nearest_hit(o, d, tris):
    """(distance, face) as `_returned` finds them, for one ray."""
    facets = tris[:, 0].copy(), tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    return _hit(o, d, *facets, *_tree(tris), -1)[:2]


def _room(metal: trimesh.Trimesh, center: np.ndarray, axis: np.ndarray) -> float:
    """Radius of the widest rod along this line that touches no triangle: a flat wall is nearest in its middle, where it has
    no corner. 0: metal lies across the line."""
    across = np.linalg.svd(axis[None])[2][1:]
    a = (metal.triangles.view(np.ndarray) - center) @ across.T                # (faces, 3 corners, 2)
    edge = np.roll(a, -1, axis=1) - a
    along = np.clip(-(a * edge).sum(-1) / np.maximum((edge ** 2).sum(-1), 1e-300), 0, 1)
    side = a[..., 0] * edge[..., 1] - a[..., 1] * edge[..., 0]
    if ((side > 0).all(1) | (side < 0).all(1)).any():
        return 0.0
    return float(np.linalg.norm(a + along[..., None] * edge, axis=-1).min())


def _finger(piece: Piece) -> list[trimesh.Trimesh]:
    """What fills the opening of a ring or bangle when it is worn; nothing for any other piece, or where no bore is found."""
    if not (piece.order.bangle or piece.order.kind == 'ring'):
        return []
    frame = lighten.detect_frame(piece.metal, category(piece.order))
    if frame.kind != 'ring':
        return []
    room = _room(piece.metal, frame.center, frame.axis)
    if room == 0:
        return []                                       # the metal lies across the bore: nothing fits, everything is judged
    reach = np.linalg.norm(piece.metal.extents) * frame.axis
    return [trimesh.creation.cylinder(room, segment=(frame.center - reach, frame.center + reach), sections=FINGER_SIDES)]


def category(order) -> str | None:
    """The kind of piece as engine/lighten.py takes it. A bangle has a bore: lighten finds it like a finger hole."""
    return None if order.bangle else order.kind


def _window(cam: Camera, meshes) -> tuple[int, int, int, int]:
    """(left, top, width, height) in pixels round the meshes, with what lies one ray beside them (`_beside`); inside the photo
    where the camera has one."""
    px = np.concatenate([cam.project(m.vertices)[0] for m in meshes])
    lo, hi = np.floor(px.min(0)).astype(int) - 1, np.ceil(px.max(0)).astype(int) + 1
    if cam.width:
        lo, hi = np.maximum(lo, 0), np.minimum(hi, (cam.width, cam.height))
    return int(lo[0]), int(lo[1]), max(int(hi[0] - lo[0]), 0), max(int(hi[1] - lo[1]), 0)


def _overlap(window, own) -> tuple[int, int, int, int]:
    x, y = max(window[0], own[0]), max(window[1], own[1])
    return x, y, min(window[0] + window[2], own[0] + own[2]) - x, min(window[1] + window[3], own[1] + own[3]) - y


def _slopes(uvn: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """How a face's nearness changes per pixel to the right and down."""
    a, b, c = (uvn[faces[:, k]] for k in range(3))
    p, q = b - a, c - a
    area = p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]
    area = np.where(area == 0, np.inf, area)                              # seen edge-on: no ray meets it
    return np.column_stack([p[:, 2] * q[:, 1] - q[:, 2] * p[:, 1], q[:, 2] * p[:, 0] - p[:, 2] * q[:, 0]]) / area[:, None]


def _square(cam: Camera, window, near, right, down) -> np.ndarray:
    """The skin's plane is right*f*X + down*f*Y + c*Z = 1 in the camera's space: this is Z's share of its normal, along a ray."""
    x, y = (np.arange(n) + first + .5 for n, first in zip(window[2:], window[:2]))
    c = near - right * (x - cam.cx) - down * (y - cam.cy)[:, None]
    return near / np.sqrt(cam.focal ** 2 * (right ** 2 + down ** 2) + c ** 2)


def _seen(cam: Camera, scene: _Scene, window, floor: float) -> _Seen:
    """One mesh after the other, each in its own part of the window, nothing kept but the nearest so far. floor: the depth where
    a ray ends that passes everything."""
    shape = window[3], window[2]
    near, casting = np.full(shape, 1 / (cam.dist - floor)), np.full(shape, -1)
    right, down = np.zeros(shape), np.zeros(shape)
    meshes = [*((i, m) for i, m in enumerate(scene.castings)), *scene.closing, *((-1, m) for m in scene.covers)]
    for i, mesh in meshes:
        metal = i >= 0
        x, y, w, h = _overlap(window, _window(cam, [mesh]))
        if w <= 0 or h <= 0:
            continue
        px, depth = cam.project(mesh.vertices)
        uvn, faces = np.column_stack([px, 1 / (cam.dist - depth)]), np.asarray(mesh.faces)
        here = np.s_[y - window[1]:y - window[1] + h, x - window[0]:x - window[0] + w]
        new, face = nearest_face(uvn, faces, x, y, w, h)
        first = new > near[here] + (0 if metal else TIE_MM) * near[here] ** 2
        near[here][first], casting[here][first] = new[first], i
        right[here][first], down[here][first] = _slopes(uvn, faces)[face[first]].T
    for mesh, n, girdle, up in scene.glass:
        x, y, w, h = _overlap(window, _window(cam, [mesh]))
        if w <= 0 or h <= 0:
            continue
        px, depth = cam.project(mesh.vertices)
        uvn, faces = np.column_stack([px, 1 / (cam.dist - depth)]), np.asarray(mesh.faces)
        here = np.s_[y - window[1]:y - window[1] + h, x - window[0]:x - window[0] + w]
        new, face = nearest_face(uvn, faces, x, y, w, h)
        rows, cols = np.nonzero(new > near[here] + TIE_MM * near[here] ** 2)
        if not len(rows):
            continue
        lens, rays = cam.rays(np.column_stack([cols + x + .5, rows + y + .5]))
        hidden = _returned(np.broadcast_to(lens, rays.shape).astype(float).copy(), np.ascontiguousarray(rays, float),
                           np.ascontiguousarray(mesh.triangles, float), np.ascontiguousarray(mesh.face_normals, float),
                           n, girdle, up)
        rows, cols = rows[hidden], cols[hidden]
        near[here][rows, cols], casting[here][rows, cols] = new[rows, cols], -1
        slope = _slopes(uvn, faces)[face[rows, cols]]
        right[here][rows, cols], down[here][rows, cols] = slope[:, 0], slope[:, 1]
    return _Seen(near, right, down, _square(cam, window, near, right, down), casting)


def _places(cam: Camera, window, where: np.ndarray, seen: _Seen, poses) -> np.ndarray:
    """The delivered piece's points that the rays of `where` met; a posed casting is laid back first."""
    where = where & (seen.casting >= 0)
    rows, cols = np.nonzero(where)
    lens, rays = cam.rays(np.column_stack([cols + window[0] + .5, rows + window[1] + .5]))
    p = lens + rays * (1 / seen.near[where] / -(rays @ cam.rot[2]))[:, None]
    for i, pose in enumerate(poses):
        mine = seen.casting[where] == i
        back = np.linalg.inv(np.asarray(pose, float))
        p[mine] = p[mine] @ back[:3, :3].T + back[:3, 3]
    return p


def _beside(a: _Seen, b: _Seen, at) -> np.ndarray:
    """At these rays: does a ray next to it meet, in b, the skin that this one meets in a? The skin goes on along its plane."""
    rows, cols = at
    found = np.zeros(len(rows), bool)
    for dy, dx in BESIDE:
        y, x = rows + dy, cols + dx
        in_view = (y >= 0) & (x >= 0) & (y < a.near.shape[0]) & (x < a.near.shape[1])
        y, x = np.where(in_view, y, rows), np.where(in_view, x, cols)
        goes_on = a.near[at] + dy * a.down[at] + dx * a.right[at]
        off = np.abs(1 / np.where(goes_on > 0, goes_on, np.inf) - 1 / b.near[y, x]) * a.square[at]
        found |= in_view & (off <= DEPTH_MM) & ((a.casting[at] >= 0) == (b.casting[y, x] >= 0))
    return found


def _changed(was: _Seen, now: _Seen) -> tuple[np.ndarray, np.ndarray]:
    """(rays that see the metal gone or moved, how far square to the skin). Left out: a ray that still has beside it the skin
    it met before, where that skin's edge only moved over by a ray (what it meets now lay beside it before) or parted by a
    hairline one ray wide. A floor lost behind a slit, however narrow, is not beside it any more and counts."""
    moved = np.abs(1 / was.near - 1 / now.near) * was.square
    changed = (moved > DEPTH_MM) | ((was.casting >= 0) & (now.casting < 0))
    at = np.nonzero(changed)
    hairline = ~ndimage.binary_opening(changed, structure=np.ones((2, 2)))[at]
    changed[at] = ~(_beside(was, now, at) & (_beside(now, was, at) | hairline))
    return changed, moved


def _patches(changed: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(the patches a reader can see, as numbers in the picture; what changed in each in mm2, the bars between not counted)."""
    if not changed.any():
        return np.zeros(changed.shape, int), np.zeros(0)
    joined, n = ndimage.label(ndimage.distance_transform_edt(~changed) <= JOIN_MM / STEP_MM / 2, structure=np.ones((3, 3)))
    parts = np.where(changed, joined, 0)
    area = np.bincount(parts.ravel(), minlength=n + 1) * STEP_MM ** 2
    area[0] = 0
    if (area >= AREA_MM2).any():
        return np.where(area[parts] >= AREA_MM2, parts, 0), area[area >= AREA_MM2]
    # no patch by itself: the spots an eye resolves (two rays both ways) are added up, wherever they lie
    spots = ndimage.binary_opening(changed, structure=np.ones((2, 2)))
    parts = np.where(spots, joined, 0)
    area = np.bincount(parts.ravel(), minlength=n + 1) * STEP_MM ** 2
    area[0] = 0
    if area.sum() < AREA_MM2:
        return np.zeros(changed.shape, int), np.zeros(0)
    return parts, area[area > 0]


def _laid(piece: Piece) -> _Scene:
    """The piece as its photo shows it, the castings in the order of piece.poses."""
    castings = [piece.metal]
    if piece.poses:
        castings = [c.copy().apply_transform(p) for c, p in zip(_castings(piece.metal), piece.poses, strict=True)]
    moved = as_photographed(piece)
    closing = [(nearest_casting(castings, m.vertices), m) for m in _closing(moved)]
    return _Scene(castings, _covers(moved), _glass(moved), closing)


def _worn_together(castings: list, piece: Piece) -> np.ndarray:
    """A number per casting, the same for those that hang in each other: links, or halves on one bought pin, reach into each
    other's boxes. The earrings of a pair never do, however close the file lays them, unless an assembly says so."""
    if piece.order.kind == 'earrings' and piece.assembly is None:
        return np.arange(len(castings))
    lo, hi = np.stack([m.bounds for m in [*castings, *(m for _, m in piece.findings)]]).transpose(1, 0, 2)
    touch = ((lo[:, None] <= hi[None]) & (lo[None] <= hi[:, None])).all(-1)
    return connected_components(touch)[1][:len(castings)]


def _worn(standard: Piece, lighter: Piece) -> list[tuple[_Scene, _Scene]]:
    """(standard, lighter) of every part that is worn by itself, with its own stones, enamel and bought parts."""
    castings = _castings(standard.metal)
    together, finger = _worn_together(castings, standard), _finger(standard)

    def mine(things, group, mesh=lambda x: x) -> list:
        return [x for x in things if together[nearest_casting(castings, mesh(x).vertices)] == group]
    def scene(metal, piece, g) -> _Scene:
        return _Scene(mine(metal, g), [*mine(_covers(piece), g), *finger], mine(_glass(piece), g, lambda x: x[0]),
                      [(0, m) for m in mine(_closing(piece), g)])     # worn: no poses, so any casting of the group will do
    return [(scene(castings, standard, g), scene(_castings(lighter.metal), lighter, g)) for g in np.unique(together)]


def _compare(name: str, cam: Camera, standard: _Scene, lighter: _Scene, poses=(), band=None) -> Loss | None:
    window = _window(cam, standard.castings)
    floor = min(cam.project(m.vertices)[1].min() for m in standard.castings) - 1
    was, now = (_seen(cam, scene, window, floor) for scene in (standard, lighter))
    changed, moved = _changed(was, now)
    if band is not None and (met := changed & (was.casting >= 0)).any():
        # a whole changed region or none of it: rays round a hole's rim are no further from the metal than a slimmer band's
        other = changed.copy()
        other[met] = ~band(_places(cam, window, met, was, poses))
        regions, _ = ndimage.label(changed, structure=np.ones((3, 3)))
        against = ndimage.binary_opening(other, structure=np.ones((2, 2)))
        changed &= np.isin(regions, np.unique(regions[against]))
    parts, area = _patches(changed)
    if not len(area):
        return None
    return Loss(name, len(area), float(area.sum()), float(moved[parts > 0].max()), _places(cam, window, changed, was, poses))


def _sections(metal: trimesh.Trimesh, center: np.ndarray, frame: np.ndarray) -> np.ndarray:
    """(radial thickness, width along the finger) of the metal in the half-plane at every BIN_DEG round the finger; nan where
    there is none. frame: two directions across the finger and the finger's own."""
    out = np.full((360 // BIN_DEG, 2), np.nan)
    for i in range(len(out)):
        a = np.radians((i + .5) * BIN_DEG)
        radial, tangent = np.cos(a) * frame[0] + np.sin(a) * frame[1], np.cos(a) * frame[1] - np.sin(a) * frame[0]
        lines = trimesh.intersections.mesh_plane(metal, tangent, center)
        if not len(lines):
            continue
        points = lines.reshape(-1, 3) - center
        points = points[points @ radial > 0]
        if len(points):
            out[i] = np.ptp(points @ radial), np.ptp(points @ frame[2])
    return out


def _angles(points: np.ndarray, center: np.ndarray, frame: np.ndarray) -> np.ndarray:
    """The section each point lies in."""
    p = points - center
    return (np.degrees(np.arctan2(p @ frame[1], p @ frame[0])) % 360 // BIN_DEG).astype(int) % (360 // BIN_DEG)


def _surface(mesh: trimesh.Trimesh) -> cKDTree:
    """The surface as points finer than the rays are apart."""
    count = min(int(mesh.area / (STEP_MM / 2) ** 2), 3_000_000)
    return cKDTree(trimesh.sample.sample_surface(mesh, count, seed=0)[0])


def _slimmer_band(standard: Piece, lighter: Piece):
    """For a ring that names its plain band (element_metal 'shank.plain'): a function that says which lost places are only
    that band made slimmer; else None. A place is, where (1) it is on the plain band, at an angle with no other element and no
    stone, (2) the section there lost at most SLIM_SHARE of its thickness and of its width, evenly with the sections beside
    it, and (3) the place is no further from the lighter metal than the section shrank: a dent, a hole or a notch is."""
    own = dict(standard.element_metal or ())
    if standard.order.kind != 'ring' or 'shank.plain' not in own or standard.poses:
        return None
    found = lighten.detect_frame(standard.metal, 'ring')
    if found.kind != 'ring':
        return None
    center, axis = found.center, found.axis / np.linalg.norm(found.axis)
    across = np.linalg.svd(axis[None])[2][1:]
    frame = np.vstack([across, axis])
    was, now = (_sections(p.metal, center, frame) for p in (standard, lighter))
    lost = was - now
    plain = np.isfinite(lost).all(1)
    for name, mesh in standard.element_metal:
        if name != 'shank.plain':
            plain[_angles(mesh.vertices, center, frame)] = False
    for stone in standard.stones:
        plain[_angles(np.asarray(stone.position, float)[None], center, frame)] = False
    fine = plain & (lost <= SLIM_SHARE * was).all(1)
    for step in (1, -1):
        beside = np.roll(plain, step)
        fine &= ~beside | (np.abs(lost - np.roll(lost, step, axis=0)) <= EVEN_MM).all(1)
    if not fine.any():
        return None
    band, rest = _surface(own['shank.plain']), _surface(lighter.metal)
    most = np.maximum(lost[:, 0], lost[:, 1] / 2).clip(0) + EVEN_MM

    def slimmed(places: np.ndarray) -> np.ndarray:
        at = _angles(places, center, frame)
        return fine[at] & (band.query(places)[0] <= STEP_MM) & (rest.query(places)[0] <= most[at])
    return slimmed


def _together(found: list[Loss]) -> Loss:
    """One view's losses on all the parts that are worn by themselves."""
    return Loss(found[0].view, sum(x.patches for x in found), sum(x.area_mm2 for x in found),
                max(x.deepest_mm for x in found), np.concatenate([x.points for x in found]))


def find(standard: Piece, lighter: Piece) -> list[Loss]:
    """What of the standard piece's metal is seen to be gone (or moved) in the lighter one, view by view. The castings are
    compared as cast: claws stand open in both. `judged` says which views these are."""
    found, band = [], _slimmer_band(standard, lighter)
    if standard.camera is not None:
        found.append([_compare('photo', _fine(standard.camera), _laid(standard), _laid(lighter), standard.poses, band)])
    worn = _worn(standard, lighter)
    found += [[_compare(name, cam, *pair, band=band) for pair in worn] for name, cam in views(standard.order).items()]
    return [_together(seen) for losses in found if (seen := [x for x in losses if x])]


def words(found: list[Loss]) -> str:
    """The losses as a reason says them."""
    return '; '.join(f'{x.view}: {x.area_mm2:.2f} mm2, up to {x.deepest_mm:.2f} mm deep' for x in found)

