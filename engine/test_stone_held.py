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
from bench import checklist, claws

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

# ---- one shared set state: the cast rim pushed over, never more gold than was cast, the sum proved inside
def pushed_over(cast_man, stone):
    cast_ = S.manifold_to_trimesh(cast_man)
    shut_ = claws.press(cast_, [stone])
    row, = held.set_gold(cast_, shut_, [stone])
    over_, = held.cover(shut_, [stone])
    return cast_, shut_, row, over_


cast_, shut_, row, over_ = pushed_over(upright, RUBY)
assert over_["share"] == 1.0 and over_["by_mm"] >= 0.08, over_
assert not row["from_nothing"] and row["added_mm3"] > 0.1, row
assert 0.97 * cast_.volume <= shut_.volume <= cast_.volume + held.GOLD_TOL_MM3, (cast_.volume, shut_.volume)
assert len(S.trimesh_to_manifold(shut_).decompose()) == 1
OVAL = export.Stone("cabochon", (4.0, 3.0), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), "bezel", x_axis=(1.0, 0.0, 0.0), material="ruby")
rim = (m3d.Manifold.cylinder(0.81, 1.0, 1.0, 180).scale((2.62, 2.12, 1))
       - m3d.Manifold.cylinder(0.81, 1.0, 1.0, 180).scale((2.02, 1.52, 1))).translate((0, 0, -0.01))
cast_, shut_, row, over_ = pushed_over(plate + rim, OVAL)
assert over_["share"] == 1.0 and not row["from_nothing"] and shut_.volume <= cast_.volume + held.GOLD_TOL_MM3, (over_, row)

tall = m3d.Manifold.cylinder(2.01, 0.35, 0.35, 64).translate((2.45, 0, -0.01))      # a neighbour, higher than the rim
cast_, shut_, row, over_ = pushed_over(upright + tall, RUBY)
assert over_["share"] == 1.0 and not row["from_nothing"] and shut_.volume <= cast_.volume + held.GOLD_TOL_MM3, (over_, row)

# a low rim with a rounded top on a faceted melee: its inner face is low, and that is what has to travel
MELEE = export.Stone("round", (1.3,), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), "bezel", x_axis=(1.0, 0.0, 0.0), material="diamond")
low = m3d.Manifold.revolve(m3d.CrossSection([[(0.66, -0.3), (0.94, -0.3), (0.94, 0.07), (0.86, 0.13), (0.78, 0.14),
                                              (0.72, 0.11), (0.68, 0.05), (0.66, 0.0)]]), 180)
cast_, shut_, row, over_ = pushed_over(m3d.Manifold.cube((5.0, 5.0, 1.0), True).translate((0, 0, -0.79)) + low, MELEE)
assert over_["share"] == 1.0 and not row["from_nothing"] and shut_.volume <= cast_.volume + held.GOLD_TOL_MM3, (over_, row)

# two stones whose walls touch: each closes its own side, neither drags the other's rim into its neighbour
pair = [export.Stone("cabochon", (3.0, 3.0), (x, 0.0, 0.01), (0, 0, 1), "bezel", (1, 0, 0), "ruby") for x in (0.0, 3.6)]
cast_ = S.manifold_to_trimesh(plate + m3d.Manifold.cube((14.0, 9.0, 1.5), True).translate((1.95, 0, -0.75))
                              + upright + ring_(1.52, 2.12, -0.01, 0.8).translate((3.6, 0, 0)))
shut_ = claws.press(cast_, pair)                                    # it raises where it cannot keep the sum
assert [o["share"] >= 0.95 for o in held.cover(shut_, pair)] == [True, True], held.cover(shut_, pair)
assert held.gold_lines(cast_, shut_, pair) == [] and shut_.volume <= cast_.volume + held.GOLD_TOL_MM3

# and one check that reads whoever drew it
assert held.gold_lines(cast_, shut_, [OVAL]) == []
assert held.gold_lines(S.manifold_to_trimesh(upright), S.manifold_to_trimesh(upright + ring_(1.25, 1.53, 0.5, 0.75)), [RUBY]) \
    == [f"set picture: stone 0 shows {drawn['added_mm3']:.2f} mm3 of gold that is not in the casting "
        f"({drawn['removed_mm3']:.2f} mm3 taken away)"]

