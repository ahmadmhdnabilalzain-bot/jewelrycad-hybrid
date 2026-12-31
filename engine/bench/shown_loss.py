"""Where a lighter version shows that metal is gone: standard against lighter, by geometry, never by pictures.

    found = shown_loss.find(piece, lighter)         # [Loss('photo', patches=2, area_mm2=1.9, deepest_mm=1.4, ..)], [] = alike
    [loss.report() for loss in found]               # for the sign-off: no place on the model
    lighten.keep_visible(field, found[0].points)    # the places themselves, to leave that metal in (bench.versions)

Every ray of a view stops at the first thing it cannot pass. Where the lighter piece stops it more than DEPTH_MM further
off (or nearer), or meets something else than metal, over at least AREA_MM2, a reader sees the change; that the ray first went
through an openwork head or a hole makes no difference. What changed behind a grille is one patch, not one per hole (JOIN_MM).
Spots too small to be a patch are added up over the view, however far apart, where each is at least two rays both ways
(0.1 mm, over what an eye tells apart): together AREA_MM2 of them is a loss. A ring that only got slimmer is no loss: where its outline moved in by no more than SHIFT_MM (`_slimmed`).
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
# A slimmer band is an honest way to a light ring: the outline moves in, nothing is lost. The furthest the outline of a signed
# light ring moved: rg173 0.10 (back of the band), rg230 0.18 (the band), rg154 0.25 (undersides of petals and arm). A skin
# that sank inside a face is lost depth and stays at DEPTH_MM. Rings only: the signed light pieces measured are rings (N5 and N6
# have no light version).
SHIFT_MM = 0.26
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
    return [*stones, *(m for name, m in piece.fills if _opaque(name)), *(m for _, m in piece.findings)]


def _glass(piece: Piece) -> list[tuple]:
    """The stones that are not covers: each as cut, with what `_returned` needs."""
    from .look import gems
    clear = [s for s in piece.stones if not _opaque(s.material)]
    return [(m, float(finish.material(s.material)['IOR']), np.asarray(s.position, float),
             np.asarray(s.direction, float) / np.linalg.norm(s.direction)) for m, s in zip(gems(clear), clear)]


@nb.njit(cache=True)
def _hit(o, d, tris, skip):
    """(distance, face) of the nearest triangle ahead on the ray, face -1 where there is none."""
    best, face = np.inf, -1
    for k in range(len(tris)):
        if k == skip:
            continue
        a = tris[k, 0]
        e1, e2 = tris[k, 1] - a, tris[k, 2] - a
        h = np.cross(d, e2)
        det = e1.dot(h)
        if abs(det) < 1e-12:
            continue
        s = o - a
        u = s.dot(h) / det
        q = np.cross(s, e1)
        v = d.dot(q) / det
        t = e2.dot(q) / det
        if u >= -1e-9 and v >= -1e-9 and u + v <= 1 + 1e-9 and 1e-7 < t < best:
            best, face = t, k
    return best, face


@nb.njit(cache=True)
def _returned(origins, dirs, tris, normals, n, girdle, up):
    """True for every ray that total internal reflection sends back out of the stone above its girdle. normals: outward."""
    out = np.zeros(len(dirs), np.bool_)
    for i in range(len(dirs)):
        view = dirs[i] / np.linalg.norm(dirs[i])
        t, face = _hit(origins[i], view, tris, -1)
        if face < 0:
            continue
        o = origins[i] + t * view
        m = normals[face]
        cos = -view.dot(m)
        if cos <= 0:
            continue
        d = view / n + (cos / n - np.sqrt(1 - (1 - cos * cos) / (n * n))) * m
        for _ in range(BOUNCES):
            t, face = _hit(o, d, tris, face)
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
    return out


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
    for i, mesh in enumerate([*scene.castings, *scene.covers]):
        metal = i < len(scene.castings)
        x, y, w, h = _overlap(window, _window(cam, [mesh]))
        if w <= 0 or h <= 0:
            continue
        px, depth = cam.project(mesh.vertices)
        uvn, faces = np.column_stack([px, 1 / (cam.dist - depth)]), np.asarray(mesh.faces)
        here = np.s_[y - window[1]:y - window[1] + h, x - window[0]:x - window[0] + w]
        new, face = nearest_face(uvn, faces, x, y, w, h)
        first = new > near[here] + (0 if metal else TIE_MM) * near[here] ** 2
        near[here][first], casting[here][first] = new[first], i if metal else -1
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
    return _Scene(castings, _covers(moved), _glass(moved))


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
    return [tuple(_Scene(mine(metal, g), [*mine(covers, g), *finger], mine(glass, g, lambda x: x[0]))
                  for metal, covers, glass in ((castings, _covers(standard), _glass(standard)),
                                               (_castings(lighter.metal), _covers(lighter), _glass(lighter))))
            for g in np.unique(together)]


def _compare(name: str, cam: Camera, standard: _Scene, lighter: _Scene, poses=(), ring=False) -> Loss | None:
    window = _window(cam, standard.castings)
    floor = min(cam.project(m.vertices)[1].min() for m in standard.castings) - 1
    was, now = (_seen(cam, scene, window, floor) for scene in (standard, lighter))
    changed, moved = _changed(was, now)
    if ring:
        changed &= ~_slimmed(cam, window, was, now, changed, standard, lighter, poses)
    parts, area = _patches(changed)
    if not len(area):
        return None
    return Loss(name, len(area), float(area.sum()), float(moved[parts > 0].max()), _places(cam, window, changed, was, poses))


def _slimmed(cam: Camera, window, was: _Seen, now: _Seen, changed: np.ndarray, standard: _Scene, lighter: _Scene,
             poses) -> np.ndarray:
    """The changed rays that only say the piece got slimmer. A whole changed region is that when it reaches the standard
    piece's own outline, every place in it is still within SHIFT_MM of the lighter metal, and what passes by the skin in it
    (further off than SHIFT_MM along the ray, or nothing) reaches the outline too. A dent inside a face does not reach the
    outline; a new hole or slot, also in a face that sank, passes by where there was none. Neither is slimming."""
    none = np.zeros(changed.shape, bool)
    if not (changed & (was.casting >= 0)).any():
        return none
    # the standard's own outline: a ray beside one that meets nothing, or a skin SHIFT_MM and more away
    depth = 1 / was.near
    edge = ndimage.binary_dilation(was.casting < 0, np.ones((3, 3)))
    edge |= (ndimage.maximum_filter(depth, 3) - depth > SHIFT_MM) | (depth - ndimage.minimum_filter(depth, 3) > SHIFT_MM)
    metal = changed & (was.casting >= 0)
    gone = np.zeros(changed.shape, bool)
    gone[metal] = _off(lighter.castings, _places(cam, window, metal, was, poses), was.casting[metal], poses) > SHIFT_MM
    with np.errstate(divide='ignore'):
        past = metal & ((now.casting < 0) | (1 / now.near - depth > SHIFT_MM))
    ring = np.ones((3, 3))
    spots, _ = ndimage.label(past, structure=ring)
    pierced = past & ~np.isin(spots, np.unique(spots[edge & past]))
    # metal where there was none: the same shift from the other side if it lies this close to the standard, else no slimming
    new = changed & (was.casting < 0)
    if (came := new & (now.casting >= 0)).any():
        new[came] = _off(standard.castings, _places(cam, window, came, now, poses), now.casting[came], poses) > SHIFT_MM
    # lone rays along an edge do not decide; a spot two rays both ways does
    against = ndimage.binary_opening(gone | pierced | new, structure=np.ones((2, 2)))
    regions, _ = ndimage.label(changed, structure=ring)
    slim = np.setdiff1d(np.unique(regions[edge & changed]), np.unique(regions[against]))
    return changed & np.isin(regions, slim[slim > 0])


def _off(castings: list, places: np.ndarray, which: np.ndarray, poses) -> np.ndarray:
    """How far each place is from the lighter metal's surface, which is sampled finer than the rays are apart."""
    meshes = [m if i >= len(poses) else m.copy().apply_transform(np.linalg.inv(np.asarray(poses[i], float)))
              for i, m in enumerate(castings)]
    both = trimesh.util.concatenate(meshes)
    count = int(both.area / (STEP_MM / 2) ** 2)
    points = trimesh.sample.sample_surface_even(both, count, seed=0)[0] if count < 200_000 else \
        trimesh.sample.sample_surface(both, min(count, 3_000_000), seed=0)[0]
    return cKDTree(points).query(places, distance_upper_bound=2 * SHIFT_MM)[0]


def _together(found: list[Loss]) -> Loss:
    """One view's losses on all the parts that are worn by themselves."""
    return Loss(found[0].view, sum(x.patches for x in found), sum(x.area_mm2 for x in found),
                max(x.deepest_mm for x in found), np.concatenate([x.points for x in found]))


def find(standard: Piece, lighter: Piece) -> list[Loss]:
    """What of the standard piece's metal is seen to be gone (or moved) in the lighter one, view by view. The castings are
    compared as cast: claws stand open in both. `judged` says which views these are."""
    found, ring = [], standard.order.kind == 'ring'
    if standard.camera is not None:
        found.append([_compare('photo', _fine(standard.camera), _laid(standard), _laid(lighter), standard.poses, ring)])
    worn = _worn(standard, lighter)
    found += [[_compare(name, cam, *pair, ring=ring) for pair in worn] for name, cam in views(standard.order).items()]
    return [_together(seen) for losses in found if (seen := [x for x in losses if x])]


def words(found: list[Loss]) -> str:
    """The losses as a reason says them."""
    return '; '.join(f'{x.view}: {x.area_mm2:.2f} mm2, up to {x.deepest_mm:.2f} mm deep' for x in found)
