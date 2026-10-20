"""Self-check for the row, tension and signet heads of engine/seats.py (issue #90), offline.
Each head is booleaned onto a host and measured back off the result against the rules written
here (fivestone.md, engine_defaults.yaml `channel`, GROUP_classic §2), not read from seats.py."""

import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seats as S
import shank as SH

TOL = 0.02


def close(a, b, what, tol=TOL):
    assert abs(a - b) <= tol, f"{what}: {a:.4f} vs {b:.4f} (±{tol})"


def block(lx, ly, z0, z1):
    return m3d.Manifold.cube([lx, ly, z1 - z0], True).translate([0, 0, (z0 + z1) / 2])


def one_body(man):
    return len([b for b in man.decompose() if b.volume() > 1e-3]) == 1


def hit_z(tm, x, y, z_from, down=True):
    """First metal surface z along a vertical ray at (x, y) starting at z_from."""
    d = [0, 0, -1.0] if down else [0, 0, 1.0]
    loc, _, _ = tm.ray.intersects_location([[x, y, z_from]], [d])
    assert len(loc), f"no metal under ({x}, {y})"
    z = loc[:, 2]
    return float(z.max() if down else z.min())


def gems_seated(settings, metal, max_in=0.01):
    """Every gem body shares ≤ max_in of its volume with the metal and touches it (grown 6 %)."""
    for g in S.stone_solids(settings):
        gm = S.trimesh_to_manifold(g)
        frac = (gm ^ metal).volume() / gm.volume()
        assert frac <= max_in, f"gem {g.metadata['stone_d']} {frac:.3%} in metal"
        c = g.centroid
        assert (gm.translate(-c).scale([1.06] * 3).translate(c) ^ metal).volume() > 1e-6, "floating gem"


def channel():
    d, n = 2.0, 5
    host = block(20, 8, -2.0, 0.0)
    patch = S.SurfacePatch("plane", S.frame_at([0, 0, 0], [0, 0, 1], [1, 0, 0]), 1, 1)
    st = S.channel_head(d, n, patch)
    metal = S.apply_settings(host, [st])
    assert metal.status() == m3d.Error.NoError and one_body(metal)
    m = st.meta
    close(m["pitch"], d + 0.15, "channel pitch (stone + 0.15)")
    close(m["rail_w"], 0.55, "rail wall under 2.5 mm stones")
    tm = S.manifold_to_trimesh(metal)
    assert tm.is_watertight
    # the opening between the rails, measured at a stone gap above the girdle: 0.93 × stone
    x_gap = (m["pitch"]) / 2
    z = m["rail_top"] - 0.05
    sl = metal.slice(z).to_polygons()
    ys = sorted({round(float(p[1]), 4) for poly in sl for p in poly if abs(p[0] - x_gap) < 0.6})
    inner = [y for y in ys if abs(y) < 2.0]
    close(min(y for y in inner if y > 0) - max(y for y in inner if y < 0), 0.93 * d, "channel opening")
    # rail tops level with the stone tables (BZ-037): metal top over the rail = table top of the gem
    table_top = max(g.bounds[1][2] for g in S.stone_solids([st]))
    close(hit_z(tm, 0.0, 0.93 * d / 2 + 0.25, 5.0), table_top, "rail top = table")
    # the girdle runs in a groove: just under the girdle top the metal stands at the gem radius + fit / 2
    zg = m["seat_z"] + S.girdle_height(d) + 0.5 * S.GEM["girdle"] * d
    loc, _, _ = tm.ray.intersects_location([[0.0, 0.0, zg]], [[0, 1.0, 0]])
    close(float(loc[:, 1].min()), d / 2 + m["seat_fit"] / 2, "girdle groove radius", 0.03)
    assert m["groove_depth"] >= 0.06, "the rails must bite the girdle"
    # light hole under every stone
    for f in m["seat_frames"]:
        loc, _, _ = tm.ray.intersects_location([[f[0, 3], 0.0, m["seat_z"] - 0.5]], [[0, 0, -1.0]])
        assert len(loc) == 0, "light hole missing"
    gems_seated([st], metal)
    # on a band (cylinder patch): still one watertight solid
    band = (m3d.Manifold.cylinder(4, 10.5, 10.5, 720) - m3d.Manifold.cylinder(6, 8.65, 8.65, 720).translate([0, 0, -1]))
    band = band.translate([0, 0, -2])
    cyl = S.SurfacePatch("cylinder", np.eye(4), 1, 1, radius=10.5)
    st2 = S.channel_head(1.5, 9, cyl)
    m2 = S.apply_settings(band, [st2])
    assert one_body(m2) and S.manifold_to_trimesh(m2).is_watertight
    gems_seated([st2], m2)
    print(f"channel OK: {n} × {d} opening {0.93 * d:.2f}, rails {m['rail_w']}, band 9 × 1.5")


