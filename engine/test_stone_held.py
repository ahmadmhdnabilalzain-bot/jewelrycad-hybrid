"""Is there gold over a set stone's edge to push down on it? bench.held reads it round each stone every 4 degrees on
the metal as written. Planted: a flat-backed ruby whose lip is level with its upright side (stones.seated passes it),
beside the same ruby with a lip over it. Run: python -P test_stone_held.py"""
import warnings

import manifold3d as m3d

import export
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
print("test_stone_held: OK")
