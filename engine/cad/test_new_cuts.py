"""Self-check for the cuts hexagon, kite, trapezoid and half-moon (cad.heads claw_head and bezel_head).

- each stone is drawn to its own outline (its corners, a half-moon's flat side) in the stone file
- in claws and in a bezel it is held and casts, on the exported STL of a plain ring (setting_proof), at the proven sizes
- a size outside the range, or a length under the width, is refused with what to change
Run: cd engine && PYTHONPATH=. python -P cad/test_new_cuts.py"""
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from scipy.spatial import ConvexHull

import export
import seats
from cad import heads as H, setting_proof as SP
from cad.types import PlanGap

H.FOLDED_V = True  # the corner claws are held to the ring here; off in the engine until the lead has seen them

warnings.filterwarnings("ignore")

# (cut, L, W): small, middle and large sizes on a ring (cad/test_heads covers 1.2 to 10 wide). A stone about 5 wide and 10 long is left out: its
# light hole shaves this ring's 2.4 band to slivers, an emerald's and an oval's the same as a half-moon's
CASES = [("hexagon", 3.0, 2.5), ("hexagon", 7.0, 6.0), ("hexagon", 10.0, 9.0),
         ("kite", 4.0, 2.5), ("kite", 7.0, 5.0), ("kite", 10.0, 7.0),
         ("trapezoid", 3.0, 2.5), ("trapezoid", 6.0, 4.0), ("trapezoid", 10.0, 7.0),
         ("halfmoon", 5.0, 2.5), ("halfmoon", 7.0, 3.5), ("halfmoon", 10.0, 6.0)]
# the area of each outline / (L x W): what tells them from an oval (0.785)
AREA = {"hexagon": 0.75, "kite": 0.5, "trapezoid": 0.8, "halfmoon": 0.785}


def test_stone_is_drawn_to_its_outline():
    for shape, area in AREA.items():
        o = export._outline(shape, 6.0, 4.0)
        assert np.allclose(np.ptp(o, axis=0), (6.0, 4.0), atol=0.02), (shape, np.ptp(o, axis=0))
        assert abs(ConvexHull(o).volume / 24.0 - area) < 0.01, (shape, ConvexHull(o).volume / 24.0)
    moon = export._outline("halfmoon", 6.0, 3.0)
    assert (np.abs(moon[:, 1] + 1.5) < 1e-6).sum() >= 10, "a half-moon has one flat side"


def test_the_render_draws_the_stone_the_seat_is_cut_for():
    """A job with one of these stones must be able to draw it: closed, the seat's size, and inside the seat's cone."""
    import render_gems as G
    for shape in AREA:
        m = G.cut_mesh(shape, 6.0, 4.0)
        assert m.is_watertight and m.is_winding_consistent and m.volume > 0, shape
        assert np.allclose(np.ptp(m.vertices, axis=0)[:2], (6.0, 4.0), atol=0.02), (shape, np.ptp(m.vertices, axis=0))
        _, _, girdle, pav = (4.0 * k for k in G.proportions(shape))
        assert G.cone_excess(np.asarray(m.vertices), G.outline(shape, 6.0, 4.0), girdle, pav) <= 1e-6, shape


def test_a_head_seat_of_these_cuts_crosses_as_data():
    """The record the builder's sandbox writes for such a seat is read back, not refused; a made-up cut still is."""
    for shape in AREA:
        cut = H.seat_cutter(shape, 6.0, 4.0, 4.0)
        (spec, pose), = seats.read_seats(cut)
        rows = [[*spec[:4], list(spec[4]), pose.tolist()]]
        assert seats.seats_from_data(rows)[0][0] == spec, shape
    try:
        seats.seats_from_data([["head", "starfish", 6.0, 4.0, [], np.eye(3, 4).tolist()]])
    except ValueError:
        return
    raise AssertionError("an unknown cut was read")


def test_claws_and_bezel_hold_on_the_exported_ring():
    for shape, L, W in CASES:
        for head in (H.claw_head, H.bezel_head):
            band = {"band_w": SP.BAND_W} if head is H.claw_head else {}  # told the band it stands on, as plan.py does
            problems = SP.problems(head(shape, L, W, karat=18, **band))
            assert not problems, (shape, L, W, head.__name__, problems[:4])


def refused(what, shape, L, W):
    for head in (H.claw_head, H.bezel_head):
        try:
            head(shape, L, W, karat=18)
        except PlanGap as e:
            assert what in str(e), (what, str(e))
            continue
        raise AssertionError(f"not refused: {head.__name__} {shape} {L} x {W}")


def test_refusals_say_what_to_change():
    refused("1.2 to 10", "kite", 1.5, 1.0)
    refused("1.2 to 10", "hexagon", 14.0, 12.0)
    refused("length", "trapezoid", 3.0, 5.0)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
