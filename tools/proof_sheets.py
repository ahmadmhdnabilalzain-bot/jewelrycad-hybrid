"""The founder's proof set (track H, #295): one sheet per sample (H1, H2, H3, H6, W1, W2, W3).

Each sheet shows:
- the customer's photo;
- both render options (with stones, metal only) from hero, front and top at the preview preset;
- one final-preset hero (4000 px);
- three 100 % crops of that hero;
- the judge verdict line and the quality-gate verdict.

0 Tripo credits. The ring is the job's own delivered build (engine/job.py, the full-CAD path with the recorded
reading, the cached sketch and the session's recorded photo-vs-CAD answers: tools/cad_samples.py's job). The proof
renders it itself, because the job skips its renders when castability or the quality gate fails, and the sheet
must show that ring and say why. The render settings are the job's own for a CAD ring: conventional frame, its
own placements only, no seat guessing.

usage: uv run python tools/proof_sheets.py --inputs data/inputs --out data/proof [--keys H6,W3] [--reuse] [--no-final]

--reuse keeps a sample's job and preview renders when they already exist; the final hero alone takes ~17 min a
sample. Writes <out>/<key>_proof.jpg (full size) and <out>/summary.json. --publish DIR also writes a 2400 px copy.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "engine"), str(ROOT / "tools")]

KEYS = ("H1", "H2", "H3", "H6", "W1", "W2", "W3")
VIEWS = ("hero", "front", "top")
CELL = 600   # px per sheet cell; the crops are cut at this size from the 4000 px hero, so they show 1:1 (100 %)
PAD = 34     # label strip


def run_job(inputs: Path, key: str, jd: Path):
    """The job's full-CAD build of the sample, as tools/cad_samples.py runs it (renders off: the proof renders)."""
    import cad_samples as CS
    import job
    import understand as U
    photo = CS.photo_of(inputs, key)
    intent = ROOT / "analysis" / "design_intent" / f"{key}.intent.json"
    glb = inputs / f"{key}.glb"
    try:
        job.run_job(photo, {"id_mm": json.loads(intent.read_text())["id_mm"]}, 18, "recommended", "cz", jd,
                    spec_key=key, understand_provider=U.RecordedProvider(CS.reading_of(inputs, key)),
                    design=key, cad=True, intent=None if glb.exists() else intent,
                    glb=[glb] if glb.exists() else None, judge="session")
    except Exception as e:  # recorded in the job's report; the sheet says so
        print(f"[proof] {key}: job {type(e).__name__}: {e}", file=sys.stderr)
    return photo


def pending(jd: Path) -> dict | None:
    """The compare round the job stopped at for want of the session's answer, if any."""
    rep = json.loads((jd / "job_report.json").read_text()) if (jd / "job_report.json").exists() else {}
    for s in rep.get("steps", []):
        r = s.get("report") if isinstance(s.get("report"), dict) else {}  # a skipped step's report is its reason
        if s["step"].startswith("compare_") and "PENDING" in str(r.get("stub", "")):
            return {"step": s["step"], "sheet": str(jd / r["sheet"]), "sheet_sha": r["sheet_sha"]}
    return None


def delivered(jd: Path):
    """The job's delivered STL and stone placements (manifest), as export.Stone."""
    import trimesh
    from export import Stone
    man = next(jd.glob("*_manifest.json"))
    m = json.loads(man.read_text())
    stl = next(p for p in jd.glob("*.stl"))
    mesh = trimesh.load(stl, force="mesh")
    keys = ("shape", "size_mm", "position", "direction", "setting", "x_axis", "material")
    gems = [Stone(**{k: s[k] for k in keys if s.get(k) is not None}) for s in m.get("stone_placements") or []]
    return mesh, gems, m["meta"]["metal"]


def render(mesh, gems, metal: str, out: Path, preset: str, views, options):
    """The named views in each option folder, as render_job lays them out, but without its alternate-angle re-shoot
    (a proof shows the fixed views; the re-shoot of a non-catalogue set doubled the time)."""
    import render as R
    import seat_stones as SS
    stones, _ = SS.fill(mesh, list(gems), material=R.gem_key(gems[0].material if gems else "diamond"), seats=[],
                        invent=False)
    for opt in options:
        job = R.RenderJob(mesh, stones, R.metal_key(metal), preset=preset, views=list(views), name=f"{out.name}/{opt}",
                          show_stones=opt == "with_stones", conventional=True)
        R.render(job, out / opt, vision=R.vision_provider(None))


