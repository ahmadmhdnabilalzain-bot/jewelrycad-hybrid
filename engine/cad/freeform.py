"""The general body (brief 01, analysis/proof_plan): any metal shape that no builder covers, rebuilt from the 3D
sketch as one closed, smooth solid with exact functional CAD on it. The sketch is measured, never delivered
(ledger #59): every delivered vertex comes from a rebuilt volume, a fitted subdivision surface or exact CAD.

    result = build(sketch_mesh, Request(part="motif", kind="pendant", size_mm=25, pads=[Pad("bail")]))
    result.mesh            # the delivered trimesh, mm
    result.solid           # the same as a manifold3d solid (for booleans with exact parts)
    result.stones          # cad.types.StonePlacement of every seat cut
    result.report          # what the general path built, what is exact CAD, distances from the sketch, seconds

Steps, each in its own module:
  1. place      the sketch in the canonical frame at the ordered size (a ring: its hole becomes the order's)
  2. walls      cad/freeform_walls.py    one closed volume, `request.bodies` bodies, nothing under the wall floor
     band       cad/freeform_function.py the metal a finger band still needs, added under the surface fit
  3. surface    cad/freeform_surface.py  Catmull-Clark surface with creases (cad/sculpt.py's steps)
  4. snap       cad/freeform_snap.py     flat stays flat, round stays round, straight stays straight
  5. function   cad/freeform_function.py finger hole, seats, back, bail / post / clasp pads: exact CAD
  6. measure    largest distance from the sketch, bodies, volume

The interface with exact parts is `Request` (cad/freeform_types.py): FingerHole, Seat, Back, Pad. Any failure is a
FreeformError naming the step, the part and the number; nothing falls back silently.

Frame: cad/types.py (finger axis Y, head +Z, mm). Pure and deterministic: no network, no Tripo calls.
"""
from __future__ import annotations

import importlib
import time
from dataclasses import dataclass, field, replace

import fast_simplification
import numpy as np
import trimesh
from scipy.spatial import cKDTree

from cad import freeform_function as FN
from cad import freeform_snap as SN
from cad import freeform_surface as SF
from cad import freeform_walls as W
from cad.freeform_types import Back, FingerHole, FreeformError, Pad, Request, Seat  # noqa: F401 - the public API
from cad.freeform_types import MAX_ADDED_SHARE
from cad.types import Part, StonePlacement

SNAP_TOL_MM = 0.12         # a face, tube or edge the sketch holds within this is meant as one (Tripo noise ±0.05)
DISTANCE_SAMPLES = 200_000
NOMINAL_MM = 22.0          # a sketch arrives at no size of its own: the ring hole is searched at this extent
SKETCH_FACES = 400_000     # a sketch is read at this many faces: a 3D model has no detail under 0.5 mm, and at 2 M
#                            faces the repair, the hole search and the walls took minutes (CB03 270 s)


@dataclass
class FreeformResult:
    mesh: trimesh.Trimesh
    solid: object                                  # manifold3d.Manifold
    stones: list[StonePlacement] = field(default_factory=list)
    report: dict = field(default_factory=dict)
    placed: trimesh.Trimesh | None = None          # the sketch in the delivered frame: what `mesh` is compared with
    band: trimesh.Trimesh | None = None            # the finger band added where the sketch has none: declared, not sketch

    def to_part(self, name: str, role: str = "ornament") -> Part:
        """The body as one part of a cad.types.Assembly (its functional CAD already applied)."""
        return Part(name=name, role=role, shape=self.solid, stones=list(self.stones),
                    meta={"path": "general", **{k: self.report[k] for k in ("general", "max_from_sketch_mm")}})


def _engine(name: str):
    return importlib.import_module(name)


def load_sketch(path) -> trimesh.Trimesh:
    """A sketch file (GLB, STL, OBJ, PLY) as one welded triangle mesh."""
    mesh = trimesh.load(str(path), force="mesh")
    mesh.merge_vertices()
    return mesh


