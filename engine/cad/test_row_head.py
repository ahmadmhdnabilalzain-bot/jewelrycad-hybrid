"""Self-check for engine/cad/row_head.py: rows of large stones across the top of a ring.

- every cut a row is ordered in, on both constructions: one closed body, each stone in its seat and held on both sides
  (quality.stone_checks measures the finished metal), no two stones touching
- a claw row whose claws are left out is refused by the same measurement
- the recorded readings `fivestone` and `adcad323` build whole at US 4, 7 and 12 with the photo's count, castable
- stones read too large for their count step down with the count kept; a row nothing can fit is a named gap
Run: cd engine && uv run python cad/test_row_head.py"""
import json
import re
import warnings
from pathlib import Path

import numpy as np

from cad import heads as H, intent as I, plan as P, quality as Q, row_head as RH
from cad.types import Assembly, Part, PlanGap

warnings.filterwarnings("ignore")
ID = 17.32
READINGS = Path(__file__).resolve().parents[2] / "analysis" / "understanding" / "readings.json"
CUTS = [(RH.SHARED, "round", 7, 2.5, 2.5), (RH.SHARED, "emerald", 6, 3.6, 2.6), (RH.SHARED, "emerald", 7, 2.5, 3.5),
        (RH.SHARED, "oval", 5, 4.0, 3.0), (RH.SHARED, "oval", 7, 3.0, 4.0), (RH.SHARED, "princess", 7, 2.5, 2.5),
        (RH.SHARED, "cushion", 5, 3.0, 3.0), (RH.SHARED, "asscher", 5, 3.5, 3.5), (RH.SHARED, "radiant", 5, 4.0, 3.0),
        (RH.BAR, "round", 5, 1.5, 1.5), (RH.BAR, "round", 5, 2.1, 2.1), (RH.BAR, "princess", 5, 2.0, 2.0),
        # large stones lean far apart round the finger: their claws missed them from 5.5 mm up (CC-03)
        (RH.SHARED, "round", 3, 5.5, 5.5), (RH.SHARED, "round", 3, 8.0, 8.0), (RH.SHARED, "round", 3, 10.0, 10.0),
        (RH.SHARED, "oval", 3, 8.0, 10.0), (RH.SHARED, "emerald", 3, 6.0, 8.0), (RH.BAR, "round", 3, 6.0, 6.0)]


def band(lay):
    th = list(range(0, 181, 5))
    n = len(th)
    path = {"theta": th, "w": [2.1] * n, "t": [1.7] * n, "y": [0.0] * n, "r_in": [ID / 2] * n, "mirror": True}
    return RH.carry(lay, path, 1.0)


def ring(lay, part=None):
    path = band(lay)
    asm = Assembly(meta={"intent": {"id_mm": ID}})
    asm.add(Part("shank", "shank", P._tube(P._closed_loop(path), "d", 0.15, closed=True)[0]),
            part or RH.build("row", lay, path, 18))
    return asm, P.union(asm)


def bodies(metal) -> int:
    return sum(b.volume() > 1e-3 for b in metal.decompose())


def test_every_cut():
    for template, shape, n, row, across in CUTS:
        what = f"{template} {n} x {shape} {row} x {across}"
        asm, metal = ring(RH.layout(template, shape, n, row, across, ID))
        rep = Q.stone_checks(metal, asm.stones(), expected=n)
        assert rep["pass"], (what, rep["problems"][:3])
        assert bodies(metal) == 1, (what, bodies(metal))


def test_no_stone_stands_on_its_culet():
    """Every culet hangs over an open hole down to the finger, a bar's end stones included."""
    import final_check as FC
    for template, n in ((RH.SHARED, 5), (RH.BAR, 5)):
        asm, metal = ring(RH.layout(template, "round", n, 2.1, 2.1, ID))
        stones = [g.to_export() for g in asm.stones()]
        assert not FC._buried_culets(metal, stones), template
        for g in stones:
            up = np.asarray(g.direction, float)
            seen = metal.ray_cast(np.asarray(g.position) - 1.2 * up, np.asarray(g.position) - 8.0 * up)
            assert not seen, (template, g.position, "the light hole is closed")


def test_claws_hold():
    lay = RH.layout(RH.SHARED, "emerald", 6, 3.6, 2.6, ID)
    part = RH.build("row", lay, band(lay), 18)
    bare = Part("row", "head", P._empty(), part.stones, part.cutters)
    asm, metal = ring(lay, bare)
    rep = Q.stone_checks(metal, asm.stones())
    assert sum("not retained" in p for p in rep["problems"]) == 6, rep["problems"]


def test_a_bar_past_the_finger_is_refused():
    try:
        RH.layout(RH.BAR, "round", 3, 10.0, 10.0, ID)
    except PlanGap as e:
        assert "past the finger" in str(e), e
    else:
        raise AssertionError("a 32 mm bar on a 17 mm finger was laid out")


def test_stepped_down_stones_are_said():
    """9 stones asked at 5 mm came out 2.9 mm with no word of it (CC-07)."""
    lay = RH.fitted(RH.SHARED, "round", 9, 5.0, 5.0, ID)
    said = RH.build("row", lay, band(lay), 18).meta["said"]
    assert "5" in said and f"{lay.width:g}" in said, said
    fits = RH.fitted(RH.SHARED, "round", 5, 2.0, 2.0, ID)
    assert "said" not in RH.build("row", fits, band(fits), 18).meta


# long stones laid along the row splay furthest, and the other cuts CC-03 named (CUTS holds the rest)
LARGE = [("round", 6.5, 6.5), ("emerald", 6.0, 4.0), ("emerald", 8.0, 6.0), ("oval", 10.0, 8.0),
         ("cushion", 6.0, 6.0), ("princess", 6.0, 6.0), ("pear", 8.0, 5.0), ("marquise", 10.0, 5.0)]


