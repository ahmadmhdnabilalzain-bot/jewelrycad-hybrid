"""Self-check for engine/lighten.py (offline, synthetic): a thick signet ring, a thin plain band, a flat pendant
and a solid link. Checks that the visible design is untouched, the ring size and sizing segment are kept, walls
follow the karat floors, nothing sealed is left, and solid-where-designers-make-it-solid holds."""

import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_check
import lighten as L

R_IN = 8.65  # US 7
PITCH = 0.12


def signet() -> m3d.Manifold:
    """Band 1.8 thick × 6 wide + a 10 × 3.5 head block on top (+y): a solid signet like a raw Tripo mass."""
    outer = m3d.Manifold.cylinder(6, R_IN + 1.8, R_IN + 1.8, 256).translate([0, 0, -3])
    head = m3d.Manifold.cube([10, 4.0, 6]).translate([-5, R_IN + 0.6, -3])
    bore = m3d.Manifold.cylinder(10, R_IN, R_IN, 256).translate([0, 0, -5])
    return (outer + head) - bore


def thin_band() -> m3d.Manifold:
    outer = m3d.Manifold.cylinder(2.5, R_IN + 1.2, R_IN + 1.2, 256).translate([0, 0, -1.25])
    return outer - m3d.Manifold.cylinder(6, R_IN, R_IN, 256).translate([0, 0, -3])


def pendant() -> m3d.Manifold:
    """A 16 × 12 × 3.5 slab with a raised dome on the front (+z); the back (−z) is flat."""
    slab = m3d.Manifold.cube([16, 12, 3.5]).translate([-8, -6, -1.75])
    dome = m3d.Manifold.sphere(4.0, 64).scale([1, 1, 0.35]).translate([0, 0, 1.75])
    return slab + dome


def link() -> m3d.Manifold:
    """A solid bar link 14 × 6 × 3.6 with a 8 × 2 slot (a heavy curb-type link)."""
    bar = m3d.Manifold.cube([14, 6, 3.6]).translate([-7, -3, -1.8])
    slot = m3d.Manifold.cube([8, 2, 6]).translate([-4, -1, -3])
    return bar - slot


def inside(man: m3d.Manifold, pts: np.ndarray) -> np.ndarray:
    tm = L.to_trimesh(man)
    return tm.contains(pts)


def visible_probe(f: L.Field, depth: float, n: int = 3000) -> np.ndarray:
    """Points `depth` under the visible faces (inward along the face normal)."""
    tm = f.mesh
    vis = ~f.concealed
    idx = np.flatnonzero(vis)
    rng = np.random.default_rng(0)
    pick = rng.choice(idx, size=min(n, len(idx)), p=tm.area_faces[idx] / tm.area_faces[idx].sum())
    return tm.triangles_center[pick] - depth * tm.face_normals[pick]


def wedge_volume(man: m3d.Manifold, half_deg: float) -> float:
    """Volume within ±half_deg of the bottom (−y) of the ring."""
    r = 30.0
    a = math.radians(half_deg)
    pts = [(0, 0), (r * math.sin(-a), -r * math.cos(a)), (0, -r), (r * math.sin(a), -r * math.cos(a))]
    wedge = m3d.Manifold.extrude(m3d.CrossSection([pts]), 20).translate([0, 0, -10])
    return (man ^ wedge).volume()


