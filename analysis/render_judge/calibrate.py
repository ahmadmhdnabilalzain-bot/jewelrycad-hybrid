"""Calibration of engine/render_judge.py (analysis/RENDER_JUDGE_CALIBRATION.md, issue #63).

Data (never the holdout targets):
  release training-data-v1: training_originals.zip → <data>/orig (the designers' 18 `*@R-viwe*` studio renders)
  release renders-gold-v1: <name>_renders.zip → <data>/gold/<name>/<name>/render_0N.png (exit run)

Stages (python calibrate.py <stage> --data <dir> --out <dir>):
  make     positives (designer studio renders) + 2 deliberately degraded copies of each (9 kinds, 4 of each)
           → <out>/images/*.png, blinded and shuffled as R01..; key in <out>/key.json
  sheets   blinded review sheets, two images each, with the ordered metal and stones printed (what the
           production provider is told) → <out>/sheets/S01.jpg ...
  exit     the exit set: the first 4 offered views of 5 complex gold designs → <out>/exit/E01.. + sheets;
           --round N (re-renders after renderer fixes, #162) → <out>/exitN/EN_01.., shuffled
  report   pre-checks + metric ranges + the recorded vision judgments (judgments.json, keyed R01../E01..)
           → results in judgments.json["results"] / ["exit"], tables printed in markdown
The vision judgments were made by a Claude session looking at the sheets (ledger #35), blind to the key.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import judge as J  # noqa: E402
import render_judge as R  # noqa: E402

KINDS = ("flat_lighting", "wrong_metal", "missing_gems", "noise", "blur", "cropped", "black_faces",
         "floating_gem", "zfight")
POS_METAL = "18k rose gold"  # every designer studio render in training-data-v1 is rose gold with diamonds
EXIT = {  # renders-gold-v1: complex designs (ledger #48), each in the karat a customer would order
    "mermaid": "18k yellow gold", "panther_ring": "22k yellow gold", "dragon": "21k yellow gold",
    "pendant10010": "21k yellow gold", "earring_3alola": "22k yellow gold"}
EXIT_VIEWS = 4
JUDGMENTS = os.path.join(HERE, "judgments.json")


def ensure(d):
    os.makedirs(d, exist_ok=True)
    return d


def on_white(path, max_side=2048) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB")
    im.thumbnail((max_side, max_side), Image.LANCZOS)
    return im


def _mask(a):
    return J.object_mask(a)


def degrade(im: Image.Image, kind: str, rng: np.random.Generator) -> Image.Image:
    a = np.asarray(im, float) / 255
    m = _mask(a)
    ys, xs = np.nonzero(m)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    side = max(x1 - x0, y1 - y0)
    luma = a @ np.array([0.2126, 0.7152, 0.0722])
    out = a.copy()
    if kind == "flat_lighting":  # shading squashed toward the mean: no modelling, no highlights
        mu = luma[m].mean()
        target = mu + 0.3 * (luma - mu)
        out[m] = np.clip(a[m] * (target[m] / np.maximum(luma[m], 1e-3))[:, None], 0, 1)
    elif kind == "wrong_metal":  # the ordered rose gold rendered as a white metal
        out[m] = np.clip(luma[m, None] * np.array([0.97, 0.99, 1.03]), 0, 1)
    elif kind == "missing_gems":  # gem pixels (bright, colourless) replaced by the flat metal colour: empty seats
        sat = (a.max(2) - a.min(2)) / (a.max(2) + 1e-6)
        gem = m & (sat < 0.12)
        gem = J.ndimage.binary_dilation(gem, iterations=2) & m
        metal = a[m & ~gem].mean(0) * 0.8
        out[gem] = metal
    elif kind == "noise":  # an undersampled, undenoised render: grain and fireflies
        out = np.clip(a + rng.normal(0, 0.05, a.shape), 0, 1)
        k = int(0.0005 * a.shape[0] * a.shape[1])
        out[rng.integers(0, a.shape[0], k), rng.integers(0, a.shape[1], k)] = 1.0
    elif kind == "blur":
        return im.filter(ImageFilter.GaussianBlur(0.005 * max(im.size)))
    elif kind == "cropped":  # a third of the piece outside the frame
        shift = int(x0 + 0.35 * (x1 - x0))
        out = np.ones_like(a)
        out[:, :a.shape[1] - shift] = a[:, shift:]
    elif kind == "black_faces":  # inverted normals: black triangles on the metal
        dark = Image.new("L", im.size, 0)
        d = ImageDraw.Draw(dark)
        for _ in range(8):
            i = rng.integers(len(xs))
            cx, cy, r = xs[i], ys[i], side * rng.uniform(0.03, 0.06)
            d.polygon([(cx + r * math.cos(t), cy + r * math.sin(t))
                       for t in rng.uniform(0, 2 * math.pi, 3)], fill=255)
        tri = (np.asarray(dark) > 0) & m
        out[tri] = 0.03
    elif kind == "floating_gem":  # a brilliant-cut gem drawn off the piece, in the empty background
        gim = Image.fromarray((a * 255).astype(np.uint8))
        d = ImageDraw.Draw(gim)
        r = max(12, int(side * 0.06))
        free = [(x, y) for x, y in ((x0 - 3 * r, y0 - 2 * r), (x1 + 3 * r, y0 - 2 * r), (x1 + 3 * r, y1 + 2 * r),
                                    (x0 - 3 * r, y1 + 2 * r))
                if r < x < im.size[0] - r and r < y < im.size[1] - r]
        cx, cy = free[0] if free else (im.size[0] - 2 * r, 2 * r)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(225, 228, 235), outline=(90, 95, 105), width=2)
        for t in range(8):
            ang = t * math.pi / 4
            d.line([(cx, cy), (cx + r * math.cos(ang), cy + r * math.sin(ang))], fill=(140, 145, 160), width=2)
            d.polygon([(cx, cy), (cx + r * math.cos(ang), cy + r * math.sin(ang)),
                       (cx + r * math.cos(ang + 0.4), cy + r * math.sin(ang + 0.4))],
                      fill=(250, 250, 255) if t % 2 else (170, 175, 190))
        return gim
    elif kind == "zfight":  # coplanar faces fighting: diagonal stripes over the metal
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        stripes = ((xx + yy) // max(3, int(side * 0.008))) % 2 == 0
        region = m & (xx > x0 + 0.2 * (x1 - x0)) & (xx < x0 + 0.8 * (x1 - x0))
        out[region & stripes] *= 0.45
    else:
        raise ValueError(kind)
    return Image.fromarray((np.clip(out, 0, 1) * 255).round().astype(np.uint8))


def stage_make(a):
    out = ensure(os.path.join(a.out, "images"))
    pos = sorted(glob.glob(os.path.join(a.data, "orig", "*@R-viwe*")))
    rng = np.random.default_rng(63)
    items = []
    for i, p in enumerate(pos):
        im = on_white(p)
        items.append({"src": os.path.basename(p), "set": "positive", "kind": "", "img": im})
        for kind in (KINDS[(2 * i) % len(KINDS)], KINDS[(2 * i + 1) % len(KINDS)]):
            items.append({"src": os.path.basename(p), "set": f"negative:{kind}", "kind": kind,
                          "img": degrade(im, kind, rng)})
    random.Random(63).shuffle(items)
    key = {}
    for n, it in enumerate(items, 1):
        rid = f"R{n:02d}"
        it["img"].save(os.path.join(out, f"{rid}.png"))
        key[rid] = {"src": it["src"], "set": it["set"], "kind": it["kind"], "metal": POS_METAL,
                    "stones": True}
    with open(os.path.join(a.out, "key.json"), "w") as f:
        json.dump(key, f, indent=1)
    print(len(items), "images")


def sheets(ids, img_dir, out_dir, labels, side=800, prefix="S"):
    ensure(out_dir)
    for s in range(0, len(ids), 2):
        pair = ids[s:s + 2]
        sheet = Image.new("RGB", (2 * side + 10, side + 30), (128, 128, 128))
        d = ImageDraw.Draw(sheet)
        for j, rid in enumerate(pair):
            im = Image.open(os.path.join(img_dir, f"{rid}.png")).convert("RGB")
            im.thumbnail((side, side), Image.LANCZOS)
            x = j * (side + 10)
            sheet.paste(im, (x + (side - im.width) // 2, 30 + (side - im.height) // 2))
            d.text((x + 6, 8), f"{rid}  ordered: {labels[rid]}", fill="black")
        sheet.save(os.path.join(out_dir, f"{prefix}{s // 2 + 1:02d}.jpg"), quality=92)


def stage_sheets(a):
    with open(os.path.join(a.out, "key.json")) as f:
        key = json.load(f)
    labels = {k: f"{v['metal']}, stones: {'yes' if v['stones'] else 'no'}" for k, v in key.items()}
    sheets(sorted(key), os.path.join(a.out, "images"), os.path.join(a.out, "sheets"), labels)


def exit_names(rnd: int) -> tuple[str, str, str]:
    """(image dir, key file, id prefix) of exit round `rnd`: round 1 is E01.. (#63), round N is EN_01.. (#162)."""
    if rnd == 1:
        return "exit", "exit_key.json", "E"
    return f"exit{rnd}", f"exit{rnd}_key.json", f"E{rnd}_"


def stage_exit(a):
    """Round 1 in design order (#63). Later rounds (re-renders after renderer fixes, #162) are shuffled with a fixed
    seed, so the review sheets do not give away which design or view an id is before it is judged."""
    d, kf, pre = exit_names(a.round)
    out = ensure(os.path.join(a.out, d))
    items = [(name, metal, v) for name, metal in EXIT.items() for v in range(1, EXIT_VIEWS + 1)]
    if a.round > 1:
        random.Random(162 + a.round).shuffle(items)
    gold = a.gold or "gold"
    key = {}
    for n, (name, metal, v) in enumerate(items, 1):
        eid = f"{pre}{n:02d}"
        on_white(os.path.join(a.data, gold, name, name, f"render_{v:02d}.png")).save(os.path.join(out, f"{eid}.png"))
        key[eid] = {"design": name, "view": f"render_{v:02d}.png", "metal": metal, "stones": False}
    with open(os.path.join(a.out, kf), "w") as f:
        json.dump(key, f, indent=1)
    labels = {k: f"{v['metal']}, stones: no" for k, v in key.items()}
    sheets(sorted(key), out, os.path.join(a.out, f"{d}_sheets"), labels, prefix="X" if a.round == 1 else f"X{a.round}_")


def stage_report(a):
    with open(JUDGMENTS, encoding="utf-8") as f:
        data = json.load(f)
    rec = R.RecordedRenderProvider(data)
    rows = []
    with open(os.path.join(a.out, "key.json")) as f:
        key = json.load(f)
    for rid, k in sorted(key.items()):
        p = os.path.join(a.out, "images", f"{rid}.png")
        vj = rec.judge_render(None, key=rid)
        v = R.judge_render(p, vj)
        nv = R.judge_render(p, None)
        rows.append({"id": rid, **{x: k[x] for x in ("src", "set", "kind")}, "verdict": v.verdict,
                     "vision_rules": R.render_rubric_verdict(vj), "vision_own": vj.verdict,
                     "no_vision": nv.verdict, "precheck": v.signals["precheck"]["failures"],
                     "pc_values": {x: y for x, y in v.signals["precheck"]["values"].items() if x != "metrics"},
                     "metrics": v.signals.get("metrics", {}).get("verdict"), "scores": vj.scores,
                     "reasons": v.reasons})
    data["results"] = rows
    import render as RD  # metal-aware ranges, as render_job uses them
    rounds = {}
    for rnd in range(1, 100):
        d, kf, _ = exit_names(rnd)
        if not os.path.exists(os.path.join(a.out, kf)):
            continue
        with open(os.path.join(a.out, kf)) as f:
            ekey = json.load(f)
        if not all(eid in rec.data for eid in ekey):
            print(f"exit round {rnd}: judgments not recorded yet")
            continue
        ex = []
        for eid, k in sorted(ekey.items(), key=lambda kv: (list(EXIT).index(kv[1]["design"]), kv[1]["view"])):
            p = os.path.join(a.out, d, f"{eid}.png")
            vj = rec.judge_render(None, key=eid)
            v = R.judge_render(p, vj, ranges=RD.judge_ranges(RD.metal_key("gold_yellow", k["metal"][:2]))[0])
            ex.append({"id": eid, **k, "verdict": v.verdict, "scores": vj.scores, "reasons": v.reasons,
                       "precheck": v.signals["precheck"]["failures"]})
        rounds[rnd] = ex
        data["exit" if rnd == 1 else f"exit{rnd}"] = ex
    with open(JUDGMENTS, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    pos = [r for r in rows if r["set"] == "positive"]
    neg = [r for r in rows if r["set"] != "positive"]
    cnt = lambda rs, v: sum(r["verdict"] == v for r in rs)  # noqa: E731
    print(f"| set | n | CATALOGUE | ACCEPTABLE | REJECT | metrics-only judge 'catalogue' |")
    print("|---|---|---|---|---|---|")
    for name, rs in [("designer studio renders", pos)] + [(f"degraded: {k}", [r for r in neg if r['kind'] == k])
                                                           for k in KINDS]:
        print(f"| {name} | {len(rs)} | {cnt(rs, R.CATALOGUE)} | {cnt(rs, R.ACCEPTABLE)} | {cnt(rs, R.REJECT)} | "
              f"{sum(r['metrics'] == 'catalogue' for r in rs)} |")
    print(f"positives ≥ ACCEPTABLE: {len(pos) - cnt(pos, R.REJECT)}/{len(pos)}; "
          f"negatives CATALOGUE: {cnt(neg, R.CATALOGUE)}/{len(neg)}; negatives REJECT: {cnt(neg, R.REJECT)}")
    for x in ("clip_high", "bg_noise", "object_noise"):
        print(f"precheck {x}: positives max {max(r['pc_values'].get(x, 0) for r in pos):.4f}; noise negatives min "
              f"{min(r['pc_values'].get(x, 0) for r in neg if r['kind'] == 'noise'):.4f}")
    for rnd, ex in rounds.items():
        print(f"\nexit round {rnd}:")
        for d in EXIT:
            vs = [r for r in ex if r["design"] == d]
            dv = R.design_render_verdict([R.RenderVerdict(r["verdict"], [], {}) for r in vs])
            print(f"| {d} | {EXIT[d]} | {' '.join(r['verdict'][0] for r in vs)} | {dv} |")
    for r in rows + [r for ex in rounds.values() for r in ex]:
        if r["verdict"] != (R.CATALOGUE if r.get("set") == "positive" or "design" in r else R.REJECT):
            print(r["id"], r.get("set", r.get("design")), r["verdict"], r["reasons"][:4], r["precheck"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["make", "sheets", "exit", "report"])
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--round", type=int, default=1, help="exit round (1: #63; 2+: re-renders, #162)")
    ap.add_argument("--gold", default=None, help="exit: renders folder under --data (default gold)")
    a = ap.parse_args()
    {"make": stage_make, "sheets": stage_sheets, "exit": stage_exit, "report": stage_report}[a.stage](a)
