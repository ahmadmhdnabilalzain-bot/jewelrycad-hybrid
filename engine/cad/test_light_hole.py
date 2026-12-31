"""Self-check: a claw head's light hole never shaves the band it stands on (cad.heads.claw_head(band_w=)).

On the exported STL of a ring, every run of metal across the band, under the head, is at least the shank's wall floor:
10 x 5 emerald and oval on a 2.4 band (they left 0.09 mm), then every clawed cut on bands of 1.8, 2.4 and 3.0.
Run: cd engine && PYTHONPATH=. python -P cad/test_light_hole.py"""
import math
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

import seats
from cad import heads as H, setting_proof as SP

H.FOLDED_V = True  # the switched-off V claws too, so their hole is right before they are passed (as test_v_claw)

warnings.filterwarnings("ignore")


def thinnest(part, band_w: float) -> float:
    """The shortest run of metal along the finger inside the band's section, over the arc under the head."""
    mesh, _ = SP.proof_mesh(part, band_w)
    metal = seats.trimesh_to_manifold(mesh)
    least = band_w
    for deg in range(-40, 41, 2):
        # this radial plane turned to x = 0, then x laid on z, so that the slice is (radius, finger axis)
        cut = metal.rotate((0, -deg, 0)).rotate((0, -90, 0)).slice(0.0).to_polygons()
        for r in np.arange(SP.R_IN + 0.15, SP.R_IN + SP.BAND_T - 0.45, 0.1):
            ys = []
            for loop in cut:
                for p, q in zip(loop, np.roll(loop, -1, axis=0)):
                    zp, zq = p[0], q[0]  # after the turns: first coordinate is -z (the radius), second the finger axis
                    if (-zp > r) != (-zq > r):  # half open: a corner on the line is crossed once
                        ys.append(p[1] + (q[1] - p[1]) * (r - -zp) / (-zq - -zp))
            half = band_w / 2  # only the band: the head's own claws and rails stand past its sides
            runs = [min(b, half) - max(a, -half) for a, b in zip(sorted(ys)[::2], sorted(ys)[1::2])
                    if min(b, half) - max(a, -half) > 1e-6]
            assert runs, f"the band is cut away at {deg} deg, radius {r:.2f}"
            least = min(least, *runs)
    return least


def floor_of(band_w):
    return min(H.BAND_WALL_MM, (band_w - 0.05) / 2)


def test_the_two_that_failed():
    for shape in ("emerald", "oval"):
        part = H.claw_head(shape, 10.0, 5.0, band_w=2.4, karat=18)
        assert thinnest(part, 2.4) >= H.BAND_WALL_MM - 0.02, (shape, thinnest(part, 2.4))
        assert not SP.problems(part), (shape, SP.problems(part)[:3])


def test_every_clawed_cut_on_narrow_and_wide_bands():
    bad = []
    for shape in H.CLAW_COUNTS:
        sizes = [(5.0, 5.0)] if shape in ("round", "asscher", "princess", "heart", "trillion") else [(7.0, 5.0)]
        for L, W in sizes:
            for band_w in (1.8, 2.4, 3.0):
                got = thinnest(H.claw_head(shape, L, W, band_w=band_w, karat=18), band_w)
                if got < floor_of(band_w) - 0.02:
                    bad.append((shape, L, W, band_w, round(got, 3)))
    assert not bad, bad


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
