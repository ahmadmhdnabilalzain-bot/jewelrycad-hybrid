"""Every small stone inside an outline traced on the photo: where it sits and how large it looks, for bench.pave.

DO NOT TRUST `find_stones`: on white metal it found 1 of 32 rendered stones (2 false) and 0 of 43 on two library
pieces. Mark every stone by eye:

    enlarged(rgba, OUTLINE).save('big.png')                            # read the two ends of each long axis off it
    found = marked(rgba, OUTLINE, ends, px_per_mm)                     # pixels, seen_px, range_px, doubt
    over_photo(rgba, found, OUTLINE).save('look.png')                  # LOOK at it before you use it
    at = C.pick(clay, cam, found.pixels)
    coat = Field('coat', (C.patch(clay, cam, OUTLINE),), (1.2, 1.1, 1.0), lay='centres', at=at,
                 seen_mm=found.seen_mm(cam, at))

On coloured gold a stone alone, or one far larger than its neighbours, is found as a patch of another colour that is a
solid ellipse full of facets; on white metal lone stones are not seen.

A stone is a disc, seen as an ellipse where the skin turns away, that stands out from the ring round it. On gold it is less
yellow than the metal; on white metal it is lighter than the dark ground between the stones, or coloured. That contrast is
taken at every place, size and tilt; the size that explains the most of the field is the field's size, then the stones are
chosen the strongest first, none over another, each near the size of its neighbours. Beads drop out by their size, and a
polished ball as large as a stone by having no facets.

Where the outline shows no such field (fretwork, engraving, burnt-out white on white, too few pixels per stone) nothing comes back and `why` starts "none found, look yourself" and says what was measured: that is never a
finding that the piece has no stones. Trace the outline on the metal round the stones: ground beyond it is not read.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numba as nb
import numpy as np
import seats
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.fft import irfft2, next_fast_len, rfft2
from scipy.optimize import least_squares
from scipy.spatial import ConvexHull, cKDTree
from shapely import contains_xy
from shapely.geometry import Polygon
from skimage import color

from .camera import Camera

LEAST_PX = 15.0              # across a stone: sharp photos made smaller kept their stones to here, under it whole fields go
SEARCH_PX = 10.0             # smaller sizes are looked for too, so that such a field is refused and not misread
STEP = 1.12                  # from one size looked for to the next
KERNEL_PX = 20.0             # the photo is scaled until the stone looked for is this wide
TILTS = (1.0, 0.8, 0.62)     # short over long axis: skin turned 0, 37 and 52 degrees from the viewer
TURNS = 6                    # directions of the long axis
INSIDE = 0.95                # of the stone's radius: what counts as stone
RING = (1.03, 1.4)           # of the radius: the ring round it
DISC_SEEN = 0.88             # least share of a stone inside the outline
RING_SEEN = 0.45             # least share of that ring inside the outline
LEAST_CONTRAST = 3.0         # Lab units between a stone and its ring
WARM = 12.0                  # Lab chroma of the metal: above it is gold, and colour alone tells the stones
RICH = 48.0                  # chroma of the yellow gold the contrasts here were set on; paler gold is read relative to it
METAL_SHARE = 70             # percentile of yellowness above which a pixel is taken for metal
SIZE_SPREAD = 0.2            # of log size, while the field's own size is looked for
NEAR_SPREAD = 0.25           # of log size, between a stone and its neighbours
TOUCH = 0.92                 # two stones nearer than this x their radii lie over one another
FAINT = 0.35                 # a stone fainter than this share of the field's clear ones is none
NEARLY = 0.6                 # see `_field_size`
AS_CLEAR = 0.9               # a stone against its facets stands out more; a disc over a row and its gold, 0.8 of it
CLUMP = 4.0                  # stones under SEARCH_PX can run together into discs up to this x SEARCH_PX
TINY = 1.3                   # and explain this many times more than those discs; facets of true stones 0.9 and less
PATCH_PX = 20.0              # across the patch of one stone seen by its colour; claw beads and glints are smaller
SOLID, FILL = 0.87, 0.93     # share of its hull, and of the ellipse of its moments, that a stone's patch fills
ROUGH, ROUGH_SHARE = 3.0, 0.25   # facets: share of pixels this many Lab units off their surroundings; glints under 0.16
METAL_IN = 0.1               # share of metal inside a patch: more, and it is several stones with beads between them
WEAK = 0.85                  # median confidence under which the finds are facets or claws: real fields 0.94 and up,
                             # a large stone's facets 0.75, empty claws 0.67 (TODO: set on those two photos)
CLEAR = 48.0                 # fields of stones explain 56 and more, fretwork, engraving and white on white 41 and less
FACETED = 4.0                # Lab units
LEAST_STONES = 3             # one disc over a whole blurred field stands out too
LEAST_SURE = 0.3             # a confidence under this is not given out
ROUNDS = 4
SECTORS = 12                 # the ring round a stone is judged in this many parts
ANGLES = 4 * SECTORS


@dataclass(frozen=True)
class Found:
    """pixels: (n, 2) centres, x right and y down as clay.pick takes them. seen_px: the long axis of each, which is the
    stone's diameter however the skin is turned; upto_px: the same read from the arc that shows, larger where claws or a
    tilt hide part of it (the true size lies between, so neither is an order's size). confidence: 0 to 1. why: what was
    found, or why nothing was."""
    pixels: np.ndarray
    seen_px: np.ndarray
    confidence: np.ndarray
    why: str
    upto_px: np.ndarray | None = None          # set by find_stones; None on a Found put together by a caller
    doubt: str = ''                            # hand marks: the two measures differ, for the order's questions and the sheet
    unsure: np.ndarray | None = None           # hand marks: which of the sizes are uncertain
    range_px: np.ndarray | None = None         # hand marks: (n, 2) the least and most that the measures say
    buy: str = ''                              # hand marks: the line of stones to buy, for the spec sheet
    ask: str = ''                              # what the photo cannot say, for the agent to decide and write down
    ceiling_only: bool = False                 # each size may be far over the stone's: seen_mm gives no number

    def seen_mm(self, cam: Camera, at: np.ndarray) -> np.ndarray:
        """The diameters in mm. at: the same stones on the clay, from clay.pick."""
        if not len(self.pixels):
            raise ValueError(f'stones_on_photo.seen_mm: 0 stones, {self.why}')
        if len(at) != len(self.pixels):
            raise ValueError(f'stones_on_photo.seen_mm: {len(at)} places for {len(self.pixels)} stones')
        mm = (cam.dist - cam.project(at)[1]) / cam.focal
        if self.ceiling_only:
            raise ValueError(f'stones_on_photo.seen_mm: rim not certain, so no single size: at most '
                             f'{np.round(self.upto_px * mm, 2).tolist()} mm. Take the size from the order')
        return self.seen_px * mm


# ---------------------------------------------------------------- what is looked at

@dataclass(frozen=True)
class _View:
    """The photo round the outline. corner: photo pixel of the arrays' first corner."""
    corner: np.ndarray
    light: np.ndarray        # Lab lightness
    maps: tuple              # where a stone is a high place: its colour off the metal's, and on white metal its lightness
    inside: np.ndarray
    stretch: float           # by how much the colour of pale gold was multiplied; 1 otherwise
    gold: np.ndarray | None  # on coloured metal, the pixels of another colour: stones and their shine


def _checked(rgba, outline_px) -> tuple[np.ndarray, Polygon]:
    a = np.asarray(rgba)
    if a.ndim != 3 or a.shape[2] not in (3, 4) or a.dtype != np.uint8:
        raise ValueError(f'stones_on_photo: a photo of shape {a.shape} and type {a.dtype}, give height x width x 3 or 4 '
                         'of uint8')
    corners = np.asarray(outline_px, float)
    if corners.ndim != 2 or corners.shape[1] != 2 or len(corners) < 3:
        raise ValueError(f'stones_on_photo: an outline of shape {corners.shape}, give 3 or more (x, y) corners')
    poly = Polygon(corners)
    if not poly.is_valid:
        raise ValueError(f'stones_on_photo: the outline of {len(corners)} corners crosses itself: trace them in order, once '
                         'round')
    x0, y0, x1, y1 = poly.bounds
    if x0 < 0 or y0 < 0 or x1 > a.shape[1] or y1 > a.shape[0]:
        raise ValueError(f'stones_on_photo: the outline runs from ({x0:.0f}, {y0:.0f}) to ({x1:.0f}, {y1:.0f}), outside the '
                         f'photo of {a.shape[1]} x {a.shape[0]} px')
    return a, poly


def _view(a: np.ndarray, poly: Polygon) -> _View:
    x0, y0, x1, y1 = poly.bounds
    x0, y0, x1, y1 = int(x0), int(y0), int(np.ceil(x1)), int(np.ceil(y1))
    crop = a[y0:y1, x0:x1]
    x, y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
    inside = contains_xy(poly, x, y)
    if a.shape[2] == 4:
        inside &= crop[..., 3] > 127                               # cut-out ground shows through fretwork
    if inside.sum() < SEARCH_PX ** 2:
        raise ValueError(f'stones_on_photo: {inside.sum()} px of the piece inside the outline, too few for one stone')
    lab = color.rgb2lab(crop[..., :3])
    ab = ndimage.gaussian_filter(lab[..., 1:], (1.5, 1.5, 0))      # colour is stored coarser than light in a JPEG
    yellow = ab[..., 1]
    metal = np.median(ab[inside & (yellow >= np.percentile(yellow[inside], METAL_SHARE))], axis=0)
    off = np.linalg.norm(ab - metal, axis=-1)
    chroma = np.hypot(*metal)
    stretch, gold = 1.0, None
    if chroma > WARM:                              # a clear stone stands out from gold by the gold's own colour
        stretch = max(RICH / chroma, 1.0)
        maps = (off * stretch,)
        gold = ndimage.binary_opening(inside & (off > .5 * chroma), iterations=2)
    else:
        maps = (off, lab[..., 0])
    return _View(np.array([x0, y0], float), lab[..., 0], maps, inside, stretch, gold)


# ---------------------------------------------------------------- the ring and disc response
# A candidate is a row (x, y, radius, short over long axis, turn of the long axis, contrast), pixels of the view.

def _kernels(diameter: float) -> list[tuple[float, float, np.ndarray, np.ndarray]]:
    """(short over long, turn, disc, ring) for every tilt; each kernel sums to 1."""
    r, fine = diameter / 2, 4
    n = int(np.ceil(r * RING[1])) + 1
    q = (np.arange((2 * n + 1) * fine) + .5) / fine - n - .5
    x, y = np.meshgrid(q, q)
    out = []
    for short in TILTS:
        for turn in np.arange(TURNS if short < 1 else 1) * np.pi / TURNS:
            u, v = x * np.cos(turn) + y * np.sin(turn), y * np.cos(turn) - x * np.sin(turn)

            def within(grow, u=u, v=v, short=short):               # an ellipse, `grow` px larger all round
                return np.hypot(u / (r + grow), v / (r * short + grow)) < 1

            disc = np.hypot(u / r, v / (r * short)) < INSIDE
            ring = within(r * (RING[1] - 1)) & ~within(r * (RING[0] - 1))
            disc, ring = (k.astype(float).reshape(2 * n + 1, fine, 2 * n + 1, fine).mean((1, 3)) for k in (disc, ring))
            out.append((short, turn, disc / disc.sum(), ring / ring.sum()))
    return out


def _candidates(stone: np.ndarray, inside: np.ndarray, sizes: np.ndarray) -> np.ndarray:
    """Every place, size and tilt at which a disc stands out from its ring more than anywhere beside it."""
    middle, found = stone[inside].mean(), []
    for size in sizes:
        zoom = min(1.0, KERNEL_PX / size)
        blur = .5 * (1 / zoom - 1)
        seen, level = (ndimage.zoom(ndimage.gaussian_filter(k, blur) if blur else k, zoom, order=1, grid_mode=True,
                                    mode='nearest') for k in (inside.astype(float), (stone - middle) * inside))
        kernels = _kernels(size * zoom)
        n = kernels[0][2].shape[0]
        shape = [next_fast_len(k + n, True) for k in seen.shape]
        wave = {name: rfft2(k, shape) for name, k in (('seen', seen), ('level', level))}

        def over(name, k, shape=shape, wave=wave, n=n, size_out=seen.shape):    # the mean under a kernel, times its cover
            full = irfft2(wave[name] * k, shape)
            return np.roll(full, (n // 2, n // 2), (0, 1))[:size_out[0], :size_out[1]]

        for short, turn, disc, ring in kernels:
            disc, ring = (np.conj(rfft2(k, shape)) for k in (disc, ring))
            a, b = over('seen', disc), over('seen', ring)
            fits = (a > DISC_SEEN) & (b > RING_SEEN)
            c = np.where(fits, over('level', disc) / np.maximum(a, DISC_SEEN)
                         - over('level', ring) / np.maximum(b, RING_SEEN), 0)
            i, j = np.nonzero((c > LEAST_CONTRAST) & (c == ndimage.maximum_filter(c, 5)))
            one = np.ones(len(i))
            found.append(np.stack([(j + .5) * stone.shape[1] / seen.shape[1], (i + .5) * stone.shape[0] / seen.shape[0],
                                   one * size / 2, one * short, one * turn, c[i, j]], 1))
    return np.vstack(found)


def _seen_on_maps(view: _View, sizes: np.ndarray) -> np.ndarray:
    """The candidates of every map, with the map's number as their last column."""
    return np.vstack([np.insert(_candidates(m, view.inside, sizes), 6, k, axis=1) for k, m in enumerate(view.maps)])


@nb.njit(cache=True)
def _reach(e, angle):
    """From the middle of an ellipse to its rim."""
    return e[2] * e[3] / np.sqrt((e[3] * np.cos(angle - e[4])) ** 2 + np.sin(angle - e[4]) ** 2)


@nb.njit(cache=True)
def _over(a, b):
    """Whether two ellipses lie over one another."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    far = np.hypot(dx, dy)
    if far > TOUCH * (a[2] + b[2]):
        return False
    angle = np.arctan2(dy, dx)
    return far < TOUCH * (_reach(a, angle) + _reach(b, angle))


@nb.njit(cache=True)
def _apart(c, order):
    """The candidates in this order, without those that lie over one taken before."""
    taken = []
    for i in order:
        free = True
        for j in taken:
            if _over(c[i], c[j]):
                free = False
                break
        if free:
            taken.append(i)
    return np.array(taken, dtype=np.int64)


@nb.njit(cache=True)
def _swapped(c, gain, taken):
    """`taken` with every candidate put in that gains more than all those it lies over: the pieces of one large stone,
    whose facets look like small ones, give way to it."""
    taken = list(taken)
    for i in np.argsort(-gain):
        under = [j for j in taken if _over(c[i], c[j])]
        lost = 0.0
        for j in under:
            lost += gain[j]
        if gain[i] > lost and i not in taken:
            taken = [j for j in taken if j not in under]
            taken.append(i)
    return np.array(taken, dtype=np.int64)


@nb.njit(cache=True)
def _rim(stone, inside, e, sectors):
    """Contrast of one ellipse, read straight from the map; `sectors` gets the contrast on each side of it."""
    inner = np.array((.2, .4, .55, .67, .77, .86, .94))
    outer = np.array((1.06, 1.13, 1.2, 1.27, 1.34))
    disc, weight, ring, n = 0.0, 0.0, 0.0, 0
    level, count = np.zeros(SECTORS), np.zeros(SECTORS)
    ct, st = np.cos(e[4]), np.sin(e[4])
    h, w = stone.shape
    for k in range(ANGLES):
        a = 2 * np.pi * k / ANGLES
        u, v = e[2] * np.cos(a), e[2] * e[3] * np.sin(a)
        for q in inner:
            x, y = int(np.floor(e[0] + q * (u * ct - v * st))), int(np.floor(e[1] + q * (u * st + v * ct)))
            if 0 <= x < w and 0 <= y < h and inside[y, x]:
                disc += q * stone[y, x]
                weight += q
        for q in outer:
            x, y = int(np.floor(e[0] + q * (u * ct - v * st))), int(np.floor(e[1] + q * (u * st + v * ct)))
            if 0 <= x < w and 0 <= y < h and inside[y, x]:
                ring += stone[y, x]
                n += 1
                level[k * SECTORS // ANGLES] += stone[y, x]
                count[k * SECTORS // ANGLES] += 1
    if n < RING_SEEN * len(outer) * ANGLES or weight < DISC_SEEN * inner.sum() * ANGLES:
        sectors[:] = np.nan
        return 0.0
    disc /= weight
    for k in range(SECTORS):
        sectors[k] = disc - level[k] / count[k] if count[k] > 0 else np.nan
    return disc - ring / n


@nb.njit(cache=True)
def _refined(stone, inside, found):
    """Each ellipse moved, sized, tilted and turned in ever smaller steps to where its contrast is highest."""
    out, waste = found.copy(), np.zeros(SECTORS)
    for m in range(len(out)):
        e, r = out[m], found[m, 2]
        step = np.array((.08 * r, .08 * r, .08 * r, .08, .25))
        best = _rim(stone, inside, e, waste)
        while step[0] > .01 * r:
            better = False
            for i in range(5):
                for sign in (-1.0, 1.0):
                    old = e[i]
                    e[i] += sign * step[i]
                    good = (.5 <= e[3] <= 1 and .75 * r <= e[2] <= 1.3 * r
                            and np.hypot(e[0] - found[m, 0], e[1] - found[m, 1]) <= .3 * r)
                    c = _rim(stone, inside, e, waste) if good else -np.inf
                    if c > best + 1e-6:
                        best, better = c, True
                    else:
                        e[i] = old
            if not better:
                step /= 2
        e[5] = best
    return out


# ---------------------------------------------------------------- which of them are the stones

def _near(size_px: np.ndarray, wanted_px, spread: float) -> np.ndarray:
    return np.exp(-.5 * (np.log(size_px / wanted_px) / spread) ** 2)


def _explained(view: _View, c: np.ndarray, sizes: np.ndarray) -> np.ndarray:
    """(how much of the field stones of about each size explain: contrast squared, averaged over the outline; the
    typical contrast of those discs: half of what they explain is by stronger ones)."""
    out, contrast = np.zeros(len(sizes)), np.zeros(len(sizes))
    for k, size in enumerate(sizes):
        score = c[:, 5] * _near(2 * c[:, 2], size, SIZE_SPREAD)
        some = score > .1 * LEAST_CONTRAST
        laid = c[some][_apart(c[some], np.argsort(-score[some]))]
        by = np.pi * laid[:, 2] ** 2 * laid[:, 3] * laid[:, 5] ** 2
        out[k] = by.sum() / view.inside.sum()
        if len(laid):
            order = np.argsort(laid[:, 5])
            contrast[k] = laid[order, 5][np.searchsorted(np.cumsum(by[order]), by.sum() / 2)]
    return out, contrast


def _field_size(sizes: np.ndarray, explained: np.ndarray, contrast: np.ndarray) -> int:
    """Which size is the field's: the one that explains the most. Facets and beads are small discs too, so a size at least
    twice as large that explains nearly as much, with discs as clear, is the stones'."""
    best = int(explained.argmax())
    while (larger := np.flatnonzero((sizes >= 2 * sizes[best]) & (explained >= NEARLY * explained[best])
                                   & (contrast >= AS_CLEAR * contrast[best]))).size:
        best = larger[explained[larger].argmax()]
    return best


def _neighbours_size(c: np.ndarray, laid: np.ndarray) -> np.ndarray:
    """The size each candidate should have beside the stones laid so far: their sizes change slowly over a field."""
    size = 2 * laid[:, 2]
    usual = np.median(size)
    far, i = cKDTree(laid[:, :2]).query(c[:, :2], k=min(6, len(laid)))
    far, i = far.reshape(len(c), -1), i.reshape(len(c), -1)
    weight = np.exp(-.5 * (far / (2.5 * usual)) ** 2) * (far > .3 * usual)         # not the stone itself
    return np.exp(((weight * np.log(size[i])).sum(1) + np.log(usual)) / (weight.sum(1) + 1))


def _laid(c: np.ndarray, wanted_px) -> np.ndarray:
    """The strongest candidates near the wanted size, none over another, the faint ones left out."""
    score = c[:, 5] * _near(2 * c[:, 2], wanted_px, NEAR_SPREAD)
    some = score > .5 * LEAST_CONTRAST
    c, score = c[some], score[some]
    explains = c[:, 2] ** 2 * c[:, 3] * score ** 2
    taken = _swapped(c, explains, _apart(c, np.argsort(-score * c[:, 2] ** .25)))
    return c[taken][score[taken] > FAINT * np.percentile(score[taken], 80)]


def _polished(view: _View, c: np.ndarray) -> np.ndarray:
    """Each stone fitted to the map it was seen on; those that do not hold up at full size are dropped."""
    out = c.copy()
    for k, stone in enumerate(view.maps):
        here = c[:, 6] == k
        out[here] = _refined(ndimage.gaussian_filter(stone, .6), view.inside, c[here])
    return out[out[:, 5] > LEAST_CONTRAST]


def _settled(view: _View, c: np.ndarray, size_px: float) -> np.ndarray:
    """The stones of a field of about this size, each round nearer to the size of its neighbours."""
    laid = _laid(c, size_px)
    for _ in range(ROUNDS):
        laid = _laid(c, _neighbours_size(c, _polished(view, laid)))
    return _polished(view, laid)


def _facets(view: _View, c: np.ndarray) -> np.ndarray:
    """How much the light jumps from place to place inside each stone; a polished ball's is smooth."""
    angle = np.arange(ANGLES) * 2 * np.pi / ANGLES
    share = np.array([.2, .35, .5, .62, .74, .84])[:, None]
    out = np.empty(len(c))
    for k, (x, y, r, short, turn) in enumerate(c[:, :5]):
        u, v = r * share * np.cos(angle), r * short * share * np.sin(angle)
        px = [y + u * np.sin(turn) + v * np.cos(turn) - .5, x + u * np.cos(turn) - v * np.sin(turn) - .5]
        light = ndimage.map_coordinates(view.light, px, order=1, mode='nearest')
        out[k] = np.abs(light - np.roll(light, 3, axis=1)).mean()
    return out


def _confidence(view: _View, c: np.ndarray) -> np.ndarray:
    """1 where a stone stands out on every side, as clearly as the field's others, near its neighbours' size, faceted."""
    sides, one = np.empty(len(c)), np.empty(SECTORS)
    for k, e in enumerate(c):
        _rim(view.maps[int(e[6])], view.inside, e, one)
        sides[k] = (one[np.isfinite(one)] > 0).mean()
    facets = _facets(view, c)
    return (sides * np.clip(c[:, 5] / (.7 * np.median(c[:, 5])), 0, 1) * np.clip(facets / (.6 * np.median(facets)), 0, 1)
            * _near(2 * c[:, 2], _neighbours_size(c, c), 2 * NEAR_SPREAD))


# ---------------------------------------------------------------- stones seen as patches of another colour, on gold

@dataclass(frozen=True)
class _Patch:
    at: np.ndarray           # in the view's pixels
    across: float            # the widest span: the girdle's long axis, read from the arc that shows
    moments: float           # the long axis of the ellipse with the same spread


def _span(mask: np.ndarray) -> tuple[float, float]:
    """(widest span of the mask, share of its convex hull that it fills)."""
    y, x = np.nonzero(mask)
    pts = np.stack([x, y], 1).astype(float)
    hull = ConvexHull(pts)
    turn = np.linspace(0, np.pi, 180, endpoint=False)
    along = pts[hull.vertices] @ np.stack([np.cos(turn), np.sin(turn)])
    return float(np.ptp(along, axis=0).max()) + 1, float(mask.sum() / hull.volume)


def _lone(view: _View) -> tuple[list[_Patch], int]:
    """(patches that can each only be one stone: another colour than the gold, a solid ellipse, full of facets;
    how many faceted patches there are of any shape)."""
    if view.gold is None:
        return [], 0
    label, _ = ndimage.label(view.gold)
    rough = np.abs(view.light - ndimage.gaussian_filter(view.light, 1.5)) > ROUGH
    out, faceted = [], []
    for i, box in enumerate(ndimage.find_objects(label), 1):
        here = label[box] == i
        if here.sum() < PATCH_PX ** 2 / 2 or min(here.shape) < 3:
            continue
        whole = ndimage.binary_fill_holes(here)
        y, x = np.nonzero(whole)
        low, high = np.sqrt(np.linalg.eigvalsh(np.cov(np.stack([x, y]))))
        across, solid = _span(whole)
        core = ndimage.binary_erosion(np.pad(whole, 1), iterations=max(int(across / 20), 2))[1:-1, 1:-1]
        if across < PATCH_PX or not core.any() or rough[box][core].mean() < ROUGH_SHARE:
            continue
        faceted.append(across)
        if (low < .5 * high or solid < SOLID or whole.sum() / (4 * np.pi * low * high) < FILL
                or 1 - here.sum() / whole.sum() > METAL_IN):
            continue
        out.append(_Patch(np.array([x.mean() + box[1].start + .5, y.mean() + box[0].start + .5]), across, float(4 * high)))
    largest = max((p.across for p in out), default=0.0)
    return out, sum(across > .5 * largest for across in faceted)      # specks beside a stone are not company


def _alone(view: _View, patches: list[_Patch]) -> Found:
    size = np.array([min(p.across, p.moments) for p in patches])
    upto = np.array([p.across for p in patches])
    return Found(np.array([p.at for p in patches]) + view.corner, size, np.full(len(patches), .8),
                 f'{len(patches)} stones alone, seen by their colour; rim not certain: a white metal rim is read as part of '
                 'the stone, so each size is at most what is read' + _range(size, upto), upto, ceiling_only=True)


def _range(seen: np.ndarray, upto: np.ndarray) -> str:
    """Said when the two readings of the sizes part: the order's size lies between them, not at either for sure."""
    low, high = float(np.median(seen)), float(np.median(upto))
    return f'; sizes read {low:.0f} px, up to {high:.0f} px by the arc that shows' if high > 1.05 * low else ''


def _girdle(mask: np.ndarray) -> float:
    """The long axis of the ellipse through the arc that shows. The hull's corners lie on the stone's rim; the notches
    claws cut are bridged by straight sides, which have none. The widest span if no ellipse fits them well."""
    y, x = np.nonzero(mask ^ ndimage.binary_erosion(mask))
    pts = np.stack([x, y], 1).astype(float)
    across = _span(mask)[0]
    rim = pts[ConvexHull(pts).vertices]
    if len(rim) < 6:
        return across

    def off(e):                                        # distance of each corner from the ellipse (x, y, a, b, turn)
        u, v = rim[:, 0] - e[0], rim[:, 1] - e[1]
        u, v = u * np.cos(e[4]) + v * np.sin(e[4]), v * np.cos(e[4]) - u * np.sin(e[4])
        return (np.hypot(u / e[2], v / e[3]) - 1) * np.sqrt(abs(e[2] * e[3]))

    best = min((least_squares(off, (*rim.mean(0), across / 2, across / 3, turn), loss='soft_l1',
                              bounds=((-np.inf, -np.inf, 2, 2, -np.inf), (np.inf, np.inf, across, across, np.inf)))
                for turn in (0.0, np.pi / 2)), key=lambda fit: fit.cost)
    long = 2 * max(best.x[2:4]) + 1
    return float(long) if across <= long <= 1.3 * across else across


def _shown(view: _View, at: np.ndarray, seen: np.ndarray) -> np.ndarray:
    """Each stone's long axis from all of it that shows: a disc laid on a tilted stone under claws sits inside it."""
    if view.gold is None:
        return seen
    y, x = np.nonzero(view.gold)
    far, mine = cKDTree(at - view.corner).query(np.stack([x + .5, y + .5], 1))
    out = seen.copy()
    for k in range(len(at)):
        take = (mine == k) & (far < .75 * seen[k])
        patch = np.zeros(view.gold.shape, bool)
        patch[y[take], x[take]] = True
        label, n = ndimage.label(patch)
        if not n:
            continue
        across = _girdle(label == 1 + np.argmax(ndimage.sum_labels(patch, label, range(1, n + 1))))
        out[k] = max(out[k], across)                   # never past 1.5 x the disc: the patch is cut off there
    return out


def _with_lone(view: _View, found: Found) -> Found:
    """The field's stones, and the lone ones beside them or in place of the facets taken for stones."""
    patches, faceted = _lone(view)
    if not len(found.pixels):                          # one or two stones: nothing else faceted may lie in the outline
        return _alone(view, patches) if patches and faceted <= 2 else found
    usual, usual_upto = np.median(found.seen_px), np.median(found.upto_px)
    keep, at, seen, upto, sure = np.ones(len(found.pixels), bool), [], [], [], []
    for p in patches:
        under = np.linalg.norm(found.pixels - view.corner - p.at, axis=1) < p.moments / 2
        size = min(p.across, p.moments)
        if under.sum() == 1:                                       # the field has this stone already
            continue
        if under.any() and size < 1.2 * np.median(found.seen_px[under]):
            continue
        keep &= ~under
        hidden = not under.any() and p.across < .8 * usual         # metal over it: it takes its neighbours' size
        at.append(p.at + view.corner)
        seen.append(usual if hidden else size)
        upto.append(usual_upto if hidden else p.across)
        sure.append(.5 if hidden else .8)
    if not at:
        return found
    seen, upto = np.r_[found.seen_px[keep], seen], np.r_[found.upto_px[keep], upto]
    return Found(np.vstack([found.pixels[keep], at]), seen, np.r_[found.confidence[keep], sure],
                 f'{len(seen)} stones, {len(at)} of them added from patches of their colour (rim not certain for those)'
                 + _range(seen, upto), upto)


def _nothing(why: str) -> Found:
    """The reader failing is not the photo having no stones, and the words must not say it is."""
    return Found(np.zeros((0, 2)), np.zeros(0), np.zeros(0), f'none found, look yourself: {why}', np.zeros(0))


def _field(view: _View) -> Found:
    widest = min(2 * ndimage.distance_transform_edt(np.pad(view.inside, 1)).max(),
                 np.sqrt(4 * view.inside.sum() / (np.pi * LEAST_STONES)))
    sizes = SEARCH_PX * STEP ** np.arange(max(int(np.log(widest / SEARCH_PX) / np.log(STEP)) + 1, 1))
    c = _seen_on_maps(view, sizes)
    if not len(c):
        return _nothing(f'no disc stands {LEAST_CONTRAST} Lab units out from its ring anywhere in the outline')
    explained, contrast = _explained(view, c, sizes)
    best = _field_size(sizes, explained, contrast)
    size, clear = sizes[best], explained[best]
    # The stretch lifts reflections with the stones, so the bar rises with it. TODO: set on 9 public photos, where on pale
    # gold fields of stones explain 230 and more and bare polished metal 81 and less.
    bar = CLEAR * view.stretch
    if clear < bar:
        return _nothing(f'the best discs, {size:.0f} px wide, explain {clear:.0f} of the {bar:.0f} a field of stones '
                        'shows; stones that look like the metal are not seen')
    if size < CLUMP * SEARCH_PX:
        tiny = SEARCH_PX / STEP ** np.arange(1, 7)
        below = _explained(view, _seen_on_maps(view, tiny), tiny)[0]
        if below.max() > TINY * clear:
            return _nothing(f'{tiny[below.argmax()]:.0f} px per stone, {LEAST_PX:.0f} are needed: take a larger photo')
    laid = _settled(view, c, size)
    seen = float(np.median(2 * laid[:, 2]))
    if seen < LEAST_PX:
        return _nothing(f'{seen:.1f} px per stone, {LEAST_PX:.0f} are needed: take a larger photo')
    if len(laid) < LEAST_STONES:
        return _nothing(f'{len(laid)} discs of {seen:.0f} px, a field has {LEAST_STONES} stones or more: the outline holds '
                        'no field, or its stones are too small to be told apart')
    facets = float(np.median(_facets(view, laid)))
    if facets < FACETED:
        return replace(_nothing(f'the light inside the discs changes by {facets:.1f} Lab units, facets show '
                                f'{FACETED:.0f}: polished beads or stones? The photo (or its blur) does not say'),
                       ask='polished beads or stones?')
    sure = _confidence(view, laid)
    order = np.argsort(-sure)
    order = order[sure[order] >= LEAST_SURE]
    laid, sure = laid[order], sure[order]
    if np.median(sure) < WEAK:
        return _nothing(f'{len(laid)} poor matches, as the facets of one large stone or empty claws give')
    at = laid[:, :2] + view.corner
    disc = 2 * laid[:, 2]
    upto = _shown(view, at, disc)
    rim = '; rim not certain: white metal beside a stone can read as part of it' if view.gold is None else ''
    return Found(at, disc, sure, f'{len(laid)} stones of about {seen:.0f} px, clearness {clear:.0f}' + _range(disc, upto) + rim,
                 upto)


def find_stones(rgba: np.ndarray, outline_px) -> Found:
    """The stones inside an outline. rgba: the photo at its full size, uint8, with its cut-out alpha if it has one.
    outline_px: (x, y) corners in order, on the metal round the stones. A wrong outline raises; a field that cannot be
    trusted comes back empty with the reason in `why`."""
    view = _view(*_checked(rgba, outline_px))
    return _with_lone(view, _field(view))


# ---------------------------------------------------------------- stones marked by hand

BIG_PX = 1600                # long side of the enlarged view a person marks on


def enlarged(rgba: np.ndarray, outline_px) -> Image.Image:
    """The photo round the outline blown up, with a grid labelled in the photo's own pixels, to read the two ends of
    each stone's long axis off for `marked`."""
    a, poly = _checked(rgba, outline_px)
    x0, y0, x1, y1 = (int(v) for v in (*np.floor(poly.bounds[:2]), *np.ceil(poly.bounds[2:])))
    scale = BIG_PX / max(x1 - x0, y1 - y0)
    im = Image.fromarray(a[y0:y1, x0:x1, :3]).resize((round((x1 - x0) * scale), round((y1 - y0) * scale)), Image.BICUBIC)
    draw = ImageDraw.Draw(im)
    step = min((s for s in (5, 10, 20, 50, 100, 200, 500) if s * scale >= 100), default=1000)
    for x in range((x0 // step + 1) * step, x1, step):
        draw.line([((x - x0) * scale, 0), ((x - x0) * scale, im.height)], fill=(60, 140, 255))
        draw.text(((x - x0) * scale + 3, 3), str(x), fill=(0, 0, 0))
    for y in range((y0 // step + 1) * step, y1, step):
        draw.line([(0, (y - y0) * scale), (im.width, (y - y0) * scale)], fill=(60, 140, 255))
        draw.text((3, (y - y0) * scale + 3), str(y), fill=(0, 0, 0))
    return im


GIRDLE_GAP_MM = (seats.RULES['pave_gap'] + 0.10) / 2       # pave 0.05, cast in place 0.10 (CIP-029/030)
PITCH_SURE_MM = 0.075      # what the pitch cannot say: 0.025 of the gap, and 0.05 of the two marked middles
COVERING = ('prong', 'shared_prong', 'bead', 'pave', 'bezel')      # each stands over the girdle it holds
# True size over marked size by setting, stones MIN_PX across and more: where each piece's own median stayed within 4 %
# (prong: 9 rendered pieces, 0.96 to 1.01; shared_prong: 3, 0.98 to 1.00), widened by the 3 % a stone varies within a
# piece and 2 % for so few pieces. bezel (0.96 to 1.21) and pave (0.89 to 1.02) were not steady and take ESTIMATE.
# TODO: renders only; measure again when photos with known stone sizes are marked
CALIBRATED = {'prong': (.91, 1.06), 'shared_prong': (.93, 1.05)}
MIN_PX = 100            # under it errors reached 41 % on phone-like renders
# True over marked for any setting and size: the narrowest span with 97 of 100 of 229 blind marks on renders (223 inside;
# the worst mark was 1.7 times short). It goes with an estimated size, which is never a measured one
ESTIMATE = (.784, 1.222)
AGREE = 1.08               # two measures of one stone further apart than this: its size is uncertain


def closer(across_px: float, px_per_mm: float, width_px: int) -> str:
    """What to ask of a customer whose stone is `across_px` wide in a photo `width_px` wide: MIN_PX are needed."""
    if across_px >= MIN_PX:
        raise ValueError(f'stones_on_photo.closer: the stone is {across_px:.0f} px across, {MIN_PX} px are enough')
    frame = np.floor(width_px * (across_px / px_per_mm) / MIN_PX)
    times = np.ceil(10 * MIN_PX / across_px) / 10
    return f'send a closer photo ({times:.1f} times closer: the whole frame at most {frame:.0f} mm wide)'


def _mm(x: float) -> str:
    return f'{x:.2f}'.removesuffix('0')


def _checked_size(edge: np.ndarray, px_per_mm: float, table, claws, places, setting) -> tuple[np.ndarray, str, np.ndarray, np.ndarray, str]:
    """Each hand-marked size, and a range only where the error has been measured (CALIBRATED). The pitch to the neighbours
    in a row, the table facet and the claw tips are second measures: where all agree a melee size that close replaces the
    mark, and where one disagrees the photo is not one the error was measured on, so no range. A flagged stone takes the
    sold size nearest the marks of those like it, called chosen by us. Returns the sizes in px, the question for the customer, which are uncertain, the ranges in px (nan: not readable)
    and the line of stones to buy."""
    sizes, flags, span = edge.copy(), np.zeros(len(edge), bool), np.full((len(edge), 2), np.nan)
    for i in range(len(edge)):
        far = np.linalg.norm(places - places[i], axis=1) * px_per_mm
        like = (np.maximum(edge, edge[i]) < 1.3 * np.minimum(edge, edge[i])) & (far < 1.5 * np.maximum(edge, edge[i]))
        like[i] = False
        marked_mm = edge[i] / px_per_mm
        values, off = [marked_mm], []                     # (mm) every measure; off: does each second one disagree
        # neighbours need not touch, so a longer pitch says nothing; a tilt shortens it, so the longer of two counts
        pitch = np.sort(far[like])[:2].max() / px_per_mm - GIRDLE_GAP_MM if like.any() else np.inf
        if pitch <= marked_mm + PITCH_SURE_MM:
            values.append(pitch)
            off.append(marked_mm - pitch > PITCH_SURE_MM)
        if table is not None and table[i] is not None:
            values.append(np.linalg.norm(np.subtract(*np.asarray(table[i], float))) / seats.GEM['table'] / px_per_mm)
            off.append(max(values[-1], marked_mm) > AGREE * min(values[-1], marked_mm))
        if claws is not None and claws[i] is not None:
            least = np.linalg.norm(np.subtract(*np.asarray(claws[i], float))) / px_per_mm
            if least > min(values):                       # claw tips stand inside the girdle: only a bound from below
                values.append(least)
                off.append(least > AGREE * marked_mm)
        agree = not any(off)
        if off and agree:
            near = [m for m in seats.MELEE_MM if abs(m - marked_mm) <= PITCH_SURE_MM]
            if near:
                sizes[i] = min(near, key=lambda m: abs(m - marked_mm)) * px_per_mm
        flags[i] = bool(setting) or not off or not agree
        if setting in CALIBRATED and edge[i] >= MIN_PX and agree and claws is not None and claws[i] is not None:
            span[i] = edge[i] * np.asarray(CALIBRATED[setting])
    unread = np.isnan(span[:, 0])
    flags |= unread
    if not flags.any():
        return sizes, '', flags, span, ''
    # the count and places stay as marked; flagged stones alike in the photo take one sold size, the nearest to their middle
    mm, chosen = sizes / px_per_mm, {}
    for i in np.flatnonzero(flags):
        alike = flags & (np.maximum(mm, mm[i]) < 1.15 * np.minimum(mm, mm[i]))
        middle = float(np.median(mm[alike]))
        sold = min(seats.MELEE_MM, key=lambda m: abs(m - middle))
        chosen[i] = sold if middle <= seats.MELEE_MM[-1] else middle              # past the melee list: as seen
    bounds = np.where(unread[:, None], mm[:, None] * ESTIMATE, span / px_per_mm)
    for i, size in chosen.items():
        sizes[i] = size * px_per_mm
    lines = []
    for size in sorted(set(chosen.values())):
        same = [i for i in chosen if chosen[i] == size]
        if setting == 'bezel':             # under a lip the mark reads small: no range until a new set proves one
            lines.append(f'{len(same)} stones, size read from the photo, about {_mm(size)} mm, not proven; '
                         'measure or confirm before buying')
            continue
        lines.append(f'{len(same)} x {_mm(size)} mm, chosen by us, read from the photo, range {_mm(bounds[same, 0].min())} to '
                     f'{_mm(bounds[same, 1].max())} mm')
    return sizes, 'Do you already have the stones? If so, which sizes?', flags, span, 'stones to buy: ' + '; '.join(lines)


def marked(rgba: np.ndarray, outline_px, ends, px_per_mm: float | None = None, table=None, claws=None, places=None,
           setting: str | None = None) -> Found:
    """Stones a person marked, the same `Found` as `find_stones` gives: look at them with `over_photo`. ends: (n, 2, 2),
    per stone the two ends of its long axis in photo pixels, read off `enlarged`. A mark that cannot be right raises.
    px_per_mm: the camera's; with it each edge is held against a second measure (`_checked_size`) and `doubt` says what
    is uncertain. A range is given only for a setting in CALIBRATED, from MIN_PX across, else nan. buy: the stones to buy. table, claws: per stone, the two ends of the table facet, of the inner tips of two facing claws; or None.
    places: (n, 2 or 3) mm, where the stones' middles sit (clay.pick, or the camera's rays onto their plane), for the
    pitch: a slanted picture shortens it. None: the picture's own, face-on. setting: one of COVERING, else no range."""
    _, poly = _checked(rgba, outline_px)
    pairs = np.asarray(ends, float)
    if pairs.ndim != 3 or pairs.shape[1:] != (2, 2) or not len(pairs):
        raise ValueError(f'stones_on_photo.marked: marks of shape {pairs.shape}, give two ends (x, y) for each stone')
    at, across = pairs.mean(1), np.linalg.norm(pairs[:, 1] - pairs[:, 0], axis=1)
    out = ~contains_xy(poly, at[:, 0], at[:, 1])
    if out.any():
        raise ValueError(f'stones_on_photo.marked: stones at {at[out].round().tolist()} are outside the outline')
    if (across < 3).any():
        raise ValueError(f'stones_on_photo.marked: stones at {at[across < 3].round().tolist()} are under 3 px across')
    for i, j in cKDTree(at).query_pairs(across.max()):
        if np.linalg.norm(at[i] - at[j]) < (across[i] + across[j]) / 4:
            raise ValueError(f'stones_on_photo.marked: marks {i} and {j} are on the same stone')
    why = f'{len(at)} stones marked by hand'
    if px_per_mm is None:
        return Found(at, across, np.ones(len(at)), why, across)
    for name, extra in (('table', table), ('claws', claws)):
        if extra is not None and len(extra) != len(at):
            raise ValueError(f'stones_on_photo.marked: {len(extra)} {name} marks for {len(at)} stones, give None where none')
    places = at / px_per_mm if places is None else np.asarray(places, float)
    if len(places) != len(at):
        raise ValueError(f'stones_on_photo.marked: {len(places)} places for {len(at)} stones')
    if setting is not None and setting not in COVERING:
        raise ValueError(f'stones_on_photo.marked: setting {setting!r} is not one of {COVERING}')
    if claws is not None and any(c is not None and len(c) != 2 for c in claws):
        raise ValueError('claws: give the inner tips of two facing claws for a stone, or None')
    sizes, doubt, flags, span, buy = _checked_size(across, px_per_mm, table, claws, places, setting)
    return Found(at, sizes, np.ones(len(at)), f'{why}; {doubt}' if doubt else why, across, doubt=doubt, unsure=flags, range_px=span, buy=buy)


def over_photo(rgba: np.ndarray, found: Found, outline_px, scale: float = 2.0) -> Image.Image:
    """The photo round the outline with every stone's girdle on it: red where sure, orange where the confidence is under
    0.6. Look for stones without a circle and circles without a stone."""
    a, poly = _checked(rgba, outline_px)
    x0, y0, x1, y1 = poly.bounds
    im = Image.fromarray(a[int(y0):int(np.ceil(y1)), int(x0):int(np.ceil(x1)), :3])
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.BICUBIC)
    draw, corner = ImageDraw.Draw(im), np.array([int(x0), int(y0)])
    draw.line([tuple(p) for p in (np.array(poly.exterior.coords) - corner) * scale], fill=(60, 140, 255))
    for (x, y), r, sure in zip((found.pixels - corner) * scale, found.seen_px * scale / 2, found.confidence):
        draw.ellipse([x - r, y - r, x + r, y + r], outline=(230, 20, 20) if sure >= .6 else (255, 150, 0), width=2)
    return im
