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

from cad import freeform, freeform_blemish
from cad.freeform_types import FingerHole, Request

from .clay import Pose, Sketch


def general(sketch: Sketch, pose: Pose, bore_mm: float | None = None, *, kind: str = "ring",
            bodies: int = 1, draft: bool = False, hold=()) -> tuple[trimesh.Trimesh, dict]:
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
                                           framed=True, draft=draft, hold=list(hold)))
    if draft:
        return result.mesh, {**result.report, "draft": True, "blemish": {"graded": False}}
    blemish = freeform_blemish.check(result.mesh, result.placed)
    if not blemish["pass"]:
        worst = ", ".join(f"{p['mm2']} mm2 at {p['at']}" for p in blemish["worst"][:3])
        struts = result.report["stages"]["walls"]["bridges"]
        loose = "".join(f"; a loose part was joined by a strut {s['length_mm']} mm long from {s['points'][0]}: join it "
                        "in the form or take it out" for s in struts[:3])
        raise ValueError(f"the body is not the sketch's shape: {blemish['bad_mm2']} mm2 of surface the sketch does not "
                         f"have ({worst}){loose}: not delivered")
    return result.mesh, {**result.report, "blemish": blemish}
