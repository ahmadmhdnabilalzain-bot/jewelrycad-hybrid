"""uv run python -P engine/cad/test_hoop_signoff.py: the pair of plain 18 mm hinged hoops (in both weights) and of
plain huggies, signed off as finished pieces: four castings, the bought hinge pin and post in each, shut as worn."""
from __future__ import annotations

import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import final_check  # noqa: E402
import seats  # noqa: E402
from bench import checklist, versions  # noqa: E402
from bench.piece import Piece as Finished  # noqa: E402
from bench import closures as C  # noqa: E402
from cad import earring_hoop as EH  # noqa: E402
from cad.bracelets.model import Piece  # noqa: E402
from joints.base import rivet  # noqa: E402

P = {"inner_d": 18.0, "width": 3.2, "thick": 2.0}
HUGGIE = {**P, "inner_d": 9.0}


def hoop_pair(karat: int = 18, p: dict = P, kind: str = "earring.hoop") -> Finished:
    (hoop, arm), closure, _bought, _ = EH.hoop_parts("body", dict(p), karat)
    h = EH.hinge_size(karat)
    a, _, _ = EH.F.hinge_knuckles(h.width, EH.KNUCKLES, karat, pin=EH.PIN_D, wall=EH.PIN_WALL)
    pin_wire = rivet(h.width / 2, a.dims["hole"], a.dims["pin"]).rotate([0.0, -90.0, 0.0]).translate(closure.pivot.tolist())
    parts, hardware, links, posts, snaps = [], [], [], [], []
    for side, moved in (("l", -14.0), ("r", 14.0)):
        for name, solid, into in ((f"hoop_{side}", hoop.solid, parts), (f"arm_{side}", arm.solid, parts),
                                  (f"pin_{side}", pin_wire, hardware)):
            into.append((name, solid.translate([moved, 0.0, 0.0])))
        links += [(f"hoop_{side}", f"pin_{side}"), (f"pin_{side}", f"arm_{side}")]
        # the post is soldered into the arm at the bench: a bought part in place, not a joint
        posts.append((f"post_{side}", seats.manifold_to_trimesh(closure.wire.translate([moved, 0.0, 0.0]))))
        if closure.click is not None:    # the bought catch, in its seat
            posts.append((f"catch_{side}", seats.manifold_to_trimesh(closure.click.translate([moved, 0.0, 0.0]))))
        snaps += closure.declared(f"arm_{side}", f"post_{side}", (moved, 0.0, 0.0), f"catch_{side}")
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(s) for _, s in parts])
    across = p["inner_d"] + 2 * p["thick"]  # the outer diameter, as a customer orders a hoop
    worn = Piece("earring", parts, across, across, hardware=hardware, links=links, closures=snaps)
    order = checklist.Order("earrings", karat=f"{karat}k", bodies=4, design="hoop", length_mm=across,
                            piece_type=kind)
    return Finished(metal, [], order, camera=None, findings=tuple(posts), assembly=worn, photo_stones=[])


def test_a_plain_hinged_hoop_passes_the_sign_off_in_both_weights(out: Path | None = None):
    rep = versions.two_versions(hoop_pair(), out or tempfile.mkdtemp())
    assert rep["standard"]["castable"], rep["standard"]["failing"]
    # the light version: signed like the standard one, or refused with the reason said
    assert rep["lightweight"]["castable"] if rep["lightweight"] else rep["lightweight_reason"], rep
    print("light:", "signed" if rep["lightweight"] else rep["lightweight_reason"])


def test_a_plain_huggie_passes_the_sign_off():
    rep = versions.standard(hoop_pair(p=HUGGIE, kind="earring.huggie"), tempfile.mkdtemp())
    assert rep["castable"], rep["failing"]


def shut(piece: Finished) -> tuple[list, list]:
    from bench import closures as C

    return C.check(piece.metal, piece.order, piece.assembly, piece.findings)


def test_a_hoop_post_that_is_long_enough_springs_past_a_nib():
    bad, said = shut(hoop_pair())
    assert not bad, bad
    assert sum("snaps behind" in line for line in said) == 2, said


def test_the_same_hoop_with_no_nib_is_refused():
    keep = EH.NIB
    try:
        EH.NIB = 0.0
        bad, _ = shut(hoop_pair())
        assert any("nothing keeps it shut" in line or "without the spring" in line for line in bad), bad
    finally:
        EH.NIB = keep


def test_the_same_snap_on_a_post_half_as_long_is_refused_as_bent_for_good():
    piece = hoop_pair()
    short = []
    for c in piece.assembly.closures:
        root = tuple(float(v) for v in np.asarray(c.spring.tip) - (4.0, 0.0, 0.0))    # 4 mm of post instead of 9
        short.append(replace(c, spring=replace(c.spring, root=root)))
    bad, _ = shut(replace(piece, assembly=replace(piece.assembly, closures=short)))
    assert any("stays bent" in line for line in bad), bad


def test_a_huggies_post_snaps_into_a_bought_catch_seated_in_its_hoop():
    assert not EH.hoop_parts("body", dict(HUGGIE), 18)[1].sprung
    piece = hoop_pair(p=HUGGIE, kind="earring.huggie")
    bad, said = shut(piece)
    assert not bad, bad
    assert sum("maker's word, not measured by us" in line for line in said) == 2, said
    sheet = C.sheet(checklist.Order("earrings", karat="18k", bodies=4, design="hoop"), piece.assembly)
    assert sum("buy the fitting first" in line for line in sheet) == 2, sheet
    silver = [replace(c, fitting=replace(c.fitting, metal="sterling silver")) for c in piece.assembly.closures]
    bad, _ = shut(replace(piece, assembly=replace(piece.assembly, closures=silver)))
    assert any("silver" in line for line in bad), bad


