"""Self-check for engine/sculpt.py (offline, synthetic): a solid figure on a ring, an open bypass figure ring and
a solid pendant lump. Checks the figure frame (closed and open bores, the plain back), the wall under every visible
face, the solid sizing segment, the vents of reverse-hollowed cores (nothing sealed), and the castability gate of
both versions."""

import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lighten as L
import sculpt as S

R_IN = 8.65  # US 7
PITCH = 0.12


def figure_ring(gap_deg: float = 0.0) -> m3d.Manifold:
    """A 2.2 thick × 5 wide band with a solid 'animal head' (ellipsoid 12 × 8 × 9) on top (+y). gap_deg > 0 opens
    the band at the top-right like a bypass ring (the head end overlaps nothing)."""
    band = m3d.Manifold.cylinder(5, R_IN + 2.2, R_IN + 2.2, 256).translate([0, 0, -2.5])
    head = m3d.Manifold.sphere(1.0, 96).scale([6.0, 4.0, 4.5]).translate([0, R_IN + 3.6, 0])
    ring = (band + head) - m3d.Manifold.cylinder(30, R_IN, R_IN, 256).translate([0, 0, -15])
    if gap_deg:
        a0, a1 = math.radians(20), math.radians(20 + gap_deg)
        r = 30.0
        pts = [(0, 0), (r * math.cos(a0), r * math.sin(a0)), (r * math.cos(a1), r * math.sin(a1))]
        ring = ring - m3d.Manifold.extrude(m3d.CrossSection([pts]), 20).translate([0, 0, -10])
    return ring


def pendant_lump() -> m3d.Manifold:
    """A sculpted lump 14 × 18 × 9: a flat plain back (−z) and a bumpy front (+z) with 'eyes' and a 'nose'."""
    body = m3d.Manifold.sphere(1.0, 96).scale([7, 9, 6]) ^ m3d.Manifold.cube([20, 24, 12]).translate([-10, -12, -3])
    for x, y, r in ((-2.5, 2.5, 1.2), (2.5, 2.5, 1.2), (0, -1.0, 1.5), (-4, -4, 0.8), (4, -4, 0.8)):
        z = 6 * math.sqrt(max(0.0, 1 - (x / 7) ** 2 - (y / 9) ** 2))
        body = body + m3d.Manifold.sphere(r, 32).translate([x, y, z - 0.3])
    return body


