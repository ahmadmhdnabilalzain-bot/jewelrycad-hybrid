"""Phase 3c calibration: concept-preserving variations on 8 training photos + 2 iconic-style designs.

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
  generate  needs TRIPO_API_KEY (Ubicloud workflow .github/workflows/variations.yml): concept images
  grids     image grids
  report    verdicts from judgments.json → results.json, printed as a table
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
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
        # task metadata lives in the repo so a paid task is resumed, never paid twice
        for v in p.variations:
            tj = os.path.join(d, f"{v.id}.task.json")
            if os.path.exists(tj):
                os.makedirs(work, exist_ok=True)
                with open(tj) as f, open(os.path.join(work, f"{v.id}.task.json"), "w") as g:
                    g.write(f.read())
        recs = V.generate_concept_images(p, src_png, work, client, budget, a.model, only=todo)
        for r in recs:
            tj, keep = os.path.join(work, f"{r['id']}.task.json"), os.path.join(d, f"{r['id']}.task.json")
            if os.path.exists(tj):
                with open(tj) as f, open(keep, "w") as g:
                    g.write(f.read())
            elif os.path.exists(keep):  # the task failed and was booked: a rerun starts a fresh one
                os.remove(keep)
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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["plan", "generate", "grids", "report"])
    ap.add_argument("--zip", help="training_originals.zip (generate)")
    ap.add_argument("--work", default="/tmp/variations_work")
    ap.add_argument("--model", default=V.DEFAULT_MODEL)
    a = ap.parse_args()
    {"plan": stage_plan, "generate": stage_generate, "grids": stage_grids, "report": stage_report}[a.stage](a)
