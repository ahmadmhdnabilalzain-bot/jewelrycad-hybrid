"""cad.pendant_build: the centre stone's real length and width, and pavé clear of the centre head.

Run: uv run python -P engine/cad/test_pendant_build.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import export as E  # noqa: E402
import seats  # noqa: E402
from cad import pendant_build as PB  # noqa: E402
from cad import plan as CP  # noqa: E402


def _build(*elements):
    return PB.build({"elements": [{"template": t, "params": p, "name": n} for t, p, n in elements]}, None, 18)


def _disc(count: int, size: float = 18.0):
    """A round disc plate with a centre stone's head and a pave field; the field listed first."""
    return _build(("pendant.plate", {"outline": "circle", "length": size, "width": size, "thickness": 1.6}, "body"),
                  ("pendant.pave", {"count": count, "size_mm": 1.3}, "pave"),
                  ("pendant.setting", {"shape": "round", "size_mm": 5.0, "setting": "prong"}, "setting"))


def _gem(stone) -> m3d.Manifold:
    return seats.trimesh_to_manifold(E.gem_mesh(stone.to_export()))


def test_pave_stays_clear_of_the_centre_head():
    asm = _disc(20)
    parts = {p.name: p for p in asm.parts}
    pave = parts["pave"]
    assert len(pave.stones) == 20
    head = parts["setting"]
    solids = [CP.robust_manifold(head.shape)] + [_gem(s) for s in head.stones]
    covered = m3d.CrossSection.batch_boolean([s.project() for s in solids], m3d.OpType.Add).hull()
    for s in pave.stones:
        dot = m3d.CrossSection.circle(s.size_mm[0] / 2, 48).translate(list(s.position[:2]))
        assert (dot ^ covered).area() < 1e-6, f"pave stone under the head at {np.round(s.position, 2)}"
    metal = CP.robust_manifold(head.shape)
    for c in pave.cutters:
        cut = (metal ^ CP.robust_manifold(c)).volume()
        assert cut < 1e-3, f"a pave seat cuts {cut:.3f} mm3 out of the head"


def test_pave_that_cannot_clear_the_head_is_a_gap():
    try:
        _disc(20, size=10.0)
    except CP.PlanGap as e:
        assert "pave" in str(e) and "of 20" in str(e), e
    else:
        raise AssertionError("20 stones beside a 5 mm head on a 10 mm disc were accepted")


def test_one_size_is_the_stone_width():
    [head] = PB._head_parts({"setting": "claw", "shape": "oval", "size_mm": 6.0}, 18, "body")
    np.testing.assert_allclose(head.stones[0].size_mm, (8.4, 6.0))
    [head] = PB._head_parts({"setting": "claw", "shape": "oval", "size_mm": [6.0, 9.0]}, 18, "body")
    np.testing.assert_allclose(head.stones[0].size_mm, (9.0, 6.0))


def test_halo_follows_an_elongated_centre():
    centre, halo = PB._head_parts({"setting": "halo", "shape": "oval", "size_mm": 5.0}, 18, "body")
    np.testing.assert_allclose(halo.meta["size"], centre.stones[0].size_mm)
    xy = np.array([s.position[:2] for s in halo.stones])
    assert np.ptp(xy[:, 1]) > np.ptp(xy[:, 0]) + 1.0, np.ptp(xy, axis=0)  # the length hangs along +Y


def test_cluster_follows_an_elongated_centre():
    [head] = PB._head_parts({"setting": "cluster", "shape": "marquise", "size_mm": 4.0, "cluster_count": 6}, 18, "body")
    centre, *ring = head.stones
    np.testing.assert_allclose(centre.size_mm, (8.0, 4.0))
    gem = _gem(centre)
    for s in ring:
        over = (gem ^ _gem(s)).volume()
        assert over < 0.02, f"a cluster stone overlaps the centre by {over:.3f} mm3"


if __name__ == "__main__":
    failed = []
    for name, test in [(n, f) for n, f in globals().items() if n.startswith("test_")]:
        try:
            test()
            print("PASS", name)
        except Exception as e:  # report every case, then exit non-zero
            failed.append(name)
            print("FAIL", name, f"{type(e).__name__}: {e}")
    assert not failed, f"failed: {failed}"
