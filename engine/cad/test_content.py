"""cad/content.py, the design-content check (Phase 0 step 0.4): a plain band with an outline wire is not a filigree
head; the reading's stones are counted; the 47 proven designer files pass and agent 15's builds fail at the
committed thresholds (replayed from analysis/content/*.jsonl, measured by analysis/content/calibrate.py).

    cd engine/cad && uv run python -P test_content.py
"""
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

import numpy as np  # noqa: E402
import trimesh  # noqa: E402

from cad import content as C, coverage  # noqa: E402
from design_spec import from_dict  # noqa: E402
from cad import quality as Q  # noqa: E402

FILIGREE = {"piece": {"category": "ring", "type": "ring.figurative"}, "techniques": ["filigree", "openwork.lattice"],
            "motifs": ["custom:flower"], "head": {"style": "head.figurative"}, "stones": []}


def band(r_in=9.0, t=1.4, w=3.4):
    """A plain band round the finger axis (Y), as the ring frame has it."""
    b = trimesh.creation.annulus(r_min=r_in, r_max=r_in + t, height=w, sections=256)
    b.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
    return b


def outline_head(z=21.0, r=12.0, wire=0.25):
    """Agent 15's head: one wire loop high over the band on posts."""
    loop = trimesh.creation.torus(major_radius=r, minor_radius=wire, major_sections=256, minor_sections=12)
    loop.apply_translation([0, 0, z])
    posts = []
    for a in (0.6, 2.5, 3.8, 5.7):
        p0, p1 = np.array([9.5 * math.sin(a) * 0.3, 0, 10.2]), np.array([r * math.cos(a), r * math.sin(a), z])
        posts.append(trimesh.creation.cylinder(radius=0.5, segment=[p0, p1], sections=12))
    return [loop] + posts


def lattice_head(z0=10.6, size=12.0, pitch=0.8, wire=0.15, layers=2):
    """A filigree lattice: two crossed layers of fine wire over the head's footprint."""
    out = []
    n = int(size / pitch)
    for k in range(layers):
        z = z0 + 0.4 * k
        for i in range(n + 1):
            c = -size / 2 + i * pitch
            out.append(trimesh.creation.cylinder(radius=wire, segment=[[c, -size / 2, z], [c, size / 2, z]], sections=8))
            out.append(trimesh.creation.cylinder(radius=wire, segment=[[-size / 2, c, z], [size / 2, c, z]], sections=8))
    return out


def piece(head):
    return trimesh.util.concatenate([band()] + head)


def test_requirements():
    need = C.requirements(FILIGREE)
    assert need["fine"] == ["filigree", "openwork.lattice"] and need["ring"] is True
    assert any("flower" in m for m in need["motif"]) and need["stones"] == {"exact": 0, "pave": 0}
    rope = C.requirements({"piece": {"category": "bracelet"}, "techniques": ["twisted_wire.rope"]})
    assert rope["fine"] == [] and rope["ring"] is False  # a rope bangle is not filigree (EE1, EE2)
    st = C.requirements({"stones": [{"count": 1, "setting": "prong"}, {"count": 18, "setting": "pave"},
                                    {"count": 14, "setting": "pave"}]})["stones"]
    assert st == {"exact": 1, "pave": 32}
    assert C.check(None, None, None)["graded"] is False  # no reading: nothing to grade


def test_outline_on_posts_is_not_filigree():
    plain = piece(outline_head())
    rep = C.check(plain, [], FILIGREE)
    assert not rep["pass"] and "fine" in rep["grades"], rep
    assert rep["measured"]["ring"] and rep["measured"]["surface_density"] < C.CONTENT["fine_density"]
    assert any(r["check"] == "content" and r["where"] == "head region" for r in rep["rejects"])
    built = piece(lattice_head())
    ok = C.check(built, [], FILIGREE)
    assert ok["pass"], ok["failing"]
    assert ok["measured"]["surface_density"] > 2 * rep["measured"]["surface_density"]


def test_stone_counts():
    m = piece(lattice_head())
    spec = {**FILIGREE, "stones": [{"count": 1, "setting": "prong"}, {"count": 20, "setting": "pave"}]}
    stones = [NS(setting="prong", size_mm=(6.0,))] + [NS(setting="prong", size_mm=(1.2,))] * 20  # halo melee on prongs
    assert C.check(m, stones, spec)["pass"]
    meas = C.measures(m)
    # a reader counts melee by eye: 15 of the reading's 20 (pave_lo 0.75) still pass, 14 is a short field
    assert C.check(m, stones[:-5], spec, measured=meas)["pass"]
    short = C.check(m, stones[:-6], spec, measured=meas)
    assert not short["pass"] and "pavé" in short["failing"][0], short["failing"]
    no_centre = C.check(m, stones[1:], spec, measured=meas)
    assert not no_centre["pass"] and "set stones" in no_centre["failing"][0]
    assert C.check(m, None, spec, measured=meas)["grades"] == ["fine", "motif"]  # a designer STL carries no stones: not graded