def test_an_unsprung_posts_arm_swings_clear_of_the_band():
    """Huggies and small hoops keep the round pocket. The post squeezes through its neck (that is the catch), so it is
    swung as thin as the neck: what that still meets is not the catch but the band's end."""
    for p in (HUGGIE, {**P, "inner_d": 12.0}, {**P, "inner_d": 13.5}):
        (hoop, arm), c, _bought, _ = EH.hoop_parts("body", dict(p), 18)
        assert not c.sprung, p
        u = (c.catch - c.pivot) / np.linalg.norm(c.catch - c.pivot)
        thin = EH._rod(c.root - u * 0.6, c.catch + u * 0.5, EH.WIRE_D - EH.SNAP_MM - 0.02)
        swung = arm.solid + thin
        for deg in range(0, 41):
            o = c.pivot
            turned = swung.translate((-o).tolist()).rotate([0.0, 0.0, -float(deg)]).translate(o.tolist())
            assert (turned ^ hoop.solid).volume() < 1e-3, (p["inner_d"], deg, (turned ^ hoop.solid).volume())


def changed(piece: Finished, name: str, change) -> Finished:
    parts = [(n, change(m) if n == name else m) for n, m in piece.assembly.parts]
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(s) for _, s in parts])
    return replace(piece, metal=metal, assembly=replace(piece.assembly, parts=parts))


def test_a_hinge_pressed_together_is_told_as_such():
    pressed = changed(hoop_pair(), "arm_l", lambda m: m.translate([0.0, 0.0, 0.2]))    # along the pin: 0.1 mm left
    rep = versions.standard(pressed, tempfile.mkdtemp())
    assert not rep["castable"] and any(f.startswith("split:") and "0.100 mm apart" in f for f in rep["failing"]), \
        rep["failing"]


def test_a_knuckle_thinned_to_a_skin_is_refused():
    piece = hoop_pair()
    hoop_box = dict(piece.assembly.hardware)["pin_l"].bounding_box()    # the pin runs along Z through the knuckles
    x, y = (hoop_box[0] + hoop_box[3]) / 2, (hoop_box[1] + hoop_box[4]) / 2

    def shaved(arm):
        ring = m3d.Manifold.cylinder(0.9, 1.2, 1.2, 96) - m3d.Manifold.cylinder(0.9, 0.65, 0.65, 96)    # bore 0.405
        away = m3d.Manifold.cube([2.0, 4.0, 0.9]).translate([-2.0, -2.0, 0.0])      # the side away from the arm
        return arm - (ring ^ away).translate([x, y, -0.45])

    rep = versions.standard(changed(piece, "arm_l", shaved), tempfile.mkdtemp())
    assert not rep["castable"] and any(f.startswith("wall.") for f in rep["failing"]), rep["failing"]


def test_a_hoop_of_the_wrong_size_or_without_its_assembly_is_not_measured_as_right():
    piece = hoop_pair()
    sent = piece.metal

    def length(order, assembly):
        exp = replace(checklist.expected(order, []), worn_mm=checklist.worn_earrings(order, assembly, sent))
        [r] = final_check.check_earring_length(sent, exp)
        return r

    good = length(piece.order, piece.assembly)
    assert good.status == final_check.PASS and good.value is not None, good
    wrong = length(replace(piece.order, length_mm=piece.order.length_mm + 4), piece.assembly)
    assert wrong.status == final_check.FAIL, wrong
    assert length(piece.order, None).value is None
    moved = replace(piece.assembly, parts=[(n, m.translate([0.0, 0.2, 0.0])) for n, m in piece.assembly.parts])
    assert length(piece.order, moved).value is None, "an assembly that is not the file's proves no size"
    shells = piece.metal.split(only_watertight=False)
    twice = trimesh.util.concatenate([shells[0], shells[0].copy(), *shells[2:]])    # one delivered twice, one missing
    assert len(twice.split(only_watertight=False)) == 4
    assert checklist.worn_earrings(piece.order, piece.assembly, twice) == (), "two castings claimed one part"


if __name__ == "__main__":
    for test in (test_a_hoop_post_that_is_long_enough_springs_past_a_nib,
                 test_the_same_hoop_with_no_nib_is_refused,
                 test_the_same_snap_on_a_post_half_as_long_is_refused_as_bent_for_good,
                 test_a_huggies_post_snaps_into_a_bought_catch_seated_in_its_hoop,
                 test_an_unsprung_posts_arm_swings_clear_of_the_band):
        test()
        print("ok", test.__name__)
    test_a_hoop_of_the_wrong_size_or_without_its_assembly_is_not_measured_as_right()
    print("ok test_a_hoop_of_the_wrong_size_or_without_its_assembly_is_not_measured_as_right")
    test_a_plain_hinged_hoop_passes_the_sign_off_in_both_weights()
    print("ok test_a_plain_hinged_hoop_passes_the_sign_off_in_both_weights")
    test_a_plain_huggie_passes_the_sign_off()
    print("ok test_a_plain_huggie_passes_the_sign_off")
    test_a_hinge_pressed_together_is_told_as_such()
    print("ok test_a_hinge_pressed_together_is_told_as_such")
    test_a_knuckle_thinned_to_a_skin_is_refused()
    print("ok test_a_knuckle_thinned_to_a_skin_is_refused")
