"""Track H pass bar (#295, the founder's bar of 2026-10-27): design intelligence on the 7 samples (H1, H2, H3, H6,
W1, W2, W3), measured on the intent engine/cad/intent.py designs from each recorded reading and cached sketch fit.

    H1  complete:       every element of the photo reading (stone groups, shank style / profile / openness, head
                        style / gallery / height, motifs, techniques, openwork, metal, symmetry) is carried by an
                        element, a stone group or a decision of the intent: 0 missing
    H2  hidden sides:   the intent specifies the back, the underside and the gallery, and every element is joined
                        to the band through a shaped joint (one piece)
    H3  like a designer: head height / ID, bottom band width / ID and shoulder taper (W at 90 deg / W at 180) inside
                        the range of the designer rings of the same archetype (knowledge/design_grammar/rings.json,
                        intent.exemplars); with fewer than 2 exemplars, the CONVENTIONS family range (recommend.FAMILY)
    H4  crisp vs flowing: every element marked crisp or flowing, and on the BUILT ring (cad.plan.build) every crisp
                        element's edges turn >= 15 % tighter than every flowing element's, and every flowing element's edges keep at
                        least half the edge radius the intent gives it (quality.soft_edge_map's turn
                        radius, the finish-metrics edge measure, attributed to the nearest part): the relative check
    H5  looks like the photo: the photo-vs-CAD sheet (tools/cad_compare.py's build and renders) scored on judge.py's
                        rubric by the session that looked at it (analysis/track_h/judge.json); the verdict is
                        judge.rubric_verdict's: MATCH on >= 6/7, every axis (criteria and gates) >= 3
    H6  reimagines:     with 20 % of the photo masked (analysis/track_h/masked.json: what the masked photo no longer
                        shows, dropped from the reading), the intent is still complete (all hidden sides, every
                        element joined, every item the masked photo still shows carried) and builds one solid

Melee (moved from track F's F2): the halo / pave melee the intent sets on H1 and H6 against the designer truth
(analysis/track_f/designer_truth.json on claude/track-f-bar: H1 halo ~1.1, shank 1.1-1.3; H6 shank ~1.2).

    uv run python tools/track_h_bar.py --inputs data/inputs [--keys H1,H6] [--build] [--json out.json] [--md out.md]

--build runs H4 and H6's build (about 1 min a ring); without it those cells read "not built".
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import sys
import time
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "engine"), str(ROOT / "tools")]
warnings.filterwarnings("ignore", category=RuntimeWarning)

import numpy as np  # noqa: E402

KEYS = ("H1", "H2", "H3", "H6", "W1", "W2", "W3")
US7_ID = 17.32
FLOW_KEEP = 0.5     # H4: a flowing element's edges turn at least half its intended edge radius
CRISP_MARGIN = 0.85  # H4: a crisp element's edges turn at least 15 % tighter than every flowing one's (not noise)
TRACK = ROOT / "analysis" / "track_h"
JUDGE = TRACK / "judge.json"
MASKED = TRACK / "masked.json"
# the designer truth for the melee proof (analysis/track_f/designer_truth.json, PR #369): (low, high) mm, its ID
MELEE_TRUTH = {"H1": {"halo": (1.1, 1.1), "shank": (1.1, 1.3), "id_mm": 17.3363},
               "H6": {"shank": (1.2, 1.2), "id_mm": 15.684}}


# ---------------------------------------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------------------------------------

def reading(inputs: Path, key: str):
    import cad_samples as CS
    import design_spec as D
    return D.from_dict(CS.reading_of(inputs, key)[key]["spec"])


def sketch_fit(key: str):
    from cad import fit as F
    p = ROOT / "analysis" / "design_intent" / f"{key}.fit.json"
    return F.Fit.from_dict(json.loads(p.read_text())["fit"]) if p.exists() else None


def design(spec, fit, id_mm: float = US7_ID):
    from cad import intent as I
    return I.design_intent(spec, fit, id_mm=id_mm, karat=18)


# ---------------------------------------------------------------------------------------------------------
# H1: every reading item carried by the intent
# ---------------------------------------------------------------------------------------------------------

SHANK_EQUIV = {"shank.reverse_tapered": ("shank.plain", "shank.pave"), "shank.tapered": ("shank.plain",),
               "shank.crossover": ("shank.bypass", "shank.split"), "shank.wire_bundle": ("shank.split",)}


def _word(x: str) -> str:
    return x.split(":", 1)[-1].split(".")[-1].replace("_", " ")


def items(spec, it) -> list[dict]:
    """(item, carried_by) for every element of the reading; carried_by None = missing."""
    els = it.elements
    tpl = [e.template for e in els]
    shank = next((e for e in els if e.name == "shank"), None)
    heads = [e for e in els if e.role in ("head", "setting") or e.template.startswith("head.")]
    out = []

    def add(item, by):
        out.append({"item": item, "carried_by": by})

    add(f"piece {spec.piece.type}", it.piece if it.piece == spec.piece.type else None)
    for i, g in enumerate(spec.stones):
        st = [s for s in it.stones if s.group == i]
        sizes = sorted({round(min(s.size_mm), 2) for s in st})
        add(f"stones[{i}] {g.count} x {g.shape} {g.role} {g.arrangement} ({g.setting})",
            f"{len(st)} x {g.shape} {sizes} on {sorted({s.part for s in st})}" if st and
            all(s.shape == g.shape for s in st) else None)
    if spec.shank is not None:
        sh = spec.shank
        if sh.style:
            ok = shank is not None and (shank.template == sh.style or shank.template in SHANK_EQUIV.get(sh.style, ()))
            add(f"shank style {sh.style}", shank.template if ok else None)
        if sh.profile:
            p = shank.params.get("profile") if shank else None
            add(f"shank profile {sh.profile}", p if p == sh.profile else None)
        add(f"shank width {sh.width_class}", shank and f"{shank.params.get('width_bottom')} W x "
            f"{shank.params.get('thickness_bottom')} T ({shank.params.get('profile_family')})")
        if sh.taper and sh.taper != "none":
            add(f"shank taper {sh.taper}", shank and shank.decisions.get("curve") and shank.decisions["curve"].decided)
        if sh.open:
            arms = [e.template for e in els if e.template.endswith(".arm")]
            opened = arms or (shank and (shank.params.get("eye_open") or shank.params.get("layout")))
            add("shank open", f"{len(arms)} arm(s) {shank.params.get('layout') or ''}".strip() if opened else None)
    if spec.head is not None:
        hd = spec.head
        if hd.style:
            if hd.style == "head.none_openwork":
                by = next((t for t in tpl if t == "head.none_openwork" or t.startswith("ornament.")), None)
            else:
                by = next((t for t in tpl if t == hd.style), None)
            add(f"head {hd.style}", by)
        if hd.gallery:
            g = (it.sides or {}).get("gallery")
            add(f"gallery {hd.gallery}", g and f"{g['element']}: {g['spec'][:60]}")
        if hd.height_class:
            h = next((e for e in els if "height" in e.decisions or
                      any(k in e.params for k in ("girdle_above_finger", "top_above_finger", "collet_bottom_above_finger"))),
                     None)
            add(f"head height {hd.height_class}", h and f"{h.name} top {it.expect.get('head_top')} mm")
    for m in spec.motifs:
        w = _word(m)
        by = next((e.name for e in els if w.replace(" ", "_") in e.template or w in e.template.replace("_", " ") or
                   e.params.get("motif") == m or m in (e.params.get("motifs") or [])), None)
        add(f"motif {m}", by)
    for t in spec.techniques:
        if t.startswith("twisted_wire"):
            by = next((e.name for e in els if e.template == "ornament.rope"), None)
        elif t.startswith("pave."):
            by = next((f"{s.part} pave" for s in it.stones if s.setting == "pave"), None)
        elif t.startswith("openwork."):
            by = next((e.name for e in els if e.template.startswith("ornament.") or e.template == "head.none_openwork"),
                      None)
        else:
            by = next((e.name for e in els if t in (e.params.get("techniques") or []) or _word(t) in e.template), None)
        add(f"technique {t}", by)
    if spec.openwork:
        by = next((e.name for e in els if e.template.startswith(("ornament.", "head.none_openwork")) or
                   e.template.endswith((".gallery", ".arm"))), None)
        add("openwork", by)
    add(f"metal {spec.metal.colour}", it.metal if it.metal == spec.metal.colour else None)
    add(f"symmetry {spec.symmetry}", it.symmetry if it.symmetry == spec.symmetry else None)
    return out


def h1(spec, it) -> dict:
    rows = items(spec, it)
    missing = [r["item"] for r in rows if not r["carried_by"]]
    return {"items": len(rows), "missing": missing, "pass": not missing, "rows": rows}


# ---------------------------------------------------------------------------------------------------------
# H2: the hidden sides and the joins
# ---------------------------------------------------------------------------------------------------------

def reached(it) -> set:
    seen, todo = {"shank"}, ["shank"]
    while todo:
        n = todo.pop()
        for j in it.joints:
            for a, b in ((j.a, j.b), (j.b, j.a)):
                if a == n and b not in seen:
                    seen.add(b)
                    todo.append(b)
    return seen


def h2(it) -> dict:
    sides = it.sides or {}
    lack = [k for k in ("back", "underside", "gallery") if not sides.get(k)]
    names = {e.name for e in it.elements}
    loose = sorted(names - reached(it))
    shapeless = [f"{j.a}-{j.b}" for j in it.joints if not j.kind]
    return {"missing_sides": lack, "unjoined": loose, "shapeless_joints": shapeless,
            "back": (sides.get("back") or {}).get("spec"), "gallery": (sides.get("gallery") or {}).get("spec"),
            "underside": [u.get("spec") for u in (sides.get("underside") or {}).get("parts", [])],
            "joints": len(it.joints), "pass": not lack and not loose and not shapeless}


# ---------------------------------------------------------------------------------------------------------
# H3: proportions against the designer rings of the archetype
# ---------------------------------------------------------------------------------------------------------

def _designer_taper(r: dict) -> float | None:
    c = {p["theta"]: p["w_rel"] for p in r.get("curve") or [] if p.get("w_rel") is not None}
    if 90 not in c or 180 not in c or max(r["head"]["left_deg"], r["head"]["right_deg"]) >= 90 or not c[180]:
        return None
    return c[90] / c[180]


def _intent_taper(it) -> float | None:
    sh = next((e for e in it.elements if e.name == "shank"), None)
    if sh is None or not sh.path:
        return None
    th, w = np.array(sh.path["theta"], float), np.array(sh.path["w"], float)
    return float(np.interp(90, th, w) / np.interp(180, th, w))


HOLDOUT = ROOT / "knowledge" / "design_grammar" / "holdout_rings.json"


def designer_rings(archetype: str, spec, key: str, own: bool = True) -> dict:
    """The designer rings of this archetype (or the same head style): the training rings (intent.exemplars) and the
    blind designer rings (tools/holdout_rings_learn.py); own=False leaves the sample's own designer file out."""
    from cad import intent as I
    ex = dict(I.exemplars(archetype, spec))
    hs = spec.head.style if spec.head else None
    for h, r in (json.loads(HOLDOUT.read_text()) if HOLDOUT.exists() else {}).items():
        sp = r.get("spec") or {}
        if (own or h != key) and (sp.get("archetype") == archetype or (hs and sp.get("head") == hs)):
            ex[f"holdout:{h}"] = r
    return ex