def lightened(sketch: trimesh.Trimesh, faces: int = SKETCH_FACES) -> trimesh.Trimesh:
    """`sketch` at no more than `faces` triangles, the surface within a few microns. Welded by position first: a
    GLB keeps its texture seams apart, and simplification tears the surface open along them."""
    if len(sketch.faces) <= faces:
        return sketch
    welded = trimesh.Trimesh(sketch.vertices, sketch.faces, process=False)
    welded.merge_vertices()
    v, f = fast_simplification.simplify(np.asarray(welded.vertices, np.float32), np.asarray(welded.faces, np.int32),
                                        target_count=faces, agg=5)
    return trimesh.Trimesh(np.asarray(v, float), np.asarray(f), process=False)


def place_sketch(sketch: trimesh.Trimesh, request: Request) -> tuple[trimesh.Trimesh, dict]:
    """The sketch in the canonical frame at the ordered size. With a finger hole: the engine's own canonicalise
    finds the hole, and the sketch is scaled until that hole is the order's. A sketch without a findable hole (a
    closed or covered bore) is scaled to `size_mm` and the report says so."""
    if len(sketch.faces) < 4 or not np.isfinite(sketch.vertices).all() or sketch.extents.max() <= 0:
        raise FreeformError("place", request.part, f"the sketch has {len(sketch.faces)} faces and no usable extent")
    mesh = lightened(sketch).copy()
    if request.framed:
        return mesh, {"framed": True, "extents_mm": np.round(mesh.extents, 2).tolist()}
    hole = request.finger_hole
    mesh.apply_translation(-mesh.bounds.mean(axis=0))
    mesh.apply_scale((request.size_mm or NOMINAL_MM) / mesh.extents.max())
    info = {"extents_mm": np.round(mesh.extents, 2).tolist()}
    if hole is None:
        return mesh, info
    repair = _engine("repair")
    if not repair._ok(repair.to_manifold(mesh)):
        # canonicalise needs a closed manifold where it clears the bore (CB05): repaired first, as engine/job.py does
        mesh, done = repair.repair(mesh, floor=False)
        if not done.get("watertight"):
            raise FreeformError("place", request.part, f"the sketch cannot be repaired to a closed mesh "
                                                       f"({len(sketch.faces)} faces)")
        mesh = lightened(mesh)                     # the voxel remesh of the repair comes back at millions of faces
        info["repaired_before_frame"] = True
    placed, rep = _engine("pipeline").canonicalise(mesh)
    info["frame"] = rep["source"]
    if rep["source"].startswith("rough (no finger hole"):
        if request.size_mm is None:
            raise FreeformError("place", request.part, "no finger hole found in the sketch and no size_mm given")
        info["hole_found_mm"] = None
        return placed, info
    scale = hole.id_mm / rep["id_mm"]
    placed.apply_scale(scale)
    info.update(hole_found_mm=rep["id_mm"], scale=round(float(scale), 4),
                extents_mm=np.round(placed.extents, 2).tolist())
    return placed, info


def _mirror_plane(mesh: trimesh.Trimesh, request: Request):
    if request.symmetry != "mirror":
        return None
    return _engine("symmetry").detect(mesh, ring=request.finger_hole is not None)[0][1]


DRAFT_EDGE_MM = 0.10           # a draft's delivered edge (full: 0.05) and voxel pitch (full: 0.06)
DRAFT_PITCH_MM = 0.09


def _surface(volume: trimesh.Trimesh, request: Request) -> tuple[trimesh.Trimesh, list[dict]]:
    """Every body of the clean volume as its own subdivision surface."""
    cage_mm, final_edge = SF.edges_for(volume.area, finest_mm=DRAFT_EDGE_MM if request.draft else 0.0)
    bodies = volume.split(only_watertight=False) if request.bodies > 1 else [volume]
    fitted, infos = [], []
    for i, body in enumerate(bodies):
        out, info = SF.fit_surface(body, cage_mm, final_edge, f"{request.part}#{i}")
        fitted.append(out)
        infos.append({**info, "edge_mm": round(final_edge, 3)})
    return trimesh.util.concatenate(fitted) if len(fitted) > 1 else fitted[0], infos


