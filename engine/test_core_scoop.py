"""Self-check for complex_seats.core_scoop (#67, CB21). Offline, no Tripo credits.

A known-answer bangle in the shape of CB21's cuff: a band (bore R 12) with a gap closed by a thick head outside
the band, whose wrist face is tapered (it faces the axis but runs 3 mm radially, past lighten's 0.3 mm bore
tolerance, as Tripo's bumpy inner face does).
1. lighten.classify_faces conceals under half of the head's wrist face; complex_seats._wrist_faces conceals
   all of it (the wrist sees it) and nothing on the outer, top or side faces.
2. core_scoop at the head's core: a local open back from the wrist face, at least 20 mm³; every visible face
   keeps at least the wall (skin + 0.4, the 18k recommended 1.25 floor); one body, no sealed void; nothing is
   removed farther than `near` from the point except the channel straight out to the wrist.
3. At a point on the thin band there is nothing deep enough to scoop: None.

    uv run python engine/test_core_scoop.py
"""
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import complex_seats as CS  # noqa: E402
import lighten as LG  # noqa: E402

R_IN, R_OUT, H = 12.0, 13.6, 8.0


def bangle():
    band = trimesh.creation.annulus(R_IN, R_OUT, H, sections=256)
    cut = trimesh.creation.box((9.0, 6.0, H + 2), trimesh.transformations.translation_matrix((0, R_IN + 1.5, 0)))
    band = band.difference(cut)
    # the head: x ±5, outer face at y 20, wrist face tapered from y 12.6 (z −4) to y 15.6 (z +4)
    pts = np.array([[x, y, z] for x in (-5.0, 5.0) for (y, z) in
                    [(12.6, -H / 2), (15.6, H / 2), (20.0, -H / 2), (20.0, H / 2)]])
    head = trimesh.convex.convex_hull(pts)
    return band.union(head)


def check(ok, msg):
    print(("  ok  " if ok else "  FAIL") + " " + msg)
    return bool(ok)


def main():
    t0 = time.time()
    ok = True
    m = bangle()
    ok &= check(m.is_watertight and m.body_count == 1, f"synthetic bangle: one watertight body ({m.volume:.0f} mm³)")
    frame = LG.detect_frame(m, None)
    ok &= check(frame.kind == "ring" and abs(frame.radius - R_IN) < 0.5, f"bore found at R {frame.radius:.2f}")
    man = LG.as_manifold(m)
    tm = LG.to_trimesh(man)
    c, n = tm.triangles_center, tm.face_normals
    wrist = (np.abs(c[:, 0]) < 4.9) & (c[:, 1] > 12.7) & (n[:, 1] < -0.5)
    outer = (c[:, 1] > 19.9) & (n[:, 1] > 0.9)
    side = (c[:, 1] > 15.7) & (np.abs(n[:, 2]) > 0.9)
    a = tm.area_faces
    std, _ = LG.classify_faces(tm, frame, man)
    con, sd_ = CS._wrist_faces(tm, frame, man)
    share = lambda mask, sel: float(a[mask & sel].sum() / a[sel].sum())  # noqa: E731
    ok &= check(share(std, wrist) < 0.5, f"lighten conceals {share(std, wrist):.0%} of the tapered wrist face")
    ok &= check(share(con, wrist) > 0.95, f"_wrist_faces conceals {share(con, wrist):.0%} of it")
    ok &= check(share(con, outer) == 0 and share(con, side) == 0, "the outer and side faces stay visible")
    ok &= check(share(sd_, side) > 0.99, "the head's side faces keep the rail")

    core = np.array([0.0, 17.0, 0.0])
    out = CS.core_scoop(m, [core], skin=0.8, karat=18)
    ok &= check(out is not None, "core scoop cut at the head's core")
    if out is not None:
        new, rep = out
        ok &= check(rep["removed_mm3"] >= 20, f"removed {rep['removed_mm3']} mm³ (frame {rep['frame']})")
        ok &= check(rep["checks"]["passed"] and rep["checks"]["sealed_voids"] <= 0 and rep["checks"]["bodies_out"] == 1,
                    f"lighten checks pass: {rep['checks']}")
        ok &= check(rep["wall_mm"] >= 1.25 and rep["checks"]["min_wall_mm"] >= rep["wall_mm"] - 0.1,
                    f"wall {rep['checks']['min_wall_mm']} mm under the visible faces (≥ {rep['wall_mm']})")
        gone = m.difference(new)
        far = [p for p in gone.split(only_watertight=False) if np.linalg.norm(p.centroid - core) > CS.SCOOP["near"] + 3]
        ok &= check(not far, f"nothing cut away from the core ({len(far)} far pieces)")
        lo = gone.bounds[0][1] if len(gone.vertices) else 99
        ok &= check(lo < 15.6, f"the cavity opens on the wrist side (y from {lo:.1f})")
    ok &= check(CS.core_scoop(m, [[0.0, -12.8, 0.0]], skin=0.8, karat=18) is None, "the thin band: nothing to scoop")
    print(f"{'PASS' if ok else 'FAIL'} in {time.time() - t0:.0f} s")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