def test_large_stones_held():
    """Three stones of the usual engagement sizes: seated and held in one body, turned along the row or across it."""
    for shape, row, across in LARGE:
        asm, metal = ring(RH.layout(RH.SHARED, shape, 3, row, across, ID))
        rep = Q.stone_checks(metal, asm.stones(), expected=3)
        assert rep["pass"], (shape, row, across, rep["problems"][:3])
        assert bodies(metal) == 1, (shape, row, across, bodies(metal))


def test_the_agent_page():
    """The stones page's row example runs as written and passes its own check, and the brief names the builder."""
    import yaml
    root = Path(__file__).resolve().parents[2]
    section = (root / "agent/skills/stones.md").read_text().split("## A row of large stones across a ring")[1]
    seen = {}
    block = re.search(r"\n((?:    .*\n|\n)+)", section).group(1)     # the first indented example
    exec("\n".join(line[4:] for line in block.split("\n")), seen)
    assert seen["report"]["pass"] and bodies(seen["metal"]) == 1, seen["report"]["problems"][:3]
    assert seen["mesh"].is_watertight and len(seen["stones"]) == 3 and not seen["lay"].note
    parts = yaml.safe_load((root / "agent/brief_map.yaml").read_text())["parts"]
    tools = lambda element: [t for p in parts if element in p["match"] for t in p.get("tools", [])]
    for element in ("head.shared_prong", "shank.shared_prong", "head.bar"):
        assert "engine/cad/row_head.py" in tools(element), element
    assert "engine/channel_band.py#build" in tools("shank.channel")


def test_claw_tips_stand_as_high_as_the_trade_rule():
    """Over each girdle, in its own stone's frame, a row's claws stand where a one-stone claw would
    (seat_rules.prong_tip_set): measured on the finished metal. They stood up to 1.3 mm short of it (CC-03)."""
    for shape, size, n in (("round", 2.5, 7), ("round", 5.5, 3), ("round", 8.0, 3)):
        lay = RH.layout(RH.SHARED, shape, n, size, size, ID)
        asm, metal = ring(lay)
        pr = H.proportions(shape, size)
        rule = H.retainer_top(size, pr["girdle"] / 2, 2 * RH.holder_radius(lay, 18)) - pr["girdle"] / 2
        verts = np.asarray(metal.to_mesh().vert_properties)[:, :3]
        for stone in asm.stones():
            up = np.asarray(stone.direction, float)
            rel = verts - np.asarray(stone.position, float)
            height = rel @ up
            near = np.linalg.norm(rel - height[:, None] * up, axis=1) < lay.pitch / 2 + RH.holder_radius(lay, 18)
            over = float(height[near].max()) - pr["girdle"] / 2
            assert abs(over - rule) < 0.06, (size, round(over, 3), round(rule, 3))


def test_the_agents_pages_run():
    """The examples of agent/skills (row_head, channel_band, heads) run as written (CC-05)."""
    skills = Path(__file__).resolve().parents[2] / "agent" / "skills"
    ran = 0
    for page in ("stones.md", "heads.md"):
        lines = (skills / page).read_text(encoding="utf-8").split("\n")
        blocks, code = [], []
        for line in lines + [""]:
            if line.startswith("    ") or (code and not line):
                code.append(line[4:])
            elif code:
                blocks, code = blocks + ["\n".join(code)], []
        for block in blocks:
            if any(k in block for k in ("row_head", "channel_band.build", "heads as H")):
                exec(compile(block, page, "exec"), {})
                ran += 1
    assert ran == 3, ran


def test_recorded_rings():
    import castability as CA
    import design_spec as D
    readings = json.loads(READINGS.read_text())["readings"]
    for name, count in (("fivestone", 5), ("adcad323", 6)):
        for us in (4, 7, 12):
            it = I.design_intent(D.from_dict(readings[name]["spec"]), None, us_size=us, karat=18)
            assert not it.missing, (name, it.missing)
            asm, info = P.build(it)
            assert len(asm.stones()) == count == it.expected_stones and "head.style" in info["claims"], (name, us, info)
            rep = Q.stone_checks(P.union(asm), asm.stones(), expected=count)
            assert rep["pass"], (name, us, rep["problems"][:3])
            cast, _ = CA.analyse(np.asarray(P.to_mesh(asm).triangles), kind="ring", karat=18)
            assert cast["verdict"] != "fail", (name, us, {k: c for k, c in cast["checks"].items() if c["verdict"] == "fail"})


def test_too_large_for_the_count():
    lay = RH.fitted(RH.SHARED, "emerald", 6, 7.0, 5.0, ID)
    assert len(lay.seats) == 6 and lay.half_deg <= RH.ROW_FIT_DEG and abs(lay.row_mm / lay.across_mm - 1.4) < 0.01, lay
    try:
        RH.fitted(RH.SHARED, "round", 60, 3.0, 3.0, ID)
    except PlanGap as e:
        assert "60 x round" in str(e), e
    else:
        raise AssertionError("60 stones laid across the top of one finger")


if __name__ == "__main__":
    test_too_large_for_the_count()
    test_every_cut()
    test_no_stone_stands_on_its_culet()
    test_claws_hold()
    test_stepped_down_stones_are_said()
    test_the_agents_pages_run()
    test_a_bar_past_the_finger_is_refused()
    test_large_stones_held()
    test_the_agent_page()
    test_claw_tips_stand_as_high_as_the_trade_rule()
    test_recorded_rings()
    print("row head: every cut seated and held in one body; fivestone and adcad323 build at US 4, 7, 12: OK")