def distances(a: trimesh.Trimesh, b: trimesh.Trimesh, seed: int = 0) -> dict:
    """Distance of a's surface from b's surface, mm: the maximum and the 99th percentile (point samples)."""
    pa, _ = trimesh.sample.sample_surface(a, DISTANCE_SAMPLES, seed=seed)
    pb, _ = trimesh.sample.sample_surface(b, 4 * DISTANCE_SAMPLES, seed=seed + 1)
    d, _ = cKDTree(pb).query(pa, workers=-1)
    return {"max": round(float(d.max()), 3), "p99": round(float(np.percentile(d, 99)), 3)}


def build(sketch: trimesh.Trimesh, request: Request, lay_seats=None) -> FreeformResult:
    """One closed, smooth, functional solid from the sketch (see the module docstring). lay_seats(body) -> [Seat]:
    called with the finished surface when the seats' places depend on it."""
    t0 = time.time()
    stages: dict = {}

    def done(name: str, **info):
        stages[name] = {"s": round(time.time() - t0, 1), **info}

    placed, info = place_sketch(sketch, request)
    done("place", **info)
    volume, info = W.solidify(placed, request.shape_floor_mm, request.bodies, _mirror_plane(placed, request),
                              hold=request.hold,
                              **({"pitch": DRAFT_PITCH_MM} if request.draft else {}))
    done("walls", **info)
    if info["thickened_mm3"] > MAX_ADDED_SHARE * info["volume_in_mm3"]:
        raise FreeformError("walls", request.part,
                            f"walls of {request.shape_floor_mm} mm would add {info['thickened_mm3']:.1f} mm3 to "
                            f"{info['volume_in_mm3']:.1f} mm3 ({100 * info['thickened_mm3'] / info['volume_in_mm3']:.0f} %), "
                            f"most around {tuple(info['thickened_at'] or ())} mm: not built")
    band, remarks = None, []
    if request.finger_hole is not None:
        before = SF._manifold_of(volume)
        solid, info = FN.fill_band(before, request.finger_hole)
        request = replace(request, band_known=info.pop("known"))
        if info["sectors_filled"]:
            band = _engine("seats").manifold_to_trimesh(solid - before)
            degrees = info["sectors_filled"] * 360 / FN.BAND_SECTORS
            remarks.append(f"band added round the finger hole over {degrees:.0f} degrees ({info['added_mm3']:.0f} mm3): "
                           f"the sketch holds less than {request.finger_hole.min_band_mm} mm there. Where the photo hides "
                           "the underside, this plain polished band is our choice: check the photo does not show it open, "
                           "or show grooves or work on it that the band does not have")
        volume = _engine("seats").manifold_to_trimesh(solid)
        done("band", **info)
    body, infos = _surface(volume, request)
    done("surface", bodies=infos)
    body, info = SN.snap(body, volume, SNAP_TOL_MM)
    done("snap", **info)
    if lay_seats is not None:
        request = replace(request, seats=lay_seats(body))
    solid = SF._manifold_of(body)
    if solid.status().name != "NoError" or solid.is_empty():
        raise FreeformError("surface", request.part, f"the fitted surface is not a solid: {solid.status().name}")
    solid, stones, elements = FN.apply(solid, request)
    done("function", elements=len(elements))
    # exact CAD can graze the surface: the delivered file is closed and free of pinch edges like the fitted surface
    mesh, seal = SF.sealed(_engine("seats").manifold_to_trimesh(solid), request.part, "function")
    solid = SF._manifold_of(mesh)
    found = len(solid.decompose())
    if found != request.bodies:
        raise FreeformError("measure", request.part, f"{found} bodies, the piece is made of {request.bodies}")
    from_sketch = distances(body, placed)
    done("measure")
    report = {"general": [request.part], "exact": elements, "stages": stages, "bodies": found,
              "max_from_sketch_mm": from_sketch["max"], "p99_from_sketch_mm": from_sketch["p99"],
              "sketch_missed_p99_mm": distances(placed, body)["p99"], "volume_mm3": round(float(solid.volume()), 1),
              "faces": len(mesh.faces), "seal": seal, "extents_mm": np.round(mesh.extents, 2).tolist(),
              "seconds": round(time.time() - t0, 1), "remarks": remarks}
    return FreeformResult(mesh, solid, stones, report, placed, band)