def test_signet():
    ring = signet()
    f = L.prepare(ring, "ring", pitch=PITCH)
    assert f.frame.kind == "ring", f.frame
    assert abs(f.frame.radius - R_IN) < 0.15, f.frame.radius
    assert f.frame.up[1] > 0.95, f.frame.up  # head on +y
    res = {k: L.lighten(f, "open_back", k, "lightest") for k in ("14k", "18k", "22k")}
    rec = L.lighten(f, "open_back", "18k", "recommended")
    v_in = ring.volume()
    for k, r in res.items():
        assert r.checks["passed"], (k, r.checks)
        assert r.checks["sealed_voids"] <= 0
        assert r.checks["bodies_out"] == 1
    # the head mass is scooped: real savings; soft 22k keeps thicker walls; 14k keeps the 18k floor
    assert res["18k"].volume_mm3 < 0.85 * v_in, res["18k"].summary()
    assert res["14k"].volume_mm3 <= res["18k"].volume_mm3 < res["22k"].volume_mm3 < v_in  # 14k = 18k floors
    # recommended = designer-standard back hollow under the head only; never lighter than the lightest
    assert res["18k"].volume_mm3 <= rec.volume_mm3 < v_in, rec.summary()
    # visible design unchanged: metal is still there 0.9 × wall under every visible face
    for k, r in res.items():
        wall = L.KARAT_FLOORS[k]["wall"]
        probe = visible_probe(f, 0.9 * min(wall, L.KARAT_FLOORS[k]["rail"]))
        ok = inside(r.manifold, probe)
        assert ok.mean() > 0.995, (k, ok.mean())
    # the new walls measured off the cavity respect the floor
    assert res["18k"].checks["min_wall_mm"] >= L.KARAT_FLOORS["18k"]["wall"] - PITCH / 2, res["18k"].checks
    # ring size kept: nothing inside the bore, and metal still meets the bore all round (rails)
    tm = L.to_trimesh(res["18k"].manifold)
    rr = np.linalg.norm(tm.vertices[:, :2], axis=1)
    assert rr.min() > R_IN - 0.01, rr.min()
    ang = np.radians(np.arange(0, 360, 5))
    for z in (-2.6, 2.6):  # near both edges of the band: the rails
        p = np.stack([(R_IN + 0.05) * np.cos(ang), (R_IN + 0.05) * np.sin(ang), np.full_like(ang, z)], 1)
        assert inside(res["18k"].manifold, p).all(), "rail broken: the ring size would change"
    # solid sizing segment at the bottom untouched
    assert abs(wedge_volume(res["14k"].manifold, 25) - wedge_volume(ring, 25)) < 0.01
    # open toward the finger: line of sight from the cavity floor straight to the bore
    removed = ring - res["18k"].manifold
    assert removed.volume() > 0.1 * v_in
    print(f"signet: in {v_in:.0f} mm³ · rec {rec.volume_mm3:.0f} · lightest 14k {res['14k'].volume_mm3:.0f} "
          f"18k {res['18k'].volume_mm3:.0f} 22k {res['22k'].volume_mm3:.0f}")


def test_thin_band_stays_solid():
    band = thin_band()
    f = L.prepare(band, "ring", pitch=PITCH)
    v = band.volume()
    out = L.versions(band, "18k", "ring", field_=f)
    assert abs(out["recommended"].volume_mm3 - v) < 1e-6, out["recommended"].summary()
    assert abs(out["lightest"].volume_mm3 - v) < 1e-6, out["lightest"].summary()
    assert out["lightest"].checks["refused"] == ["open_back takes out 0.0 %"], out["lightest"].checks
    print(f"thin band 1.2 thick: unchanged in both versions ({v:.0f} mm³)")


def test_a_refused_candidate_says_what_failed():
    checks = {"manifold": True, "min_wall_mm": 0.41, "visible_unchanged": False, "bodies_in": 1, "bodies_out": 2,
              "sealed_voids": 0, "specks_ok": True, "passed": False, "would_save_pct": 12.5}
    r = L.LightenResult("open_back", "18k", "lightest", None, 10.0, 10.0, {"wall": 0.6, "rail": 1.0,
                                                                           "specks_dropped_mm3": 0.0}, checks)
    assert L._why_not(r) == ("open_back would take out 12.5 %, but 0.41 mm left under a visible face, 0.6 needed, "
                             "it falls into 2 bodies, not 1"), L._why_not(r)


def test_pendant_open_back():
    p = pendant()
    f = L.prepare(p, "pendant", pitch=PITCH)
    assert f.frame.kind == "flat" and f.frame.axis[2] < -0.95, f.frame.axis  # the flat back faces −z
    r = L.lighten(f, "open_back", "18k", "lightest")
    assert r.checks["passed"], r.checks
    assert r.volume_mm3 < 0.8 * p.volume(), r.summary()
    probe = visible_probe(f, 0.9 * L.KARAT_FLOORS["18k"]["wall"])
    assert inside(r.manifold, probe).mean() > 0.995
    # the front (+z) silhouette and top surface are unchanged: every removed point is on the back side
    removed = L.to_trimesh(p - r.manifold)
    assert removed.vertices[:, 2].max() < 1.75 + 0.35 * 4.0 - 0.6, removed.vertices[:, 2].max()
    print(f"pendant: {p.volume():.0f} → {r.volume_mm3:.0f} mm³ (open back)")


