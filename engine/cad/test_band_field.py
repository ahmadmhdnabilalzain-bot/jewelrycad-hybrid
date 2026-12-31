"""Self-check of several pave fields on one band (cad.band_field, brief 17): every stone the reading counted is laid,
none in another, and the seated band passes the stone gate and castability. No network.

    cd engine/cad && uv run python test_band_field.py
"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import json
import warnings
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ENGINE.parent), str(ENGINE)]
warnings.filterwarnings("ignore", category=RuntimeWarning)

import numpy as np  # noqa: E402

import design_spec as D  # noqa: E402
from cad import intent as I  # noqa: E402
from cad import plan, quality, rows as RW  # noqa: E402
from cad.types import Assembly  # noqa: E402

READINGS = ENGINE.parent / "analysis" / "understanding" / "readings.json"
FIELDS = {1: 30, 2: 120}  # mermaid: the scale stones and the melee its shank carries


def flat_track(width: float) -> RW.Track:
    theta = [float(a) for a in range(0, 181, 5)]
    n = len(theta)
    return RW.Track({"theta": theta, "w": [width] * n, "t": [2.0] * n, "y": [0.0] * n, "r_in": [8.66] * n,
                     "mirror": True})


def test_groups_share_a_band_without_touching():
    groups = [(30, 1.1), (120, 0.85)]
    laid = RW.field(flat_track(5.0), groups, 30.0, wall=0.25, gap=0.25, add=0.2)
    assert [len(g) for g in laid] == [30, 120], [len(g) for g in laid]
    stones = [(t.point(a), t.offset, d) for (_, d), g in zip(groups, laid) for a, t in g]
    for i, (p, off, d) in enumerate(stones):
        assert abs(off) + d / 2 + 0.25 <= 2.5 + 1e-6, f"stone {i} over the band's side: offset {off:.2f}"
        for q, _, dq in stones[:i]:
            assert np.linalg.norm(p - q) >= (d + dq) / 2 + 0.2 - 1e-6, f"stone {i} {np.linalg.norm(p - q):.3f} apart"


def test_a_group_comes_up_short_only_when_the_arc_is_used_up():
    laid = RW.field(flat_track(2.0), [(500, 0.85)], 30.0, wall=0.25, gap=0.25, add=0.2)
    assert 0 < len(laid[0]) < 500
    assert max(abs(a) for a, _ in laid[0]) <= RW.SHOULDER_END_DEG + 1e-6


def test_no_stone_is_held_at_two_points_only():
    """Two opposite beads pass the gate's open-side share, but the stone tips between them: it takes a third."""
    s = plan._loose_placement({"shape": "round", "size_mm": [1.0], "position": [0.0, 0.0, 0.0]}, "p")
    pair = [(np.array([x, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]), 1.0) for x in (0.6, -0.6)]
    beads = plan._close_sides([s], pair, karat=18)
    assert len(beads) >= 3 and any(abs(b[0][1]) > 0.3 for b in beads), [b[0].round(2).tolist() for b in beads]


def test_mermaid_lays_every_stone_and_its_shank_passes_the_gates():
    entry = json.loads(READINGS.read_text(encoding="utf-8"))["readings"]["mermaid"]
    it = I.design_intent(D.from_dict(entry["spec"]), None, us_size=7)
    assert not it.missing, it.missing
    d = json.loads(it.to_json())
    d["stones"] = [s for s in d["stones"] if s["part"] == "shank"]  # the head needs the reference sketch
    got = {g: sum(s["group"] == g for s in d["stones"]) for g in FIELDS}
    assert got == FIELDS, got
    assert min(min(s["size_mm"]) for s in d["stones"]) >= I.PAVE_MIN_MM
    asm = Assembly(meta={"report": [], "intent": {"id_mm": d["id_mm"]}})
    asm.add(*plan.build_bands(d, []))
    plan.seat_loose(d, asm, set(), 18, [])
    total = sum(FIELDS.values())
    held = quality.stone_checks(plan.union(asm), asm.stones(), expected=total)
    assert held["pass"] and held["stones"] == total, f"{held['stones']} stones, {held['problems'][:6]}"
    mesh = plan.to_mesh(asm)
    assert mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1
    gauges = quality.gauge_check(mesh, "ring", 18)
    assert gauges["pass"], gauges["rejects"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
