"""Run: uv run python engine/test_single_seats.py  (offline, synthetic, about two minutes)

Single stones the AI modelled as metal domes (side, accent, centre) get a real seat, whatever their cut (STONES-08/09,
ORCH-01's rows): the gem stands under 2 % in metal, metal rises over its girdle on every side, the piece stays one
closed solid, and each row says how many seats were cut and why others were not.
"""
import math

import manifold3d as m3d
import numpy as np
import trimesh

import complex_seats as CS
import design_spec as D
import export
import job
import seat_detect as sd
import seat_rules
import seats
import stone_policy as S

CLAW = 0.5  # mm radius of the model's claws


def melted_stone(shape, L, W, at, claws=True):
    """The crown of a stone the way image-to-3D returns it: a metal dome of its outline, claws beside it."""
    outline = seats._stone_section(shape, L, W)
    h = 0.4 * W if shape == "cabochon" else seats.crown_height(W)
    crown = m3d.Manifold.extrude(outline, 1.0 + 0.02 * W) + \
        m3d.Manifold.extrude(outline, h, scale_top=(0.57, 0.57)).translate((0, 0, 1.0 + 0.02 * W))
    if claws:
        p = seats.stone_outline("oval" if shape == "cabochon" else shape, L, W)
        for a in (45, 135, 225, 315):
            i = int(np.argmax(p @ [math.cos(math.radians(a)), math.sin(math.radians(a))]))
            c = p[i] * (1 + 0.6 * CLAW / np.linalg.norm(p[i]))
            crown += m3d.Manifold.cylinder(1.0 + 0.02 * W + 0.7 * h, CLAW, CLAW, 32).translate((*c, 0))
    return crown.translate(tuple(at))


def block(stones, thick=4.0, claws=True):
    man = m3d.Manifold.cube((30, 14, thick), center=True).translate((0, 0, -thick / 2))
    for shape, L, W, x in stones:
        man += melted_stone(shape, L, W, (x, 0, 0), claws)
    return seats.manifold_to_trimesh(man.refine_to_length(0.4))


def dome_at(mesh, x, W):
    near = mesh.vertices[np.linalg.norm(mesh.vertices[:, :2] - [x, 0], axis=1) < W / 4]
    return sd.Dome(np.array([x, 0.0, near[:, 2].max()]), np.array([0.0, 0, 1]), float(W), 1.0, float(W))


def in_metal(metal, body):
    g = seats.trimesh_to_manifold(body)
    return (g ^ seats.trimesh_to_manifold(metal)).volume() / g.volume()


def seated(mesh, shape, W, xs, stone_type="cz", count=None, setting="prong"):
    det = sd.Detection([], [dome_at(mesh, x, W) for x in xs])
    det.groups = [{"group": 0, "role": "side", "shape": shape, "count": count or len(xs), "setting": setting,
                   "colour": "colourless", "found": "domes", "domes": list(range(len(xs))), "width_mm": W}]
    return CS.build(mesh, det, None, stone_type=stone_type, karat=18, guard=False)


