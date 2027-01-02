"""Self-check for engine/cad/under_bezel.py: a bezel with a gallery under it (MatrixGold's Under Bezel).

- the bezel over its gallery holds the stone and casts, on the exported STL of a plain ring (setting_proof), 2 to 10 mm
- the window between them is open: half way up it only the posts are there
- the culet stays inside the setting
- a window the caster cannot clean, a size out of range are refused with what to change
Run: cd engine && PYTHONPATH=. python -P cad/test_under_bezel.py"""
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cad import heads as H, setting_proof as SP, under_bezel as UB
from cad.types import PlanGap

warnings.filterwarnings("ignore")

CASES = [("round", 2.0, 2.0), ("round", 6.5, 6.5), ("round", 10.0, 10.0), ("oval", 8.0, 6.0), ("pear", 7.0, 5.0),
         ("marquise", 8.0, 4.0), ("cushion", 6.0, 6.0), ("emerald", 7.0, 5.0), ("princess", 4.0, 4.0)]


def test_holds_and_casts_on_the_exported_ring():
    for shape, L, W in CASES:
        problems = SP.problems(UB.build(shape, L, W))
        assert not problems, (shape, L, W, problems[:4])


def test_the_window_is_open_and_the_culet_inside():
    for shape, L, W in CASES:
        part = UB.build(shape, L, W, gap=0.8)
        top, low = part.meta["window"]
        cut = part.shape.slice((top + low) / 2).decompose()
        assert len(cut) == part.meta["posts"] >= 4, (shape, W, len(cut), part.meta["posts"])
        assert top - low >= 0.8 - 1e-6, part.meta["window"]
        culet = H.girdle_z(shape, W) - H.proportions(shape, W)["pavilion"]
        assert part.shape.bounding_box()[2] <= culet - 0.29, (shape, W, part.shape.bounding_box()[2], culet)


def refused(what, *args, **kw):
    try:
        UB.build(*args, **kw)
    except PlanGap as e:
        assert what in str(e), (what, str(e))
        return
    raise AssertionError(f"not refused: {args} ({what})")


def test_refusals_say_what_to_change():
    refused("at least 0.4", "round", 5, 5, gap=0.2)
    refused("2 to 10", "round", 1.5, 1.5)
    refused("2 to 10", "round", 14, 14)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
