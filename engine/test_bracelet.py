"""Self-check for engine/bracelet.py (offline): line bracelets repeat ONE identical link (never scaled) to the
ordered length, every assembled joint clears ≥ 0.3, station bars stay fixed while the chain absorbs the length,
and bangles keep the exact inner oval. Expected values are the designer rules, written out here."""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bracelet as B
import findings as F

CL = 0.3


def close(a, b, tol, what):
    assert abs(a - b) <= tol, f"{what}: {a} vs {b} (±{tol})"


def main():
    # heavy princess tennis link (GLBR-0031): frame 5.07 × 5.85, tab 1.00 × 0.80, eye opened by 0.3 per side
    lk = B.line_link(5.0, "princess", "box_tab")
    assert lk.dims["frame"] == (5.07, 5.85) and lk.dims["tab"] == (1.0, 0.8)
    assert lk.dims["eye"] == (1.6, 1.4)
    close(lk.pitch, 5.37, 1e-6, "pitch = frame + 0.3 (designer 5.3)")
    assert B.link_clearances(lk)["link_to_link"] >= CL - 1e-3
    assert len(lk.manifold.decompose()) == 1

    # repeat, never scale: every link in the layout has the same volume and size; N follows the ordered length
    for L in (150.0, 165.0, 190.0):
        lb = B.line_bracelet(L, 5.0, "princess", "box_tab")
        links = [m for n, m in lb.layout if n.startswith("link_")]
        assert len(links) == lb.n_links
        vols = {round(m.volume(), 4) for m in links}
        assert len(vols) == 1, vols
        ext = {tuple(np.round(np.ptp(np.asarray(m.to_mesh().vert_properties)[:, :3], 0), 4)) for m in links}
        assert len(ext) == 1
        assert abs(lb.length_mm - L) <= lk.pitch / 2 + 1e-6, (L, lb.length_mm)
    lb = B.line_bracelet(165.0, 5.0, "princess", "box_tab")
    assert lb.n_links == 28  # GLBR-0031: 28 links + clasp
    # flat casting layout: no two parts within 0.3
    ms = [m for _, m in lb.layout]
    for i in range(len(ms) - 1):
        assert F.min_gap(ms[i], ms[i + 1], 1.0) >= CL - 1e-3

    # light bar link (GLBR-0013): blocks ±1.70, bar 0.70 × 0.65, one pitch for every shape family
    bar = B.line_link(4.0, "round", "bar")
    assert bar.dims["block_at"] == 1.7 and bar.dims["tab"] == (0.7, 0.65)
    close(bar.pitch, 6.9, 1e-6, "bar-link pitch")
    assert B.link_clearances(bar)["link_to_link"] >= CL - 1e-3
    cyc = [("oval", 5.0, 3.5), ("pear", 5.5, 3.5), ("emerald", 4.0, 3.0), ("round", 4.0, 4.0)]
    mixed = B.line_bracelet(180.0, style="bar", cycle=cyc)
    assert {f.pitch for f in mixed.families} == {6.9}
    for f in mixed.families:
        assert B.link_clearances(f)["link_to_link"] >= CL - 1e-3

    # 22k: thicker tab, the eye and the frame gap follow, clearances still ≥ 0.3
    k22 = B.line_link(5.0, "princess", "box_tab", karat=22)
    assert k22.dims["tab"] == (1.25, 1.0) and k22.dims["eye"] == (1.85, 1.6)
    assert B.link_clearances(k22)["link_to_link"] >= CL - 1e-3

    # prong rule: rounds ≈ 0.21 × stone, long fancies 0.5 / 0.6 / 0.7 by length
    close(B.prong_d(4.0, "round"), 0.84, 1e-9, "round 4 prong")
    close(B.prong_d(5.0, "princess"), 1.05, 1e-9, "princess 5 prong")
    for d, shape, want in ((3.0, "emerald", 0.5), (4.0, "oval", 0.6), (6.0, "marquise", 0.7)):
        close(B.prong_d(d, shape), want, 1e-9, f"{shape} {d} prong")

    # station bar (GLBR-0020): fixed bar, the chain takes the ordered length; rivet pins keep their 0.05 play
    stones = [("pear", 4.35, 3.36), ("oval", 3.70, 2.70), ("marquise", 6.02, 2.70)] * 2
    sb = B.station_bar(stones, length_mm=177.8)
    assert sb.dims["groups"] == 2 and len(sb.segments) == 2
    close(sb.chain_per_side, (177.8 - sb.bar_len - 10.25) / 2, 0.01, "chain per side")
    sb2 = B.station_bar(stones, length_mm=190.0)
    assert sb2.bar_len == sb.bar_len and sb2.chain_per_side > sb.chain_per_side
    assert min(sb.dims["assembled_segment_gaps"]) >= CL - 1e-3
    assert all(abs(g - 0.05) < 0.01 for g in sb.dims["pin_in_eye_gaps"])
    assert sb.dims["pin_d"] == 0.8

    # bangles: the inner oval is exact; cuff gap 27.8; hinged halves never closer than 0.3
    solid = B.bangle((60.3, 50.8), kind="solid").parts[0][1]
    poly = solid.rotate([-90, 0, 0]).slice(0.0).to_polygons()
    inner = min(poly, key=lambda p: np.ptp(np.asarray(p)[:, 0]))
    inner = np.asarray(inner)
    close(np.ptp(inner[:, 0]), 60.3, 0.02, "inner major")
    close(np.ptp(inner[:, 1]), 50.8, 0.02, "inner minor")
    cuff = B.bangle((59.8, 51.0), kind="cuff")
    assert cuff.dims["gap"] == 27.8
    hb = B.bangle((60.3, 50.8), kind="hinged")
    top, bot = (m for _, m in hb.parts)
    assert F.min_gap(top, bot, 1.0) >= CL - 1e-3
    assert len(top.decompose()) == 1 and len(bot.decompose()) == 1
    assert hb.dims["hinge"]["hole"] == 2.21 and hb.dims["hinge"]["n"] % 2 == 1
    assert any(b["item"] == "hinge pin wire" for b in hb.bought)
    assert B.oval_for_wrist(size="M") == (60.3, 50.8)
    close(B.ellipse_perimeter(30.15, 25.4), 174.8, 0.05, "medium oval perimeter")
    print(f"bracelet OK: {lb.n_links} links × {lk.pitch} + clasp = {lb.length_mm} mm for 165; "
          f"station bar {sb.bar_len} mm; hinged bangle gap {F.min_gap(top, bot, 1.0):.3f}")


if __name__ == "__main__":
    main()
