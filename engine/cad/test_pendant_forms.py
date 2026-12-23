"""Pendant bodies (cad.pendant_forms): every form is one closed castable body of the asked size. Plain asserts; run
from the repo root with `python -P` (cad/types.py shadows the stdlib module).

    uv run python -P engine/cad/test_pendant_forms.py
"""
import resource
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

import detail_metrics as DM  # noqa: E402
import export as E  # noqa: E402
import seats  # noqa: E402
from cad import pendant_forms as PF, pendants as PD, plan as CP  # noqa: E402

# (kind, params, small size, large size)
CASES = [
    ("heart", {}, 14, 30), ("heart", {"pierced": True}, 14, 30), ("cross", {}, 14, 40),
    ("coin", {}, 12, 30), ("coin", {"pierced": True}, 14, 30), ("coin", {"outline": "heart"}, 14, 30),
    ("medallion", {}, 16, 35), ("medallion", {"pierced": True, "outline": "oval"}, 20, 35),
    ("locket", {}, 16, 30), ("locket", {"outline": "round"}, 16, 30), ("locket", {"outline": "heart"}, 16, 30),
    ("key", {}, 20, 40), ("key", {"rosette": 6}, 22, 34),
    *[("letter", {"text": c}, 10, 22) for c in ("i", "j", "B", "O", "é")],
    ("name", {"text": "Sara"}, 24, 42), ("name", {"text": "Mia"}, 20, 36), ("name", {"text": "Ali Omar"}, 34, 50),
    ("bar", {}, 16, 40), ("geometric", {}, 12, 30), ("geometric", {"sides": 3}, 14, 30),
    ("geometric", {"sides": 8, "pierced": True}, 16, 30),
]


def wall_mm(mesh: trimesh.Trimesh, n: int = 600) -> float:
    """The 2nd percentile of the metal behind sampled surface points (a ray cast inward along the normal)."""
    pts, face = trimesh.sample.sample_surface(mesh, n, seed=0)
    inward = -mesh.face_normals[face]
    start = pts + inward * 1e-3
    hits, ray, _ = mesh.ray.intersects_location(start, inward, multiple_hits=False)
    return float(np.percentile(np.linalg.norm(hits - start[ray], axis=1), 2))


def check(kind: str, params: dict, size: float) -> tuple[float, float]:
    t0 = time.time()
    form = PF.build_form(kind, size=size, **params)
    seconds = time.time() - t0
    label = f"{kind} {params} at {size}"
    assert form.body.status().name == "NoError" and len(form.body.decompose()) == 1, label
    mesh = seats.manifold_to_trimesh(form.body)
    clean, rep = E.clean_for_stl(mesh)
    assert rep["rods"] == 0 and E.stl_ok(rep["topology"]) == [], (label, rep)
    bb = np.asarray(form.body.bounding_box())
    assert abs(max(bb[3] - bb[0], bb[4] - bb[1]) - size) <= 0.5, (label, bb)
    assert abs(bb[0] + bb[3]) < 0.01 and abs(bb[1] + bb[4]) < 0.01, (label, "not centred", bb)
    wall = wall_mm(clean)
    assert wall >= 0.55, (label, f"wall {wall:.2f} mm")
    assert {"face_z", "stone_xy"} <= form.info.keys(), label
    assert 0 < form.info["face_z"] <= bb[5] + 1e-3, (label, form.info["face_z"], bb[5])
    PD.top_on_line(form.body, form.info["com_xy"][0], half=1.5)  # raises when a bail would hang over air
    return seconds, wall


def test_every_form_at_two_sizes():
    for kind, params, small, large in CASES:
        for size in (small, large):
            seconds, wall = check(kind, params, size)
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
            print(f"  {kind:10s} {str(params):40s} {size:3d} mm  {seconds:5.2f} s  wall p2 {wall:.2f}  "
                  f"peak so far {peak:.0f} MB")
    assert {c[0] for c in CASES} == set(PF.FORMS)


def test_letters_keep_counters_and_dots_are_joined():
    """B and O keep their counters open (a section through the mid-plane has the holes); i's dot is part of it."""
    for ch, holes in (("B", 2), ("O", 1), ("i", 0)):
        loops = PF.build_form("letter", size=16, text=ch).body.slice(0.0).to_polygons()
        assert len(loops) == 1 + holes, (ch, len(loops))


def test_name_keeps_case_and_is_as_wide_as_asked():
    lower, upper = (PF.build_form("name", size=36, text=t).info for t in ("mia", "MIA"))
    assert lower["text"] == "mia" and lower["cap_mm"] != upper["cap_mm"]


def test_key_follows_the_designer_proportions():
    info = PF.build_form("key", size=25.2).info  # neck10010: head 9.12, shaft 1.93
    assert abs(info["head_d"] - 9.12) < 0.1 and abs(info["shaft_d"] - 1.93) < 0.1, info


def _refused(needle: str, kind: str, **kw):
    try:
        PF.build_form(kind, **kw)
    except ValueError as e:
        assert needle in str(e), (needle, str(e))
        return
    raise AssertionError(f"{kind} {kw} was not refused")


def test_the_key_finial_is_as_fine_as_the_tessellation_standard():
    """neck10010 failed the detail gate (turn p95 7.7 deg > 5): the finial's arc was 18 points whatever its size."""
    mesh = seats.manifold_to_trimesh(PF.build_form("key", size=35.0).body)
    tip = mesh.vertices[:, 1].min()
    mids = mesh.vertices[mesh.face_adjacency_edges].mean(axis=1)
    angle = np.degrees(mesh.face_adjacency_angles)
    finial = angle[(mids[:, 1] < tip + 1.5) & (angle > 0.05) & (angle < 20.0)]  # smooth neighbours only
    assert finial.size and np.percentile(finial, 95) <= PD.ANGLE_DEG + 0.5, np.percentile(finial, 95)


def test_the_key_passes_the_detail_gate_as_delivered():
    """neck10010: detail edge p95 0.139 mm and turn p95 5.62 deg (stem facets too wide, roundings at 11 deg)."""
    body = PF.build_form("key", size=35.0).body.refine_to_length(CP.MAX_EDGE_MM)  # as plan.to_mesh delivers it
    ready = DM.printer_ready(DM.measure(seats.manifold_to_trimesh(body)))
    assert ready["pass"], ready["fails"]


def test_refusals():
    _refused("'中'", "letter", size=15, text="中")
    _refused("'ب'", "name", size=30, text="بب")
    _refused("one character", "letter", size=15, text="AB")
    _refused("text is required", "name", size=30)
    _refused("too small", "name", size=10, text="Elizabeth")
    _refused("unknown params", "bar", size=20, pierced=True)
    _refused("kind", "moon", size=20)
    _refused("size", "coin", size=3)
    _refused("casting wall", "coin", size=20, thickness=0.4)
    _refused("round edge", "bar", size=20, thickness=3.0)
    _refused("locket: depth", "locket", size=20, thickness=1.5)
    _refused("sides", "geometric", size=20, sides=2)
    _refused("outline", "coin", size=20, outline="square")


if __name__ == "__main__":
    test_every_form_at_two_sizes()
    test_letters_keep_counters_and_dots_are_joined()
    test_name_keeps_case_and_is_as_wide_as_asked()
    test_key_follows_the_designer_proportions()
    test_the_key_finial_is_as_fine_as_the_tessellation_standard()
    test_the_key_passes_the_detail_gate_as_delivered()
    test_refusals()
    print("PASS")
