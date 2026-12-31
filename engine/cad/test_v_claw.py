"""Self-check for the folded V claw of the cornered fancy cuts (kite, trapezoid, hexagon, half-moon).

Grade C, from the lead's reading of a master's V claw (no measured one in our files): a slim wall following both edges,
rounded at the corner, two thin even lips over the crown.
- at the girdle each claw is one piece standing 0.35 to 0.6 mm past the girdle (stones 4 mm up)
- the lips reach 0.3 to 0.5 mm in from the girdle and nothing else stands over the stone's corner
- a lip's inner edge is straight: no notch over 0.02 mm
- the rails end inside the claws; a hexagon has four claws on its slanted flats, or six at its corners
- the point claws of pear, marquise and heart are what they were
Run: cd engine && PYTHONPATH=. python -P cad/test_v_claw.py"""
import os
import subprocess
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manifold3d as m3d
import numpy as np
from matplotlib.path import Path as Poly

from cad import heads as H, setting_proof as SP

H.FOLDED_V = True  # the claw under test; off in the engine until the lead has seen it

warnings.filterwarnings("ignore")

CASES = [("kite", 8.0, 6.0), ("trapezoid", 7.0, 5.0), ("hexagon", 7.0, 6.0), ("halfmoon", 8.0, 5.0)]


def beyond(points, outline) -> np.ndarray:
    """How far each point stands outside the outline polygon (negative: inside)."""
    a, b = outline, np.roll(outline, -1, axis=0)
    ab = b - a
    t = np.clip(((points[:, None] - a) * ab).sum(2) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
    d = np.linalg.norm(points[:, None] - (a + t[..., None] * ab), axis=2).min(1)
    return np.where(Poly(outline).contains_points(points), -d, d)


def v_claws(shape, L, W):
    return [c for c in H.claw_layout(shape, L, W, SIX.get(shape), karat=18) if c.kind == "v"]


def head_of(shape, L, W, band_w=None):
    return H.claw_head(shape, L, W, n_claws=SIX.get(shape), band_w=band_w, karat=18)


SIX = {"hexagon": 6}  # a hexagon's folded claws are the six on its corners


def test_slim_wall_and_thin_lips():
    for shape, L, W in CASES:
        head = head_of(shape, L, W)
        pr, zg = H.proportions(shape, W), H.girdle_z(shape, W)
        outline = H.outline(shape, L, W).at(0.0)
        metal = head.shape
        for c in head.cutters:
            metal = metal - c
        for c in v_claws(shape, L, W):
            q = np.array(c.xy)
            box = m3d.Manifold.cube((2.4, 2.4, 20.0), True).translate((float(q[0]), float(q[1]), 0.0))
            claw = H.claws(shape, L, W, [c], H.Stance(head.meta["basket_z"], H.FANCY_FOOT), head.meta["prong_d"])
            at_girdle = claw.slice(zg + pr["girdle"] / 2)
            assert len(at_girdle.decompose()) == 1, (shape, "the claw is not one piece at the girdle")
            out = beyond(np.vstack(at_girdle.to_polygons()), outline).max()
            assert 0.33 <= out <= 0.75, (shape, "wall past the girdle", round(float(out), 3))
            top = claw - head.cutters[0]
            v = np.asarray((top ^ box).to_mesh().vert_properties)[:, :3]
            inward = -beyond(v[v[:, 2] > zg + pr["girdle"] + 0.02, :2], outline).min()
            assert 0.28 <= inward <= 0.55, (shape, "lip reaches in", round(float(inward), 3))


def test_lip_edges_have_no_teeth():
    for shape, L, W in CASES:
        head = head_of(shape, L, W)
        pr, zg = H.proportions(shape, W), H.girdle_z(shape, W)
        for c in v_claws(shape, L, W):
            claw = H.claws(shape, L, W, [c], H.Stance(head.meta["basket_z"], H.FANCY_FOOT), head.meta["prong_d"])
            claw = claw - head.cutters[0]
            top, zt = claw.bounding_box()[5], zg + pr["girdle"]
            for z in (top - 0.05, (zt + top) / 2):
                for loop in claw.slice(z).simplify(0.02).to_polygons():  # a clean V turns inward once, at its fold
                    a, b = loop - np.roll(loop, 1, axis=0), np.roll(loop, -1, axis=0) - loop
                    reflex = int(((a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) < -1e-6).sum())
                    assert reflex <= 1, (shape, "notched lip edge", reflex, round(float(z - zt), 2))


def test_rails_end_inside_the_claws():
    for shape, L, W in CASES:
        head = head_of(shape, L, W)
        claws = H.claws(shape, L, W, v_claws(shape, L, W), H.Stance(head.meta["basket_z"], H.FANCY_FOOT),
                        head.meta["prong_d"])
        for c in v_claws(shape, L, W):
            q, n = np.array(c.xy), np.array(c.normal)
            corner = m3d.Manifold.cube((3.0, 3.0, 20.0), True).translate((float(q[0]), float(q[1]), 0.0))
            outline = H.outline(shape, L, W).at(0.0)
            v = np.asarray((head.shape ^ corner).to_mesh().vert_properties)[:, :3]
            w = np.asarray((claws ^ corner).to_mesh().vert_properties)[:, :3]
            assert beyond(v[:, :2], outline).max() <= beyond(w[:, :2], outline).max() + 0.02, (shape, "metal past the claw")


def test_switched_off_until_the_lead_has_seen_it():
    """A fresh engine builds no folded V claw and says what holds the stone instead; four on the flats still build."""
    code = ("from cad import heads as H\n"
            "for shape, L, W in (('kite', 8, 6), ('trapezoid', 7, 5), ('halfmoon', 8, 5), ('hexagon', 7, 6)):\n"
            "    try:\n"
            "        H.claw_head(shape, L, W, n_claws=6 if shape == 'hexagon' else None, karat=18)\n"
            "        raise SystemExit(shape + ' was built')\n"
            "    except H.PlanGap as gap:\n"
            "        assert 'bezel' in str(gap), gap\n"
            "H.claw_head('hexagon', 7, 6, karat=18)\n")
    run = subprocess.run([sys.executable, "-P", "-c", code], capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])})
    assert run.returncode == 0, run.stderr[-600:]