def inside(man: m3d.Manifold, pts: np.ndarray) -> np.ndarray:
    tm = L.to_trimesh(man)  # trimesh's ray test without embree is memory-hungry on fine meshes: small chunks
    return np.concatenate([tm.contains(c) for c in np.array_split(pts, max(1, len(pts) // 100))])


def visible_probe(f: L.Field, depth: float, n: int = 3000) -> np.ndarray:
    tm = f.mesh
    idx = np.flatnonzero(~f.concealed)
    rng = np.random.default_rng(0)
    pick = rng.choice(idx, size=min(n, len(idx)), p=tm.area_faces[idx] / tm.area_faces[idx].sum())
    return tm.triangles_center[pick] - depth * tm.face_normals[pick]


def bottom_wedge(man: m3d.Manifold, half_deg: float) -> float:
    r, a = 40.0, math.radians(half_deg)
    pts = [(0, 0), (r * math.sin(-a), -r * math.cos(a)), (0, -r), (r * math.sin(a), -r * math.cos(a))]
    return (man ^ m3d.Manifold.extrude(m3d.CrossSection([pts]), 30).translate([0, 0, -15])).volume()


def test_rules():
    assert S.floors("18k")["wall"] == 0.8 and S.floors("18k", "lightest_thick")["wall"] == 1.0
    assert S.floors("18k", "recommended")["wall"] == 1.2  # the dragon pair's 1.0–1.2 roof
    w = [S.floors(k)["wall"] for k in ("14k", "18k", "21k", "22k")]
    assert w == sorted(w) and w[0] == w[1] and w[3] > w[1]  # soft 21k/22k: thicker walls (engine/karat.py)
    assert S.RULES["vent_d"] >= 0.8  # CONVENTIONS §4 resin floor
    assert 90 <= S.RULES["sizing_arc_deg"] <= 110  # mermaid ≈ 100°, panther ≈ 110°
    assert S.is_figurative({"piece": {"type": "ring.figurative"}, "motifs": ["panther"]})
    assert not S.is_figurative({"piece": {"type": "ring.solitaire"}, "motifs": []})


def test_frames():
    for gap in (0.0, 40.0):
        ring = figure_ring(gap)
        fr = S.figure_frame(L.to_trimesh(ring), "ring")
        assert fr.kind == "ring", (gap, fr)
        assert abs(fr.radius - R_IN) < 0.3, (gap, fr.radius)
        assert abs(fr.axis[2]) > 0.999 and fr.up[1] > 0.9, (gap, fr.axis, fr.up)
    fr = S.figure_frame(L.to_trimesh(pendant_lump()), "pendant")
    assert fr.kind == "flat" and fr.axis[2] < -0.95, fr.axis  # the plain flat back faces −z
    print("frames: closed bore, open bypass bore (40° gap) and the pendant's plain back found")


def test_figure_ring():
    ring = figure_ring()
    v_in = ring.volume()
    f = S.figure_field(ring, "ring")
    res = S.figure_versions(ring, "18k", "ring", field_=f)
    light, rec = res["lightest"], res["recommended"]
    for name, r in res.items():
        assert r.strategy == "sculpt", (name, r.checks.get("ladder"))
        g = r.checks
        assert g["passed"] and g["sealed_voids"] <= 0 and g["bodies_out"] == 1, (name, g)
        c = g["castability"]
        assert c["source"] == "engine/castability.py" and c["verdict"] != "fail", (name, c)
        assert c["checks"]["flow"] != "fail" and not c["sealed_cavities"], (name, c)
    assert light.volume_mm3 <= 0.75 * v_in, light.summary()  # the solid head is scooped: ≥ 25 %
    assert light.volume_mm3 < rec.volume_mm3 < v_in
    # the visible figure is untouched: metal 0.9 × wall under every visible face
    probe = visible_probe(f, 0.9 * light.params["wall"])
    assert inside(light.manifold, probe).mean() > 0.995
    # solid bottom sizing segment (100°) untouched, ring size kept (nothing inside the bore)
    assert abs(bottom_wedge(light.manifold, 45) - bottom_wedge(ring, 45)) < 0.05
    rr = np.linalg.norm(L.to_trimesh(light.manifold).vertices[:, :2], axis=1)
    assert rr.min() > R_IN - 0.02, rr.min()
    print(f"figure ring: {v_in:.0f} mm³ → rec {rec.volume_mm3:.0f} ({100 * rec.saved_frac:.0f} %) · lightest "
          f"{light.volume_mm3:.0f} ({100 * light.saved_frac:.0f} %), flow {light.checks['castability']['checks']['flow']}")


def test_pendant_vents():
    """Reverse hollowing: the lump's core is hollowed under the wall and opened by vents in the back; no sealed
    cavity, front unchanged."""
    p = pendant_lump()
    f = S.figure_field(p, "pendant")
    mask, holes, params = S.sculpt_mask(f, 1.0, 1.0, vent=True)
    r = S.build(f, mask, holes, "18k", "lightest", 1.0, 1.0, params)
    assert r.checks["passed"], r.checks
    assert all(part.volume() > 0 for part in r.manifold.decompose()), "sealed void left"
    assert r.volume_mm3 < 0.75 * p.volume(), r.summary()
    probe = visible_probe(f, 0.9)
    assert inside(r.manifold, probe).mean() > 0.995
    # never through the front: the new surface keeps the wall from every visible face (the bumps are scooped
    # from inside only where they are thicker than two walls)
    assert r.checks["min_wall_mm"] >= 1.0 - f.pitch / 2, r.checks
    print(f"pendant lump: {p.volume():.0f} → {r.volume_mm3:.0f} mm³ (scoop {params['scoop_mm3']} + vented "
          f"{params['hollow_mm3']} mm³, {params['vents']} vents)")


if __name__ == "__main__":
    test_rules()
    test_frames()
    test_pendant_vents()
    test_figure_ring()
    print("test_sculpt: all passed")
