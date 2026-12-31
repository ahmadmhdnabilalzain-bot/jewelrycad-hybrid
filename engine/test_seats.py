"""Self-check for engine/seats.py (offline): a synthetic band with a 3-stone prong row, a 5×5 pavé
patch over an open window, and a collet. Every dimension is measured back off the boolean result and
compared with the CONVENTIONS rules (hard-coded here, not read from seats.py) within ±0.02 mm."""

import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seats as S

PETAL_Z = 12.28        # rg193's outer girdles

TOL = 0.02
R_IN, T, W = 8.65, 1.6, 8.0  # US 7 band, 1.6 thick, 8 wide
R_OUT = R_IN + T


def band() -> m3d.Manifold:
    outer = m3d.Manifold.cylinder(W, R_OUT, R_OUT, 1440).translate([0, 0, -W / 2])
    inner = m3d.Manifold.cylinder(W + 2, R_IN, R_IN, 1440).translate([0, 0, -W / 2 - 1])
    return outer - inner


def surface_frame(phi: float) -> np.ndarray:
    n = [math.cos(phi), math.sin(phi), 0.0]
    return S.frame_at(np.multiply(n, R_OUT), n, [-math.sin(phi), math.cos(phi), 0])


def contours(man: m3d.Manifold, frame: np.ndarray, z: float):
    local = man.transform(np.linalg.inv(frame)[:3])
    return [np.asarray(p) for p in local.slice(z).to_polygons()]