def _ranges(spec, it, key: str, own: bool) -> tuple[dict, list]:
    import recommend as R
    ex = designer_rings(it.archetype, spec, key, own)
    ID = it.id_mm
    ours = {"head_height": it.expect["head_top"] / ID, "band_width": it.expect["bottom_w"] / ID,
            "shoulder_taper": _intent_taper(it)}
    designer = {"head_height": [r["head"]["top_id"] for r in ex.values()],
                "band_width": [r["bottom"]["w_id"] for r in ex.values()],
                "shoulder_taper": [t for t in (_designer_taper(r) for r in ex.values()) if t is not None]}
    fam = it.element("shank").params.get("profile_family") if any(e.name == "shank" for e in it.elements) else None
    out = {}
    for k, v in ours.items():
        vals = designer[k]
        if len(vals) >= 2:
            lo, hi, src = min(vals), max(vals), f"{len(vals)} designer rings ({it.archetype})"
        elif k == "band_width" and fam in R.FAMILY:
            (wl, wh), src = R.FAMILY[fam][0], f"CONVENTIONS family '{fam}' (recommend.FAMILY)"
            lo, hi = wl / ID, wh / ID
        elif vals:
            lo, hi, src = vals[0] * 0.85, vals[0] * 1.15, f"1 designer ring ({it.archetype}) +-15 %"
        else:
            lo = hi = None
            src = "no designer ring of this archetype"
        ok = v is None or lo is None or lo - 1e-3 <= v <= hi + 1e-3
        out[k] = {"intent": None if v is None else round(v, 3), "range": None if lo is None else [round(lo, 3),
                  round(hi, 3)], "from": src, "pass": ok}
    return out, sorted(ex)


