"""Self-check for complex_seats._castability_guard: a flow FAIL closes no pavé back (#67, CB16/CB21). Offline,
no Tripo credits, seconds.

Closing the pavé backs near the hot spots the seats added barely moved the feeder count (CB21 33 → 32 and
30 → 34, CB16 40 → 41; limit 21.85) but pushed the melee skin median out of the designers' 0.55–0.95 (1.72,
1.69, 1.35). Known answers on a stubbed pipeline (castability, the pavé rebuild and the boolean replaced by
fakes with scripted verdicts, so only the guard's own logic runs):
1. A flow FAIL alone rebuilds nothing: the metal, settings and rows are unchanged, no back is closed, and
   flow_new is True (the scoop guard answers it next).
2. A thin web plus a flow FAIL: only the field near the thin web's location is closed, and the closing points
   are the thin web's alone; the field next to the hot spot keeps its open back.
3. A thin web alone is closed as before, and the round is measured again.
4. A field that the thin-plate rounds already closed in places (`closed_near` at radius 0.3, `exclude_near`)
   keeps those points when the guard closes it near a web: the build re-runs the guard after those rounds
   (CB21: they made two 0.10 wire webs the guard never measured), so the guard must not reopen them.

    uv run python engine/test_guard_flow.py
"""
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import castability  # noqa: E402
import complex_seats as CS  # noqa: E402

WEB, HOT = np.array([0.0, 0.0, 0.0]), np.array([10.0, 0.0, 0.0])  # field 0 sits at WEB, field 1 at HOT


class Metal:
    """A fake metal: its triangles carry the set of closed fields, which the fake castability reads."""
    def __init__(self, closed, ai=False):
        self.closed = frozenset(closed)
        self.triangles = np.zeros((1, 3, 3))
        self.triangles[0, 0, 0] = 0 if ai else sum(1 << f for f in self.closed) + 1


def setting(field, closed=False):
    at = np.eye(4)
    at[:3, 3] = WEB if field == 0 else HOT
    return SimpleNamespace(kind="surface_pave", stone_d=1.0, closed=closed,
                           meta={"field": field, "seat_frames": [at], "drains": []})


PRIOR, EXCL = np.array([[0.5, 0.0, 0.0]]), np.array([[0.7, 0.0, 0.0]])


def run(script, prior=False):
    """script(closed: frozenset | None) -> {check: verdict}, None for the AI form."""
    calls, closing, kws = [], [], []

    def analyse(tri, kind=None, scale=None):
        code = int(tri[0, 0, 0])
        closed = None if code == 0 else frozenset(f for f in range(8) if (code - 1) >> f & 1)
        calls.append(closed)
        checks = {}
        for k, verdict in script(closed).items():
            ck = {"verdict": verdict}
            if k == "flow" and verdict == "fail":
                ck.update(extremes={"hot_feeders": 33}, suggested_sprues=[{"reason": "hot spot", "point": list(HOT)}])
            if k == "thickness" and verdict == "fail":
                ck["locations"] = [{"level": "fail", "centre": list(WEB)}]
            checks[k] = ck
        return {"checks": checks}, None

    def pave_settings(mesh, det, g, *a, only=None, closed_near=None, **k):
        closing.append(np.asarray(closed_near))
        kws.append(k)
        return [setting(only[0], closed=True)], {}

    def apply(mesh, settings):
        m = Metal(s.meta["field"] for s in settings if s.closed)
        return m, len(m.closed)

    saved = castability.analyse, CS.pave_settings, CS.sp.apply, CS.finish
    castability.analyse, CS.pave_settings, CS.sp.apply = analyse, pave_settings, apply
    CS.finish = lambda m, eps=None: (m, {})
    try:
        sts = [setting(0), setting(1)]
        if prior:
            sts[0].meta.update(closed_near=(PRIOR, np.array([0.3])), exclude_near=EXCL, back="keep")
        det = SimpleNamespace(groups=[{"fields": [0, 1]}])
        rows = [{"group": "pave", "_settings": list(sts)}]
        closed_back, metal0 = [], Metal(())
        out = CS._castability_guard(Metal((), ai=True), metal0, sts, det, rows, "cz", 18, 0.8, None, closed_back,
                                    chips=0)
    finally:
        castability.analyse, CS.pave_settings, CS.sp.apply, CS.finish = saved
    return {"cast": out[0], "metal": out[1], "flow_new": out[3], "settings": sts, "rows": rows,
            "closed_back": closed_back, "calls": calls, "closing": closing, "metal0": metal0, "kws": kws}


def check(ok, msg):
    print(("  ok  " if ok else "  FAIL") + " " + msg)
    return bool(ok)


def main():
    t0 = time.time()
    ok = True

    r = run(lambda c: {"flow": "pass" if c is None else "fail", "thickness": "pass"})
    ok &= check(r["metal"] is r["metal0"] and not r["closing"] and r["closed_back"] == [] and r["cast"] is None,
                "1. flow FAIL alone: nothing rebuilt, no back closed")
    ok &= check(not any(s.closed for s in r["settings"] + r["rows"][0]["_settings"]), "1. settings and rows unchanged")
    ok &= check(r["flow_new"] is True and len(r["calls"]) == 2,
                f"1. flow_new {r['flow_new']} for the scoop guard, {len(r['calls'])} castability runs")

    def s2(c):
        if c is None:
            return {"flow": "pass", "thickness": "pass"}
        return {"flow": "fail", "thickness": "fail" if c == frozenset() else "pass"}
    r = run(s2)
    ok &= check(r["closed_back"] == [0] and r["metal"].closed == {0} and r["cast"] is not None,
                f"2. thin web + flow: only the field at the web closed ({r['closed_back']})")
    pts = np.concatenate(r["closing"]) if r["closing"] else np.zeros((0, 3))
    ok &= check(len(pts) and np.allclose(pts, WEB), f"2. closing points are the web's alone ({pts.tolist()})")
    ok &= check(r["flow_new"] is True, "2. flow still new: the scoop guard runs next")

    r = run(lambda c: {"flow": "pass", "thickness": "fail" if c == frozenset() else "pass"})
    ok &= check(r["closed_back"] == [0] and r["metal"].closed == {0} and len(r["calls"]) == 3
                and r["flow_new"] is False, f"3. thin web alone closed and re-measured ({len(r['calls'])} runs)")

    r = run(lambda c: {"flow": "pass", "thickness": "fail" if c == frozenset() else "pass"}, prior=True)
    cn = r["closing"][0] if r["closing"] else np.zeros((0, 3))
    cr = np.asarray(r["kws"][0].get("closed_r")) if r["kws"] else np.zeros(0)
    ex = r["kws"][0].get("exclude_near") if r["kws"] else None
    ok &= check(r["closed_back"] == [0] and len(cn) == 2 and np.allclose(cn[0], PRIOR[0]) and np.allclose(cn[1], WEB)
                and np.allclose(cr, [0.3, 2.5]) and ex is not None and np.allclose(ex, EXCL),
                f"4. earlier closures kept: points {cn.tolist()}, radii {cr.tolist()}, excluded kept")

    ok &= check(r["kws"] and r["kws"][0].get("back") == "keep",
                "5. a back kept because opening it severed the piece stays kept in a guard round (STONES-11)")

    print(f"{'PASS' if ok else 'FAIL'} ({time.time() - t0:.1f} s)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
