"""Track A (issue #288): cad/plan.py, the design intent built as CAD. Plain asserts; run from engine/ with `python -P`
(cad/types.py shadows the stdlib module otherwise).

    uv run python -P engine/cad/test_plan.py
"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

from cad import plan  # noqa: E402


def test_settle_on_loop():
    """Pavé read off the wire lands on it, as one run at its pitch, heights kept."""
    t = np.linspace(0, 2 * np.pi, 400, endpoint=False)
    xy = np.c_[5 * np.cos(t), 5 * np.sin(t)]
    L = 2 * np.pi * 5
    st = [{"position": [5.8 * math.cos(a), 5.8 * math.sin(a), 11.0], "size_mm": [1.0]} for a in np.linspace(0, 1, 8)]
    moved = plan.settle_on_loop(st, xy, L)
    P = np.array([s["position"] for s in st])
    assert np.allclose(np.hypot(P[:, 0], P[:, 1]), 5.0, atol=0.02), np.hypot(P[:, 0], P[:, 1])
    assert np.allclose(P[:, 2], 11.0)
    gaps = np.sort(np.linalg.norm(np.diff(P[np.argsort(np.arctan2(P[:, 1], P[:, 0]))], axis=0), axis=1))
    assert np.allclose(gaps, 1.05, atol=0.02), gaps
    assert 0.7 < moved < 2.0, moved


def test_a_row_at_any_pitch_holds_every_stone():
    """Beads at a pitch just past a shared pair were merged away from one stone of the two (shank_star: 253 deg bare);
    a row's end stone had its pair toward its neighbour only (H3: 265 deg)."""
    import seats
    from cad import quality
    from cad.types import StonePlacement
    for d, pitch in ((1.1, 1.355), (1.0, 1.05), (1.3, 1.7)):
        row = [StonePlacement("round", (d,), (i * pitch, 0.0, 0.0), (0.0, 0.0, 1.0), "pave") for i in range(4)]
        beads = plan._close_sides(row, plan._shared_beads(row, karat=18), karat=18)
        for s in row:
            near = [q for q, _, _ in beads if np.linalg.norm(q - s.position) < d / 2 + seats.bead_diameter(d) / 2]
            a = np.arctan2([q[1] - s.position[1] for q in near], [q[0] - s.position[0] for q in near])
            gap = quality.max_angular_gap(a)
            assert gap <= quality.STONE["hold_gap_deg"], (d, pitch, s.position[0], gap, len(near))


def test_h3_motif():
    """H3, the butterfly: one cast body, watertight, every stone seated on the wire, the sketch's bar not built,
    and the caller's intent untouched."""
    src = ROOT / "analysis" / "design_intent" / "H3.intent.json"
    d = json.loads(src.read_text())
    before = json.dumps(d, sort_keys=True)
    t = time.time()
    asm, rep = plan.build(d)
    assert json.dumps(d, sort_keys=True) == before, "plan.build mutated the caller's intent"
    assert rep["stones"] == 22, rep
    motif = next(p for p in asm.parts if p.name == "motif")
    x0, y0, x1, y1 = motif.meta["bbox_mm"]
    assert x1 - x0 < 18.0, f"the motif kept the sketch's crossbar: {x1 - x0:.1f} mm wide"
    m = plan.to_mesh(asm)
    assert m.is_watertight
    assert len(m.split(only_watertight=False)) == 1, "the motif, its posts and every bead are one cast body"
    bore = 2 * np.hypot(m.vertices[:, 0], m.vertices[:, 2]).min()
    assert abs(bore - d["id_mm"]) < 0.01, f"the finger hole is {bore:.3f} mm, ordered {d['id_mm']}"
    # every stone over metal: rays down round its girdle (its centre is the light hole) meet the seat's walls
    P = np.array([s.position for s in asm.stones()])
    hit = np.zeros(len(P), bool)
    for a in np.radians([0, 90, 180, 270]):
        hit |= m.ray.intersects_any(P + [0.4 * math.cos(a), 0.4 * math.sin(a), 1.0], np.tile([0, 0, -1.0], (len(P), 1)))
    assert hit.all(), f"{(~hit).sum()} stones over nothing"
    print(f"H3 {len(m.faces)} faces, {m.volume:.1f} mm3, {time.time() - t:.0f} s")


