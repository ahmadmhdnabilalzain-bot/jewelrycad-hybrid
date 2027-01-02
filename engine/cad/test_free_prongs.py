"""Self-check for engine/cad/free_prongs.py: prongs placed where the photo has them on a stone's outline.

- places no automatic head has (an off-centre pear, a turned 3-prong round, a kite-wise oval) hold the stone on a ring,
  measured on the exported STL (setting_proof: quality.stone_checks and castability), 1.2 to 10 mm
- places that leave the stone open, crowd each other or are too few are refused, with what to change
Run: cd engine && PYTHONPATH=. python -P cad/test_free_prongs.py"""
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cad import free_prongs as FP, setting_proof as SP
from cad.types import PlanGap

warnings.filterwarnings("ignore")

CASES = [("round", 1.2, 1.2, [90, 210, 330]),
         ("round", 6.5, 6.5, [10, 100, 190, 280]),
         ("oval", 8.0, 6.0, [(0, "round"), 110, 180, 250]),
         ("pear", 6.0, 4.0, [(0, "v"), 120, 240]),
         ("cushion", 10.0, 10.0, [60, 150, 240, 330]),
         ("emerald", 4.2, 3.0, [35, 145, 215, 325])]


def test_free_places_hold_on_the_exported_ring():
    for shape, L, W, places in CASES:
        head = FP.head(shape, L, W, places, karat=18)
        assert head.meta["claws"] == len(places)
        problems = SP.problems(head)
        assert not problems, (shape, L, W, places, problems[:4])


def test_a_prong_stands_where_it_was_put():
    claw = FP.layout("oval", 8.0, 6.0, [0, 120, 240], karat=18)[1]
    import math
    assert abs(math.degrees(math.atan2(claw.xy[1], claw.xy[0])) - 120) < 0.5, claw.xy


def refused(what, *args, **kw):
    try:
        FP.head(*args, **kw, karat=18)
    except PlanGap as e:
        assert what in str(e), (what, str(e))
        return
    raise AssertionError(f"not refused: {args} ({what})")


def test_refusals_say_what_to_change():
    refused("at least 3", "round", 5, 5, [0, 180])
    refused("add a prong near 270", "round", 5, 5, [0, 90, 180])
    refused("move", "round", 5, 5, [0, 5, 120, 240])
    refused("1.2 to 10", "round", 14, 14, [0, 120, 240])
    refused("bezel", "cabochon", 5, 5, [0, 120, 240])
    refused("round, v or tab", "round", 5, 5, [(0, "hook"), 120, 240])


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
