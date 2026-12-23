"""Cuts a piece out of a photo with a plain background of any brightness.

    uv run python engine/bench/cutout.py photo.jpg cut.png [--overlay check.png] [--level 0.1] [--coloured] [--shadow off]

    res = cut(photo)                    # res.image: RGBA for camera.photo_mask, snap, edges; res.mask: bool
    overlay(photo, res).save(...)       # LOOK at it before fitting anything

The background is fitted as a smooth surface (the frame, then all that the frame reaches without crossing an edge); the
piece is what differs from it. Openings that show the background stay open. A soft shadow (the background's own colour,
darker or a little brighter, no sharp edge) is taken off, a hard one only with --coloured. Refused: a frame that is not plain (table edge,
busy cloth, a hand) and an outline that runs over smooth picture. Use engine/preprocess.py (a matting model) for those.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preprocess

FRAME_FIT = .80        # share of the frame that the smooth background must explain: the piece may cross the rest
FRAME_TOL = .06        # colour distance (RGB 0..1) within which a frame pixel counts as explained
MAX_GRAIN = .03        # typical frame pixel to fitted background: more is texture, not sensor noise
MIN_LEVEL = .05        # nothing closer to the background than this is piece
SEED = 2.0             # a part of the piece must somewhere differ by this many times the level
EDGE = .012            # brightness or colour step per pixel (at 1000 px) that makes an edge
MAX_NO_EDGE = .20      # share of the outline that may run over smooth picture
MAX_GHOST = .05        # and over smooth picture of the background's own colour: a shadow or light, or pale metal
LIT = 1.12             # ground this much brighter than its fit is still ground: a shadow drags the fit down
TINT_LIT, TINT_SHADOW = .12, .25   # coloured=True: hue distance from the background that still counts as it
MAX_SHARE = .80        # of the picture: a "piece" larger than this is a background that was not understood


class NotPlain(ValueError):
    """The photo cannot be cut out by this tool."""


@dataclass
class Cut:
    image: Image.Image                  # RGBA, the photo's own size and pixels
    mask: np.ndarray                    # bool, True on the piece
    info: dict = field(default_factory=dict)


def _terms(x, y) -> list:
    return [x ** i * y ** j for i in range(5) for j in range(5 - i)]


def _fit(a, v, keep, rounds: int = 8):
    """Trimmed least squares: (coefficients, distance of every sample from them, the samples kept)."""
    for _ in range(rounds):
        coef = np.linalg.lstsq(a[keep], v[keep], rcond=None)[0]
        off = np.linalg.norm(v - a @ coef, axis=1)
        keep = off <= np.clip(3 * np.median(off), .02, FRAME_TOL)
    return coef, off, keep


def _edges(rgb: np.ndarray, k: int) -> np.ndarray:
    """Pixels on or beside a sharp step of brightness or colour."""
    soft = ndimage.gaussian_filter(rgb, (.7 * k, .7 * k, 0))
    g = np.sqrt(sum(np.square(np.gradient(soft[..., c])).sum(0) for c in range(3)) / 3)
    return ndimage.maximum_filter(g, 2 * k + 1) > max(EDGE / k, 4 * float(np.median(g)))


def _background(rgb: np.ndarray, edge: np.ndarray) -> tuple[np.ndarray, float, float]:
    """(background HxWx3, share of the frame it explains, grain). A polynomial per channel. The frame says whether the
    background is plain; the fit is then taken from everything the frame reaches without crossing an edge, so that a
    sweep or a spot of light in the middle is followed."""
    h, w = rgb.shape[:2]
    frame = preprocess._border(h, w)
    ys, xs = np.nonzero(frame)
    a, v = np.stack(_terms(xs / w - .5, ys / h - .5), 1), rgb[ys, xs].astype(float)
    start = np.linalg.norm(v - np.median(v, 0), axis=1)
    coef, off, keep = _fit(a, v, start <= np.quantile(start, .6))
    explained, grain = float((off <= FRAME_TOL).mean()), float(np.median(off[keep]))
    gx, gy = (np.arange(w) / w - .5).astype(np.float32), (np.arange(h) / h - .5).astype(np.float32)[:, None]

    def surface(coef):
        return sum(t[..., None] * c for t, c in zip(_terms(gx, gy), coef.astype(np.float32))).astype(np.float32)

    bg = surface(coef)
    smooth = ~edge
    # what the frame reaches, and what the first fit explains (grain in focus is all "edges")
    seen = ndimage.binary_propagation(frame & smooth, mask=smooth) | (np.linalg.norm(rgb - bg, axis=2) <= FRAME_TOL)
    ys, xs = np.nonzero(seen)
    if len(ys) > .2 * h * w:
        step = max(1, len(ys) // 12000)
        ys, xs = ys[::step], xs[::step]
        a2, v2 = np.stack(_terms(xs / w - .5, ys / h - .5), 1), rgb[ys, xs].astype(float)
        bg = surface(_fit(a2, v2, np.ones(len(v2), bool))[0])
    return bg, explained, grain


def _shadow(rgb, bg, k: int) -> tuple[np.ndarray, np.ndarray]:
    """(pixels that look like the background with less light on it, or a little more, those of them with no sharp edge)."""
    lum, blum = rgb.mean(2) + 1e-4, bg.mean(2) + 1e-4
    ratio = lum / blum
    tint = np.linalg.norm(rgb / lum[..., None] - bg / blum[..., None], axis=2)
    gy, gx = np.gradient(ndimage.gaussian_filter(lum, .7 * k))
    edge = ndimage.maximum_filter(np.hypot(gx, gy), 2 * k + 1)
    dimmed = (blum > .3) & (ratio > .3) & (ratio < LIT) & (tint < .12)
    return dimmed, dimmed & (edge < .025 / k)


def cut(photo, level: float | None = None, shadow: bool = True, coloured: bool = False) -> Cut:
    """level: colour distance from the background above which a pixel is piece (default: from the photo's grain).
    Raise it when a glow or reflection comes along, lower it when dim parts of the piece are missing.
    shadow=False keeps darker background-coloured areas (a grey or blackened piece that lost parts).
    coloured=True, for gold or other coloured pieces on a neutral light or mid background: whatever has the
    background's hue is background, however hard-edged (a sharp cast shadow, a glare patch). It also takes off white and
    grey stones, silver and black patina that touch the outline."""
    im = photo if isinstance(photo, Image.Image) else Image.open(photo)
    rgb, alpha = preprocess.load(im)
    if alpha is not None:
        raise ValueError('the photo is cut out already (it has an alpha): use it as it is')
    h, w = rgb.shape[:2]
    k = max(1, round(max(h, w) / 1000))
    edge = _edges(rgb, k)
    bg, explained, grain = _background(rgb, edge)
    if explained < FRAME_FIT or grain > MAX_GRAIN:
        raise NotPlain(f'the background is not plain: a smooth gradient explains {explained:.0%} of the frame (needs '
                       f'{FRAME_FIT:.0%}), grain {grain:.3f} (at most {MAX_GRAIN}). Use engine/preprocess.py, or ask for a '
                       'photo on a plain cloth or paper')
    soft = ndimage.gaussian_filter(rgb, (.6 * k, .6 * k, 0))
    d = np.linalg.norm(soft - bg, axis=2)
    lo = level if level is not None else max(MIN_LEVEL, 6 * grain)
    weak = d > lo
    if shadow:
        # only shadow that the background reaches: a smooth dark face inside the piece's own edges stays
        dimmed, smooth = _shadow(rgb, bg, k)
        shade = smooth & weak & ndimage.binary_propagation(~weak, mask=~weak | smooth)
        # the strip of contact shadow beside the metal's edge, which the edge test leaves out
        if shade.any():
            shade = ndimage.binary_dilation(shade, iterations=4 * k, mask=dimmed | shade)
        weak &= ~shade
    if coloured:
        blum = bg.mean(2) + 1e-4
        ratio = (soft.mean(2) + 1e-4) / blum
        tint = np.linalg.norm(soft / (ratio * blum)[..., None] - bg / blum[..., None], axis=2)
        # darker only: a blown highlight on the metal is neutral too. A dark shadow takes on some of the gold's colour.
        shade = (ratio < 1) & (tint < np.where(ratio < .7, TINT_SHADOW, TINT_LIT))
        weak &= ~(shade & ndimage.binary_propagation(~weak, mask=~weak | shade))
        # a glare patch beside the piece: a part that has none of its colour
        parts_of, n = ndimage.label(weak)
        if n:
            share_coloured = ndimage.mean(tint > TINT_SHADOW, parts_of, np.arange(1, n + 1))
            weak &= np.isin(parts_of, np.nonzero(share_coloured >= .1)[0] + 1)
    lab = ndimage.label(weak)[0]
    strong = np.unique(lab[weak & (d > SEED * lo)])
    mask = np.isin(lab, strong[strong > 0])
    # the rim: a blurred edge and the last of a shadow are under half as far from the background as the metal beside them
    rim = mask & ~ndimage.binary_erosion(mask, iterations=3 * k)
    mask &= ~(rim & (d < .4 * ndimage.maximum_filter(np.where(mask, d, 0), 6 * k + 1)))
    mask = ndimage.binary_opening(mask, iterations=1)
    if mask.sum() < .002 * h * w:
        raise NotPlain('no piece found: nothing differs enough from the background (lower --level, or the contrast is '
                       'too weak)')
    parts = ndimage.label(mask)[1]
    mask = preprocess.clean_mask(mask.astype(np.float32))
    share = float(mask.mean())
    if share > MAX_SHARE:
        raise NotPlain(f'{share:.0%} of the picture differs from the background: the background was not understood')
    line = mask & ~ndimage.binary_erosion(mask)
    no_edge = float((~ndimage.binary_dilation(edge, iterations=2 * k))[line].mean())
    if no_edge > MAX_NO_EDGE:
        raise NotPlain(f'{no_edge:.0%} of the outline runs where the photo has no edge: a spot of light, a glow or a '
                       'shadow was taken for the piece. Try a higher --level, --coloured, or engine/preprocess.py')
    if shadow:
        lum, blum = soft.mean(2) + 1e-4, bg.mean(2) + 1e-4
        own = np.linalg.norm(soft / lum[..., None] - bg / blum[..., None], axis=2) < .12
        ghost = float((~ndimage.binary_dilation(edge, iterations=2 * k) & own)[line].mean())
        if ghost > MAX_GHOST:
            raise NotPlain(f"{ghost:.0%} of the outline is the background's own colour with no edge: a shadow or a spot of "
                           'light that cannot be told from metal. Use engine/preprocess.py, or ask for a photo in even light')
    holes = ndimage.binary_fill_holes(mask) & ~mask
    hl, hn = ndimage.label(holes)
    sizes = ndimage.sum(holes, hl, range(1, hn + 1))
    info = {'level': round(float(lo), 3), 'background': [round(float(c), 2) for c in bg.mean((0, 1))],
            'frame_explained': round(explained, 3), 'grain': round(grain, 4), 'share': round(share, 3),
            'pieces': int(ndimage.label(mask)[1]), 'dropped_specks': int(parts - ndimage.label(mask)[1]),
            'openings': int((sizes > 20 * k * k).sum()), 'outline_without_edge': round(no_edge, 3),
            'touches_frame': bool(mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any())}
    a = ndimage.gaussian_filter(mask.astype(np.float32), .7)
    out = Image.fromarray(np.dstack([rgb, a]).__mul__(255).round().astype(np.uint8), 'RGBA')
    return Cut(out, mask, info)


def overlay(photo, res: Cut, width: int = 1800) -> Image.Image:
    """Left: the photo with the cut's outline (green). Right: what was cut, on magenta. LOOK at both, zoomed."""
    im = photo if isinstance(photo, Image.Image) else Image.open(photo)
    rgb = (preprocess.load(im)[0] * 255).astype(np.uint8)
    line = res.mask & ~ndimage.binary_erosion(res.mask, iterations=max(1, round(max(res.mask.shape) / 900)))
    left = rgb.copy()
    left[line] = (0, 255, 0)
    right = np.where(res.mask[..., None], rgb, np.uint8((255, 0, 255)))
    both = Image.fromarray(np.concatenate([left, right], 1))
    if both.width > width:
        both = both.resize((width, round(both.height * width / both.width)), Image.LANCZOS)
    return both


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('photo')
    ap.add_argument('out', help='cut-out PNG (RGBA)')
    ap.add_argument('--overlay', help='outline check picture (default: <out>_overlay.png)')
    ap.add_argument('--level', type=float)
    ap.add_argument('--shadow', choices=['on', 'off'], default='on')
    ap.add_argument('--coloured', action='store_true', help='gold on neutral grey or white with a hard shadow or glare')
    args = ap.parse_args(argv)
    try:
        res = cut(args.photo, args.level, args.shadow == 'on', args.coloured)
    except ValueError as e:
        print(f'cutout: {e}', file=sys.stderr)
        return 1
    check = args.overlay or str(Path(args.out).with_suffix('')) + '_overlay.png'
    res.image.save(args.out, 'PNG')
    overlay(args.photo, res).save(check)
    print(res.info)
    print(f'LOOK at {check}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