def test_a_signet_built_as_a_bare_band_fails():
    """The recorded signets built as their shank alone met every density bar; the build's own claims tell them apart."""
    band = trimesh.creation.annulus(r_min=8.66, r_max=10.6, height=6.0, sections=256)
    readings = json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]
    for key in ("rg112", "stark", "scrollband"):
        spec = readings[key]["spec"]
        rep = C.check(band, None, spec, claims=["shank.style", "shank.profile"])
        assert not rep["pass"], key
        for motif in spec["motifs"]:
            assert any(motif in f for f in rep["failing"]), (key, motif, rep["failing"])
    full = [a.key for a in coverage.asks(from_dict(readings["rg112"]["spec"]))]
    assert not [f for f in C.check(band, None, readings["rg112"]["spec"], claims=full)["failing"] if "not built" in f]


def test_sketch_head_surface():
    sketch = trimesh.util.concatenate([band(), trimesh.creation.icosphere(subdivisions=4, radius=7.5)
                                       .apply_translation([0, 0, 16.6])])  # clear of the 9 mm finger hole
    sketch.apply_scale(0.05)  # a Tripo sketch at its nominal size: the check sizes it by its hole
    thin = C.check(piece(outline_head(r=6.0, z=13.0)), [], FILIGREE, sketch=sketch)
    assert "sketch" in thin["grades"] and thin["measured"]["vs_sketch_head_area"] < C.CONTENT["sketch_area"], thin
    full = C.check(piece(lattice_head()), [], FILIGREE, sketch=sketch)
    assert full["measured"]["vs_sketch_head_area"] >= C.CONTENT["sketch_area"], full["measured"]


def test_sketch_with_an_oval_hole_is_sized_by_its_area():
    """rg173: the sketch's hole is about 24.7 x 18.8 mm against a round one in the build. Its inscribed circle
    understates it, which scales the sketch up and fails a head that carries enough."""
    def ringed(stretch):
        b = band()
        b.apply_scale([stretch, 1.0, 1.0])  # the finger axis is Y, the head is +Z
        ball = trimesh.creation.icosphere(subdivisions=4, radius=6.0).apply_translation([0, 0, 16.0])
        return trimesh.util.concatenate([b, ball])

    build = piece([trimesh.creation.icosphere(subdivisions=4, radius=2.7).apply_translation([0, 0, 13.0])])
    round_m, oval_m = C.measures(ringed(1.0)), C.measures(ringed(1.31))
    assert round_m["hole_mm"] == round_m["bore_mm"], round_m  # a round hole: nothing changes
    assert abs(oval_m["hole_mm"] - 18.0 * math.sqrt(1.31)) < 0.5 < oval_m["hole_mm"] - oval_m["bore_mm"], oval_m
    rep = C.check(build, [], FILIGREE, sketch=ringed(1.31))
    m = rep["measured"]
    by_inscribed = m["vs_sketch_head_area"] * (oval_m["bore_mm"] / oval_m["hole_mm"]) ** 2
    assert by_inscribed < C.CONTENT["sketch_area"] <= m["vs_sketch_head_area"], (by_inscribed, m)
    assert not any("sketch" in f for f in rep["failing"]), rep["failing"]


def test_quality_gate_carries_it():
    rep = Q.gate(piece(outline_head()), [], reading=FILIGREE, checks=("content",))
    assert rep["verdict"] == "escalate" and rep["failing"] == ["content"]
    assert all(r["check"] == "content" for r in rep["rejects"])
    assert Q.gate(piece(outline_head()), [], checks=("content",))["verdict"] == "pass"  # no reading: ungraded
    assert "content" in Q.CHECKS


def test_designer_files_pass_and_agent15_fails():
    """The 47 proven designer files (each with its reading) pass at the committed thresholds; agent 15's plain-band
    builds of 011 and the sunflower fail. Rows: analysis/content/designer.jsonl, analysis/content/ours.jsonl."""
    sys.path.insert(0, str(ROOT / "analysis" / "content"))
    import calibrate as CAL
    rows = [json.loads(x) for x in (ROOT / "analysis" / "content" / "designer.jsonl").read_text().splitlines()]
    assert len(rows) == 47 and len({r["file"] for r in rows}) == 47
    for r in rows:
        _, spec = CAL.reading(r["file"])
        rep = C.check(None, None, spec, measured=r["measured"])
        assert rep["pass"], (r["file"], rep["failing"])
    ours = {json.loads(x)["file"]: json.loads(x) for x in
            (ROOT / "analysis" / "content" / "ours.jsonl").read_text().splitlines()}
    for name in ("ours_011", "ours_sunflower"):
        _, spec = CAL.reading(ours[name]["reading"]) if ours[name]["reading"].endswith(".stl") else \
            (None, json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())
             ["readings"][ours[name]["reading"]]["spec"])
        rep = C.check(None, None, spec, measured=ours[name]["measured"])
        assert not rep["pass"], (name, rep)


if __name__ == "__main__":
    test_requirements()
    test_outline_on_posts_is_not_filigree()
    test_stone_counts()
    test_a_signet_built_as_a_bare_band_fails()
    test_sketch_head_surface()
    test_sketch_with_an_oval_hole_is_sized_by_its_area()
    test_quality_gate_carries_it()
    test_designer_files_pass_and_agent15_fails()
    print("PASS")
