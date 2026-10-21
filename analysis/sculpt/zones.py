"""The relief zones of each proof piece, as the plan hands them to the sculpt (track H, `engine/cad/intent.py`, will
produce them from the photo reading; until then they are written here from the photo and the designer's file, the
way a designer marks a sketch). Canonical ring frame: finger axis Y, head +Z; angles from +Z (head 0°, bottom 180°).
"""
import numpy as np


def _ang_r(P):
    return np.degrees(np.arctan2(P[:, 0], P[:, 2])), np.hypot(P[:, 0], P[:, 2])


def shank_flanks(a0, a1, r_min):
    """The outer face of the shank between a0° and a1° from the head, on both sides."""
    def where(P):
        a, r = _ang_r(P)
        return (np.abs(a) >= a0) & (np.abs(a) <= a1) & (r > r_min)
    return where


def bore(r_max):
    """The finger side: a plain polished bore."""
    def where(P):
        return np.hypot(P[:, 0], P[:, 2]) <= r_max
    return where


def toward_head(P):
    """Along the shank, toward the head (the scale on top is the one nearer the head: rims face the tail tip)."""
    r = np.hypot(P[:, 0], P[:, 2]) + 1e-9
    t = np.c_[P[:, 2], np.zeros(len(P)), -P[:, 0]] / r[:, None]
    return -np.sign(P[:, 0])[:, None] * t


ZONES = {
    # the designer mermaid (goddess of the sea): imbricated tail scales (≈ 1.5 mm visible) down both shank flanks, plain bottom
    "mermaid": [{"kind": "scales", "where": shank_flanks(55, 150, 9.3), "pitch": 1.2, "direction": toward_head},
                {"kind": "plain", "where": bore(9.3)}],
    # panther and tiger: polished form (the designer panther is plain polished metal; CB05's stripes are enamel)
    "panther": [],
    "CB05": [],
    "dragon": [],
}