def test_every_cut_gets_a_seat():
    sizes = {"round": (3.0, 3.0), "oval": (5.0, 3.0), "pear": (5.0, 3.0), "marquise": (6.0, 3.0), "cushion": (4.0, 4.0),
             "princess": (4.0, 4.0), "emerald": (6.0, 4.0), "asscher": (4.0, 4.0), "radiant": (6.0, 4.0),
             "heart": (4.0, 4.0), "baguette": (3.0, 1.5), "cabochon": (4.0, 4.0), "wedge": (6.0, 4.0),
             "trillion": (4.0, 4.0)}
    assert set(sizes) == set(seats.SEATED_SHAPES)
    for shape, (L, W) in sizes.items():
        mesh = block([(shape, L, W, 0.0)])
        out = seated(mesh, shape, W, [0.0], "opal" if shape == "cabochon" else "cz",
                     setting="bezel" if shape == "cabochon" else "prong")
        row = out.rows[0]
        assert row["seats_cut"] == 1 and not row["not_cut"], (shape, row)
        assert out.report["bodies"] == 1 and out.report["watertight"], shape
        # the body of the seat's own outline: export draws pear, marquise, asscher, radiant and heart differently
        body, gem = seats.stone_solids(out.settings)[0], out.gems[0]
        share = in_metal(out.metal, body)
        f = out.settings[-1].meta["seat_frame"]
        gap = seats.held_gap(seats.trimesh_to_manifold(out.metal), shape, *row["size_mm"], f)
        print(f"  {shape} {row['size_mm']}: {share:.2%} in metal, held gap {gap:.0f} deg, rims {row['rims']}")
        assert share < 0.02, (shape, share)
        assert row["cast_in_place"] == (shape != "cabochon"), "opal never sees the flask"
        if row["cast_in_place"]:  # set after casting, the wall held_gap finds stands straight until it is rubbed over
            lifted = body.copy()
            lifted.apply_translation((0, 0, 0.04 * W))
            assert in_metal(out.metal, lifted) > 1e-3, f"{shape}: lifts straight out"
        middle = seats.trimesh_to_manifold(export.gem_mesh(gem)) ^ seats.trimesh_to_manifold(body)
        assert middle.volume() > 0.85 * abs(body.volume), f"{shape}: the 3DM gem stands where the seat is"
        assert gap <= 150, (shape, gap)
        assert gem.extra["density"] > 2, "the policy's density goes with the gem"
        assert in_metal(mesh, body) > 0.3, f"{shape}: the stone stood in the form's metal before"


def test_a_seat_faces_the_way_the_stone_does():
    """A wedge is wider at one end and a trillion points three ways. block() draws both towards +x
    (seats.stone_outline); turned 35 degrees on the form, the seat turns with them."""
    for shape, L, W, turns in (("wedge", 6.0, 4.0, 1), ("trillion", 4.0, 4.0, 3)):
        mesh = block([(shape, L, W, 0.0)])
        mesh.apply_transform(trimesh.transformations.rotation_matrix(math.radians(35), [0, 0, 1]))
        _top, x = CS.dome_frame(mesh, dome_at(mesh, 0.0, W), shape, L, W)
        off = (math.degrees(math.atan2(x[1], x[0])) - 35) % (360 / turns)
        assert min(off, 360 / turns - off) < 5, (shape, off, x)


def test_a_bare_dome_gets_a_rim_and_a_thin_one_no_seat():
    mesh = block([("round", 3.0, 3.0, 0.0)], claws=False)
    out = seated(mesh, "round", 3.0, [0.0])
    row = out.rows[0]
    assert row["seats_cut"] == 1 and row["rims"] == 1, row  # no claw beside it: a bezel wall holds it
    assert in_metal(out.metal, export.gem_mesh(out.gems[0])) < 0.02
    flat = np.array([0.0, 0.0, 0.0])
    det = sd.Detection([], [sd.Dome(flat, np.array([0.0, 0, 1]), 1.0, 0.1)])
    det.groups = [{"group": 0, "role": "side", "shape": "round", "count": 2, "setting": "prong", "found": "domes",
                   "domes": [0], "width_mm": 4.0}]
    out = CS.build(mesh, det, None, stone_type="cz", karat=18, guard=False)
    row = out.rows[0]
    assert row["seats_cut"] == row["count"] == 0 and not out.gems and row["seat"].startswith("not cut"), row
    assert "1.0 mm wide" in row["seat"] and "1 not located" in row["seat"], row["seat"]