def loop_near(man, frame, z, xy, max_off=0.05):
    """Area-equivalent Ø of the smallest contour centred on xy in the local slice at z."""
    best = None
    for p in contours(man, frame, z):
        x, y = p[:, 0], p[:, 1]
        a = 0.5 * (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
        c = p.mean(0)
        if np.linalg.norm(c - xy) < max_off and (best is None or abs(a) < best):
            best = abs(a)
    assert best is not None, f"no contour at z={z} near {xy}"
    return 2 * math.sqrt(best / math.pi)


def hits_along_normal(tm, frame, xy=(0.0, 0.0), start=3.0):
    o = frame[:3, :3] @ [xy[0], xy[1], start] + frame[:3, 3]
    d = -frame[:3, 2]
    loc, _, _ = tm.ray.intersects_location([o], [d], multiple_hits=True)
    return sorted(start - np.dot(p - o, d) for p in loc)[::-1]  # local z, top first


def close(a, b, what):
    assert abs(a - b) <= TOL, f"{what}: {a:.4f} vs rule {b:.4f}"


def main():
    metal = band()

    # 3-stone prong row on top: 2.5 / 3.5 / 2.5, 4 waisted prongs each.
    row = []
    for d, arc in ((2.5, -4.3), (3.5, 0.0), (2.5, 4.3)):
        sag = R_OUT - math.sqrt(R_OUT**2 - (d / 2) ** 2)
        row.append(S.prong_head(d, surface_frame(arc / R_OUT), sink=sag + 0.1))

    # 5×5 pavé of 1.0 stones at the bottom, over a window cut through the band (openwork).
    pf = np.eye(4)
    pf[:2, :2] = [[-1, 0], [0, -1]]
    patch = S.SurfacePatch("cylinder", pf, size_u=6.0, size_v=5.0, radius=R_OUT)
    metal = metal - patch.shell(-2.0, 2.0, -1.6, 1.6, -T - 0.5, 0.5)
    pave = S.pave_field(patch, 1.0, karat=18)

    col = S.collet_setting(1.5, surface_frame(math.pi / 2), sink=0.2, host_depth=T + 0.5)
    settings = [*row, pave, col]
    out = S.apply_settings(metal, settings)
    tm = S.manifold_to_trimesh(out)

    # Watertight, one body, metal only.
    assert out.status() == m3d.Error.NoError
    assert tm.is_watertight and tm.is_winding_consistent, "result is not watertight"
    assert len(out.decompose()) == 1, "settings must fuse with the band"

    # Row: hole ratio, cone rim, prong Ø (CONVENTIONS §3: ≤3 → 0.60, 3–5 → 0.70), prong height.
    # height: left long over the crown (PR-025), inside the designers' 0.6–1.0 on the 2.5s; 0.8 held no 3.5 stone's
    # crown (STONES-04).
    crown_35 = 3.5 / 2 * 0.43 * math.tan(math.radians(34.5))
    for st, rule_pd, tip in zip(row, (0.60, 0.70, 0.60), (1.0, S.girdle_top(3.5) + crown_35 + 0.3, 1.0)):
        d, f = st.stone_d, st.meta["seat_frame"]
        hole = loop_near(out, f, -st.meta["cup_height"] + 0.3, (0, 0))
        assert 0.30 - 1e-9 <= hole / d <= 0.50 + 1e-9
        close(hole, 0.45 * d, f"row hole Ø (D={d})")
        close(loop_near(out, f, -0.003, (0, 0)), 0.74 * d, f"cone rim Ø (D={d})")
        r = rule_pd / 2
        for xy in st.meta["prong_xy"]:
            close(loop_near(out, f, tip - r + 0.001, xy), rule_pd, f"prong Ø (D={d})")
            top = hits_along_normal(tm, f, xy)[0]
            close(top, tip, f"prong tip height (D={d})")
        # Waisted (mid 0.51–0.55 on 0.55–0.62 prongs): the waist sits inside the cup, so measure
        # the prong solid on its own.
        one = S.cq_to_manifold(S.prong(rule_pd, 0.8, 1.4))
        waist = loop_near(one, np.eye(4), (0.8 - r - 1.4) / 2, (0, 0))
        close(waist, 0.89 * rule_pd, f"prong waist (D={d})")

    # Pavé: 5×5, 3 shared beads per stone, plate 0.40, holes 0.45 × D, beads Ø0.50 × 0.75 tall.
    assert pave.meta["grid"] == (5, 5), pave.meta["grid"]
    assert all(3 <= n <= 4 for n in pave.meta["beads_per_stone"]), pave.meta["beads_per_stone"]
    assert len(pave.stones) == 25
    p = pave.meta["seat_frames"]
    close(np.linalg.norm(p[1][:3, 3] - p[0][:3, 3]), 1.0 + 0.05, "pavé pitch")
    in_window = lambda f: abs(np.arctan2(f[1, 3], -f[0, 3])) * R_OUT < 1.8 and abs(f[2, 3]) < 1.4
    probes = [f for f in pave.meta["plate_probe_frames"] if in_window(f)]
    assert len(probes) >= 4
    for f in probes:
        h = hits_along_normal(tm, f)
        assert len(h) >= 2 and all(z < -T for z in h[2:]), f"plate probe hits {h}"  # then the far band
        close(h[0], 0.0, "plate top")
        close(h[0] - h[1], 0.40, "pavé plate thickness")
    for f in p:
        if in_window(f):
            hole = loop_near(out, f, -0.3, (0, 0))
            close(hole, 0.45 * 1.0, "pavé hole Ø")
    for f in pave.meta["bead_frames"]:
        top = hits_along_normal(tm, f)[0]
        assert 0.65 - TOL <= top <= 0.86 + TOL
        close(top, 0.75, "bead height")
        close(loop_near(out, f, 0.3, (0, 0)), 0.50, "bead Ø")

    # Collet: OD = stone + 0.8 at the base, wall 0.5 → 0.25 at the lip, 1.8 tall, open bottom.
    f = col.meta["seat_frame"]
    bore = loop_near(out, f, -1.0, (0, 0))
    close(bore, 1.5 + 0.8 - 2 * 0.5, "collet bore Ø")
    near = [c for c in contours(out, f, 0.149) if np.linalg.norm(c.mean(0)) < 0.05]
    radii = sorted(np.hypot(*c.T).mean() for c in near)
    close(radii[-1] - radii[0], 0.25, "collet lip wall")
    close(2 * radii[0], 1.5, "collet seat Ø")
    # The base is sunk in the band: measure the outer taper above it and extrapolate to the base.
    zs, outer = (-1.35, -0.5), []
    for z in zs:
        near = [c for c in contours(out, f, z) if np.linalg.norm(c.mean(0)) < 0.05]
        outer.append(max(np.hypot(*c.T).mean() for c in near))
    z_bot = 0.15 - 1.8
    r_bot = outer[0] + (outer[1] - outer[0]) * (z_bot - zs[0]) / (zs[1] - zs[0])
    close(2 * r_bot, 1.5 + 0.8, "collet base OD")
    close(r_bot - 1.3 / 2, 0.50, "collet base wall")
    first = hits_along_normal(tm, f, start=1.0)[0]
    assert first < 1.0 - 0.15 - 1.8 - T, f"collet bore must be open through the band, hit {first}"

    # Shared-prong cluster (rg180 flower): 7 stones at pitch 1.47, 12 prongs, 3 per petal, 6 on
    # the centre; tapered style tip = 0.87 × base.
    centre = S.frame_at([0, 0, 30.0], [0, 0, 1], [1, 0, 0])
    flower = [(1.6, S.offset_frame(centre, dz=0.6))] + [
        (1.5, S.offset_frame(centre, dx=1.47 * math.cos(a), dy=1.47 * math.sin(a)))
        for a in np.radians(np.arange(30, 390, 60))]
    cl = S.cluster_head(flower, style="tapered")
    assert len(cl.meta["prongs"]) == 12, len(cl.meta["prongs"])
    per = [sum(1 for p in cl.meta["prongs"] if i in p["holders"]) for i in range(7)]
    assert per == [6] + [3] * 6, per
    cl_man = S.apply_settings(m3d.Manifold(), [cl])
    assert S.manifold_to_trimesh(cl_man).is_watertight
    tip = cl.meta["prongs"][0]
    tf = S.frame_at(tip["world"], [0, 0, 1], [1, 0, 0])
    r0 = tip["d"] / 2
    tip_h = S.girdle_top(1.6) + 1.6 / 2 * 0.43 * math.tan(math.radians(34.5)) + 0.3
    assert tip_h < 0.8, tip_h  # the petals and the 1.6 centre keep the designers' 0.8
    close(loop_near(cl_man, tf, 0.8 - 0.87 * r0 + 0.001, (0, 0)), 0.87 * tip["d"], "tapered tip Ø")
    close(hits_along_normal(S.manifold_to_trimesh(cl_man), tf)[0], 0.8, "tapered tip height")
    dists = [np.linalg.norm(np.array(p["world"][:2]) - [0, 0]) for p in cl.meta["prongs"]]
    close(min(dists), 1.47 / math.sqrt(3), "shared prong at the triangle centroid")

    # Gem bodies exist for the 3DM only, one per stone, and none is in the cast mesh.
    gems = S.stone_solids(settings)
    assert len(gems) == 3 + 25 + 1
    assert all(g.is_watertight for g in gems)
    assert abs(tm.volume - out.volume()) < 1e-3

    # Rules not exercised above.
    assert abs(S.prong_diameter(1.5) - 0.555) < 1e-9 and S.prong_diameter(1.0) == 0.53
    assert 0.85 <= S.prong_diameter(5.0) <= S.prong_diameter(7.0) <= 1.08
    close(S.cone_depth(1.5, 0.45), 0.2, "cone depth at 1.5")
    tbl = S.stone_table()
    assert tbl["melee_round_mm"][0] == 0.8 and tbl["melee_round_mm"][-1] == 3.0
    assert dict(tbl["centre_round"])[1.0] == 6.45 and "0.0061" in tbl["centre_source"]
    # Halo (issue #84): centre in its own head over a plate of melee, nothing shared. cluster_head buried
    # 17–24 % of the centre; the synth seating rule allows 10 % of any gem inside metal, none floating.
    host = m3d.Manifold.cube([14, 14, 2]).translate([-7, -7, -2])
    tilt = S.frame_at([0.3, -0.2, 0.0], [0.2, 0.1, 1.0], [1, 0, 0])  # off-axis: frames are honoured
    for c, mel, n_pr, frame in ((2.0, 0.9, 4, np.eye(4)), (1.6, 0.8, 4, tilt), (5.0, 1.3, 6, np.eye(4))):
        halo = S.halo_head(c, mel, frame, centre_prongs=n_pr, karat=18)
        man = S.apply_settings(host, [halo])
        assert S.manifold_to_trimesh(man).is_watertight
        hg = [S.trimesh_to_manifold(g) for g in S.stone_solids([halo])]
        n = halo.meta["n_halo"]
        assert len(hg) == 1 + n and n == int(2 * math.pi * ((c + mel) / 2 + 0.05) // S.pave_pitch(mel))
        buried = [(g ^ man).volume() / g.volume() for g in hg]
        assert max(buried) <= 0.06, (c, mel, [round(b, 3) for b in buried])
        for g in hg:  # every gem touches metal (6 % grown)
            cc = np.asarray(g.bounding_box()).reshape(2, 3).mean(0)
            assert (g.translate(-cc).scale([1.06] * 3).translate(cc) ^ man).volume() > 1e-6
        assert 1 - m3d.Manifold.batch_boolean(hg, m3d.OpType.Add).volume() / sum(g.volume() for g in hg) < 1e-6
        assert halo.meta["beads_per_stone"] == [4] * n
        assert halo.meta["halo_od"] >= c + 2 * mel + 0.2 - 1e-9  # rg168: plate Ø = centre + 2 × halo + 0.2
        assert len(halo.meta["centre"]["prong_xy"]) == n_pr
        # the centre prongs start above the bead tips: nothing the centre holds is shared with the halo
        assert halo.meta["centre_lift"] - S.RULES["prong_embed"] > halo.meta["bead_height"]
        # ... by the 0.3 casting clearance: at 0.05 the resin gap fuses and repair's voxel path leaves specks
        gap = halo.retainers[0].min_gap(m3d.Manifold.batch_boolean(halo.retainers[1:], m3d.OpType.Add), 1.0)
        assert gap >= 0.3 - 1e-6, (c, mel, round(gap, 3))

    print(f"seats OK: {len(gems)} stones, {len(pave.meta['bead_frames'])} beads, "
          f"volume {out.volume():.1f} mm³, watertight")
    pave_budget()


def pave_budget():
    """Issue #85: big pavé fields stay within the face budget, watertight and in one piece; the melee
    tessellation is the CAD standard (issue #280: within 5 µm of the fine one) and still lighter than it."""
    import trimesh
    for kind, args in (("seat_cutter", (1.2, 0.45, 0.45, 0.0, 50.0)), ("bead", (0.6, S.RULES["bead_height"], S.RULES["bead_embed"]))):
        fine = S.manifold_to_trimesh(S._cached(kind, *args))
        coarse = S.manifold_to_trimesh(S._cached(kind, *args, tess=S.MELEE_TESS))
        dev = trimesh.proximity.closest_point(coarse, fine.vertices)[1].max()
        assert dev < 0.005 and len(coarse.faces) < len(fine.faces), (kind, dev, len(coarse.faces), len(fine.faces))

    # A 150+ stone flat field (was 3.6 M triangles) and 136+ melee around a bangle (r = 33, was 3.76 M).
    flat = S.pave_field(S.SurfacePatch("plane", np.eye(4), 18.0, 10.0), 1.0, karat=18)
    plate = m3d.Manifold.cube([22, 14, 1.5]).translate([-11, -7, -1.9])
    r = 33.0
    cyl = S.SurfacePatch("cylinder", np.eye(4), 2 * math.pi * r * 0.25, 5.0, radius=r)
    cyl_st = S.pave_field(cyl, 1.2, karat=18)
    bangle = (m3d.Manifold.cylinder(6, r, r, 720) - m3d.Manifold.cylinder(6, r - 2, r - 2, 720)).translate([0, 0, -3])
    for name, metal, st, n_min in (("flat", plate, flat, 150), ("bangle", bangle, cyl_st, 136)):
        assert len(st.stones) >= n_min, (name, len(st.stones))
        out = S.apply_settings(metal, [st], max_faces=None)
        assert out.num_tri() < S.MAX_FACES, (name, out.num_tri())
        assert out.status() == m3d.Error.NoError and len(out.decompose()) == 1
        assert S.manifold_to_trimesh(out).is_watertight

    # Over budget, apply_settings decimates: same single shell, volume within 0.5 %.
    raw = S.apply_settings(plate, [flat], max_faces=None)
    dec = S.apply_settings(plate, [flat], max_faces=100_000)
    assert dec.num_tri() <= 100_000 < raw.num_tri()
    assert len(dec.decompose()) == 1 and abs(dec.volume() - raw.volume()) <= 0.005 * raw.volume()
    print(f"pavé budget OK: {len(flat.stones)} flat → {raw.num_tri()} tris, "
          f"{len(cyl_st.stones)} on a bangle, decimated to {dec.num_tri()}")


def centre_stones():
    """Issue #81: AI-style heads (a solid bezel block with the stone modelled in metal), one per cut, around a
    carrier band. For every cut fancy_seat removes the planted stone and opens the seat to the stone's own
    L × W (±0.05) at the girdle, and open_gallery pierces the basket under it. The carrier stays one watertight
    body that castability passes (no FAIL) and is lighter (one castability run covers all ten heads)."""
    import castability as C

    hs, wall = 2.5, 0.45  # seat plane above the band top; the 18k bezel-wall minimum (engine_defaults)
    r_in, t = 24.0, 1.8   # carrier: room for ten heads 36° apart
    r_out = r_in + t
    carrier = (m3d.Manifold.cylinder(W, r_out, r_out, 1440) - m3d.Manifold.cylinder(W + 2, r_in, r_in, 1440)
               .translate([0, 0, -1])).translate([0, 0, -W / 2])
    sizes = {"round": (6.5, 6.5), "asscher": (5.5, 5.5), "princess": (5.5, 5.5), "cushion": (6.0, 5.5)}
    ai, done, settings = carrier, carrier, []
    for i, shape in enumerate(S.FANCY_SHAPES):
        phi = 2 * math.pi * i / len(S.FANCY_SHAPES)
        n = [math.cos(phi), math.sin(phi), 0.0]
        F = S.frame_at(np.multiply(n, r_out), n, [-math.sin(phi), math.cos(phi), 0])
        seat = S.offset_frame(F, dz=hs)
        L, Wd = sizes.get(shape, (7.0, 5.0))
        zg = S.fancy_girdle_height(shape, Wd)
        # the AI bezel: 1.0 wall, its lip 0.6 over the girdle bottom, filled with the stone modelled in metal
        head = m3d.Manifold.extrude(S._section(shape, L, Wd, 1.0), hs + zg + 0.6 + 1.2).translate([0, 0, -1.2])
        planted = S.fancy_body(shape, L, Wd).translate([0, 0, zg])
        one = carrier + S.place(head, F) + S.place(planted, seat)
        st = S.fancy_seat(shape, L, Wd, seat, hs, hole_ratio=0.45)
        gal = S.open_gallery(shape, L, Wd, seat, hs, wall)
        cut = S.apply_settings(one, [st])
        out = S.apply_settings(one, [st, gal])
        for m in (cut, out):
            assert m.status() == m3d.Error.NoError and len(m.decompose()) == 1, shape
        left = (cut ^ S.place(planted, seat)).volume()
        assert left < 1e-3 * planted.volume(), (shape, left)
        holes = [p for p in contours(out, seat, zg + S.GEM["girdle"] * Wd / 2)
                 if np.linalg.norm((p.min(0) + p.max(0)) / 2) < 0.05 and np.ptp(p, 0).max() < max(L, Wd) + 0.5]
        assert holes, f"{shape}: no seat opening at the girdle"
        got = np.ptp(max(holes, key=lambda p: np.ptp(p, 0).prod()), 0)
        want = (Wd, Wd) if shape in ("round", "asscher") else (L, Wd)
        assert np.all(np.abs(got - want) <= 0.05), (shape, got, want)
        assert gal.meta["windows"] and len(gal.cutters) == 3, shape
        saved = cut.volume() - out.volume()
        assert saved > 0.3 * Wd * Wd, (shape, saved)
        gems = S.stone_solids([st])
        assert len(gems) == 1 and gems[0].metadata["shape"] == shape and gems[0].is_watertight
        ai = ai + S.place(head, F) + S.place(planted, seat)
        settings += [st, gal]
        print(f"  {shape:9s} {L}×{Wd}: opening {got[0]:.3f}×{got[1]:.3f}, stone {planted.volume():.1f} mm³ removed, "
              f"gallery −{saved:.1f} mm³")
    done = S.apply_settings(ai, settings)
    tm = S.manifold_to_trimesh(done)
    assert len(done.decompose()) == 1 and tm.is_watertight
    rep, _ = C.analyse(np.asarray(tm.triangles, np.float64), kind="pendant", scale=1.0)
    assert rep["verdict"] != "fail", (rep["verdict"], {k: v.get("reasons") for k, v in rep["checks"].items()})
    # A head that narrows toward the shank (Tripo's baskets do, H1/H6): the plain prism core breaks through its
    # flank, the head-following core keeps ≥ wall at every level and stays open to the seat.
    d, r_top, r_bot, hb = 6.5, 4.25, 2.6, 3.0
    taper = m3d.Manifold.cylinder(hb, r_bot, r_top, 720)  # local z 0 … hb, seat plane at hb
    seat = np.eye(4)
    seat[2, 3] = hb
    metal = taper + m3d.Manifold.cylinder(1.0, 6.0, 6.0, 720).translate([0, 0, -1.0])  # the shank top
    st = S.fancy_seat("round", d, d, seat, hb, hole_ratio=0.45)
    seated = S.apply_settings(metal, [st])
    prism = S.open_gallery("round", d, d, seat, hb, wall, windows=False)
    follow = S.open_gallery("round", d, d, seat, hb, wall, windows=False, metal=seated)
    assert follow.meta.get("following")
    out_p, out_f = S.apply_settings(seated, [prism]), S.apply_settings(seated, [follow])
    for z in np.linspace(0.1, hb - 0.1, 12):
        r_out = r_bot + (r_top - r_bot) * z / hb
        core = np.asarray(follow.cutters[0].slice(float(z)).to_polygons()[0])
        assert np.linalg.norm(core, axis=1).max() <= r_out - wall + 0.02, (z, np.linalg.norm(core, axis=1).max())
    assert len(out_f.decompose()) == 1 and S.manifold_to_trimesh(out_f).is_watertight
    assert (out_f ^ m3d.Manifold.cylinder(0.5, 0.3, 0.3, 32).translate([0, 0, 0.5])).volume() < 1e-6  # open core
    assert out_p.volume() < out_f.volume() < seated.volume()
    broke = (seated ^ prism.cutters[0]).volume() - (seated ^ follow.cutters[0]).volume()
    print(f"  tapered head: following core −{seated.volume() - out_f.volume():.1f} mm³, ≥ {wall} wall at 12 levels "
          f"(the prism would cut {broke:.1f} mm³ more, through the flank)")
    shallow = S.open_gallery("oval", 7.0, 5.0, np.eye(4), 0.1, wall)
    assert not shallow.cutters and "skipped" in shallow.meta
    print(f"centre stones OK: {len(S.FANCY_SHAPES)} cuts seated and galleried, {ai.volume() - done.volume():.0f} mm³ "
          f"removed, castability {rep['verdict']}")

def test_a_hole_as_deep_as_its_metal_opens_it():
    """rg193: seat cups as deep as their wall left a skin of zero thickness under every stone, which the general body
    thickened into a plug."""
    foot = 11.32
    for seat_z in (PETAL_Z - S.girdle_height(1.6, "seat"), 12.1, 12.0968):
        wall = m3d.Manifold.extrude(m3d.CrossSection.circle(2.0, 96), seat_z - foot).translate((0.0, 0.0, foot))
        frame = S.frame_at((0.0, 0.0, seat_z), (0.0, 0.0, 1.0))
        for cast in (False, True):
            st = S.cluster_head([(1.6, frame)], cup_height=seat_z - foot, cast_in_place=cast)
            cut = S.apply_settings(wall, [st], max_faces=None)
            through = cut.ray_cast((0.01, 0.02, seat_z + 2.0), (0.01, 0.02, foot - 2.0))
            assert not through, (seat_z, cast, [h.distance for h in through])


def test_the_gallery_leaves_no_knife_edge_under_a_shallow_pavilion():
    """The core ended on the seat plane, and a shallow cone running down into it left a tongue thinning to nothing
    (the trillion's, about 20 degrees): a feather edge no casting fills."""
    import final_check as F

    shape, L, Wd, hs, wall = "trillion", 7.0, 5.0, 2.5, 0.45
    zg = S.fancy_girdle_height(shape, Wd)
    seat = S.offset_frame(np.eye(4), dz=hs)
    head = m3d.Manifold.extrude(S._section(shape, L, Wd, 1.0), hs + zg + 0.6 + 1.2).translate([0, 0, -1.2])
    out = S.apply_settings(head, [S.fancy_seat(shape, L, Wd, seat, hs, hole_ratio=0.45),
                                  S.open_gallery(shape, L, Wd, seat, hs, wall)])
    mesh = S.manifold_to_trimesh(out)
    got = F.check_feather_edges(mesh, F._surface(mesh))
    assert got.status == F.PASS, got.reason


if __name__ == "__main__":
    main()
    centre_stones()
    test_the_gallery_leaves_no_knife_edge_under_a_shallow_pavilion()
    test_a_hole_as_deep_as_its_metal_opens_it()
