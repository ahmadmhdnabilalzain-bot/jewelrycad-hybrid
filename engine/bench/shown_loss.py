"""Where a lighter version shows that metal is gone: standard against lighter, by geometry, never by pictures.

    found = shown_loss.find(piece, lighter)         # [Loss('photo', patches=2, area_mm2=1.9, deepest_mm=1.4, ..)], [] = alike
    [loss.report() for loss in found]               # for the sign-off: no place on the model
    lighten.keep_visible(field, found[0].points)    # the places themselves, to leave that metal in (bench.versions)

Every ray of a view stops at the first thing it cannot pass. Where the lighter piece stops it more than DEPTH_MM further
off (or nearer), over one patch of at least AREA_MM2, a reader sees the change; that the ray first went through an openwork
head or a hole makes no difference.

Views: the photo's own camera with all it sees, the inside of a band too, for that picture is what the buyer compares. Then
from far away along the piece's axes (frames: bench/__init__, cad/pendants, cad/bracelets), as it is worn:
    ring                         finger +Y, head +Z     both band faces, both ends and the top; not from -Z, the palm
    pendant, earrings, chain     face +Z, hangs +Y      the front and its four edges; not from -Z, the side on the body
    bangle, cuff                 turns on the wrist     from all six: it has no back
In these a finger (a wrist) fills the opening, so the finger side, where an open back belongs, is never judged: past a narrow
shank one looks straight onto the inside of a wide head. It is the bore that lighten cuts from, as wide as the metal lets it be.

What stops a ray besides the metal: enamel, opaque stones (onyx, pearl, coral ..) and bought parts, for nothing shows through
them. A transparent stone does NOT: a pale, tilted or step cut stone and the hole under its culet show what lies behind, so
metal seen that way is kept. That costs a little gold and can never pass a hollow that shows.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import trimesh
from scipy import ndimage

import lighten

from . import finish
from .camera import Camera
from .piece import Piece, _castings, as_photographed
from .stones_seen import nearest_face

STEP_MM = 0.05            # between two rays: under the 0.07 mm (1 arc minute) an eye tells apart at 25 cm
# The skin moved by more than 0.05 mm, measured square to it, and 0.01 for the facets of two meshes of one curved skin
DEPTH_MM = 0.06
# A round spot of 0.36 mm, as large as a pave bead: 14 px on the 1200 px pictures of bench.judging of a 30 mm piece, and five
# times what an eye tells apart at 25 cm. CB06's channel, called bars behind the nose, showed 3.8 mm2 in two patches.
AREA_MM2 = 0.10
NARROW = np.ones((3, 3), bool)    # rays: a line thinner than 0.15 mm is the outline's own shift, not a patch
FINGER_SIDES = 256
FAR_MM = 1e5                      # a lens so far off that its rays run parallel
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
class _Seen:
    """What the rays of a view meet first. depth: towards the lens; square: cosine between ray and skin; casting: which
    casting of the metal, -1 where the ray stops at something else or at nothing."""
    depth: np.ndarray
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
    return replace(cam, focal=cam.focal * k, cx=cam.cx * k, cy=cam.cy * k, width=round(cam.width * k), height=round(cam.height * k))


def _opaque(name: str) -> bool:
    return name != CLEAR_ENAMEL and 'Transmission Weight' not in finish.material(name)


def _covers(piece: Piece) -> list[trimesh.Trimesh]:
    """What is no casting and lets no light through."""
    from .look import gems
    stones = gems([s for s in piece.stones if _opaque(s.material)])
    return [*stones, *(m for name, m in piece.fills if _opaque(name)), *(m for _, m in piece.findings)]


def _finger(piece: Piece) -> list[trimesh.Trimesh]:
    """What fills the opening of a ring or bangle when it is worn; nothing for any other piece, or where no bore is found."""
    if not (piece.order.bangle or piece.order.kind == 'ring'):
        return []
    frame = lighten.detect_frame(piece.metal, category(piece.order))
    if frame.kind != 'ring':
        return []
    out = piece.metal.vertices.view(np.ndarray) - frame.center
    room = np.linalg.norm(out - np.outer(out @ frame.axis, frame.axis), axis=1).min()
    reach = np.linalg.norm(piece.metal.extents) * frame.axis
    return [trimesh.creation.cylinder(room, segment=(frame.center - reach, frame.center + reach), sections=FINGER_SIDES)]


def category(order) -> str | None:
    """The kind of piece as engine/lighten.py takes it. A bangle has a bore: lighten finds it like a finger hole."""
    return None if order.bangle else order.kind


def _window(cam: Camera, meshes) -> tuple[int, int, int, int]:
    """(left, top, width, height) in pixels round the meshes, inside the photo where the camera has one."""
    px = np.concatenate([cam.project(m.vertices)[0] for m in meshes])
    lo, hi = np.floor(px.min(0)).astype(int), np.ceil(px.max(0)).astype(int)
    if cam.width:
        lo, hi = np.maximum(lo, 0), np.minimum(hi, (cam.width, cam.height))
    return int(lo[0]), int(lo[1]), max(int(hi[0] - lo[0]), 0), max(int(hi[1] - lo[1]), 0)


def _first(cam: Camera, mesh: trimesh.Trimesh, window) -> tuple[np.ndarray, np.ndarray]:
    """(depth, cosine between ray and skin) of the first wall. One over the distance runs straight across a triangle in a
    picture, the distance itself does not."""
    px, depth = cam.project(mesh.vertices)
    near, face = nearest_face(np.column_stack([px, 1 / (cam.dist - depth)]), np.asarray(mesh.faces), *window)
    lens = cam.rot[2] * cam.dist
    corners = mesh.vertices.view(np.ndarray)[mesh.faces[face]]
    normal, ray = np.cross(corners[..., 1, :] - corners[..., 0, :], corners[..., 2, :] - corners[..., 0, :]), corners[..., 0, :] - lens
    length = np.linalg.norm(normal, axis=-1) * np.linalg.norm(ray, axis=-1)
    square = np.abs((normal * ray).sum(-1)) / np.maximum(length, 1e-300)
    met = face >= 0
    return np.where(met, cam.dist - 1 / np.where(met, near, 1.0), -np.inf), np.where(met, square, 1.0)


def _seen(cam: Camera, castings, covers, window) -> _Seen:
    layers = [_first(cam, m, window) for m in (*castings, *covers)]
    depth, square = (np.stack(k) for k in zip(*layers))
    top = depth.argmax(0)
    here = np.take_along_axis(depth, top[None], 0)[0]
    return _Seen(here, np.take_along_axis(square, top[None], 0)[0],
                 np.where((top < len(castings)) & np.isfinite(here), top, -1))


def _places(cam: Camera, window, where: np.ndarray, seen: _Seen, poses) -> np.ndarray:
    """The delivered piece's points that the rays of `where` met; a posed casting is laid back first."""
    where = where & (seen.casting >= 0)
    rows, cols = np.nonzero(where)
    lens, rays = cam.rays(np.column_stack([cols + window[0] + .5, rows + window[1] + .5]))
    p = lens + rays * ((cam.dist - seen.depth[where]) / -(rays @ cam.rot[2]))[:, None]
    for i, pose in enumerate(poses):
        mine = seen.casting[where] == i
        back = np.linalg.inv(np.asarray(pose, float))
        p[mine] = p[mine] @ back[:3, :3].T + back[:3, 3]
    return p


