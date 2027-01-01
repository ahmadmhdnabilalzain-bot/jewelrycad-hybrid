"""The ball between the two beaks, read on the museum's view 3 (0.028 mm a pixel of the crop): a demon's mask on each flank,
a skirt of leaves and curls round the shoulder, a fluted parasol over it. Its button is the clasp pin's head (closure.py).

A surface of revolution about the ring's own -Y line, r mm from the opening's middle, with the mask's and the leaves' heights
laid on; az: round that line, 0 = +X (towards the right beak), 90 = up (+Z), where the mask is.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy.interpolate import PchipInterpolator, RegularGridInterpolator
from scipy.ndimage import gaussian_filter

from crisp import Sheet

# (distance from the opening's middle, radius): from the parasol's top to the wrist side
PROFILE = ((43.2, 1.75), (42.3, 2.0), (41.3, 2.9), (40.5, 4.0), (39.9, 5.2), (39.4, 6.45), (38.9, 6.5), (38.3, 6.0), (37.6, 6.15), (36.6, 7.0),
           (34.8, 8.2), (32.5, 8.9), (30.0, 9.1), (27.0, 8.8), (24.5, 7.9), (22.6, 6.6), (21.4, 6.1), (20.2, 5.9), (19.9, 5.2))
TALL = .97                           # with the masks on it the ball is 22 mm high (museum), 18.2 across
MASK_R = 27.5                         # the mask's middle, between eyes and mouth
RIM = 38.9                            # the parasol's edge
RIBS, LEAVES = 40, 16              # leaves: their ring collets stand 22 degrees apart on view 0


@lru_cache(1)
def mask() -> Sheet:
    """x outwards (to the parasol), y across the face, mirrored; 0 at the nose's tip. A raised face, its features on it."""
    s = Sheet(x=(-7.5, 7.5), y=(-1.5, 14.5))
    # scrolls that frame the face
    s.cord([(4.6, 4.9), (5.3, 6.4), (4.0, 7.5), (2.6, 6.9), (3.1, 5.9)], (.5, .75, .75, .6, .5), .2, .8, hollow=.3)
    s.bead((3.75, 6.5), .45, .5)
    s.cord([(1.9, 5.2), (1.9, 7.0), (.3, 7.9), (-1.0, 7.0), (-.4, 6.1)], (.5, .8, .8, .65, .5), .2, .8, hollow=.3)
    s.cord([(-1.4, 5.4), (-2.3, 6.8), (-3.8, 6.9), (-4.5, 5.6), (-3.6, 4.9)], (.5, .8, .8, .65, .5), .2, .8, hollow=.3)
    # the cheeks' outer scrolls, to the face's edge
    s.cord([(5.6, 6.6), (5.0, 7.9), (3.4, 8.5), (1.9, 8.2), (1.6, 7.6)], (.35, .6, .65, .5, .35), .1, .65, hollow=.3)
    s.cord([(.9, 8.5), (-.9, 8.5), (-2.6, 8.3), (-3.6, 7.8), (-3.3, 7.3)], (.35, .6, .65, .5, .35), .1, .65, hollow=.3)
    s.cord([(-4.9, 6.4), (-5.9, 6.9), (-6.4, 6.0), (-5.8, 5.3)], (.5, .6, .5, .35), .1, .6, hollow=.3)
    for a, b in ((4.3, 1), (-1.2, -1)):                     # beyond the cheeks, half under the beaks: a big scroll and its leaves
        q = np.radians(np.linspace(-120, 330, 12))
        w = 2.3 * (1 - .7 * np.linspace(0, 1, 12))
        s.cord(np.stack([a - 1.2 + b * w * np.cos(q), 11.6 + w * np.sin(q)], -1), (.75, .8, .7, .5), .1, .8, hollow=.3)
        for dx, dy, turn in ((2.4, 1.9, 40), (-2.5, 1.2, 120), (.2, 2.9, 90), (-2.2, -1.7, 60)):
            s.oval((a - 1.2 + b * dx, 11.6 + dy), (1.4, .65), b * turn, .1, .55, .5)
    for at, r in (((.3, 6.6), .5), ((-3.4, 5.9), .5), ((5.9, 5.4), .5), ((-5.3, 3.9), .6), ((-5.6, 2.3), .6)):
        s.bead(at, r, .25)
    s.oval((-.3, 0), (5.3, 4.9), 0, .1, .7, .35)
    # beard under the tongue, chin
    s.oval((-4.9, 0), (1.9, 3.3), 0, .5, .6, .5)
    for y in np.linspace(0, 2.7, 8):
        s.groove([(-4.6, y * .8), (-5.6, y * .95), (-6.5, y)], .1, .12)
    # ears: a small curled leaf
    s.cord([(1.1, 4.0), (2.1, 4.9), (3.0, 4.7), (3.2, 4.2)], (.45, .8, .7, .4), .5, .7, hollow=.3)
    # eyes: round, flat in front, under a hooked lid; brows combed upwards
    s.oval((2.5, 2.2), (1.55, 1.75), 0, .8, .45, .5)
    s.lay(1.12 - np.hypot(s.X - 2.35, s.Y - 2.15), 1.1 + .5 * np.clip((1.12 - np.hypot(s.X - 2.35, s.Y - 2.15)) / .35, 0, 1) ** .5, .18, .2)
    s.cord([(3.0, .95), (3.75, 1.5), (3.9, 2.6), (3.2, 3.6), (2.5, 3.9)], (.4, .6, .65, .55, .3), 1.05, .8)
    s.plumes([(4.1, .9), (4.4, 2.0), (4.2, 3.2), (3.6, 4.1)], [(4.9, .9), (5.5, 2.1), (5.2, 3.6), (4.4, 4.7)], .3, .75, .4, .05)
    # the nose's bridge, a three-sided plate on the brow, the nose
    bridge = np.minimum(.95 - np.abs(s.Y), np.minimum(s.X - .7, 5.1 - s.X))               # broad and flat
    s.lay(bridge, 1.45 + .25 * np.clip(bridge / .25, 0, 1))
    s.oval((.1, 0), (1.25, 1.35), 0, 1.3, 1.1, .5, egg=.5)
    for y in (.95,):
        s.oval((-.25, y), (.6, .62), 0, 1.3, .7, .5)
    # the muzzle: two swelling lips that run out into rolled corners
    s.cord([(-1.3, -.6), (-1.15, .8), (-.75, 2.2), (-.5, 3.5), (-1.3, 4.3), (-2.1, 3.9), (-1.9, 3.2)], (.9, 1.0, .9, .75, .65, .5, .4), (1.2, 1.1, .8, .7), 1.15)
    s.groove([(-.6, 1.3), (-.9, 1.9), (-1.5, 2.1), (-2.0, 1.8)], .14, .25)
    s.cord([(-3.1, -.6), (-3.05, 1.2), (-2.75, 2.7), (-2.3, 3.5)], (.42, .42, .38, .3), .9, .7)
    # the open mouth: a small square block of teeth, and under it the tongue, a wide round lip with fine lines
    deep = np.minimum(.42 - np.abs(s.X + 2.3), 2.5 - np.abs(s.Y))
    s.h = np.where(deep > 0, np.minimum(s.h, .55), s.h)
    q = (1 - np.hypot((s.X + 3.5) / 2.3, s.Y / 2.5)) * 2.3
    q = np.where(s.X > -3.0, np.minimum(q, -2.5 - s.X), q)
    s.lay(q, .9 + .85 * np.sqrt(np.clip(q / 1.3, 0, 1)), .16, .2)
    fan = np.abs((np.degrees(np.arctan2(s.Y, -1.2 - s.X)) / 10) % 1 - .5) * 2
    s.h -= .22 * np.clip((fan - .4) / .6, 0, 1) * np.clip((q - .25) / .2, 0, 1) * (s.X < -3.5)
    teeth = np.minimum(1.0 - np.abs(s.Y), np.minimum(s.X + 3.55, -1.95 - s.X))
    s.lay(teeth, 1.95 + .25 * np.clip(teeth / .25, 0, 1) ** .5, .16, .2)
    s.h -= .2 * np.clip(1 - (s.Y / .15) ** 2, 0, 1) * (teeth > .1)
    return s