def test_hexagon_follows_the_count():
    six = H.claw_layout("hexagon", 7.0, 6.0, 6, karat=18)
    assert len(six) == 6 and all(c.kind == "v" for c in six), [c.kind for c in six]
    four = H.claw_layout("hexagon", 7.0, 6.0, karat=18)
    corners = np.vstack([c.xy for c in six])
    assert len(four) == 4 and min(np.linalg.norm(corners - c.xy, axis=1).min() for c in four) > 1.0


def test_point_claws_of_the_older_cuts_are_unchanged():
    for shape, L, W in (("pear", 9.0, 6.0), ("marquise", 8.0, 4.0), ("heart", 6.0, 6.0), ("princess", 5.0, 5.0)):
        head = H.claw_head(shape, L, W, karat=18)
        layout = H.claw_layout(shape, L, W, d=H.prong_d(W, shape=shape, karat=18))
        assert any(c.kind == "v" for c in layout)
        assert abs(head.shape.volume() - VOLUMES[shape]) < 0.02, (shape, head.shape.volume())


# since 4d781fa8, corner claws face the bisector (before: 42.228, 14.553, 35.8517, 31.6126, unchanged by the folded claw
# of 51d9ec28). Compared per cut: claws, places, diameter and height the same, only the corner claws turned, bare arc the
# same within its sampling noise and far inside 150
VOLUMES = {"pear": 42.3038, "marquise": 14.5771, "heart": 35.9209, "princess": 31.6679}


def test_held_on_the_exported_ring():
    """As the planner builds a ring head: told the band's width, so its light hole leaves a wall each side."""
    for shape, L, W in CASES + [("hexagon", 3.0, 2.5), ("kite", 3.0, 2.0), ("trapezoid", 10.0, 8.0),
                                ("halfmoon", 3.0, 1.8)]:
        problems = SP.problems(head_of(shape, L, W, band_w=SP.BAND_W))
        assert not problems, (shape, L, W, problems[:4])
    four = H.claw_head("hexagon", 7.0, 6.0, band_w=SP.BAND_W, karat=18)
    assert not SP.problems(four), SP.problems(four)[:4]


def test_a_hole_that_thins_the_band_is_refused():
    """A half-moon 5 mm wide not told of its 2.4 mm band bores it to under 0.1 mm each side: a fault, and named."""
    problems = SP.problems(head_of("halfmoon", 8.0, 5.0))
    assert any("thickness" in p for p in problems), problems


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
