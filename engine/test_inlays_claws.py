"""Self-check for engine/inlays.py prong places (audit SP-01): every point of a pointed cut and every corner of a
cornered cut has a claw on it, and every claw bites the girdle. A cut is never swapped for another in silence (SP-06).

    uv run python engine/test_inlays_claws.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import inlays  # noqa: E402

POINTS = {"pear": (0,), "marquise": (0, 180), "heart": (0,), "trillion": (0, 120, 240)}  # export._outline: +x
CORNERED = ("princess", "emerald", "radiant", "asscher", "cushion", "wedge", "baguette")
SIZES = {"pear": (8, 5), "marquise": (10, 5), "heart": (6, 6), "trillion": (6, 6), "princess": (5, 5),
         "emerald": (7, 5), "radiant": (7, 5), "asscher": (5, 5), "cushion": (6, 5), "wedge": (7, 4.5),
         "baguette": (5, 2.5), "oval": (7, 5), "cabochon": (8, 6)}


def setting_of(shape, L, W):
    r = inlays.Region(kind="stone", colour="blue", mask=None, area_px=0, centre_px=(0, 0), axes_px=(L, W), angle=0,
                      compact=1, shape=shape, material="sapphire", setting="prong")
    st = inlays.StonePlan(r, np.zeros(3), np.array([0, 0, 1.0]), np.array([1.0, 0, 0]), (L, W), (L, W), 0.0,
                          np.array([], int))
    return inlays.stone_setting(st, 18)


def claws(shape, L, W):
    s, _gem, meta = setting_of(shape, L, W)
    boxes = [p.bounding_box() for p in s.retainers]
    return np.array([((b[0] + b[3]) / 2, (b[1] + b[4]) / 2) for b in boxes]), meta["prong_d"]


def cuts_are_never_swapped_silently():
    """Audit SP-06: a group read as "mixed" keeps its measured length (it was drawn as a round of one size), and a cut
    nothing can draw is refused by name."""
    _s, gem, meta = setting_of("mixed", 7, 5)
    assert gem.shape == "oval" and tuple(gem.size_mm) == (7, 5) and any("mixed" in n for n in meta["notes"]), (gem, meta)
    assert setting_of("mixed", 5, 5)[1].shape == "round"
    try:
        setting_of("hexagon", 5, 5)
    except ValueError as e:
        assert "hexagon" in str(e), e
    else:
        raise AssertionError("a hexagon was set as something else")


def main():
    cuts_are_never_swapped_silently()
    bad = []
    for shape, (L, W) in SIZES.items():
        C, pd = claws(shape, L, W)
        outline = inlays._outline(shape, L, W, 720)
        gap = max(np.linalg.norm(outline - c, axis=1).min() for c in C)
        if gap > pd / 2 - 0.05:
            bad.append(f"{shape}: a claw stands {gap:.2f} off the girdle (claw Ø{pd})")
        for deg in POINTS.get(shape, ()):
            u = np.array([np.cos(np.radians(deg)), np.sin(np.radians(deg))])
            tip = outline[np.argmax(outline @ u)]
            d = np.linalg.norm(C - tip, axis=1).min()
            if d > pd / 2 - 0.05:
                bad.append(f"{shape}: the point at {deg} deg is bare, nearest claw {d:.2f} mm")
        if shape in CORNERED:
            half = np.ptp(outline, axis=0) / 2
            for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
                if not any(sx * x > 0.55 * half[0] and sy * y > 0.55 * half[1] for x, y in C):
                    bad.append(f"{shape}: corner ({sx},{sy}) is bare")
    assert not bad, "\n".join(bad)
    print(f"inlay claws OK: {len(SIZES)} cuts")


if __name__ == "__main__":
    main()
