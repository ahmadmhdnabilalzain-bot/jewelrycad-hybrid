"""Self-check for the gauge enforcement in engine/lattice.py (issue #73), offline.

1. A planted 0.14 lattice (the castability defect of PR #61's synth cases) inside a 1.0 frame:
   enforce_gauges raises every wire to the infill class (0.25–0.30, read back by castability's own
   thickness field), the cells stay open (genus and cell count unchanged), one body, and castability
   goes from thin wire to PASS on thickness. The same holds when the grid is split into tiles.
2. A 0.48 bar (CB11's p50) is an outline-class bar: with max_class='outline' it comes back at 0.6–0.65.
3. Two 2.2 mm tiles on a 0.5 neck (CB02's scale tiles): widen_necks feeds the far tile through its
   neighbour (neck ≥ tile / 1.3), so castability's flow check no longer asks for a feeder per tile.
4. A part cut off by a 0.4 gap (H7's inner flower) is re-joined by bridge_bodies at the infill gauge.
5. A 0.1 fin the voxel skeleton cannot see is padded to the floor by pad_thin (castability's own field).
6. A Ø0.42 pin (a bead castability reads as a prong, warn floor 0.50, above pad_thin's 0.25) is padded to its
   class floor by pad_locations, at castability's own location: thickness warn → pass, one body, a few mm³ added.
"""

import sys
import tempfile
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import castability as CA  # noqa: E402
import lattice as L  # noqa: E402
import seats  # noqa: E402


def cast(man, kind="pendant"):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "x.stl"
        seats.manifold_to_trimesh(man).export(p)
        rep, F = CA.analyse(str(p), kind=kind, max_points=400_000)
    return rep, F


def grid(gauge, n=3, pitch=2.0):
    """An n × n-cell square lattice of round wire `gauge` inside a 1.0 × 1.0 frame."""
    half = n * pitch / 2
    parts = []
    for i in range(1, n):
        x = -half + i * pitch
        parts.append(L.wire(np.array([[x, -half, 0], [x, half, 0]]), gauge))
        parts.append(L.wire(np.array([[-half, x, 0], [half, x, 0]]), gauge))
    frame = m3d.Manifold.cube([2 * half + 2, 2 * half + 2, 1.0], True) - m3d.Manifold.cube([2 * half, 2 * half, 2], True)
    return m3d.Manifold.batch_boolean(parts + [frame], m3d.OpType.Add)


def wire_t(rep_F, lo, hi):
    """Castability's local thickness on the samples of the wire class between lo and hi (mm)."""
    T = rep_F["T"]
    return T[(T > lo) & (T < hi)]


