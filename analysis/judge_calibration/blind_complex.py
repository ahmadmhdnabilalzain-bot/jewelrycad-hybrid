"""Blind round of the judge on complex pieces, rubric v3 (analysis/JUDGE_COMPLEX.md; issues #78, #96, #87).

The 94 training comparisons of calibrate.py (29 matched, 29 same-family hard negatives, 29 cross negatives,
7 Tripo) plus bench-complex-v1: each of the 12 generated Tripo meshes against its own photo, 24 complex
same-family hard negatives (a bench mesh against the photo of the most similar OTHER complex design) and 8
designer STLs against a bench photo of the same family (mermaid STL vs the mermaid signet photo...).

Sheets use the v3 layout (engine/judge.py RUBRIC v3):
- laid-flat pieces (judge.part_layout: >= 3 islands): the photo-matched panel is replaced by a strip of 3 real
  parts in a row, and one top-down close-up per distinct part type (size AND top-view shape) is added at 384 px,
  up to MAX_CLOSEUPS (#96)
- a photo showing a pair or several copies is cropped to one copy when the candidate is one piece (#78)

Same blindness protocol as blind_round3.py: sheets are re-anonymised under a secrets-drawn seed, the sealed
mapping's SHA-256 is stored with the scores, the scores are committed before the mapping or key is opened.

Data (never holdout_targets.zip):
  <data> as calibrate.py (orig/, ext/, tripo/, hph/) plus bench/<id>.jpg|png (bench_complex_v1.zip) and
  bench_stl/<id>_repaired.stl (bench_repaired_stl.zip)

Stages (python blind_complex.py <stage> --data <dir> --out <dir>):
  render   per design: calibrate.prepare + part layout + seat layout (designs/<key>_parts.json); photo masks
  sheets   v3 sheets C001.. → <out>/sheets, key → <out>/key.json (not read while judging)
  shuffle  <out>/sheets → <blind dir> Y001..; sealed mapping → <mapping>   (args: --blind, --mapping)
  record   <scores.txt> → judgments_complex.json with the mapping hash      (args: --scores, --mapping, --name)
  join     unblind, rule verdicts with the seat signal, confusion matrix, margin (args: --mapping)
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
import os
import random
import secrets
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(ROOT, "engine"))
sys.path.insert(0, HERE)
import calibrate as C  # noqa: E402
import judge as J  # noqa: E402

BENCH = ["CB01", "CB02", "CB03", "CB05", "CB08", "CB09", "CB11", "CB13", "CB16", "CB17", "CB18", "CB21"]
BENCH_PIECE = {"CB01": "ring", "CB02": "ring", "CB03": "ring", "CB04": "ring", "CB05": "ring", "CB06": "ring",
               "CB07": "ring", "CB08": "ring", "CB09": "ring", "CB10": "pendant", "CB11": "ring", "CB13": "ring",
               "CB14": "ring", "CB15": "pendant", "CB16": "pendant", "CB17": "earring", "CB18": "earring",
               "CB21": "bracelet", "CB22": "bracelet", "CB23": "bracelet"}
# complex same-family hard negatives: (candidate mesh, photo of a different design), chosen as the nearest
# different design by motif, piece and construction (analysis/JUDGE_COMPLEX.md §1)
BENCH_NEGATIVES = [
    ("CB01", "CB05"), ("CB01", "panther"),      # panther bypass ring vs tiger ring / the crouching-panther ring
    ("CB02", "CB06"), ("CB02", "CB22"),         # Serpenti coil vs skull-and-snake ring / double snake cuff
    ("CB03", "CB04"), ("CB03", "CB01"),         # hedgehog vs double lion / panther ring
    ("CB05", "CB04"), ("CB05", "CB01"),         # tiger vs double lion / panther ring
    ("CB08", "mermaid"), ("CB08", "CB13"),      # mermaid signet vs the goddess mermaid ring / intaglio signet
    ("CB09", "CB07"), ("CB09", "sunflower"),    # lotus vs openwork leaf band / sunflower ring
    ("CB11", "CB07"), ("CB11", "pavedome"),     # lattice bombe vs openwork band / pave dome
    ("CB13", "CB14"), ("CB13", "dragon"),       # intaglio signet vs acanthus signet / dragon signet
    ("CB16", "CB15"), ("CB16", "CB21"),         # panther pendant vs Lalique head pendant / panther cuff
    ("CB17", "CB18"), ("CB17", "CB16"),         # panther tassel earrings vs Hawaii earrings / panther pendant
    ("CB18", "CB17"), ("CB18", "earring122"),   # Hawaii earrings vs panther earrings / Turkish earring
    ("CB21", "CB22"), ("CB21", "CB01"),         # panther cuff vs double snake cuff / panther ring
]
DESIGNER_VS_BENCH = [("mermaid", "CB08"), ("panther", "CB01"), ("dragon", "CB13"), ("sunflower", "CB09"),
                     ("pavedome", "CB11"), ("glbr0031", "CB23"), ("earring122", "CB18"), ("scrollband", "CB07")]
READINGS = os.path.join(ROOT, "analysis", "understanding", "readings_r2.json")  # blind reader 2: training + bench
LABELS = ["matched", "hard_negative", "cross_negative", "tripo", "bench_own", "hard_negative_complex"]
NEGATIVE = {"hard_negative", "cross_negative", "hard_negative_complex"}
MAX_CLOSEUPS = 9  # glbr0013 lays out 7 part types (5 stone shapes + the 2 clasp parts); was 6 before shape typing


def readings():
    with open(READINGS, encoding="utf-8") as f:
        return json.load(f)["readings"]


def bench_photo(a, cid):
    return next(p for p in glob.glob(os.path.join(a.data, "bench", cid + ".*")))


def photo_path(a, k):
    return bench_photo(a, k) if k.startswith("CB") else C.photo_path(a, k)


def stage_render(a):
    C.stage_render(a)  # training + Tripo: features, frames, banks, views, photo masks
    out = C.ensure(os.path.join(a.out, "designs"))
    for k in BENCH:
        if not os.path.exists(os.path.join(out, f"{k}_features.json")) or a.force:
            t = time.time()
            f = C.prepare(k, J.load_mesh(os.path.join(a.data, "bench_stl", f"{k}_repaired.stl")), "yellow", out)
            print(f"{k}: ring={f.is_ring} class={f.piece_class} {time.time() - t:.0f}s", flush=True)
    for k in [c for c in BENCH_PIECE]:
        m, _ = C.photo_mask(bench_photo(a, k))
        Image.fromarray(m.astype(np.uint8) * 255).save(os.path.join(out, f"{k}_photomask.png"))
    for k in list(C.PAIRS) + list(C.TRIPO) + BENCH:
        path = os.path.join(out, f"{k}_parts.json")
        if os.path.exists(path) and not a.force:
            continue
        if k in C.PAIRS:
            mesh = J.load_mesh([os.path.join(a.data, s) for s in C.PAIRS[k][2]], C.PAIRS[k][4])
        elif k in C.TRIPO:
            mesh = J.load_mesh(os.path.join(a.data, "tripo", f"{k}.glb"))
        else:
            mesh = J.load_mesh(os.path.join(a.data, "bench_stl", f"{k}_repaired.stl"))
        pts, _ = J.sample_surface(mesh, J.SEAT_POINTS, 2)
        seats = J.seat_layout(pts)
        z = np.load(os.path.join(out, f"{k}_pts.npz"))  # the sheet's own canonical points
        lay = J.part_layout(z["pts"].astype(float))
        np.save(os.path.join(out, f"{k}_islands.npy"), lay.labels.astype(np.int32))
        with open(path, "w") as f:
            json.dump({"layout": lay.to_json(), "seats": seats}, f)
        print(f"{k}: parts {lay.n_parts} laid_flat={lay.laid_flat} types {len(lay.types)} seats {seats}", flush=True)


def comparisons():
    comps = C.comparisons()
    for k in BENCH:
        comps.append({"stl": k, "photo": k, "label": "bench_own"})
    for s, p in BENCH_NEGATIVES + DESIGNER_VS_BENCH:
        comps.append({"stl": s, "photo": p, "label": "hard_negative_complex"})
    return comps


def single_copy(rgb: np.ndarray, mask: np.ndarray, copies: int) -> tuple[np.ndarray, np.ndarray, bool]:
    """Crop a photo that shows several copies (a pair of earrings) to the largest copy (#78 pair-aware sheets)."""
    from scipy import ndimage
    if copies < 2:
        return rgb, mask, False
    lab, k = ndimage.label(ndimage.binary_closing(mask, iterations=3))
    if k < 2:
        return rgb, mask, False
    sizes = ndimage.sum(mask, lab, range(1, k + 1))
    order = np.argsort(sizes)[::-1]
    if sizes[order[1]] < 0.3 * sizes[order[0]]:
        return rgb, mask, False
    ys, xs = np.nonzero(lab == order[0] + 1)
    pad = int(0.06 * max(np.ptp(ys), np.ptp(xs)))
    y0, y1 = max(0, ys.min() - pad), min(mask.shape[0], ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(mask.shape[1], xs.max() + pad + 1)
    keep = (lab == order[0] + 1)[y0:y1, x0:x1]
    crop = rgb[y0:y1, x0:x1].copy()
    crop[~ndimage.binary_dilation(keep, iterations=4)] = 1.0  # paint the other copy out
    return crop, mask[y0:y1, x0:x1] & keep, True


def _render(pts, nrm, view, size, metal):
    return Image.fromarray(J.render_points(pts, nrm, J.view_rotation(*view), size, metal=metal)[0])


def sheet(a, c, path, banks, rd):
    out = os.path.join(a.out, "designs")
    z = np.load(os.path.join(out, f"{c['stl']}_pts.npz"))
    pts, nrm = z["pts"].astype(float), z["nrm"].astype(float)
    with open(os.path.join(out, f"{c['stl']}_parts.json")) as f:
        parts = json.load(f)
    lay = parts["layout"]
    fam = C.PAIRS[c["stl"]][0] if c["stl"] in C.PAIRS else ""
    metal = C.METAL.get(fam, "yellow")
    rgb, alpha = J.load_rgb(photo_path(a, c["photo"]))
    mask = J.object_mask(rgb, alpha)
    view = (rd.get(c["photo"]) or {}).get("spec", {}).get("view") or {}
    copies = int(view.get("copies") or 1)
    cropped = False
    if lay["n_parts"] <= 1 and view.get("angle") != "multi":  # several copies, not several views of one piece
        rgb, mask, cropped = single_copy(rgb, mask, copies)
    c["photo_cropped"] = cropped
    c["laid_flat"] = lay["laid_flat"]
    if c["stl"] not in banks:
        banks[c["stl"]] = C.load_bank(a.out, c["stl"])
    c["silhouette"] = J.silhouette_match(banks[c["stl"]], mask)
    ref = Image.fromarray((rgb * 255).astype(np.uint8))
    ref.thumbnail((576, 576))
    views = [Image.open(os.path.join(out, f"{c['stl']}_v{i}.png")) for i in range(4)]
    if lay["laid_flat"]:
        layout = J.PartLayout(lay["n_parts"], True, lay["types"], np.load(os.path.join(out, f"{c['stl']}_islands.npy")))
        strip, closes = J.part_closeups(pts, nrm, layout, 384, metal)
        closes = closes[:MAX_CLOSEUPS]
        right = [(strip.resize((864, 288)), (576, 30))] + [(v.resize((288, 288)), (576 + i * 288, 318)) for i, v in enumerate(views[:3])]
        rows = (len(closes) + 2) // 3
        H = 30 + 576 + rows * 410
        title = "CANDIDATE: strip of 3 parts in a row, then 3/4, front, top; below: one close-up per part type"
    else:
        sil = c["silhouette"]
        matched = _render(pts, nrm, (sil["azim"], sil["elev"], sil["roll"]), 384, metal)
        cands = [matched] + views
        right = [(im.resize((288, 288)), (576 + (i % 3) * 288, 30 + (i // 3) * 288)) for i, im in enumerate(cands)]
        closes, H = [], 30 + 576
        title = "CANDIDATE: photo-matched view, then 3/4, front, top, side"
    canvas = Image.new("RGB", (576 + 3 * 288, H), "white")
    canvas.paste(ref, ((576 - ref.width) // 2, 30 + (576 - ref.height) // 2))
    for im, xy in right:
        canvas.paste(im, xy)
    d = ImageDraw.Draw(canvas)
    for i, (lab, im) in enumerate(closes):
        x, y = 48 + (i % 3) * 464, 30 + 576 + 22 + (i // 3) * 410
        canvas.paste(im, (x, y))
        d.text((x, y - 16), lab, fill="black")
    d.text((6, 8), f"{c['id']}   REFERENCE" + ("  (one copy of the pair shown)" if cropped else ""), fill="black")
    d.text((582, 8), title, fill="black")
    d.line([(576, 0), (576, 606)], fill="black", width=2)
    canvas.save(path, quality=88)


def stage_sheets(a):
    out = C.ensure(os.path.join(a.out, "sheets"))
    comps = comparisons()
    random.Random(20261021).shuffle(comps)
    banks, rd = {}, readings()
    for i, c in enumerate(comps):
        c["id"] = f"C{i + 1:03d}"
        sheet(a, c, os.path.join(out, f"{c['id']}.jpg"), banks, rd)
    with open(os.path.join(a.out, "key.json"), "w") as f:  # labels: not read while judging
        json.dump(comps, f, indent=1)
    print(len(comps), "sheets")


# ---- blind protocol -----------------------------------------------------------------------------------------


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def stage_shuffle(a):
    os.makedirs(a.blind, exist_ok=True)
    seed = secrets.randbelow(2**31)
    cs = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(a.out, "sheets", "C*.jpg")))
    random.Random(seed).shuffle(cs)
    m = {}
    for i, c in enumerate(cs):
        y = f"Y{i + 1:03d}"
        im = Image.open(os.path.join(a.out, "sheets", c + ".jpg")).convert("RGB")
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 120, 28], fill="white")  # paint over the C id, keep the rest of the caption
        d.text((6, 8), y, fill="black")
        im.save(os.path.join(a.blind, y + ".jpg"), quality=90)
        m[y] = c
    with open(a.mapping, "w") as f:  # sealed: not opened while judging
        json.dump({"seed": seed, "y_to_c": m}, f, indent=1)
    print(len(m), "sheets re-anonymised; sealed mapping sha256", sha256(a.mapping))


def parse_line(line):
    """'Y001 4 4 4 4 4 4 L4 S4 x=0 match | reason'  or  'Y001 parts A:4,4,4,4,4,4;B:... L4 S4 x=0 match | reason'
    (piece_type silhouette motif stone_layout proportions details, legibility, signature, extraneous flag, call)"""
    head, reason = line.rstrip("\n").split(" | ", 1)
    f = head.split()
    rec = {"verdict": f[-1], "reason": reason}
    if f[-2] not in ("x=0", "x=1"):  # a line without the flag: no extraneous geometry (parse_judgment's default)
        assert f[-2][0] == "S", line
        f.insert(len(f) - 1, "x=0")
        rec["flag_defaulted"] = True
    rec["extraneous_geometry"] = f[-2] == "x=1"
    assert f[-4][0] == "L" and f[-3][0] == "S", line
    rec["legibility"], rec["signature"] = int(f[-4][1:]), int(f[-3][1:])
    if f[1] == "parts":
        rec["parts"] = []
        for chunk in f[2].split(";"):
            name, vals = chunk.split(":")
            rec["parts"].append({"part": name, **{k: int(v) for k, v in zip(J.RUBRIC_CRITERIA, vals.split(","))}})
        rec.update({k: round(v, 3) for k, v in J.aggregate_parts(rec["parts"]).items()})
    else:
        rec.update({k: int(v) for k, v in zip(J.RUBRIC_CRITERIA, f[1:7])})
    J.parse_judgment(rec)  # validates
    return f[0], rec


def stage_record(a):
    with open(a.scores, encoding="utf-8") as fh:
        out = dict(parse_line(line) for line in fh if line.startswith("Y"))
    n = len(glob.glob(os.path.join(a.blind, "Y*.jpg"))) if a.blind else len(out)
    assert len(out) == n, (len(out), n)
    with open(os.path.join(HERE, a.name), "w") as f:
        json.dump({"note": "Blind round on complex pieces, rubric v3: scores recorded per anonymised sheet before "
                           "the Y->C mapping or any key was opened. Rubric: engine/judge.RUBRIC (RUBRIC_VERSION 3).",
                   "rubric_version": J.RUBRIC_VERSION, "sealed_mapping_sha256": sha256(a.mapping),
                   "judgments": out}, f, indent=1)
    print(len(out), "judgments recorded")


def verdict_row(c, j, parts, rd):
    """Engine verdict for one comparison: vision + the seat signal (measured seats vs the reading's stones)."""
    vj = J.parse_judgment(j)
    stones = ((rd.get(c["photo"]) or {}).get("spec") or {}).get("stones") or []
    seats = J.compare_seats(parts["seats"], stones) if (rd.get(c["photo"]) or {}).get("spec") else None
    dv = J.judge_design_match(vision=vj, seats=seats, laid_flat=parts["layout"]["laid_flat"])
    return vj, seats, dv


def stage_join(a):
    path = os.path.join(HERE, a.name)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    assert sha256(a.mapping) == data["sealed_mapping_sha256"], "the mapping changed after the scores were recorded"
    with open(a.mapping) as f:
        mp = json.load(f)
    with open(os.path.join(a.out, "key.json")) as f:
        key = {c["id"]: c for c in json.load(f)}
    rd = readings()
    rows = []
    for y, j in sorted(data["judgments"].items()):
        c = key[mp["y_to_c"][y]]
        with open(os.path.join(a.out, "designs", f"{c['stl']}_parts.json")) as f:
            parts = json.load(f)
        vj, seats, dv = verdict_row(c, j, parts, rd)
        rows.append({"y": y, "id": c["id"], "label": c["label"], "stl": c["stl"], "photo": c["photo"],
                     "laid_flat": c["laid_flat"], "photo_cropped": c["photo_cropped"],
                     "weighted": round(vj.weighted, 3), "rubric_verdict": J.rubric_verdict(vj),
                     "verdict": dv.verdict, "judge_verdict": vj.verdict, "gates": vj.gates,
                     "extraneous_geometry": vj.extraneous_geometry, "parts": len(vj.parts),
                     "seats": None if seats is None else {"verdict": seats.verdict, **seats.scores},
                     "rules": dv.signals.get("rules", []), "silhouette": c["silhouette"]["iou"],
                     "scores": {k: round(v, 3) for k, v in vj.scores.items()}, "reason": vj.reason})
    rows.sort(key=lambda r: r["id"])
    data["unblinded"] = {"seed": mp["seed"], "y_to_c": mp["y_to_c"], "rows": rows}
    with open(path, "w") as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)
    summary(rows)


def summary(rows):
    for lab in LABELS:
        rs = [r for r in rows if r["label"] == lab]
        c = collections.Counter(r["verdict"] for r in rs)
        cr = collections.Counter(r["rubric_verdict"] for r in rs)
        print(f"{lab:22s} n={len(rs):3d} engine M/P/D {c['match']}/{c['partial']}/{c['different']}"
              f"   vision rule alone {cr['match']}/{cr['partial']}/{cr['different']}")
    pos = [r["weighted"] for r in rows if r["label"] == "matched"]
    neg = [r["weighted"] for r in rows if r["label"] in NEGATIVE]
    print(f"matched lowest {min(pos):.2f}, negatives highest {max(neg):.2f}, margin {min(pos) - max(neg):+.2f}")
    fm = [r for r in rows if r["label"] in NEGATIVE and r["verdict"] == J.MATCH]
    print("false MATCH:", len(fm), [(r["id"], r["stl"], r["photo"], r["weighted"]) for r in fm])
    miss = [r for r in rows if r["label"] == "matched" and r["verdict"] != J.MATCH]
    print("matched not MATCH:", [(r["id"], r["stl"], r["verdict"], r["weighted"], r["rules"]) for r in miss])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["render", "sheets", "shuffle", "record", "join"])
    ap.add_argument("--data", default=os.environ.get("JUDGE_DATA", "data"))
    ap.add_argument("--out", default=os.environ.get("JUDGE_OUT", "judge_out"))
    ap.add_argument("--blind", default="")
    ap.add_argument("--mapping", default="")
    ap.add_argument("--scores", default="")
    ap.add_argument("--name", default="judgments_complex.json")  # round B: judgments_complex_B.json
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    {"render": stage_render, "sheets": stage_sheets, "shuffle": stage_shuffle, "record": stage_record,
     "join": stage_join}[a.stage](a)


if __name__ == "__main__":
    main()