def test_link_hollow_vented():
    lk = link()
    f = L.prepare(lk, "bracelet", pitch=0.08)
    assert L.default_strategies(f, "bracelet", "bracelet.curb_link")[0] == "hollow_vented"
    r = L.lighten(f, "hollow_vented", "14k", "lightest")
    assert r.checks["passed"], r.checks
    assert r.params["vents"] >= 2, r.params
    assert all(part.volume() > 0 for part in r.manifold.decompose()), "sealed void left"
    assert r.volume_mm3 < 0.97 * lk.volume(), r.summary()  # narrow 2 mm side bars: only the ends hollow
    probe = visible_probe(f, 0.9 * L.KARAT_FLOORS["14k"]["wall"])
    assert inside(r.manifold, probe).mean() > 0.995
    # the link is too narrow for 1.6 windows: openwork back must cut nothing rather than seal a hollow
    w = L.lighten(f, "openwork_back", "14k", "lightest")
    assert w.params["windows"] == 0 and abs(w.volume_mm3 - lk.volume()) < 1e-6, w.summary()
    print(f"link: {lk.volume():.0f} → hollow vented {r.volume_mm3:.0f} mm³ ({r.params['vents']} vents)")


def test_engine_vents_are_2mm_or_the_back_is_open():
    """CS-14: two vents of 2.5 mm or more (resin.cupping.drain), and where they do not fit an open back, never smaller."""
    for man, kind, pitch in ((pendant(), "pendant", PITCH), (link(), "bracelet", 0.08)):
        f = L.prepare(man, kind, pitch=pitch)
        r = L.lighten(f, "hollow_vented", "14k", "lightest")
        assert r.params["vent_d"] is None or r.params["vent_d"] >= 2.5, r.params
        assert final_check.check_drain(L.to_trimesh(r.manifold)).status != "fail", r.params


def test_the_back_is_opened_first_and_vents_only_where_it_cannot_be():
    """The designer opens the back and never seals (vs.weight_reduction, 7 of 7 files); vents are the second choice,
    2.5 mm in a printed cavity (resin.cupping.drain)."""
    f = L.prepare(pendant(), "pendant", pitch=PITCH)
    r = L.lighten(f, "hollow_vented", "14k", "lightest")
    assert r.params["open_backs"] >= 1, r.params
    assert r.params["vents"] - r.params["open_backs"] == 0, ("this hidden back opens: nothing to drill", r.params)
    assert L.RULES["vent_d"] >= 2.5


def test_pendant_openwork_back():
    p = pendant()
    f = L.prepare(p, "pendant", pitch=PITCH)
    w = L.lighten(f, "openwork_back", "18k", "lightest")
    assert w.checks["passed"], w.checks
    assert w.params["windows"] >= 2, w.params
    assert all(part.volume() > 0 for part in w.manifold.decompose()), "sealed void left"
    assert w.volume_mm3 < 0.9 * p.volume()
    probe = visible_probe(f, 0.9 * L.KARAT_FLOORS["18k"]["wall"])
    assert inside(w.manifold, probe).mean() > 0.995
    print(f"pendant: openwork back {w.volume_mm3:.0f} mm³ ({w.params['windows']} windows in the back liner)")


def test_sealed_void_detected():
    box = m3d.Manifold.cube([10, 10, 10]) - m3d.Manifold.cube([4, 4, 4]).translate([3, 3, 3])
    v = L.castability_verdict(box)
    assert not v["passed"] and v["checks"]["print"] == "fail", v
    vin = {"verdict": "warn", "checks": {"print": "pass"}}
    assert L.castability_regression(vin, v)  # a new failure is a regression
    assert not L.castability_regression(v, v)  # an input that already fails the same check is not