def h3(spec, it, key: str = "") -> dict:
    """The bar's range is the designer files of the type, the sample's own file among them (it is one of the
    designer files); the leave-one-out ranges (without it) are reported beside."""
    axes, ex = _ranges(spec, it, key, own=True)
    loo, _ = _ranges(spec, it, key, own=False)
    own = (json.loads(HOLDOUT.read_text()) if HOLDOUT.exists() else {}).get(key)
    if own:
        for k, v in (("head_height", own["head"]["top_id"]), ("band_width", own["bottom"]["w_id"]),
                     ("shoulder_taper", _designer_taper(own))):
            axes[k]["own_designer"] = None if v is None else round(v, 3)
    fails = [k for k, v in axes.items() if not v["pass"]]
    return {"archetype": it.archetype, "exemplars": ex, "axes": axes, "failing": fails, "pass": not fails,
            "leave_one_out": {k: {"range": v["range"], "pass": v["pass"]} for k, v in loo.items()}}


# ---------------------------------------------------------------------------------------------------------
# H4: crisp vs flowing on the built ring
# ---------------------------------------------------------------------------------------------------------

def build(it, chord: float = 0.01):
    from cad import plan as P
    asm, rep = P.build(it)
    return asm, asm.to_mesh(chord=chord)


def _owner(part: str, elements: list) -> str | None:
    names = sorted((e.name for e in elements), key=len, reverse=True)
    return next((n for n in names if part == n or part.startswith(n + "_")), None)


