"""Each stone's rim in the photo against the same rim in our build, rendered through the SAME camera.

    ratio = rim_ratios(photo_rgba, build_rgba, girdles)    # girdles: (N, 2) picture px of each built stone's girdle

ratio: photo over build for each stone, 1.09 when our stone is 8 % small. Both pictures are read the same way at the same
places, so what the reading gets wrong on one side it gets wrong on the other; the camera's own error moves both alike.

Measured on renders of 8 pieces (halo, pave, shared prong, bezel row, lone prong), one renderer for both pictures: true
stones read within 0.2 % of 1; a build 3 % small, seats and lips with it, showed on 66 of 68 stones (ratio over 1.01), per piece
median 1.026 to 1.037. Limits: a gem small inside a seat or lip of full size reads as 1 (the metal's edge is the rim
seen) except in lone claws. A camera of the wrong scale does NOT cancel: check the metal's outline first. nan is "not
checked", never a pass. No pass band yet: no real photo has been tried.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage

REACH = np.linspace(.82, 1.18, 145)          # of the built girdle's radius, where its rim is read
SIZES = np.arange(.84, 1.1601, .004)         # photo over build, tried
SHIFT = .1                                   # of the radius: how far the photo's stone may sit from the built one
ARCS_KEPT = .6                               # the best matching share of the arc: claws and beads do not grow with a stone
MATCH_MIN = .35                              # median correlation under which the photo shows no such rim


def _grey(rgba: np.ndarray) -> np.ndarray:
    alpha = rgba[..., 3:].astype(float) / 255
    return ndimage.gaussian_filter((rgba[..., :3] * alpha + 255 * (1 - alpha)).mean(2), 1.0)


def _edges(grey: np.ndarray, centre: np.ndarray, rays: np.ndarray, size: float) -> np.ndarray:
    """(arcs, reach): how strongly the picture changes along each ray from the centre, each ray's mean taken off."""
    at = centre + rays[:, None, :] * (REACH * size)[None, :, None]
    seen = ndimage.map_coordinates(grey, [at[..., 1], at[..., 0]], order=1, mode='nearest')
    edge = np.abs(np.gradient(seen, axis=1))
    edge -= edge.mean(1, keepdims=True)
    return edge / np.maximum(np.linalg.norm(edge, axis=1, keepdims=True), 1e-9) * (np.ptp(seen, axis=1, keepdims=True) > 12)


def rim_ratios(photo: np.ndarray, build: np.ndarray, girdles) -> np.ndarray:
    """(N,) photo over build of each girdle; nan where the photo shows no rim like the build's."""
    one, ours = _grey(photo), _grey(build)
    out = np.full(len(girdles), np.nan)
    for i, girdle in enumerate(girdles):
        girdle = np.asarray(girdle, float)
        centre = girdle.mean(0)
        rays = girdle - centre
        radius = np.linalg.norm(rays, axis=1).mean()
        built = _edges(ours, centre, rays, 1.0)
        keep = max(1, int(ARCS_KEPT * len(rays)))

        def match(size, shift, built=built, centre=centre, rays=rays, keep=keep):
            return np.sort((built * _edges(one, centre + shift, rays, size)).sum(1))[-keep:]

        steps = np.linspace(-SHIFT, SHIFT, 9) * radius
        _, shift = max((match(s, np.array((x, y))).mean(), (x, y)) for s in SIZES[::5] for x in steps for y in steps)
        fine = np.linspace(-.5, .5, 5) * (steps[1] - steps[0])
        _, shift = max((match(s, np.add(shift, (x, y))).mean(), tuple(np.add(shift, (x, y))))
                       for s in SIZES[::5] for x in fine for y in fine)
        score = np.array([match(s, np.asarray(shift)).mean() for s in SIZES])
        j = int(np.argmax(score))
        if np.median(match(SIZES[j], np.asarray(shift))) < MATCH_MIN or j in (0, len(SIZES) - 1):
            continue
        a, b, c = score[j - 1:j + 2]
        out[i] = SIZES[j] + .5 * (a - c) / min(a - 2 * b + c, -1e-12) * (SIZES[1] - SIZES[0])
    return out
