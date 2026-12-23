"""Self-check for engine/cad/fancy_pave.py: square-cut stones paved in a grid on a band, a shared claw at every corner.

- rows x columns of stones stand on the band, none touching its neighbour
- on the exported STL every stone is held and the ring casts (setting_proof), princess, radiant, asscher and emerald
- a cut, a size, a row count or an arc outside the range is refused with what to change
Run: cd engine && PYTHONPATH=. python -P cad/test_fancy_pave.py"""
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from cad import fancy_pave as FP, setting_proof as SP
from cad.types import PlanGap

warnings.filterwarnings("ignore")

CASES = [("princess", 1.3, 1.3, 2, 100.0), ("princess", 2.0, 2.0, 3, 160.0), ("princess", 3.0, 3.0, 2, 200.0),
         ("asscher", 2.0, 2.0, 2, 120.0), ("radiant", 2.4, 2.0, 1, 120.0), ("emerald", 3.0, 2.2, 2, 120.0)]


def test_grid_holds_and_casts_on_the_exported_ring():
    for shape, L, W, rows, arc in CASES:
        ring = FP.build(shape, L, W, 17.3, rows=rows, arc_deg=arc)
        pos = np.array([s.position for s in ring.stones()])
        assert len(pos) == rows * ring.meta["columns"] and ring.meta["columns"] >= 3, (shape, len(pos), ring.meta)
        near = min(np.linalg.norm(p - q) for i, p in enumerate(pos) for q in pos[i + 1:])
        assert near >= min(L, W) + 0.1, (shape, L, W, near)
        problems = SP.problems(ring)
        assert not problems, (shape, L, W, rows, arc, problems[:4])


def refused(what, *args, **kw):
    try:
        FP.build(*args, **kw)
    except PlanGap as e:
        assert what in str(e), (what, str(e))
        return
    raise AssertionError(f"not refused: {args} {kw} ({what})")


def test_refusals_say_what_to_change():
    refused("princess, radiant", "pear", 3.0, 2.0, 17.3)
    refused("1.3 to 3", "princess", 1.0, 1.0, 17.3)
    refused("1.3 to 3", "princess", 4.0, 4.0, 17.3)
    refused("1 to 4 rows", "princess", 2.0, 2.0, 17.3, rows=6)
    refused("30 to 200", "princess", 2.0, 2.0, 17.3, arc_deg=360.0)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