def bar():
    # Five-Stone Bar Ring: 5 × 1.5, pocket 1.6, rails 0.55, gap 0.4, bar 10.7, 1.2 blind floor, 12 beads
    d, n = 1.5, 5
    host = block(14, 4, -1.0, 0.2)
    st = S.bar_head(d, n, S.frame_at([0, 0, 0], [0, 0, 1], [1, 0, 0]))
    metal = S.apply_settings(host, [st])
    assert metal.status() == m3d.Error.NoError and one_body(metal)
    m = st.meta
    close(m["pocket"], 1.6, "bar pocket")
    close(m["bar_w"], 2.7, "bar width (fivestone 2.80 incl. a rounded D shank)", 0.11)
    close(m["gap"], 0.4, "row gap at 1.5 mm (fivestone 0.4)")
    close(m["bar_l"], 10.7, "bar length (fivestone 10.7)", 0.1)
    assert len(m["bead_frames"]) == 2 * (n + 1), "a bead pair per gap and per end"
    assert min(m["beads_per_stone"]) == 4, m["beads_per_stone"]
    tm = S.manifold_to_trimesh(metal)
    assert tm.is_watertight
    # blind seats: metal under each culet at the 1.2 floor
    for f in m["seat_frames"]:
        close(hit_z(tm, f[0, 3], 0.0, 5.0), 1.2, "blind floor under the culet", 0.03)
    # rail top and bead tops (0.3 proud)
    close(hit_z(tm, 0.0, 0.8 + 0.27, 5.0), m["bar_h"], "rail top")
    b = m["bead_frames"][2]
    close(hit_z(tm, b[0, 3], b[1, 3], 5.0), m["bar_h"] + 0.3, "bead top")
    girdle = m["seat_z"] + S.girdle_height(d)
    close(girdle - m["bar_h"], 0.05, "girdle over the rail")
    gems_seated([st], metal, max_in=0.10)  # beads hold over the girdle (synth GEM_IN_METAL)
    print(f"bar OK: {n} × {d}, {m['bar_l']:.2f} × {m['bar_w']:.2f}, top {m['bar_h']:.2f}, 12 beads")


def tension():
    d, us = 4.5, 7
    id_mm = SH.ring_size_to_id(us=us)
    t_top = S.tension_min_thickness(d)
    open_deg = S.tension_open_angle(d, id_mm / 2, t_top)
    ring = S.trimesh_to_manifold(SH.make_shank(id_mm, "classic", 2.4, 1.8, 3.2, t_top, open_top_angle_deg=open_deg))
    top = S.frame_at([0, 0, id_mm / 2 + t_top], [0, 0, 1], [1, 0, 0])
    st = S.tension_head(d, top, karat=18)
    metal = S.apply_settings(ring, [st])
    assert one_body(metal)
    tm = S.manifold_to_trimesh(metal)
    assert tm.is_watertight
    close(SH.measure_id(tm), id_mm, "tension ring ID", 0.05)
    gems_seated([st], metal)
    # both ends grip the girdle: the gem touches metal on each side of the gap
    g = S.stone_solids([st])[0]
    gm = S.trimesh_to_manifold(g)
    c = g.centroid
    grown = gm.translate(-c).scale([1.03] * 3).translate(c)
    left = metal ^ block(20, 20, -20, 20).translate([-10.0, 0, 0])
    right = metal ^ block(20, 20, -20, 20).translate([10.0, 0, 0])
    assert (grown ^ left).volume() > 1e-4 and (grown ^ right).volume() > 1e-4, "an end does not hold the girdle"
    close(st.meta["gap"], 0.8 * d, "tension gap")
    for k in (21, 22):
        try:
            S.tension_head(d, top, karat=k)
            raise AssertionError(f"tension accepted in {k}k")
        except ValueError:
            pass
    try:
        S.tension_head(d, top, stone_type="cz")
        raise AssertionError("tension accepted a CZ (Mohs 8–8.5)")
    except ValueError:
        pass
    print(f"tension OK: {d} in 18k, gap {st.meta['gap']:.2f}, open {open_deg:.1f}°, 21k/22k and CZ refused")


def signet():
    id_mm = SH.ring_size_to_id(us=9)
    r_in = id_mm / 2
    ring = S.trimesh_to_manifold(SH.make_shank(id_mm, "wide", 5.0, 1.6))
    for shape, L, Wd in (("cushion", 12.0, 10.0), ("oval", 12.5, 10.0), ("flat", 11.0, 9.0)):
        h = 3.0
        st = S.signet_table(L, Wd, h, S.frame_at([0, 0, r_in], [0, 0, 1], [1, 0, 0]), shape=shape)
        metal = S.apply_settings(ring, [st])
        assert metal.status() == m3d.Error.NoError and one_body(metal)
        tm = S.manifold_to_trimesh(metal)
        assert tm.is_watertight
        assert len(tm.split(only_watertight=False)) == 1, "sealed cavity: the back must open into the bore"
        close(SH.measure_id(tm), id_mm, f"{shape} signet ID", 0.05)
        top = hit_z(tm, 0.0, 0.0, 20.0)
        close(top, r_in + h, f"{shape} table top")
        # plate under the table = 1.4 (rg112), measured from inside the open back
        under = hit_z(tm, 0.0, 0.0, r_in - 0.5, down=False)
        close(top - under, 1.4, f"{shape} signet plate")
        # the table outline at the top
        bb = metal.slice(r_in + h - 0.01).bounds()
        close(bb[2] - bb[0], L, f"{shape} table length", 0.05)
        close(bb[3] - bb[1], Wd, f"{shape} table width", 0.05)
        assert st.meta["hollow"]
    try:
        S.signet_table(12, 10, 3, np.eye(4), plate=1.0)
        raise AssertionError("signet plate below the 1.25 floor accepted")
    except ValueError:
        pass
    print("signet OK: cushion, oval, flat; plate 1.4, open back, ID unchanged")


def main():
    channel()
    bar()
    tension()
    signet()
    print("seats rows OK")


if __name__ == "__main__":
    main()
