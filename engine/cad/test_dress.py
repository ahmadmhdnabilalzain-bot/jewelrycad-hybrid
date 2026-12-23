"""cd engine/cad && PYTHONPATH=.. uv run python -P test_dress.py: each dress piece signs off, can be worn and names
what is bought."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import seats  # noqa: E402
from bench import checklist  # noqa: E402
from cad import dress  # noqa: E402

FAR = np.array([1000.0, 0, 0])


def signed(piece, kind: str, size: float) -> None:
    order = checklist.Order(kind, design=kind, bodies=piece.solid.decompose().__len__(), length_mm=size)
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(seats.manifold_to_trimesh(piece.solid), [], order, out, photo_stones=[],
                                 assembly=piece.assembly)
    assert rep["castable"], rep["failing"]


def narrow(body, z_below: float) -> float:
    """The smaller width of what lies under z_below: what has to go through a buttonhole."""
    x0, y0, _, x1, y1, _ = body.trim_by_plane((0, 0, -1), -z_below).bounding_box()
    return min(x1 - x0, y1 - y0)


def test_fixed_back_cufflinks():
    pair = dress.cufflinks(16.0, "fixed")
    one = pair.solid.decompose()
    assert len(one) == 2 and pair.bought == []
    assert all(narrow(c, -dress.FACE_T - 1) <= dress.BUTTONHOLE_PASS_MM for c in one), "the back cannot pass"
    assert abs(-one[0].bounding_box()[2] - dress.FACE_T - dress.STEM_MM) <= dress.BACK_T, "no room for two cuffs"
    signed(pair, "cufflinks", 16.0)


def test_toggle_cufflinks():
    pair = dress.cufflinks(16.0, "toggle")
    assert [b["item"] for b in pair.bought] == ["swivel (toggle) back, riveted"] and pair.bought[0]["qty"] == 2
    assert all((pin ^ pair.solid).volume() < 1e-6 for pin in pair.rivets), "the rivet does not go through the ears"
    signed(pair, "cufflinks", 16.0)


def test_chain_link_cufflinks():
    pair = dress.cufflinks(16.0, "chain")
    assert len(pair.solid.decompose()) == 6 and pair.bought == []   # per cufflink two faces and the ring cast through both
    assert len(pair.assembly.links) == 4
    signed(pair, "cufflinks", 16.0)


def test_a_tie_bar():
    bar = dress.tie_bar(50.0)
    assert len(bar.solid.decompose()) == 1
    assert [b["item"] for b in bar.bought] == ["sprung tie clip back"]
    x0, _, _, x1, _, _ = bar.solid.bounding_box()
    assert abs(x1 - x0 - 50.0) < 0.05
    signed(bar, "tie_bar", 50.0)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
