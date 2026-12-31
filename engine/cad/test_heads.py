"""Self-checks for engine/cad/heads.py (full-CAD track B, #289). Offline, plain asserts, synthetic only.

1. Every cut: the gem and its seat cutter are valid solids; the gem follows export.CUTS (the renderer's stone).
2. Claw heads for every cut (and 6-claw, double, 2-rail variants) and bezels: one watertight body; the claw count
   of the cut's standard layout (pear 5 with a V on the point, marquise 6 with two Vs, step cuts 4 corners).
   Claw Ø, count and bezel walls are the bench rules' (seat_rules); a style's claws are the style's (double, compass,
   crown, V tips); a cut or count nobody makes is a PlanGap.
3. Every stone sits in a REAL seat: the delivered gem (export.gem_mesh) overlaps the metal by < 1 % of its volume, and
   passes the gate's own stone check (cad.quality.stone_checks): held, cradled, not sunk.
4. Halo (any outline), cluster with shared claws (W2-style 10 ovals), pavé field with beads: the same seat checks
   for every melee; shared claws exist where two girdles meet; beads ≥ the 0.43 floor.
5. Pavé on a band (3 rows over 140°) and a full eternity: every stone on its radial normal in a real seat.

6. Heads for stones of 1.2-10 mm, each cut in its own process: OCC's offset of a tiny round crashed the interpreter.

    uv run python engine/cad/test_heads.py
"""
import sys

# Run as a script, this folder is first on sys.path, and engine/cad/types.py (the full-CAD contract) would shadow the
# standard library's `types` (CI imports it after the script folder is on the path). Drop the folder before any other
# import; the contract is imported as the package module cad.types.
sys.path[:] = [p for p in sys.path if p not in ("", ".") and not p.replace("\\", "/").rstrip("/").endswith("engine/cad")]

import math  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import export  # noqa: E402
import seat_rules  # noqa: E402
import seats  # noqa: E402
from cad import contour as K, heads as H, plan as P, quality as Q  # noqa: E402
from cad.types import Assembly, PlanGap  # noqa: E402

H.FOLDED_V = True  # every head is proven, the folded claw too; off in the engine until the lead has seen it

FAILS = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)
    return cond


def seat_checks(asm: Assembly, label: str):
    metal = asm.union(0.01, 10)
    solid = [q for q in metal.decompose() if q.volume() > 0.05]  # a union's slivers are not bodies (plan.SPECK_MM3)
    check(metal.status().name == "NoError" and len(solid) == 1, f"{label}: one body ({[round(q.volume(), 2) for q in solid]})")
    stones = asm.stones()
    check(len(stones) > 0, f"{label}: carries stones")
    worst = 0.0
    for s in stones:
        gem = seats.trimesh_to_manifold(export.gem_mesh(s.to_export(), 144))
        worst = max(worst, (gem ^ metal).volume() / gem.volume())
    check(worst < 0.01, f"{label}: delivered stones overlap metal {100 * worst:.2f} % (< 1 %: a real seat)")
    rep = Q.stone_checks(metal, stones, expected=len(stones))
    check(rep["pass"], f"{label}: all {len(stones)} stones pass the gate's stone check {rep['problems'][:3]}")


def one_cut(shape: str):
    """Every head of one cut over 1.2-10 mm (its own process, see main)."""
    longs = (1.0,) if shape in H.SQUARE else (1.4, 2.0) if shape in ("pear", "marquise", "baguette") else (1.0, 1.4)
    for W, ratios in ((1.2, longs[-1:]), (2.4, longs[:1]), (10.0, longs)):
        for lw in ratios:
            heads = [("bezel", H.bezel_head(shape, W * lw, W, karat=18))]
            if shape not in ("cabochon", "wedge"):  # no claw head: bezel-held
                heads += [("claws", H.claw_head(shape, W * lw, W, karat=18)), ("double", H.claw_head(shape, W * lw, W, double=True, karat=18))]
            for kind, p in heads:
                metal = p.shape - K.union(p.cutters)
                gem = seats.trimesh_to_manifold(export.gem_mesh(p.stones[0].to_export(), 144))
                bodies = [q for q in metal.decompose() if q.volume() > 0.02]
                share = (gem ^ metal).volume() / gem.volume()
                assert len(bodies) == 1 and share < 0.01, f"{shape} {W * lw:g}x{W:g} {kind}: {len(bodies)} bodies, {share:.3f}"


