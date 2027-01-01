"""Is there gold over a set stone's edge to push down on it? bench.held reads it round each stone every 4 degrees on
the metal as written. Planted: a flat-backed ruby whose lip is level with its upright side (stones.seated passes it),
beside the same ruby with a lip over it. Run: python -P test_stone_held.py"""
import warnings

import manifold3d as m3d
import numpy as np

import export
import final_check
import seats as S
import test_seat_record_library as T
from bench import held
from cad import quality

warnings.filterwarnings("ignore")

EDGE = 0.12                      # export.cabochon_mesh: the upright edge of a flat stone this high
RUBY = export.Stone("cabochon", (3.0, 3.0), (0.0, 0.0, 0.01), (0, 0, 1), "bezel", (1, 0, 0), "ruby",
                    {"dome_mm": 1.2, "table": 0.7})


def tube(r: float, lo: float, hi: float):
    return m3d.Manifold.cylinder(hi - lo, r, circular_segments=180).translate((0, 0, lo))


def pocket(high: float, lip: float = 0.6, cut_side: float | None = None, over: float = 0.0):
    """A plate with its face at z = 0 and on it a collar `high` tall and `lip` thick round the ruby's place. cut_side:
    the collar taken away where x > cut_side. over: a collar closed over the stone by this much."""
    plate = m3d.Manifold.cube((9.0, 9.0, 1.5), True).translate((0, 0, -0.75))
    collar = tube(1.52 + lip, -0.01, high) - tube(1.52, -0.02, high + 0.1)
    if cut_side is not None:
        collar -= m3d.Manifold.cube((4.0, 9.0, 3.0), True).translate((cut_side + 2.0, 0, 1.0))
    if over:
        collar += tube(1.52 + lip, high - 0.1, high) - tube(1.5 - over, high - 0.2, high + 0.1)
    return S.manifold_to_trimesh(plate + collar)


def read(metal, stone=RUBY) -> dict:
    rows = held.lips(metal, [stone])
    assert len(rows) == 1, rows
    return rows[0]


level, healthy = pocket(EDGE), pocket(0.5)
assert quality.stone_checks(S.trimesh_to_manifold(level), [RUBY])["pass"], "the hole this test is for is gone"

got, well = read(level), read(healthy)
assert got["azimuths"] == 90, got
assert abs(got["edge_mm"] - EDGE) < 0.02, got["edge_mm"]
assert got["held_share"] == 0.0 and got["bare_deg"] == 360, got
assert well["held_share"] == 1.0 and well["bare_deg"] == 0, well
assert abs(well["high_mm"] - (0.5 - EDGE)) < 0.03 and abs(well["thick_mm"] - 0.6) < 0.05, well

half = read(pocket(0.5, cut_side=0.0))
assert 0.4 < half["held_share"] < 0.6 and 170 <= half["bare_deg"] <= 200, half

thin = read(pocket(0.5, lip=0.1))          # high enough, too thin to be pushed
assert thin["held_share"] == 0.0 and thin["high_share"] == 1.0, thin

assert read(pocket(0.6, over=0.25))["held_share"] == 1.0, "a bezel already closed over the stone holds it"

round_gem = export.Stone("round", (3.0, 3.0), (0.0, 0.0, 0.6), (0, 0, 1), "bezel", (1, 0, 0), "diamond", {})
top = 0.6 + 0.015 * 3.0                    # its girdle's top edge
assert read(pocket(top), round_gem)["held_share"] == 0.0
assert read(pocket(top + 0.4), round_gem)["held_share"] == 1.0

# the library's own collet on a small stone: its lip is seat_rules.bezel_lip_height, taken from the girdle's lower edge
for d in (1.3, 2.5):
    metal, stones = T.on_block(S.collet_setting(d, T.top()))
    mine = held.lips(metal, stones)
    assert mine and all(r["held_share"] == 1.0 for r in mine), (d, mine)

for name in ("bezel_round", "bezel_oval", "flush", "collet"):     # the library's other walled settings
    mine = held.lips(*T.CASES[name]())
    assert mine and all(r["held_share"] == 1.0 for r in mine), (name, mine)

