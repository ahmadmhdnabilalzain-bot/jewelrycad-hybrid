"""Round-wire rings (cad/shank_wire.py): the two recorded readings build to one castable solid that passes the final
check at US 4, 7 and 11, the reading picks the wire head, and nothing outside the module's kind is claimed. Plain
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
from cad import intent as I, plan, shank_wire as SW  # noqa: E402

READINGS = json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]


def spec_of(key):
    return D.from_dict(copy.deepcopy(READINGS[key]["spec"]))


def final_check(spec, it, asm, rep):
    """final_check.check_mesh with Expected filled as engine/verify.py fills it."""
    mesh = plan.to_mesh(asm)
    group = spec.stones[0]
    expected = FC.Expected(
        category="ring", bodies=rep["cast_bodies"], inner_diameter_mm=it.id_mm, karat="18k", colour=spec.metal.colour,
        stones=[FC.ReadStones(group.role, group.shape, group.count, group.size_rel)],
        grams=round(W.weight_g(mesh.volume, "18k", spec.metal.colour), 2), cast_in_place=False, open_shank=False)
    return mesh, FC.check_mesh(mesh, expected, asm.export_stones())


def test_the_recorded_wire_rings_build_and_pass_the_final_check():
    for key in ("rg190", "rg230"):
        for us in (4, 7, 11):
            spec = spec_of(key)
            it = I.design_intent(spec, us_size=us, karat=18)
            assert not it.missing, (key, us, it.missing)
            asm, rep = plan.build(it)
            mesh, results = final_check(spec, it, asm, rep)
            assert mesh.is_watertight and mesh.body_count == 1, (key, us, mesh.body_count)
            failed = [r.line() for r in results if not r.ok]
            assert not failed, (key, us, failed)
            assert len(asm.stones()) == 1, (key, us)


def test_the_reading_not_the_name_picks_the_wire_head():
    spec = spec_of("rg190")
    spec.motifs = ["motif.scroll"]
    it = I.design_intent(spec, us_size=7)
    head = it.element("wire_head")
    assert head.params["motif"] == "scrolls" and "motif:motif.scroll" in head.covers, head
    assert it.expect["head_top"] < I.design_intent(spec_of("rg190"), us_size=7).expect["head_top"]


def test_the_stone_follows_the_reading():
    small, big = spec_of("rg230"), spec_of("rg230")
    big.stones[0].size_rel = 0.10
    sizes = [I.design_intent(s, us_size=7).stones[0].size_mm[0] for s in (small, big)]
    assert sizes[1] > sizes[0], sizes


def test_other_rings_are_left_to_their_builders():
    two = spec_of("rg190")
    two.stones[0].count = 2
    plain = spec_of("rg230")
    plain.motifs = ["motif.heart"]
    assert not SW.matches(two) and not SW.matches(plain)
    claimed = [k for k, r in READINGS.items() if SW.matches(I.reimagine(D.from_dict(r["spec"]), []))]
    assert claimed == ["rg190", "rg230"], claimed


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("test_shank_wire: all checks passed")