def view_png(d: Path, view: str) -> Path | None:
    """The render of one named view in a render_job option folder (render_report.json lists view → png)."""
    rep = d / "render_report.json"
    if rep.exists():
        for v in json.loads(rep.read_text()).get("views", []):
            if v.get("view") == view and (d / v["png"]).exists():
                return d / v["png"]
    hits = sorted(d.glob(f"*{view}*.png"))
    return hits[0] if hits else None


def crops(hero: Path, n: int = 3) -> list:
    """n crops of CELL px at the render's own pixels (100 %): the n busiest windows on the piece (most edge
    detail, at least a quarter metal or stone), never overlapping."""
    import numpy as np
    from PIL import Image
    im = Image.open(hero).convert("RGB")
    a = np.asarray(im).astype(float)
    bg = np.median(np.concatenate([a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3)]), 0)
    fg = np.abs(a - bg).sum(2) > 45
    g = np.asarray(im.convert("L"), float)
    edge = np.abs(np.diff(g, axis=0))[:, :-1] + np.abs(np.diff(g, axis=1))[:-1, :]
    step = CELL // 2
    cand = []
    for t in range(0, im.height - CELL + 1, step):
        for l in range(0, im.width - CELL + 1, step):
            f = fg[t:t + CELL, l:l + CELL].mean()
            if f >= 0.25:
                cand.append((edge[t:t + CELL - 1, l:l + CELL - 1].mean() * f, l, t))
    out, taken = [], []
    for _, l, t in sorted(cand, reverse=True):
        if all(abs(l - l2) >= CELL or abs(t - t2) >= CELL for l2, t2 in taken):
            taken.append((l, t))
            out.append(im.crop((l, t, l + CELL, t + CELL)))
        if len(out) == n:
            break
    return out


def verdicts(key: str, jd: Path) -> list[str]:
    import track_h_bar as T
    lines = []
    j = T.h5(key)
    if j.get("verdict"):
        lines.append(f"judge (rubric v3, session): {j['verdict']}, weighted {j['weighted']}, min axis {j['min_axis']}")
        lines.append("  " + ", ".join(f"{k} {v}" for k, v in j["axes"].items()))
        if j.get("reason"):
            lines.append("  " + j["reason"][:240])
    else:
        lines.append("judge: not judged")
    rep = json.loads((jd / "job_report.json").read_text()) if (jd / "job_report.json").exists() else {}
    steps = {s["step"]: s for s in rep.get("steps", [])}
    q = steps.get("quality") or {}
    qr = q.get("report") or {}
    lines.append(f"quality gate: {q.get('verdict', 'not run')}" +
                 (f" ({qr.get('gate')}; failing {', '.join(qr.get('failing') or [])})" if qr.get("failing") else ""))
    for r in (qr.get("rejects") or [])[:3]:
        lines.append(f"  {r.get('check')}: {r.get('what')} {r.get('value')} vs bar {r.get('bar')}{r.get('unit') or ''}")
    c = steps.get("castability") or {}
    lines.append(f"castability: {c.get('verdict', 'not run')}; job status: {rep.get('status')}")
    return lines


