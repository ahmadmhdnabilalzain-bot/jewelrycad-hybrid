"""Self-check for complex_seats' feed rails (#67, CB16/CB21). Offline, no Tripo credits, a few seconds.

1. rail_paths: on a 40 × 6 × 2.5 mm bar (a cuff's section unrolled) the path from a hot spot at one end to a feeder
   at the other runs the bar's length (geodesic ≈ the straight distance) and ends at both points.
2. rail_sites: a pavé field across the bar's top face; the rail closes the seats along the path (the row of stones
   it follows, end to end), never the rows beyond the snap distance.
3. hot_spots / hot_count read a castability report; _flow_guard does nothing when the AI form itself is over the
   proven limit (the flow is not the pavé's fault) or when the seated piece is within it.

    uv run python engine/test_flow_rails.py
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import castability  # noqa: E402
import complex_seats as cs  # noqa: E402


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    return bool(cond)


def bar():
    m = trimesh.creation.box((40.0, 6.0, 2.5))
    return trimesh.Trimesh(*trimesh.remesh.subdivide_to_size(m.vertices, m.faces, 0.5))


def field(pitch=1.5):
    """Seat frames on the bar's top face (z = 1.25), a hex grid over x −18…18, y −2…2."""
    frames = []
    for j, y in enumerate(np.arange(-2.0, 2.01, pitch * 0.866)):
        for x in np.arange(-18.0 + (pitch / 2 if j % 2 else 0), 18.01, pitch):
            f = np.eye(4)
            f[:3, 3] = (x, y, 1.25)
            frames.append(f)
    return SimpleNamespace(kind="surface_pave", meta={"seat_frames": frames, "report": {"pitch_rule": pitch}})


def report(points, limit=21.85, count=None):
    sp = [{"point": list(p), "reason": "hot spot"} for p in points] + [{"point": [0, 0, 0], "reason": "fill length"}]
    return {"checks": {"flow": {"suggested_sprues": sp, "hot_feeder_limit": limit,
                                "hot_spot_sprues_max_per_part": len(points) if count is None else count}}}


def main():
    ok = True
    m = bar()
    start, anchor = np.array([19.0, -0.7, 1.25]), np.array([-19.0, -0.7, 1.25])  # along the field's 2nd row
    paths = cs.rail_paths(m, [start], [anchor])
    ok &= check(len(paths) == 1, "one path per hot spot")
    p = paths[0]
    ok &= check(np.linalg.norm(p[0] - start) < 0.5 and np.linalg.norm(p[-1] - anchor) < 0.5,
                "the path runs from the hot spot to the feeder")
    L = float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())
    ok &= check(38.0 <= L <= 38.0 * 1.15, f"geodesic length {L:.1f} ≈ 38 (straight along the top)")
    ok &= check(cs.rail_paths(m, [], [anchor]) == [] and cs.rail_paths(m, [start], []) == [], "no points: no path")

    st = field()
    other = SimpleNamespace(kind="seat_only", meta={})
    sites = cs.rail_sites([st, other], paths, snap=0.8)
    fr = np.array([f[:3, 3] for f in st.meta["seat_frames"]])
    s = sites[0]
    ok &= check(len(sites[1]) == 0, "only surface_pave settings take rails")
    ok &= check(len(s) and np.ptp(s[:, 0]) > 30, f"the rail runs the field's length ({len(s)} sites)")
    ok &= check(len(s) and np.abs(s[:, 1] + 0.7).max() <= 0.8, "the rail keeps to the path (within the snap)")
    ok &= check(len(s) < len(fr) / 2, f"the rest of the field stays open ({len(s)} of {len(fr)})")

    hs = [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]
    ok &= check(cs.hot_spots(report(hs)).shape == (2, 3) and cs.hot_count(report(hs, count=7)) == 7,
                "hot spots and count read from the flow report")
    ok &= check(cs.hot_spots({}).shape == (0, 3) and cs.hot_count({}) == 0, "no flow report: nothing")

    calls = []
    real = castability.analyse
    castability.analyse = lambda *a, **k: (calls.append(1), (report(hs, count=5), None))[1]
    try:
        metal, chips, rep = cs._flow_guard(m, m, [st], None, [], "cz", 18, 0.8, None, [], report(hs, count=30))
        ok &= check(rep is None and metal is m and not calls, "AI form over the limit: not the pavé's fault, no rails")
        metal, chips, rep = cs._flow_guard(m, m, [st], None, [], "cz", 18, 0.8, None, [], report(hs, count=4))
        ok &= check(rep == {"before": 4, "seated": 5, "limit": 21.85, "rounds": [], "after": 5} and metal is m,
                    "seated piece within the limit: measured, no rails")
    finally:
        castability.analyse = real
    print("test_flow_rails:", "all checks passed" if ok else "FAILED")
    return ok


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
