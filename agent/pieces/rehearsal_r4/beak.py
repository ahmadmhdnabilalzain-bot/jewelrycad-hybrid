"""The hooked beak of each front head, free over the gap to the ball: read on view 3 (side) and view 0 (from the front)."""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator

MOUTH_X, PLAY = 9.5, .35               # the heads end in this plane beside the ball and follow its foot; only the beaks reach past it
# along it: degrees round the ring, mm from the opening's middle, half its depth (outwards) and half its width (up)
SPINE = ((31., 32.6, 3.2, 3.6), (25., 34.6, 4.2, 4.5), (20., 35.7, 3.9, 4.1), (16., 36.5, 2.9, 3.0), (13., 37.3, 1.8, 1.8), (11.2, 37.9, .85, .8), (10.4, 37.7, .12, .12))


def skin(carved: bool = True, n: int = 420, m: int = 360):
    """points[n, m + 1, 3] from the root to the tip, for the half towards +X."""
    k = np.linspace(0, len(SPINE) - 1, n)
    deg, r, deep, wide = PchipInterpolator(np.arange(len(SPINE)), np.array(SPINE))(k).T
    t = np.radians(deg)
    c = np.stack([r * np.sin(t), -r * np.cos(t), 0 * t], -1)
    along = np.gradient(c, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    out = np.stack([along[:, 1], -along[:, 0], 0 * t], -1)
    out *= np.sign((out * c).sum(1))[:, None]
    a = np.linspace(0, 2 * np.pi, m + 1)
    d = np.degrees(np.abs((a + np.pi) % (2 * np.pi) - np.pi))[None]           # from the ridge, both sides alike
    s = (k / k[-1])[:, None]
    lift = .10 * np.exp(-(d / 13) ** 2)                                      # the ridge
    if carved:                                                              # flames combed back from the tip, the mouth's line
        for at, w in ((34, 7.), (58, 7.), (84, 7.)):
            lift = lift - .085 * np.exp(-((d - at - 26 * (1 - s) ** 2) / w) ** 2) * np.clip(s * 6, 0, 1) * np.clip((1 - s) * 5, 0, 1)
    q = 1 + lift
    return c[:, None] + (deep[:, None] * np.cos(a) * q)[..., None] * out[:, None] + (wide[:, None] * np.sin(a) * q)[..., None] * np.array([0, 0, 1.])


def mouth(r):
    """How far from the middle plane a head ends, at r mm from the opening's middle."""
    import ball
    line = np.array(ball.PROFILE)[::-1]
    return np.where(np.asarray(r) < 29., np.interp(r, line[:, 0], line[:, 1]) + PLAY + .05, MOUTH_X)
