"""Calibrate the render judge's Matrix Gold / Rhino bar on public catalogue renders (issue #296).

Runs on the render runner (the cloud sessions cannot reach these sites). For every page in references.json it
fetches the page, takes its preview image (og:image / twitter:image), and measures it with
`render_judge.look_metrics`. Only the NUMBERS are kept (refs_metrics.json, committed); the images stay in the
runner's temporary folder, or in a private workflow artifact that expires (side-by-side sheets for the agent's
own eyes), and are never committed, published on a release, or reused.

    uv run python analysis/render_library/calibrate_refs.py OUT [--ours DIR ...]

--ours: folders of our renders (render_01.png …): measured the same way and set beside the references on
OUT/sheets/*.jpg, with the margin-widened reference ranges in OUT/ranges.json.
"""
from __future__ import annotations

import argparse
import html
import io
import json
import re
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "engine"))
import render_judge as RJ  # noqa: E402

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
META = re.compile(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)(?::src)?["\'][^>]*>', re.I)
CONTENT = re.compile(r'content=["\']([^"\']+)["\']', re.I)
MARGIN = 0.15  # each range widened by 15 % of its width on both sides
KEYS = ("fill_side", "bg_level", "metal_hue", "metal_sat", "metal_contrast", "dark_share", "bright_share")


def fetch(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def preview_images(page_url: str) -> list[str]:
    body = fetch(page_url).decode("utf-8", "replace")
    out = []
    for tag in META.findall(body):
        m = CONTENT.search(tag)
        if m:
            u = html.unescape(m.group(1))
            if u.startswith("//"):
                u = "https:" + u
            if u not in out:
                out.append(u)
    return out


def ranges_from(rows: list[dict]) -> dict:
    out = {}
    for k in KEYS:
        v = [r[k] for r in rows if r.get(k) is not None]
        if len(v) >= 3:
            lo, hi = min(v), max(v)
            pad = MARGIN * (hi - lo)
            out[k] = (round(lo - pad, 4), round(hi + pad, 4), len(v))
    return out


def sheet(ours: Path, refs: list[Image.Image], out: Path, cell: int = 640) -> None:
    ims = [Image.open(ours).convert("RGB")] + refs[:3]
    W = Image.new("RGB", (cell * len(ims), cell), (255, 255, 255))
    for i, im in enumerate(ims):
        im = im.copy()
        im.thumbnail((cell, cell))
        W.paste(im, (i * cell + (cell - im.width) // 2, (cell - im.height) // 2))
    W.save(out, quality=88)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--ours", nargs="*", default=[])
    a = ap.parse_args()
    out = Path(a.out)
    (out / "sheets").mkdir(parents=True, exist_ok=True)
    refs = json.loads((HERE / "references.json").read_text())["pages"]
    rows, imgs = [], []
    for p in refs:
        row = {"id": p["id"], "url": p["url"], "renderer": p["renderer"]}
        try:
            cands = preview_images(p["url"])
            row["images"] = cands
            if not cands:
                raise ValueError("no og:image on the page")
            im = Image.open(io.BytesIO(fetch(cands[0]))).convert("RGB")
            row["size"] = im.size
            m = RJ.look_metrics(np.asarray(im))
            row.update(m)
            imgs.append(im)
        except Exception as e:  # noqa: BLE001 - every failure is recorded, none is fatal
            row["error"] = f"{type(e).__name__}: {e}"[:300]
        rows.append(row)
        print(json.dumps(row)[:400], flush=True)
    ok = [r for r in rows if "error" not in r and not r.get("empty")]
    rng = ranges_from(ok)
    ours = []
    for d in a.ours:
        for f in sorted(Path(d).rglob("render_01.png")):
            m = RJ.look_metrics(f)
            ours.append({"file": str(f.relative_to(d)), **m})
            if imgs:
                sheet(f, imgs, out / "sheets" / (str(f.relative_to(d)).replace("/", "_")[:-4] + ".jpg"))
    res = {"references": rows, "measured": len(ok), "ranges": rng, "ours": ours, "margin": MARGIN}
    (out / "refs_metrics.json").write_text(json.dumps(res, indent=1))
    print(f"measured {len(ok)}/{len(rows)} references; ranges: {json.dumps(rng)}")


if __name__ == "__main__":
    main()
