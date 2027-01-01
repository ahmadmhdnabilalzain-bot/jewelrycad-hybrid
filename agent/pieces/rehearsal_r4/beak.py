"""The hooked beak of each front head: a high crest over the band whose tip points at the ball over an open gap.
Read on view 3 (its crest and under edge, both heads) and view 0 (its width)."""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator

PLAY = .45                            # between a head and the ball: the left ones are one casting, under 0.4 it may fill
# mm from the middle plane and from the opening's middle: the crest, the under edge; then half the width
CREST = ((19.5, 29.6), (17.9, 31.8), (16.9, 33.6), (15.5, 36.1), (13.4, 38.0), (10.9, 38.9), (8.8, 39.0), (7.6, 38.55), (7.25, 38.3))
UNDER = ((12.5, 26.5), (11.2, 28.5), (10.3, 31.0), (9.9, 33.4), (10.3, 35.5), (9.9, 36.7), (8.6, 37.35), (7.6, 37.75), (7.25, 38.1))
WIDE = (5.0, 5.3, 5.3, 4.9, 3.9, 2.6, 1.45, .6, .1)


def skin(carved: bool = True, n: int = 420, m: int = 360):
    """points[n, m + 1, 3] from the root to the tip, for the half towards +X."""
    k = np.linspace(0, len(WIDE) - 1, n)
    f = lambda v: PchipInterpolator(np.arange(len(WIDE)), np.array(v, float))(k)
    top, low, wide = f(CREST), f(UNDER), f(WIDE)
    mid, half = (top + low) / 2, (top - low) / 2
    a = np.linspace(0, 2 * np.pi, m + 1)
    d = np.degrees(np.abs((a + np.pi) % (2 * np.pi) - np.pi))[None]            # 0 on the crest, 90 on the flank, both sides alike
    s = (k / k[-1])[:, None]
    across = np.sin(a) * (1 - .12 * np.cos(a))                                 # fuller below the crest
    p = mid[:, None] + half[:, None] * np.cos(a)[None, :, None]
    z = wide[:, None] * across
    lift = .35 * np.exp(-(d / 10) ** 2) * np.clip((1 - s) * 4, 0, 1)            # the ridge
    if carved:                                                                # an acanthus leaf on each flank: both meet in the point
        edge = 42 + 26 * (1 - s) ** 1.2                                       # its rolled upper edge; the crest above stays smooth metal
        fade = np.clip((1 - s) * 7, 0, 1) * np.clip((s - .22) * 8, 0, 1)
        q = d - edge
        lift = lift + fade * (.5 * np.clip(q / 7, 0, 1) ** .5 - .42 * np.exp(-((q - 21) / 9) ** 2) - .2 * np.exp(-((q + 2.5) / 3) ** 2))
        vein = np.abs((s * 15 + np.clip(q, 0, None) / 46) % 1 - .5) * 2
        lift = lift - .26 * np.clip((vein - .45) / .55, 0, 1) * np.clip((q - 14) / 8, 0, 1) * np.clip((150 - d) / 12, 0, 1) * fade * (s > .47)
        u, v = (s - .36) * 16, (d - 112) / 15                                 # the deep round curl at the leaf's foot, about 3 mm across
        r, turn = np.hypot(u, v), np.cos(np.arctan2(v, u) - 2 * np.pi * np.hypot(u, v) / 1.25)
        lift = lift + np.clip((1.75 - r) / .3, 0, 1) * (.25 + .25 * turn) + .12 * np.exp(-(r / .38) ** 2)
        at = s * 16 / .75                                                     # the dotted line on the smooth crest
        dot = np.hypot((at - np.round(at)) * .75, (q + 11) / 14)
        lift = lift - .22 * np.clip(1 - (dot / .2) ** 2, 0, 1) * (s > .1) * (s < .72)
    n2 = np.stack([half[:, :1] * 0 + np.cos(a)[None] * half[:, :1], half[:, 1:] * 0 + np.cos(a)[None] * half[:, 1:], (across / np.maximum(wide, .05)[:, None]) * (half ** 2).sum(1)[:, None]], -1)
    n2 /= np.linalg.norm(n2, axis=-1, keepdims=True) + 1e-9
    lift = lift * np.clip(wide / 2., .05, 1)[:, None]
    return np.stack([p[..., 0], -p[..., 1], z], -1) + lift[..., None] * n2 * np.array([1, -1, 1.])


def mouth(r):
    """How far from the middle plane a head ends, at r mm from the opening's middle: it follows the ball's side."""
    import ball
    line = np.array(ball.PROFILE)[::-1]
    return np.where(np.asarray(r) < 27., np.interp(r, line[:, 0], line[:, 1]) + PLAY + .05, 9.2)
