"""The general body on the bench: a generated 3D form in, the same piece in the photo's pose and the order's size out,
as one closed solid (cad/freeform.py).

    result, cam, report = build(load(form), mask, 'ring', bore_mm=17.3)      # out: result.mesh, cam, report
"""
from __future__ import annotations

import numpy as np
import trimesh
from cad import freeform as FF
from cad.freeform_piece import pads_for, piece_size_mm
from scipy.spatial.transform import Rotation

from . import camera, clay, fit_photo

FIT_FACES = 20_000       # the outline is searched on a form this light: it is a few hundred pixels across
RING_KINDS = ('ring',)
FLAT = 0.35              # a form this thin against its next extent has a face of its own
FACE_LEAN_DEG = 30.0     # ... which is the piece's front when it is this near the lens's axis


def load(path) -> trimesh.Trimesh:
    """A generated form (GLB, STL, OBJ, PLY), welded."""
    return clay.load(path).mesh


def _face_of(mesh: trimesh.Trimesh) -> np.ndarray | None:
    """The turn that stands a flat piece on its own face (its thin axis to Z), or None. An outline cannot see a small
    lean of a flat thing (cos 4 degrees), so the lean goes to the camera and not into the piece."""
    pts, _ = trimesh.sample.sample_surface(mesh, 20_000, seed=0)
    axes = np.linalg.eigh(np.cov((pts - pts.mean(0)).T))[1]       # thinnest first
    width = np.ptp(pts @ axes, axis=0)
    thin = axes[:, 0] * np.sign(axes[2, 0] or 1.0)
    if width[0] > FLAT * width[1] or thin[2] < np.cos(np.radians(FACE_LEAN_DEG)):
        return None
    axis = np.cross(thin, [0.0, 0.0, 1.0])          # the smallest turn: no spin of the piece in the picture
    off = float(np.linalg.norm(axis))
    if off < 1e-9:
        return np.eye(3)
    return Rotation.from_rotvec(axis / off * np.arctan2(off, thin[2])).as_matrix()


def turned_to_photo(form: trimesh.Trimesh, cam: camera.Camera, size_mm: float) -> tuple[trimesh.Trimesh, camera.Camera]:
    """A flat-worn piece (pendant, brooch, earring) from a camera found on the form as it came: the form turned so
    that the lens looks along -Z with the photo's up as +Y (a flat piece: its face exactly to +Z), at `size_mm` across
    its largest extent, and the camera that lays the turned form on the same pixels."""
    seen = form.vertices @ cam.rot.T
    centre = (seen.min(0) + seen.max(0)) / 2
    at = seen - centre
    turn = _face_of(trimesh.Trimesh(at, form.faces, process=False))
    turn = np.eye(3) if turn is None else turn
    at = at @ turn.T
    off = (at.min(0) + at.max(0)) / 2
    k = size_mm / float(np.ptp(at, axis=0).max())
    placed = trimesh.Trimesh((at - off) * k, form.faces, process=False)
    middle = centre + off @ turn                        # the placed origin in the first camera's frame
    near = cam.dist - middle[2]
    moved = camera.Camera(turn.T, float(near * k), cam.focal, float(cam.cx + middle[0] * cam.focal / near),
                          float(cam.cy - middle[1] * cam.focal / near), cam.width, cam.height, cam.overlap)
    return placed, moved


def place(form: trimesh.Trimesh, mask: np.ndarray, kind: str, *, bore_mm: float | None = None,
          size_mm: float | None = None, order: dict | None = None, cam: camera.Camera | None = None,
          pose: clay.Pose | None = None, marks=()) -> tuple[trimesh.Trimesh, camera.Camera]:
    """The form in the piece's frame at the ordered size, and the photo's camera on it.

    pose: from bench.clay.fit (clicks), with its `cam`. Else a ring is stood on its finger hole at `bore_mm`; `cam` may
    come from camera.fit_ring, else it is found from the outline. Any other kind is turned as the photo shows it
    (fit_photo.auto_camera, `marks` where the outline fits two ways) and sized by `size_mm` or a bracelet's ordered
    length."""
    if pose is not None:
        if cam is None:
            raise ValueError('a pose from clay.fit goes with the camera it was fitted through: give `cam`')
        return trimesh.Trimesh(pose.place(form.vertices), form.faces, process=False), cam
    light = FF.lightened(form, FIT_FACES)
    if kind in RING_KINDS:
        if bore_mm is None:
            raise ValueError('a ring needs the ordered inner diameter (bore_mm)')
        placed, info = FF.place_sketch(form, FF.Request(part=kind, kind=kind, finger_hole=FF.FingerHole(bore_mm)))
        if not info.get('hole_found_mm'):
            raise ValueError('no finger hole found in the form: place it by clicks (bench.clay.fit) and give `pose`')
        return placed, cam or fit_photo.auto_camera(FF.lightened(placed, FIT_FACES), mask, marks)
    if size_mm is None and kind == 'bracelet' and (order or {}).keys() & {'length_mm', 'wrist_mm'}:
        size_mm = piece_size_mm(kind, order)
    if size_mm is None:
        raise ValueError(f'nothing says how large this {kind} is: give size_mm, its largest extent '
                         '(read off the photo from a stone or a chain of known size, and written in the notes)')
    return turned_to_photo(form, cam or fit_photo.auto_camera(light, mask, marks), size_mm)


def build(form: trimesh.Trimesh, mask: np.ndarray, kind: str, *, bore_mm: float | None = None,
          size_mm: float | None = None, order: dict | None = None, cam: camera.Camera | None = None,
          pose: clay.Pose | None = None, marks=(), karat: int = 18, symmetry: str | None = None, bodies: int = 1,
          seats=()) -> tuple[FF.FreeformResult, camera.Camera, dict]:
    """(result, camera, report) of the piece: the solid, the photo's camera on it, and how well they lie."""
    placed, cam = place(form, mask, kind, bore_mm=bore_mm, size_mm=size_mm, order=order, cam=cam, pose=pose,
                        marks=marks)
    hole = FF.FingerHole(bore_mm) if kind in RING_KINDS else None
    request = FF.Request(part=kind, kind=kind, size_mm=float(placed.extents.max()), finger_hole=hole,
                         pads=pads_for(kind), symmetry=symmetry, bodies=bodies, karat=karat, seats=list(seats),
                         framed=True)
    result = FF.build(placed, request)
    seen = fit_photo.shadow(cam, result.mesh, mask.shape[1])
    overlap = float((seen & mask).sum() / max((seen | mask).sum(), 1))
    return result, cam, {'overlap_with_photo': round(overlap, 4), 'build': result.report}
