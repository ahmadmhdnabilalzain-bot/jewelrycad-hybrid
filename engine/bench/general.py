"""A rough 3D form, posed on the photo, to one castable body in the photo's frame and size (engine/cad/freeform.py).

    sketch = clay.load('form.glb')
    pose = clay.fit(sketch, cam, clay.pick(sketch.rough, view, clay_px), photo_px, bore_mm, clay.find_hole(sketch, axis))
    metal, report = general.general(sketch, pose, bore_mm)          # or raises, naming what would be lost

For chunky sculpted solids only; agent/skills/general_body.md says what it ruins. Seats, holes and moving parts are
exact CAD, cut afterwards.
"""
from __future__ import annotations

import numpy as np
import trimesh
from scipy import ndimage

import seats
from cad import freeform, freeform_blemish
from cad.freeform_function import exact_shank, plain_shank
from cad.freeform_piece import pads_for
from cad.freeform_types import FingerHole, Request

from . import camera, fit_photo, openings
from .clay import Pose, Sketch

COVERED = 0.5           # a see-through opening of the sketch is dropped when the body covers this share of it
VIEWS = {"front": ((1, 0, 0), (0, 1, 0), (0, 0, 1)), "side": ((0, 0, -1), (0, 1, 0), (1, 0, 0)),
         "top": ((1, 0, 0), (0, 0, -1), (0, 1, 0))}      # rows of Camera.rot: right, up, towards the viewer
VIEW_PX = 800


def dropped_openings(sketch: trimesh.Trimesh, built: trimesh.Trimesh) -> list[dict]:
    """The see-through openings of the placed sketch, along the three axes, that the body has closed."""
    out = []
    for name, rows in VIEWS.items():
        rot = np.array(rows, float)
        seen = sketch.vertices @ rot.T
        middle = (seen.min(0) + seen.max(0)) / 2
        scale = 0.9 * VIEW_PX / float(np.ptp(seen[:, :2], axis=0).max())
        dist = 200.0 * float(sketch.extents.max())
        view = camera.Camera(rot, dist, scale * dist, float(VIEW_PX / 2 - middle[0] * scale),
                             float(VIEW_PX / 2 + middle[1] * scale), VIEW_PX, VIEW_PX)
        have = ndimage.binary_erosion(fit_photo.shadow(view, built))       # an edge is not metal that fills a hole
        for hole in openings.openings(fit_photo.shadow(view, sketch)):
            covered = float((have & hole["where"]).sum() / hole["px"])
            if covered > COVERED:
                out.append({"view": name, "at_px": [round(v) for v in hole["centre"]], "covered": round(covered, 2)})
    return out


def general(sketch: Sketch, pose: Pose, bore_mm: float | None = None, *, kind: str = "ring",
            bodies: int = 1, draft: bool = False, hold=(), shank=None) -> tuple[trimesh.Trimesh, dict]:
    """(metal, report) of the posed sketch rebuilt as one smooth closed body, mm, piece frame. `bore_mm`: the finger
    hole of a ring or bangle. Raises ValueError where the body would not be the sketch's shape: walls that add too
    much metal, or surface the sketch does not have (the blemish check).

    `hold`: ((x, y, z), radius) spheres, mm, round a named hole, wire or claw that is not thickened or closed.
    `draft`: about half the time, to see the shape and its distances. Its surface is too coarse to grade or deliver."""
    if kind == "ring" and not bore_mm:
        raise ValueError("a ring needs its finger size (bore_mm)")
    posed = trimesh.Trimesh(pose.place(sketch.mesh.vertices), sketch.mesh.faces, process=False)
    result = freeform.build(posed, Request(part=kind, kind=kind, size_mm=float(np.ptp(posed.bounds, axis=0).max()),
                                           finger_hole=FingerHole(bore_mm) if bore_mm else None, bodies=bodies,
                                           pads=pads_for(kind), framed=True, draft=draft, hold=list(hold)))
    mesh, report, reference = result.mesh, result.report, result.placed
    if shank:                              # a plain band is exact CAD, never the form's surface (rg193: it rippled)
        if not bore_mm:
            raise ValueError("an exact shank goes round a finger hole: give bore_mm")
        taper = isinstance(shank[0], (tuple, list))              # (degrees from the bottom, width, thickness) samples
        given = {"section": shank} if taper else {"width": shank[0], "thickness": shank[1]}
        joined, asked = (exact_shank(seats.trimesh_to_manifold(m), FingerHole(bore_mm), **given)
                         for m in (mesh, reference))
        if len(joined.decompose()) != 1:
            raise ValueError("the exact shank does not meet the body in one piece: check width and thickness")
        # graded against the sketch with the same band on it: the band was asked for, its join is still graded
        mesh, reference = seats.manifold_to_trimesh(joined), seats.manifold_to_trimesh(asked)
        said = {"section": [list(v) for v in shank]} if taper else {"width_mm": shank[0], "thickness_mm": shank[1]}
        # said for the sign-off's ripple check: bench.checklist.Order(..., **report["plain"])
        report = {**report, "shank": said, "plain": plain_shank(FingerHole(bore_mm), **given)}
    if draft:
        return mesh, {**report, "draft": True, "blemish": {"graded": False}}
    dropped = dropped_openings(result.placed, mesh)
    if dropped:
        where = ", ".join(f"{d['view']} view at {d['at_px']} px" for d in dropped[:3])
        raise ValueError(f"the body closes {len(dropped)} see-through openings of the sketch ({where}): not delivered")
    blemish = freeform_blemish.check(mesh, reference,
                                     pads=[e for e in report["exact"] if e["element"] == "pad"], band=getattr(result, "band", None))
    if not blemish["pass"]:
        worst = ", ".join(f"{p['mm2']} mm2 at {p['at']}" for p in blemish["worst"][:3])
        struts = report["stages"]["walls"]["bridges"]
        loose = "".join(f"; a loose part was joined by a strut {s['length_mm']} mm long from {s['points'][0]}: join it "
                        "in the form or take it out" for s in struts[:3])
        said = (f"{blemish['bad_mm2']} mm2 of surface the sketch does not have ({worst})"
                if blemish["bad_mm2"] > freeform_blemish.BAD_MM2 else "; ".join(blemish["failing"]))
        raise ValueError(f"the body is not the sketch's shape: {said}{loose}: not delivered")
    if (gone := freeform_blemish.lost_mm2(mesh, reference)) > freeform_blemish.LOST_MM2:
        raise ValueError(f"the body is missing {gone:.0f} mm2 of the sketch's surface: a part of the form is gone: "
                         "not delivered")
    return mesh, {**report, "blemish": blemish, "lost_mm2": round(gone, 2)}
