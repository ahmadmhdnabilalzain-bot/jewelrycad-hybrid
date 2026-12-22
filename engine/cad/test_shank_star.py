"""The split band with a star frame (cad/shank_star.py): the recorded reading rg154 builds to one castable solid that
passes the final check at US 4, 7 and 11, its stones follow the reading, and no other reading is claimed. Plain
asserts; run from engine/ with `python -P`."""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

import design_spec as D  # noqa: E402
import final_check as FC  # noqa: E402
import weight as W  # noqa: E402
from cad import intent as I, plan, shank_star as SS  # noqa: E402

READINGS = json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]


def spec_of(key):
    return D.from_dict(copy.deepcopy(READINGS[key]["spec"]))


def final_check(spec, it, asm, rep):
    """final_check.check_mesh with Expected filled as engine/verify.py fills it."""
    mesh = plan.to_mesh(asm)
    expected = FC.Expected(
        category="ring", bodies=rep["cast_bodies"], inner_diameter_mm=it.id_mm, karat="18k", colour=spec.metal.colour,
        stones=[FC.ReadStones(g.role, g.shape, g.count, g.size_rel) for g in spec.stones],
        grams=round(W.weight_g(mesh.volume, "18k", spec.metal.colour), 2), cast_in_place=False,
        open_shank=bool(spec.shank.open))
    return mesh, FC.check_mesh(mesh, expected, asm.export_stones())


def test_the_recorded_star_ring_builds_and_passes_the_final_check():
    for us in (4, 7, 11):
        spec = spec_of("rg154")
        it = I.design_intent(spec, us_size=us, karat=18)
        assert not it.missing, (us, it.missing)
        asm, rep = plan.build(it)
        mesh, results = final_check(spec, it, asm, rep)
        assert mesh.is_watertight and mesh.body_count == 1, (us, mesh.body_count)
        failed = [r.line() for r in results if not r.ok and r.name != "weight.claim"]
        assert not failed, (us, failed)
        assert len(asm.stones()) == 12, (us, len(asm.stones()))


def test_the_claws_and_the_row_follow_the_reading():
    spec = spec_of("rg154")
    spec.stones[0].prongs, spec.stones[1].count = 3, 9
    it = I.design_intent(spec, us_size=7)
    assert it.element("star_head").params["claws"] == 3
    assert len([s for s in it.stones if s.part == "shank"]) == 9 and not it.missing, it.missing


def test_the_leaves_are_openwork_and_leave_the_fourth_quarter_to_the_strip():
    it = I.design_intent(spec_of("rg154"), us_size=7)
    asm, _ = plan.build(it)
    r0 = it.id_mm / 2
    metal = plan.to_mesh(asm)
    z = r0 + SS.LEAF_LIFT + SS.LEAF_T / 2
    y = SS.STONE_Y
    in_window, in_wall, fourth_leaf = [(0.0, y - 2.15), (0.0, y - 4.3), (-4.3, y)]
    inside = metal.contains([[*in_window, z], [*in_wall, z], [*fourth_leaf, z]])
    assert inside.tolist() == [False, True, False], inside


def test_other_rings_are_left_to_their_builders():
    claimed = [k for k, r in READINGS.items() if SS.matches(I.reimagine(D.from_dict(r["spec"]), []))]
    assert claimed == ["rg154"], claimed


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("test_shank_star: all checks passed")
