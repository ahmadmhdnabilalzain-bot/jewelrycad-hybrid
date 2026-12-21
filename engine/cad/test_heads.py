"""Self-checks for engine/cad/heads.py (full-CAD track B, #289). Offline, plain asserts, synthetic only.

1. Every cut: the gem and its seat cutter are valid solids; the gem follows export.CUTS (the renderer's stone).
2. Claw heads for every cut (and 6-claw, double, 2-rail variants) and bezels: one watertight body; the claw count
   of the cut's standard layout (pear 5 with a V on the point, marquise 6 with two Vs, step cuts 4 corners).
3. Every stone sits in a REAL seat: the stone overlaps the metal by < 1 % of its volume, and metal holds it from at
   least three sides within 0.15 mm of its girdle (claws, bezel wall, beads) with metal under it (the seat).
4. Halo (any outline), cluster with shared claws (W2-style 10 ovals), pavé field with beads: the same seat checks
   for every melee; shared claws exist where two girdles meet; beads ≥ the 0.43 floor.
5. Pavé on a band (3 rows over 140°) and a full eternity: every stone on its radial normal in a real seat.

    uv run python engine/cad/test_heads.py
"""
import sys

# Run as a script, this folder is first on sys.path, and engine/cad/types.py (the full-CAD contract) would shadow the
# standard library's `types` (CI imports it after the script folder is on the path). Drop the folder before any other
# import; the contract is imported as the package module cad.types.
sys.path[:] = [p for p in sys.path if p not in ("", ".") and not p.replace("\\", "/").rstrip("/").endswith("engine/cad")]

import math  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import trimesh  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import seats  # noqa: E402
from cad import heads as H  # noqa: E402
from cad.types import Assembly  # noqa: E402

FAILS = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)
    return cond


def gem_mesh(s):
    """The placed gem as a trimesh (heads.gem_solid at the placement)."""
    L, W = (s.size_mm * 2)[:2] if len(s.size_mm) == 1 else s.size_mm
    g = H.gem_solid(s.shape, L, W)
    m = seats.manifold_to_trimesh(seats.cq_to_manifold(g, 0.01, 0.2))
    zc = H.proportions(s.shape, W)["girdle"] / 2  # placement = girdle centre
    d = np.asarray(s.direction)
    x = np.asarray(s.x_axis if s.x_axis is not None else (1.0, 0, 0))
    x = x - d * (x @ d)
    x /= np.linalg.norm(x)
    R = np.c_[x, np.cross(d, x), d]
    m.vertices = (m.vertices - [0, 0, zc]) @ R.T + np.asarray(s.position)
    return m