def h4(it, asm, mesh) -> dict:
    import seats
    import trimesh
    from scipy.spatial import cKDTree
    from cad import quality as Q
    from cad.types import _to_manifold
    marked = {e.name: (e.surface or {}).get("character") for e in it.elements}
    unmarked = [n for n, c in marked.items() if c not in ("crisp", "flowing")]
    P_, rad = Q.soft_edge_map(mesh, spacing=0.03)
    names, trees = [], []
    for p in asm.parts:
        man = _to_manifold(p.shape, 0.01, 5)
        if man.is_empty():
            continue
        pm = seats.manifold_to_trimesh(man)
        s, _ = trimesh.sample.sample_surface(pm, 60000, seed=0)
        names.append(p.name)
        trees.append(cKDTree(s))
    own = np.stack([t.query(P_)[0] for t in trees], 1).argmin(1)
    per = {}
    for i, n in enumerate(names):
        el = _owner(n, it.elements) or n
        per.setdefault(el, []).append(rad[own == i])
    meas = {}
    for el, rs in per.items():
        r = np.concatenate(rs)
        if len(r) >= 30:
            meas[el] = {"turn_r_mm": round(float(np.median(r)), 4), "points": int(len(r)),
                        "character": marked.get(el)}
    radius = {e.name: (e.surface or {}).get("edge_radius") for e in it.elements}
    soft = [el for el, m in meas.items() if m["character"] == "flowing" and radius.get(el) and
            m["turn_r_mm"] < FLOW_KEEP * radius[el]]  # a flowing edge the build left sharper than half its round
    crisp = [m["turn_r_mm"] for m in meas.values() if m["character"] == "crisp"]
    flow = [m["turn_r_mm"] for m in meas.values() if m["character"] == "flowing"]
    ordered = not crisp or not flow or max(crisp) <= CRISP_MARGIN * min(flow)
    return {"unmarked": unmarked, "elements": meas, "crisp_max": max(crisp, default=None),
            "flowing_min": min(flow, default=None), "flowing_too_sharp": soft,
            "pass": not unmarked and ordered and not soft}


