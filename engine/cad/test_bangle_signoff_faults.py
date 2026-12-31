"""uv run python -P engine/cad/test_bangle_signoff_faults.py: the default hinged bangle of test_bangle_signoff with
a jam and a thin knuckle planted: the sign-off refuses both."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joints as J  # noqa: E402
from bench import versions  # noqa: E402
from cad.test_bangle_signoff import BUILT, pin_axis, refit  # noqa: E402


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
