"""Self-check for engine/petals.py (offline, synthetic): a CB09-like lotus, two rings of eight pavé blades,
the upper ring turned half a petal. Each rule is measured back:

1. A blade is one watertight body; its outline is the asked length and width; the rim stands proud of
   the field by RIM['proud']; it is a skin (open underside), not a solid: its volume sits between the
   field at skin thickness and the field at skin + rim height.
2. Two rings built at the same height overlap; stack_layers lifts the upper ring until the clear gap
   outside the hub is ≥ GAP_MIN (0.3), measured again here with manifold's own min_gap.
3. The flower is one body (every blade runs into the hub), and the upper ring's blades sit between
   the lower ring's (half-petal phase) in the top view.
4. A blade too narrow for its rim is refused.
5. Field regions (issue #190): a blade's field is its skin top inside the rim, and a lower blade's field
   leaves out what an upper blade covers in the top view.
6. Pavé per blade: every blade of a lotus ring carries stones; each seat sits inside its field (the rim's
   inner edge less half a stone), on the blade's normal, at ≥ the pavé pitch from its neighbours, clear of
   the centre's keep-out; the set flower is one body.
7. Centre: a prong-set round brilliant and n bezels on the hub, the bezels' base clear of the centre's
   prongs by CENTRE['prong_clear'].
8. fit_flower recovers a tilted, off-centre flower's axis, base and tip radius from surface samples with
   a band and a leaf in them.
9. Graded pavé (issue #223): the size field never grows from a blade's widest point toward either end, every
   stone is a ladder size (calibrated melee), the largest sit mid-blade and the smallest toward the ends, each
   stone is no larger than the field asks at its centre, and the girdles keep the pavé gap across sizes.
10. Leaf pavé (issue #223 item 3): two AI-like leaves (a lens slab with a raised midrib and melted bumps) and a
   stalk are segmented into two leaf fields (the stalk is too small); each leaf gets seats facing up, none on
   the midrib strip, every size a calibrated melee, at the pavé pitch; the bumps are cleared and each leaf
   stays one body.
11. Twin leaf (issue #223): a leaf on a band (a slab with a stalk into it) is copied as its mirror image
   across a plane ⟂ the finger axis, turned about the axis: the copy keeps the leaf's volume, its centroid
   lands where the mirror and the turn put it, its root sits in the band (band + twin is one body) and it
   clears the original.
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import math  # noqa: E402

import manifold3d as m3d  # noqa: E402
import trimesh  # noqa: E402

import petals as P  # noqa: E402
import seats  # noqa: E402
import surface_pave as sp  # noqa: E402


def leaf_check():
    import manifold3d as m3d
    def leaf(cx, cy, ang):
        L, W, T = 8.0, 4.4, 1.5
        cs = m3d.CrossSection([P.outline(L, W)])
        body = m3d.Manifold.extrude(cs, T).translate([-L / 2, 0, 0])
        rib = m3d.Manifold.cube([L - 2.0, 0.5, 0.35]).translate([-L / 2 + 1.0, -0.25, T - 0.05])
        bumps = [m3d.Manifold.sphere(0.4, 24).translate([x, y, T - 0.1])
                 for x in np.arange(-2.4, 2.5, 1.2) for y in (-1.0, 1.0)]
        m = m3d.Manifold.batch_boolean([body, rib] + bumps, m3d.OpType.Add)
        return m.rotate([0, 0, ang]).translate([cx, cy, 0])
    stalk = m3d.Manifold.cube([3.0, 0.8, 0.8]).translate([-1.5, 8.0, 0])
    # a stalk joined to the second leaf's base (a CB09 leaf with its stalk): it must not turn the midrib axis
    joined = m3d.Manifold.cube([4.0, 0.9, 1.0]).translate([3.0, -0.45, 0.3]).rotate([0, 0, -35]).translate([6, 0, 0])
    scene = m3d.Manifold.batch_boolean([leaf(-6, 0, 20), leaf(6, 0, -35), stalk, joined], m3d.OpType.Add)
    tm = seats.manifold_to_trimesh(scene)
    up = np.array([0, 0, 1.0])
    leaves = P.leaf_fields(tm, lambda p: np.ones(len(p), bool), up)
    assert len(leaves) == 2, [(f["area_mm2"], f["length_mm"]) for f in leaves]
    for f, ang in zip(sorted(leaves, key=lambda f: f["centre"][0]), (20, -35)):
        a = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0.0])
        assert abs(f["axis"] @ a) > math.cos(math.radians(4)), (f["axis"], ang)  # the midrib along the leaf (plain PCA: 5.3° off)
    sts, rows = P.pave_leaves(tm, leaves, up, 0.8)
    assert len(sts) == 2 and all(r["stones"] >= 8 for r in rows), rows
    for st, lf in zip(sts, leaves):
        o = np.array([fr[:3, 3] for fr in st.meta["seat_frames"]])
        nz = np.array([fr[2, 2] for fr in st.meta["seat_frames"]])
        assert (nz > 0.9).all(), nz
        assert st.meta["bead_d"] >= P.FIELD["bead_d"]  # 0.45: smaller beads leave sub-0.5 webs read as prongs
        side = np.cross(up, lf["axis"])
        d = np.asarray(st.meta["sizes"])
        assert (np.abs((o - lf["centre"]) @ side) > P.LEAF["midrib_half"]).all()  # none on the midrib
        assert all(np.isclose(seats.MELEE_MM, x).any() for x in d), d
        nn = np.array([fr[:3, 2] for fr in st.meta["seat_frames"]])
        assert len(sp.girdle_clashes(o, nn, d, seat_depth=0.0)) == 0  # the girdles keep the pavé gap, tilt and all
    out, _ = sp.apply(scene, sts)
    bodies = [b for b in out.decompose() if b.volume() > 1e-3]  # zero-volume boolean slivers aside (regen drops them)
    assert len(bodies) == 3, len(bodies)  # two leaves and the stalk, no chips left floating
    # the melted bumps are cleared: nothing stands above the seat tops by more than a bead
    top = max(float(np.max(np.array([fr[:3, 3] for fr in st.meta["seat_frames"]])[:, 2])) for st in sts)
    assert seats.manifold_to_trimesh(out).bounds[1][2] < top + 0.8 + 0.6, (seats.manifold_to_trimesh(out).bounds, top)
    return [r["stones"] for r in rows]


def main():
    # 1. one blade
    L_, W_ = 9.0, 4.2
    blade = P.petal_blade(L_, W_, cup=0.0, curl=0.0)
    tm = seats.manifold_to_trimesh(blade)
    assert tm.is_watertight and len(blade.decompose()) == 1
    lo, hi = tm.bounds
    # the rounded points (TIP_R) shorten the lens by a little at each end; the width is the asked one
    assert L_ - 1.0 < (hi[0] - lo[0]) <= L_ + 0.02 and abs((hi[1] - lo[1]) - W_) < 0.05, (lo, hi)
    # no point thinner than the rounding: the outline 0.15 inside each end is ≥ 2·TIP_R·0.8 wide
    v = np.asarray(tm.vertices)
    for end in (lo[0] + 0.15, hi[0] - 0.15):
        near = v[np.abs(v[:, 0] - end) < 0.05]
        assert np.ptp(near[:, 1]) > 0.35, (end, np.ptp(near[:, 1]))
    assert abs(hi[2] - (P.SKIN + P.RIM["proud"])) < 1e-6 and abs(lo[2]) < 1e-6, (lo, hi)
    ol = P.outline(L_, W_)
    area = 0.5 * abs(np.dot(ol[:, 0], np.roll(ol[:, 1], -1)) - np.dot(ol[:, 1], np.roll(ol[:, 0], -1)))
    assert area * P.SKIN < blade.volume() < area * (P.SKIN + P.RIM["proud"]), (area, blade.volume())
    # the field inside the rim stays at skin height: a point on the midrib, mid-length
    hits = tm.ray.intersects_location([[L_ / 2, 0, 5]], [[0, 0, -1]])[0]
    assert abs(hits[:, 2].max() - P.SKIN) < 1e-6, hits
    cupped = seats.manifold_to_trimesh(P.petal_blade(L_, W_, cup=0.5, curl=0.6))
    assert cupped.bounds[1][2] > hi[2] + 0.5  # the edges and the tip rise

    # 2. two rings at the same height collide; the stack separates them
    rings = [P.Ring(8, 9.0, 4.2, tilt_deg=10), P.Ring(8, 7.5, 3.8, tilt_deg=25, phase_deg=22.5)]
    hub_r = 2.2
    for r in rings:
        r.r0 = hub_r * 0.6
    g0 = P.ring_gap(P.ring_solid(rings[0]), P.ring_solid(rings[1]), hub_r)
    assert g0 < P.GAP_MIN, g0
    man, rep = P.flower(rings, hub_r=hub_r)
    up = rep["rings"][1]
    assert up["lift"] > 0 and up["gap"] >= P.GAP_MIN - 1e-6, rep
    g = P.ring_gap(P.ring_solid(rings[0]), P.ring_solid(rings[1]), hub_r)
    assert g >= P.GAP_MIN - 1e-6, g

    # 3. one body; the upper ring's blades between the lower ring's in the top view
    assert rep["bodies"] == 1 and seats.manifold_to_trimesh(man).is_watertight, rep
    def tip_angles(ring):
        pts = np.asarray(seats.manifold_to_trimesh(P.ring_solid(ring)).vertices)
        r = np.hypot(pts[:, 0], pts[:, 1])
        far = pts[r > np.percentile(r, 99.5)]
        return np.sort(np.round(np.degrees(np.arctan2(far[:, 1], far[:, 0])) % 360 / 22.5) * 22.5 % 360)
    a0, a1 = set(tip_angles(rings[0])), set(tip_angles(rings[1]))
    assert a0 and a1 and not (a0 & a1), (a0, a1)
    assert all(abs((a - 22.5) % 45) < 1e-6 for a in a1) and all(abs(a % 45) < 1e-6 for a in a0), (a0, a1)

    # 4. refuse a blade with no field
    try:
        P.petal_blade(4.0, 1.2)
        raise AssertionError("a 1.2 wide blade with a 0.5 rim was accepted")
    except ValueError:
        pass
    # 5. field regions: the lower blade's field stops where an upper blade covers it
    lotus = [P.Ring(5, 7.8, 3.6, tilt_deg=10, phase_deg=36, rim_w=0.3), P.Ring(5, 7.4, 3.5, tilt_deg=12, rim_w=0.3)]
    lay = P.centre_layout(2.3, 1.3)
    hub2 = lay["hub_r"]
    fman, frep = P.flower(lotus, hub_r=hub2, flush=True)
    ftm = seats.manifold_to_trimesh(fman)
    pts = np.asarray(ftm.sample(200_000, return_index=False))
    n_field = {}
    for i in (0, 1):
        f = P.field_predicate(lotus, i, 0, hub2, 1.0)(pts)
        q = P._local(P.blade_matrix(lotus[i], 0), pts[f])
        assert len(q) > 100, (i, len(q))
        hw = P.half_width(lotus[i], q[:, 0])
        assert (np.abs(q[:, 1]) <= hw - lotus[i].rim_w + 1e-6).all() and (q[:, 0] > 0).all()
        assert (np.abs(q[:, 2] - P.field_top(lotus[i], q[:, 0], q[:, 1])) < P.FIELD["band"]).all()
        n_field[i] = int(f.sum())
    assert not P.covered(lotus, 0, pts[P.field_predicate(lotus, 0, 0, hub2, 1.0)(pts)], 0.5 + P.FIELD["cover_margin"]).any()
    assert n_field[0] < n_field[1], n_field  # the back petal shows only its outer half

    # 6. pavé per blade on one lotus ring (the second ring is covered by the same code path; one keeps CI short)
    one = [P.Ring(5, 7.4, 3.5, tilt_deg=12, rim_w=0.3)]
    oman, orep = P.flower(one, hub_r=hub2, flush=True)
    ko = P.centre_keep_out(lay, 5, 36.0)
    D = 1.0
    sts, rows = P.pave_blades(seats.manifold_to_trimesh(oman), one, hub2, D, keep_out=ko)
    assert len(rows) == 5 and all(r["stones"] >= 5 for r in rows), rows
    for k, st in enumerate(sts):
        M = P.blade_matrix(one[0], k)
        sizes = np.asarray(st.meta["sizes"])
        o = np.array([f[:3, 3] for f in st.meta["seat_frames"]])
        z = np.array([f[:3, 2] for f in st.meta["seat_frames"]])
        q = P._local(M, o)
        assert (np.abs(q[:, 1]) <= P.half_width(one[0], q[:, 0]) - one[0].rim_w - sizes / 2 + 0.05).all(), k
        assert (z @ M[:3, 2] > math.cos(math.radians(30))).all(), k
        d = np.linalg.norm(o[:, None] - o[None], axis=2) + np.eye(len(o)) * 9
        assert (d >= (sizes[:, None] + sizes[None]) / 2 + 0.05 - 0.02).all(), k
        for cx, cy, r in ko:
            assert (np.hypot(o[:, 0] - cx, o[:, 1] - cy) > r + sizes / 2 - 1e-6).all(), k

    # 7. the centre on the hub's top: a claw-set round brilliant and five bezels
    top = np.eye(4)
    top[2, 3] = orep["hub_top"]
    cs, crep = P.centre_settings(top, 2.3, 1.3, 5, 36.0)
    assert len(cs) == 6 and cs[0].kind == "prong" and all(c.kind == "collet" for c in cs[1:]), [c.kind for c in cs]
    bz = np.array([f for f in crep["bezel_frames"]])[:, :3, 3]
    assert np.allclose(np.hypot(bz[:, 0], bz[:, 1]), crep["bezel_ring_r"])
    assert crep["bezel_ring_r"] - crep["bezel_od"] / 2 - crep["head_r"] >= P.CENTRE["prong_clear"] - 1e-9, crep
    sunk = P.centre_settings(top, 2.3, 1.3, 5, 36.0, bezel_sink=1.0)[1]
    assert np.allclose(np.array(sunk["bezel_frames"])[:, 2, 3], orep["hub_top"] - 1.0), sunk["bezel_frames"]
    set_man, chips = sp.apply(oman, sts + cs)
    assert len([b for b in set_man.decompose() if b.volume() > 1e-3]) == 1, chips
    n_stones = sum(len(s.stones) for s in sts + cs)
    assert n_stones == sum(r["stones"] for r in rows) + 6, n_stones

    # 8. fit_flower: a flower tilted 15° and shifted, on a band, with a leaf hanging below it
    ring_r, band_outer = 8.5, 10.0
    band = trimesh.creation.annulus(ring_r, band_outer, height=3.0)  # bore axis z
    T = np.eye(4)
    a = math.radians(15)
    T[:3, :3] = [[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]  # z → tilted up
    up_to_y = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1.0]])  # flower z → ring y
    base = np.array([1.0, band_outer + 1.0, 0.8])
    F = up_to_y @ T
    F[:3, 3] = base
    fl = seats.manifold_to_trimesh(fman).copy()
    fl.apply_transform(F)
    leaf = trimesh.creation.icosphere(3, 1.0).apply_scale([4.0, 1.0, 2.0]).apply_translation([-11, 6, 0])
    scene = trimesh.util.concatenate([band, fl, leaf])
    fit = P.fit_flower(np.asarray(scene.sample(300_000, return_index=False)), band_outer)
    want = F[:3, 2]
    ang = math.degrees(math.acos(min(1.0, float(fit["axis"] @ want))))
    assert ang < 3.0, (ang, fit["axis"], want)
    tip = float(np.max(np.hypot(*np.asarray(fman.to_mesh().vert_properties)[:, :2].T)))
    assert abs(fit["R"] - tip) < 0.6, (fit["R"], tip)
    off = fit["base"] - base
    assert np.linalg.norm(off - (off @ want) * want) < 0.6 and abs(off @ want) < 0.8, (fit["base"], base)
    Tf = P.flower_frame(fit)
    assert abs(Tf[:3, 2] @ Tf[:3, 0]) < 1e-9 and abs(np.linalg.det(Tf[:3, :3]) - 1) < 1e-9

    # 9. graded pavé on one blade of the lotus ring: the size field, then the stones it lays
    lad = [0.8, 1.0, 1.2]
    fn = P.graded_size(one[0], 0, lad)
    M0 = P.blade_matrix(one[0], 0)
    xs = np.linspace(0, one[0].length, 200)
    sz = fn(np.c_[xs, np.zeros_like(xs), np.zeros_like(xs), np.ones_like(xs)] @ M0.T[:, :3])
    imax = int(np.argmax(sz))
    assert (np.diff(sz[:imax + 1]) >= 0).all() and (np.diff(sz[imax:]) <= 0).all(), sz
    assert sz.max() == 1.2 and sz.min() == 0.8, (sz.min(), sz.max())
    try:
        P.graded_size(one[0], 0, [0.85, 1.0])
        raise AssertionError("an uncalibrated ladder size was accepted")
    except ValueError:
        pass
    reg = sp.SurfaceRegion(seats.manifold_to_trimesh(oman), P.field_predicate(one, 0, 0, hub2, lad[0], ko),
                           spacing=0.06, smooth=0.8, outward=M0[:3, 2])
    gst = sp.surface_pave(reg, lad[-1], skin=one[0].skin, seat_depth=0.0, clearance=P.FIELD["clearance"],
                          seed_dir=M0[:3, 0], margin=lad[-1] / 2 + P.FIELD["edge_add"], bead_d=P.FIELD["bead_d"],
                          size_at=fn)
    gs = np.asarray(gst.meta["sizes"])
    go = np.array([f[:3, 3] for f in gst.meta["seat_frames"]])
    gx = P._local(M0, go)[:, 0]
    assert len(gs) >= 5 and set(gs.tolist()) <= set(lad) and len(set(gs.tolist())) >= 2, gs
    assert all(np.isclose(seats.MELEE_MM, d).any() for d in gs)
    assert (gs <= fn(go) + 1e-9).all(), (gs, fn(go))
    mid = gx[gs == gs.max()].mean()
    assert abs(mid - xs[sz == sz.max()].mean()) < 1.0, (mid, gx, gs)  # the largest sit mid-blade
    assert gs[np.argmax(gx)] == gs.min(), (gx, gs)  # the tip stone is the smallest
    gd = np.linalg.norm(go[:, None] - go[None], axis=2) + np.eye(len(go)) * 9
    assert (gd >= (gs[:, None] + gs[None]) / 2 + 0.05 - 0.02).all(), gd
    assert min(gst.meta["beads_per_stone"]) >= 2, gst.meta["beads_per_stone"]

    leaf_stones = leaf_check()
    tw = twin_check()
    print("test_petals OK", {"leaf_stones": leaf_stones, "twin": tw, "graded_sizes": {f"{d:g}": int((gs == d).sum()) for d in sorted(set(gs.tolist()))},"pave_stones": [r["stones"] for r in rows], "fields": n_field,
                             "fit_axis_err_deg": round(ang, 2), "fit_R": round(fit["R"], 2), "tip": round(tip, 2),"gap_before": round(g0, 3), "gap_after": round(g, 3), "lift": up["lift"],
                             "volume_mm3": rep["volume_mm3"], "genus": rep["genus"],
                             "blade_mm3": round(blade.volume(), 2), "field_mm2": round(float(area), 2)})


def twin_check():
    """Item 11: the twin of a leaf on a band."""
    band = m3d.Manifold.cylinder(4.0, 8.5, 8.5, 192).translate([0, 0, -2.0]) - \
        m3d.Manifold.cylinder(6.0, 6.5, 6.5, 192).translate([0, 0, -3.0])
    leaf = m3d.Manifold.sphere(1.0, 48).scale([1.0, 1.0, 3.5]).translate([-10.0, 1.0, 3.5])
    stalk = m3d.Manifold.cylinder(3.0, 0.5, 0.5, 32).rotate([0, 90, 0]).translate([-10.0, 1.0, 1.0])
    host = band + leaf + stalk
    tw = P.twin_leaf(host, [-10.0, 1.0, 3.5], 7.0, 8.5, turn_deg=-40.0, mirror_z=0.0)
    src = (host ^ m3d.Manifold.sphere(3.5 + P.TWIN["grab_add"], 64).translate([-10.0, 1.0, 3.5])) - \
        m3d.Manifold.cylinder(200, 8.5 - P.TWIN["sink"], 8.5 - P.TWIN["sink"], 192).translate([0, 0, -100])
    assert abs(tw.volume() - src.volume()) < 1e-3 * src.volume(), (tw.volume(), src.volume())
    a = math.radians(-40.0)
    Rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.0]])
    want = Rz @ (np.asarray(src.to_mesh().vert_properties)[:, :3].mean(0) * [1, 1, -1])
    got = np.asarray(tw.to_mesh().vert_properties)[:, :3].mean(0)
    assert np.linalg.norm(got - want) < 1e-4, (got, want)  # float32 vertices
    one = band + tw
    assert len(one.decompose()) == 1, "the twin's root does not reach the band"
    assert (one ^ band).volume() < band.volume() + 1e-6 and (tw ^ leaf).volume() < 1e-9
    assert tw.min_gap(leaf, 1.0) > 0.3, tw.min_gap(leaf, 1.0)
    return {"volume_mm3": round(tw.volume(), 2), "centroid": np.round(got, 2).tolist()}


if __name__ == "__main__":
    main()