# ---------------------------------------------------------------------------------------------------------
# H5: the recorded judgement of each photo-vs-CAD sheet
# ---------------------------------------------------------------------------------------------------------

def h5(key: str) -> dict:
    """judge.py's rubric (v3) on the session's scores of the sample's photo-vs-CAD sheet: the verdict is
    judge.rubric_verdict's (the engine's calibrated rule, not the scorer's own call)."""
    import judge
    J = json.loads(JUDGE.read_text()) if JUDGE.exists() else {}
    j = J.get(key)
    if not j:
        return {"verdict": None, "pass": False, "note": "not judged"}
    sc = {k: j["scores"][k] for k in judge.RUBRIC_CRITERIA}
    vj = judge.VisionJudgment(sc, j.get("verdict", ""), j.get("reason", ""), "session",
                              bool(j.get("extraneous_geometry")), [], {g: j["scores"].get(g, 4) for g in judge.RUBRIC_GATES})
    verdict = judge.rubric_verdict(vj).upper()
    axes = {k: sc[k] for k in judge.RUBRIC_CRITERIA} | vj.gates
    return {"verdict": verdict, "weighted": round(vj.weighted, 2), "axes": axes, "min_axis": min(axes.values()),
            "sheet": j.get("sheet"), "reason": j.get("reason"),
            "pass": verdict == "MATCH" and min(axes.values()) >= 3}


# ---------------------------------------------------------------------------------------------------------
# H6: 20 % of the photo masked
# ---------------------------------------------------------------------------------------------------------

def masked_reading(spec, hidden: dict):
    """The reading of the masked photo: what the mask hides is gone from it (masked.json, per sample: groups whose
    size / count the mask hides, shank / head fields it hides, motifs and techniques it hides)."""
    s = copy.deepcopy(spec)
    for gi, what in (hidden.get("stones") or {}).items():
        g = s.stones[int(gi)]
        if "size" in what:
            g.size_rel, g.size_mm_est = None, None
        if "count" in what:
            g.count = max(1, round(g.count * 0.8))
        if "detail" in what:
            g.setting_detail = None
    for f in hidden.get("shank") or []:
        setattr(s.shank, f, None if f in ("style", "profile") else {"width_class": "medium", "taper": "none",
                                                                     "open": False}[f])
    for f in hidden.get("head") or []:
        setattr(s.head, f, None if f in ("style", "gallery") else "medium")
    s.motifs = [m for m in s.motifs if m not in (hidden.get("motifs") or [])]
    s.techniques = [t for t in s.techniques if t not in (hidden.get("techniques") or [])]
    if hidden.get("openwork"):
        s.openwork = False
    return s


