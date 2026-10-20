"""Calibration of engine/judge.py on the 29 decoded training pairs (analysis/JUDGE_CALIBRATION.md).

Data (never the holdout targets):
  release training-data-v1: training_originals.zip → <data>/orig, with the nested zips/rars of the pairs
    extracted under <data>/ext (see PAIRS below for the exact paths)
  release phase0-tripo: H*.glb → <data>/tripo
  release blind-holdout-v1: holdout_photos.zip ONLY → <data>/hph

Stages (python calibrate.py <stage> --data <dir> --out <dir>):
  render    per design: geometry features, canonical frame, silhouette bank, standard views, photo masks
  sheets    blinded comparison sheets (C01..): reference photo | candidate renders; key in key.json
  geometry  mesh-vs-mesh calibration of compare_features (self vs degraded self, Stark size series, all pairs)
  rescore   re-apply the current geometry weights to the stored per-feature scores
  quality   render-quality calibration on the designers' studio renders + degraded negatives
  report    confusion matrices from the recorded vision judgments (judgments.json) and silhouettes
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import judge as J  # noqa: E402

O = "orig/"
# pair: (family, piece, STL paths under <data>, reference photo under <data>, scale to mm)
PAIRS = {
    "rg154": ("rosegold", "ring", [O + "1 (154).stl"], O + "1-154-@R-viwe4.png", 1),
    "rg158": ("rosegold", "ring", [O + "1 (158).stl"], O + "1-158-@R-viwe4.png", 1),
    "rg168": ("rosegold", "ring", [O + "1 (168).stl"], O + "1-168-@R-viwe4.png", 1),
    "rg173": ("rosegold", "ring", [O + "1 (173).stl"], O + "1-173-@R-viwe4.png", 1),
    "rg180": ("rosegold", "ring", [O + "1 (180).stl"], O + "1-180-@R-viwe4.png", 1),
    "rg188": ("rosegold", "ring", [O + "1 (188).stl"], O + "1-188-@R-viwe2.png", 1),
    "rg190": ("rosegold", "ring", [O + "1 (190).stl"], O + "1-190-@R-viwe2.png", 1),
    "rg193": ("rosegold", "ring", [O + "1 (193).stl"], O + "1-193-@R-viwe2.png", 1),
    "rg230": ("rosegold", "ring", [O + "1 (230).stl"], O + "1-230-@R-viwe2.png", 1),
    "ring008": ("classic", "ring", [O + "Ring008A1.stl"], O + "Ring008A.png", 1),
    "ring021": ("classic", "ring", [O + "Ring021.stl"], O + "Ring021.png", 1),
    "rg112": ("classic", "ring", [O + "Rg112Nf.stl"], O + "Rg112A.png", 1),
    "fivestone": ("classic", "ring", ["ext/14k-gold-five-stone-bar-ring-ready-for-printable-3d20260905-1-2h8fcr/"
                                      "PhamHan/14k-gold-five-stone-bar-ring-ready-for-printable-3d-model-free-3d-print-mo/"
                                      "Five-Stone Bar Ring - Ready for printable - 3D Model.stl"],
                  O + "Five-Stone-Bar-Ring-Ready-for-printable-3D-Model-28.png", 1),
    "adcad323": ("classic", "ring", ["ext/emerald-cut-diamond-eternity-band-ring20260910-1-e3ttin/CADia/"
                                     "emerald-cut-diamond-eternity-band-ring/ADCAD-323.stl"],
                 O + "Inked{E9B2991B-96D4-455E-BCDF-33B86738EA88}.png_LI.jpg", 1),
    "stark": ("classic", "ring", ["ext/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_195.stl"],
              O + "Stark_Ring.jpg", 10),
    "r46": ("classic", "ring", ["ext/R46/01.stl", "ext/R46/02.stl"], O + "08.png", 1),
    "dragon": ("figurative", "ring", [O + "dragon.stl"], O + "1 (1).jpg", 1),
    "mermaid": ("figurative", "ring", ["ext/mermaid/STL....stl"], O + "03c2b934-d270-4dbc-a571-7c00d794006f.png", 1),
    "panther": ("figurative", "ring", [O + "03.stl"], O + "1.jpg", 1),
    "pavedome": ("figurative", "ring", [O + "a1.stl"], O + "لقطة-الشاشة-2023-11-17-191205.jpg", 1),
    "scrollband": ("figurative", "ring", [O + "drnGNf.stl"], O + "Dn2A.png", 1),
    "sunflower": ("figurative", "ring", [O + "1.stl"], O + "f1.jpg", 1),
    "crossrod": ("nonring", "pendant", ["ext/3alola-earning1/3alola-earning1.stl"], O + "present.png", 1),
    "earring122": ("nonring", "earring", ["ext/turkish-earring-exclusive-for-the-first-time20240408-147488-8gx3al/"
                                          "alareefi3d/turkish-earring-exclusive-for-the-first-time/122.stl"],
                   O + "122-3.jpg", 1),
    "glbr0013": ("nonring", "bracelet", [O + "GLBR-0013.stl"], O + "GLBR-0013-01@R-viwe4.png", 1),
    "glbr0020": ("nonring", "bracelet", [O + "GLBR-0020.stl"], O + "GLBR-0020-01@R-viwe4.png", 1),
    "glbr0031": ("nonring", "bracelet", [O + "GLBR-0031.stl"], O + "GLBR-0031-01@R-viwe4.png", 1),
    "gpd0006": ("nonring", "pendant", [O + "GPD-0006.stl"], O + "GPD-0006@R-viwe1.png", 1),
    "neck10010": ("nonring", "pendant", [O + "12#10010P.stl"], O + "12-10010P-01@R-viwe1.png", 1),
}
# Phase 0 Tripo outputs vs their holdout PHOTOS (targets stay sealed)
TRIPO = {
    "H1": ("hph/Ring083.png", "ring"), "H2": ("hph/1-165-@R-viwe4.png", "ring"),
    "H3": ("hph/1-240-@R-viwe2.png", "ring"), "H4": ("hph/GLBR-0023-01@R-viwe4.png", "bracelet"),
    "H5": ("hph/12-10013P-01@R-viwe1.png", "necklace"),
    "H6": ("hph/Inked{1501644D-B268-44D0-9566-F180D0EFC501}.png_LI.jpg", "ring"),
    "H7": ("hph/001-3.jpg", "earring"),
}
# the designers' studio renders = "catalogue quality" (training photos + holdout photos of the same studio)
CATALOGUE = [v[3] for k, v in PAIRS.items() if "@R-viwe" in v[3]] + [
    "hph/1-165-@R-viwe4.png", "hph/1-240-@R-viwe2.png", "hph/GLBR-0023-01@R-viwe4.png",
    "hph/12-10013P-01@R-viwe1.png"]
STD_VIEWS = [(35, 25, 0), (0, 0, 0), (0, 80, 0), (90, 0, 0)]  # 3/4, front (finger axis / flat top), top, side
METAL = {"rosegold": "rose"}


def ensure(d):
    os.makedirs(d, exist_ok=True)
    return d


def photo_mask(path):
    rgb, a = J.load_rgb(path)
    im = Image.fromarray((rgb * 255).astype(np.uint8))
    s = 1024 / max(im.size)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    a2 = None if a is None else np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize(im.size)) / 255
    return J.object_mask(np.asarray(im) / 255.0, a2), im


def prepare(key, mesh, metal, out):
    """Features, canonical frame, silhouette bank, standard views → out/<key>.*"""
    feats = J.geometry_features(mesh)
    pts, nrm = J.sample_surface(mesh, int(J.PREVIEW_POINTS_PER_PX * 384 * 384), 0)
    bore = J.find_bore(pts) if feats.is_ring else None
    F = J.canonical_frame(pts, bore)
    c = bore["center"] if bore is not None else pts.mean(0)
    pts, nrm = (pts - c) @ F.T, nrm @ F.T
    np.savez_compressed(os.path.join(out, f"{key}_pts.npz"), pts=pts.astype(np.float32), nrm=nrm.astype(np.float16))
    bank = J.silhouette_bank(pts[:: max(1, len(pts) // 60000)])
    np.savez_compressed(os.path.join(out, f"{key}_bank.npz"), descs=bank[0], params=np.array(bank[1]))
    for i, v in enumerate(STD_VIEWS):
        img, _ = J.render_points(pts, nrm, J.view_rotation(*v), 384, metal=metal)
        Image.fromarray(img).save(os.path.join(out, f"{key}_v{i}.png"))
    with open(os.path.join(out, f"{key}_features.json"), "w") as f:
        json.dump(feats.to_json(), f)
    return feats


def stage_render(a):
    out = ensure(os.path.join(a.out, "designs"))
    for k, (fam, piece, stls, photo, sc) in PAIRS.items():
        if os.path.exists(os.path.join(out, f"{k}_features.json")) and not a.force:
            continue
        t = time.time()
        mesh = J.load_mesh([os.path.join(a.data, s) for s in stls], sc)
        f = prepare(k, mesh, METAL.get(fam, "yellow"), out)
        print(f"{k}: {len(mesh.faces)} tris, ring={f.is_ring} scale={f.scale_mm:.2f} {time.time() - t:.0f}s", flush=True)
    for k in TRIPO:
        if os.path.exists(os.path.join(out, f"{k}_features.json")) and not a.force:
            continue
        t = time.time()
        mesh = J.load_mesh(os.path.join(a.data, "tripo", f"{k}.glb"))
        f = prepare(k, mesh, "yellow", out)
        print(f"{k}: {len(mesh.faces)} tris, ring={f.is_ring} {time.time() - t:.0f}s", flush=True)
    masks = {}
    for k, v in list(PAIRS.items()) + [(k, (None, None, None, p)) for k, (p, _) in TRIPO.items()]:
        m, _ = photo_mask(os.path.join(a.data, v[3]))
        masks[k] = m
        Image.fromarray(m.astype(np.uint8) * 255).save(os.path.join(out, f"{k}_photomask.png"))


def load_bank(out, k):
    z = np.load(os.path.join(out, "designs", f"{k}_bank.npz"))
    return z["descs"], [tuple(int(x) for x in p) for p in z["params"]]


def comparisons():
    """29 matched + 29 hard negatives (next design of the same family) + 29 cross negatives."""
    keys = list(PAIRS)
    fams = {}
    for k in keys:
        fams.setdefault(PAIRS[k][0], []).append(k)
    comps = []
    for i, k in enumerate(keys):
        fam = fams[PAIRS[k][0]]
        comps.append({"stl": k, "photo": k, "label": "matched"})
        comps.append({"stl": k, "photo": fam[(fam.index(k) + 1) % len(fam)], "label": "hard_negative"})
        j = (i * 7 + 3) % len(keys)
        while PAIRS[keys[j]][0] == PAIRS[k][0]:
            j = (j + 1) % len(keys)
        comps.append({"stl": k, "photo": keys[j], "label": "cross_negative"})
    for k in TRIPO:
        comps.append({"stl": k, "photo": k, "label": "tripo"})
    return comps


def photo_path(a, k):
    return os.path.join(a.data, PAIRS[k][3] if k in PAIRS else TRIPO[k][0])


def sheet(a, c, path, sil):
    out = os.path.join(a.out, "designs")
    z = np.load(os.path.join(out, f"{c['stl']}_pts.npz"))
    pts, nrm = z["pts"].astype(float), z["nrm"].astype(float)
    fam = PAIRS[c["stl"]][0] if c["stl"] in PAIRS else ""
    img, _ = J.render_points(pts, nrm, J.view_rotation(sil["azim"], sil["elev"], sil["roll"]), 384,
                             metal=METAL.get(fam, "yellow"))
    cands = [Image.fromarray(img)] + [Image.open(os.path.join(out, f"{c['stl']}_v{i}.png")) for i in range(4)]
    rgb, _ = J.load_rgb(photo_path(a, c["photo"]))
    ref = Image.fromarray((rgb * 255).astype(np.uint8))
    ref.thumbnail((576, 576))
    W = 576 + 3 * 288
    canvas = Image.new("RGB", (W, 576 + 30), "white")
    canvas.paste(ref, ((576 - ref.width) // 2, 30 + (576 - ref.height) // 2))
    for i, im in enumerate(cands):
        im = im.resize((288, 288))
        x, y = 576 + (i % 3) * 288, 30 + (i // 3) * 288
        canvas.paste(im, (x, y))
    d = ImageDraw.Draw(canvas)
    d.text((6, 8), f"{c['id']}   REFERENCE", fill="black")
    d.text((582, 8), "CANDIDATE: photo-matched view, then 3/4, front, top, side", fill="black")
    d.line([(576, 0), (576, 606)], fill="black", width=2)
    canvas.save(path, quality=88)


def stage_sheets(a):
    out = ensure(os.path.join(a.out, "sheets"))
    comps = comparisons()
    random.Random(20261020).shuffle(comps)
    banks = {}
    for i, c in enumerate(comps):
        c["id"] = f"C{i + 1:02d}"
        if c["stl"] not in banks:
            banks[c["stl"]] = load_bank(a.out, c["stl"])
        m = np.asarray(Image.open(os.path.join(a.out, "designs", f"{c['photo']}_photomask.png"))) > 127
        c["silhouette"] = J.silhouette_match(banks[c["stl"]], m)
        sheet(a, c, os.path.join(out, f"{c['id']}.jpg"), c["silhouette"])
    with open(os.path.join(a.out, "key.json"), "w") as f:  # labels: not read while judging
        json.dump(comps, f, indent=1)
    print(len(comps), "sheets")


# ---------------------------------------------------------------------------------------------------------


def degrade(mesh, rng, strength=1.0):
    """Imitate an AI/remeshed copy of the same design: decimate, smooth (melt fine detail), add noise,
    re-pose and re-scale. Strength 1 ≈ the Phase 0 Tripo error on rings (chamfer ≈ 0.5 mm)."""
    import fast_simplification
    import trimesh
    m = mesh.copy()
    m.merge_vertices()
    if len(m.faces) > 40000:
        v, f = fast_simplification.simplify(m.vertices, m.faces, target_reduction=1 - 40000 / len(m.faces))
        m = trimesh.Trimesh(v, f, process=False)
    trimesh.smoothing.filter_taubin(m, iterations=int(4 * strength))  # melts detail without shrinking wires
    scale = np.ptp(m.vertices, 0).max()
    m.vertices += rng.normal(0, 0.004 * scale * strength, m.vertices.shape)
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    if np.linalg.det(q) < 0:
        q[:, 0] *= -1
    m.vertices = m.vertices @ q.T * rng.uniform(0.9, 1.1)
    return m


def stage_geometry(a):
    out = ensure(os.path.join(a.out, "geometry"))
    rng = np.random.default_rng(7)
    feats, meshes = {}, {}
    for k, (fam, piece, stls, photo, sc) in PAIRS.items():
        meshes[k] = J.load_mesh([os.path.join(a.data, s) for s in stls], sc)
        feats[k] = J.geometry_features(meshes[k])
        with open(os.path.join(a.out, "designs", f"{k}_features.json"), "w") as f:
            json.dump(feats[k].to_json(), f)
    rows = []
    # positives: each design vs 2 degraded copies of itself
    for k, (fam, piece, stls, photo, sc) in PAIRS.items():
        mesh = meshes[k]
        for rep, st in enumerate((1.0, 2.0)):
            g = J.geometry_features(degrade(mesh, rng, st), seed=rep + 1)
            r = J.compare_features(g, feats[k])
            rows.append({"a": f"{k}~deg{st}", "b": k, "label": "same", "family": fam, **r.__dict__})
        print(k, [x["score"] for x in rows[-2:]], flush=True)
    # positives: the Stark size series (the only multi-size evidence)
    sdir = "ext/dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/"
    for size in (175, 185, 205, 215):
        g = J.geometry_features(J.load_mesh(os.path.join(a.data, sdir, f"Ring_StarkHouse_{size}.stl"), 10))
        r = J.compare_features(g, feats["stark"])
        rows.append({"a": f"stark{size}", "b": "stark", "label": "same", "family": "classic", **r.__dict__})
    # negatives: every pair of distinct designs
    keys = list(PAIRS)
    for i, x in enumerate(keys):
        for y in keys[i + 1:]:
            r = J.compare_features(feats[x], feats[y])
            hard = PAIRS[x][0] == PAIRS[y][0]
            rows.append({"a": x, "b": y, "label": "different", "family": PAIRS[x][0] if hard else "cross",
                         "hard": hard, **r.__dict__})
    with open(os.path.join(out, "geometry_pairs.json"), "w") as f:
        json.dump(rows, f, indent=0)
    summarize_geometry(rows)


def stage_rescore(a):
    """Re-apply the current GEOM_WEIGHTS/thresholds to the stored per-feature scores (no mesh work)."""
    path = os.path.join(a.out, "geometry", "geometry_pairs.json")
    with open(path) as f:
        rows = json.load(f)
    for r in rows:
        if "silhouette" in r["scores"]:
            r["score"] = round(sum(J.GEOM_WEIGHTS[k] * r["scores"][k] for k in J.GEOM_WEIGHTS), 4)
            r["verdict"] = J.MATCH if r["score"] >= J.GEOM_MATCH else J.PARTIAL if r["score"] >= J.GEOM_PARTIAL else J.DIFFERENT
    with open(path, "w") as f:
        json.dump(rows, f, indent=0)
    summarize_geometry(rows)


def summarize_geometry(rows):
    pos = [r for r in rows if r["label"] == "same"]
    neg = [r for r in rows if r["label"] == "different"]
    for nm, rs in (("same", pos), ("different", neg), ("different, same family", [r for r in neg if r.get("hard")])):
        v = [r["verdict"] for r in rs]
        print(f"{nm:24s} n={len(rs):3d} match={v.count('match')} partial={v.count('partial')} different={v.count('different')}"
              f"  score min/med/max {min(r['score'] for r in rs):.3f}/{np.median([r['score'] for r in rs]):.3f}/"
              f"{max(r['score'] for r in rs):.3f}")


# ---------------------------------------------------------------------------------------------------------


def negatives_from(im: Image.Image, rng):
    """Degraded copies of a catalogue render, each one a known failure."""
    w, h = im.size
    out = {}
    out["blur"] = im.filter(ImageFilter.GaussianBlur(max(w, h) / 160))
    arr = np.asarray(im, float) / 255
    out["underexposed"] = Image.fromarray((np.clip(arr * 0.35, 0, 1) * 255).astype(np.uint8))
    out["overexposed"] = Image.fromarray((np.clip(arr * 2.2 + 0.15, 0, 1) * 255).astype(np.uint8))
    noise = np.clip(arr + rng.normal(0, 0.12, arr.shape), 0, 1)
    out["noisy"] = Image.fromarray((noise * 255).astype(np.uint8))
    bg = (rng.random((h // 24 + 1, w // 24 + 1, 3)) * 255).astype(np.uint8)
    clutter = np.asarray(Image.fromarray(bg).resize((w, h), Image.NEAREST), float) / 255
    m = J.object_mask(arr)
    m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(9))) > 0
    out["cluttered_bg"] = Image.fromarray((np.where(m[..., None], arr, 0.5 * arr + 0.5 * clutter) * 255).astype(np.uint8))
    ys, xs = np.nonzero(m)
    cx = (xs.min() + xs.max()) // 2
    out["cut_off"] = im.crop((cx, 0, cx + w // 2, h)).resize((w, h))
    small = im.resize((w // 6, h // 6))
    tiny = Image.new("RGB", (w, h), im.getpixel((2, 2)))
    tiny.paste(small, (int(w * 0.05), int(h * 0.05)))
    out["tiny_off_centre"] = tiny
    return out


ONE_SIDED = {"clip_high", "clip_low", "bg_noise", "bg_clutter", "edge_touch", "center_offset"}


def stage_quality(a):
    out = ensure(os.path.join(a.out, "quality"))
    rng = np.random.default_rng(3)
    rows = []
    for p in CATALOGUE:
        m = J.render_quality_metrics(os.path.join(a.data, p))
        rows.append({"image": p, "set": "catalogue", **m})
    for k, v in PAIRS.items():
        if v[3] not in CATALOGUE:
            rows.append({"image": v[3], "set": "other_training_photo", **J.render_quality_metrics(os.path.join(a.data, v[3]))})
    for k in list(PAIRS) + list(TRIPO):
        p = os.path.join(a.out, "designs", f"{k}_v0.png")
        rows.append({"image": f"{k}_v0.png", "set": "judge_preview_render", **J.render_quality_metrics(p)})
    for p in CATALOGUE[::3]:
        rgb, _ = J.load_rgb(os.path.join(a.data, p))
        im = Image.fromarray((rgb * 255).astype(np.uint8))
        im.thumbnail((1024, 1024))
        for kind, bad in negatives_from(im, rng).items():
            bad.save(os.path.join(out, f"neg_{kind}_{os.path.basename(p)}.jpg"), quality=90)
            rows.append({"image": f"{kind}:{p}", "set": f"negative:{kind}", **J.render_quality_metrics(bad)})
    with open(os.path.join(out, "quality_metrics.json"), "w") as f:
        json.dump(rows, f, indent=0)
    cat = [r for r in rows if r["set"] == "catalogue"]
    print("catalogue ranges:")
    for k in J.RENDER_RANGES:
        v = [r[k] for r in cat]
        print(f"  {k:14s} min {min(v):.4f} max {max(v):.4f}  current {J.RENDER_RANGES[k]}")

    print("proposed ranges (designer min/max widened by half their spread, one-sided metrics x2):")
    for k in J.RENDER_RANGES:
        v = [r[k] for r in cat]
        lo, hi = min(v), max(v)
        sp = hi - lo
        prop = (0.0, round(2 * hi + 0.001, 4)) if k in ONE_SIDED else (round(max(0, lo - sp / 2), 4), round(min(1, hi + sp / 2), 4))
        print(f"    {k!r}: {prop},")
    for r in rows:
        if r.get("empty"):
            r["verdict"], r["fails"] = "reject", ["no object found"]
            continue
        fails = [k for k, (lo, hi) in J.RENDER_RANGES.items() if not lo <= r[k] <= hi]
        r["verdict"] = "catalogue" if not fails else "reject"
        r["fails"] = fails
    with open(os.path.join(out, "quality_metrics.json"), "w") as f:
        json.dump(rows, f, indent=0)
    for s in sorted({r["set"] for r in rows}):
        rs = [r for r in rows if r["set"] == s]
        print(f"{s:28s} n={len(rs):2d} pass={sum(r['verdict'] == 'catalogue' for r in rs)}")


# ---------------------------------------------------------------------------------------------------------


def stage_report(a):
    with open(os.path.join(a.out, "key.json")) as f:
        comps = json.load(f)
    rec = J.RecordedVisionProvider(os.path.join(HERE, "judgments.json"))
    rows = []
    for c in comps:
        j = rec.judge([], None, key=c["id"])
        rows.append({**c, "scores": j.scores, "judge_verdict": j.verdict, "weighted": round(j.weighted, 3),
                     "verdict": J.rubric_verdict(j), "reason": j.reason})
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(rows, f, indent=1, ensure_ascii=False)
    lab = [r for r in rows if r["label"] != "tripo"]
    for nm, rs in (("matched", [r for r in lab if r["label"] == "matched"]),
                   ("hard_negative", [r for r in lab if r["label"] == "hard_negative"]),
                   ("cross_negative", [r for r in lab if r["label"] == "cross_negative"])):
        v = [r["verdict"] for r in rs]
        print(f"{nm:15s} match={v.count('match'):2d} partial={v.count('partial'):2d} different={v.count('different'):2d}")
    ok = sum((r["verdict"] == "match") == (r["label"] == "matched") for r in lab)
    print(f"accuracy (match vs not-match): {ok}/{len(lab)}")
    for r in rows:
        if r["label"] == "tripo":
            print(r["stl"], r["verdict"], r["weighted"], r["scores"], r["silhouette"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["render", "sheets", "geometry", "rescore", "quality", "report"])
    ap.add_argument("--data", default=os.environ.get("JUDGE_DATA", "data"))
    ap.add_argument("--out", default=os.environ.get("JUDGE_OUT", "judge_out"))
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    {"render": stage_render, "sheets": stage_sheets, "geometry": stage_geometry, "rescore": stage_rescore, "quality": stage_quality,
     "report": stage_report}[a.stage](a)


if __name__ == "__main__":
    main()