def small_heads():
    for sh in H.SHAPES:
        run = subprocess.run([sys.executable, __file__, "--cut", sh], capture_output=True, text=True, timeout=600)
        check(run.returncode == 0, f"{sh}: heads for 1.2-10 mm stones (exit {run.returncode}) {run.stderr[-200:]}")


def gap(build, what: str):
    try:
        build()
    except PlanGap as err:
        check(True, f"{what}: PlanGap ({err})")
    else:
        check(False, f"{what}: built instead of a PlanGap")


def styles():
    """What a head style changes is really there."""
    for W, n in ((4.0, 4), (5.2, 6), (6.5, 6)):
        p = H.claw_head("round", W, W, karat=18)
        check(p.meta["claws"] == n == seat_rules.prong_count(W), f"round {W}: {n} claws unless the photo shows otherwise")
        check(abs(p.meta["prong_d"] - seat_rules.prong_diameter(W)) < 1e-3, f"round {W}: claw Ø {p.meta['prong_d']} by the rule")
        b = H.bezel_head("round", W, W, karat=18)
        check((b.meta["wall"], b.meta["lip"]) == tuple(round(v, 3) for v in seat_rules.bezel_walls(W)),
              f"round {W}: bezel wall {b.meta['wall']} to a lip of {b.meta['lip']} by the rule")
        check(b.meta["culet_clear_mm"] >= seat_rules.culet_clearance() - 1e-6, f"round {W}: the bezel ends under the culet")

    def tips(**kw):
        p = H.claw_head("round", 6.5, 6.5, **kw, karat=18)
        z = p.stones[0].position[2] + 0.5  # over the girdle only the claws stand
        return len([q for q in p.shape.trim_by_plane([0, 0, 1], z).decompose() if q.volume() > 1e-3])
    check(tips(n_claws=4) == 4, "four claws are four tips")
    check(tips(n_claws=4, double=True) == 8, "double claws: a pair of tips at each of four places, daylight between")
    check(tips(n_claws=8, double="alternate") == 12, "a crown: twelve tips at eight places")
    for shape, L, W in (("round", 6.5, 6.5), ("round", 3.0, 3.0), ("oval", 8.0, 6.0), ("princess", 5.0, 5.0)):
        deep = H.proportions(shape, W)["pavilion"] + 1.0
        crown = H.claw_head(shape, L, W, n_claws=8, double="alternate", crown_depth=deep, karat=18)
        basket = H.claw_head(shape, L, W, n_claws=8, double="alternate", karat=18)
        foot = lambda q, z: np.ptp(np.array(q.shape.slice(z).bounds()).reshape(2, 2)[:, 0])  # noqa: E731
        check(foot(crown, 0.2 - deep) < 0.75 * foot(basket, basket.meta["basket_z"] + 0.2), f"{shape} {W}: a crown opens from a small ring")
        check(np.allclose(crown.shape.bounding_box()[5], basket.shape.bounding_box()[5], atol=0.05), f"{shape} {W}: its tips hold as a basket's")
        left = crown.shape - crown.cutters[0]
        check(len([q for q in left.decompose() if q.volume() > 1e-3]) == 1, f"{shape} {W}: the stone's seat leaves the crown whole")
    lone = [c for c in H.claw_layout("round", 6.5, 6.5, 8, double="alternate", karat=18) if not c.foot]
    check(all(min(abs(c.xy[0]), abs(c.xy[1])) < 0.02 for c in lone) and len(lone) == 4, "a crown's single claws stand on the axes")
    a = np.degrees([np.arctan2(*c.xy[::-1]) for c in H.claw_layout("round", 6.5, 6.5, 4, compass=True, karat=18)]) % 90
    check(np.allclose(np.minimum(a, 90 - a), 0, atol=1e-6), "compass claws stand on the axes")
    gap(lambda: H.claw_head("trilliant-x", 5, 5, karat=18), "an unknown cut")
    gap(lambda: H.claw_head("princess", 5, 5, n_claws=3, karat=18), "three claws on a princess")
    gap(lambda: H.claw_head("cabochon", 6, 6, karat=18), "claws on a cabochon")