def test_no_seat_in_plain_metal():
    """seat_detect names a band's sharp edge a dome when the photo reads more stones than the form has: ten of twelve
    such accents were cut into the plain ring of test_job.py."""
    plain = block([])
    for point, normal in (((0, 7, 0), (0, 1, 1)), ((15, 7, 0), (1, 1, 1)), ((3, 2, 0), (0, 0, 1))):
        n = np.array(normal, float) / np.linalg.norm(normal)
        det = sd.Detection([], [sd.Dome(np.array(point, float), n, 1.7, 0.4)])
        det.groups = [{"group": 0, "role": "accent", "shape": "round", "count": 1, "setting": "prong",
                       "found": "domes", "domes": [0], "width_mm": 1.3}]
        out = CS.build(plain, det, None, stone_type="cz", karat=18, guard=False)
        assert out.rows[0]["seats_cut"] == 0 and "stone" in out.rows[0]["seat"], (point, out.rows[0])
        assert abs(out.metal.volume - plain.volume) < 1e-3 * plain.volume and not out.gems
    print("  edge, corner, flat:", out.rows[0]["seat"])


def test_the_rim_covers_the_crown_without_a_feather_edge():
    """The stone cast in place leaves the lip leaning over its crown: a 34 degree knife edge unless it is squared."""
    for W in (3.0, 6.5):
        crown = seats.crown_height(W)
        kw = S.construction_rules("cz", "round", W, 18, "prong")["seats_kwargs"]["seat_only"]
        assert kw["cast_in_place"]
        rim = seats.stone_rim("round", W, W, np.eye(4), seat_rules.bezel_walls(W, 18), **kw)
        plate = m3d.Manifold.cube((W + 6, W + 6, 4), True).translate((0, 0, -2))
        metal = seats.apply_settings(plate, [rim, seats.single_seat("round", W, W, np.eye(4), **kw)])
        assert CS._thin_mm2(metal) < 0.05, W
        girdle_top = seats.girdle_level("round", W) + seats.GEM["girdle"] * W / 2
        cover = 0.10 * crown  # BZ-002: the metal covers at least a tenth of the crown, girdle to table
        z = girdle_top + cover - 0.005
        opening = min(np.linalg.norm(c, axis=1).min() for c in metal.slice(z).to_polygons())
        assert opening < W / 2 - (cover - 0.02) / math.tan(math.radians(34.5)), (W, opening)


def test_three_stone_job():
    """The job's seats step: the centre at the head's top, the two side stones at their domes, honest rows."""
    mesh = block([("round", 5.0, 5.0, 0.0), ("pear", 5.0, 3.0, -6.0), ("pear", 5.0, 3.0, 6.0)])
    det = sd.Detection([], [dome_at(mesh, x, 3.0) for x in (-6.0, 6.0)])
    groups = [D.StoneGroup(role="centre", shape="round", count=1, arrangement="single", setting="prong"),
              D.StoneGroup(role="side", shape="pear", count=2, arrangement="single", setting="prong"),
              D.StoneGroup(role="accent", shape="round", count=4, arrangement="single", setting="prong")]
    det.groups = [{"group": 0, "role": "centre", "shape": "round", "count": 1, "found": "domes", "domes": [],
                   "width_mm": 5.0},
                  {"group": 1, "role": "side", "shape": "pear", "count": 2, "setting": "prong", "found": "domes",
                   "domes": [0, 1], "width_mm": 3.0},
                  {"group": 2, "role": "accent", "shape": "round", "count": 4, "found": "none", "width_mm": None}]
    spec = type("Spec", (), {"stones": groups, "piece": type("P", (), {"category": "pendant"})()})()
    sizes = [(5.0, 5.0), (5.0, 3.0), (1.5, 1.5)]
    rec = type("Rec", (), {"stones": [{"size": {"width": w, "length": le}} for le, w in sizes]})()
    rules = [S.construction_rules("cz", g.shape, w, 18, g.setting) for g, (_, w) in zip(groups, sizes)]
    (metal, gems, rows, centre, built), rep = job.step_seats(mesh, spec, rec, {"input": {"karat": 18}, "rules": rules},
                                                              "cz", True, det)
    print("  job rows:", [(r["role"], r["seats_cut"], r["size_mm"], r["seat"]) for r in rows])
    assert [r["seats_cut"] for r in rows] == [1, 2, 0] and rows[2]["seat"].startswith("not cut")
    assert [r["count_read"] for r in rows] == [1, 2, 4]
    assert [r["cast_in_place"] for r in rows] == [True, True, False], "a stone without a seat is not in the resin"
    assert rep["solid"] and len(gems) == 3
    bodies = seats.stone_solids(built)
    assert len(bodies) == 3 and max(in_metal(metal, b) for b in bodies) < 0.02, [in_metal(metal, b) for b in bodies]
    man = seats.trimesh_to_manifold(metal)
    assert seats.held_gap(man, "round", 5.0, 5.0, centre["seat_frame"]) <= 150
    top = float(mesh.vertices[np.linalg.norm(mesh.vertices[:, :2], axis=1) < 1][:, 2].max())
    table = centre["seat_frame"][2, 3] + seats.table_level("round", centre["size_mm"][1])
    assert abs(table - top) < 0.01, "the stone's table lies where the form shows it"


