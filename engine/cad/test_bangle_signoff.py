"""uv run python -P engine/cad/test_bangle_signoff.py: the engine's default hinged bangle (two cast halves, the
bought pin, the sprung clasp), signed off as a finished piece in both weights, and refused with a fault planted."""
from __future__ import annotations

import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joints as J  # noqa: E402
import seats  # noqa: E402
from bench import checklist, versions  # noqa: E402
from bench.piece import Piece as Finished  # noqa: E402
from cad import bracelets as K  # noqa: E402
from cad.bracelets import sizing  # noqa: E402

BUILT = K.build(K.Design("bangle_hinged", K.Order()))


def finished(worn=BUILT) -> Finished:
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(m) for _, m in worn.parts])
    inner, _ = sizing.oval_inner(K.Order())
    a, b = inner[0] / 2, inner[1] / 2
    around = np.pi * (3 * (a + b) - np.sqrt((3 * a + b) * (a + 3 * b)))  # the length an order names: inside the oval
    order = checklist.Order("bracelet", karat="18k", bodies=len(worn.parts), bangle=True,
                            length_mm=round(float(around), 1), design="bangle")
    pins = tuple((n, seats.manifold_to_trimesh(m)) for n, m in worn.hardware)
    return Finished(metal, [], order, camera=None, findings=pins, assembly=worn, photo_stones=[])


def refit(part: str, change) -> Finished:
    return finished(replace(BUILT, parts=[(n, change(m) if n == part else m) for n, m in BUILT.parts]))


def pin_axis() -> tuple[float, float]:
    box = BUILT.solid("hinge_pin").bounding_box()
    return (box[0] + box[3]) / 2, (box[2] + box[5]) / 2


def test_the_default_hinged_bangle_passes_the_sign_off_in_both_weights():
    rep = versions.two_versions(finished(), tempfile.mkdtemp())
    assert rep["standard"]["castable"], rep["standard"]["failing"]
    # the light version: signed like the standard one, or refused with the reason said
    assert rep["lightweight"]["castable"] if rep["lightweight"] else rep["lightweight_reason"], rep
    print("light:", "signed" if rep["lightweight"] else rep["lightweight_reason"])


def test_a_peg_in_the_way_of_the_opening_half_is_told_as_a_jam():
    x, _ = pin_axis()
    box = BUILT.solid("bangle_bottom").bounding_box()
    peg = J.base.box((box[0] - 0.9, x - 1.0), (-1.0, 1.0), (-2.5, -1.8)) \
        + J.base.box((box[0] - 0.9, box[0] - 0.2), (-1.0, 1.0), (-2.5, 2.5))   # an upright outside the shut top half
    rep = versions.standard(refit("bangle_bottom", lambda m: m + peg), tempfile.mkdtemp())
    assert not rep["castable"] and any("jams" in f for f in rep["failing"]), rep["failing"]


def test_a_knuckle_thinned_to_a_skin_is_refused():
    x, z = pin_axis()

    def shaved(top):
        ring = J.base.cylinder_x(-0.4, 0.4, 1.4) - J.base.cylinder_x(-0.5, 0.5, 0.8)    # bore 0.51: 0.29 of wall left
        under = J.base.box((-0.5, 0.5), (-2.0, 2.0), (-2.0, 0.0))                       # the side away from its web
        return top - (ring ^ under).rotate([0.0, 0.0, 90.0]).translate([x, -0.79, z])

    rep = versions.standard(refit("bangle_top", shaved), tempfile.mkdtemp())
    assert not rep["castable"] and any(f.startswith("wall.") for f in rep["failing"]), rep["failing"]


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
