"""uv run python -P engine/cad/test_bangle_signoff.py: the engine's default hinged bangle (two cast halves, the
bought pin, the sprung clasp), signed off as a finished piece. Planted faults: test_bangle_signoff_faults.py.

No light version yet, and the report says why: the scoop leaves a 0.08 mm V cut and a 0.20 mm wire in bangle_top, and
the split check finds the lightened top half 0.12 mm off its lightened casting (bench.split.lighter_castings)."""
from __future__ import annotations

import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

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
    # the halves are cast apart and pinned at the bench: a job declares them, or bench.split reads one file of both
    cast = tuple((n, seats.manifold_to_trimesh(m)) for n, m in worn.parts)
    return Finished(metal, [], order, camera=None, findings=pins, assembly=worn, photo_stones=[], castings=cast)


def refit(part: str, change) -> Finished:
    return finished(replace(BUILT, parts=[(n, change(m) if n == part else m) for n, m in BUILT.parts]))


def pin_axis() -> tuple[float, float]:
    box = BUILT.solid("hinge_pin").bounding_box()
    return (box[0] + box[3]) / 2, (box[2] + box[5]) / 2


def test_the_default_hinged_bangle_passes_the_sign_off_and_says_why_there_is_no_lighter_one():
    rep = versions.two_versions(finished(), tempfile.mkdtemp())
    assert rep["standard"]["castable"], rep["standard"]["failing"]
    # the light version: signed like the standard one, or refused with the reason said
    assert rep["lightweight"]["castable"] if rep["lightweight"] else rep["lightweight_reason"], rep
    print("light:", "signed" if rep["lightweight"] else rep["lightweight_reason"])


def test_halves_not_declared_as_two_castings_are_refused():
    rep = versions.standard(replace(finished(), castings=()), tempfile.mkdtemp())
    assert not rep["castable"] and any(f.startswith("split:") for f in rep["failing"]), rep["failing"]


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
