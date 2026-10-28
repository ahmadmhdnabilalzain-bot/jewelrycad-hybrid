"""Track K, K5: sections through the engine's hinged bangle (closed, and opened about the pin axis) at the hinge and
at the clasp, the top half in gold and the bottom half in steel blue, the pin drawn at Ø1.0 and Ø0.8.

    python analysis/track_k/sections.py OUT_DIR
"""
import json
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
from cad import bracelets as K  # noqa: E402
import seats  # noqa: E402


def section(man, y):
    m = seats.manifold_to_trimesh(man)
    s = m.section(plane_origin=[0, y, 0], plane_normal=[0, 1, 0])
    return [] if s is None else [e[:, [0, 2]] for e in s.discrete]


def draw(ax, loops, colour, alpha=0.85):
    """All loops as one even-odd path: a hole (the pin hole, a cavity) stays open."""
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as MPath
    if not loops:
        return
    verts, codes = [], []
    for e in loops:
        verts += e.tolist() + [e[0].tolist()]
        codes += [MPath.MOVETO] + [MPath.LINETO] * (len(e) - 1) + [MPath.CLOSEPOLY]
    ax.add_patch(PathPatch(MPath(verts, codes), fc=colour, ec="k", lw=0.3, alpha=alpha, fill=True))


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    b = K.bangle("M", kind="hinged", surface="braid", runner_on=False)
    top, bot = b.part("bangle_top"), b.part("bangle_bottom")
    H, C = b.mech["H"], b.mech["C"]
    hd, cd = b.mech["hinge"], b.mech["clasp"]
    ck = b.checks()
    # the knuckle centres along y: leaf A (top) outer, leaf B (bottom) centre
    seg, gap = hd["knuckle_len"], hd["axial_gap"]
    ya = -hd["length"] / 2 + seg / 2
    yb = 0.0
    fig, axs = plt.subplots(2, 3, figsize=(18, 11))
    win = 6.5
    for ax, (y, title) in zip(axs[0], ((ya, f"hinge, y = {ya:.2f} (top half's knuckle)"),
                                       (yb, "hinge, y = 0 (bottom half's knuckle)"))):
        draw(ax, section(top, y), "goldenrod")
        draw(ax, section(bot, y), "steelblue")
        for d, c in ((1.0, "red"), (0.8, "orange")):
            ax.add_patch(plt.Circle(H, d / 2, fc="none", ec=c, lw=1.2, ls="--"))
        ax.set_xlim(H[0] - win, H[0] + win)
        ax.set_ylim(-win, win)
        ax.set_title(title + f"\nhole Ø{hd['hole']} · pin Ø1.0 (red) play {ck['pin_play_1.0']} · Ø0.8 (orange) "
                     f"play {ck['pin_play_0.8']}", fontsize=9)
    ax = axs[0][2]
    draw(ax, section(top, 0.0), "goldenrod")
    draw(ax, section(bot, 0.0), "steelblue")
    ax.set_xlim(C[0] - 6, C[0] + 4)
    ax.set_ylim(-8, 4)
    ax.set_title(f"clasp, y = 0: blade {cd['blade']} in slot {cd['slot']}, play {cd['play']}\n"
                 f"closed gap between the halves {ck['closed_gap']} mm", fontsize=9)
    for ax, a in zip(axs[1], (15.0, b.dims["open_deg"])):
        r = K._rot_about(top, H, a)
        draw(ax, section(r, ya), "goldenrod", 0.7)
        draw(ax, section(bot, ya), "steelblue", 0.7)
        ax.set_xlim(H[0] - win, H[0] + win + 4)
        ax.set_ylim(-win, win + 4)
        ax.set_title(f"opened {a:.0f}° about the pin (y = {ya:.2f}): gap {ck['open'][a]} mm", fontsize=9)
    ax = axs[1][2]
    r = K._rot_about(top, H, 3.0)
    draw(ax, section(r, 0.0), "goldenrod", 0.7)
    draw(ax, section(bot, 0.0), "steelblue", 0.7)
    ax.set_xlim(C[0] - 6, C[0] + 4)
    ax.set_ylim(-8, 8)
    ax.set_title("clasp while closing (3° open): the blade on its own arc into the slot", fontsize=9)
    for ax in axs.ravel():
        ax.set_aspect("equal")
        ax.grid(True, lw=0.3)
    fig.suptitle("Track K hinged bangle (M, braid): K5 sections. Gold = top half (EE1 role), blue = bottom half (EE2)")
    fig.tight_layout()
    fig.savefig(out / "k5_sections.png", dpi=110)
    (out / "k5_checks.json").write_text(json.dumps({"checks": ck, "hinge": hd, "clasp": cd}, indent=1))
    print(json.dumps(ck))


if __name__ == "__main__":
    main(sys.argv[1])