def test_a_centre_seat_never_severs_the_head():
    """The hole for the culet of a big stone is wider than a thin neck under a shallow head."""
    head = m3d.Manifold.cube((9.0, 9.0, 1.6), center=True).translate((0, 0, -0.8)) + \
        melted_stone("round", 7.0, 7.0, (0, 0, 0))
    neck = m3d.Manifold.cylinder(1.5, 1.0, 1.0, 64).translate((0, 0, -3.0))
    foot = m3d.Manifold.cube((14.0, 9.0, 3.0), center=True).translate((0, 0, -4.4))
    mesh = seats.manifold_to_trimesh((head + neck + foot).refine_to_length(0.6))
    group = D.StoneGroup(role="centre", shape="round", count=1, arrangement="single", setting="prong")
    spec = type("Spec", (), {"stones": [group], "piece": type("P", (), {"category": "pendant"})()})()
    rec = type("Rec", (), {"stones": [{"size": {"width": 7.0, "length": 7.0}}]})()
    rules = [S.construction_rules("cz", "round", 7.0, 18, "prong")]
    (metal, _gems, rows, _centre, _b), rep = job.step_seats(mesh, spec, rec, {"input": {"karat": 18}, "rules": rules},
                                                            "cz", True, None)
    print("  neck:", rows[0]["seat"], rows[0]["size_mm"], [t.get("bodies") for t in rep["guard"]["tried"]])
    assert CS._bodies(metal) == 1 and any(t.get("bodies") == 2 for t in rep["guard"]["tried"]), rep["guard"]


def test_eyes_are_left_to_the_inlays_step():
    det = sd.Detection([], [])
    det.groups = [{"group": 0, "role": "eye", "count": 2, "found": "domes", "width_mm": 2.0},
                  {"group": 1, "role": "side", "count": 2, "found": "domes", "width_mm": 2.0}]
    piece = lambda category: type("P", (), {"category": category})()  # noqa: E731
    stones = [D.StoneGroup(role="eye", shape="round", count=2, arrangement="single", setting="bezel", colour="green"),
              D.StoneGroup(role="side", shape="round", count=2, arrangement="single", setting="prong",
                           colour="colourless")]
    for category, groups in (("ring", [1]), ("pendant", [0, 1])):  # a pendant has no inlays step
        spec = type("Spec", (), {"stones": stones, "piece": piece(category)})()
        assert [g["group"] for g in job._seat_groups(det, spec)] == groups, category
    rows = [{"group": 0, "role": "eye", "colour": "green", "count": 2, "count_read": 2, "seats_cut": 0,
             "size_mm": [2.0, 2.0], "setting": "bezel", "cast_in_place": False, "seat": "not cut: not located"},
            {"group": 1, "role": "side", "colour": "colourless", "count": 2, "count_read": 2, "seats_cut": 2,
             "seat": "cut at 2 of 2 detected domes"}]
    one = {"role": "eye", "colour": "green", "size": (1.5, 1.5), "setting": "bezel", "cast_in_place": False}
    got = job.rows_with_inlays(rows, [one])
    assert (got[0]["seats_cut"], got[0]["count"], got[0]["size_mm"]) == (1, 1, [1.5, 1.5]) and got[1] == rows[1], got
    assert "1 of 2" in got[0]["seat"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all single seat checks passed")