def test_deep_slab_mouth_square():
    """#251: a deep AI-style slab (H5's butterfly is 16 mm deep). The recommended scoop's opening used to round the
    cavity rim at the back face and leave a 0.1 mm knife-edge fillet all around the mouth, which castability FAILs
    as a web on H5, so the recommended version fell back to the solid metal. The mouth is now square."""
    slab = m3d.Manifold.cube([20, 16, 10]).translate([-10, -8, -5]) + \
        m3d.Manifold.sphere(5.0, 64).scale([1, 1, 0.3]).translate([0, 0, 5])
    f = L.prepare(slab, "pendant", pitch=PITCH)
    assert f.frame.axis[2] < -0.95, f.frame.axis  # the flat back faces −z
    r = L.lighten(f, "open_back", "18k", "recommended")
    assert r.checks["passed"] and r.saved_frac > 0.5, r.summary()
    v = L.castability_verdict(r.manifold, None, "18k")
    assert v["checks"]["thickness"] == "pass" and v["checks"]["print"] == "pass", v  # before: warn, rim 0.11 mm
    # the cavity walls run straight out to the back face: the mouth, 0.15 mm inside the face, is as wide as the
    # channel at mid-depth (an opening-rounded rim narrows it and leaves the knife edge)
    tm = L.to_trimesh(r.manifold)

    def channel_width(z):
        loops = sorted(tm.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]).discrete, key=lambda e: -np.ptp(e[:, 0]))
        assert len(loops) == 2, (z, len(loops))  # the outline and the cavity
        return float(np.ptp(loops[1][:, 0]))
    mouth, mid = channel_width(-4.85), channel_width(-2.0)
    assert mouth >= mid - 0.1, (mouth, mid)
    print(f"deep slab: recommended saves {100 * r.saved_frac:.0f} %, mouth {mouth:.2f} / mid {mid:.2f} mm, castability {v['verdict']}")


def test_versions_castability():
    """versions(): both deliverables go through engine/castability.py and never regress; no new windows on a
    closed design."""
    ring = signet()
    f = L.prepare(ring, "ring", pitch=PITCH)
    assert "openwork_back" not in L.default_strategies(f, "ring", "ring.signet")
    assert "openwork_back" in L.default_strategies(f, "ring", "ring.dome.lattice", openwork=True)
    assert L.has_openwork({"piece": {"type": "ring.cocktail"}, "techniques": ["filigree.wire"]})
    assert not L.has_openwork({"piece": {"type": "ring.signet"}, "techniques": [], "openwork": False})
    out = L.versions(ring, "22k", "ring", "ring.signet", field_=f)
    for v in ("recommended", "lightest"):
        c = out[v].checks["castability"]
        assert c["source"] == "engine/castability.py" and not c["regression"], (v, c)
    assert out["lightest"].volume_mm3 < out["recommended"].volume_mm3 < ring.volume()
    print(f"versions 22k signet: rec {out['recommended'].volume_mm3:.0f} ({out['recommended'].checks['castability']['verdict']})"
          f" · lightest {out['lightest'].volume_mm3:.0f} ({out['lightest'].checks['castability']['verdict']})")


def test_surface_points_thinning():
    """A long thin triangle (the rails of a 197 mm bracelet) is thinned to one sample per spacing/2 cell, and the
    thinned points still cover it at ≤ spacing."""
    tri = np.array([[[0, 0, 0], [100, 0, 0], [0, 0.2, 0]]], float)
    full = L._surface_points(tri, 0.05)
    thin = L._surface_points(tri, 0.05, max_points=1000)
    assert len(thin) < len(full) / 10, (len(full), len(thin))
    from scipy.spatial import cKDTree
    d, _ = cKDTree(thin).query(full)
    assert d.max() <= 0.05, d.max()


