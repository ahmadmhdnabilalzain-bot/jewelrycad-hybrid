"""Track L (ledger #65): pendants and earrings built as CAD from the reading alone (cad.pendants, cad.pendant_intent,
cad.plan.build_nonring). Plain asserts; run from engine/ with `python -P` (cad/types.py shadows the stdlib module).

    uv run python -P engine/cad/test_pendants.py
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

import findings as F  # noqa: E402
import understand as U  # noqa: E402
from cad import intent as I, pendant_intent as PI, pendants as PD, plan  # noqa: E402

DESIGNER_CROSSROD_G = 21.32  # 3alola-earning1.stl, castability weight at 18k yellow (designer_vs_ours/json/d_ala.json)


def test_sweep_is_a_solid_at_the_cad_standard():
    """A swept wire is a closed manifold of the right volume; its facets turn ≤ 5° round a thick wire."""
    m = PD.sweep([[0, 0, 0], [10, 0, 0]], 1.0, caps="flat", smooth=False)
    assert m.status().name == "NoError"
    assert abs(m.volume() - math.pi * 0.25 * 10) / (math.pi * 0.25 * 10) < 0.01, m.volume()
    assert PD.segments(1.0) >= 72 and PD.segments(0.15) * 0.05 >= 2 * math.pi * 0.15 - 1e-9
    t = PD.torus(2.0, 1.0, "Z")
    R = 1.5
    assert abs(t.volume() - 2 * math.pi ** 2 * R * 0.25) / (2 * math.pi ** 2 * R * 0.25) < 0.02, t.volume()
    bb = np.asarray(t.bounding_box())
    assert abs((bb[3] - bb[0]) - 4.0) < 0.02


def test_outlines():
    """Every outline kind is closed, counter-clockwise, its size the asked one, its top at +Y."""
    for kind in ("leaf", "teardrop", "circle", "oval"):
        P = PD.outline(kind, 30.0, 16.0)
        assert PD._signed_area(P) > 0, kind
        ext = P.max(0) - P.min(0)
        assert abs(ext[1] - 30.0) < 0.2 and abs(ext[0] - 16.0) < 0.3, (kind, ext)
    free = PD.outline("free", 0, 0, points=[[0, 10], [-5, 0], [0, -10], [5, 0]])
    assert abs(free[:, 1].max() - 10) < 0.3


def test_plate_and_openwork_are_one_body():
    P = PD.outline("teardrop", 20.0, 12.0)
    pl = PD.plate(P, 1.2)
    assert len(pl.decompose()) == 1
    bb = np.asarray(pl.bounding_box())
    # the drop's point is rounded to the plate's edge radius, so it is a little shorter than its outline
    assert abs((bb[5] - bb[2]) - 1.2) < 0.02 and 18.5 < bb[4] - bb[1] <= 20.0, bb
    ow, info = PD.openwork(PD.outline("leaf", 24.0, 13.0), 0.65, {"cell": 2.6, "wire_d": 0.3, "source": "cells"},
                           {"d": 0.55, "pairs": 3})
    assert len(ow.decompose()) == 1, f"{len(ow.decompose())} bodies"
    import export as E
    import seats
    assert len(E.pinch_edges(seats.manifold_to_trimesh(ow))) == 0
    assert info["fill"] == "cells" and info["bars"] > 20


def test_hyperboloid_matches_the_designer_recipe():
    """15 rods of Ø 1.9 tilted 32.8°: the designer's waist (4.65), neighbours fused along their contact, one body."""
    man, d = PD.hyperboloid(15, 1.9, 33.9, 32.8)
    assert abs(d["waist_r"] - 4.65) < 0.02, d
    assert 1.4 < d["neighbour_axis_gap"] < 1.9 - 0.1, d
    assert d["bodies"] == 1
    _, t = PD.hyperboloid(15, 1.9, 33.9, 32.8, "tangent", fuse=0.0)
    assert abs(t["neighbour_axis_gap"] - 1.9) < 0.01


def test_bails_meet_the_mechanical_minimums():
    idd, wire = PD.bail_size(None, 1.0, 0.5)
    assert idd >= 1.5 and wire >= 0.8
    idd, _ = PD.bail_size(2.0)
    assert idd >= 2.5  # chain + 0.5 (vs_bail_chain_fit)
    body = PD.plate(PD.outline("circle", 10, 10), 1.2)
    a = PD.top_on_line(body, 0.0)
    loop, ld = PD.loop_bail(a, 2.0, 1.0)
    assert len((body + loop).decompose()) == 1 and ld["od"] == 4.0
    jr, jd = PD.jump_ring(ld, 1.6, 0.8)
    assert len((loop + jr).decompose()) == 2, "the jump ring hangs free through the loop"
    assert loop.min_gap(jr, 2.0) >= PD.INTERLOCK_MIN - 1e-6, loop.min_gap(jr, 2.0)
    tube, td = PD.tube_bail(a, 1.2)
    assert td["bore"] >= 1.7 and td["wall"] >= 0.8 and len((body + tube).decompose()) == 1


