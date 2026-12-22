"""Self-checks for engine/castfix.py (offline, synthetic rings, plain asserts).

1. A band whose bottom is a 0.45 mm sheet (CB02's hollow scales: solid shank 0.43 < 0.79) → shank_pad:
   castability thickness no longer fails, the finger circle does not shrink, metal only added.
2. 30 thick tiles on a 1.2 mm band (CB02's tiles on necks), the feeder limit scaled down to the synthetic
   ring (the real limit is castability.MAX_FEEDERS) → widen_necks: flow no longer fails, and the shank is untouched.
3. A plain 2 mm band castability passes → returned unchanged (the same object).
4. Case 1 with a keep-out (a built seat's cutters, #67) over the bottom of the band and a bead inside it: no metal
   is added inside the keep-out, and the bead (metal the setting added inside its own cutters) is kept.
"""
import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import castfix as CF  # noqa: E402

R_IN = 8.66  # US 7 ≈ 17.32 mm


def band(t, width=4.0, r_in=R_IN):
    """A ring band about the z axis (finger axis z), radial thickness t."""
    outer = m3d.Manifold.cylinder(width, r_in + t, r_in + t, 128).translate([0, 0, -width / 2])
    inner = m3d.Manifold.cylinder(width + 2, r_in, r_in, 128).translate([0, 0, -width / 2 - 1])
    return outer - inner


def head():
    """A 6 × 5 × 4 mm block on top (+y): castability's head, so the bottom is −y."""
    return m3d.Manifold.cube([6, 4, 5], center=True).translate([0, R_IN + 2.5, 0])


def tri(man):
    return CF._tri(man)


def test_thin_shank_padded():
    ring = band(0.45) + (band(1.6) ^ m3d.Manifold.cube([40, 20, 10], center=True).translate([0, 10, 0])) + head()
    rep0, _ = CF.analyse(ring)
    assert rep0['checks']['thickness']['verdict'] == 'fail', CF.summary(rep0)
    assert (rep0['checks']['thickness']['shank'] or {}).get('verdict') == 'fail'
    id0 = CF.hole_of(ring).id_mm
    out, rep = CF.fix(tri(ring))
    assert rep['changed'], rep
    assert rep['steps'][0]['step'] == 'shank_pad' and rep['steps'][0]['kept'], rep['steps']
    assert rep['after']['checks']['thickness'] != 'fail', rep['after']
    assert rep['after']['shank_mm'] >= 0.79, rep['after']
    assert rep['added_mm3'] > 0
    id2 = CF.hole_of(CF._man(out)).id_mm
    assert id2 >= id0 - CF.BORE_TOL, (id2, id0)
    # nothing inside the finger circle: every vertex at r ≥ r_in − tolerance
    r = np.hypot(out.vertices[:, 0], out.vertices[:, 1])
    assert r.min() >= R_IN - 0.02, r.min()
    print('1 thin shank:', rep['before']['shank_mm'], '->', rep['after']['shank_mm'], 'mm;', rep['added_pct'], '% metal')


def test_tiles_on_necks_widened():
    ring = band(1.2) + head()
    n = 30
    for k in range(n):
        a = 2 * math.pi * k / n
        if abs(math.atan2(math.cos(a), math.sin(a))) < 0.5:   # leave the head clear
            continue
        tile = m3d.Manifold.cube([1.3, 1.8, 3.6], center=True).rotate([0, 0, math.degrees(a) - 90])
        ring = ring + tile.translate([(R_IN + 1.9) * math.cos(a), (R_IN + 1.9) * math.sin(a), 0])
    # the synthetic ring needs few feeders; scale castability's limit down to it (MAX_FEEDERS)
    saved = CF.CA.MAX_FEEDERS, CF.CA.PROVEN.pop('flow.hot_feeders', None)
    CF.CA.MAX_FEEDERS = 5
    try:
        rep0, _ = CF.analyse(ring)
        assert rep0['checks']['flow']['verdict'] == 'fail', CF.summary(rep0)
        out, rep = CF.fix(tri(ring))
    finally:
        CF.CA.MAX_FEEDERS = saved[0]
        if saved[1] is not None:
            CF.CA.PROVEN['flow.hot_feeders'] = saved[1]
    widen = [s for s in rep['steps'] if s['step'] == 'widen_necks']
    assert widen and widen[-1]['kept'], rep['steps']
    assert widen[-1]['id_mm'] >= CF.hole_of(ring).id_mm - CF.BORE_TOL, widen[-1]
    assert rep['after']['checks']['flow'] != 'fail', rep['after']
    assert rep['after']['checks']['thickness'] != 'fail', rep['after']
    print('2 tiles:', rep['before']['hot_feeders'], '->', rep['after']['hot_feeders'], 'feeders at ratio',
          widen[-1]['ratio'], ';', rep['added_pct'], '% metal')