def main():
    t0 = time.time()
    # 1: gems and seats
    for sh in H.SHAPES:
        L, W = (6.0, 6.0) if sh in H.SQUARE else (8.0, 6.0)
        gem = H.gem_solid(sh, L, W).bounding_box()
        _t, crown, girdle, pavilion = H.CUTS[sh]
        check(abs(gem[5] - gem[2] - (crown + girdle + pavilion) * W) < 0.03 * W, f"{sh}: gem {gem[5] - gem[2]:.2f} high")
        check(H.seat_cutter(sh, L, W, depth=3).volume() > 0, f"{sh}: a seat")
    # 2-3: claw heads and bezels
    want = {"pear": 5, "marquise": 6, "heart": 5, "trillion": 3, "cushion": 4, "emerald": 4, "princess": 4, "radiant": 4,
            "asscher": 4, "baguette": 4, "lozenge": 4}
    for sh in H.SHAPES:
        L, W = (6.0, 6.0) if sh in (*H.SQUARE, "princess", "heart", "trillion") else (9.0, 6.0) if sh == "pear" else (8.0, 6.0)
        if sh == "wedge":  # a set wedge is held by a bezel; no claw head is made for it
            try:
                H.claw_head(sh, L, W, karat=18)
                check(False, "wedge: a claw head was made")
            except PlanGap:
                check(True, "wedge: claw head refused")
        elif sh != "cabochon":
            p = H.claw_head(sh, L, W, karat=18)
            check(p.meta["claws"] == want.get(sh, seat_rules.prong_count(W, sh, L)), f"{sh}: {p.meta['claws']} claws")
            seat_checks(Assembly([p]), f"claw {sh}")
        seat_checks(Assembly([H.bezel_head(sh, L, W, karat=18)]), f"bezel {sh}")
    seat_checks(Assembly([H.claw_head("round", 6.5, 6.5, n_claws=6, rails=2, karat=18)]), "round 6 claws, 2 rails")
    seat_checks(Assembly([H.claw_head("cushion", 7, 6, double=True, karat=18)]), "cushion double claws")
    styles()
    # 4: halo, cluster, pavé
    for sh, L, W, rows in (("round", 6.5, 6.5, 1), ("pear", 9, 6, 1), ("cushion", 7, 6, 2)):
        head = H.claw_head(sh, L, W, karat=18)
        halo = H.halo_head(sh, L, W, rows=rows, karat=18)
        check(halo.meta["stones"] >= 12, f"halo {sh}: {halo.meta['stones']} melee of {halo.meta['melee_d']}")
        seat_checks(Assembly([head, halo]), f"halo {sh} ({rows} row)")
    spec = [{"shape": "oval", "L": 4.0, "W": 3.0, "x": (i - 2) * 3.2 + (1.6 if r else 0.0), "y": (-1.9, 1.9)[r],
             "angle": 90.0} for r in (0, 1) for i in range(5)]
    cl = H.cluster_head(spec, karat=18)
    check(cl.meta["stones"] == 10 and cl.meta["shared_claws"] >= 8,
          f"cluster W2: {cl.meta['stones']} ovals, {cl.meta['shared_claws']} shared claws of {cl.meta['claws']}")
    seat_checks(Assembly([cl]), "cluster W2")
    pv = H.pave_field(5.0, 10.0, 1.2, karat=18)
    check(pv.meta["bead_d"] >= 0.43 and pv.meta["stones"] >= 20,
          f"pavé: {pv.meta['stones']} stones, {pv.meta['beads']} beads Ø {pv.meta['bead_d']}")
    seat_checks(Assembly([pv]), "pavé field")
    for args, lab in (((17.3, 1.8, 4.5, 140, 1.2), "pavé band 3 rows"), ((17.3, 1.6, 2.6, 360, 1.5), "eternity")):
        pb = H.pave_band(*args, karat=18)
        check(pb.meta["pitch_arc"] >= pb.meta["stone_d"] + 0.05 - 1e-6,
              f"{lab}: {pb.meta['stones']} stones at arc pitch {pb.meta['pitch_arc']} (≥ stone + 0.05)")
        seat_checks(Assembly([pb]), lab)
    small_heads()
    test_a_cluster_of_a_large_centre_and_small_stones_holds_the_centre()
    test_beads_hold_melee_and_large_stones()
    test_a_large_round_seat_is_round()
    test_claw_heads_meet_the_printer_detail_bar()
    test_a_pave_field_one_stone_wide_is_built()
    test_sizes_that_cannot_be_made_are_refused()
    test_a_heart_halo_keeps_its_stones_apart_and_says_a_short_count()
    test_a_corner_claw_bends_over_its_corner()
    test_the_design_path_refuses_a_short_halo_by_name()
    print(f"{'PASS' if not FAILS else 'FAIL'} in {time.time() - t0:.0f} s")
    return 0 if not FAILS else 1