def _cavity_as_first_written(mask: np.ndarray, f: L.Field) -> m3d.Manifold:
    """`L._to_manifold` with its distance read by a Python function, as it was until December 2026."""
    from scipy import ndimage
    idx = np.argwhere(mask)
    lo = np.maximum(idx.min(0) - 4, 0)
    sub = mask[tuple(slice(a, b) for a, b in zip(lo, np.minimum(idx.max(0) + 5, mask.shape)))]
    sd = ndimage.distance_transform_edt(sub) - ndimage.distance_transform_edt(~sub)
    sd = ndimage.gaussian_filter(np.where(sd > 0, sd - 0.5, sd + 0.5), L.RULES["smooth_vox"], mode="nearest") * f.pitch
    p = f.pitch
    sd = np.pad(np.clip(sd, -3 * p, 3 * p), 1, constant_values=-3 * p)
    o = f.origin + (lo - 1) * p

    def distance(*at):
        q = [(a - b) / p for a, b in zip(at, o)]
        i, j, k = (int(v) for v in q)
        if min(i, j, k) < 0 or i >= sd.shape[0] - 1 or j >= sd.shape[1] - 1 or k >= sd.shape[2] - 1:
            return -3 * p
        a, b, c = q[0] - i, q[1] - j, q[2] - k
        near, far = ((sd[i, j, z] * (1 - a) + sd[i + 1, j, z] * a) * (1 - b)
                     + (sd[i, j + 1, z] * (1 - a) + sd[i + 1, j + 1, z] * a) * b for z in (k, k + 1))
        return near * (1 - c) + far * c
    return m3d.Manifold.level_set(distance, [*(o + 0.5 * p), *(o + (np.array(sd.shape) - 1.5) * p)],
                                  p * L.RULES["level_set_frac"])


def test_cavity_is_not_read_point_by_point_in_python():
    """The level set of a scoop asks for millions of points. None of them may run Python code (it was 192 of the 211 s that
    `lighten` took on a ring), and the cavity is the same to the last bit."""
    f = L.prepare(pendant(), "pendant", pitch=0.25)
    mask = L.open_back_mask(f, 0.6, 1.0, 0.5)
    assert mask.sum() > 1000, mask.sum()
    L._to_manifold(mask, f)                                   # compiled here, which is not what is counted
    calls = [0]

    def count(_frame, event, _arg):
        calls[0] += event == "call"
    sys.setprofile(count)
    try:
        cavity = L._to_manifold(mask, f)
    finally:
        sys.setprofile(None)
    assert calls[0] < mask.sum(), f"{calls[0]} Python calls for a cavity of {mask.sum()} voxels"
    new, old = cavity.to_mesh(), _cavity_as_first_written(mask, f).to_mesh()
    assert np.array_equal(new.vert_properties, old.vert_properties) and np.array_equal(new.tri_verts, old.tri_verts)


def test_rules():
    for k in L.KARATS:
        assert 0.6 <= L.KARAT_FLOORS[k]["wall"] <= 1.2  # brief: wall about 0.6–1.2 by karat
        assert L.RECOMMENDED[k]["wall"] > L.KARAT_FLOORS[k]["wall"]
    walls = [L.KARAT_FLOORS[k]["wall"] for k in ("14k", "18k", "21k", "22k")]
    assert walls == sorted(walls) and walls[0] == walls[1]  # softer gold, thicker walls; 14k keeps the 18k floor
    assert L.KARAT_FLOORS["22k"]["wall"] >= 1.36 * L.KARAT_FLOORS["18k"]["wall"] - 1e-9  # engine/karat.py flat ×1.36
    assert L.shank_floor("18k", "fashion")["thickness"] >= 1.0  # CONVENTIONS §4: shank ≥ 1.0
    # karat floors are engine/karat.py's (engine_defaults.yaml), never below the 18k designer values
    assert L.KARAT_FLOORS["22k"]["rail"] == L._karat.part_minimum("shank_fashion", 22)
    assert L.KARAT_FLOORS["18k"] == L.KARAT_FLOORS["14k"] == {"wall": 0.6, "rail": 1.0}
    assert L.shank_floor("22k", "classic")["thickness"] == 2.35  # gold_production by_karat


if __name__ == "__main__":
    test_rules()
    test_surface_points_thinning()
    test_cavity_is_not_read_point_by_point_in_python()
    test_sealed_void_detected()
    test_signet()
    test_thin_band_stays_solid()
    test_a_refused_candidate_says_what_failed()
    test_pendant_open_back()
    test_deep_slab_mouth_square()
    test_pendant_openwork_back()
    test_link_hollow_vented()
    test_engine_vents_are_2mm_or_the_back_is_open()
    test_the_back_is_opened_first_and_vents_only_where_it_cannot_be()
    test_versions_castability()
    print("test_lighten: all passed")
