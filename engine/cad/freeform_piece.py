"""The general body takes over a whole piece (brief 01): when the exact builders cannot carry a design (the intent's
`missing`, a PlanGap, a kind with no builder), the piece is built from the 3D sketch with exact CAD on top, so the job
never stops and nothing is left out without a word.

    asm, rep, mesh, placed = build_piece(spec, sketch, id_mm=17.3, karat=18, intent=design_intent_dict_or_None)

On top of the body: the finger hole at the ordered size, a real seat for every stone of the reading (claws, bezel or
beads, engine/seats.py through cad/freeform_function.py), a bail or post pad on a pendant or an earring. The result is
a cad.types.Assembly and goes through the same quality gate, final check and photo match as an exact build.

`rep['general']` names every field of the reading the general body answers. A shape field (motif, head, shank, openwork
...) is claimed only when the content check finds metal for it in the built solid (cad/content.py); stones count only
as seats cut.

Stone places come from the exact design intent when it laid them (`intent`), else from the stones measured on the
sketch (cad/fit.py), else they are spread evenly over the face of the piece; `rep['stone_places']` says which.

In a job it runs in a process of its own (`isolated`), like the exact builders (cad/isolate.py).
"""
from __future__ import annotations

import json
import logging
import os
import pickle
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

from cad import coverage
from cad.freeform import FingerHole, FreeformError, Pad, Request, Seat, build
from cad.types import SETTINGS, Assembly

ENGINE = Path(__file__).resolve().parents[1]
BUILD_LIMIT_S = 1500      # within the job's hour, with the gates after it
CANDIDATES = 40_000        # surface points a stone without a measured place may sit on
STONE_GAP = 1.15           # centre distance of laid stones / their mean size: room for the prongs
TOP_MM = 0.3               # samples this close under the highest one are the top of the face
BEAD_SUPPORT = 0.8        # share of the disc around a bead-set stone that must be surface
SEAT_SETTINGS = {"prong": "prong", "claw": "claw", "bezel": "bezel", "pave": "pave", "bead": "bead", "flush": "flush",
                 # a setting family the body has no rails or bars for is held stone by stone, and the report says so
                 "halo": "prong", "cluster": "claw", "channel": "flush", "bar": "bead", "tension": "bezel"}
PENDANT_KINDS = ("pendant", "necklace")
log = logging.getLogger("cad.plan")


def piece_size_mm(category: str, order: dict) -> float:
    """The largest extent of a piece with no finger size: the order's length for a bracelet, else the engine's class
    size (nonring.CLASS_SIZE_MM, the one the weight check uses)."""
    import nonring
    if category == "bracelet":
        length = order.get("length_mm") or order.get("wrist_mm")
        return float(length) / np.pi if length else 65.0
    return nonring.CLASS_SIZE_MM.get(category, nonring.CLASS_SIZE_MM["pendant"])


def stone_sizes(spec, id_mm: float | None, karat: int) -> list[tuple]:
    """(L, W) or (d,) of each stone group of the reading, as engine/recommend.py sizes it for the order."""
    import recommend as R
    rec = R.recommend(spec, karat=karat, **({"id_mm": id_mm} if id_mm else {}))
    sizes = []
    for g, s in zip(spec.stones, rec.stones):
        w, length = float(s["size"]["width"]), float(s["size"].get("length") or s["size"]["width"])
        sizes.append((w,) if g.shape in ("round", "mixed") else (length, w))
    return sizes


def _faces_finger(position, direction) -> bool:
    """A stone on a ring whose table looks towards the finger axis (Y): no worn stone does. A measurement that says so
    read a normal off the far side of a thin wire (rg230)."""
    out = np.array([position[0], 0.0, position[2]])
    return float(np.dot(out, direction)) < -0.1 * np.linalg.norm(out) * np.linalg.norm(direction)


def _face_candidates(body: trimesh.Trimesh, ring: bool) -> tuple[np.ndarray, np.ndarray]:
    """(points, normals) on the face of the piece: surface looking towards +Z. On a ring only the head half, so the
    inside of the band under the finger (which also looks towards +Z) is never a place for a stone."""
    pts, faces = trimesh.sample.sample_surface(body, CANDIDATES, seed=0)
    nrm = body.face_normals[faces]
    facing = nrm[:, 2] > 0.5
    if ring:
        facing &= pts[:, 2] > 0.0
    return pts[facing], nrm[facing]