def test_pendant_neck_widened():
    """NOTESA-04, a piece without a finger hole: thick masses that are fed through thin necks."""
    arm = m3d.Manifold.cylinder(8, 0.75, 0.75, 32) + m3d.Manifold.sphere(2.2, 32).translate([0, 0, 8])
    pendant = m3d.Manifold.sphere(3.0, 48)
    for k in range(7):
        pendant = pendant + arm.rotate([0, 90, 0]).rotate([0, 0, 360 * k / 7])
    saved = CF.CA.MAX_FEEDERS, CF.CA.PROVEN.pop('flow.hot_feeders', None)  # as above: the limit scaled to the piece
    CF.CA.MAX_FEEDERS = 5
    try:
        rep0, _ = CF.analyse(pendant, None)
        assert rep0['checks']['flow']['verdict'] == 'fail', CF.summary(rep0)
        _, rep = CF.fix(tri(pendant), kind=None, max_growth=1.0)  # all arms: mostly neck, so mostly new metal
    finally:
        CF.CA.MAX_FEEDERS = saved[0]
        if saved[1] is not None:
            CF.CA.PROVEN['flow.hot_feeders'] = saved[1]
    assert rep['changed'] and rep['after']['checks']['flow'] != 'fail', rep
    print('3 pendant:', rep['before']['hot_feeders'], '->', rep['after']['hot_feeders'], 'feeders;', rep['added_pct'],
          '% metal')


def test_castable_unchanged():
    ring = band(2.0) + head()
    m = tri(ring)
    out, rep = CF.fix(m)
    assert out is m and not rep['changed'], rep
    assert rep['before']['verdict'] in ('pass', 'warn'), rep['before']
    print('3 castable band: unchanged,', rep['before']['verdict'])


def test_keep_out():
    bead = m3d.Manifold.sphere(0.2, 24).translate([1.2, -R_IN - 0.2, 0])
    ring = band(0.45) + (band(1.6) ^ m3d.Manifold.cube([40, 20, 10], center=True).translate([0, 10, 0])) + head() + bead
    keep = m3d.Manifold.cylinder(1.2, 0.5, 0.5, 32).rotate([90, 0, 0]).translate([1.2, -R_IN + 0.1, 0])
    out, rep = CF.fix(tri(ring), keep_out=keep)
    assert rep['changed'], rep
    inside0, inside = (ring ^ keep).volume(), (CF._man(out) ^ keep).volume()
    assert abs(inside - inside0) < 1e-3, (inside, inside0)   # nothing added there, the bead and sheet kept
    assert (CF._man(out) ^ bead).volume() > 0.99 * bead.volume()
    print('4 keep-out: added', rep['added_mm3'], 'mm3 outside it; metal inside it', round(inside0, 3), '->',
          round(inside, 3))


def test_unrepairable_failure_is_a_fail():
    """GEOM-15: a sealed void beside a thin shank: the shank is padded, the answer stays fail; the void alone is a fail."""
    void = m3d.Manifold.sphere(0.6, 24).translate([0, R_IN + 1.6, 0])
    thin = band(0.45) + (band(3.2) ^ m3d.Manifold.cube([40, 20, 10], center=True).translate([0, 10, 0])) - void
    out, rep = CF.fix(tri(thin))
    assert 'fail' == rep['before']['checks']['print'] == rep['before']['checks']['thickness'], rep['before']
    assert rep['changed'] and rep['after']['checks']['thickness'] != 'fail', rep
    assert rep['verdict'] == 'fail' and 'print' in rep['reason'], rep
    m = tri(band(3.2) - void)
    out, rep = CF.fix(m)
    assert out is m and rep['verdict'] == 'fail' and 'print' in rep['reason'], rep
    print('5 void beside a thin shank: shank padded, verdict', rep['verdict'])


if __name__ == '__main__':
    test_unrepairable_failure_is_a_fail()
    test_thin_shank_padded()
    test_tiles_on_necks_widened()
    test_pendant_neck_widened()
    test_castable_unchanged()
    test_keep_out()
    print('castfix: all checks pass')
