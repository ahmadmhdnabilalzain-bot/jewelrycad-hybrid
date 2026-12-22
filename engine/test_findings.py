"""Self-check for engine/findings.py (offline): every finding is built, made watertight and measured back against
the designer rules (CONVENTIONS §5, GROUP_nonring §3) and the karat table (gold_production/engine_defaults.yaml).
Expected numbers are written out here, not read from findings.py."""

import math
import sys
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import findings as F

CL = 0.3


def close(a, b, tol, what):
    assert abs(a - b) <= tol, f"{what}: {a} vs {b} (±{tol})"


def solid(f):
    m = f.manifold()
    assert m.status() == m3d.Error.NoError and m.volume() > 0, f.name
    assert F.S.manifold_to_trimesh(m).is_watertight, f.name
    return m


def main():
    # karat minimums: max(designer, designer × multiplier) rounded up to 0.05; 18k/14k unchanged
    assert F.karat_value(0.8, "round", 22) == 1.0 and F.karat_value(0.8, "round", 21) == 0.95
    assert F.karat_value(0.9, "flat", 22) == 1.25 and F.karat_value(0.9, "flat", 21) == 1.15
    assert F.karat_value(0.7, "round", 18) == 0.7 and F.karat_value(0.7, "round", 14) == 0.7
    assert F.karat_value(0.25, "not_scaled", 22) == 0.25
    close(F.weight_g(1000, 18), 15.5, 1e-9, "18k density")
    close(F.weight_g(1000, 22), 17.8, 1e-9, "22k density")

    # jump ring: OD = ID + 2 × wire (12#10010P 2.2 / 1.0 / 0.7 with a 0.6-wire flat ring; 1.0 / 0.7 loose)
    jr = F.jump_ring(1.0, 0.7)
    m = solid(jr)
    close(jr.dims["od"], 2.4, 1e-9, "jump ring OD")
    close(m.volume(), 2 * math.pi ** 2 * 0.85 * 0.35 ** 2, 0.03, "torus volume")
    assert not jr.cast and jr.bought
    j22 = F.jump_ring(1.0, 0.7, karat=22)
    assert j22.dims["wire"] == 0.9 and j22.dims["aspect_ratio"] >= 1.43, j22.dims

    # flat ring bail as designed (2.2 / 1.0 / 0.7) and opened to ≥ 0.3 when the loose ring is cast in place
    flat, loose = F.flat_ring_bail()
    assert (flat.dims["od"], flat.dims["id"], flat.dims["thick"]) == (2.2, 1.0, 0.7), flat.dims
    solid(flat)
    flat_c, loose_c = F.flat_ring_bail(cast_jump_ring=True)
    assert loose_c.cast and F.min_gap(flat_c.manifold(), loose_c.manifold()) >= CL - 1e-3

    # rabbit-ear bail: GPD-0006 void 2.8 × 3.6, two ears + block ≈ 26.6 mm³; the void grows for a wide chain
    rb = F.rabbit_ear_bail()
    v = solid(rb).volume()
    assert abs(v - 26.56) / 26.56 < 0.10, v
    assert rb.dims["void_front_back"] == 2.8 and rb.dims["void_height"] == 3.6
    assert len(rb.manifold().decompose()) == 1
    assert F.rabbit_ear_bail(chain_width=2.8).dims["void_front_back"] >= 3.3

    # hidden bail: bore ≥ chain + 0.5, never below 2.4; drop eye 1.6 / 0.8 (122)
    hb = F.hidden_bail(chain_width=2.2)
    solid(hb)
    assert hb.dims["bore"] >= 2.7 and F.hidden_bail().dims["bore"] == 2.4
    de = F.drop_eye()
    solid(de)
    assert (de.dims["id"], de.dims["wire"]) == (1.6, 0.8)

    # ear post: Ø 0.80 / 0.95 / 1.0 for 18 / 21 / 22k, 11 long, a notch 2 mm from the tip; bought with its back
    for k, d in ((18, 0.80), (21, 0.95), (22, 1.0)):
        assert F.ear_post(k).dims["d"] == d
    ep = F.ear_post(18, notches=2)
    pm = solid(ep)
    bb = pm.bounding_box()
    close(bb[5] - bb[2], 11.0, 0.01, "post length")
    tip = bb[2]
    for z, want in ((tip + 2.0, 0.80 - 2 * 0.08), (tip + 2.6, 0.80 - 2 * 0.08), (tip + 4.0, 0.80)):
        poly = max(pm.slice(z).to_polygons(), key=len)
        xs = [p[0] for p in poly]
        close(max(xs) - min(xs), want, 0.01, f"post Ø at {z - tip:.1f} from the tip")
    assert not ep.cast and len(F.bought_list([ep])) == 2
    ps = F.post_seat()
    solid(ps)
    close(ps.dims["hole_d"], 0.85, 1e-9, "post hole")

    # French hook ≈ 20 tall, lever-back 16–17.5; both bought; 22k lever-back carries the spring note
    fh = F.french_hook()
    solid(fh)
    assert 19.0 <= fh.dims["height"] <= 21.5 and not fh.cast
    lb = F.lever_back(karat=22)
    solid(lb)
    assert 15.5 <= lb.dims["height"] <= 18.0 and any("spring" in n for n in lb.notes)

    # hinge: odd knuckles, alternating leaves, axial gap ≥ 0.3, pin hole 2.21 with ≥ 0.9 wall (EE1/EE2)
    a, b, pin = F.hinge_knuckles(12.0, 3)
    ma, mb = solid(a), solid(b)
    assert len(ma.decompose()) == 2 and len(mb.decompose()) == 1
    assert F.min_gap(ma, mb) >= CL - 1e-3
    close(a.dims["hole"], 2.21, 1e-9, "pin hole")
    close(a.dims["od"], 2.21 + 2 * 0.9, 1e-9, "knuckle OD")
    a22, _, p22 = F.hinge_knuckles(16.0, 3, karat=22)  # 22k: pin 2.0 → 2.75, hole keeps its 0.21 play, wall 1.25
    assert a22.dims["wall"] == 1.25 and p22.dims["d"] == 2.75 and a22.dims["hole"] == 2.96, a22.dims
    try:
        F.hinge_knuckles(12.0, 4)
        raise AssertionError("even knuckle count accepted")
    except ValueError:
        pass
    # the clearance cutter leaves ≥ 0.3 between a leaf and the other half's body
    plate = m3d.Manifold.cube([14, 8, 1.0], center=True)
    cleared = plate - F.knuckle_clearance_cutter(a)
    assert F.min_gap(cleared, ma) >= CL - 1e-3
    assert not pin.cast and pin.bought

    # box clasp sized by the link width (GLBR-0031: 6.06 → box 6.36 wide, tongue 1.56), blade clears ≥ 0.3
    bc = F.box_clasp(6.06)
    L, W, H = bc["dims"]["box"]
    close(W, 6.36, 1e-3, "box width")
    close(L, 1.76 * 6.36, 1e-3, "box length")
    assert bc["dims"]["tongue_designer_thick"] == 1.56
    gap = F.min_gap(bc["box"].manifold(), F.to_manifold(bc["tongue_assembled"]))
    assert gap >= CL - 1e-3, gap
    assert len(bc["seat_frames"]) == bc["dims"]["stations"] == 2
    assert F.box_clasp(6.06, karat=22)["notes"]
    # it latches (SURFACE-02: the tongue used to slide 0-8 mm out with nothing in its way)
    box, tongue = bc["box"].manifold(), F.to_manifold(bc["tongue_assembled"])
    for pull in (0.5, 0.7, 1.0):
        assert abs((box ^ tongue.translate([pull, 0, 0])).volume()) > 0.01, f"pulled {pull} mm, nothing catches"
    # the tongue in the casting layout is the assembled one turned over, not its mirror image
    laid = solid(bc["tongue"])
    assert len(laid.decompose()) == 1
    back = laid.translate([-(L + CL), 0, -H]).rotate([0, 180, 0])
    close(abs((back ^ tongue).volume()), tongue.volume(), 0.1, "the laid-out tongue against the assembled one")
    print(f"findings OK: 13 findings built and measured; rabbit-ear {v:.1f} mm³, clasp blade gap {gap:.3f}")


if __name__ == "__main__":
    main()