def _lay(pts: np.ndarray, nrm: np.ndarray, count: int, size: float, taken: list) -> list[tuple]:
    """(position, normal) x count: a compact field from the middle of the top outwards, no two stones closer than
    their sizes allow. `taken` holds (position, size) of every stone already laid and is appended to."""
    rows = []
    free = np.ones(len(pts), bool)
    for q, other in taken:
        free &= np.linalg.norm(pts - q, axis=1) >= STONE_GAP * (size + other) / 2
    # the middle of the top: the single highest sample can be a rim, where no metal is under half the stone
    top = pts[pts[:, 2] >= pts[:, 2].max() - TOP_MM].mean(axis=0)
    while len(rows) < count:
        if not free.any():
            raise FreeformError("piece", "stones", f"the face holds {len(rows)} of {count} stones of {size:.2f} mm")
        anchor = taken[0][0] if taken else top
        i = np.flatnonzero(free)[np.argmin(np.linalg.norm(pts[free] - anchor, axis=1))]
        rows.append((tuple(pts[i]), tuple(nrm[i])))
        taken.append((pts[i], size))
        free &= np.linalg.norm(pts - pts[i], axis=1) >= STONE_GAP * size
    return rows


def _supported(pts: np.ndarray, at: tuple, size: float, area_per_point: float) -> bool:
    """True when the face around `at` is there to carry a stone of `size`: bead pins stand beside the stone."""
    near = int((np.linalg.norm(pts - np.asarray(at), axis=1) <= size * 0.7).sum())
    return near * area_per_point >= BEAD_SUPPORT * np.pi * (size * 0.7) ** 2


def seats_for(spec, sizes: list[tuple], intent: dict | None, fit_stones: list, body: trimesh.Trimesh,
              ring: bool) -> tuple:
    """One Seat per stone of the reading, and where each group's places came from: the exact design intent, else the
    stones measured on the sketch, else laid on the face (named in the report)."""
    seats, places, taken, face = [], {}, [], None
    for i, g in enumerate(spec.stones):
        setting = SEAT_SETTINGS.get(g.setting, g.setting if g.setting in SETTINGS else "prong")
        shape = "round" if g.shape == "mixed" else g.shape
        size = (sizes[i][0],) if shape == "round" else sizes[i]
        laid = [s for s in (intent or {}).get("stones", []) if s.get("group") == i]
        read = [s for s in fit_stones if s.group == i]
        inward = ring and any(_faces_finger(s.position, s.direction) for s in read[:g.count])
        read = [] if inward else read
        if len(laid) >= g.count:
            rows, places[i] = [(s["position"], s["direction"], s.get("x_axis")) for s in laid], "design intent"
        elif len(read) >= g.count:
            rows, places[i] = [(s.position, s.direction, s.x_axis) for s in read], "sketch"
        else:
            face = _face_candidates(body, ring) if face is None else face
            if not len(face[0]):
                raise FreeformError("piece", "stones", f"no face to lay {g.count} stones on")
            rows = [(p, n, None) for p, n in _lay(*face, g.count, max(size), taken)]
            places[i] = "laid on the face" + (" (the place measured on the sketch faced the finger)" if inward else "")
            per_point = float(body.area) / CANDIDATES
            if setting in ("bead", "pave") and not all(_supported(face[0], p, max(size), per_point)
                                                       for p, _, _ in rows):
                places[i] += f", prong heads in place of {setting} (no face beside the stones for beads)"
                setting = "prong"
        seats += [Seat(shape, size, tuple(p), tuple(n), setting, None if x is None else tuple(x),
                       n_prongs=g.prongs or 4) for p, n, x in rows[:g.count]]
    return seats, places


def is_gap(records: list) -> bool:
    """The exact CAD stopped by name (a PlanGap in its intent or build step): the general body takes over."""
    last = next((r for r in reversed(records) if r["step"].startswith(("cad_intent", "cad_build"))), None)
    return last is not None and "PlanGap" in str(last.get("report"))


def pads_for(category: str) -> list[Pad]:
    """The exact attachment a piece of this kind is worn by."""
    if category in PENDANT_KINDS:
        return [Pad("bail")]
    if category == "earring":
        return [Pad("post", direction=(0.0, 0.0, -1.0), diameter_mm=1.6)]
    return []


