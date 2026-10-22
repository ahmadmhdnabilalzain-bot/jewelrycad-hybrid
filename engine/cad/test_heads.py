"""Self-check for engine/cad/heads.py (FULL-CAD track B, #289): every cut on its claw layout and in a bezel, offline.

    cd engine/cad && uv run python test_heads.py
"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import math  # noqa: E402
from pathlib import Path  # noqa: E402

ENGINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ENGINE)]

import numpy as np  # noqa: E402

import karat as K  # noqa: E402
import seats as S  # noqa: E402
from cad import heads as H  # noqa: E402
from cad.types import Assembly, Component, Part, Ref  # noqa: E402


def _local(part):
    return part.shape.transform(np.linalg.inv(part.meta["frame"])[:3])


def test_every_variant_seats_its_stone():
    """One body; the gem never inside metal; it bears on its seat (moved 0.1 down it hits metal) and claws hold it
    (moved 0.1 up it hits the lips); the culet stays inside the head; the claws meet the karat floor."""
    seen = set()
    for p in H.variants():
        [part] = H.build(p)
        tag = f"{p.style} {p.shape}"
        loc, gem, g = _local(part), H.local_gem(p), part.meta["gem"]
        assert part.role == "head" and part.meta["bodies"] == 1, (tag, part.meta["bodies"])
        assert (loc ^ gem).volume() < 1e-6, tag
        assert (loc ^ gem.translate((0, 0, -0.1))).volume() > 0.05, tag
        if p.style == "prong":
            assert (loc ^ gem.translate((0, 0, 0.1))).volume() > 0.02, tag
            assert part.meta["claw_d"] >= K.part_minimum("prong", 18) and part.meta["claw_d"] >= S.prong_diameter(p.W)
            assert part.meta["bottom_z"] < -g["pav"], tag  # the culet never reaches the finger or the shank
            assert part.meta["rail_w"] >= 0.6 and part.meta["rail_h"] >= 0.8, tag
        else:
            assert part.meta["wall"] >= K.part_minimum("bezel_wall", 18) and part.meta["lip_wall"] >= 0.3, tag
            assert part.meta["top_z"] > g["girdle_top"], tag  # the lip rises over the girdle, to be burnished down
        x0, y0, z0, x1, y1, z1 = loc.bounding_box()
        assert x1 - x0 > p.L and y1 - y0 > p.W, tag  # metal all round the girdle
        seen.add(p.shape)
    assert seen == set(S.FANCY_SHAPES), seen


def test_claw_layouts():
    for shape, n, claws, vees in (("round", 4, 4, 0), ("round", 6, 6, 0), ("oval", 6, 6, 0), ("pear", 5, 4, 1),
                                  ("marquise", 6, 4, 2), ("princess", 4, 0, 4), ("emerald", 4, 0, 4),
                                  ("heart", 4, 3, 1)):
        [part] = H.build(H.HeadParams("prong", shape, 8.0 if shape != "round" else 6.5, 6.0 if shape != "round"
                                      else 6.5, n))
        kinds = [c["kind"] for c in part.meta["claws"]]
        assert kinds.count("claw") == claws and kinds.count("v") == vees, (shape, kinds)
    # V-prongs sit on the corners of a step cut, on the point of a pear
    [pr] = H.build(H.HeadParams("prong", "princess", 5.5, 5.5))
    assert sorted(round(c["deg"]) for c in pr.meta["claws"]) == [45, 135, 225, 315]
    [pe] = H.build(H.HeadParams("prong", "pear", 9.0, 6.0, 5))
    v = next(c for c in pe.meta["claws"] if c["kind"] == "v")
    assert v["xy"][0] > 4.5 and abs(v["xy"][1]) < 0.05, v
    try:
        H.build(H.HeadParams("prong", "round", 6.5, 6.5, 5))
        raise AssertionError("a 5-claw round is not in the library")
    except ValueError:
        pass


def test_karat_gauges():
    """22k: claws and bezel walls go up to the karat minimums (knowledge/expert/gold_production)."""
    small = H.HeadParams("prong", "round", 3.0, 3.0, 4, karat=22)
    assert small.claw_d() >= 0.70 and H.HeadParams("prong", "round", 3.0, 3.0).claw_d() == 0.60
    assert H.HeadParams("bezel", "round", 3.0, 3.0, karat=22).wall() >= 0.65
    [part] = H.build(small)
    assert part.meta["bodies"] == 1 and part.meta["claw_d"] >= 0.70


def test_ring_frame_and_stone():
    """The default frame: girdle over the bore top on +Z, the length along the finger (Y); the stone placement is the
    girdle centre with its table up."""
    p = H.HeadParams("prong", "oval", 8.0, 6.0, 4, id_mm=17.32)
    [part] = H.build(p)
    [st] = part.stones
    assert st.shape == "oval" and st.size_mm == (8.0, 6.0) and st.part == "centre_setting"
    assert np.allclose(st.direction, (0, 0, 1)) and np.allclose(st.x_axis, (0, 1, 0))
    assert abs(st.position[0]) < 1e-9 and abs(st.position[1]) < 1e-9 and st.position[2] > 17.32 / 2 + 2.5
    x0, y0, z0, x1, y1, z1 = part.shape.bounding_box()
    assert y1 - y0 > x1 - x0  # north-south
    assert z0 > 17.32 / 2 + 0.5  # the head stands on the shank, clear of the finger
    across = H.build(H.HeadParams("prong", "oval", 8.0, 6.0, 4, length_axis="across"))[0].shape.bounding_box()
    assert across[3] - across[0] > across[4] - across[1]


def test_component_protocol_and_assembly():
    heads = H.Heads()
    assert isinstance(heads, Component)
    ref = Ref(spec=None, id_mm=16.5, karat=21)
    region = {"role": "head", "element": "centre_setting", "template": "head.prong_6",
              "params": {"girdle_above_finger": 4.0},
              "stones": [type("St", (), {"shape": "oval", "size_mm": (6.0, 8.0), "material": "lab_diamond"})()]}
    p = heads.fit(ref, region)
    assert (p.style, p.shape, p.L, p.W, p.prongs, p.karat, p.id_mm) == ("prong", "oval", 8.0, 6.0, 6, 21, 16.5)
    [part] = heads.build(p)
    assert abs(part.stones[0].position[2] - (16.5 / 2 + 4.0 + part.meta["gem"]["girdle_top"] / 2)) < 1e-9
    bz = heads.fit(ref, {"template": "head.bezel", "params": {"L": 6.0}})
    assert bz.style == "bezel" and bz.shape == "round" and bz.W == 6.0
    # in an assembly with a plain band under it: one solid, the stone carried through
    band = S.cq_to_manifold(__import__("cadquery").Workplane("XZ").circle(16.5 / 2 + 1.8).circle(16.5 / 2)
                            .extrude(1.25, both=True))
    asm = Assembly().add(Part("shank", "shank", band), part)
    metal = asm.union()
    # girdle 4.0 over the bore: the base rail sinks into the 1.8 band top, so the ring is one body
    assert metal.status().name == "NoError" and len(metal.decompose()) == 1 and metal.volume() > band.volume()
    assert len(asm.stones()) == 1 and asm.export_stones()[0].shape == "oval"


def test_halo_any_outline():
    """A halo round a round, a pear (point), a princess (corners) and an oval bezel: one casting; every melee in a
    real seat (never in metal, bears when moved 0.05 down, held by beads when moved 0.05 up), neighbours at least the
    pavé pitch apart and clear of the centre stone; the centre stone still seated and held; 22k beads at the floor."""
    for style, shape, L, W, n in (("prong", "round", 6.5, 6.5, 4), ("prong", "pear", 9.0, 6.0, 5),
                                  ("prong", "princess", 5.5, 5.5, 4), ("bezel", "oval", 8.0, 6.0, 4)):
        p = H.HeadParams(style, shape, L, W, n, halo_d=1.3)
        [part] = H.build(p)
        tag = f"halo {style} {shape}"
        loc, gem = _local(part), H.local_gem(p)
        mel = H.local_melee(part)
        assert part.meta["bodies"] == 1 and len(mel) == part.meta["halo_n"] >= 16, (tag, part.meta["halo_n"])
        assert len(part.stones) == 1 + len(mel) and {s.setting for s in part.stones[1:]} == {"halo"}, tag
        assert part.meta["halo_pitch"] >= S.pave_pitch(1.3) - 1e-6, (tag, part.meta["halo_pitch"])
        assert (loc ^ gem).volume() < 1e-6 and (loc ^ gem.translate((0, 0, -0.1))).volume() > 0.05, tag
        if style == "prong":
            assert (loc ^ gem.translate((0, 0, 0.1))).volume() > 0.02, tag
        for i, g in enumerate(mel):
            assert (loc ^ g).volume() < 1e-6 and (gem ^ g).volume() < 1e-9, (tag, i)
            assert (loc ^ g.translate((0, 0, -0.05))).volume() > 1e-4, (tag, i, "bears")
            assert (loc ^ g.translate((0, 0, 0.05))).volume() > 1e-4, (tag, i, "held")
        assert part.meta["halo_top"] - part.meta["halo_bottom"] >= 0.8 - 1e-9, tag
    # the ring follows the outline: pear melee reach past the point, a princess ring is square
    [pe] = H.build(H.HeadParams("prong", "pear", 9.0, 6.0, 5, halo_d=1.3))
    xy = np.array([H.np.linalg.inv(pe.meta["frame"])[:3, :3] @ s.position + H.np.linalg.inv(pe.meta["frame"])[:3, 3]
                   for s in pe.stones[1:]])
    assert xy[:, 0].max() > 4.5 + 0.65 and abs(xy[np.argmax(xy[:, 0]), 1]) < 0.02
    [k22] = H.build(H.HeadParams("prong", "round", 6.5, 6.5, 4, karat=22, halo_d=1.1))
    assert k22.meta["halo_bead_d"] >= K.part_minimum("pave_bead", 22)
    p = H.Heads().fit(Ref(spec=None, id_mm=17.3, karat=18), {"template": "head.halo",
                                                             "params": {"shape": "cushion", "L": 7.0, "W": 6.5}})
    assert p.halo_d == 1.3 and p.style == "prong" and p.shape == "cushion"


def test_cad_tessellation():
    """Every circle at the CAD standard (#280): <= 5 deg and <= 0.005 mm chord."""
    for r in (0.25, 0.54, 3.25, 10.0):
        n = H.segments(r)
        step = 2 * math.pi / n
        assert math.degrees(step) <= 5.0 + 1e-9 and r * (1 - math.cos(step / 2)) <= 0.005 + 1e-9, (r, n)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
