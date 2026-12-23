"""Self-check for #351: lightening keeps the printer bar (engine/detail_metrics.py). A smooth synthetic signet and a
figure ring pass the bar as built; their open-back and sculpt scoops pass it too (the cavity's signed distance is
smoothed before its level set), and `printer_guard` refuses a staircase scoop that fails a grade the input passed."""

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detail_metrics as D
import lighten as L
import sculpt as S

R_IN = 8.65  # US 7


def figure_ring() -> m3d.Manifold:
    """test_sculpt's figure ring (2.2 × 5 band, ellipsoid head 12 × 8 × 9), fine enough to pass the printer bar."""
    band = m3d.Manifold.cylinder(5, R_IN + 2.2, R_IN + 2.2, 512).translate([0, 0, -2.5])
    head = m3d.Manifold.sphere(1.0, 288).scale([6.0, 4.0, 4.5]).translate([0, R_IN + 3.6, 0])
    return (band + head) - m3d.Manifold.cylinder(30, R_IN, R_IN, 512).translate([0, 0, -15])


def grade(man) -> dict:
    return D.measure(L.to_trimesh(man))


def test_a_plain_band_scoops_well_inside_the_turn_limit():
    """The commonest ring: it must not sit on the 5 deg limit (the scoop once read 5.03 and was refused)."""
    for inner in (15.0, 17.35, 21.0):
        for wall in (1.5, 1.7, 2.2):
            band = trimesh.creation.annulus(inner / 2, inner / 2 + wall, 3.0, sections=256)
            band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
            r = L.versions(band, karat="18k", category="ring")["lightest"]
            turn = D.measure(L.to_trimesh(r.manifold))["turn_surface_deg"]
            assert r.strategy != "none" and r.saved_frac > 0.08 and turn <= 3.0, \
                (inner, wall, r.strategy, r.saved_frac, turn)


def test_regressions():
    ok = {'chord_um': {'p95': 2.0}, 'detail_edge_mm': {'p95': 0.05}, 'turn_wide_deg': 4.5, 'turn_deg': 6.0}
    bad = {**ok, 'turn_wide_deg': 20.1}
    assert D.printer_regressions(ok, ok) == []
    assert D.printer_regressions(ok, bad) == ['printer turn p95 20.1 deg > 5.0 (passed before)']
    assert D.printer_regressions(bad, bad) == []  # a grade the input already failed is not this step's


def test_scoops_keep_the_bar():
    ring = figure_ring()
    tm = L.to_trimesh(ring)
    m0 = D.measure(tm)
    assert D.printer_ready(m0)['pass'], m0
    f = L.prepare(ring, "ring")
    open_back = L.lighten(f, "open_back", "18k", "lightest")
    sf = S.figure_field(tm, "ring")
    fl = S.floors("18k", "lightest")
    mask, holes, params = S.sculpt_mask(sf, fl["wall"], fl["rail"], vent=False)
    sculpt = S.build(sf, mask, holes, "18k", "lightest", fl["wall"], fl["rail"], params)
    for r in (open_back, sculpt):
        assert r.checks["passed"] and r.saved_frac > 0.2, (r.strategy, r.saved_frac, r.checks)
        assert r.checks["min_wall_mm"] >= r.params["wall"], (r.strategy, r.checks["min_wall_mm"])
        m1 = grade(r.manifold)
        assert D.printer_ready(m1)['pass'], (r.strategy, D.printer_ready(m1))
        print(f"{r.strategy}: saved {100 * r.saved_frac:.1f} %, turn {m0['turn_wide_deg']} -> {m1['turn_wide_deg']}°")
    # the guard keeps a version that passes
    vs = L.printer_guard(tm, {"recommended": L._unchanged(f, "18k", "recommended", "as built"), "lightest": sculpt})
    assert vs["lightest"] is sculpt and vs["lightest"].checks["printer"]["regressions"] == []

    # main's staircase cavity (no smoothing) fails the turn grade; the guard refuses it: metal as built
    old = dict(L.RULES)
    try:
        L.RULES["smooth_vox"] = 0.0
        stair = S.build(sf, mask, holes, "18k", "lightest", fl["wall"], fl["rail"], params)
    finally:
        L.RULES.update(old)
    assert not D.printer_ready(grade(stair.manifold))['pass']
    vs = L.printer_guard(tm, {"recommended": L._unchanged(f, "18k", "recommended", "as built"), "lightest": stair})
    lt = vs["lightest"]
    assert lt.strategy == "none" and lt.saved_frac == 0.0, lt.summary()
    assert any("turn" in w for w in lt.checks["rejected_printer"]["regressions"]), lt.checks


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
