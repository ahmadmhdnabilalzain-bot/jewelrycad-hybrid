"""Self-check for engine/surface_pave.py (offline). Two synthetic freeform cases, every rule measured
back off the result (the CONVENTIONS numbers are hard-coded here, not read from the module):

1. A bombé dome (shell R 7 → 5.5, 1.5 thick) paved with 1.0 melee, skin 0.8, open back:
   - every pair of stones ≥ (Da + Db)/2 + 0.05 − 0.005 apart; main stones at pitch D + 0.05
   - every seat axis within 6° of the true sphere normal
   - through-hole Ø = 0.45 × D off a section, and the hole is open along the seat axis
   - beads Ø0.35–0.45, ≥ 3 beads on ≥ 90 % of the stones
   - skin between the stones 0.75–0.85 (rule 0.8) on ≥ 90 % of the probes
   - one watertight body; gem bodies seated separately (3DM only)
2. The same dome 'melted' as image-to-3D returns it (a bump per stone), seat depth for an AI surface:
   no melted metal is left standing above the seat plane, except the beads.
3. A narrow flat strip (2.1 wide, a petal blade's field): a seed on the centreline sets one row of 1.0
   melee and a gap-filled second; the √3/4 row offset (best_hex_pack) sets two full staggered rows, ≥ 1.25×
   the stones, with the pitch and the border margin kept.
"""

import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seats  # noqa: E402
import surface_pave as sp  # noqa: E402

R_OUT, R_IN, Z_CUT = 7.0, 5.5, 4.0
D = 1.0


def dome(bumps=None) -> trimesh.Trimesh:
    shell = m3d.Manifold.sphere(R_OUT, 160) - m3d.Manifold.sphere(R_IN, 160)
    shell = shell ^ m3d.Manifold.cube([30, 30, 30]).translate([-15, -15, 2.0])
    if bumps is not None:  # melted stones: a Ø0.9 bump standing 0.3 proud at each point
        shell = m3d.Manifold.batch_boolean(
            [shell] + [m3d.Manifold.sphere(0.45, 16).translate(list(p * (R_OUT - 0.15) / np.linalg.norm(p)))
                       for p in bumps], m3d.OpType.Add)
    return seats.manifold_to_trimesh(shell)


def cap_mask(tm):
    c = tm.triangles_center
    return (np.linalg.norm(c, axis=1) > R_OUT - 0.2) & (c[:, 2] > Z_CUT)


def girdles_clear_on_a_dome():
    """Audit SP-03: on a convex form the girdles sit under the surface, closer than on it. The stones as delivered keep
    the sign-off's floor (bench.stone_gap), and the field stays full."""
    import export
    from bench import stone_gap

    tm = dome()
    for d, least in ((1.0, 85), (1.5, 38)):
        st = sp.surface_pave(sp.SurfaceRegion(tm, cap_mask(tm), max(1.0, 1.1 * d)), d, skin=0.8)
        stones = [export.Stone("round", (float(w),),
                               tuple(f[:3, 3] + f[:3, 2] * seats.girdle_level("round", w)), tuple(f[:3, 2]), "pave")
                  for w, f, _ in st.stones]
        # beads for curved skin (audit SP-08), not the flat plate's 0.75
        assert st.meta["report"]["bead_height"] == seats.pave_bead_height(d), (d, st.meta["report"]["bead_height"])
        failing, _ = stone_gap.problems(stones)
        assert not failing, f"d {d}: {failing[:3]}"
        assert len(stones) >= least, f"d {d}: only {len(stones)} stones left"
        assert not sp.girdle_clashes(np.array([f[:3, 3] for _, f, _ in st.stones]),
                                     np.array([f[:3, 2] for _, f, _ in st.stones]),
                                     [w for w, _, _ in st.stones], gap=stone_gap.FLOOR_MM)