def _patches(moved: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(the patches a reader can see, as numbers in the picture; their areas in mm2)."""
    parts, n = ndimage.label(ndimage.binary_opening(moved, structure=NARROW), structure=NARROW)
    area = np.bincount(parts.ravel(), minlength=n + 1) * STEP_MM ** 2
    area[0] = 0
    return np.where(area[parts] >= AREA_MM2, parts, 0), area[area >= AREA_MM2]


def _laid(piece: Piece) -> list[trimesh.Trimesh]:
    """The castings as the view shows them, in the order of piece.poses."""
    if not piece.poses:
        return [piece.metal]
    return [c.copy().apply_transform(p) for c, p in zip(_castings(piece.metal), piece.poses, strict=True)]


def _compare(name: str, cam: Camera, standard: Piece, lighter: Piece, worn_on=()) -> Loss | None:
    metal = _laid(standard), _laid(lighter)
    window = _window(cam, metal[0])
    was, now = (_seen(cam, m, [*_covers(as_photographed(p)), *worn_on], window) for m, p in zip(metal, (standard, lighter)))
    floor = min(cam.project(m.vertices)[1].min() for m in metal[0]) - 1        # where a ray ends that passes everything
    moved = np.abs(np.maximum(was.depth, floor) - np.maximum(now.depth, floor)) * was.square
    parts, area = _patches(moved > DEPTH_MM)
    if not len(area):
        return None
    return Loss(name, len(area), float(area.sum()), float(moved[parts > 0].max()),
                _places(cam, window, moved > DEPTH_MM, was, standard.poses))


def find(standard: Piece, lighter: Piece) -> list[Loss]:
    """What of the standard piece's metal is seen to be gone (or moved) in the lighter one, view by view. The castings are
    compared as cast: claws stand open in both."""
    photo = {'photo': _compare('photo', _fine(standard.camera), standard, lighter)} if standard.camera else {}
    apart = [replace(p, poses=()) for p in (standard, lighter)]
    finger = _finger(standard)
    free = {name: _compare(name, cam, *apart, finger) for name, cam in views(standard.order).items()}
    return [loss for loss in (photo | free).values() if loss]


def words(found: list[Loss]) -> str:
    """The losses as a reason says them."""
    return '; '.join(f'{x.view}: {x.area_mm2:.2f} mm2, up to {x.deepest_mm:.2f} mm deep' for x in found)