def h6(spec, fit, key: str, do_build: bool) -> dict:
    M = json.loads(MASKED.read_text()) if MASKED.exists() else {}
    masks = M.get(key) or []
    if not masks:
        return {"pass": False, "note": "no masked reading"}
    runs = []
    for m in masks:
        s = masked_reading(spec, m["hidden"])
        try:
            it = design(s, fit)
        except Exception as e:  # noqa: BLE001 - an intent that cannot be made is the failure H6 measures
            runs.append({"mask": m["name"], "pass": False, "error": f"{type(e).__name__}: {e}"})
            continue
        c1, c2 = h1(s, it), h2(it)
        full = h1(spec, it)
        structural = any(e.name == "shank" for e in it.elements) and len(it.elements) >= 2
        r = {"mask": m["name"], "hidden": m["hidden"], "complete": c1["pass"] and c2["pass"] and structural,
             "missing_vs_masked": c1["missing"], "sides": c2, "recovered_of_full": f"{full['items'] - len(full['missing'])}"
             f"/{full['items']}", "lost_vs_full": full["missing"]}
        if do_build:
            try:
                t = time.time()
                _, mesh = build(it, chord=0.02)
                r["built"] = {"watertight": bool(mesh.is_watertight), "bodies": int(mesh.body_count),
                              "seconds": round(time.time() - t)}
                r["buildable"] = bool(mesh.is_watertight)
            except Exception as e:  # noqa: BLE001
                r["built"], r["buildable"] = f"{type(e).__name__}: {e}", False
        else:
            r["buildable"] = None
        r["pass"] = r["complete"] and r["buildable"] is not False
        runs.append(r)
    return {"masks": runs, "pass": all(r["pass"] for r in runs) and all(r.get("buildable") for r in runs)}


# ---------------------------------------------------------------------------------------------------------
# Melee proof
# ---------------------------------------------------------------------------------------------------------

def melee(spec, fit, key: str) -> dict | None:
    """The melee the intent sets at the designer's own ID, before (the reading's size) and after the rule."""
    from cad import intent as I
    t = MELEE_TRUTH.get(key)
    if t is None:
        return None
    it = design(spec, fit, id_mm=t["id_mm"])
    saved = I.MELEE_OVER_ID
    try:
        I.MELEE_OVER_ID = 1e9  # the rule off: the reading's (calibrated-snapped) size
        I.MELEE_HALO_OVER_C = (0.0, 1e9)
        before = design(spec, fit, id_mm=t["id_mm"])
    finally:
        I.MELEE_OVER_ID = saved
        I.MELEE_HALO_OVER_C = (0.15, 0.20)
    out = {}
    for part in ("halo", "shank"):
        if part not in t:
            continue
        lo, hi = t[part]
        a = sorted({min(s.size_mm) for s in it.stones if s.part == part})
        b = sorted({min(s.size_mm) for s in before.stones if s.part == part})
        err = lambda xs: round(max(max(0.0, lo - x, x - hi) for x in xs), 3) if xs else None  # noqa: E731
        out[part] = {"designer": [lo, hi], "reading": b, "intent": a, "err_reading": err(b), "err_intent": err(a),
                     "pass": a and err(a) <= 0.1}
    return out


# ---------------------------------------------------------------------------------------------------------

def run(inputs: Path, keys, do_build: bool) -> dict:
    res = {}
    for k in keys:
        t0 = time.time()
        spec, fit = reading(inputs, k), sketch_fit(k)
        it = design(spec, fit)
        r = {"H1": h1(spec, it), "H2": h2(it), "H3": h3(spec, it, k), "H5": h5(k)}
        if do_build:
            try:
                asm, mesh = build(it)
                r["H4"] = h4(it, asm, mesh)
            except Exception as e:  # noqa: BLE001
                r["H4"] = {"pass": False, "error": f"{type(e).__name__}: {e}"}
        else:
            r["H4"] = {"pass": None, "note": "not built"}
        r["H6"] = h6(spec, fit, k, do_build)
        r["melee"] = melee(spec, fit, k)
        r["seconds"] = round(time.time() - t0)
        res[k] = r
        print(f"[track_h] {k}: " + " ".join(f"{h}={'PASS' if r[h]['pass'] else ('-' if r[h]['pass'] is None else 'FAIL')}"
                                           for h in ("H1", "H2", "H3", "H4", "H5", "H6")) + f" ({r['seconds']}s)",
              flush=True)
    return res