def main():
    # 1. planted 0.14 lattice
    man = grid(0.14)
    g0 = man.genus()
    rep0, _ = cast(man)
    out, rep = L.enforce_gauges(man, pitch=0.03, max_class="infill")
    rep1, F1 = cast(out)
    assert rep0["checks"]["thickness"]["thickness_mm"]["p5"] < 0.18, rep0["checks"]["thickness"]["thickness_mm"]
    assert out.genus() == g0 and len(out.decompose()) == 1, (g0, out.genus())
    t = wire_t(F1, 0.0, 0.5)
    assert 0.25 <= np.percentile(t, 5) and np.median(t) <= 0.30, np.percentile(t, [5, 50])
    assert rep1["checks"]["thickness"]["verdict"] == "pass", rep1["checks"]["thickness"]
    assert rep["classes"].get("infill", 0) >= 4 and rep["wires_added"] >= 4, rep

    # 1b. the same in tiles (a bracelet or a big pendant does not fit one voxel grid): same gauge, same genus
    outt, rept = L.enforce_gauges(man, pitch=0.03, max_class="infill", max_voxels=2e6)
    _, Ft = cast(outt)
    tt = wire_t(Ft, 0.0, 0.5)
    assert rept["tiles"] > 1 and outt.genus() == g0 and len(outt.decompose()) == 1, (rept["tiles"], outt.genus())
    assert 0.25 <= np.percentile(tt, 5) and np.median(tt) <= 0.30, np.percentile(tt, [5, 50])

    # 2. a 0.48 bar is outline class
    bar = grid(0.48, n=2)
    out2, _ = L.enforce_gauges(bar, pitch=0.04, max_class="outline")
    _, F2 = cast(out2)
    t2 = wire_t(F2, 0.3, 0.9)
    assert 0.60 <= np.median(t2) <= 0.65, np.percentile(t2, [5, 50, 95])
    assert out2.genus() == bar.genus()

    # 3. two tiles on a neck
    tile = m3d.Manifold.cube([3.0, 3.0, 2.2], True)
    neck = L.wire(np.array([[-1.0, 0, 0], [1.0, 0, 0]]), 0.5).translate([2.5, 0, 0])
    chain = m3d.Manifold.batch_boolean([tile, neck, tile.translate([5.0, 0, 0]), neck.translate([5.0, 0, 0]),
                                        tile.translate([10.0, 0, 0])], m3d.OpType.Add)
    r3, _ = cast(chain, "ring")
    out3, rep3 = L.widen_necks(chain, pitch=0.08)
    r4, _ = cast(out3, "ring")
    f3, f4 = r3["checks"]["flow"], r4["checks"]["flow"]
    assert f3["n_porosity_risk"] >= 1, f3["reasons"]
    assert f4["n_porosity_risk"] == 0 and f4["extremes"]["hot_feeders"] < f3["extremes"]["hot_feeders"], (f3, f4)
    assert rep3["neck_t_after_min"] >= 2.0 / 1.3, rep3

    # 4. bridging a cut-off part
    a = m3d.Manifold.cube([4, 4, 1], True)
    b = m3d.Manifold.cylinder(1.0, 1.5, 1.5, 48, True).translate([3.9, 0, 0])
    _, rep4 = L.bridge_bodies(a + b, max_gap=1.0)
    assert rep4["bodies_before"] == 2 and rep4["bodies_after"] == 1 and rep4["links"] >= 1, rep4

    # 5. a 0.1 fin on a block (a rim the skeleton cannot see): pad_thin brings it to the floor
    fin = m3d.Manifold.cube([4, 4, 2], True) + m3d.Manifold.cube([3, 0.1, 1.5], True).translate([0, 0, 1.6])
    out5, rep5 = L.pad_thin(fin)
    r5, _ = cast(out5)
    assert rep5["balls"] > 0 and r5["checks"]["thickness"]["thin_area_mm2"]["below_warn"] == 0, (rep5, r5["checks"]["thickness"])
    assert len(out5.decompose()) == 1

    # 6. a Ø0.42 pin read as a thin prong: pad_locations pads it to the prong floor where castability located it
    pin = m3d.Manifold.cube([4, 4, 2], True) + m3d.Manifold.cylinder(1.0, 0.21, 0.21, 48).translate([0, 0, 1])
    t6 = cast(pin)[0]["checks"]["thickness"]
    assert t6["verdict"] == "warn" and any(l["class"] == "prong" for l in t6["locations"]), t6["locations"]
    out6, rep6 = L.pad_locations(pin, t6["locations"])
    t6b = cast(out6)[0]["checks"]["thickness"]
    assert rep6["balls"] > 0 and t6b["verdict"] == "pass" and t6b["thin_area_mm2"]["below_warn"] == 0, (rep6, t6b)
    assert len(out6.decompose()) == 1 and 0 < out6.volume() - pin.volume() < 1.0
    assert L.pad_locations(out6, t6b["locations"])[1]["balls"] == 0  # nothing reported, nothing padded

    # 7. keep-outs (a pavé seat's cup, #279): no pad inside one, the rest padded as before
    ko = np.array([[0.0, 0.0, 1.6, 1.0], [9.0, 9.0, 9.0, 0.1]])
    assert L.kept_out([[0, 0, 2.0], [0, 1.2, 1.6], [9, 9, 9.05]], ko).tolist() == [True, False, True]
    assert not L.kept_out([[0, 0, 0]], None).any()
    out7, rep7 = L.pad_thin(fin, keep_out=ko)
    assert 0 < rep7["balls"] < rep5["balls"] and rep7["kept_out_samples"] > 0, (rep7, rep5)
    rep7b = L.pad_thin(fin, keep_out=[[0.0, 0.0, 1.6, 3.0]])[1]  # the whole fin kept out (2 block-corner samples stay)
    assert rep7b["balls"] < 0.01 * rep5["balls"] and rep7b["kept_out_samples"] > 0.99 * rep5["thin_samples"], rep7b
    assert L.pad_locations(pin, t6["locations"], keep_out=[[0.0, 0.0, 1.5, 1.0]])[1]["balls"] == 0

    print(f"lattice gauge OK: planted 0.14 → p5 {np.percentile(t, 5):.3f} / p50 {np.median(t):.3f} "
          f"(genus {g0} kept, thickness {rep0['checks']['thickness']['verdict']} → pass); 0.48 bar → "
          f"{np.median(t2):.3f}; tiles on a 0.5 neck: feeders {f3['extremes']['hot_feeders']} → "
          f"{f4['extremes']['hot_feeders']}, porosity risks {f3['n_porosity_risk']} → 0; bridged {rep4['links']} links; 0.1 fin padded with {rep5['balls']} balls; "
          f"Ø0.42 prong padded to the prong floor with {rep6['balls']} balls")


if __name__ == "__main__":
    main()
