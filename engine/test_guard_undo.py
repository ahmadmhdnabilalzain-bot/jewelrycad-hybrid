"""Self-check for complex_seats._castability_guard's undo of flow-only rounds (#67, CB16/CB21). Offline, no
Tripo credits, seconds.

On CB21 closing the pavé backs near the hot spots took the feeders 33 → 32 (flow still FAIL, limit 21.85) and
the melee skin median to 1.72; on CB16 it closed both backs and the skin went to 1.35 (designers 0.55–0.95).
Known answers on a stubbed pipeline (castability, the pavé rebuild and the boolean replaced by fakes whose
verdicts are scripted, so only the guard's own logic runs):
1. A flow-only round whose rebuild still fails flow is undone: the open-back settings, rows, metal, chips and
   closed-back list come back, the report says nothing changed, flow_new stays True (the scoop guard runs next),
   and the undo is logged with the feeder counts.
2. A flow-only round whose rebuild passes flow is kept.
3. A thin-web round (a located FAIL) is kept without the extra measurement, as before.
4. A thin-web round, then a flow-only round that does not fix flow: only the second round is undone.

    uv run python engine/test_guard_undo.py
"""
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import castability  # noqa: E402
import complex_seats as CS  # noqa: E402


class Metal:
    """A fake metal: its triangles carry the set of closed fields, which the fake castability reads."""
    def __init__(self, closed):
        self.closed = frozenset(closed)
        self.triangles = np.zeros((1, 3, 3))
        self.triangles[0, 0, 0] = sum(1 << f for f in self.closed) + 1  # 0 = the AI form


def setting(field, closed=False):
    return SimpleNamespace(kind="surface_pave", stone_d=1.0, closed=closed,
                           meta={"field": field, "seat_frames": [np.eye(4)], "drains": []})


def run(script, rounds=2):
    """script(closed: frozenset | None) -> {check: verdict}, None for the AI form. Returns the guard's outputs."""
    calls = []
    metals = {}

    def analyse(tri, kind=None, scale=None):
        code = int(tri[0, 0, 0])
        closed = None if code == 0 else frozenset(f for f in range(8) if (code - 1) >> f & 1)
        calls.append(closed)
        v = script(closed)
        checks = {}
        for k, verdict in v.items():
            ck = {"verdict": verdict}
            if k == "flow":
                n = {"pass": 7, "fail": 33}[verdict] - len(closed or ())
                ck.update(extremes={"hot_feeders": n},
                          suggested_sprues=[{"reason": "hot spot", "point": [0.0, 0.0, 0.0]}] if closed is not None
                          and verdict == "fail" else [])
            if k == "thickness" and verdict == "fail":
                ck["locations"] = [{"level": "fail", "centre": [0.0, 0.0, 0.0]}]
            checks[k] = ck
        return {"checks": checks}, None

    def pave_settings(mesh, det, g, *a, only=None, **k):
        return [setting(only[0], closed=True)], {}

    def apply(mesh, settings):
        m = Metal(s.meta["field"] for s in settings if s.closed)
        metals[m.closed] = m
        return m, len(m.closed)

    saved = castability.analyse, CS.pave_settings, CS.sp.apply, CS.finish
    castability.analyse, CS.pave_settings, CS.sp.apply = analyse, pave_settings, apply
    CS.finish = lambda m, eps=None: (m, {})
    try:
        mesh = Metal(())
        mesh.triangles[0, 0, 0] = 0
        sts = [setting(0), setting(1)]
        det = SimpleNamespace(groups=[{"fields": [0, 1]}])
        rows = [{"group": "pave", "_settings": list(sts)}, {"group": "centre"}]
        closed_back, log = [], []
        metal0 = Metal(())
        out = CS._castability_guard(mesh, metal0, sts, det, rows, "cz", 18, 0.8, None, closed_back, rounds=rounds,
                                    chips=0, log=log)
    finally:
        castability.analyse, CS.pave_settings, CS.sp.apply, CS.finish = saved
    return {"cast": out[0], "metal": out[1], "chips": out[2], "flow_new": out[3], "settings": sts, "rows": rows,
            "closed_back": closed_back, "log": log, "calls": calls, "metal0": metal0}


def check(ok, msg):
    print(("  ok  " if ok else "  FAIL") + " " + msg)
    return bool(ok)


def main():
    t0 = time.time()
    ok = True

    # 1. flow fails on the seated piece and still fails with the backs closed
    r = run(lambda c: {"flow": "pass" if c is None else "fail", "thickness": "pass"})
    ok &= check(r["metal"] is r["metal0"] and r["chips"] == 0, "1. undone: the open-back metal comes back")
    ok &= check(not any(s.closed for s in r["settings"]) and not any(s.closed for s in r["rows"][0]["_settings"])
                and "_settings" not in r["rows"][1], "1. settings and rows restored, the row without seats untouched")
    ok &= check(r["closed_back"] == [] and r["cast"] is None and r["flow_new"] is True,
                f"1. no closed backs, nothing changed, flow_new {r['flow_new']} (the scoop guard runs next)")
    ok &= check(len(r["log"]) == 1 and r["log"][0]["feeders"] == [33, 31] and r["log"][0]["fields"] == [0, 1],
                f"1. logged {r['log']}")
    ok &= check(len(r["calls"]) == 3, f"1. one extra measurement only ({len(r['calls'])} castability runs)")

    # 2. closing the backs makes flow pass
    r = run(lambda c: {"flow": "fail" if c == frozenset() else "pass"})
    ok &= check(r["metal"].closed == {0, 1} and r["closed_back"] == [0, 1] and r["cast"] is not None,
                "2. kept: both backs closed")
    ok &= check(r["flow_new"] is False and r["log"] == [], f"2. flow_new {r['flow_new']}, nothing undone")

    # 3. a thin web (located FAIL) that closing fixes: kept, as before
    r = run(lambda c: {"flow": "pass", "thickness": "fail" if c == frozenset() else "pass"})
    ok &= check(r["metal"].closed == {0, 1} and r["log"] == [], "3. thin-web round kept")
    ok &= check(len(r["calls"]) == 3, f"3. measured as before ({len(r['calls'])} castability runs)")

    # 3b. a thin web on the last round is not re-measured (rounds=1): flow_new True for the scoop guard
    r = run(lambda c: {"flow": "pass", "thickness": "fail" if c is not None else "pass"}, rounds=1)
    ok &= check(r["metal"].closed == {0, 1} and len(r["calls"]) == 2 and r["flow_new"] is True,
                f"3b. last thin-web round kept unmeasured ({len(r['calls'])} runs)")

    # 4. thin web + flow; closing fixes the web but not flow: round 2 is flow-only and undone, round 1 kept
    def s4(c):
        if c is None:
            return {"flow": "pass", "thickness": "pass"}
        return {"flow": "fail", "thickness": "fail" if c == frozenset() else "pass"}
    r = run(s4)
    ok &= check(r["metal"].closed == {0, 1} and r["closed_back"] == [0, 1] and r["cast"] is not None,
                "4. round 1 (thin web + flow) kept")
    ok &= check(len(r["log"]) == 1 and r["log"][0]["round"] == 2, f"4. round 2 (flow only) undone: {r['log']}")

    print(f"{'PASS' if ok else 'FAIL'} ({time.time() - t0:.1f} s)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
