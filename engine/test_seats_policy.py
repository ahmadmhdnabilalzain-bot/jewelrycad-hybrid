"""Self-check for the stone-policy parameters of engine/seats.py (issue #37, offline): prong Ø
override, seat cone angle, cast-in-place mode, hex pavé pitch, collet walls and gem proportions.
Each is measured back off the boolean result on a flat plate, within ±0.02 mm."""

import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seats as S
from test_seats import close, contours, hits_along_normal, loop_near

TOL = 0.02
PLATE_T = 1.6


def plate(size=14.0) -> m3d.Manifold:
    return m3d.Manifold.cube([size, size, PLATE_T]).translate([-size / 2, -size / 2, -PLATE_T])


def at(x, y):
    return S.frame_at([x, y, 0.0], [0, 0, 1], [1, 0, 0])


def raises(fn, what):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError(f"{what} must be rejected")


def gem_overlap(metal: m3d.Manifold, settings) -> float:
    gems = [S.trimesh_to_manifold(g) for g in S.stone_solids(settings)]
    return sum((metal ^ g).volume() for g in gems)


def main():
    # 1. Prong Ø override (soft-gold ×1.216 on a 2.5 stone: 0.60 → 0.73); default unchanged.
    d = 2.5
    base = S.prong_head(d, at(-4, -4))
    big = S.prong_head(d, at(4, -4), prong_d=0.73)
    assert base.meta["prong_d"] == 0.60 and big.meta["prong_d"] == 0.73
    raises(lambda: S.prong_head(d, at(0, 0), prong_d=0.45), "prong Ø below the 0.53 floor")
    r0 = d / 2 + 0.73 / 2 - 0.73 / 3
    assert all(abs(math.hypot(*xy) - r0) < 1e-9 for xy in big.meta["prong_xy"])

    # 2. Seat cone per stone: corundum 48.3°, low-RI 47° (90° − pavilion) vs the 50° default.
    low = S.prong_head(d, at(-4, 4), cone_half_angle_deg=47.0)
    for st, ang in ((base, 50.0), (low, 47.0)):
        assert st.meta["cone_half_angle_deg"] == ang
    close(S.cone_depth(d, 0.45, 47.0), (0.74 - 0.45) * d / 2 / math.tan(math.radians(47.0)), "cone depth 47°")
    assert S.cone_depth(d, 0.45) == S.cone_depth(d, 0.45, 50.0)

    # 3. Cast in place: stone-body cutter after the prongs.
    cip = S.prong_head(d, at(4, 4), cast_in_place=True, seat_fit=0.03, prong_height=0.6)
    tip_rule = max(S.girdle_top(d) + 0.12, S.girdle_top(d) + 0.1 + cip.meta["prong_d"] / 2)  # the set position
    close(cip.meta["prong_height"], max(0.6, tip_rule), "CIP prong tip closes over the girdle")
    assert cip.post_cutters and not cip.cutters
    raises(lambda: S.prong_head(d, at(0, 0), cast_in_place=True, hole_ratio=None), "blind CIP seat")
    raises(lambda: S.collet_setting(1.5, at(0, 0), cast_in_place=True), "CIP collet")

    settings = [base, big, low, cip]
    out = S.apply_settings(plate(), settings)
    tm = S.manifold_to_trimesh(out)
    assert out.status() == m3d.Error.NoError and tm.is_watertight
    assert len(out.decompose()) == 1

    for st, rule_pd in ((base, 0.60), (big, 0.73)):
        f, xy = st.meta["seat_frame"], st.meta["prong_xy"][0]
        close(loop_near(out, f, st.meta["prong_height"] - rule_pd / 2 + 0.001, xy), rule_pd, f"prong Ø {rule_pd}")
    # cone: radius just below the rim follows the angle.
    for st, ang in ((base, 50.0), (low, 47.0)):
        z = -0.1
        close(loop_near(out, st.meta["seat_frame"], z, (0, 0)),
              0.74 * d - 2 * 0.1 * math.tan(math.radians(ang)), f"cone Ø at z={z} ({ang}°)")

    # CIP: the gem sits with no metal inside it; the setter-set seat leaves the prongs un-notched
    # (they cross the girdle), the CIP prongs are notched to the girdle + fit.
    assert gem_overlap(out, [cip]) < 1e-4, "CIP stone body must be clear of metal"
    assert gem_overlap(out, [base]) > 1e-3, "setter-set prongs overlap the girdle (setter cuts the bearing)"
    f = cip.meta["seat_frame"]
    zg = S.girdle_height(d) + S.GEM["girdle"] * d / 2
    prong_secs = [p for p in contours(out, f, zg) if d / 2 < np.linalg.norm(p.mean(0)) < d / 2 + 1.0]
    assert len(prong_secs) == 4, len(prong_secs)
    for p in prong_secs:
        assert np.hypot(*p.T).min() >= d / 2 + 0.015 - 1e-3, "prong not notched to girdle + fit"
    # tips close over the crown: a ray down at r = D/2 − 0.05 (inside the girdle) under a prong hits
    # metal above the crown, then the stone's own clearance, then the cup below.
    x, y = cip.meta["prong_xy"][0]
    rr = (d / 2 - 0.05) / math.hypot(x, y)
    top = hits_along_normal(tm, f, (x * rr, y * rr))[0]
    crown_z = S.girdle_top(d) + 0.05 * math.tan(math.radians(S.GEM["crown_deg"]))
    assert top > crown_z + 0.05, f"prong tip {top:.3f} does not close over the crown at {crown_z:.3f}"

    # 4. Hex pavé pitch D + 0.10 (cast-in-place girdle gap) on a flat patch, CIP beads notched.
    patch = S.SurfacePatch("plane", S.frame_at([0, 0, 0.0], [0, 0, 1], [1, 0, 0]), 4.5, 4.5)
    pv = S.pave_field(patch, 1.0, layout="hex", pitch=1.10, cast_in_place=True, seat_fit=0.03, karat=18)
    pr = pv.meta["seat_frames"]
    close(np.linalg.norm(pr[1][:3, 3] - pr[0][:3, 3]), 1.10, "hex pitch override")
    pv0 = S.pave_field(patch, 1.0, layout="hex", karat=18)
    close(np.linalg.norm(pv0.meta["seat_frames"][1][:3, 3] - pv0.meta["seat_frames"][0][:3, 3]), 1.05,
          "default hex pitch")
    assert all(n >= 3 for n in pv.meta["beads_per_stone"])
    pmetal = S.apply_settings(plate(8.0), [pv])
    assert S.manifold_to_trimesh(pmetal).is_watertight
    assert gem_overlap(pmetal, [pv]) < 1e-4, "CIP pavé stones must be clear of metal"
    raises(lambda: S.pave_field(patch, 5.0, cast_in_place=True, bead_height=0.65, karat=18), "beads below the girdle")
    # the bead's size may be given (rg154: the photo shows 0.32 where the rule says 0.45), down to the smallest
    # bead the pool knows to cast (0.35, settings#pave_bead); the beads must still reach every stone
    assert S.pave_field(patch, 0.9, layout="rail", karat=18).meta["bead_d"] == S.bead_diameter(0.9), "no size given"
    for layout in ("rail", "hex"):
        fine = S.pave_field(patch, 0.9, layout=layout, bead_d=0.35, karat=18)
        assert fine.meta["bead_d"] == 0.35 and all(n >= 2 for n in fine.meta["beads_per_stone"]), fine.meta
        box = fine.retainers[0].decompose()[0].bounding_box()
        close(box[3] - box[0], 0.35, f"bead Ø built in a {layout} field")
    try:
        S.pave_field(patch, 0.9, bead_d=0.32, karat=18)
    except ValueError as e:
        assert "0.35" in str(e) and "cast" in str(e), e
    else:
        raise AssertionError("a bead under the smallest castable one must be refused")

    # 5. Collet walls thickened 0.5/0.25 → 0.65/0.35; the bore (stone − 0.2) stays.
    col = S.collet_setting(1.5, at(0, 0), sink=0.2, host_depth=PLATE_T + 0.5, base_wall=0.65, lip_wall=0.35)
    raises(lambda: S.collet_setting(1.5, at(0, 0), base_wall=0.35), "collet wall below the designer 0.4 floor")
    cmetal = S.apply_settings(plate(6.0), [col])
    f = col.meta["seat_frame"]
    close(loop_near(cmetal, f, -1.0, (0, 0)), 1.5 - 0.2, "collet bore Ø")
    near = [c for c in contours(cmetal, f, 0.149) if np.linalg.norm(c.mean(0)) < 0.05]
    radii = sorted(np.hypot(*c.T).mean() for c in near)
    close(radii[-1] - radii[0], 0.35, "collet lip wall")
    zs, outer = (-1.35, -0.5), []
    for z in zs:
        near = [c for c in contours(cmetal, f, z) if np.linalg.norm(c.mean(0)) < 0.05]
        outer.append(max(np.hypot(*c.T).mean() for c in near))
    z_bot = 0.15 - 1.8
    r_bot = outer[0] + (outer[1] - outer[0]) * (z_bot - zs[0]) / (zs[1] - zs[0])
    close(r_bot - 1.3 / 2, 0.65, "collet base wall")

    # 6. Gem proportions per stone type: a sapphire (pavilion 41.7°, crown 36°) sits higher and is
    # deeper than a diamond; StoneSlot still unpacks as (d, frame, kind).
    sap = S.prong_head(d, at(0, 0), stone_type="sapphire", pavilion_deg=41.7, crown_deg=36.0,
                       cone_half_angle_deg=48.3)
    dd, fr, kind = sap.stones[0]
    assert (dd, kind) == (d, "seat") and sap.stones[0].stone_type == "sapphire"
    g_sap, g_dia = S.stone_solids([sap])[0], S.stone_solids([base])[0]
    assert g_sap.metadata["stone_type"] == "sapphire" and g_dia.metadata["stone_type"] == "diamond"
    lo_sap = g_sap.bounds[0, 2] - sap.meta["seat_frame"][2, 3]
    lo_dia = g_dia.bounds[0, 2] - base.meta["seat_frame"][2, 3]
    close(lo_sap, S.girdle_height(d, "seat", 41.7) - d / 2 * math.tan(math.radians(41.7)), "sapphire culet")
    close(lo_dia, S.girdle_height(d) - d / 2 * math.tan(math.radians(40.75)), "diamond culet")
    h = lambda g: g.bounds[1, 2] - g.bounds[0, 2]
    close(h(g_sap), d / 2 * (math.tan(math.radians(41.7)) + 0.43 * math.tan(math.radians(36.0))) + 0.02 * d,
          "sapphire total depth")
    assert h(g_sap) > h(g_dia)
    print(f"seats policy OK: prong Ø, cone, CIP (tip {cip.meta['prong_height']:.3f}), hex pitch, "
          f"collet walls, gem proportions")


if __name__ == "__main__":
    main()