def test_h3_stones_stand_clear():
    """Every stone on H3's bent wire is seated: no bead of the stones beside it and no post under it stands in it."""
    import seats
    from cad import quality
    d = json.loads((ROOT / "analysis" / "design_intent" / "H3.intent.json").read_text())
    asm, _ = plan.build(d, karat=18)
    rep = quality.stone_checks(seats.trimesh_to_manifold(plan.to_mesh(asm)), [s.to_export() for s in asm.stones()],
                               expected=len(d["stones"]))
    assert rep["pass"], rep["problems"]


def test_a_crown_stands_on_pulled_up_shoulders():
    """ring021's tulip crown: the shoulders run straight up into it from 30 deg, the finger hole keeps its size and
    stays free, claws, foot ring and band are one body, and the piece passes the quality gate."""
    import manifold3d as m3d

    import design_spec as DS
    import seats
    from cad import intent as I
    from cad import quality as Q
    reading = json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]["ring021"]
    r0 = 17.32 / 2
    d = json.loads(I.design_intent(DS.finalize(DS.from_dict(reading["spec"])), None, id_mm=2 * r0, karat=18,
                                   stone_type="cz").to_json())
    asm, rep = plan.build(d, karat=18)
    m = plan.to_mesh(asm)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1
    metal = seats.trimesh_to_manifold(m)
    finger = m3d.Manifold.cylinder(40.0, r0 - 0.02, r0 - 0.02, 360, True).rotate([90.0, 0.0, 0.0])
    assert (metal ^ finger).volume() < 0.01, "metal in the finger hole"
    V = np.asarray(m.vertices)
    rad, th = np.hypot(V[:, 0], V[:, 2]), np.degrees(np.abs(np.arctan2(V[:, 0], V[:, 2])))
    assert abs(rad[th > 35].min() - r0) < 0.03, "the band past the shoulders keeps its size"
    assert 0.4 < rad[th < 4].min() - r0 < 1.5, "an open arch under the head"
    gate, rec = Q.step_quality(m, [g.to_export() for g in asm.stones()], "ring", 18, None, None, None, None,
                               len(d["stones"]))
    assert rec["verdict"] == "pass", rec


def test_shoulder_flare():
    """A low bezel (its cup into the band) wider than a thin band: the shoulders flare to the cup's width at the head
    (no bare cup wall seen from the front) and taper back to the band's own width; one cast body."""
    d = json.loads((ROOT / "analysis" / "design_intent" / "H1.intent.json").read_text())
    d["elements"] = [e for e in d["elements"] if e["role"] == "shank" or e["template"] == "head.bezel"]
    keep = {e["name"] for e in d["elements"]}
    d["stones"] = [s for s in d["stones"] if (s.get("part") or "shank") in keep]
    sh = next(e for e in d["elements"] if e["name"] == "shank")
    sh["path"]["w"] = [2.0] * len(sh["path"]["w"])
    sh["params"].update(width_top=2.0, width_bottom=2.0)
    cup = next(e for e in d["elements"] if e["template"] == "head.bezel")  # set low, its cup into the band
    cup["params"]["collet_bottom_above_finger"] -= 1.5
    for s in d["stones"]:
        if s.get("part") == cup["name"]:
            s["position"][2] -= 1.5
    asm, rep = plan.build(d)
    assert any("flare" in r for r in rep["report"]), rep["report"]
    import manifold3d as m3d
    cup = next(plan.robust_manifold(p.shape, 0.005, 5.0).hull() for p in asm.parts if (p.meta or {}).get("kind") == "bezel")
    cb = cup.bounding_box()
    band = m3d.Manifold.batch_boolean([plan.robust_manifold(p.shape, 0.005, 5.0) for p in asm.parts if p.role == "shank"],
                                      m3d.OpType.Add)
    at_head = (band ^ m3d.Manifold.cube([0.4, 40.0, 20.0], True).translate([0.0, 0.0, 10.0])).bounding_box()  # the head side
    assert at_head[4] - at_head[1] >= cb[4] - cb[1] + 1.0, (at_head[4] - at_head[1], cb[4] - cb[1])
    # a half-plane out along 60 deg from the head (ring frame: (sin, 0, cos)); the box's +x edge turned there
    far = (band ^ m3d.Manifold.cube([20.0, 40.0, 0.4]).translate([0.0, -20.0, -0.2]).rotate([0.0, -30.0, 0.0])).bounding_box()
    assert far[4] - far[1] < 2.1, f"the band past the flare is {far[4] - far[1]:.2f} wide, the intent's 2.0"
    m = plan.to_mesh(asm)
    assert len(m.split(only_watertight=False)) == 1
    print(f"flare: cup {cb[4] - cb[1]:.2f} wide, shoulders {at_head[4] - at_head[1]:.2f} at the head, "
          f"{far[4] - far[1]:.2f} at 60 deg")