# set gold that nobody cast is REFUSED, over the whole piece: more than 0.01 mm3 a stone set
def signed(cast_man, shut_man, stones):
    with tempfile.TemporaryDirectory() as d:
        rep = checklist.sign_off(S.manifold_to_trimesh(cast_man) if isinstance(cast_man, m3d.Manifold) else cast_man, stones,
                                 checklist.Order("pendant", length_mm=9), d, photo_stones=[],
                                 as_set=None if shut_man is None else
                                 S.manifold_to_trimesh(shut_man) if isinstance(shut_man, m3d.Manifold) else shut_man)
        return rep, " ".join(final_check.pdf_text(rep["files"]["pdf"]).split())


def set_refusals(rep):
    return [line for line in rep["failing"] if line.startswith("set picture:")]


MARQ = export.Stone("round", (3.0,), (0.0, 0.0, 1.0), (0, 0, 1), "prong", x_axis=(1.0, 0.0, 0.0), material="diamond")
gem_ = S.trimesh_to_manifold(export.gem_mesh(MARQ))
claws_to = lambda h: [m3d.Manifold.cylinder(h, 0.45, 0.45, 64).translate((1.75 * np.cos(a), 1.75 * np.sin(a), -0.01))
                      for a in np.arange(4) * np.pi / 2]
posts = claws_to(1.22)                                              # to 0.2 over the girdle, where the crown is under the bent tip
head_ = plate + m3d.Manifold.batch_boolean(posts, m3d.OpType.Add) - m3d.Manifold.cylinder(4, 1.56, 1.56, 180).translate((0, 0, 0.7))
extra = m3d.Manifold.cylinder(0.9, 0.4, 0.4, 64).translate((1.2, 1.2, 1.0)) - gem_     # a claw out of nothing
rep, _ = signed(head_, head_ + extra, [MARQ])
line, = set_refusals(rep)
assert not rep["castable"] and "stone 0" in line and "bend cast gold with claws.press" in line and "mm3" in line, line

shut_ = claws.press(S.manifold_to_trimesh(head_), [MARQ], posts)
assert S.trimesh_to_manifold(shut_).genus() == head_.genus(), "a bent claw is no tunnel"
export.clean_for_stl(shut_, bodies=1)                               # and the set state writes as any metal does
rep, _ = signed(head_, shut_, [MARQ])
assert set_refusals(rep) == [], set_refusals(rep)

rep, _ = signed(upright, claws.press(S.manifold_to_trimesh(upright), [RUBY]), [RUBY])
assert set_refusals(rep) == [], set_refusals(rep)

rep, text = signed(upright, None, [RUBY])
assert set_refusals(rep) == [] and "set state not drawn: 1 stone" in text, text[-900:]

# per stone is a remark only (neighbours share gold): the whole piece balances, one stone shows more
two = [export.Stone("cabochon", (3.0, 3.0), (x, 0.0, 0.01), (0, 0, 1), "bezel", (1, 0, 0), "ruby") for x in (0.0, 6.0)]
cast_ = plate + m3d.Manifold.cube((15.0, 9.0, 1.5), True).translate((3.0, 0, -0.75)) + upright + ring_(1.52, 2.12, -0.01, 0.8).translate((6.0, 0, 0))
shut_ = cast_ + ring_(1.25, 1.53, 0.5, 0.75) - ring_(1.62, 2.02, 0.2, 0.9).translate((6.0, 0, 0))
assert held.gold_refusal(S.manifold_to_trimesh(cast_), S.manifold_to_trimesh(shut_), two) == []
assert held.gold_lines(S.manifold_to_trimesh(cast_), S.manifold_to_trimesh(shut_), two)

print("test_stone_held: OK")