def test_stud_post():
    """The ear post: Ø 0.8 × 10 behind the face, a notch 2 mm from the tip, fused to the piece."""
    body = PD.plate(PD.outline("circle", 8, 8), 1.0)
    bb = np.asarray(body.bounding_box())
    post, d = PD.stud_post((0, 0, bb[2]))
    whole = body + post
    assert len(whole.decompose()) == 1
    wb = np.asarray(whole.bounding_box())
    assert abs((bb[2] - wb[2]) - 10.0) < 0.05, bb[2] - wb[2]
    assert d["d"] == 0.8 and d["notches"] == 1
    # the notch: the post is narrower 2 mm from its tip than 4 mm from it
    def width_at(z):
        s = whole ^ __import__("manifold3d").Manifold.cube([4, 4, 0.05]).translate([-2, -2, z])
        q = np.asarray(s.bounding_box())
        return q[3] - q[0]
    assert width_at(wb[2] + 2.0 - 0.025) < width_at(wb[2] + 4.0) - 0.1


def test_reading_routes_crossrod_to_cad():
    """The crossrod's recorded reading → a hyperboloid of its 16 rods and a face-plane loop, built at 0 credits
    (no sketch), one watertight body, the bail at the minimums, the weight within 15 % of the designer's."""
    spec = U.understand(None, key="crossrod")
    it = I.design_intent(spec, None, karat=18)
    tps = [e.template for e in it.elements]
    assert tps == ["pendant.rods", "bail.loop"], tps
    body = it.element("body").params
    assert body["n"] == 16 and body["structure"] == "hyperboloid"
    d = json.loads(it.to_json())
    asm, rep = plan.build(d)
    m = plan.to_mesh(asm)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1
    g = F.weight_g(m.volume, 18)
    assert abs(g - DESIGNER_CROSSROD_G) / DESIGNER_CROSSROD_G < 0.15, g
    bail = next(p for p in asm.parts if p.name == "bail").meta
    assert bail["id"] >= 1.5 and bail["wire"] >= 0.8 and bail["plane"] == "face"
    print(f"crossrod: {g:.2f} g vs the designer's {DESIGNER_CROSSROD_G}")


def test_reading_routes_a_stud_pair():
    """A stud earring's reading → a plate, a notched post, the mirrored mate laid beside it: two bodies."""
    spec = U.parse_spec({"piece": {"category": "earring", "type": "earring.stud", "subtypes": []},
                         "motifs": ["custom:leaf"], "findings": [{"type": "post", "detail": ""}, {"type": "finding.push_back", "detail": ""}],
                         "symmetry": "none", "notes": "small leaf stud"})
    it = I.design_intent(spec, None, karat=18)
    tps = [e.template for e in it.elements]
    assert tps == ["pendant.plate", "earring.post", "earring.pair"], tps
    assert it.element("pair").params["mode"] == "copy"  # symmetry none: no mirror image
    asm, _ = plan.build(json.loads(it.to_json()))
    m = plan.to_mesh(asm)
    assert len(m.split(only_watertight=False)) == 2 and it.expect["bodies"] == 2


def test_interlocked_hoops():
    """earring122's construction: a small lattice hoop hung through a big one, ≥ 0.3 clear everywhere (cast in place),
    really linked: each hoop's band passes through the other's opening."""
    import export as E
    import seats
    big, bd = PD.lattice_hoop(20.67)
    small, sd = PD.interlock(big, bd, 13.17, 60.0, height=2.55, depth=1.785)
    assert len(big.decompose()) == 1 and len(small.decompose()) == 1
    for m in (big, small):  # the delivered STL reads back closed: no pinch edges where the wires meet
        assert len(E.pinch_edges(seats.manifold_to_trimesh(m))) == 0
    assert (big ^ small).is_empty() and sd["gap"] >= PD.INTERLOCK_MIN, sd
    sb = np.asarray(small.bounding_box())
    # the small hoop's lowest wire hangs inside the big hoop's opening, under its top band (y = Rb - depth)
    assert sb[1] < bd["od"] / 2 - bd["depth"] < sb[4], (sb, bd)
    assert sd["centre_y"] > bd["od"] / 2 - bd["depth"] / 2  # hung: higher than the loose, centred position


def test_rules():
    spec = U.understand(None, key="crossrod")
    assert PI.count_of(spec) == 16
    assert PI.bail_of(spec) == "loop"
    assert PI.ear_finding(U.understand(None, key="earring122")) == "french_hook"


if __name__ == "__main__":
    test_sweep_is_a_solid_at_the_cad_standard()
    test_outlines()
    test_plate_and_openwork_are_one_body()
    test_hyperboloid_matches_the_designer_recipe()
    test_bails_meet_the_mechanical_minimums()
    test_stud_post()
    test_rules()
    test_interlocked_hoops()
    test_reading_routes_a_stud_pair()
    test_reading_routes_crossrod_to_cad()
    print("PASS")
