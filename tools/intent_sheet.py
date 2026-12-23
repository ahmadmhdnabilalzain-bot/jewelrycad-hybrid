"""Proof sheet of a design intent (#295): the photo, the Tripo sketch, and the intent drawn from its own numbers,
in the same views (top: looking down on the head; front: along the finger; side: across the finger).

usage: uv run python tools/intent_sheet.py --intent analysis/design_intent/W2.intent.json --photo W2.jpg
                                          [--sketch W2_canon.ply] --out analysis/design_intent/W2_sheet.jpg
The intent panel is a construction drawing, not a render: the band's inner and outer curves around the finger,
each wire, every stone at its size and orientation (colour per stone group), the head's envelope.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "engine")]
import preprocess  # noqa: E402

COLOURS = ["#d81b60", "#1e88e5", "#43a047", "#fb8c00", "#8e24aa", "#00897b"]
GOLD = "#b8892b"


def band_polys(it):
    """Per shank/arm element: front-view outer curve (x, z) and top-view strip (x, y lo, y hi) on the upper half."""
    out = []
    for e in it["elements"]:
        p = e.get("path")
        if not p or e["role"] != "shank":
            continue
        th = np.radians(np.asarray(p["theta"], float))
        r0 = np.asarray(p["r_in"], float)
        t = np.asarray(p["t"], float)
        w = np.asarray(p["w"], float)
        y = np.asarray(p["y"], float)
        out.append({"name": e["name"], "th": th, "r0": r0, "t": t, "w": w, "y": y, "arm": e["name"].startswith("arm_")})
    return out


def draw_intent(ax, it, view):
    import matplotlib.patches as mp
    r0 = it["id_mm"] / 2
    bands = band_polys(it)
    shank = next((b for b in bands if not b["arm"]), None)
    arms = [b for b in bands if b["arm"]]
    for b in ([shank] if shank is not None and not arms else []) + arms + ([shank] if arms else []):
        for side in (+1, -1):
            th = side * b["th"]
            if view == "front":
                ro = b["r0"] + b["t"]
                ax.plot(ro * np.sin(th), ro * np.cos(th), color=GOLD, lw=1.2)
                ax.plot(b["r0"] * np.sin(th), b["r0"] * np.cos(th), color=GOLD, lw=0.8)
            elif view == "top":
                up = b["th"] <= math.radians(100)
                x = (b["r0"] + b["t"])[up] * np.sin(th[up])
                if b["arm"] or not arms:
                    ax.plot(x, b["y"][up] + b["w"][up] / 2, color=GOLD, lw=1.0)
                    ax.plot(x, b["y"][up] - b["w"][up] / 2, color=GOLD, lw=1.0)
            else:  # side: z vs y
                ro = b["r0"] + b["t"]
                z = ro * np.cos(th)
                ax.plot(b["y"] + b["w"] / 2, z, color=GOLD, lw=0.8)
                ax.plot(b["y"] - b["w"] / 2, z, color=GOLD, lw=0.8)
    if view == "front":
        ax.add_patch(mp.Circle((0, 0), r0, fill=False, ls="--", lw=0.6, color="grey"))
    for s in it["stones"]:
        p = np.asarray(s["position"], float)
        L = max(s["size_mm"])
        W = min(s["size_mm"])
        col = COLOURS[s["group"] % len(COLOURS)]
        n = np.asarray(s["direction"], float)
        xa = np.asarray(s["x_axis"] if s.get("x_axis") else (0.0, 1.0, 0.0) if L != W else (1.0, 0.0, 0.0), float)
        ya = np.cross(n, xa)
        ang = np.linspace(0, 2 * math.pi, 40)
        ring = p + np.outer(np.cos(ang), xa * L / 2) + np.outer(np.sin(ang), ya * W / 2)
        i, j = {"top": (0, 1), "front": (0, 2), "side": (1, 2)}[view]
        ax.fill(ring[:, i], ring[:, j], color=col, alpha=0.55, lw=0.4, ec=col)
    ax.set_aspect("equal")
    ax.set_xticks([]), ax.set_yticks([])
    ax.set_title(f"intent: {view}", fontsize=8)


def sketch_views(path):
    import trimesh
    import judge as J
    m = trimesh.load(path, force="mesh")
    pts, nrm = J.sample_surface(m, 400_000, 0)
    M = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])  # canonical (X, Y finger, Z head) -> judge world (y up)
    P, N = pts @ M.T, nrm @ M.T
    out = {}
    for name, v in (("top", (0, 89.9, 0)), ("front", (0, 0, 0)), ("side", (90, 0, 0))):
        im, _ = J.render_points(P, N, J.view_rotation(*v), 420)
        out[name] = im
    return out


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ap = argparse.ArgumentParser()
    ap.add_argument("--intent", required=True)
    ap.add_argument("--photo")
    ap.add_argument("--sketch")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    it = json.loads(Path(a.intent).read_text())
    key = it.get("inputs", {}).get("key", Path(a.intent).stem)
    fig, axs = plt.subplots(2, 4, figsize=(16, 8.4), dpi=110)
    for ax in axs.ravel():
        ax.axis("off")
    if a.photo:
        im = preprocess.open_photo(a.photo).convert("RGB")
        im.thumbnail((800, 800))
        axs[0, 0].imshow(im)
        axs[0, 0].set_title(f"{key}: the photo", fontsize=9)
    if a.sketch:
        for k, (name, im) in enumerate(sketch_views(a.sketch).items()):
            axs[0, k + 1].imshow(im)
            axs[0, k + 1].set_title(f"Tripo sketch: {name}", fontsize=8)
    for k, v in enumerate(("top", "front", "side")):
        axs[1, k + 1].axis("on")
        draw_intent(axs[1, k + 1], it, v)
    e = it["expect"]
    txt = [f"{it['piece']}  ID {it['id_mm']:.2f}  {it['karat']}k {it['metal']}",
           f"band {e['bottom_w']:.2f} W x {e['bottom_t']:.2f} T, {e['arms']} wire(s)",
           f"head top {e['head_top']:.2f} above the finger; envelope {e['head_x']:.1f} x {e['head_y']:.1f}",
           f"{e['stones']} stones; main {e['main_stone_mm']:.2f} mm", ""]
    for r in it["report"][:9]:
        txt.append(f"• {r['element']}: {r['intent']}"[:95])
    axs[1, 0].text(0, 1, "\n".join(txt), va="top", ha="left", fontsize=6.6, family="monospace", wrap=True)
    fig.tight_layout()
    fig.savefig(a.out)
    print(a.out)


if __name__ == "__main__":
    main()
