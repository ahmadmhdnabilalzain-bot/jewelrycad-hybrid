"""Per-design tables for analysis/DESIGN_INTENT.md (#295): per element, what the photo shows, what the Tripo
sketch gave and what the intent decided (and why), from <dir>/<key>.intent.json and <key>.fit.json.

usage: uv run python tools/design_intent_report.py analysis/design_intent W1 W2 W3 H1 H2 H3 H6 > tables.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def cell(x) -> str:
    return str(x).replace("|", "/").replace("\n", " ")


def one(d: Path, key: str) -> str:
    it = json.loads((d / f"{key}.intent.json").read_text())
    fj = d / f"{key}.fit.json"
    fit = json.loads(fj.read_text())["fit"] if fj.exists() else None
    e = it["expect"]
    inp = it.get("inputs", {})
    out = [f"### {key}: {it['piece']} ({it['karat']}k {it['metal']}, ID {it['id_mm']:.2f})", ""]
    if fit:
        out.append(f"Sketch: `{inp.get('glb')}` (0 credits). Photo pose IoU {fit['photo'].get('photo_iou', '—')}; "
                   f"mirror x {fit['symmetry']['x']}, y {fit['symmetry']['y']}; stone scale ×{fit['stone_scale']} "
                   f"of the reading; head {fit['head']['top_mm']:.2f} mm above the finger over "
                   f"{fit['head']['left_deg']:.0f}/{fit['head']['right_deg']:.0f} deg.")
    else:
        out.append("No sketch (no cached GLB at 0 credits): the intent is the reading's and the designer's alone.")
    out += ["", f"Intent: band {e['bottom_w']:.2f} W × {e['bottom_t']:.2f} T, {e['arms']} wire(s); head top "
            f"{e['head_top']:.2f} above the finger, envelope {e['head_x']:.1f} × {e['head_y']:.1f}; {e['stones']} stones "
            f"(main {e['main_stone_mm']:.2f}).", "",
            "| element | the photo shows (reading) | Tripo gave (fit) | the intent decided | why / source |",
            "|---|---|---|---|---|"]
    for r in it["report"]:
        out.append(f"| {cell(r['element'])} | {cell(r['photo'])} | {cell(r['sketch'])} | {cell(r['intent'])} | "
                   f"{cell(r['why'])} |")
    hidden = [(el["name"], h) for el in it["elements"] for h in el.get("hidden", [])]
    if hidden:
        out += ["", "Hidden sides the intent adds: " + "; ".join(f"**{n}**: {h}" for n, h in hidden[:8]) + "."]
    joints = [f"{j['a']} → {j['b']}: {j['kind']}" + (f" at {j['theta_deg']:.0f} deg" if j.get("theta_deg") else "")
              for j in it["joints"]]
    if joints:
        out += ["", "Joints: " + "; ".join(joints) + "."]
    surf = sorted({f"{el['name']}: {el['surface'].get('edges')}" + (f" r {el['surface']['edge_radius']}" if
                                                                     el['surface'].get('edge_radius') else "")
                   for el in it["elements"] if el.get("surface")})
    if surf:
        out += ["", "Surfaces: " + "; ".join(surf) + "."]
    if it.get("notes"):
        out += ["", "Notes: " + "; ".join(it["notes"][:6]) + "."]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    d = Path(sys.argv[1])
    print("\n".join(one(d, k) for k in sys.argv[2:]))