def test_a_cluster_of_a_large_centre_and_small_stones_holds_the_centre():
    """The claws' height came from the smallest width and was capped under a large centre's girdle (CC-03)."""
    for centre in (8.0, 10.0):
        r = centre / 2 + 1.3
        ring = [{"shape": "round", "W": 2.0, "x": r * math.cos(k * math.tau / 14), "y": r * math.sin(k * math.tau / 14)}
                for k in range(14)]
        part = H.cluster_head([{"shape": "round", "W": centre, "x": 0.0, "y": 0.0}] + ring, karat=18)
        held(part, f"cluster {centre}")


def test_the_design_path_refuses_a_short_halo_by_name():
    """A design counts its halo's stones: fewer set is another ring, not a note (CC-07)."""
    own = [{"part": "halo", "material": "diamond"}] * 60
    design = {"stones": own}
    element = {"name": "halo", "params": {"stone": 1.0}}
    centre = {"template": "head.prong_4", "params": {"shape": "round", "stone": [6.0]}}
    gap(lambda: P.build_halo(design, element, centre, np.eye(4), 18), "60 halo stones round a 6 mm centre")
    assert not FAILS, FAILS


def held(part, what):
    asm = Assembly()
    asm.add(part)
    rep = Q.stone_checks(asm.union(), asm.stones())
    assert rep["pass"], (what, rep["problems"][:3])


def test_beads_hold_melee_and_large_stones():
    """Pave and halos held their stones at about 1.2 to 2 mm only: from one side below that, not at all above (CC-02)."""
    for d in (0.8, 1.0, 2.0, 3.0):
        held(H.pave_field(8.0, 8.0, d, karat=18), f"field {d}")
        held(H.pave_band(17.3, 1.8, max(2.0, d + 1), 90, d, karat=18), f"band {d}")
    for centre in (2.0, 5.0, 12.0):
        held(H.halo_head("round", centre, centre, karat=18), f"halo {centre}")


def test_a_pave_field_one_stone_wide_is_built():
    """A single row of stones gave the triangulation nothing to triangulate: a Qhull error (CC-04)."""
    for width, length, d in ((2.0, 4.0, 0.8), (2.0, 6.0, 0.8), (2.5, 8.0, 1.0), (1.5, 10.0, 0.8)):
        held(H.pave_field(width, length, d, karat=18), f"field {width} x {length}, {d}")


def test_sizes_that_cannot_be_made_are_refused():
    """A stone wider than its plate or band, an empty arc: a wrong solid or a kernel error before (CC-09)."""
    gap(lambda: H.pave_field(1.0, 1.0, 1.5, karat=18), "field 1 x 1 under a 1.5 stone")
    gap(lambda: H.pave_band(17.3, 1.8, 1.0, 90, 2.0, karat=18), "band 1.0 wide under 2.0 stones")
    gap(lambda: H.pave_band(17.3, 1.8, 3.0, 0, 1.5, karat=18), "band of no arc")
    gap(lambda: H.pave_band(17.3, 1.8, 3.0, 3, 1.5, karat=18), "band arc shorter than a stone")
    # CC-09 again: these still built, a wrong solid each
    gap(lambda: H.halo_head("round", -5, -5, karat=18), "halo round a stone of -5 mm")
    gap(lambda: H.halo_head("round", 6, 6, melee_d=0, karat=18), "halo of 0 mm melee")
    gap(lambda: H.bezel_head("round", 0.1, 0.1, karat=18), "a bezel for a 0.1 mm stone")
    gap(lambda: H.pave_field(3, 6, 0.0, karat=18), "field of 0 mm stones")
    gap(lambda: H.pave_band(17.3, 1.8, 3.0, 720, 1.5, karat=18), "a band arc of two turns")
    gap(lambda: H.cluster_head([], karat=18), "a cluster of no stones")
    one = dict(shape="round", L=4, W=4, x=0, y=0, angle=0)
    gap(lambda: H.cluster_head([one, one], karat=18), "two cluster stones in one place")
    # CC-07 again: a size that was changed is told
    assert H.halo_head("round", 6, 6, melee_d=0.5, karat=18).meta["asked_stone_d"] == 0.5
    assert H.pave_field(3, 6, 0.5, karat=18).meta["asked_stone_d"] == 0.5
    assert "asked_stone_d" not in H.pave_field(3, 6, 1.0, karat=18).meta
    assert not FAILS, FAILS