claw = export.Stone("round", (3.0, 3.0), (0.0, 0.0, 0.6), (0, 0, 1), "prong", (1, 0, 0), "diamond", {})
assert held.lips(healthy, [claw]) == [], "claws are not a lip: stones.seated asks them"


# ---- what is refused (the lead's figures, ours): bare over 90 degrees in one stretch, or held under 60 % in all
def arcs(*spans, high=0.5):
    """The plate with collar only over the given (from, to) degrees, counted from the stone's x axis."""
    plate = m3d.Manifold.cube((9.0, 9.0, 1.5), True).translate((0, 0, -0.75))
    collar = tube(2.12, -0.01, high) - tube(1.52, -0.02, high + 0.1)
    keep = m3d.Manifold()
    for a, b in spans:
        t = np.radians(np.linspace(a, b, 40))
        wedge = [(0.0, 0.0)] + [(3.5 * np.cos(v), 3.5 * np.sin(v)) for v in t]
        keep += m3d.Manifold.extrude(m3d.CrossSection([wedge]), high + 1.0).translate((0, 0, -0.5))
    return S.manifold_to_trimesh(plate + (collar ^ keep))


def judged(metal, **extra):
    stone = export.Stone(RUBY.shape, RUBY.size_mm, RUBY.position, RUBY.direction, RUBY.setting, RUBY.x_axis,
                         RUBY.material, {**RUBY.extra, **extra})
    return held.problems(metal, [stone])


bad, told = judged(level)
assert len(bad) == 1 and "stone 0" in bad[0] and "360 degrees" in bad[0] and "0.12 mm" not in bad[0], (bad, told)
assert told and "o'clock" in told[0] and "mm of height missing" in told[0], told
assert judged(healthy) == ([], []), judged(healthy)
assert held.problems(pocket(top + 0.4), [round_gem]) == ([], []), "a healthy tube"

half = arcs((-50, 50), (130, 230))                 # two ends, 200 of 360 degrees: 56 % held, bare 80 twice
assert judged(half)[0], "an undeclared half bezel is refused"
bad, told = judged(half, open_bezel=True)
assert not bad and len(told) == 3, (bad, told)     # declared: passes, and says so beside its two bare stretches
assert "open bezel" in " ".join(told), told
assert judged(arcs((-100, 100)), open_bezel=True)[0], "200 degrees on one side are not two ends"
assert judged(arcs((-40, 40), (140, 220)), open_bezel=True)[0], "two ends of 160 degrees do not hold half the round"
assert judged(arcs((0, 50), (90, 140), (180, 230), (270, 320)))[0], "held in four short bits: 55 %"
bad, told = judged(arcs((30, 330)))                # one stretch of 60 bare: held, remarked
assert not bad and len(told) == 1 and "3 o'clock" in told[0], (bad, told)
assert judged(arcs((50, 310)))[0], "one stretch of 100 bare"

# the delivered check, and the declaration through the manifest and back
statuses = [r.status for r in final_check.check_stones(level, [RUBY], [final_check.ReadStones("centre", "cabochon", 1, 3.0)])
            if r.name == "stones.held"]
assert statuses == [final_check.FAIL, final_check.WARN], statuses
results = [r for r in final_check.check_stones(healthy, [RUBY], [final_check.ReadStones("centre", "cabochon", 1, 3.0)])
           if r.name == "stones.held"]
assert [r.status for r in results] == [final_check.PASS], results
row = {"shape": "cabochon", "size_mm": [3, 3], "position": [0, 0, 0], "direction": [0, 0, 1], "setting": "bezel",
       "x_axis": None, "material": "ruby", "open_bezel": True}
assert final_check.placements({"stone_placements": [row]})[0].extra.get("open_bezel") is True
# the spec sheet, in a setter's words: one entry a stone, all stones on one line, an open bezel said once
assert held.sheet_lines(healthy, [RUBY]) == []
assert held.sheet_lines(arcs((30, 330)), [RUBY]) == [
    "rim: stone 0, 3 o'clock: 0.15 mm low over 60 degrees; push from the sides first"], held.sheet_lines(arcs((30, 330)), [RUBY])