def sheet(key: str, photo: Path, pre: Path, final: Path | None, lines: list, out: Path):
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 18)
        big = ImageFont.truetype("DejaVuSans-Bold.ttf", 26)
    except OSError:
        font = big = ImageFont.load_default()
    W, H = CELL * 4, 60 + (CELL + PAD) * 3
    S = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(S)
    d.text((12, 14), f"{key}: photo, CAD (preview: with stones / metal only), final hero, 100 % crops", fill="black",
           font=big)

    def put(im, col, row, label, fit=True):
        x, y = col * CELL, 60 + row * (CELL + PAD)
        d.text((x + 8, y + 6), label, fill="black", font=font)
        if im is None:
            d.text((x + 8, y + PAD + 10), "(missing)", fill="red", font=font)
            return
        im = im.convert("RGB")
        if fit:
            im = im.copy()
            im.thumbnail((CELL, CELL))
        S.paste(im, (x + (CELL - im.width) // 2, y + PAD + (CELL - im.height) // 2))

    def load(p):
        return Image.open(p) if p and Path(p).exists() else None

    put(load(photo), 0, 0, "photo")
    for c, v in enumerate(VIEWS):
        put(load(view_png(pre / "with_stones", v)), c + 1, 0, f"with stones, {v} (preview)")
        put(load(view_png(pre / "metal_only", v)), c + 1, 1, f"metal only, {v} (preview)")
    hero = view_png(final / "with_stones", "hero") if final else None
    put(load(hero), 0, 1, "final hero (4000 px)")
    for c, im in enumerate(crops(hero) if hero else []):
        put(im, c, 2, f"final hero, 100 % crop {c + 1}", fit=False)
    x, y = 3 * CELL + 8, 60 + 2 * (CELL + PAD) + PAD
    import textwrap
    for ln in lines:
        indent = len(ln) - len(ln.lstrip())
        for k, part in enumerate(textwrap.wrap(ln.strip(), 52 - indent) or [""]):
            d.text((x + 10 * indent + (16 if k else 0), y), part, fill="black", font=font)
            y += 24
    S.save(out, quality=90)
    return S


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=str(ROOT / "data" / "inputs"))
    ap.add_argument("--out", default=str(ROOT / "data" / "proof"))
    ap.add_argument("--keys", default=",".join(KEYS))
    ap.add_argument("--reuse", action="store_true")
    ap.add_argument("--no-final", action="store_true")
    ap.add_argument("--force", action="store_true", help="render even when a compare round awaits an answer")
    ap.add_argument("--publish", help="also write a 2400 px copy of each sheet here")
    a = ap.parse_args(argv)
    inputs, out = Path(a.inputs), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("JOB_RENDER_PRESET", "preview")
    sumf = out / "summary.json"
    summary = json.loads(sumf.read_text()) if sumf.exists() else {}
    for key in a.keys.split(","):
        t = time.time()
        jd = out / key
        import cad_samples as CS
        photo = CS.photo_of(inputs, key)
        if not (a.reuse and (jd / "job_report.json").exists()):
            run_job(inputs, key, jd)
        rec = {"job_s": round(time.time() - t)}
        pend = pending(jd)
        if pend and not a.force:  # the judge has not answered a round yet: the build is not the final one
            print(f"[proof] {key}: PENDING {pend['sheet']} {pend['sheet_sha']} (answer it, then run again)",
                  file=sys.stderr, flush=True)
            summary[key] = {**rec, "pending": pend}
            sumf.write_text(json.dumps(summary, indent=1))
            continue
        try:
            mesh, gems, metal = delivered(jd)
        except StopIteration:
            print(f"[proof] {key}: the job delivered no STL", file=sys.stderr)
            summary[key] = {**rec, "error": "no STL"}
            continue
        pre, fin = jd / "proof_preview", jd / "proof_final"
        if not (a.reuse and (pre / "metal_only" / "render_report.json").exists()):
            t1 = time.time()
            render(mesh, gems, metal, pre, "preview", VIEWS, ("with_stones", "metal_only"))
            rec["preview_s"] = round(time.time() - t1)
        if not a.no_final and not (a.reuse and (fin / "with_stones" / "render_report.json").exists()):
            t1 = time.time()
            render(mesh, gems, metal, fin, "final", ("hero",), ("with_stones",))
            rec["final_s"] = round(time.time() - t1)
        lines = verdicts(key, jd)
        S = sheet(key, photo, pre, None if a.no_final else fin, lines, out / f"{key}_proof.jpg")
        if a.publish:
            Path(a.publish).mkdir(parents=True, exist_ok=True)
            S2 = S.copy()
            S2.thumbnail((2400, 2400))
            S2.save(Path(a.publish) / f"{key}_proof.jpg", quality=85)
        summary[key] = {**rec, "verdicts": lines, "seconds": round(time.time() - t)}
        sumf.write_text(json.dumps(summary, indent=1))
        print(f"[proof] {key}: done in {summary[key]['seconds']} s", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
