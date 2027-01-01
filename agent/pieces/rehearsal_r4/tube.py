"""The plain tube of rehearsal_r4 and the twelve beast heads on it, as read on the museum's view 3 (80 mm wide, square on).

Frame: the bangle lies in the XY plane, +Z up. phi: degrees round the middle of the opening from the ball (0, at -Y), positive
to +X; 180 is the back joint. psi: round the tube, 0 outwards, 90 up, 180 to the wrist.
"""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator, RegularGridInterpolator
from scipy.ndimage import gaussian_filter

import chase

OPEN = (25.9, 19.55)                              # half the opening: 51.8 x 39.1
_PHI = (0., 15., 25., 40., 60., 90., 120., 150., 170., 180.)
_A = (7.3, 7.5, 7.75, 7.85, 7.2, 6.32, 5.61, 5.3, 4.95, 4.6)          # half the tube across the ring, relief left out: fitted to the outline, but
# beside the ball, where the beak makes the outline
_B = (7.6, 7.9, 8.2, 7.7, 6.9, 6.2, 5.8, 5.3, 5.1, 5.1)          # and up: read on views 0 and 1, less sure
TIP, EYES, END = 16.5, (25.4, 58.4, 81.9, 103.9, 124.2, 147.3), 168.
EYE_X = 9.7                                                # where the eye lies in the unit
RELIEF = .95                                               # of the drawn heights, at the front

_eye = (chase.PITCH - EYE_X) / chase.PITCH
_along = PchipInterpolator((0., TIP, *EYES, END, 180.), (-.75, 0., *(k + _eye for k in range(6)), 6., 6.6))
_half = [PchipInterpolator(_PHI, v) for v in (_A, _B)]


def size(phi):
    p = np.abs(np.asarray(phi, float))
    return _half[0](p), _half[1](p)


def middle(phi):
    t = np.radians(np.asarray(phi, float))
    r = 1 / np.hypot(np.sin(t) / OPEN[0], np.cos(t) / OPEN[1])
    p = np.stack([r * np.sin(t), -r * np.cos(t)], -1)
    n = p / np.square(OPEN)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return p + size(phi)[0][..., None] * n, n


def half_round(phi):
    a, b = size(phi)
    return np.pi * (3 * (a + b) - np.sqrt((3 * a + b) * (a + 3 * b))) / 2


def _scale(k):
    """(mm in the skin, mm of height) of one unit on head k: the smaller of along and round."""
    eye = EYES[k]
    slope = float(_along(eye + .5) - _along(eye - .5))
    c = middle(np.array([eye - .5, eye + .5]))[0]
    long_ = float(np.linalg.norm(c[1] - c[0])) / (slope * chase.PITCH)
    return round(min(long_, float(half_round(eye)) / chase.HALF), 2), round(RELIEF * float(half_round(eye) / half_round(25.)), 2)


def heights(phi, psi, plain=False, side=1):
    """Relief (mm) at the points (phi, psi) in degrees, -180 to 180; plain: the swelling bodies alone, not carved;
    side: +1 the half towards +X, -1 the other, whose heads differ a little."""
    along, round_ = _along(np.abs(phi)), np.abs(psi) / 180 * chase.HALF
    h = np.full(along.shape, -9.)
    for k in range(6):
        mm, up = _scale(k)
        s = chase.unit(k == 0, mm, up, 2 * k + (3 if side > 0 else 4))
        x = (k + 1 - along) * chase.PITCH
        on = (x > s.x[0]) & (x < s.x[-1])
        if on.any():
            f = RegularGridInterpolator((s.x, s.y), s.body if plain else s.h, bounds_error=False, fill_value=0.)
            h[on] = np.maximum(h[on], f(np.stack([x[on], round_[on]], -1)))
    h[h < -8] = 0
    return h * RELIEF * half_round(phi) / half_round(25.)


def skin(phi, psi, lift):
    """Points on the tube raised by `lift` (phi, psi, lift: same shape)."""
    c, n = middle(phi)
    a, b = size(phi)
    t = np.radians(psi)
    nu, nv = np.cos(t) / a, np.sin(t) / b
    q = np.hypot(nu, nv)
    out, up = a * np.cos(t) + lift * nu / q, b * np.sin(t) + lift * nv / q
    return np.concatenate([c + out[..., None] * n, up[..., None]], -1)