two = held.sheet_lines(arcs((30, 330)), [RUBY, RUBY])
assert len(two) == 1 and "stone 0, 3 o'clock" in two[0] and "; stone 1, 3 o'clock" in two[0], two
assert two[0].count("push from the sides first") == 1, two
many = held.sheet_lines(level, [RUBY] * 9)
assert len(many) == 1 and "stone 5" in many[0] and "stone 6" not in many[0] and "3 more stones" in many[0], many
opened = export.Stone(RUBY.shape, RUBY.size_mm, RUBY.position, RUBY.direction, RUBY.setting, RUBY.x_axis, RUBY.material,
                      {**RUBY.extra, "open_bezel": True})
assert held.sheet_lines(half, [opened, opened]) == ["open bezel by design: stones 0, 1; set by their two ends"]

import tempfile
from bench import checklist

with tempfile.TemporaryDirectory() as d:
    rep = checklist.sign_off(arcs((30, 330)), [RUBY], checklist.Order("pendant", length_mm=9), d, photo_stones=[])
    text = " ".join(final_check.pdf_text(rep["files"]["pdf"]).split())
    assert "0.15 mm low over 60 degrees" in text, text[-900:]

# ---- set metal that was never cast: gold added near a stone may not exceed gold taken away there
def ring_(r0, r1, z0, z1):
    return (m3d.Manifold.cylinder(z1 - z0, r1, r1, 180) - m3d.Manifold.cylinder(z1 - z0, r0, r0, 180)).translate((0, 0, z0))


def gold(cast, shut, stone=RUBY):
    row, = held.set_gold(S.manifold_to_trimesh(cast), S.manifold_to_trimesh(shut), [stone])
    return row


plate = m3d.Manifold.cube((9.0, 9.0, 1.5), True).translate((0, 0, -0.75))
upright = plate + ring_(1.52, 2.12, -0.01, 0.8)
drawn = gold(upright, upright + ring_(1.25, 1.53, 0.5, 0.75))          # a lip drawn from nothing
assert drawn["from_nothing"] and drawn["added_mm3"] > 0.5 and drawn["removed_mm3"] < 0.01, drawn
top = 0.5 + 0.3 * (2.12 ** 2 - 1.52 ** 2) / (2.12 ** 2 - 1.3 ** 2)     # the top 0.3 of the wall, laid inward: same gold
pushed = gold(upright, plate + ring_(1.52, 2.12, -0.01, 0.5) + ring_(1.3, 2.12, 0.4995, top))
assert not pushed["from_nothing"] and pushed["added_mm3"] > 0.2, pushed
post = lambda at, z0, z1, d=0.7: m3d.Manifold.cylinder(z1 - z0, d / 2, d / 2, 64).translate((at, 0, z0))
claw = plate + post(1.75, -0.01, 1.2)
bent = gold(claw, plate + post(1.75, -0.01, 0.6) + post(1.5, 0.55, 0.85, 0.6))      # bent over and filed: less metal
assert not bent["from_nothing"] and bent["removed_mm3"] > bent["added_mm3"] > 0.01, bent
same = gold(claw, claw)
assert same["added_mm3"] == 0.0 and same["removed_mm3"] == 0.0 and not same["from_nothing"] and same["not_drawn"], same
far = gold(claw, claw + post(4.0, -0.01, 1.0))
assert not far["from_nothing"], "gold far from the stone is not the stone's"

# does the gold cover the edge in the set state, how far in, and does the table stand over the rim
shut, = held.cover(pocket(0.6, over=0.25), [RUBY])
assert shut["share"] == 1.0 and 0.2 <= shut["by_mm"] <= 0.27, shut
loose, = held.cover(pocket(0.9), [RUBY])
assert loose["share"] == 0.0 and loose["by_mm"] == 0.0 and loose["lip_mm"] > 0.5, loose
assert "table_over_rim_mm" in loose and "thick_mm" in loose, loose

print("test_stone_held: OK")
