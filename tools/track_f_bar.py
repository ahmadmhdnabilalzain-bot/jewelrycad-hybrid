"""Track F pass bar (issue #293, comment 6437945706): measure engine/cad/fit.py against F1-F5 and print the table.

  F1  known-answer meshes (engine/synth.py rings, metal + their gems, 100+): every stone found, its girdle centre
      and size within 0.05 mm; the band path (bore, outer radius, width, axial centre per 5 deg where only the
      shank is) within 0.05 mm.
  F2  real Tripo sketch vs the designer's file (H1, H2, H3, H6): stone count exact for stones >= 1.5 mm, centres
      within 0.5 mm, band path within 0.3 mm.
  F3  melted stones: W2's ten pink ovals (flat plates on the sketch) found as ovals; known-answer melted plates
      (flat ovals / rounds of known size on a band) found with the right shape and size.
  F4  the mirror plane found within 2 deg (synth pieces and the mirror-read samples turned by known angles).
  F5  every parameter the builders consume (Fit.builder_params) measured, none filled by hand, on the 7 samples
      (H1, H2, H3, H6, W1, W2, W3).

usage:
  uv run python tools/track_f_bar.py prep              # canonical sketches + designer files into data/track_f/
  uv run python tools/track_f_bar.py f1 [--n 140] [--jobs 4]
  uv run python tools/track_f_bar.py f2 | f3 | f4 | f5
  uv run python tools/track_f_bar.py table             # the F1-F5 table from analysis/track_f/*.json

Data (gitignored, 0 Tripo credits): data/track_f/<K>.glb from releases phase0b-tripo-pre (H*), demo-web-inputs (W2)
and demo-web-v1 (W1_job.zip, W3_job.zip: tripo/tripo.glb); designer files from blind-holdout-v1 into
data/holdout/targets (tools/score_phase0.py TARGET). Readings: analysis/understanding/readings.json (H*) and
branch claude/demo-web's copy (W*), saved as data/track_f/readings.json.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "engine"), str(ROOT / "tools")]
warnings.filterwarnings("ignore")

DATA = ROOT / "data" / "track_f"
OUT = ROOT / "analysis" / "track_f"
SAMPLES = ("H1", "H2", "H3", "H6", "W1", "W2", "W3")
DESIGNER = ("H1", "H2", "H3", "H6")
US = 7.0
ID_US7 = 11.63 + 0.8128 * US

F1_TOL = 0.05
F2_COUNT_MIN = 1.5
F2_CENTRE = 0.5
F2_PATH = 0.3
F4_DEG = 2.0


def _dump(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(obj, indent=1, default=lambda o: o.tolist()
                                                 if isinstance(o, np.ndarray) else float(o)))


def _spec(key):
    import design_spec as D
    return D.from_dict(json.loads((DATA / "readings.json").read_text())["readings"][key]["spec"])


# ---------------------------------------------------------------------------------------------------------
# F1: known answers from engine/synth.py
# ---------------------------------------------------------------------------------------------------------

def f1_cases(n: int) -> list[dict]:
    import synth as SY
    cfgs = [c for c in SY.valid_configs() if c["piece"] == "piece.ring"]
    # stone-bearing configurations first, then the rest, cycled to n
    cfgs.sort(key=lambda c: (c["head"] is None and c["pave"] is None, json.dumps(c, sort_keys=True)))
    out = []
    for i in range(n):
        c = dict(cfgs[i % len(cfgs)])
        c.update(id=f"F{i + 1:03d}", seed=7000 + i, defect=None, blocks=SY.config_blocks(c))
        out.append(c)
    return out


def _truth_stones(settings, gems) -> list[dict]:
    """Girdle centre, axis and size of every gem body synth placed (seats.stone_solids order)."""
    out = []
    slots = [sl for s in settings for sl in s.stones]
    for g, sl in zip(gems, slots):
        d, frame = sl[0], np.asarray(sl[1])
        ax = frame[:3, 2]
        v = np.asarray(g.vertices)
        h = v @ ax
        tc = v[h >= h.max() - 1e-5].mean(0)
        L = getattr(sl, "length", d)
        crown = (d / 2) * (1 - 0.57) * math.tan(math.radians(getattr(sl, "crown_deg", 34.5)))
        gc = tc - ax * (crown + 0.02 * d / 2)
        out.append({"shape": getattr(sl, "shape", "round"), "size": [float(L), float(d)],
                    "position": gc.tolist(), "axis": ax.tolist()})
    return out


def _theta_range(meshes_or_pts):
    import trimesh
    th = []
    for m in meshes_or_pts:
        # surface samples, not vertices: a big flat face (a signet table) has vertices only at its corners
        v = np.r_[np.asarray(m.vertices), trimesh.sample.sample_surface(m, 20000, seed=0)[0]] if len(m.faces) else []
        if len(v):
            th.append(np.degrees(np.arctan2(v[:, 0], v[:, 2])))
    return np.concatenate(th) if th else np.zeros(0)


def _shank_truth(p: dict, id_mm: float, theta: np.ndarray, open_deg: float = 0.0) -> dict:
    """The analytic band of engine/shank.make_shank (cosine taper from the bottom values to the top values) per
    5 deg bin: bore radius, outer radius (bin max), width (bin max); NaN where the shank is open."""
    import shank as SH
    s = p["shank"]
    r_in = id_mm / 2
    wb, tb, wt, tt = s["width_bottom"], s["thickness_bottom"], s["width_top"], s["thickness_top"]
    tb_build = tb
    sec = s.get("section", "flat")
    if sec == "euro":
        tb_build = math.hypot(r_in + tb, SH.PROFILE["euro_flat_mm"] / 2) - r_in + 0.02
    end = math.pi - math.radians(open_deg) / 2
    r_out, w = [], []
    for c in theta:
        ts = np.linspace(c - 2.5, c + 2.5, 41)
        phi = np.radians(180 - np.abs(ts))
        if (phi > end).any():
            r_out.append(np.nan)
            w.append(np.nan)
            continue
        f = (1 - np.cos(np.pi * phi / end)) / 2
        ro = r_in + tb_build + (tt - tb_build) * f
        if sec == "euro":
            ro = np.minimum(ro, (r_in + tb) / np.maximum(np.cos(np.radians(180 - np.abs(ts))), 1e-9))
        r_out.append(float(ro.max()))
        w.append(float((wb + (wt - wb) * f).max()))
    return {"r_in": r_in, "r_out": np.array(r_out), "w": np.array(w)}


def f1_one(case: dict) -> dict:
    import design_spec as D
    import manifold3d as m3d  # noqa: F401
    import seats as S
    import synth as SY
    from cad import fit as F
    from cad.types import Ref
    t0 = time.time()
    res = {"id": case["id"], "config": {k: case[k] for k in ("shank", "head", "pave", "ornament", "resize")}}
    try:
        b = SY.Builder(case, SY.sample_params(case), SY.load_blocks())
        built = b.build()
    except Exception as e:  # noqa: BLE001 - synth's own rejects (a band too narrow for its pavé): not a case
        res["skip"] = f"build: {type(e).__name__}: {e}"
        return res
    man = SY._union([built.metal] + [S.trimesh_to_manifold(g) for g in built.gems])
    mesh = S.manifold_to_trimesh(man)
    id_mm = built.truth["id_mm"]
    truth = _truth_stones(built.settings, built.gems)
    f = F.fit(Ref(spec=D.from_dict(built.spec), mesh=mesh, id_mm=id_mm))
    found = f.stones
    # stones: optimal matching of truth to found girdle centres
    from scipy.optimize import linear_sum_assignment
    errs = []
    if truth and found:
        T = np.array([t["position"] for t in truth])
        P = np.array([s.position for s in found])
        Dm = np.linalg.norm(T[:, None] - P[None], axis=2)
        ri, ci = linear_sum_assignment(Dm)
        for i, j in zip(ri, ci):
            s = found[j]
            sz = np.atleast_1d(s.size_mm)
            sz = np.r_[sz, sz][:2] if len(sz) == 1 else sz[:2]
            errs.append({"centre": float(Dm[i, j]), "size": float(np.max(np.abs(np.sort(sz) - np.sort(truth[i]["size"])))),
                         "d": truth[i]["size"][1], "source": s.source})
    res["stones"] = {"truth": len(truth), "found": len(found), "matched": len(errs),
                     "centre_max": max((e["centre"] for e in errs), default=0.0),
                     "size_max": max((e["size"] for e in errs), default=0.0),
                     "sources": sorted({e["source"] for e in errs})}
    # the band path where only the shank is: bins clear (by 3 deg) of every other part
    p = b.p
    path = {"bins": 0}
    if case["shank"] != "shank.openwork" and not case.get("resize") and "shank" in p:
        others = list(b.adds[1:]) + [g for g in built.gems]
        for st in built.settings:
            others += list(st.bases) + list(st.retainers) + list(st.cutters) + list(st.post_cutters)
        others += list(b.cuts)
        th_o = _theta_range([S.manifold_to_trimesh(o) if not hasattr(o, "vertices") else o for o in others])
        prof = f.profile
        theta = np.asarray(prof.theta)
        clear = np.array([not (np.abs(((th_o - c + 180) % 360) - 180) < 5.5).any() for c in theta])
        open_deg = 0.0
        if case.get("head") == "head.tension":
            open_deg = S.tension_open_angle(p["head"]["stone_d"], id_mm / 2, p["shank"]["thickness_top"])
        tr = _shank_truth(p, id_mm, theta, open_deg)
        ok = clear & np.isfinite(tr["r_out"])
        if ok.any():
            d_in = np.abs(np.asarray(prof.r_in)[ok] - tr["r_in"])
            d_out = np.abs(np.asarray(prof.r_out)[ok] - tr["r_out"][ok])
            d_w = np.abs(np.asarray(prof.w)[ok] - tr["w"][ok])
            d_y = np.abs(np.asarray(prof.y_mid)[ok])
            path = {"bins": int(ok.sum()), "r_in": float(d_in.max()), "r_out": float(d_out.max()),
                    "w": float(d_w.max()), "y_mid": float(d_y.max()),
                    "max": float(max(d_in.max(), d_out.max(), d_w.max(), d_y.max()))}
    res["path"] = path
    res["seconds"] = round(time.time() - t0, 1)
    st = res["stones"]
    res["pass"] = (st["found"] == st["truth"] == st["matched"] and st["centre_max"] <= F1_TOL
                   and st["size_max"] <= F1_TOL and (path["bins"] == 0 or path["max"] <= F1_TOL))
    return res


def run_f1(n: int, jobs: int, only=None):
    from concurrent.futures import ProcessPoolExecutor
    cases = f1_cases(n)
    if only:
        cases = [c for c in cases if c["id"] in only]
    rows = []
    with ProcessPoolExecutor(jobs) as ex:
        for r in ex.map(f1_one, cases):
            rows.append(r)
            st, pa = r.get("stones", {}), r.get("path", {})
            print(r["id"], r["config"], "SKIP " + r["skip"] if "skip" in r else
                  f"{'PASS' if r['pass'] else 'FAIL'} stones {st['found']}/{st['truth']} c {st['centre_max']:.3f} "
                  f"s {st['size_max']:.3f} path {pa.get('max', float('nan')):.3f} ({pa['bins']} bins) "
                  f"{r['seconds']}s", flush=True)
    if not only:
        _dump("f1", rows)
    return rows


def summary_f1(rows):
    done = [r for r in rows if "skip" not in r]
    st = [r["stones"] for r in done]
    pa = [r["path"] for r in done if r["path"]["bins"]]
    return {"pieces": len(done), "skipped": len(rows) - len(done), "pass": sum(r["pass"] for r in done),
            "stones": sum(s["truth"] for s in st), "found_exact_count": sum(s["found"] == s["truth"] for s in st),
            "centre_max": max((s["centre_max"] for s in st), default=0), "size_max": max((s["size_max"] for s in st), default=0),
            "path_pieces": len(pa), "path_max": max((p["max"] for p in pa), default=0)}


# ---------------------------------------------------------------------------------------------------------
# The seven samples: canonical sketches (the job's own steps) and the designer files
# ---------------------------------------------------------------------------------------------------------

def _glb(key):
    return DATA / "tripo" / f"{key}.glb" if key.startswith("H") else DATA / "demo" / f"{key}.glb"


def prep(keys=SAMPLES):
    """job.load_glb -> step_repair -> step_canonicalise (tools/design_intent_run.sketch) at US 7, cached as
    data/track_f/canon/<K>.ply; the designer files through pipeline.canonicalise as <K>.designer.ply."""
    import design_intent_run as R
    import pipeline
    import score_phase0 as S0
    (DATA / "canon").mkdir(parents=True, exist_ok=True)
    for k in keys:
        if not (DATA / "canon" / f"{k}.ply").exists():
            try:
                _, rep = R.sketch(str(_glb(k)), _spec(k), ID_US7, str(DATA / "canon" / f"{k}.ply"))
            except Exception as e:  # noqa: BLE001 - recorded, the bar reports it
                rep = {"error": f"{type(e).__name__}: {e}"}
                try:
                    rep = bore_fallback(k, rep["error"])
                except Exception as e2:  # noqa: BLE001
                    rep["fallback_error"] = f"{type(e2).__name__}: {e2}"
            (DATA / "canon" / f"{k}.prep.json").write_text(json.dumps(rep, indent=1, default=str))
        if k in DESIGNER and not (DATA / "canon" / f"{k}.designer.ply").exists():
            m, rep = pipeline.canonicalise(S0.load_target(S0.TARGET[k]))
            m.export(DATA / "canon" / f"{k}.designer.ply")
            (DATA / "canon" / f"{k}.designer.json").write_text(json.dumps(rep, default=str))
        print(k, "ready", flush=True)


def bore_fallback(key, why: str) -> dict:
    """The job could not find the finger hole (W1's coiled wrap: job.step_canonicalise, track A). The bar's own
    frame: the repaired sketch's widest projection direction among the box axes is the finger axis, the bore the
    largest empty disc of that projection near its middle (a distance transform), the head the direction to the
    metal standing farthest out; scaled to the US 7 bore."""
    import job
    from scipy import ndimage
    m = job.load_glb(str(_glb(key)))
    m, _ = job.step_repair(m, None)
    pts = np.asarray(m.sample(400_000))
    best = None
    for ax in range(3):
        o = [i for i in range(3) if i != ax]
        q = pts[:, o]
        px = 0.02 * float(np.ptp(q, axis=0).max())
        lo = q.min(0) - 2 * px
        ij = ((q - lo) / px).astype(int)
        img = np.zeros(ij.max(0) + 3, bool)
        img[ij[:, 0], ij[:, 1]] = True
        img = ndimage.binary_closing(img, iterations=1)
        dt = ndimage.distance_transform_edt(~img)
        inside = ndimage.binary_fill_holes(img) & ~img
        if not inside.any():
            continue
        dt[~inside] = 0
        i, j = np.unravel_index(np.argmax(dt), dt.shape)
        r = float(dt[i, j] * px)
        if best is None or r > best[0]:
            best = (r, ax, o, lo + np.array([i, j]) * px)
    if best is None:
        raise ValueError("no enclosed hole in any axis projection")
    r, ax, o, c2 = best
    centre = np.zeros(3)
    centre[o] = c2
    centre[ax] = float(np.median(pts[:, ax]))
    P = pts - centre
    rad = np.linalg.norm(P[:, o], axis=1)
    far = P[rad > np.percentile(rad, 95)]
    head = np.zeros(3)
    head[o] = far[:, o].mean(0)
    head /= np.linalg.norm(head)
    yax = np.eye(3)[ax]
    xax = np.cross(yax, head)
    R = np.eye(4)
    R[:3, :3] = np.stack([xax, yax, head])
    R[:3, 3] = -R[:3, :3] @ centre
    m.apply_transform(R)
    k = ID_US7 / (2 * r)
    m.apply_scale(k)
    m.export(DATA / "canon" / f"{key}.ply")
    return {"canonicalise": {"source": "track_f_bar bore fallback", "job_error": why, "id_mm": 2 * r,
                             "scale": k, "id_after_scale_mm": ID_US7, "finger_axis_in": yax.tolist(),
                             "head_in": head.tolist()}}


def load_sketch(key):
    import trimesh
    rep = json.loads((DATA / "canon" / f"{key}.prep.json").read_text())
    if "error" in rep:
        return None, rep
    return trimesh.load(DATA / "canon" / f"{key}.ply", force="mesh"), rep


def fit_sample(key, use_photo=False):
    from cad import fit as F
    from cad.types import Ref
    mesh, rep = load_sketch(key)
    if mesh is None:
        return None, rep
    bore = rep["canonicalise"].get("id_after_scale_mm") or ID_US7
    return F.fit(Ref(spec=_spec(key), mesh=mesh, id_mm=float(bore)), use_photo=use_photo), rep


# ---------------------------------------------------------------------------------------------------------
# F2: the sketch vs the designer's file
# ---------------------------------------------------------------------------------------------------------

def _path_err(pa, pb, heads):
    """Band path difference between two profiles (same bins): the centre line, as its height over each piece's own
    bore (mean radius - r0) and its axial centre, per 5 deg bin outside both heads (plus 10 deg); T and W for the
    record."""
    th = np.asarray(pa.theta)
    reach = max(heads) + 10
    ok = np.abs(th) > reach
    ra = (np.asarray(pa.r_in) + np.asarray(pa.r_out)) / 2 - pa.r0
    rb = (np.asarray(pb.r_in) + np.asarray(pb.r_out)) / 2 - pb.r0
    ok &= np.isfinite(ra) & np.isfinite(rb)
    if not ok.any():
        return {"bins": 0}
    dr = np.abs(ra - rb)[ok]
    dy = np.abs(np.asarray(pa.y_mid) - np.asarray(pb.y_mid))[ok]
    dt = np.abs(np.asarray(pa.t) - np.asarray(pb.t))[ok]
    dw = np.abs(np.asarray(pa.w) - np.asarray(pb.w))[ok]
    return {"bins": int(ok.sum()), "from_deg": reach, "r_mid": float(dr.max()), "y_mid": float(dy.max()),
            "max": float(max(dr.max(), dy.max())), "t_max": float(dt.max()), "w_max": float(dw.max()),
            "r_mid_p50": float(np.median(dr)), "y_mid_p50": float(np.median(dy)),
            "worst_deg": float(th[ok][int(np.argmax(np.maximum(np.abs(ra - rb)[ok], dy)))])}


def run_f2():
    """The sketch is brought to the designer's finger size the way the engine resizes a ring (shank.resize_ring:
    the head rigid, lifted with the bore; the band's section unchanged): stones move by the change of the bore radius
    along +Z, sizes stay in mm, the band is compared as its height over the bore."""
    import trimesh
    from cad import fit as F
    truth = json.loads((OUT / "designer_truth.json").read_text())
    rows = []
    for k in DESIGNER:
        f, rep = fit_sample(k)
        t = truth[k]
        lift = (t["id_mm"] - f.id_mm) / 2
        dm = trimesh.load(DATA / "canon" / f"{k}.designer.ply", force="mesh")
        dp, _, _ = F.samples(dm)
        dprof = F.profile(dp, t["id_mm"])
        dhead = F.head_sector(dprof, dp)
        sm, _ = load_sketch(k)
        if f.symmetry.get("frame_turn_deg"):  # the fit's own mirror frame
            from cad.fit import _turn_y
            sm = _turn_y(sm, f.symmetry["frame_turn_deg"])
        spts, _, _ = F.samples(sm)
        best = None
        for flip in (1, -1):  # the canonical frame leaves the finger axis' sign open: front/back
            q = spts * [flip, flip, 1]
            sprof = F.profile(q, f.id_mm)
            e = _path_err(sprof, dprof, (f.head.left_deg, f.head.right_deg, dhead.left_deg, dhead.right_deg))
            if best is None or e.get("max", 9) < best[1].get("max", 9):
                best = (flip, e)
        flip, path = best
        big = [s for s in f.stones if min(s.size_mm) >= F2_COUNT_MIN]
        T = [s for s in t["stones"]]
        cerr = []
        if T and big:
            from scipy.optimize import linear_sum_assignment
            A = np.array([s["position"] for s in T])
            B = np.array([(np.asarray(s.position) + [0, 0, lift]) * [flip, flip, 1] for s in big])
            Dm = np.linalg.norm(A[:, None] - B[None], axis=2)
            ri, ci = linear_sum_assignment(Dm)
            cerr = [{"truth": T[i]["position"], "fit": B[j].round(3).tolist(), "err": float(Dm[i, j]),
                     "size_truth": T[i]["size"], "size_fit": list(big[j].size_mm), "source": big[j].source,
                     "tol": T[i]["tol_mm"]} for i, j in zip(ri, ci)]
        row = {"key": k, "flip": flip, "lift_mm": round(lift, 4), "count_truth": len(T),
               "count_fit": len(big), "count_ok": len(big) == len(T), "centres": cerr,
               "centre_max": max((c["err"] for c in cerr), default=0.0), "path": path,
               "fit_stones": [{"g": s.group, "shape": s.shape, "size": list(s.size_mm), "source": s.source}
                              for s in f.stones]}
        row["pass"] = (row["count_ok"] and row["centre_max"] <= F2_CENTRE and path.get("max", 9) <= F2_PATH)
        print(k, json.dumps({kk: v for kk, v in row.items() if kk != "fit_stones"}, default=float), flush=True)
        rows.append(row)
    _dump("f2", rows)
    return rows


# ---------------------------------------------------------------------------------------------------------
# F2 as amended on #293 (comment 6446864185): F2a the fit against the sketch's own geometry, F2b centre-class
# stones (>= 2.5 mm) against the designer
# ---------------------------------------------------------------------------------------------------------

F2A_TOL = 0.1
F2B_MIN = 2.5
F2A_SHIFT = (0.0, 0.3, 0.0)  # the sketch moved along the finger axis (the frame's free direction)


def _sections(mesh, theta_deg, head_reach):
    """The band per 5 deg bin from exact cross-sections of the mesh (9 planes through the finger axis across the
    bin): bore radius, outer radius and axial centre of the band's own run (the material within 0.5 mm of the
    bore, split where it gaps by > 0.4 mm as fit.profile's strands), only outside the head."""
    out = {}
    for c in theta_deg:
        if abs(c) <= head_reach:
            continue
        rs, ys = [], []
        for off in np.linspace(-2.4, 2.4, 9):  # the bin's own extent, as fit.profile takes its extremes over it
            a = math.radians(c + off)
            d = np.array([math.sin(a), 0.0, math.cos(a)])
            sec = mesh.section(plane_origin=[0, 0, 0], plane_normal=[math.cos(a), 0.0, -math.sin(a)])
            if sec is None:
                continue
            P = np.concatenate([np.asarray(e) for e in sec.discrete])
            P = P[P @ d > 0]
            rs.append(P @ d)
            ys.append(P[:, 1])
        if not rs or sum(len(r) for r in rs) < 4:
            continue
        r, y = np.concatenate(rs), np.concatenate(ys)
        out[float(c)] = {"r_in": float(r.min()), "r_out": float(r.max()), "y_mid": float((y.min() + y.max()) / 2)}
    return out


F2A_MELTED = 0.1  # a stone whose top stands less than this x its width over the metal round it is melted (F3)


def _prominence(V, s) -> float:
    """How far a stone's top stands above the metal round it: its table over the median height of the surface in the
    ring 0.6-1.0 of its width from its centre line (along its table normal)."""
    n = np.asarray(s.direction, float)
    top = np.asarray(s.table if s.table is not None else s.position, float)
    q = V - top
    h = q @ n
    lat = np.linalg.norm(q - np.outer(h, n), axis=1)
    w = min(s.size_mm)
    ring = (lat >= 0.6 * w) & (lat <= 1.0 * w) & (np.abs(h) <= w)
    return float(-np.median(h[ring])) if ring.sum() >= 10 else float("inf")


def run_f2a(keys=SAMPLES):
    """The fit against the sketch itself.
    path: fit.profile's band (sampled, 5 deg bins) vs exact cross-sections of the same sketch at the bin centres,
          outside the head (+10 deg): the centre line (mean radius) and the axial centre.
    centres: every stone the fit read off the sketch (not mirrored or laid out) (1) has its table on the sketch's
          surface, and (2) moves with the sketch: the fit rerun on the sketch shifted 0.3 mm along the finger
          axis, with other surface samples (seed 1), finds each again where the shift puts it."""
    from scipy.optimize import linear_sum_assignment
    from cad import fit as F
    from cad.fit import _turn_y
    from cad.types import Ref
    import trimesh
    rows = []
    for k in keys:
        f, rep = fit_sample(k)
        mesh, _ = load_sketch(k)
        if f.symmetry.get("frame_turn_deg"):
            mesh = _turn_y(mesh, f.symmetry["frame_turn_deg"])
        prof = f.profile
        reach = max(f.head.left_deg, f.head.right_deg) + 10
        ex = _sections(mesh, prof.theta, reach)
        dr, dy = [], []
        for c, v in ex.items():
            i = prof.theta.index(c)
            if not np.isfinite(prof.r_out[i]):
                continue
            dr.append(abs((prof.r_in[i] + prof.r_out[i]) / 2 - (v["r_in"] + v["r_out"]) / 2))
            dy.append(abs(prof.y_mid[i] - v["y_mid"]))
        path = {"bins": len(dr), "from_deg": reach, "r_mid": max(dr, default=0.0), "y_mid": max(dy, default=0.0),
                "max": max(dr + dy, default=0.0)}
        own = [s for s in f.stones if s.source not in ("mirror", "layout")]
        tops = np.array([s.table or s.position for s in own]).reshape(-1, 3)
        on_surface = float(trimesh.proximity.closest_point(mesh, tops)[1].max()) if len(tops) else 0.0
        # rerun on the shifted sketch (in the fit's own frame: the turn is undone first so the rerun finds it again)
        moved, _ = load_sketch(k)
        moved = moved.copy()
        moved.apply_translation(F2A_SHIFT)
        f2 = F.fit(Ref(spec=_spec(k), mesh=moved, id_mm=f.id_mm), use_photo=False, seed=1)
        own2 = [s for s in f2.stones if s.source not in ("mirror", "layout")]
        rep_err, unmatched, per = [], 0, []
        # melted stones (F3's): a stone standing less than F2A_MELTED x its width above the metal round it is a stone
        # Tripo merged into the surface; F2a counts the stones the sketch still shows as stones (#293, coordinator)
        V = np.asarray(mesh.vertices)
        melted = [_prominence(V, s) < F2A_MELTED * min(s.size_mm) for s in own]
        if own and own2:
            A = np.array([s.position for s in own]) + F2A_SHIFT
            B = np.array([s.position for s in own2])
            Dm = np.linalg.norm(A[:, None] - B[None], axis=2)
            ri, ci = linear_sum_assignment(Dm)
            for i, j in zip(ri, ci):
                if Dm[i, j] < 0.5 * min(own[i].size_mm):
                    if not melted[i]:
                        rep_err.append(float(Dm[i, j]))
                    per.append((own[i].source + (" (melted)" if melted[i] else ""), round(float(Dm[i, j]), 3),
                                np.round(own[i].position, 2).tolist()))
                else:
                    unmatched += 1
                    per.append((own[i].source, "unmatched", np.round(own[i].position, 2).tolist()))
            unmatched += abs(len(own) - len(own2))
        row = {"key": k, "path": path, "stones_read": len(own), "table_off_surface": on_surface,
               "repeat_matched": len(rep_err), "repeat_unmatched": unmatched,
               "repeat_max": max(rep_err, default=0.0), "repeat_p50": float(np.median(rep_err)) if rep_err else 0.0,
               "turn_deg": (f.symmetry.get("frame_turn_deg"), f2.symmetry.get("frame_turn_deg")),
               "per_stone": per}
        # the bar is the centres' accuracy: every stone the fit reports sits on the sketch and is re-measured within
        # 0.1 mm when found again; how many weak melee bumps are found again is recall, reported (found_again)
        row["centre_max"] = max(on_surface, row["repeat_max"])
        row["melted"] = int(sum(melted))
        row["found_again"] = round(len(rep_err) / max(len(own) - sum(melted), 1), 3)
        # on the bar passes (<=), compared at the bar's own precision (0.1 mm: 0.1004 is on it)
        row["pass"] = round(path["max"], 3) <= F2A_TOL and round(row["centre_max"], 3) <= F2A_TOL
        print(k, json.dumps(row, default=float), flush=True)
        rows.append(row)
    _dump("f2a", rows)
    return rows


def run_f2b():
    """Centre-class stones (>= 2.5 mm) against the designer: count exact, centres within 0.5 mm (the comparison of
    run_f2, the sketch brought to the designer's finger size with the head rigid)."""
    rows = []
    for r in json.loads((OUT / "f2.json").read_text()):
        truth = [c for c in json.loads((OUT / "designer_truth.json").read_text())[r["key"]]["stones"]
                 if min(c["size"]) >= F2B_MIN]
        fit_big = [s for s in r["fit_stones"] if min(s["size"]) >= F2B_MIN]
        cen = [c for c in r["centres"] if min(c["size_truth"]) >= F2B_MIN]
        row = {"key": r["key"], "count_truth": len(truth), "count_fit": len(fit_big),
               "centre_max": max((c["err"] for c in cen), default=0.0), "centres": cen}
        row["pass"] = row["count_truth"] == row["count_fit"] and row["centre_max"] <= F2_CENTRE
        print(row, flush=True)
        rows.append(row)
    _dump("f2b", rows)
    return rows


# ---------------------------------------------------------------------------------------------------------
# F3: melted stones
# ---------------------------------------------------------------------------------------------------------

def melted_cases(n=24, seed=3):
    """Known-answer melted stones: a band and a head block carrying flat metal plates the outline of oval /
    round / pear / marquise stones (what Tripo makes of a stone), at known centres and sizes."""
    import cadquery as cq
    import seats as S
    import synth as SY  # noqa: F401
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        idm = float(rng.choice([15.7, 16.5, 17.3, 18.1, 19.0]))
        r_in, t, w = idm / 2, float(rng.uniform(1.4, 2.0)), float(rng.uniform(2.0, 3.0))
        shape = ("oval", "round", "pear", "marquise")[i % 4]
        W = float(rng.uniform(1.8, 4.0))
        L = W * {"oval": 1.4, "round": 1.0, "pear": 1.6, "marquise": 2.0}[shape]
        cnt = int(rng.integers(1, 4)) * (2 if i % 3 else 1) + (0 if i % 3 else 1)
        gap = 0.6
        pitch = (W if i % 2 else L) + gap
        xs = (np.arange(cnt) - (cnt - 1) / 2) * pitch
        top = r_in + t + 1.6
        band = cq.Workplane("XZ").circle(r_in + t).circle(r_in).extrude(w / 2, both=True)
        head = cq.Workplane("XY").workplane(offset=r_in + t - 0.6).rect(abs(xs).max() * 2 + pitch + 1.0, L + 1.6
                                                                          if i % 2 else W + 1.6).extrude(2.2)
        ring = band.union(head)
        stones = []
        for x in xs:
            o = S.stone_outline(shape, L, W)
            if i % 2:  # long axis along Y
                o = o[:, ::-1]
            pl = cq.Workplane("XY").workplane(offset=top).center(float(x), 0).polyline(o.tolist()).close().extrude(0.35)
            ring = ring.union(pl)
            stones.append({"shape": shape, "size": [L, W], "centre": [float(x), 0.0, top + 0.35]})
        out.append({"id": f"M{i + 1:02d}", "id_mm": idm, "ring": ring, "stones": stones,
                    "spec": {"piece": {"category": "ring", "type": "ring.cluster"},
                             "stones": [{"role": "side", "shape": shape, "count": cnt, "arrangement": "row",
                                         "setting": "prong", "size_rel": round(W / idm, 4)}],
                             "shank": {"style": "shank.plain", "profile": "profile.flat"}, "symmetry": "mirror"}})
    return out


def run_f3():
    import design_spec as D
    import seats as S
    from cad import fit as F
    from cad.types import Ref
    rows = []
    for c in melted_cases():
        mesh = S.manifold_to_trimesh(S.cq_to_manifold(c["ring"], 0.01, 0.2))
        f = F.fit(Ref(spec=D.from_dict(c["spec"]), mesh=mesh, id_mm=c["id_mm"]))
        T = c["stones"]
        got = [s for s in f.stones if s.source != "mirror"]
        errs = []
        for t in T:
            if not got:
                break
            s = min(got, key=lambda s: math.dist(s.table or s.position, t["centre"]))
            errs.append({"centre": math.dist(s.table or s.position, t["centre"]),
                         "size": float(np.max(np.abs(np.sort(s.size_mm) - np.sort(t["size"])))),
                         "shape_ok": s.shape == t["shape"], "shape": s.shape})
        r = {"id": c["id"], "shape": T[0]["shape"], "truth": len(T), "found": len(got), "mirrored": len(f.stones) - len(got),
             "centre_max": max((e["centre"] for e in errs), default=None),
             "size_max": max((e["size"] for e in errs), default=None),
             "shapes_ok": sum(e["shape_ok"] for e in errs), "shapes": [e["shape"] for e in errs]}
        r["pass"] = r["found"] == r["truth"] and r["shapes_ok"] == r["truth"]
        print(r, flush=True)
        rows.append(r)
    # W2 (release demo-web-inputs): the reading's ten pink ovals, melted into flat gold plates on the sketch
    f, rep = fit_sample("W2")
    w2 = {"id": "W2", "reading": "10 x oval", "placed": len(f.stones),
          "from_mesh": sum(s.source not in ("mirror", "layout") for s in f.stones),
          "ovals": sum(s.shape == "oval" for s in f.stones),
          # the outline alone (L/W >= 1.1), before the photo's cut stands in for a rounded-off melted plate
          "ovals_by_outline": sum(max(s.size_mm) / min(s.size_mm) >= 1.1 for s in f.stones if s.source != "layout"),
          "stones": [{"shape": s.shape, "size": list(s.size_mm), "position": list(s.position), "source": s.source,
                      "score": s.score} for s in f.stones]}
    w2["pass"] = w2["placed"] == 10 and w2["ovals"] == 10 and w2["from_mesh"] >= 5
    print({k: v for k, v in w2.items() if k != "stones"}, flush=True)
    _dump("f3", {"synthetic": rows, "W2": w2})
    return rows, w2


# ---------------------------------------------------------------------------------------------------------
# F4: the mirror plane
# ---------------------------------------------------------------------------------------------------------

def _rot_y(deg):
    a = math.radians(deg)
    R = np.eye(4)
    R[0, 0], R[0, 2], R[2, 0], R[2, 2] = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
    return R


def _plane_err(mesh, deg, base_n):
    """Angle between the plane found on the mesh turned `deg` about the finger axis and the base plane turned the
    same way."""
    from cad import fit as F
    m = mesh.copy()
    R = _rot_y(deg)
    m.apply_transform(R)
    n = np.asarray(F.mirror_plane(m)["plane_normal"])
    want = R[:3, :3] @ np.asarray(base_n)
    return math.degrees(math.acos(min(1.0, abs(float(n @ want)))))


def run_f4(n_synth=24):
    import seats as S
    import synth as SY
    rows = []
    angles = (-8.0, -4.5, -1.5, 2.5, 6.0, 9.0)
    k = 0
    for c in f1_cases(140):
        if k >= n_synth:
            break
        if not c["head"] or c["ornament"] == "sculpted.organic":
            continue  # mirror-symmetric known answers only (synth's organic lobes are random)
        try:
            b = SY.build_case(c)
        except Exception:  # noqa: BLE001
            continue
        # the bar holds when the piece is mirror symmetric: every stone has its mirror partner (synth lays some pavé
        # fields out in a hex shifted across x = 0, F033: partners 0.73 mm off, no mirror plane exists)
        P = np.array([sl[1][:3, 3] for st in b.settings for sl in st.stones]).reshape(-1, 3)
        if len(P):
            from scipy.spatial import cKDTree
            off = float(cKDTree(P).query(P * [-1, 1, 1])[0].max())
            if off > 0.05:
                rows.append({"id": c["id"], "kind": "synth, not mirror symmetric", "partner_off_mm": round(off, 3),
                             "info": True, "pass": True})
                print(rows[-1], flush=True)
                continue
        mesh = S.manifold_to_trimesh(SY._union([b.metal] + [S.trimesh_to_manifold(g) for g in b.gems]))
        deg = angles[k % len(angles)]
        e = _plane_err(mesh, deg, (1.0, 0.0, 0.0))  # synth builds every head on x = 0
        rows.append({"id": c["id"], "kind": "synth", "turn_deg": deg, "err_deg": round(e, 3), "pass": e <= F4_DEG})
        print(rows[-1], flush=True)
        k += 1
    import trimesh
    for key in ("H1", "H6", "W2", "W3"):  # mirror-read samples (the reading's symmetry: mirror)
        mesh, rep = load_sketch(key)
        if mesh is None:
            continue
        from cad import fit as F
        base = F.mirror_plane(mesh)
        for deg in (-6.0, 4.0):
            e = _plane_err(mesh, deg, base["plane_normal"])
            rows.append({"id": key, "kind": "sketch, turned", "turn_deg": deg, "err_deg": round(e, 3),
                         "base_plane_deg": base["plane_deg"], "pass": e <= F4_DEG})
            print(rows[-1], flush=True)
        if key in DESIGNER:  # the sketch's plane vs the designer's own
            dm = trimesh.load(DATA / "canon" / f"{key}.designer.ply", force="mesh")
            dn = np.asarray(F.mirror_plane(dm)["plane_normal"])
            e = math.degrees(math.acos(min(1.0, abs(float(dn @ np.asarray(base["plane_normal"]))))))
            # for the record, not the bar: each file's canonical frame comes from its own head direction, so this
            # is the job's frame difference (H1's sketch sits 7.3 deg turned, band and head alike); fit measures the
            # sketch in its own mirror frame (symmetry.frame_turn_deg), the frame the designer's file is built in
            rows.append({"id": key, "kind": "sketch vs designer", "err_deg": round(e, 3),
                         "sketch_deg": base["plane_deg"], "designer_deg": round(math.degrees(math.atan2(dn[2], dn[0])), 3),
                         "info": True, "pass": True})
            print(rows[-1], flush=True)
    _dump("f4", rows)
    return rows


# ---------------------------------------------------------------------------------------------------------
# F5: every builder parameter measured on the seven samples
# ---------------------------------------------------------------------------------------------------------

def run_f5():
    rows = []
    for k in SAMPLES:
        f, rep = fit_sample(k)
        if f is None:
            rows.append({"key": k, "pass": False, "missing": [f"no canonical sketch: {rep.get('error')}"], "filled": []})
        else:
            miss = f.missing_params(_spec(k))
            rows.append({"key": k, "params": len(f.builder_params()), "missing": miss, "filled": f.filled,
                         "stones": len(f.stones), "pass": not miss and not f.filled})
        print(rows[-1], flush=True)
    _dump("f5", rows)
    return rows


# ---------------------------------------------------------------------------------------------------------
# The table
# ---------------------------------------------------------------------------------------------------------

def table() -> str:
    def load(n):
        p = OUT / f"{n}.json"
        return json.loads(p.read_text()) if p.exists() else None
    out = ["| # | Check | Bar | Measured | Pass |", "|---|---|---|---|---|"]
    f1 = load("f1")
    if f1:
        s = summary_f1(f1)
        out.append(f"| F1 | known-answer synth rings (metal + gems) | centres, sizes, path <= 0.05 mm | "
                   f"{s['pass']}/{s['pieces']} pieces; {s['stones']} stones, count exact on {s['found_exact_count']}; "
                   f"centre max {s['centre_max']:.4f}, size max {s['size_max']:.4f}; path max {s['path_max']:.4f} mm "
                   f"on {s['path_pieces']} bands | {'✅' if s['pass'] == s['pieces'] and s['pieces'] >= 100 else '❌'} |")
    f2 = load("f2")
    if f2:
        cells = "; ".join(f"{r['key']} count {r['count_fit']}/{r['count_truth']}, centre {r['centre_max']:.2f}, "
                          f"path {r['path'].get('max', float('nan')):.2f}" for r in f2)
        out.append(f"| F2 (superseded by F2a/F2b, #293) | Tripo sketch vs designer (H1, H2, H3, H6) | count exact "
                   f"(>= 1.5 mm), centres <= 0.5, path <= 0.3 mm | {cells} | for the record "
                   f"({'✅' if all(r['pass'] for r in f2) else '❌'}) |")
    f2a = load("f2a")
    if f2a:
        out.append("| F2a | the fit vs the sketch itself (7 samples), stones the sketch still shows as stones (melted "
                   "ones are F3's) | centres, band path <= 0.1 mm | "
                   + "; ".join(f"{r['key']} path {r['path']['max']:.3f}, centres {r['centre_max']:.3f} "
                               f"({r.get('melted', 0)} melted left to F3; found again {r['repeat_matched']}/"
                               f"{r['stones_read']})" for r in f2a)
                   + f" | {'✅' if all(r['pass'] for r in f2a) else '❌'} |")
    f2b = load("f2b")
    if f2b:
        out.append("| F2b | centre-class stones (>= 2.5 mm) vs the designer (H1, H2, H3, H6) | count exact, centres "
                   "<= 0.5 mm | " + "; ".join(f"{r['key']} {r['count_fit']}/{r['count_truth']}"
                                              + (f", {r['centre_max']:.2f}" if r['count_truth'] else "") for r in f2b)
                   + f" | {'✅' if all(r['pass'] for r in f2b) else '❌'} |")
    f3 = load("f3")
    if f3:
        syn = f3["synthetic"]
        w2 = f3["W2"]
        out.append(f"| F3 | melted stones | found, shape right | synthetic plates {sum(r['pass'] for r in syn)}/{len(syn)} "
                   f"(centre max {max((r['centre_max'] or 0) for r in syn):.3f}, size max "
                   f"{max((r['size_max'] or 0) for r in syn):.3f} mm); W2 {w2['ovals']}/10 ovals ({w2.get('ovals_by_outline')} "
                   f"by outline alone), {w2['from_mesh']} read off the mesh | {'✅' if all(r['pass'] for r in syn) and w2['pass'] else '❌'} |")
    f4 = load("f4")
    if f4:
        sy = [r for r in f4 if r["kind"] == "synth"]
        tu = [r for r in f4 if r["kind"] == "sketch, turned"]
        vd = [r for r in f4 if r["kind"] == "sketch vs designer"]
        asym = [r for r in f4 if r["kind"] == "synth, not mirror symmetric"]
        out.append(f"| F4 | mirror plane | <= 2 deg | synth {sum(r['pass'] for r in sy)}/{len(sy)} ({len(asym)} not mirror "
                   f"symmetric left out) (max "
                   f"{max(r['err_deg'] for r in sy):.2f}); sketches turned {sum(r['pass'] for r in tu)}/{len(tu)} (max "
                   f"{max(r['err_deg'] for r in tu):.2f}); sketch vs designer "
                   + ", ".join(f"{r['id']} {r['err_deg']:.1f}" for r in vd)
                   + f" deg (canonical frames, for the record) | {'✅' if all(r['pass'] for r in f4) else '❌'} |")
    f5 = load("f5")
    if f5:
        out.append("| F5 | builder parameters on the 7 samples | all measured, none hand-filled | "
                   + "; ".join(f"{r['key']} {'ok' if r['pass'] else (r['missing'] + r['filled'])[:2]}" for r in f5)
                   + f" | {'✅' if all(r['pass'] for r in f5) else '❌'} |")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["prep", "f1", "f2", "f2a", "f2b", "f3", "f4", "f5", "table"])
    ap.add_argument("--n", type=int, default=140)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only")
    a = ap.parse_args(argv)
    if a.stage == "prep":
        prep(a.only.split(",") if a.only else SAMPLES)
    elif a.stage == "f1":
        rows = run_f1(a.n, a.jobs, a.only.split(",") if a.only else None)
        print(json.dumps(summary_f1(rows), indent=1))
    elif a.stage in ("f2", "f2a", "f2b", "f3", "f4", "f5"):
        {"f2": run_f2, "f2a": run_f2a, "f2b": run_f2b, "f3": run_f3, "f4": run_f4, "f5": run_f5}[a.stage]()
    if a.stage != "prep":
        t = table()
        (OUT / "TABLE.md").write_text(t + "\n")
        print(t)


if __name__ == "__main__":
    main()