def request_for(spec, id_mm: float | None, size_mm: float | None, karat: int, framed: bool = False) -> Request:
    category = spec.piece.category
    pads = pads_for(category)
    pair = 2 if category == "earring" and spec.view.copies >= 2 else 1
    return Request(part=category, kind=category, size_mm=size_mm, pads=pads, bodies=pair,
                   finger_hole=FingerHole(id_mm) if id_mm else None,  # an open shank is still worn: a real gap is refused
                   symmetry="mirror" if spec.symmetry == "mirror" else None, karat=karat, framed=framed)


def _claims(spec, mesh: trimesh.Trimesh, stones: list, sketch: trimesh.Trimesh) -> tuple[list[str], dict]:
    """The reading's fields something measured on the built solid: the shank and head (their shape is the sketch's,
    when the built head carries as much surface as the sketch's), fine work and a library motif (content's density
    bars), pavé (the stone count), openwork (holes through the metal). Enamel, texture, a custom motif and every
    other technique have no measure here, so nothing claims them and the content gate reports them not built."""
    from cad import content
    rep = content.check(mesh, stones, spec, sketch=sketch)
    failed = rep.get("failing", [])

    def passed(grade: str, failure: str) -> bool:
        return grade in rep["grades"] and not any(f.startswith(failure) for f in failed)

    bodies = mesh.split(only_watertight=False)
    holes = sum((2 - b.euler_number) // 2 for b in bodies)
    measured = set()
    for ask in coverage.asks(spec):
        key = ask.key
        if key.startswith(("shank.", "head.")):
            ok = not any(f.startswith("head surface") for f in failed)
        elif key == "openwork":
            ok = holes > (1 if spec.piece.category == "ring" else 0)  # a ring's finger hole is not openwork
        elif key in ("technique:pave", "technique:micro_pave"):
            ok = bool(rep["needs"]["stones"]["pave"]) and passed("stones", "pavé")
        elif key.startswith("technique:") and ask.what in rep["needs"]["fine"]:
            ok = passed("fine", "fine metal")
        elif key.startswith("motif:") and not ask.what.startswith("custom:"):
            ok = passed("motif", "motif (")
        else:
            ok = False
        if ok:
            measured.add(key)
    return sorted(measured), {"content_pass": rep.get("pass"), "failing": failed}


def build_piece(spec, sketch: trimesh.Trimesh, *, id_mm: float | None = None, size_mm: float | None = None,
                karat: int = 18, intent: dict | None = None, fit_stones: list = (), order: dict | None = None,
                framed: bool = False) -> tuple[Assembly, dict, trimesh.Trimesh, trimesh.Trimesh]:
    """The whole piece as one general body with its exact CAD (module docstring)."""
    if sketch is None:
        raise FreeformError("piece", spec.piece.category, "no 3D sketch to build from (no paid call is made here)")
    ring = spec.piece.category == "ring"
    if ring and not id_mm:
        raise FreeformError("piece", "ring", "a ring needs its finger size")
    size_mm = None if ring else size_mm or piece_size_mm(spec.piece.category, order or {})
    sizes = stone_sizes(spec, id_mm if ring else None, karat) if spec.stones else []
    places: dict = {}

    def lay(body):
        seats, found = seats_for(spec, sizes, intent, list(fit_stones), body, ring)
        places.update(found)
        return seats

    log.info("general body")
    result = build(sketch, request_for(spec, id_mm if ring else None, size_mm, karat, framed),
                   lay_seats=lay if spec.stones else None)
    asm = Assembly([result.to_part("body")])
    claims, content_rep = _claims(spec, result.mesh, [s.to_export() for s in result.stones], sketch)
    general = claims + [f"stones[{i}]" for i in places]
    asm.meta = {"category": spec.piece.category, "cast_bodies": result.report["bodies"],
                "report": [{"element": "body", "built": "general body from the 3D sketch", "general": general}]}
    rep = {"report": asm.meta["report"], "parts": ["body"], "stones": len(result.stones), "claims": claims,
           "general": general, "category": spec.piece.category, "cast_bodies": result.report["bodies"],
           "stone_places": {f"stones[{i}]": v for i, v in places.items()}, "content": content_rep,
           "freeform": result.report, "seconds": result.report["seconds"]}
    return asm, rep, result.mesh, result.placed


def step_general_body(spec, sketch, intent: dict | None, fit, id_mm: float | None, karat: str, order: dict,
                      material) -> tuple:
    """The job's step (engine/job.py cad_geometry): (mesh, gems, claims, placed sketch), report. material(colour) -> the render
    material of a stone of that colour, as for an exact build (job.gem_material)."""
    if spec is None or sketch is None:
        missing = "the reading" if spec is None else "a 3D sketch"
        raise FreeformError("piece", "job", f"the general body needs {missing}")
    mesh, sketch_placed, stones, rep = isolated(spec, sketch, id_mm=id_mm, karat=int(str(karat).rstrip("k")), intent=intent,
                                 fit_stones=list(getattr(fit, "stones", None) or []), order=order,
                                 framed=fit is not None)  # cad.fit hands the job its sketch framed and sized
    groups = [spec.stones[int(k[7:-1])] for k in rep["stone_places"]]
    colours = [g.colour for g in groups for _ in range(g.count)]
    gems = []
    for s, colour in zip(stones, colours):
        s.material = material(colour)
        gems.append(s.to_export())
    return (mesh, gems, rep["claims"], sketch_placed), {**rep, "faces": len(mesh.faces), "watertight": bool(mesh.is_watertight),
                                         "volume_mm3": round(float(mesh.volume), 2),
                                         "verdict": "warn"}  # named in the report: built by the general path


# --- in a process of its own -------------------------------------------------------------------------------------

def isolated(spec, sketch: trimesh.Trimesh, limit_s: float = BUILD_LIMIT_S, **options
             ) -> tuple[trimesh.Trimesh, trimesh.Trimesh, list, dict]:
    """(metal mesh, placed sketch, StonePlacements, report) of `build_piece`, built in a child process."""
    with tempfile.TemporaryDirectory(prefix="general_body_") as tmp:
        out = Path(tmp)
        # pickle only between this process and its own child, in a private temporary folder (as cad/isolate.py)
        (out / "input.pkl").write_bytes(pickle.dumps((spec.to_dict(), np.asarray(sketch.vertices),
                                                      np.asarray(sketch.faces), options)))
        with open(out / "log.txt", "w") as sink:
            try:
                code = subprocess.run([sys.executable, "-P", "-m", "cad.freeform_piece", str(out)], cwd=ENGINE,
                                      stdout=sink, stderr=sink, timeout=limit_s,
                                      env={**os.environ, "PYTHONPATH": str(ENGINE)}).returncode
            except subprocess.TimeoutExpired:
                raise FreeformError("piece", spec.piece.category, f"ran past its {limit_s:.0f} s limit") from None
        failed = out / "failed.json"
        if failed.exists():
            raise FreeformError("piece", spec.piece.category, json.loads(failed.read_text())["message"])
        if code != 0:
            how = signal.Signals(-code).name if code < 0 else f"exit code {code}"
            raise FreeformError("piece", spec.piece.category, f"the build crashed ({how})")
        z = np.load(out / "mesh.npz")
        mesh = trimesh.Trimesh(z["vertices"], z["faces"], process=False)
        placed = trimesh.Trimesh(z["placed_vertices"], z["placed_faces"], process=False)
        return mesh, placed, *pickle.loads((out / "piece.pkl").read_bytes())


def _child(folder: str) -> None:
    from design_spec import from_dict
    out = Path(folder)
    logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="cad step: %(message)s")
    try:
        spec, vertices, faces, options = pickle.loads((out / "input.pkl").read_bytes())
        asm, rep, mesh, placed = build_piece(from_dict(spec), trimesh.Trimesh(vertices, faces, process=False), **options)
    except Exception as e:  # noqa: BLE001 - every failure crosses the process border by name
        logging.exception("failed")
        (out / "failed.json").write_text(json.dumps({"type": type(e).__name__, "message": str(e)}))
        sys.exit(1)
    np.savez(out / "mesh.npz", vertices=mesh.vertices, faces=mesh.faces, placed_vertices=placed.vertices,
             placed_faces=placed.faces)
    (out / "piece.pkl").write_bytes(pickle.dumps((asm.stones(), rep)))


if __name__ == "__main__":
    _child(sys.argv[1])
