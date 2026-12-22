"""Phase 3c calibration: concept-preserving variations.

Round 1 (stages plan/generate/grids/report): 8 training photos + 2 iconic-style designs, 100 credits.
Round 2 (stages *2, issue #121): the same 10 + 3 complex/brand designs (ledger #48), through the engine's own
judge filter (`variations.run_job(judge=...)`): candidates per variation along a model ladder, only judged-pass
candidates presented, withheld variations back-filled. Then castability of every set's build routes. 150 credits.
  probe2        Tripo balance (no credits)
  generate2     run_job per set with the recorded judge (judgments_r2.json); stops at candidates awaiting a
                judgment, so it is re-run after each judging pass. Writes round2.json, img/<set>/<vid>.c<k>.jpg
  image3d2      paid image-to-3D (Tripo cache first) for presented sculpt_3d variations, within the same cap
  castability2  source geometry and new 3D through repair -> castability (no credits) -> castability_r2.json
  grids2/report2  grids_r2/ and results_r2.json

Inputs (all in the repo except the training photos):
  analysis/variations/specs/<set>.json  source DesignSpec (training: the blind Phase 2 reading; iconic: hand-written)
  release training-data-v1 / training_originals.zip  the 8 training photos (never the holdout)
  analysis/variations/sources/*.png     the iconic-style sources (analysis/variations/iconic.py)
Outputs:
  analysis/variations/plans.json        the variation plan per set (engine/variations.py plan_variations, n=3)
  analysis/variations/img/<set>/        src.jpg + <vid>.jpg concept images, <vid>.task.json for paid tasks
  analysis/variations/credits.json      credit ledger (hard cap 100 credits for development)
  analysis/variations/grids/<set>.jpg   image grid per set (source | variations), overview.jpg
  analysis/variations/judgments.json    recorded vision judgments (Claude session, founder ledger #35)
  analysis/variations/results.json      per-variation and per-set verdicts (report stage)

Stages (run from engine/):  python ../analysis/variations/calibrate.py <stage> [--zip training_originals.zip]
  plan      write plans.json
  generate  needs TRIPO_API_KEY (workflow .github/workflows/variations.yml): concept images
  grids     image grids
  report    verdicts from judgments.json → results.json, printed as a table
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import sys
import time
import zipfile

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
sys.path.insert(0, HERE)
import variations as V  # noqa: E402

SETS = ["ring021", "glbr0031", "love_bangle", "quatrefoil", "rg168", "adcad323", "gpd0006", "r46", "rg112",
        "scrollband"]
N = 3
CAP = 100.0
IMG, GRIDS = os.path.join(HERE, "img"), os.path.join(HERE, "grids")
LEDGER = os.path.join(HERE, "credits.json")


def load_spec(k):
    with open(os.path.join(HERE, "specs", f"{k}.json"), encoding="utf-8") as f:
        return json.load(f)


def plan(k):
    return V.plan_variations(load_spec(k)["spec"], N)


def stage_plan(a):
    out = {}
    for k in SETS:
        p = plan(k)
        out[k] = {"source": load_spec(k)["source"], **p.to_dict()}
    with open(os.path.join(HERE, "plans.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for k, p in out.items():
        print(k, [(v["id"], v["attribute"], v["method"]) for v in p["variations"]])


def source_image(k, zf):
    s = load_spec(k)
    if s["source"] == "iconic":
        return Image.open(os.path.join(HERE, s["photo"])).convert("RGB")
    names = [n for n in zf.namelist() if os.path.basename(n) == s["photo"]]
    if not names:
        raise SystemExit(f"{k}: {s['photo']} not in the training zip")
    data = zf.read(names[0])
    if hashlib.sha256(data).hexdigest() != s["photo_sha256"]:
        raise SystemExit(f"{k}: sha256 mismatch for {s['photo']}")
    return Image.open(io.BytesIO(data)).convert("RGB")


def save_jpg(im, path, side=768):
    im = im.copy()
    im.thumbnail((side, side))
    im.save(path, quality=88)


def stage_generate(a):
    zf = zipfile.ZipFile(a.zip) if a.zip else None
    client = None
    budget = V.CreditBudget(LEDGER, CAP, default_estimate=10.0)
    for k in SETS:
        d = os.path.join(IMG, k)
        os.makedirs(d, exist_ok=True)
        src = source_image(k, zf)
        src_png = os.path.join(a.work, f"{k}_src.png")
        os.makedirs(a.work, exist_ok=True)
        src.save(src_png)
        if not os.path.exists(os.path.join(d, "src.jpg")):
            save_jpg(src, os.path.join(d, "src.jpg"))
        p = plan(k)
        todo = [v.id for v in p.variations if not os.path.exists(os.path.join(d, f"{v.id}.jpg"))]
        if not todo:
            print(k, "complete")
            continue
        if client is None and any(v.method == "image_edit" for v in p.variations if v.id in todo):
            client = V.TripoImageClient()
            bal = client.connect()
            budget.data.setdefault("balance_log", []).append({"when": "start", "base": client.base, **bal})
            budget.save()
            print("region", client.base, "balance", bal.get("balance"))
        work = os.path.join(a.work, k)
        # paid records live in the repo so a paid task is resumed, never paid twice (one candidate: <id> is <id>.c1)
        stems = [(vid, f"{vid}.c1") for vid in todo]
        seed_paid(d, work, stems)
        try:
            recs = V.generate_concept_images(p, src_png, work, client, budget, a.model, only=todo)
        finally:
            keep_paid(d, work, stems)
        for r in recs:
            if r.get("image") and os.path.exists(r["image"]):
                save_jpg(Image.open(r["image"]).convert("RGB"), os.path.join(d, f"{r['id']}.jpg"))
            print(k, r["id"], r["attribute"], r["method"], r["status"], "credits", r.get("credits"))
        print(f"spent so far {budget.spent} / {CAP} (price per image {budget.data.get('price_per_image')})")
    if client is not None:
        budget.data.setdefault("balance_log", []).append({"when": "end", "balance": client.balance()})
        budget.save()


def _font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


def frozen_plans():
    """The plans the images were generated from (plans.json, written by the workflow's `plan` stage)."""
    with open(os.path.join(HERE, "plans.json"), encoding="utf-8") as f:
        return json.load(f)


def stage_grids(a):
    os.makedirs(GRIDS, exist_ok=True)
    cell, cap_h = 360, 58
    rows = []
    plans = frozen_plans()
    for k in SETS:
        d = os.path.join(IMG, k)
        tiles = [("SOURCE", os.path.join(d, "src.jpg"))] + [
            (f"{v['id']} {v['attribute']} ({'local' if v['method'] == 'recolour' else 'Tripo'})\n{v['title']}",
             os.path.join(d, f"{v['id']}.jpg")) for v in plans[k]["variations"]]
        g = Image.new("RGB", (cell * len(tiles), cell + cap_h), "white")
        dr = ImageDraw.Draw(g)
        for i, (label, path) in enumerate(tiles):
            if os.path.exists(path):
                im = Image.open(path).convert("RGB")
                im.thumbnail((cell - 8, cell - 8))
                g.paste(im, (i * cell + (cell - im.width) // 2, cap_h + (cell - im.height) // 2))
            else:
                dr.text((i * cell + 20, cap_h + cell // 2), "not generated", fill="red", font=_font(18))
            dr.multiline_text((i * cell + 6, 4), label, fill="black", font=_font(15), spacing=3)
        g.save(os.path.join(GRIDS, f"{k}.jpg"), quality=85)
        rows.append(g)
    w = max(r.width for r in rows)
    ov = Image.new("RGB", (w, sum(r.height for r in rows)), "white")
    y = 0
    for r in rows:
        ov.paste(r, (0, y))
        y += r.height
    ov.thumbnail((1440, 99999))
    ov.save(os.path.join(GRIDS, "overview.jpg"), quality=82)
    print("grids written")


def stage_report(a):
    with open(os.path.join(HERE, "judgments.json"), encoding="utf-8") as f:
        J = json.load(f)["judgments"]
    out, sets = {}, {}
    plans = frozen_plans()
    for k in SETS:
        vs = []
        for v in plans[k]["variations"]:
            key = f"{k}/{v['id']}"
            if key not in J:
                vs.append({"key": key, "attribute": v["attribute"], "method": v["method"], "missing": True,
                           "passed": False})
                continue
            r = V.variation_verdict(J[key], v["attribute"])
            vs.append({"key": key, "attribute": v["attribute"], "method": v["method"], **r,
                       "scores": {c: J[key][c] for c in V.VARIATION_CRITERIA}, "edit_score": J[key]["edit_visible"]})
        out[k] = vs
        sets[k] = V.set_verdict(vs)
    gen = [v for vs in out.values() for v in vs if v["method"] == "image_edit"]
    summary = {
        "sets_passed": sum(sets.values()), "sets": len(sets), "exit_bar": "8/10",
        "exit_met": sum(sets.values()) >= 8,
        "variations_passed": sum(v["passed"] for vs in out.values() for v in vs),
        "variations": sum(len(vs) for vs in out.values()),
        "generated_passed": sum(v["passed"] for v in gen), "generated": len(gen),
        "concept_kept": sum(bool(v.get("concept_kept")) for vs in out.values() for v in vs),
        "edit_visible": sum(bool(v.get("edit_visible")) for vs in out.values() for v in vs),
        "clean": sum(bool(v.get("clean")) for vs in out.values() for v in vs),
        "by_attribute": {a: f"{sum(v['passed'] for vs in out.values() for v in vs if v['attribute'] == a)}/"
                            f"{sum(1 for vs in out.values() for v in vs if v['attribute'] == a)}"
                         for a in sorted({v["attribute"] for vs in out.values() for v in vs})},
    }
    with open(os.path.join(HERE, "results.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "sets": sets, "variations": out}, f, indent=1)
    print(json.dumps(summary, indent=1))
    for k in SETS:
        print(f"{k:12s} {'PASS' if sets[k] else 'fail'}  " + "  ".join(
            f"{v['key'].split('/')[1]}:{v['attribute']}:{'ok' if v['passed'] else 'X'}" for v in out[k]))


# ---------------------------------------------------------------------------------------------------------
# Round 2 (issue #121)
# ---------------------------------------------------------------------------------------------------------

COMPLEX = ["mermaid", "cb08", "cb21"]
SETS2 = SETS + COMPLEX
CAP2 = 150.0  # founder cap for round 2: concept images + image-to-3D
LEDGER2 = os.path.join(HERE, "credits_r2.json")
JUDG2 = os.path.join(HERE, "judgments_r2.json")
ROUND2 = os.path.join(HERE, "round2.json")
CAST2 = os.path.join(HERE, "castability_r2.json")
GRIDS2 = os.path.join(HERE, "grids_r2")
MAX_CANDIDATES = 2
TRIPO_3D_CREDITS = 40.0  # v3.1 detailed geometry (Phase 0)
# Paid image-to-3D of sculpt_3d variations, in this order, while the round-2 cap allows (after pass 1 had spent
# 110 of 150, one fits: the wide-band pattern swap, the purest "new sculpted metal" case of the set).
IMAGE3D_ORDER = ["scrollband", "r46"]
DESIGNER_STL = {  # training sets: the designer's STL of the same photo (analysis/pairs/<set>.json)
    "ring021": ["Ring021.stl"], "glbr0031": ["GLBR-0031.stl"], "rg168": ["1 (168).stl"],
    "adcad323": ["ADCAD-323.stl"], "gpd0006": ["GPD-0006.stl"], "r46": ["R46/01.stl", "R46/02.stl"],
    "rg112": ["Rg112Nf.stl"], "scrollband": ["drnGNf.stl"]}
KIND2 = {"glbr0031": "bracelet", "gpd0006": "pendant", "love_bangle": "bracelet", "quatrefoil": "pendant",
         "cb21": "bracelet"}


def judge2():
    """Recorded judge for round 2. Round-1 judgments carry over as candidate c1 of the same variation (the plans
    of the 10 round-1 sets are unchanged, test_variations.test_repo_specs_plan)."""
    with open(os.path.join(HERE, "judgments.json"), encoding="utf-8") as f:
        j1 = json.load(f)["judgments"]
    data = {f"{k.split('/')[0]}/{k.split('/')[1]}.c1": v for k, v in j1.items()}
    if os.path.exists(JUDG2):
        with open(JUDG2, encoding="utf-8") as f:
            data.update(json.load(f)["judgments"])
    return V.RecordedVariationJudge(data)


def repo_cand(k, vid, c):
    """Repo path of candidate c of a variation: round-1 images (<vid>.jpg) are candidate 1 of their set."""
    old = os.path.join(IMG, k, f"{vid}.jpg")
    return old if c == 1 and k in SETS and os.path.exists(old) else os.path.join(IMG, k, f"{vid}.c{c}.jpg")


def source_image2(k, zf, bench):
    s = load_spec(k)
    if s["source"] == "bench":
        im = Image.open(os.path.join(bench, s["photo"]))
        if im.mode in ("RGBA", "LA"):  # the preprocessed Tripo upload: transparent -> white studio background
            bg = Image.new("RGB", im.size, "white")
            bg.paste(im, mask=im.getchannel("A"))
            return bg
        return im.convert("RGB")
    return source_image(k, zf)


PAID_RECORDS = (".task.json", ".started.json")  # tools/tripo_generate.py paid_task: known task | no clear answer


def seed_paid(kept, work, stems):
    """Put a paid request's record from the repo into the work folder, unless the work folder knows more."""
    os.makedirs(work, exist_ok=True)
    for a, b in stems:
        if not any(os.path.exists(os.path.join(work, b + x)) for x in PAID_RECORDS):
            for x in PAID_RECORDS:
                if os.path.exists(os.path.join(kept, a + x)):
                    shutil.copyfile(os.path.join(kept, a + x), os.path.join(work, b + x))


def keep_paid(kept, work, stems):
    """The repo's records say what the work folder's say: a failed task's is gone (a rerun starts a fresh one)."""
    for a, b in stems:
        for x in PAID_RECORDS:
            src, dst = os.path.join(work, b + x), os.path.join(kept, a + x)
            if os.path.exists(src):
                shutil.copyfile(src, dst)
            elif os.path.exists(dst):
                os.remove(dst)


def paid_candidates(*folders):
    """The (<id>.c<k>, <id>.c<k>) pairs that have a record in one of the folders."""
    names = {f[:-len(x)] for d in folders if os.path.isdir(d) for f in os.listdir(d) for x in PAID_RECORDS if f.endswith(x)}
    return [(n, n) for n in sorted(names) if n.rpartition(".c")[2].isdigit()]


def stage_probe2(a):
    client = V.TripoImageClient()
    bal = client.connect()
    budget = V.CreditBudget(LEDGER2, CAP2, default_estimate=10.0)
    budget.data.setdefault("balance_log", []).append({"when": "probe", "base": client.base, **bal})
    budget.save()
    print("region", client.base, "balance", bal.get("balance"), "frozen", bal.get("frozen"),
          "| round-2 cap", CAP2, "spent", budget.spent)


def stage_generate2(a):
    zf = zipfile.ZipFile(a.zip) if a.zip else None
    budget = V.CreditBudget(LEDGER2, CAP2, default_estimate=10.0)
    judge = judge2()
    client = None
    if os.environ.get("TRIPO_API_KEY"):
        client = V.TripoImageClient()
        client.connect()
    out = json.load(open(ROUND2, encoding="utf-8")) if os.path.exists(ROUND2) else {}
    for k in (a.only.split(",") if a.only else SETS2):
        d, work = os.path.join(IMG, k), os.path.join(a.work, k)
        os.makedirs(d, exist_ok=True)
        os.makedirs(work, exist_ok=True)
        src = source_image2(k, zf, a.bench)
        src_png = os.path.join(a.work, f"{k}_src.png")
        src.save(src_png)
        if not os.path.exists(os.path.join(d, "src.jpg")):
            save_jpg(src, os.path.join(d, "src.jpg"))
        # seed the work dir with every candidate and paid task already on the branch (never paid twice)
        seed_paid(d, work, paid_candidates(d))
        for vid in sorted({f.split(".")[0] for f in os.listdir(d) if f.startswith(("v", "x_"))}):
            for c in range(1, MAX_CANDIDATES + 2):
                rp = repo_cand(k, vid, c)
                if os.path.exists(rp):
                    Image.open(rp).convert("RGB").save(os.path.join(work, f"{vid}.c{c}.png"))
        job = {"spec": load_spec(k)["spec"], "photo": src_png, "out_dir": work, "n": N, "model": a.model,
               "max_candidates": MAX_CANDIDATES}
        try:
            res = V.run_job(job, client, budget, judge=judge)
        finally:
            keep_paid(d, work, paid_candidates(d, work))
        for v in res["variations"]:
            for c in v["candidates"]:
                if os.path.exists(c["image"]):
                    rp = repo_cand(k, v["id"], c["k"])
                    if not os.path.exists(rp):
                        save_jpg(Image.open(c["image"]).convert("RGB"), rp)
                    c["image"] = os.path.relpath(rp, HERE)
            v["image"] = os.path.relpath(repo_cand(k, v["id"], next(
                c["k"] for c in v["candidates"] if (c.get("verdict") or {}).get("passed"))), HERE) \
                if v["image_status"] == "ok" else None
            print(k, v["id"], v["attribute"], v["route"], v["image_status"],
                  [(c["k"], c["model"], (c.get("screen") or {}).get("ok"), (c.get("verdict") or {}).get("passed"))
                   for c in v["candidates"]])
        out[k] = {"source": load_spec(k)["source"], "complex": bool(load_spec(k).get("complex")),
                  **{x: res[x] for x in ("family", "concept", "variable", "concept_text", "variations", "withheld",
                                         "declined", "flags")}}
        with open(ROUND2, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1, ensure_ascii=False)
    print(f"round 2 spent {budget.spent} / {CAP2}; prices {budget.data.get('prices')}")
    if client is not None:
        budget.data.setdefault("balance_log", []).append({"when": "generate2 end", "balance": client.balance()})
        budget.save()


def presented(k, r2):
    """The variations a customer sees for set k: judged-pass, in plan order, at most N."""
    return [v for v in r2[k]["variations"] if v.get("image")][:N]


def stage_image3d2(a):
    """Paid image-to-3D of presented sculpt_3d variations (Tripo cache first), inside the round-2 cap."""
    import tripo_generate as T
    r2 = json.load(open(ROUND2, encoding="utf-8"))
    budget = V.CreditBudget(LEDGER2, CAP2, default_estimate=10.0)
    hdr = {"Authorization": f"Bearer {T.api_key()}"}
    base = T.pick_base(hdr)
    out = os.path.join(a.work, "3d")
    os.makedirs(out, exist_ok=True)
    from pathlib import Path
    for k in IMAGE3D_ORDER:
        for v in presented(k, r2) if k in r2 else []:
            if v["route"] != "sculpt_3d":
                continue
            hid = f"{k}_{v['id']}"
            stems = [(f"{v['id']}.3d", hid)]
            seed_paid(os.path.join(IMG, k), out, stems)  # resume a paid task, never pay twice
            png = T.preprocess_photo(hid, Path(os.path.join(HERE, v["image"])), Path(out))

            def before_paid(step, hid=hid):
                budget.reserve(f"{hid} {step}", cost=TRIPO_3D_CREDITS)
            try:
                d = T.generate(base, hid, png, "v3.1-20260211", hdr, Path(out), autofix=True, before_paid=before_paid)
            except V.BudgetExceeded as e:
                print(hid, "budget:", e)
                continue
            finally:
                keep_paid(os.path.join(IMG, k), out, stems)
            if d is not None:  # paid now (None = cache hit)
                budget.record(task_id=d.get("task_id"), key=f"{k}/{v['id']}.3d", model="v3.1-20260211 image-to-model",
                              credits=float(d.get("credits_consumed") or TRIPO_3D_CREDITS),
                              measured=d.get("credits_consumed") is not None)
            print(hid, "glb", os.path.exists(os.path.join(out, f"{hid}.glb")))
    print(f"round 2 spent {budget.spent} / {CAP2}")


def _designer_meshes(root, names):
    """Designer STL(s) of a set, found by path suffix under the unpacked training data (training_originals.zip,
    training_designer_stl.zip and the vendor ZIPs inside them, unpacked as in phase1.yml)."""
    import trimesh
    import repair as R
    files = [os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs if f.lower().endswith(".stl")]
    parts = []
    for want in names:
        hits = sorted(f for f in files if f.replace(os.sep, "/").endswith("/" + want))
        if not hits:
            raise FileNotFoundError(want)
        parts.append(R.load_mesh(hits[0]))
    return trimesh.util.concatenate(parts)


def cast_one(args):
    """(set, label, kind, mesh source) -> castability verdict of that geometry after repair (one process each)."""
    k, label, kind, src = args
    import castability as CA
    import repair as R
    t = time.time()
    try:
        if src[0] == "glb":
            mesh, floor = R.scale_to(R.load_mesh(src[1], units="none"), src[2]), True
        elif src[0] == "data":
            mesh, floor = _designer_meshes(src[1], src[2]), False
        else:  # iconic procedural mesh (analysis/variations/iconic.py), mm
            import iconic
            mesh = iconic.love_bangle() if k == "love_bangle" else iconic.quatrefoil()[0]
            floor = False
        fixed, rep = R.repair(mesh, floor=floor)
        crep, _ = CA.analyse(__import__("numpy").asarray(fixed.triangles, float), kind=kind, scale=1.0,
                             max_points=2_000_000)
        return {"set": k, "geometry": label, "kind": kind, "verdict": crep["verdict"],
                "checks": {c: x.get("verdict") for c, x in crep.get("checks", {}).items()},
                "watertight": bool(rep.get("watertight")), "seconds": round(time.time() - t, 1)}
    except Exception as e:  # noqa: BLE001 - a failed check is a result
        return {"set": k, "geometry": label, "kind": kind, "verdict": "error", "error": repr(e)[:300]}


NOMINAL_GLB_MM = {"ring_figurative": 24.0, "ring_signet": 22.0, "bracelet": 68.0, "ring": 22.0}  # bench_complex


def stage_castability2(a):
    """Castability of each set's build routes: the source geometry (cached Tripo GLB for complex sets, the
    designer STL of the same photo for training sets, the procedural mesh for iconic sets) and the new Tripo
    GLB of every presented sculpt_3d variation. No credits."""
    import multiprocessing
    r2 = json.load(open(ROUND2, encoding="utf-8")) if os.path.exists(ROUND2) else {}
    jobs = []
    for k in SETS2:
        s, kind = load_spec(k), KIND2.get(k, "ring")
        if s.get("source_3d"):
            d = a.bench if s["source_3d"]["release"] == "bench-complex-v1" else a.mv
            jobs.append((k, "source: cached Tripo GLB", kind, ("glb", os.path.join(d, s["source_3d"]["asset"]),
                                                                 NOMINAL_GLB_MM[s["source_3d"]["category"]])))
        elif s["source"] == "training":
            jobs.append((k, "source: designer STL", kind, ("data", a.data, DESIGNER_STL[k])))
        else:
            jobs.append((k, "source: procedural mesh", kind, ("iconic",)))
        for v in presented(k, r2) if k in r2 else []:
            g = os.path.join(a.work, "3d", f"{k}_{v['id']}.glb")
            if v["route"] == "sculpt_3d" and os.path.exists(g):
                cat = (s.get("source_3d") or {}).get("category", "bracelet" if kind == "bracelet" else "ring")
                jobs.append((k, f"{v['id']}: new Tripo GLB", kind, ("glb", g, NOMINAL_GLB_MM[cat])))
    if a.only:
        jobs = [j for j in jobs if j[0] in a.only.split(",")]
    done = json.load(open(CAST2, encoding="utf-8")) if os.path.exists(CAST2) else []
    keep = {(r["set"], r["geometry"]) for r in done} - {(j[0], j[1]) for j in jobs}
    out = [r for r in done if (r["set"], r["geometry"]) in keep]
    with multiprocessing.get_context("spawn").Pool(1, maxtasksperchild=1) as pool:
        for r in pool.imap(cast_one, jobs):
            print(json.dumps(r), flush=True)
            out.append(r)
    with open(CAST2, "w", encoding="utf-8") as f:
        json.dump(sorted(out, key=lambda r: (r["set"], r["geometry"])), f, indent=1)


def stage_grids2(a):
    os.makedirs(GRIDS2, exist_ok=True)
    r2 = json.load(open(ROUND2, encoding="utf-8"))
    cell, cap_h = 300, 58
    for k in r2:
        d = os.path.join(IMG, k)
        tiles = [("SOURCE", os.path.join(d, "src.jpg"))]
        for v in r2[k]["variations"]:
            for c in v["candidates"]:
                ok = (c.get("verdict") or {}).get("passed")
                mark = "SHOWN" if ok else ("rejected" if c.get("verdict") or c.get("screen", {}).get("ok") is False
                                            else "pending")
                tiles.append((f"{v['id']} {v['attribute']} c{c['k']} {c['model']}\n{mark}",
                              os.path.join(HERE, c["image"]) if not os.path.isabs(c["image"]) else c["image"]))
        g = Image.new("RGB", (cell * len(tiles), cell + cap_h), "white")
        dr = ImageDraw.Draw(g)
        for i, (label, path) in enumerate(tiles):
            if os.path.exists(path):
                im = Image.open(path).convert("RGB")
                im.thumbnail((cell - 8, cell - 8))
                g.paste(im, (i * cell + (cell - im.width) // 2, cap_h + (cell - im.height) // 2))
            dr.multiline_text((i * cell + 6, 4), label, fill="darkgreen" if "SHOWN" in label else "black",
                              font=_font(14), spacing=3)
        g.save(os.path.join(GRIDS2, f"{k}.jpg"), quality=85)
    print("grids_r2 written")


def stage_report2(a):
    r2 = json.load(open(ROUND2, encoding="utf-8"))
    cast = json.load(open(CAST2, encoding="utf-8")) if os.path.exists(CAST2) else []
    cv = {(r["set"], r["geometry"]): r["verdict"] for r in cast}
    sets, rows = {}, {}
    for k in SETS2:
        if k not in r2:
            continue
        shown = presented(k, r2)
        src_cast = next((v for (s, g), v in cv.items() if s == k and g.startswith("source")), None)
        per = []
        for v in shown:
            if v["route"] == "sculpt_3d":
                c = cv.get((k, f"{v['id']}: new Tripo GLB"))  # measured on its own new mesh, or unknown
            else:
                c = src_cast  # source_3d: the same cast geometry; bounded_3d: engineered parts, source's verdict
            per.append({"id": v["id"], "attribute": v["attribute"], "route": v["route"], "castability": c,
                        "candidate": next(x["k"] for x in v["candidates"] if (x.get("verdict") or {}).get("passed"))})
        concept = len(shown) == N  # every presented variation passed the judge; a short set fails
        castable = V.set_castable([p["castability"] for p in per])
        rows[k] = {"shown": per, "withheld": r2[k].get("withheld", []), "concept_ok": concept, "castable": castable,
                   "source_castability": src_cast, "complex": r2[k].get("complex", False),
                   "pending": [v["id"] for v in r2[k]["variations"] if v["image_status"].startswith("pending")]}
        sets[k] = concept and castable
    cands = [c for k in r2 for v in r2[k]["variations"] for c in v["candidates"] if c["model"] != "local"]
    judged = [c for c in cands if c.get("verdict") is not None]
    orig = [k for k in SETS if k in sets]
    summary = {
        "sets_passed": sum(sets.values()), "sets": len(sets),
        "original10_passed": sum(sets[k] for k in orig), "original10": len(orig),
        "complex_passed": sum(sets[k] for k in COMPLEX if k in sets), "complex": sum(1 for k in COMPLEX if k in sets),
        "exit_bar": ">= 8/10 (and >= 80% of all sets)",
        "exit_met": sum(sets[k] for k in orig) >= 8 and sum(sets.values()) >= 0.8 * len(sets),
        "concept_ok": sum(r["concept_ok"] for r in rows.values()), "castable": sum(r["castable"] for r in rows.values()),
        "paid_candidates": len(cands), "paid_candidates_judged": len(judged),
        "paid_candidates_passed": sum(bool(c["verdict"].get("passed")) for c in judged),
        "screen_rejected": sum(1 for c in cands if (c.get("screen") or {}).get("ok") is False),
        "withheld": {k: r["withheld"] for k, r in rows.items() if r["withheld"]},
        "pending": {k: r["pending"] for k, r in rows.items() if r["pending"]},
    }
    with open(os.path.join(HERE, "results_r2.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "sets": sets, "rows": rows}, f, indent=1)
    print(json.dumps(summary, indent=1))
    for k, r in rows.items():
        print(f"{k:12s} {'PASS' if sets[k] else 'fail'} concept={r['concept_ok']} castable={r['castable']} "
              f"src={r['source_castability']} " + " ".join(f"{p['id']}:{p['attribute']}:{p['route']}:{p['castability']}"
                                                           for p in r["shown"]))


if __name__ == "__main__":
    stages = {"plan": stage_plan, "generate": stage_generate, "grids": stage_grids, "report": stage_report,
              "probe2": stage_probe2, "generate2": stage_generate2, "image3d2": stage_image3d2,
              "castability2": stage_castability2, "grids2": stage_grids2, "report2": stage_report2}
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=list(stages))
    ap.add_argument("--zip", help="training_originals.zip (generate, generate2, castability2)")
    ap.add_argument("--bench", default="/tmp/bench", help="bench-complex-v1 assets: CB*.input.png, CB*.glb")
    ap.add_argument("--mv", default="/tmp/mv", help="complex-multiview assets: mermaid-single.glb")
    ap.add_argument("--data", default="/tmp/tdx", help="unpacked training data (castability2)")
    ap.add_argument("--work", default="/tmp/variations_work")
    ap.add_argument("--model", default=V.DEFAULT_MODEL)
    ap.add_argument("--only", default="", help="comma-separated sets")
    a = ap.parse_args()
    stages[a.stage](a)
