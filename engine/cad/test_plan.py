"""Track A (issue #288): cad/plan.py, the design intent built as CAD. Plain asserts; run from engine/ with `python -P`
(cad/types.py shadows the stdlib module otherwise).

    uv run python -P engine/cad/test_plan.py
"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

from cad import plan  # noqa: E402


def test_settle_on_loop():
    """Pavé read off the wire lands on it, as one run at its pitch, heights kept."""
    t = np.linspace(0, 2 * np.pi, 400, endpoint=False)
    xy = np.c_[5 * np.cos(t), 5 * np.sin(t)]
    L = 2 * np.pi * 5
    st = [{"position": [5.8 * math.cos(a), 5.8 * math.sin(a), 11.0], "size_mm": [1.0]} for a in np.linspace(0, 1, 8)]
    moved = plan.settle_on_loop(st, xy, L)
    P = np.array([s["position"] for s in st])
    assert np.allclose(np.hypot(P[:, 0], P[:, 1]), 5.0, atol=0.02), np.hypot(P[:, 0], P[:, 1])
    assert np.allclose(P[:, 2], 11.0)
    gaps = np.sort(np.linalg.norm(np.diff(P[np.argsort(np.arctan2(P[:, 1], P[:, 0]))], axis=0), axis=1))
    assert np.allclose(gaps, 1.05, atol=0.02), gaps
    assert 0.7 < moved < 2.0, moved


def test_h3_motif():
    """H3, the butterfly: one cast body, watertight, every stone seated on the wire, the sketch's bar not built,
    and the caller's intent untouched."""
    src = ROOT / "analysis" / "design_intent" / "H3.intent.json"
    d = json.loads(src.read_text())
    before = json.dumps(d, sort_keys=True)
    t = time.time()
    asm, rep = plan.build(d)
    assert json.dumps(d, sort_keys=True) == before, "plan.build mutated the caller's intent"
    assert rep["stones"] == 22, rep
    motif = next(p for p in asm.parts if p.name == "motif")
    x0, y0, x1, y1 = motif.meta["bbox_mm"]
    assert x1 - x0 < 18.0, f"the motif kept the sketch's crossbar: {x1 - x0:.1f} mm wide"
    m = plan.to_mesh(asm)
    assert m.is_watertight
    assert len(m.split(only_watertight=False)) == 1, "the motif, its posts and every bead are one cast body"
    bore = 2 * np.hypot(m.vertices[:, 0], m.vertices[:, 2]).min()
    assert abs(bore - d["id_mm"]) < 0.01, f"the finger hole is {bore:.3f} mm, ordered {d['id_mm']}"
    # every stone over metal: rays down round its girdle (its centre is the light hole) meet the seat's walls
    P = np.array([s.position for s in asm.stones()])
    hit = np.zeros(len(P), bool)
    for a in np.radians([0, 90, 180, 270]):
        hit |= m.ray.intersects_any(P + [0.4 * math.cos(a), 0.4 * math.sin(a), 1.0], np.tile([0, 0, -1.0], (len(P), 1)))
    assert hit.all(), f"{(~hit).sum()} stones over nothing"
    print(f"H3 {len(m.faces)} faces, {m.volume:.1f} mm3, {time.time() - t:.0f} s")


def test_shoulder_flare():
    """A low bezel (its cup into the band) wider than a thin band: the shoulders flare to the cup's width at the head
    (no bare cup wall seen from the front) and taper back to the band's own width; one cast body."""
    d = json.loads((ROOT / "analysis" / "design_intent" / "H1.intent.json").read_text())
    d["elements"] = [e for e in d["elements"] if e["role"] == "shank" or e["template"] == "head.bezel"]
    keep = {e["name"] for e in d["elements"]}
    d["stones"] = [s for s in d["stones"] if (s.get("part") or "shank") in keep]
    sh = next(e for e in d["elements"] if e["name"] == "shank")
    sh["path"]["w"] = [2.0] * len(sh["path"]["w"])
    sh["params"].update(width_top=2.0, width_bottom=2.0)
    cup = next(e for e in d["elements"] if e["template"] == "head.bezel")  # set low, its cup into the band
    cup["params"]["collet_bottom_above_finger"] -= 1.5
    for s in d["stones"]:
        if s.get("part") == cup["name"]:
            s["position"][2] -= 1.5
    asm, rep = plan.build(d)
    assert any("flare" in r for r in rep["report"]), rep["report"]
    import manifold3d as m3d
    cup = next(plan.robust_manifold(p.shape, 0.005, 5.0).hull() for p in asm.parts if (p.meta or {}).get("kind") == "bezel")
    cb = cup.bounding_box()
    band = m3d.Manifold.batch_boolean([plan.robust_manifold(p.shape, 0.005, 5.0) for p in asm.parts if p.role == "shank"],
                                      m3d.OpType.Add)
    at_head = (band ^ m3d.Manifold.cube([0.4, 40.0, 20.0], True).translate([0.0, 0.0, 10.0])).bounding_box()  # the head side
    assert at_head[4] - at_head[1] >= cb[4] - cb[1] + 1.0, (at_head[4] - at_head[1], cb[4] - cb[1])
    # a half-plane out along 60 deg from the head (ring frame: (sin, 0, cos)); the box's +x edge turned there
    far = (band ^ m3d.Manifold.cube([20.0, 40.0, 0.4]).translate([0.0, -20.0, -0.2]).rotate([0.0, -30.0, 0.0])).bounding_box()
    assert far[4] - far[1] < 2.1, f"the band past the flare is {far[4] - far[1]:.2f} wide, the intent's 2.0"
    m = plan.to_mesh(asm)
    assert len(m.split(only_watertight=False)) == 1
    print(f"flare: cup {cb[4] - cb[1]:.2f} wide, shoulders {at_head[4] - at_head[1]:.2f} at the head, "
          f"{far[4] - far[1]:.2f} at 60 deg")


if __name__ == "__main__":
    test_settle_on_loop()
    test_shoulder_flare()
    test_h3_motif()
    print("PASS")
