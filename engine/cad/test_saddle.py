"""Self-check for claw_head(saddle_r=): the foot of a head follows the band it stands on, and the lower rail of a
cornered fancy cut is lighter than the upper one.

- on a ring, under each end of the head, the foot reaches into the band as it does in the middle (both sides alike)
- the stone is held and the ring casts, on the exported STL
Run: cd engine && PYTHONPATH=. python -P cad/test_saddle.py"""
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manifold3d as m3d
import numpy as np

from cad import heads as H, setting_proof as SP

H.FOLDED_V = True  # these heads stand on folded claws; off in the engine until the lead has seen them

warnings.filterwarnings("ignore")

BAND_R = SP.R_IN + SP.BAND_T
CASES = [("kite", 10.0, 7.0), ("hexagon", 8.0, 6.0), ("trapezoid", 9.0, 6.0), ("halfmoon", 10.0, 6.0)]


def gaps(head) -> list[float]:
    """Head-on-band frame: how far the head's lowest metal stands over the band's surface, in strips along x."""
    v = np.asarray(head.shape.to_mesh().vert_properties)[:, :3]
    z = v[:, 2] - head.meta["basket_z"] + BAND_R - SP.SINK  # the frame proof_mesh sets a saddled head in
    over = np.hypot(v[:, 0], z) - BAND_R
    x = v[:, 0]
    feet = np.array(head.meta["feet"])[:, 0]  # the span it stands on: a claw's tip overhangs it
    edges = np.linspace(feet.min(), feet.max(), 17)
    return [float(over[(x >= a) & (x <= b)].min()) for a, b in zip(edges, edges[1:])]


def test_the_foot_follows_the_band():
    for shape, L, W in CASES:
        head = H.claw_head(shape, L, W, saddle_r=BAND_R, band_w=SP.BAND_W, karat=18)  # told the band it stands on, as plan.py does
        g = gaps(head)
        assert max(g) < -0.1, (shape, np.round(g, 2))  # every strip reaches into the band: no light under an end
        assert abs(g[0] - g[-1]) < 0.15, (shape, "the two sides differ", np.round(g, 2))
        problems = SP.problems(head)
        assert not problems, (shape, problems[:4])
    flat = gaps(H.claw_head("kite", 10.0, 7.0, karat=18))
    assert max(flat) > 0.2, ("the straight foot should show the gap this fixes", np.round(flat, 2))


def test_lower_rail_is_lighter():
    head = H.claw_head("hexagon", 8.0, 6.0, karat=18)
    wire = H.rail_d(6.0)

    def section(z):
        return head.shape.slice(z).area()
    foot = section(head.meta["basket_z"] + wire * H.LOWER_RAIL / 2)
    upper = section(H.girdle_z("hexagon", 6.0) - H.HEAD_RULES["rail_gap"] - wire / 2)
    assert H.LOWER_RAIL < 1.0 and foot < 0.95 * upper, (foot, upper)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