def test_a_corner_claw_bends_over_its_corner():
    """A claw on a sharp corner took one side's normal and ran along the edge: a 9.4 x 4.7 baguette was held by two."""
    for c in H.claw_layout("baguette", 9.4, 4.7, 4, karat=18):
        assert abs(abs(c.normal[0]) - abs(c.normal[1])) < 0.01, (c.xy, c.normal)
    held(H.claw_head("baguette", 9.4, 4.7, karat=18), "baguette 9.4")


def test_a_heart_halo_keeps_its_stones_apart_and_says_a_short_count():
    """Stones spaced along the outline met across the heart's cleft (CC-09); 60 asked, 20 set, unsaid (CC-07)."""
    for mm in (6.0, 8.0, 10.0):
        held(H.halo_head("heart", mm, mm, karat=18), f"heart halo {mm}")
        p = np.array([g.position for g in H.halo_head("heart", mm, mm, karat=18).stones])
        apart = min(np.linalg.norm(a - b) for i, a in enumerate(p) for b in p[:i])
        assert apart >= H.halo_head("heart", mm, mm, karat=18).meta["melee_d"], (mm, apart)
    short = H.halo_head("round", 6.0, 6.0, count=60, karat=18)
    assert "60" in short.meta["said"] and str(short.meta["stones"]) in short.meta["said"], short.meta
    assert "said" not in H.halo_head("round", 6.0, 6.0, count=12, karat=18).meta


def test_a_large_round_seat_is_round():
    """A 6.5 mm seat was cut with 72 flat sides, 5 degrees each: broad bands in the picture without its stone."""
    def cone_steps(d):
        m = seats.manifold_to_trimesh(H.seat_cutter("round", d, d, depth=1.0, hole_ratio=None))
        n = m.face_normals[m.triangles_center[:, 2] < H.girdle_z("round", d) - 0.1 * d]
        n = n[np.abs(n[:, 2]) < 0.95]
        return np.diff(np.unique(np.round(np.degrees(np.arctan2(n[:, 1], n[:, 0])), 2)))
    for d in (3.0, 6.5, 10.0):
        assert cone_steps(d).max() < 2.6, (d, cone_steps(d).max())
    assert len(cone_steps(1.2)) < 80, "melee keeps its 72 sides: a pave field has thousands"
    # the seat goes round the stone, never into it, and the record still knows it
    cut, gem = H.seat_cutter("round", 6.5, 6.5, depth=1.0), H.gem_solid("round", 6.5, 6.5).translate([0, 0, H.girdle_z("round", 6.5)])
    assert (gem - cut).volume() < 1e-3, (gem - cut).volume()
    assert seats.read_seats(cut)[0][0][:4] == ("head", "round", 6.5, 6.5)


def test_claw_heads_meet_the_printer_detail_bar():
    """The commonest solitaires were refused for coarse facets (CS-07)."""
    import detail_metrics as DM
    for shape, L, W in (("round", 5.0, 5.0), ("round", 8.0, 8.0), ("princess", 5.0, 5.0), ("cushion", 3.0, 3.0),
                        ("oval", 3.0, 3.0), ("princess", 8.0, 8.0), ("emerald", 9.8, 7.0), ("asscher", 6.0, 6.0),
                        ("radiant", 5.6, 4.0), ("heart", 8.0, 8.0), ("trillion", 3.0, 3.0), ("lozenge", 4.2, 3.0)):
        asm = Assembly()
        asm.add(H.claw_head(shape, L, W, karat=18))
        fails = DM.printer_ready(DM.measure(asm.to_mesh()))["fails"]
        assert not fails, (shape, L, W, fails)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--cut"]:
        one_cut(sys.argv[2])
        sys.exit(0)
    sys.exit(main())