def band_intent(profile: str = "profile.d_shape") -> dict:
    """A plain band, 3 wide and 1.8 thick, thicker and wider at the head."""
    th = list(np.arange(0.0, 181.0, 5.0))
    k = [0.5 + 0.5 * math.cos(math.radians(a)) for a in th]
    path = {"theta": th, "w": [3 + 0.8 * v for v in k], "t": [1.8 + 0.3 * v for v in k], "y": [0.0] * len(th),
            "r_in": [8.66] * len(th), "mirror": True}
    shank = {"name": "shank", "role": "shank", "template": "shank.plain", "path": path,
             "params": {"width_top": 3.8, "thickness_top": 2.1, "profile": profile}}
    return {"elements": [shank], "stones": [], "id_mm": 17.32, "karat": 18, "symmetry": None}


def test_band_has_no_seam():
    """CADLIB-05: a closed band is one tube closed on itself: one part, one hole, no facet edge across its sides
    (two overlapping sweeps left a line down each side at 80-100 degrees)."""
    import seats
    for profile in plan.PROFILES:
        parts = plan.build_bands(band_intent(profile), [])
        assert [p.name for p in parts] == ["shank"], [p.name for p in parts]
        m = seats.manifold_to_trimesh(plan.robust_manifold(parts[0].shape))
        assert m.is_watertight and m.euler_number == 0, (profile, m.euler_number)
        # round the band, at one place of its side wall, the surface turns evenly
        P = m.triangles_center
        side = (m.face_normals[:, 1] > 0.98) & (m.area_faces > 1e-6)
        a = np.degrees(np.arctan2(P[side][:, 0], P[side][:, 2]))
        r = np.hypot(P[side][:, 0], P[side][:, 2])
        y = [P[side][np.abs(a - t) < 1.0][:, 1].max() for t in range(70, 111, 2)]
        assert np.abs(np.diff(y, 2)).max() < 0.01, (profile, np.round(np.diff(y, 2), 3))
        assert len(r)


def test_loose_fancy_stones_keep_their_direction():
    """STONES-07: a baguette or marquise set into the band carries its length direction into the delivered stone, and its
    beads stand on its own outline."""
    from cad import heads as H
    for shape, L, W in (("baguette", 4.0, 2.0), ("marquise", 4.0, 2.0), ("oval", 3.0, 2.0)):
        st = [{"shape": shape, "size_mm": [L, W], "position": [0.0, 0.0, 10.8], "direction": [0, 0, 1.0],
               "x_axis": [0.0, 1.0, 0.0]}]
        _cut, beads, placed = plan.seat_stones(st, "shank")
        assert placed[0].x_axis is not None and np.allclose(np.abs(placed[0].x_axis), [0, 1, 0]), placed
        assert len(beads) == 4
        edge = H.outline(shape, L, W).at()
        for b in beads:
            lo = np.reshape(b.bounding_box(), (2, 3)).mean(0)
            off = np.linalg.norm(edge - [lo[1], -lo[0]], axis=1).min()
            assert off < 0.35, f"{shape}: a bead stands {off:.2f} mm off the girdle"
    # beads follow the one rule
    import seats
    _c, beads, _p = plan.seat_stones([{"shape": "round", "size_mm": [2.0], "position": [0, 0, 10.0]}], "shank")
    wide = float(np.ptp(np.reshape(beads[0].bounding_box(), (2, 3))[:, 0]))
    assert abs(wide - seats.bead_diameter(2.0)) < 0.02, wide


def low_halo() -> dict:
    """A wide, low halo ring as the design intent makes it from the recorded reading (the photo's words only)."""
    import design_spec as D
    from cad import intent as I
    readings = json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]
    it = I.design_intent(D.from_dict(readings["H1"]["spec"]), None, id_mm=17.32, karat=18,
                         overrides={"band_width": "wide", "head_height": "low"})
    return json.loads(it.to_json())