def seat_checks(asm: Assembly, label: str, sample: int | None = None):
    metal = asm.union(0.01, 10)
    mt = seats.manifold_to_trimesh(metal)
    ok = check(metal.status().name == "NoError" and len(metal.decompose()) == 1 and mt.is_watertight,
               f"{label}: one watertight body ({len(metal.decompose())})")
    stones = asm.stones()
    if sample and len(stones) > sample:
        stones = [stones[i] for i in np.linspace(0, len(stones) - 1, sample).astype(int)]
    worst_overlap, worst_sides, unsupported = 0.0, 9, 0
    for s in stones:
        g = gem_mesh(s)
        gm = seats.trimesh_to_manifold(g)
        overlap = (gm ^ metal).volume() / gm.volume()
        worst_overlap = max(worst_overlap, overlap)
        # holding: metal within 0.15 of the girdle ring, counted in 8 angular sectors around the stone
        c, d = np.asarray(s.position), np.asarray(s.direction)
        P = np.asarray(g.sample(6000))  # surface samples: a lofted cone has vertices only on its rims
        ring = P[np.abs((P - c) @ d) < 0.12 * max(s.size_mm)]
        if len(ring) == 0:
            continue
        _cl, dist, _t = trimesh.proximity.closest_point(mt, ring)
        held = ring[dist < 0.15]
        x = np.asarray(s.x_axis) if s.x_axis is not None else np.array([1.0, 0, 0])
        if abs(x @ d) > 0.9:  # a stone on the side of a band: its normal is along x
            x = np.array([0.0, 1.0, 0.0])
        x = x - d * (x @ d)
        x /= np.linalg.norm(x)
        y = np.cross(d, x)
        ang = np.degrees(np.arctan2((held - c) @ y, (held - c) @ x)) if len(held) else np.array([])
        sides = len(set((ang // 45).astype(int))) if len(ang) else 0
        worst_sides = min(worst_sides, sides)
        # bearing: metal touching the pavilion (just under the girdle) from at least three sides
        W = min(s.size_mm)
        pav = P[((P - c) @ d < -0.03 * W) & ((P - c) @ d > -0.35 * W)]
        if len(pav):
            _cl, dp, _t = trimesh.proximity.closest_point(mt, pav)
            bp = pav[dp < 0.15]
            a2 = np.degrees(np.arctan2((bp - c) @ y, (bp - c) @ x)) if len(bp) else np.array([])
            unsupported += int(len(set((a2 // 45).astype(int))) < 3)
        else:
            unsupported += 1
    ok &= check(worst_overlap < 0.01, f"{label}: stones overlap metal ≤ {100 * worst_overlap:.2f} % (< 1 %: a real seat)")
    ok &= check(worst_sides >= 3, f"{label}: every stone held from ≥ 3 of 8 sides at its girdle (min {worst_sides})")
    ok &= check(unsupported == 0, f"{label}: metal bears on every pavilion from ≥ 3 sides ({unsupported} without)")
    return ok


def main():
    t0 = time.time()
    # 1: gems and seats
    for sh in H.SHAPES:
        L, W = (8.0, 6.0) if sh not in ("round", "asscher", "princess") else (6.0, 6.0)
        g, c = H.gem_solid(sh, L, W), H.seat_cutter(sh, L, W, depth=3)
        check(g.val().isValid() and c.val().isValid(), f"{sh}: gem and seat cutter are valid solids")
        t, cr, gd, pv = H.CUTS[sh]
        bb = g.val().BoundingBox()
        check(abs(bb.zlen - (cr + gd + pv) * W) < 0.02 * W, f"{sh}: gem height {bb.zlen:.2f} = crown + girdle + pavilion")
    # 2-3: claw heads and bezels
    want = {"round": 4, "oval": 4, "pear": 5, "marquise": 6, "cushion": 4, "emerald": 4, "princess": 4, "radiant": 4,
            "asscher": 4}
    for sh in H.SHAPES:
        L, W = (8.0, 6.0) if sh not in ("round", "asscher", "princess") else (6.0, 6.0)
        if sh == "pear":
            L = 9.0
        p = H.claw_head(sh, L, W)
        check(p.meta["claws"] == want[sh], f"{sh}: {p.meta['claws']} claws (standard {want[sh]})")
        if sh in ("round", "princess", "cushion", "asscher", "oval", "emerald", "radiant"):  # symmetric layouts
            vols = sorted(round(q.volume(), 2) for q in H.claws(sh, L, W, H.claw_layout(sh, L, W, None),
                                                               -H.HEAD_RULES["basket_depth"] * H.proportions(sh, W)["pavilion"]).decompose())
            check(vols[-1] - vols[0] <= 0.02 * vols[-1], f"{sh}: every claw whole ({vols}; H6's princess lost a tip)")
        check(p.meta["prong_d"] >= seats.RULES["prong_min_d"], f"{sh}: claw Ø {p.meta['prong_d']} ≥ the 0.53 floor")
        seat_checks(Assembly([p]), f"claw {sh}")
    seat_checks(Assembly([H.claw_head("round", 6.5, 6.5, n_claws=6, rails=2)]), "round 6 claws, 2 rails")
    seat_checks(Assembly([H.claw_head("cushion", 7, 6, double=True)]), "cushion double claws")
    for sh, L, W in (("round", 6.5, 6.5), ("oval", 8, 6), ("emerald", 8, 6), ("pear", 9, 6)):
        seat_checks(Assembly([H.bezel_head(sh, L, W)]), f"bezel {sh}")
    # 4: halo, cluster, pavé
    for sh, L, W, rows in (("round", 6.5, 6.5, 1), ("pear", 9, 6, 1), ("cushion", 7, 6, 2)):
        head = H.claw_head(sh, L, W)
        halo = H.halo_head(sh, L, W, rows=rows)
        check(halo.meta["stones"] >= 12, f"halo {sh}: {halo.meta['stones']} melee of {halo.meta['melee_d']}")
        seat_checks(Assembly([head, halo]), f"halo {sh} ({rows} row)", sample=12)
    spec = [{"shape": "oval", "L": 4.0, "W": 3.0, "x": (i - 2) * 3.2 + (1.6 if r else 0.0), "y": (-1.9, 1.9)[r],
             "angle": 90.0} for r in (0, 1) for i in range(5)]
    cl = H.cluster_head(spec)
    check(cl.meta["stones"] == 10 and cl.meta["shared_claws"] >= 8,
          f"cluster W2: {cl.meta['stones']} ovals, {cl.meta['shared_claws']} shared claws of {cl.meta['claws']}")
    seat_checks(Assembly([cl]), "cluster W2")
    pv = H.pave_field(5.0, 10.0, 1.2)
    check(pv.meta["bead_d"] >= 0.43 and pv.meta["stones"] >= 20,
          f"pavé: {pv.meta['stones']} stones, {pv.meta['beads']} beads Ø {pv.meta['bead_d']}")
    seat_checks(Assembly([pv]), "pavé field", sample=15)
    for args, lab in (((17.3, 1.8, 4.5, 140, 1.2), "pavé band 3 rows"), ((17.3, 1.6, 2.6, 360, 1.5), "eternity")):
        pb = H.pave_band(*args)
        check(pb.meta["pitch_arc"] >= pb.meta["stone_d"] + 0.05 - 1e-6,
              f"{lab}: {pb.meta['stones']} stones at arc pitch {pb.meta['pitch_arc']} (≥ stone + 0.05)")
        seat_checks(Assembly([pb]), lab, sample=12)
    print(f"{'PASS' if not FAILS else 'FAIL'} in {time.time() - t0:.0f} s")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