# ---- press proves what it hands back: every stone retained, and no gold lost on the way
def refused_by_press(cast_man, stones, *words, claws_=()):
    try:
        claws.press(S.manifold_to_trimesh(cast_man), stones, list(claws_))
    except claws.ClawError as e:
        assert all(w in str(e) for w in words), str(e)
        return str(e)
    raise AssertionError(f"press handed back what it should refuse: {words}")


BEAD = export.Stone("round", (1.3,), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), "bead", x_axis=(1.0, 0.0, 0.0), material="diamond")
face = m3d.Manifold.cube((5.0, 5.0, 1.2), True).translate((0, 0, -0.54)) - S.trimesh_to_manifold(export.gem_mesh(BEAD))
refused_by_press(face, [BEAD], "stone 0", "not retained", "press bends claws and rims", "raise_grains")

# cups standing off a stone inside its wall's reach: the push drives them into the stone and their gold is gone (the owl)
cups = m3d.Manifold.batch_boolean([m3d.Manifold.sphere(0.25, 48).translate((1.78 * np.cos(a), 1.78 * np.sin(a), 0.2))
                                   for a in np.arange(12) * np.pi / 6], m3d.OpType.Add) - S.trimesh_to_manifold(export.gem_mesh(RUBY))
refused_by_press(plate + ring_(2.0, 2.6, -0.01, 0.8) + cups, [RUBY], "lost", "mm3")
tall_ = plate + m3d.Manifold.batch_boolean(claws_to(2.4), m3d.OpType.Add) - m3d.Manifold.cylinder(4, 1.56, 1.56, 180).translate((0, 0, 0.7))
refused_by_press(tall_, [MARQ], "stone 0", "not retained", claws_=claws_to(2.4))      # bent in high over the crown: holds nothing
print("press refusals: OK")

# the limit itself, from both sides: 0.01 mm3 a stone set over the whole piece
speck = lambda v: upright + m3d.Manifold.cube((v, 1.0, 1.0)).translate((-4.5, -0.5, -0.0001))
for stones_, n in (([RUBY], 1), ([RUBY, MARQ], 2)):
    under_, over_ = (held.gold_refusal(S.manifold_to_trimesh(upright), S.manifold_to_trimesh(speck(n * v)), stones_)
                     for v in (0.009, 0.011))
    assert under_ == [] and len(over_) == 1, (n, under_, over_)
print("refusal limit, both sides: OK")

# a thick wall (a tray, a collar): only a lip beside the stone is pushed, the rest of the wall stays where it was cast
thick_ = plate + ring_(1.52, 3.4, -0.01, 0.8)
cast_, shut_, row, over_ = pushed_over(thick_, RUBY)
assert over_["share"] == 1.0 and over_["by_mm"] >= 0.08, over_
a_, b_ = S.trimesh_to_manifold(cast_), S.trimesh_to_manifold(shut_)
far_ = ring_(1.5 + claws.LIP_BAND_MM + 0.05, 4.4, -1.0, 2.0)
assert ((a_ ^ far_) - (b_ ^ far_)).volume() + ((b_ ^ far_) - (a_ ^ far_)).volume() < 2e-3, "metal moved far from the girdle"
assert b_.genus() == a_.genus() and len(b_.decompose()) == 1, (a_.genus(), b_.genus())
print("thick wall, only the lip: OK")

# a drawn set state whose gold barely leans over: refused by the sign-off itself, in words with both figures
CAB = export.Stone("cabochon", (7.16, 7.16), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), "bezel", x_axis=(1.0, 0.0, 0.0), material="ruby")
cab_ = S.trimesh_to_manifold(export.gem_mesh(CAB))
wide_ = m3d.Manifold.cube((12.0, 12.0, 1.5), True).translate((0, 0, -0.75))
for by, n in ((0.045, 1), (0.15, 0)):
    shut_ = wide_ + ring_(3.58 - by, 4.4, -0.01, 1.6) - cab_
    rep, _ = signed(shut_, shut_, [CAB])
    got = [line for line in rep["failing"] if "NOT retained" in line]
    assert len(got) == n and (not n or ("0.045 mm" in got[0] and "0.143" in got[0] and not rep["castable"])), (by, rep["failing"])
print("lean limit in the sign-off: OK")