@lru_cache(1)
def leaf() -> Sheet:
    """One of the shoulder's pointed leaves with the curl over a round eye: x outwards along the skirt, y across from its middle."""
    s = Sheet(x=(-3.5, 3.5), y=(-.5, 3.))
    w = np.interp(s.X, (-2.9, -1.9, -.4, 1.4, 2.5, 3.1), (-.1, .95, 1.45, 1.3, .9, -.1))
    s.lay(w - np.abs(s.Y), .35 + .35 * np.clip((w - np.abs(s.Y)) / .35, 0, 1) ** .6)
    for y in (0, .42, .84):
        s.groove([(2.9, y * .8), (.5, y), (-1.8, y * .55)], .1, .1)
    return s


@lru_cache(1)
def curl() -> Sheet:
    s = Sheet(x=(-3.5, 3.5), y=(-.5, 3.))
    s.oval((-1.5, 0), (1.5, .62), 0, .5, .7, .5, egg=-.3)                                 # the petal that hangs in the middle
    s.cord([(.3, .5), (-.5, .55), (-1.2, .95), (-.9, 1.5), (-.2, 1.35)], (.3, .42, .45, .4, .3), .5, .7)      # one rolled up each side
    r = np.hypot(s.X - 1.3, s.Y)
    s.lay(.95 - r, .65 + .3 * np.clip((.95 - r) / .2, 0, 1) ** .5)
    s.h -= .6 * np.clip((.55 - r) / .12, 0, 1)           # a small ring collet, empty in the gold; sunk, so that the wall stays whole
    return s