def _cell(r: dict, h: str) -> str:
    x = r[h]
    mark = "✅" if x.get("pass") else ("—" if x.get("pass") is None else "❌")
    if h == "H1":
        return f"{mark} {x['items'] - len(x['missing'])}/{x['items']}" + (f" (missing: {'; '.join(x['missing'])})"
                                                                            if x["missing"] else "")
    if h == "H2":
        bad = x["missing_sides"] + x["unjoined"]
        return f"{mark} {x['joints']} joints" + (f" (lacks {', '.join(bad)})" if bad else "")
    if h == "H3":
        a = x["axes"]
        return mark + " " + ", ".join(f"{k.split('_')[0]} {v['intent']} in {v['range']}" +
                                      (f" (own file {v['own_designer']})" if v.get("own_designer") is not None else "")
                                      for k, v in a.items())
    if h == "H4":
        if x.get("error") or x.get("note"):
            return f"{mark} {x.get('error') or x.get('note')}"
        if x["crisp_max"] is None:
            return f"{mark} no crisp element; flowing edges ≥ {x['flowing_min']} mm" + \
                (f" (too sharp: {', '.join(x['flowing_too_sharp'])})" if x["flowing_too_sharp"] else "")
        return f"{mark} crisp ≤ {x['crisp_max']} vs flowing ≥ {x['flowing_min']} mm (needs ≤ {CRISP_MARGIN} ×)"
    if h == "H5":
        return f"{mark} {x.get('verdict') or 'not judged'}" + (f", min axis {x['min_axis']}" if x.get("min_axis") else "")
    if h == "H6":
        if not x.get("masks"):
            return f"{mark} {x.get('note')}"
        return mark + " " + "; ".join(f"{m['mask']}: {'complete' if m.get('complete') else 'incomplete'}"
                                      f"{', built' if m.get('buildable') else (', not built' if m.get('buildable') is None else ', build failed')}"
                                      for m in x["masks"])
    return mark


def table(res: dict) -> str:
    hs = ("H1", "H2", "H3", "H4", "H5", "H6")
    lines = ["| sample | " + " | ".join(hs) + " |", "|---|" + "---|" * len(hs)]
    for k, r in res.items():
        lines.append(f"| {k} | " + " | ".join(_cell(r, h) for h in hs) + " |")
    n = {h: sum(1 for r in res.values() if r[h].get("pass")) for h in hs}
    lines.append("| **pass** | " + " | ".join(f"**{n[h]}/{len(res)}**" for h in hs) + " |")
    mel = [(k, p, v) for k, r in res.items() if r.get("melee") for p, v in r["melee"].items()]
    if mel:
        lines += ["", "| melee | designer | reading | intent | error reading → intent |", "|---|---|---|---|---|"]
        for k, p, v in mel:
            lines.append(f"| {k} {p} | {v['designer'][0]}–{v['designer'][1]} | {v['reading']} | {v['intent']} | "
                         f"{v['err_reading']} → {v['err_intent']} |")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=str(ROOT / "data" / "inputs"))
    ap.add_argument("--keys", default=",".join(KEYS))
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--json")
    ap.add_argument("--md")
    a = ap.parse_args(argv)
    res = run(Path(a.inputs), a.keys.split(","), a.build)
    t = table(res)
    print(t)
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1, default=str, ensure_ascii=False))
    if a.md:
        Path(a.md).write_text(t + "\n")
    return res


if __name__ == "__main__":
    main()
