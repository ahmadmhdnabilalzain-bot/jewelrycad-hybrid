"""Self-check for engine/cad/eternity.py: a full shared-prong eternity in one call.

- the stones go all the way round the finger, evenly, the closing gap like every other
- on the exported STL every stone is held and the ring casts (setting_proof), stones 1.5 to 3.5 mm, inside 14 to 22 mm
- a size outside the range is refused with what to change
Run: cd engine && PYTHONPATH=. python -P cad/test_eternity.py"""
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from cad import eternity as E, setting_proof as SP
from cad.types import PlanGap

warnings.filterwarnings("ignore")

CASES = [(1.5, 17.3), (2.0, 17.3), (2.5, 14.0), (3.0, 22.0), (3.5, 17.3)]


def test_stones_go_all_round_and_hold_on_the_exported_ring():
    for d, id_mm in CASES:
        ring = E.build(d, id_mm)
        stones = ring.stones()
        pos = np.array([s.position for s in stones])
        pos = pos[np.argsort(np.arctan2(pos[:, 0], pos[:, 2]))]
        steps = np.linalg.norm(pos - np.roll(pos, -1, axis=0), axis=1)
        assert np.ptp(steps) < 1e-6 and d + 0.1 <= steps[0] <= d + 0.6, (d, id_mm, len(stones), steps.min(), steps.max())
        problems = SP.problems(ring)
        assert not problems, (d, id_mm, len(stones), problems[:4])


def refused(what, *args, **kw):
    try:
        E.build(*args, **kw)
    except PlanGap as e:
        assert what in str(e), (what, str(e))
        return
    raise AssertionError(f"not refused: {args} ({what})")


def test_refusals_say_what_to_change():
    refused("1.5 to 3.5", 1.0, 17.3)
    refused("1.5 to 3.5", 4.5, 17.3)
    refused("14 to 22", 2.0, 30.0)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
