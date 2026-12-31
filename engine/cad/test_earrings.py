"""Run: uv run python engine/cad/test_earrings.py: brief 05. Every earring type goes from a reading to a pair through
the shared path (cad.intent.design_intent, cad.plan.build, to_mesh); the checks are on the finished solids."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import design_spec as D  # noqa: E402
import joints as J  # noqa: E402
import detail_metrics as DM  # noqa: E402
import seats  # noqa: E402
from joints import rings as JR  # noqa: E402
from cad import earring_build as EBU, earring_hoop as EH, intent as I, plan, quality as Q  # noqa: E402
from cad import earring_post as POST  # noqa: E402
from cad.types import PlanGap  # noqa: E402

CLASH_MM3 = 0.01  # mesh noise between two solids that only touch


def reading(type_, stones=(), findings=(), motifs=(), head=None, notes=""):
    d = {"piece": {"category": "earring", "type": type_}, "stones": list(stones), "motifs": list(motifs),
         "findings": [{"type": f} for f in findings], "notes": notes}
    if head:
        d["head"] = {"style": head}
    return D.from_dict(d)


def group(role, shape, count, setting="prong", arrangement="single", **kw):
    return {"role": role, "shape": shape, "count": count, "arrangement": arrangement, "setting": setting, **kw}


def melee(count, mm, arrangement="line"):
    return group("accent", "round", count, "pave", arrangement, size_mm_est=mm)


# name -> (reading, castings in the pair)
CASES = {
    "basket stud, screw back": (reading("earring.stud.basket", [group("centre", "round", 1)],
                                        ["finding.screw_back"], head="head.basket"), 2),
    "halo stud": (reading("earring.stud", [group("centre", "round", 1), group("halo", "round", 12, "pave", "halo")],
                          ["finding.push_back"], head="head.halo"), 2),
    "stud, omega": (reading("earring.stud", [melee(7, 1.2, "pave_field")], ["finding.omega"]), 2),
    "heart stud": (reading("earring.stud", motifs=["motif.heart"]), 2),
    "drop, French hook": (reading("earring.drop", [group("drop", "pear", 1, "bezel")],
                                  ["finding.french_hook", "jump_ring"]), 2),
    "drop, post": (reading("earring.drop", [group("centre", "round", 1), group("drop", "pear", 1, "bezel")],
                           ["finding.push_back", "jump_ring"]), 4),
    "drop, lever back": (reading("earring.drop", [group("drop", "oval", 1, "bezel")], ["finding.lever_back"]), 2),
    "chandelier": (reading("earring.chandelier", [group("drop", "pear", 3, "bezel")],
                           ["finding.push_back", "jump_ring"]), 10),
    "hoop": (reading("earring.hoop"), 4),
    "huggie": (reading("earring.huggie", [melee(9, 1.3)]), 4),
    "climber": (reading("earring.climber", [melee(7, 1.5)]), 2),
    "cuff": (reading("earring.cuff"), 2),
}
_BUILT: dict = {}


def built(name):
    """(asm, report, mesh) of a case, built once."""
    if name not in _BUILT:
        asm, rep = plan.build(I.design_intent(CASES[name][0], None, karat=18))
        _BUILT[name] = asm, rep, plan.to_mesh(asm)
    return _BUILT[name]


def test_every_type_is_a_pair_of_the_declared_castings():
    for name, (spec, castings) in CASES.items():
        asm, rep, mesh = built(name)
        assert mesh.is_watertight, name
        assert (len(mesh.split(only_watertight=False)), rep["cast_bodies"]) == (castings, castings), name
        assert rep["stones"] == 2 * sum(g.count for g in spec.stones), (name, rep["stones"])
        if rep["stones"]:
            graded = Q.stone_checks(seats.trimesh_to_manifold(mesh), asm.stones(), expected=rep["stones"])
            assert graded["pass"], (name, graded["problems"])


def test_the_stud_beads_and_the_hoop_rounds_are_as_fine_as_the_printer_reads():
    for name in ("stud, omega", "hoop", "huggie"):
        asm, _, mesh = built(name)
        ready = DM.printer_ready(DM.measure(mesh, stones=asm.stones()))
        assert ready["pass"], (name, ready["fails"])


def test_both_ears_weigh_the_same_and_the_weight_is_stated():
    for name in CASES:
        asm, rep, _ = built(name)
        left = sum(p.shape.volume() for p in asm.parts if not p.name.endswith("_r"))
        right = sum(p.shape.volume() for p in asm.parts if p.name.endswith("_r"))
        assert abs(left - right) < 1e-3 * left, (name, left, right)
        one = rep["report"][0]["weight_one_earring"]
        assert one["total_g"] > 0 and ("warning" in rep["report"][0]) == (one["total_g"] > EBU.HEAVY_G), (name, one)


def test_a_heavy_earring_is_warned_about():
    params = {"name": "body", "template": "earring.cuff", "params": {"inner_d": 16.0, "width": 8.0, "thick": 2.0}}
    asm = EBU.build({"elements": [params]}, None, 18)
    assert "over the 7 g" in asm.meta["report"][0]["warning"], asm.meta["report"]


def test_the_post_of_a_hollow_basket_is_fused_to_metal():
    """SURFACE-05: a basket has no back face; without the bridge bar the boss hangs in the air (two solids)."""
    asm, rep, _ = built("basket stud, screw back")
    assert any("bearing" in line for line in rep["report"][0]["details"]), rep["report"]
    body = next(p.shape for p in asm.parts if p.name == "body")
    assert len(body.decompose()) == 1
    assert {line["item"] for line in rep["bought"]} == {"threaded ear post", "screw ear back"}, rep["bought"]
    assert all(line["qty"] == 2 for line in rep["bought"])


def test_a_ring_shaped_body_still_carries_its_post():
    import manifold3d as m3d
    outer, inner = m3d.Manifold.cylinder(1.5, 6.0, 6.0, 96), m3d.Manifold.cylinder(1.5, 4.8, 4.8, 96)
    seat = POST.post_seat(outer - inner, 18)
    assert len(seat.metal.decompose()) == 1 and seat.bearing >= POST.MIN_BEARING and not seat.bar.is_empty()


def test_the_other_ear_is_a_mirror_image_and_lettering_is_not():
    for template, params, mirrored in (("earring.climber", {"size": 20.0, "width": 2.4, "thick": 1.4,
                                                             "fitting": "push_back"}, True),
                                       ("earring.stud", {"body": "form", "form": "letter", "text": "R", "size": 10.0,
                                                         "fitting": "push_back"}, False)):
        made = EBU.one_earring({"name": "body", "template": template, "params": params}, 18)
        left, right = EBU.pair(made)
        a, b = left[0].solid, right[0].solid
        x = lambda s: (s.bounding_box()[0] + s.bounding_box()[3]) / 2  # noqa: E731
        a, b = a.translate([-x(a), 0, 0]), b.translate([-x(b), 0, 0])
        same = (a - b).volume() < 0.02 * a.volume()
        flipped = (a.mirror([1, 0, 0]) - b).volume() < 0.02 * a.volume()
        assert (flipped, same) == (mirrored, not mirrored), (template, flipped, same)


def test_a_hoop_keeps_its_hoop_and_its_catch_holds():
    """SURFACE-21: the hoop is cast metal. The arm swings inward about the hinge, is held at the catch and is free
    beyond it."""
    p = {"inner_d": 18.0, "width": 3.2, "thick": 2.0}
    (hoop, arm), closure, bought, _ = EH.hoop_parts("body", p, 18)
    box = hoop.solid.bounding_box()
    assert box[3] - box[0] > 18.0 and box[4] - box[1] > 18.0, box
    swing = arm.solid + closure.wire

    def clash(deg):
        o = closure.pivot
        turned = swing.translate((-o).tolist()).rotate([0.0, 0.0, float(deg)]).translate(o.tolist())
        return (turned ^ hoop.solid).volume()

    assert clash(0) < CLASH_MM3, clash(0)
    assert max(clash(-d) for d in (2, 3, 4)) > CLASH_MM3, "nothing holds the arm shut"
    assert max(clash(-d) for d in (20, 30, 40)) < CLASH_MM3, [clash(-d) for d in (20, 30, 40)]
    assert {line["item"] for line in bought} == {"hinge pin wire", "hinged hoop post"}, bought
    assert len(arm.solid.decompose()) == 1


def test_the_hoop_catch_survives_finishing():
    """WN-06: polishing eats a catch (joints.base.FINISH_LOSS), so the neck is at least MIN_ENGAGE narrower than
    the post, and it is built as wide as it is said to be."""
    import manifold3d as m3d
    catch, u = np.array([5.0, 8.0, 0.0]), np.array([1.0, 0.0, 0.0])  # u not square to the radius, as on a hoop
    block, cut = EH._catch(catch, u, 3.2)
    bar = m3d.Manifold.cube([0.02, 0.02, 2.0], True).translate((catch + [0.0, -0.65, 0.0]).tolist())
    neck = 2.0 - (bar ^ (block - cut)).volume() / 0.02 ** 2
    assert abs(neck - (EH.WIRE_D - EH.SNAP_MM)) < 1e-3, f"the neck is {neck:.3f}, said {EH.WIRE_D - EH.SNAP_MM:.3f}"
    assert EH.WIRE_D - neck >= J.MIN_ENGAGE - 1e-3, f"the catch is {EH.WIRE_D - neck:.3f} mm"


def test_what_is_not_built_is_named():
    for spec, word in ((reading("earring.threader"), "earring.threader"),
                       (reading("earring.stud", findings=["finding.kidney_wire"]), "kidney_wire")):
        try:
            I.design_intent(spec, None, karat=18)
        except PlanGap as e:
            assert word in str(e), e
        else:
            raise AssertionError(f"no PlanGap naming {word}")


def test_a_motif_nobody_builds_is_a_gap():
    it = I.design_intent(reading("earring.stud", [group("centre", "round", 1)], motifs=["motif.dragon"]), None, karat=18)
    try:
        plan.build(it)
    except PlanGap as e:
        assert "motif:motif.dragon" in str(e), e
    else:
        raise AssertionError("a dragon was dropped in silence")


DROPS = reading("earring.hoop", [group("drop", "pear", 1, "bezel")], ["jump_ring"])


def test_a_hoop_with_drops_hangs_each_drop_on_its_own_ring_and_it_swings():
    asm, rep = plan.build(I.design_intent(DROPS, None, karat=18))
    mesh = plan.to_mesh(asm)
    assert (len(mesh.split(only_watertight=False)), rep["cast_bodies"]) == (6, 6)  # hoop, arm and drop, twice
    assert rep["stones"] == 2
    p = I.design_intent(DROPS, None, karat=18).elements[0].params
    made = EBU.one_earring({"name": "body", "template": "earring.hoop", "params": p}, 18)
    hoop, _, drop = made.items
    z = JR.joint_sizes(18)  # the drop's top eye hangs one ring pitch under the hoop's eye, which it swings about
    box = drop.solid.bounding_box()
    eye = np.array([(box[0] + box[3]) / 2, box[4] - z["eye_od"] / 2 + z["pitch"], 0.0])
    for axis in ((1, 0, 0), (0, 0, 1)):  # front to back, and side to side
        for deg in (-30.0, -15.0, 15.0, 30.0):
            moved = drop.solid.translate((-eye).tolist()).rotate([deg * a for a in axis]).translate(eye.tolist())
            assert (moved ^ hoop.solid).volume() < CLASH_MM3, (axis, deg, (moved ^ hoop.solid).volume())
    assert any(line["item"] == "jump ring" for line in made.bought), made.bought


def test_a_pave_hoop_leaves_the_drop_its_place():
    spec = reading("earring.hoop", [group("drop", "pear", 1, "bezel"), melee(9, 1.3)], ["jump_ring"])
    asm, rep = plan.build(I.design_intent(spec, None, karat=18))
    mesh = plan.to_mesh(asm)
    assert (len(mesh.split(only_watertight=False)), rep["stones"]) == (6, 20), rep["stones"]
    graded = Q.stone_checks(seats.trimesh_to_manifold(mesh), asm.stones(), expected=20)
    assert graded["pass"], graded["problems"]


def test_a_drop_too_long_or_too_heavy_for_an_ear_is_refused():
    for word, change in (("shoulder", {"inner_d": 60.0}), ("heavy", {"drop_stone_mm": 18.0})):
        p = I.design_intent(DROPS, None, karat=18).elements[0].params | change
        try:
            EBU.one_earring({"name": "body", "template": "earring.hoop", "params": p}, 18)
        except PlanGap as e:
            assert word in str(e), e
        else:
            raise AssertionError(f"{change} was built")

if __name__ == "__main__":
    for test in [v for k, v in list(globals().items()) if k.startswith("test_")]:
        test()
        print("ok", test.__name__)
    print("PASS")