def test_shoulders_rise_in_one_crest():
    """CADLIB-04: the band's top under a low halo climbs once and dips at most once from the shoulder to the middle
    (caps under the bezel's stone and the melee broke it into three horns)."""
    asm, _rep = plan.build(low_halo())
    band = next(p for p in asm.parts if p.name == "shank")
    m = plan.robust_manifold(band.shape)
    y = float(m.bounding_box()[4]) - 0.4  # beside the cup's socket, near the band's edge
    plane = m.trim_by_plane([0, 1, 0], y - 0.05).trim_by_plane([0, -1, 0], -y - 0.05)
    import seats
    v = seats.manifold_to_trimesh(plane).vertices
    a, r = np.degrees(np.arctan2(v[:, 0], v[:, 2])), np.hypot(v[:, 0], v[:, 2])
    top = np.array([r[np.abs(a - t) < 1.0].max() for t in range(0, 45) if (np.abs(a - t) < 1.0).any()])
    turns, last, way = 0, top[0], 0
    for v_ in top[1:]:
        if abs(v_ - last) > 0.15:
            now = 1 if v_ > last else -1
            turns += way not in (0, now)
            last, way = v_, now
    assert turns <= 1, f"the shoulders' top changes direction {turns} times over 45 degrees: {np.round(top, 2)}"


def test_a_turned_cluster_keeps_its_stones_out_of_the_metal():
    """STONES-03, STONES-25: a cluster over a bypass's two strands, turned so that stones stand over a strand's edge:
    pocket and legs give way to every stone (fixed on the finger's middle, the pocket left 39 % of one in metal)."""
    import design_spec as D
    import seats
    from cad import intent as I, quality as Q
    readings = json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]
    it = I.design_intent(D.from_dict(readings["H2"]["spec"]), None, id_mm=17.32, karat=18)
    for turn in (30.0, 90.0):
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        d = plan.as_dict(it)
        for st in d["stones"]:
            for k in ("position", "direction", "x_axis"):
                if st.get(k):
                    x, y, z = st[k]
                    st[k] = [c * x - s * y, s * x + c * y, z]
        asm, _rep = plan.build(d)
        rep = Q.stone_checks(seats.trimesh_to_manifold(plan.to_mesh(asm)), asm.stones(), expected=8)
        assert rep["pass"], (turn, rep["problems"])
        assert max(r["metal_share"] for r in rep["rows"]) < 0.02, (turn, [r["metal_share"] for r in rep["rows"]])


def test_halo_stands_on_an_open_gallery():
    """KNOWDATA-09: with room under it a halo stands on two frames and their struts, one body with halo and collet, open
    between them; its legs meet the band in a fillet (CADLIB-14)."""
    from cad import blend, heads as H
    import manifold3d as m3d
    bezel = H.bezel_head("round", 8.0, 8.0, karat=18)
    halo = H.halo_head("round", 8.0, 8.0, melee_d=1.2, gap=0.95, count=18, karat=18)
    g = H.halo_gallery(halo, 5.0, H.HEAD_RULES["fit"] + bezel.meta["wall"], 1.0)
    whole = halo.shape + g.shape + bezel.shape
    assert len([q for q in whole.decompose() if q.volume() > 0.05]) == 1
    outer = m3d.Manifold.cylinder(20, 9, 9, 96, True) - m3d.Manifold.cylinder(20, 5.0, 5.0, 96, True)
    assert g.shape.genus() >= g.meta["struts"] + 1, "the gallery is closed"
    assert (g.shape ^ outer).volume() > 1.0
    band = m3d.Manifold.cube([10, 6, 2], True)
    leg = m3d.Manifold.cylinder(4, 0.6, 0.5, 72)
    extra = blend.fillet(band, leg, 0.4) - (band + leg)
    # a full round corner of radius r adds (1 - pi/4) r^2 per mm: 0.2 mm at least all round the leg
    assert extra.volume() > (1 - math.pi / 4) * 0.2 ** 2 * 2 * math.pi * 0.6, extra.volume()
    lo, hi = np.reshape(extra.bounding_box(), (2, 3))
    assert hi[2] < 1.0 + 0.6 and np.abs([lo[:2], hi[:2]]).max() < 0.6 + 0.5, (lo, hi)
    assert blend.fillet(band, leg.translate([0, 0, 5]), 0.4).is_empty()


if __name__ == "__main__":
    test_settle_on_loop()
    test_band_has_no_seam()
    test_loose_fancy_stones_keep_their_direction()
    test_halo_stands_on_an_open_gallery()
    test_a_turned_cluster_keeps_its_stones_out_of_the_metal()
    test_shoulders_rise_in_one_crest()
    test_shoulder_flare()
    test_a_crown_stands_on_pulled_up_shoulders()
    test_h3_motif()
    test_h3_stones_stand_clear()
    test_a_row_at_any_pitch_holds_every_stone()
    print("PASS")