def main():
    host = dome()
    st = sp.surface_pave(sp.SurfaceRegion(host, cap_mask(host), smooth=0.8), D, skin=0.8, seat_depth=0.0)
    rep = st.meta["report"]
    frames, sizes = st.meta["seat_frames"], np.array(st.meta["sizes"])
    P = np.array([f[:3, 3] for f in frames])
    Z = np.array([f[:3, 2] for f in frames])
    assert rep["stones"] >= 90, rep  # the cap holds ≈ 110 at pitch 1.05
    # spacing: girdles never closer than the 0.05 gap
    for i, j in cKDTree(P).query_pairs(2.0):
        need = (sizes[i] + sizes[j]) / 2 + 0.05 - 0.005
        assert np.linalg.norm(P[i] - P[j]) >= need, (i, j, np.linalg.norm(P[i] - P[j]), need)
    main_nn = cKDTree(P[sizes == D]).query(P[sizes == D], 2)[0][:, 1]
    assert abs(np.median(main_nn) - (D + 0.05)) < 0.01, np.median(main_nn)
    # max_stones keeps the stones nearest `nearest` (a covering field stops at its count, head first: #136 CB01)
    edge = P[np.argmax(np.linalg.norm(P[:, :2], axis=1))]
    cap = sp.surface_pave(sp.SurfaceRegion(host, cap_mask(host), smooth=0.8), D, skin=0.8, seat_depth=0.0,
                          max_stones=20, nearest=edge)
    Pc = np.array([f[:3, 3] for f in cap.meta["seat_frames"]])
    assert 0 < len(Pc) <= 20 and cap.meta["report"]["stones"] == len(Pc), cap.meta["report"]
    assert np.linalg.norm(Pc - edge, axis=1).max() < np.sort(np.linalg.norm(P - edge, axis=1))[40], "not nearest"
    # seats on the surface, oriented to the local normal
    tilt = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", Z, P / np.linalg.norm(P, axis=1, keepdims=True)), -1, 1)))
    assert tilt.max() < 6.0, tilt.max()
    assert np.abs(np.linalg.norm(P, axis=1) - R_OUT).max() < 0.03
    bd = st.meta["bead_d"]
    assert 0.35 <= bd <= 0.45, bd
    bps = np.array(st.meta["beads_per_stone"])
    assert np.mean(bps >= 3) >= 0.9, np.bincount(bps)

    out, chips = sp.apply(host, [st])
    man = seats.trimesh_to_manifold(out)
    assert man.status() == m3d.Error.NoError and len(man.decompose()) == 1, len(man.decompose())
    # through-hole Ø off a section 0.4 below the seat plane of a central stone, and open along the axis
    k = int(np.argmin(np.linalg.norm(P - [0, 0, R_OUT], axis=1)))
    f = frames[k]
    local = man.transform(np.linalg.inv(f)[:3])
    ds = []
    for poly in local.slice(-0.4).to_polygons():
        p = np.asarray(poly)
        if np.linalg.norm(p.mean(0)) < 0.05:
            a = 0.5 * abs(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1)))
            ds.append(2 * math.sqrt(a / math.pi))
    assert ds and abs(min(ds) - 0.45 * sizes[k]) < 0.02, ds
    iv = sp.metal_intervals(out, f[:3, 3][None] + 0.05 * f[:3, 2], -f[:3, 2][None], reach=3.0)[0]
    assert not iv or iv[0][0] > 2.0, iv  # nothing until the far side of the dome
    # skin between the stones
    skin = sp.skin_under(out, st)
    skin = skin[np.isfinite(skin)]
    assert np.mean((skin > 0.75) & (skin < 0.85)) >= 0.9, np.percentile(skin, [5, 50, 95])
    # gems: one per seat, never in the metal
    gems = seats.stone_solids([st])
    assert len(gems) == rep["stones"]

    # 2. melted input: the bumps are the stones' tops; S sits on them, seats go 0.33 D below
    bumps = P[::1]
    melted = dome(bumps)
    st2 = sp.surface_pave(sp.SurfaceRegion(melted, cap_mask(melted), smooth=1.0), D, skin=0.8)
    out2, _ = sp.apply(melted, [st2])
    seat2 = np.array([f[:3, 3] for f in st2.meta["seat_frames"]])
    bf = st2.meta["bead_frames"]
    base, axis = np.array([f[:3, 3] for f in bf]), np.array([f[:3, 2] for f in bf])
    pts = trimesh.sample.sample_surface(out2, 200_000, seed=0)[0]
    pts = pts[(pts[:, 2] > Z_CUT + 1.0)]
    # above the nearest seat's own plane by more than 0.15 (a melted bump stands 0.3 proud)
    near = cKDTree(seat2).query(pts)[1]
    proud = pts[np.linalg.norm(pts, axis=1) > np.linalg.norm(seat2[near], axis=1) + 0.15]
    _, j = cKDTree(base).query(proud, 3)
    rel = proud[:, None] - base[j]
    lateral = np.linalg.norm(rel - np.einsum("ikj,ikj->ik", rel, axis[j])[..., None] * axis[j], axis=2).min(1)
    far = lateral > st2.meta["bead_d"] / 2 + 0.05  # not on a bead pin: melted metal left standing
    assert far.mean() < 0.01, (len(proud), far.mean())
    # 3. a narrow strip: the lattice row offset puts two staggered rows where a centred seed sets one
    plate = trimesh.creation.box([12.0, 6.0, 1.0])
    strip = sp.SurfaceRegion(plate, lambda p: (np.abs(p[:, 1]) < 1.05) & (np.abs(p[:, 0]) < 5.0) & (p[:, 2] > 0.4),
                             smooth=0.8, outward=[0, 0, 1])
    pitch, mg = seats.pave_pitch(D), D / 2 + 0.05
    one = sp.hex_pack(strip, pitch, mg, seed_dir=[1, 0, 0])[0]
    two = sp.best_hex_pack(strip, pitch, mg, seed_dir=[1, 0, 0],
                           row_offsets=(0.0, math.sqrt(3) / 4))[0]
    assert len(two) >= 1.25 * len(one), (len(one), len(two))
    assert len(np.unique(np.round(two[:, 1], 2))) == 2, np.unique(np.round(two[:, 1], 2))  # two rows
    assert np.abs(two[:, 1]).max() <= 1.05 - mg + 0.01 and np.abs(two[:, 0]).max() <= 5.0 - mg + 0.01
    nn = cKDTree(two).query(two, 2)[0][:, 1]
    assert nn.min() >= pitch - 0.005, nn.min()
    print(f"surface_pave OK: dome {rep['stones']} stones ({rep['sizes']}), pitch {np.median(main_nn):.3f}, "
          f"tilt ≤ {tilt.max():.1f}°, hole {min(ds):.3f}, beads Ø{bd} ({np.mean(bps >= 3):.0%} ≥ 3), "
          f"skin p50 {np.median(skin):.3f}, 1 body; melted: {st2.meta['report']['stones']} stones, "
          f"no melted metal left above the seats; strip: {len(one)} → {len(two)} stones with the row offset")


if __name__ == "__main__":
    girdles_clear_on_a_dome()
    main()