def _on(s: Sheet, x, y):
    return RegularGridInterpolator((s.x, s.y), s.h, bounds_error=False, fill_value=0.)(np.stack([x, np.abs(y)], -1))


@lru_cache(1)
def _line():
    """The profile at even steps: (place along it, r, radius, its normal)."""
    p = np.array(PROFILE)
    at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    f = PchipInterpolator(at, p)
    s = np.arange(0, at[-1], .05)
    q = f(s)
    d = np.gradient(q, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return s, q[:, 0], q[:, 1], np.stack([d[:, 1], -d[:, 0]], -1)


def heights(r, az, radius):
    """r, az in degrees, radius at r: same shapes."""
    h = np.zeros(r.shape)
    # parasol: flutes, each a little roof, ending in a scalloped edge
    roof = r > RIM
    part = az / 360 * RIBS
    d = np.abs(part - np.round(part)) * 2                                   # 0 on a rib, 1 between
    size_ = np.clip(radius / 6.4, .22, 1)
    h += roof * (.42 * size_ * (1 - d ** 2) ** 1. - .10)
    fringe = np.clip(1 - np.abs(r - 38.1) / .85, 0, 1)
    drop = az / 360 * RIBS * .6
    h += fringe ** .5 * .55 * np.sqrt(np.clip(1 - (2 * np.abs(drop - np.round(drop)) / .92) ** 2, 0, 1))
    # the skirt: leaves and curls in turn
    for sheet, off in ((leaf(), 0.), (curl(), .5)):
        turn = az / 360 * LEAVES - off
        y = (turn - np.round(turn)) * 2 * np.pi * radius / LEAVES
        on = (r > 32.2) & (r < 37.9)
        h = np.where(on, np.maximum(h, _on(sheet, (r - 35.0) * 1.25, y)), h)
    # the foot: a row of round-ended leaves and a beaded line
    foot = np.round(az / 360 * 26)
    y = (az / 360 * 26 - foot) * 2 * np.pi * radius / 26
    q = 1 - np.hypot((r - 21.5) / .95, y / .8)
    h = np.maximum(h, (q > 0) * (.25 + .7 * np.sqrt(np.clip(1 - (1 - q) ** 2, 0, 1))))
    # the masks
    for side in (90., 270.):
        across = ((az - side + 180) % 360 - 180) * np.pi / 180 * radius * 1.05
        x = (r - MASK_R) * 1.04
        m = _on(mask(), x, across)
        on = (np.abs(across) < 14.3) & (r < 33.6) & (r > 20.9)
        h = np.where(on, np.maximum(np.where(np.hypot(x / 5.3, across / 4.9) < 1, 0, h), m), h)
    return h


def skin(d_az=.5):
    """points[n, m, 3] from the parasol's top to the wrist side, and the heights there."""
    _, r, radius, n = _line()
    az = np.arange(0, 360, d_az)
    R, A = np.meshgrid(r, az, indexing='ij')
    q = np.broadcast_to(radius[:, None], R.shape)
    h = gaussian_filter(heights(R, A, q), (.8, .8), mode=('nearest', 'wrap'))
    rr, rho = R + h * n[:, :1], q + h * n[:, 1:]                             # straight out of the surface
    t = np.radians(A)
    return np.stack([rho * np.cos(t), -rr, rho * np.sin(t) * TALL], -1), h
