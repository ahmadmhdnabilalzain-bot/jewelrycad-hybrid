"""Names in metal: a cut-out name plate, and raised or engraved words on a flat plate or round a ring.

    p = name_plate("سارة")                                   # letters, dots and accents joined into one body, two eyes
    p = lettered_plate("Zoë", "engraved")                    # a bar pendant
    p = lettered_band("Sara", "raised", id_mm=17.3)          # a name ring
    p.solid                                                  # one closed manifold3d body
    read_back(trimesh.load("piece.stl"), p)["ok"]            # the word measured on the finished file

How a word becomes metal:
1. **Shape.** text_shape sets the whole word (joined Arabic, right to left, accents) as outlines.
2. **Gauge.** Every stroke is widened about its centre line to the floor of its technique (GAUGES); an eye of a letter
   that would close, or a dot that would run into its letter, raises LetteringError with the letter height that works.
3. **Space.** Raised and engraved letters keep a web between them. On a cut-out plate the letters are pushed together
   until they touch and dots and accents are moved into their letter; what still stands apart gets a level bar.
4. **Solid.** The 2-D distance field becomes a slab in a cad/relief.py chart (plane or band), so letters bend round a
   ring without stretching, and is joined to or cut from the plain plate or band.
5. **Read back.** Rays along the chart's normal measure the finished mesh; its strokes must be the target word's, whole
   and piece by piece (surface_detail.ink_match). The target is set again from the text, so another word never passes.

Lengths are mm. Letter height is the height of a capital H (in an Arabic font it fixes the alif, the same in every
script). Plates lie in the XZ plane and face -Y (the pendant frame);
rings have the finger axis Y and the word at the top, +Z (the ring frame).
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field, replace
from itertools import pairwise

import manifold3d as m3d
import numpy as np
import trimesh
from scipy import ndimage as ndi

import mesh_rays
import surface_detail as SD
import text_shape as TS
from cad import relief
from text_shape import LetteringError


PITCH = relief.VOXEL
_PIERCED = SD.TECHNIQUES["openwork.lattice"]["cad_default"]


@dataclass(frozen=True)
class Gauge:
    """The castable limits of one technique (mm)."""
    stroke: float       # the narrowest stroke
    eye: float          # the narrowest opening inside a letter
    web: float          # the narrowest space between two letters
    depth: float        # how far letters stand up or go in


GAUGES = {
    # a pierced sheet: bridges 0.6, holes 0.4 (techniques.yaml openwork.lattice); its depth is the plate itself
    "cut_out": Gauge(_PIERCED["bridge"], _PIERCED["hole_min"], 0.0, 0.0),
    # relief no taller than it is wide (aspect 1), spaces no narrower than the narrowest cast stroke
    "raised": Gauge(SD.RULES["relief_min_width"], SD.RULES["stroke_min"], SD.RULES["web_min"], SD.RULES["relief_height"]),
    # a cut no deeper than it is wide, and no deeper than the metal left inside a letter is wide
    "engraved": Gauge(SD.RULES["intaglio_min_width"], SD.RULES["stroke_min"], SD.RULES["web_min"],
                      SD.RULES["intaglio_depth"]),
}
DOT_JOINT = _PIERCED["bridge"]                          # the narrowest patch counted as a dot or an accent
JOINT = max(SD.TECHNIQUES["openwork.lattice"]["dims"]["web_bridge_proxy"])      # the bar between letters: it carries the chain
TOUCH, SLANT = 0.3, 10  # a bridge longer than TOUCH mm must run within SLANT degrees of level
DOT_PAIR = 1.0          # dots this close (mm) are one mark
NECK = 0.55              # the air round a dot, an eye and an unjoined letter of a cut-out plate, bridged only by a neck
# An Arabic name cut out: letters, dots and rings stand in front; what holds them lies behind the front face
BACK, SETBACK = 1.0, 1.0    # thickness of the hidden structure, and how far it lies behind the front (judgement)
BAR, NECK_W = 0.65, 0.65
FRONT, FUSE = 1.1, 0.1     # the letters' own plate, and how far the bar behind reaches into it
RING_BAR, DOT_GAP = 0.9, -0.08     # the bar that carries the chain; the dots of one letter touch (their overlap)      # width of a bar between letters (it carries the chain) and of a dot's neck (judgement)
CONTACT = 0.8      # the least neck where two letters, or a dot and its letter, rest on each other
BAR_REACH = 5.0             # the longest open bar between two letters: longer bends in wear (judgement)
RING_AIR = 0.55             # a ring stands this far off its end letter, held from behind
NOTCH = 0.25             # no inside corner of a cut-out plate is sharper: a saw and a file cannot work it (judgement)
HAMZA = 3.6             # the height of the lone hamza over or under an alif on a cut-out plate (judgement)
FILLET = 0.6             # the radius with which a letter's stroke flows into a bail eye (judgement)
REACH = 3.0             # the longest neck: a longer one crosses the writing and reads as a stroke (judgement)
OVERLAP = 0.2           # how far neighbouring letters of a cut-out plate run into each other
WORD_SPACE = 0.3        # the space left between two words of a cut-out plate, × the letter height
EYE_HOLE_R = 0.9        # a 1.8 hole passes a jump ring of 1.0 wire
EYE_WALL = 0.7          # metal round it, above the pierced bridge's 0.6
EDGE_R = 0.15           # rounded edges: polishing takes 0.10-0.15 (techniques.yaml polishing_loss)
EMBED = 0.3             # raised letters start this far inside the metal
MARGIN = 0.5            # plain metal between the letters and an edge
MAX_ARC = 0.6           # a word covers at most this share of a ring: past it the hand hides the letters
READ_WHOLE, READ_PIECE = 0.8, 0.6   # overlap (IoU) with the target, of the word and of every piece (SURFACE-14)


# --- The word as strokes on a grid ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Style:
    """What the letters are set with; the same style and text always give the same strokes."""
    mode: str           # a key of GAUGES
    font: str           # a key of text_shape.FONTS: the script; a Latin one leaves Arabic in naskh
    height: float
    stroke: float
    mirror: bool = False    # a seal: cut back to front, so that its impression reads


@dataclass
class Strokes:
    """The word on a grid, centred on (0, 0): one mask per joined piece, and the joints between them."""
    text: str
    grid: SD.Grid
    pieces: list[tuple[str, np.ndarray]]
    bodies: np.ndarray                  # the letters without their dots and accents
    marks: np.ndarray                   # the dots and accents, whole
    joints: np.ndarray
    eye_mm: float                       # the narrowest opening inside a letter
    bails: list[tuple[float, float]] = field(default_factory=list)      # centres of the two bail eyes
    bars: list[tuple[float, float]] = field(default_factory=list)       # added metal: (gap bridged, degrees off level)
    back: np.ndarray | None = None      # set-back metal behind the front face; None: a plate of one layer

    @property
    def letters(self) -> np.ndarray:
        return np.logical_or.reduce([m for _, m in self.pieces])


def _split(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The letters of one piece (its largest part), and its dots and accents."""
    lab, n = ndi.label(mask, np.ones((3, 3)))
    body = lab == 1 + int(np.argmax(ndi.sum(mask, lab, range(1, n + 1))))
    return body, mask & ~body


@dataclass
class _Raster:
    """One piece on its own columns; every piece of a word has the same rows."""
    text: str
    start: int
    mask: np.ndarray
    col: int            # its first column where the font puts it
    v0: float           # the height of its first row over the baseline

    parts: tuple = ()   # cut out: every dot and accent on its own, as the font draws it
    hamza: np.ndarray | None = None

    def __post_init__(self):
        self.body, self.marks = _split(self.mask)


def _disc(mm: float) -> np.ndarray:
    return SD._disk(max(1, int(round(mm / PITCH))))


def _width(space: np.ndarray) -> float:
    """The diameter (mm) of the largest circle in it."""
    return float(2 * ndi.distance_transform_edt(space).max() * PITCH)


def _openings(mask: np.ndarray) -> list[np.ndarray]:
    """The eyes of the letters: every space closed in by one part of the mask. The space between dots that stand
    together is none, nor is a gap of one cell where two outlines meet."""
    out = []
    parts, k = ndi.label(mask)
    for i in range(1, k + 1):
        part = parts == i
        lab, n = ndi.label(ndi.binary_fill_holes(part) & ~part)
        out += [lab == j for j in range(1, n + 1)]
    return [o for o in out if _width(o) > 2 * PITCH]


def _widened(thin: np.ndarray, stroke: float) -> np.ndarray:
    """Strokes under `stroke` widened to it about their centre line; wide ones and the corners of terminals and dots
    stay as the font has them (a corner is narrow too, but no longer than it is wide)."""
    from skimage.morphology import skeletonize
    square = np.ones((3, 3))
    full = ndi.binary_opening(thin, SD._disk(int(0.5 * stroke / PITCH)))
    parts, _ = ndi.label(thin, square)
    small = thin & ~np.isin(parts, np.unique(parts[full]))      # a dot or hairline narrower than the floor all over
    lines, n = ndi.label(skeletonize(thin) & ~full, square)
    cells = ndi.sum(lines > 0, lines, range(1, n + 1))
    keep = np.isin(lines, 1 + np.flatnonzero(cells * PITCH > 0.8 * stroke)) | ((lines > 0) & small)
    return thin | (ndi.distance_transform_edt(~keep) * PITCH <= stroke / 2) if keep.any() else thin


def _blunted(mask: np.ndarray, stroke: float, what: str) -> np.ndarray:
    """A cut-out stroke's point ends where it falls under the floor, in a round end of the floor's width: a spike neither
    casts nor survives wear. A point longer than a stroke is wide keeps a short stub on its slant, so the letter keeps its shape."""
    radius = int(0.5 * stroke / PITCH)
    full = ndi.binary_opening(mask, SD._disk(radius))
    if not full.any():
        raise LetteringError(f"lettering, points of {what}: no part of it is {stroke:.2f} wide")
    far, (row, col) = ndi.distance_transform_edt(~full, return_indices=True)
    spikes, n = ndi.label(mask & ~full & (far > 1.5), np.ones((3, 3)))
    out = full.copy()
    for k in range(1, n + 1):
        cells = np.argwhere(spikes == k)
        tip = cells[np.argmax(far[spikes == k])]
        reach = float(far[tuple(tip)])
        if reach * PITCH <= stroke:     # a terminal's corner: rounding it is enough, a stub there is a pimple
            continue
        base = np.array([row[tuple(tip)], col[tuple(tip)]], float)
        along = min(reach - radius, stroke / PITCH) / reach
        out |= _bar(mask.shape, base, base + along * (tip - base), stroke)
    return out


def _rasters(word: TS.Word, style: Style) -> tuple[list[_Raster], float]:
    """Every piece at its size with its strokes at the floor, and the narrowest eye of a letter. Raises when the
    widening closes an eye or runs a dot into its letter."""
    h, gauge = style.height, GAUGES[style.mode]
    boxes = np.array([p.outline.bounds() for p in word.pieces]) * h
    pad = 0.5 * style.stroke + 0.2
    v0, rows = boxes[:, 1].min() - pad, int(math.ceil((np.ptp(boxes[:, [1, 3]]) + 2 * pad) / PITCH))
    out, narrowest = [], math.inf
    for piece, (x0, _, x1, _) in zip(word.pieces, boxes):
        col = int(math.floor((x0 - pad) / PITCH))
        lo = np.array([col * PITCH, v0])
        grid = SD.Grid(lo, lo + [x1 - x0 + 2 * pad, (rows - 0.5) * PITCH], PITCH)
        outline = piece.outline.scale((h, h))
        thin = SD._raster([np.asarray(r) for r in outline.to_polygons()], grid)
        parts = ()
        if style.mode == "cut_out":     # the letter is the largest outline; each other is set alone, or a pair melts
            drawn = sorted(outline.decompose(), key=lambda c: -c.area())
            letter, *dots = [SD._raster([np.asarray(r) for r in c.to_polygons()], grid) for c in drawn]
            thin, parts = letter, tuple(_blunted(_widened(d, style.stroke), style.stroke, repr(piece.text))
                                        for d in dots)
        # a kufic cut-out is not thickened: the tip of its dal, widened along its whole length, reads as a kaf
        wide = thin if style.mode == "cut_out" and TS.FONTS[style.font].kufic else _widened(thin, style.stroke)
        if style.mode == "cut_out":
            wide = _blunted(wide, style.stroke, repr(piece.text))
        body, _ = _split(wide)
        if style.mode != "cut_out":     # on a cut-out plate _joints joins them
            if (body & _split(thin)[1]).any():
                raise _TooSmall(f"a dot or accent of {piece.text!r} runs into its letter")
            wide |= ndi.binary_closing(wide & ~body, _disc(gauge.eye / 2))      # dots that all but touch: no slit
        eyes = [_width(o & ~wide) for o in _openings(thin)]
        if min(eyes, default=math.inf) < gauge.eye:
            raise _TooSmall(f"the opening in {piece.text!r} is {min(eyes):.2f}, under {gauge.eye:.2f}")
        narrowest = min([narrowest, *eyes])
        out.append(_Raster(piece.text, piece.start, wide, col, v0, parts))
    return out, narrowest


class _TooSmall(Exception):
    """What goes wrong at this letter height."""


def _legible(word: TS.Word, style: Style) -> tuple[list[_Raster], float]:
    """_rasters, or a LetteringError that names the letter height that would work."""
    try:
        return _rasters(word, style)
    except _TooSmall as e:
        height = style.height
        while height < 5 * style.height:
            height *= 1.05
            try:
                _rasters(word, replace(style, height=height))
                break
            except _TooSmall:
                continue
        raise LetteringError(
            f"lettering, stroke width of {word.text!r}: at letter height {style.height:.2f} with strokes of at least "
            f"{style.stroke:.2f} {e}; it needs a letter height of about {height:.1f}") from None


# --- Spacing and joints ---------------------------------------------------------------------------------------

def _clear(right: np.ndarray, mask: np.ndarray, gap: float) -> float:
    """The first column at which `mask` stands `gap` mm clear of metal that reaches column right[row]."""
    n = int(math.ceil(gap / PITCH)) if gap > 0 else 0
    if n:
        mask = ndi.binary_dilation(np.pad(mask, n), SD._disk(n))[n:-n]
    used = mask.any(1)
    left = np.where(used, mask.argmax(1), 0) - n
    need = np.where(used, right + 1 - left, -np.inf)
    return float(need.max())


def _words_meet(text: str, a: _Raster, b: _Raster) -> bool:
    return " " in text[min(a.start, b.start):max(a.start, b.start)]


def _columns(pieces: list[_Raster], style: Style, text: str, apart_all: bool = False) -> list[int]:
    """The first column of every piece, left to right: a web apart, or pushed together on a cut-out plate (bodies run
    OVERLAP into each other, but a dot never touches another letter's stroke)."""
    rows = len(pieces[0].mask)
    body, marks = np.full(rows, -np.inf), np.full(rows, -np.inf)
    joined, web, out, shift = style.mode == "cut_out", GAUGES[style.mode].web, [], 0
    apart = max(SD.RULES["web_min"], 2 * NOTCH + 3 * PITCH)     # a dot from another letter: no corner closing joins them
    for k, p in enumerate(pieces):
        natural = p.col + shift
        if apart_all:   # letters that do not join keep their air
            space = WORD_SPACE * style.height / PITCH if k and _words_meet(text, pieces[k - 1], p) else 0
            at = max(_clear(np.maximum(body, marks), p.mask, NECK) + space,
                     natural - TS.FONTS[style.font].pull * style.height / PITCH)
        elif joined:
            free = max(_clear(marks, p.mask, apart), _clear(body, p.marks, apart))
            touch = _clear(body, p.body, 0.0) - OVERLAP / PITCH
            if k and _words_meet(text, pieces[k - 1], p):
                touch += WORD_SPACE * style.height / PITCH
            pull = TS.FONTS[style.font].pull
            if pull < 0.5:      # a stacked script: what the font lays over its neighbour is not pushed off it
                touch = min(touch, natural)
            at = max(free, touch, natural - pull * style.height / PITCH)
        else:
            at = max(natural, _clear(np.maximum(body, marks), p.mask, web))
        at = int(round(at)) if k else p.col
        shift = at - p.col
        out.append(at)
        for reach, m in ((body, p.body), (marks, p.marks)):
            used = m.any(1)
            last = at + m.shape[1] - 1 - m[:, ::-1].argmax(1)
            reach[used] = np.maximum(reach, last)[used]
    return out


def _side_by_side(pieces: list[_Raster], cols: list[int], margin: int = 0) -> list:
    """(body, marks) of every piece at its column on one canvas, with `margin` cells round it."""
    first = min(cols)
    width = max(c + r.mask.shape[1] for c, r in zip(cols, pieces)) - first

    def spread(mask, col):
        full = np.zeros((len(mask), width), bool)
        full[:, col - first:col - first + mask.shape[1]] = mask
        return np.pad(full, margin)
    return [(spread(r.body, c), spread(r.marks, c)) for r, c in zip(pieces, cols)]


def _nearest(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """The closest cells of two masks and their distance in cells; the middle of the overlap when they touch."""
    both = a & b
    if both.any():
        c = np.argwhere(both).mean(0)
        return c, c, 0.0
    d, where = ndi.distance_transform_edt(~a, return_indices=True)
    q = np.unravel_index(np.argmin(np.where(b, d, np.inf)), b.shape)
    return where[:, q[0], q[1]].astype(float), np.array(q, float), float(d[q])


def _bar(shape, p: np.ndarray, q: np.ndarray, width: float) -> np.ndarray:
    """A round-ended bar between two cells."""
    out = np.zeros(shape, bool)
    reach = width / 2 / PITCH + 1       # only the cells round the bar can belong to it
    lo = np.maximum(np.floor(np.minimum(p, q) - reach), 0).astype(int)
    hi = np.maximum(np.minimum(np.ceil(np.maximum(p, q) + reach) + 1, shape), 0).astype(int)
    P = np.stack(np.mgrid[lo[0]:hi[0], lo[1]:hi[1]], -1) - p
    d = q - p
    t = np.clip(P @ d / max(float(d @ d), 1e-9), 0, 1)
    out[lo[0]:hi[0], lo[1]:hi[1]] = np.linalg.norm(P - t[..., None] * d, axis=-1) * PITCH <= width / 2
    return out


def _join(a: np.ndarray, b: np.ndarray, width: float) -> np.ndarray:
    """The joint of two masks at their closest place."""
    p, q, _ = _nearest(a, b)
    return _joint(a, b, p, q, width)


def _joint(a: np.ndarray, b: np.ndarray, p: np.ndarray, q: np.ndarray, width: float) -> np.ndarray:
    """A bar from cell p of one mask to cell q of the other, with a fillet in its corners."""
    bar = _bar(a.shape, p, q, width)
    near = _bar(a.shape, p, q, 2.2 * width)
    window = tuple(slice(max(0, s.start - 40), s.stop + 40) for s in ndi.find_objects(near.astype(int))[0])
    metal = (a | b | bar)[window]
    fillet = np.zeros_like(bar)
    fillet[window] = ndi.binary_closing(metal, _disc(0.5 * width))
    return bar | (fillet & near)


def _level(a: np.ndarray, b: np.ndarray, rows: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    """The ends of a level bar between two pieces (a left of b), in the row of `rows` where they are closest; their
    closest cells where no row holds both."""
    band = np.arange(*rows)
    both = band[a[band].any(1) & b[band].any(1)]
    if not len(both):
        return _nearest(a, b)[:2]
    right = a.shape[1] - 1 - a[both][:, ::-1].argmax(1)
    left = b[both].argmax(1)
    k = int(np.argmin(left - right))
    return np.array([both[k], right[k]], float), np.array([both[k], left[k]], float)


def _firm_parts(mask: np.ndarray, width: float) -> list[np.ndarray]:
    """The parts of a mask that hang together by at least `width`: two dots that only touch at a corner are two."""
    square = np.ones((3, 3))
    cores, n = ndi.label(ndi.binary_opening(mask, SD._disk(int(0.5 * width / PITCH) - 2)), square)
    whole, _ = ndi.label(mask, square)
    lost, m = ndi.label(mask & ~np.isin(whole, np.unique(whole[cores > 0])), square)
    return [cores == i for i in range(1, n + 1)] + [lost == i for i in range(1, m + 1)]


def _bridged(p: np.ndarray, q: np.ndarray) -> tuple[float, float]:
    rows, cols = np.abs(q - p) * PITCH
    return float(np.hypot(rows, cols)), math.degrees(math.atan2(rows, cols))


def _seated(body: np.ndarray, parts: tuple, what: str, necked: bool = True) -> np.ndarray:
    """The dots and accents of a cut-out plate, each whole, with air round it and on its own shortest straight neck, as
    a goldsmith hangs them. Dots that stand together keep their arrangement and spread until each has that air; the
    group goes straight up or down, over its own tooth, until it stands NECK off the letter."""
    out = np.zeros_like(body)
    if not parts:
        return out
    groups = []
    for part in parts:
        near = [g for g in groups if any(_nearest(q, part)[2] * PITCH <= DOT_PAIR for q in g)]
        groups = [g for g in groups if all(g is not n for n in near)] + [[q for g in near for q in g] + [part]]
    away = ndi.distance_transform_edt(~body) * PITCH
    air = SD._disk(round(NECK / PITCH))
    for group in groups:
        middles = [np.argwhere(q).mean(0) for q in group]
        centre = np.mean(middles, axis=0)
        for spread in np.arange(1.0, 3.01, 0.05):
            dots = [np.roll(q, tuple(np.round((spread - 1) * (m - centre)).astype(int)), (0, 1))
                    for q, m in zip(group, middles)]
            if any((_dilated(a, air) & b).any() for k, a in enumerate(dots) for b in dots[k + 1:]):
                continue
            whole = np.logical_or.reduce(dots)
            rows = np.flatnonzero(whole.any(1))
            fits = [s for s in range(-rows[0], len(whole) - rows[-1])
                    if abs(away[np.roll(whole, s, 0)].min() - NECK) <= PITCH]
            if not fits:
                continue
            dots = [np.roll(d, min(fits, key=abs), 0) for d in dots]
            if not necked:      # held from behind
                out |= np.logical_or.reduce(dots)
                break
            necks = [_neck(d, body, out | np.logical_or.reduce([np.zeros_like(body), *dots[:k], *dots[k + 1:]]),
                           _PIERCED["bridge"])
                     for k, d in enumerate(dots)]
            if all(n is not None for n in necks):
                out |= np.logical_or.reduce(dots + necks)
                break
        else:
            raise LetteringError(f"lettering, dots of {what}: no place gives each dot its own air and neck; raise or "
                                 f"engrave it on a plate")
    return out


def _neck(dot: np.ndarray, body: np.ndarray, others: np.ndarray, width: float) -> np.ndarray | None:
    """The shortest straight neck from a dot or an eye to a letter that leaves the smallest opening between it and
    `others`, so the top dot of three reaches the letter between or beside the two under it. None when there is none
    within REACH."""
    edge = np.argwhere(body & ~ndi.binary_erosion(body))
    middle = np.argwhere(dot).mean(0)
    shut = _dilated(others, SD._disk(math.ceil((GAUGES["cut_out"].eye + width / 2) / PITCH)))
    far = np.hypot(*(edge - middle).T)
    for end in edge[np.argsort(far)][:int((far * PITCH <= REACH).sum())]:
        path = np.round(middle + np.linspace(0, 1, 60)[:, None] * (end - middle)).astype(int)
        if not shut[path[:, 0], path[:, 1]].any():
            return _bar(body.shape, middle, end.astype(float), width)
    return None


def _set_back(word: TS.Word) -> bool:
    """An Arabic cut-out: its letters that do not join keep their air, and the holding metal lies behind."""
    return any(TS.is_arabic(p.text) for p in word.pieces)


def _hamza(r: _Raster) -> _Raster:
    """The hamza on an alif, waw or ya drawn larger and free above it (below for إ); the other marks stay."""
    above = "إ" not in r.text
    parts = sorted(r.parts, key=lambda q: np.argwhere(q)[:, 0].mean())
    seated = sum(c in "ؤئ" for c in r.text)
    if seated:      # the font draws it on waw and ya as more than one mark: which mark is a dot cannot then be told
        if seated + sum(c in "أإ" for c in r.text) > 1 or set(r.text) & set("بةتثجخذزشضظغفقني"):
            raise LetteringError(f"lettering, hamza of {r.text!r}: it shares a piece with dots or a second hamza; raise "
                                 f"or engrave it on a plate")
        old, parts = parts, []
    else:
        old, parts = ([parts[-1]], parts[:-1]) if above else ([parts[0]], parts[1:])
    shape = TS.shape("ء", "naskh").outline
    x0, y0, x1, y1 = shape.bounds()
    k = HAMZA / (y1 - y0)
    shape = shape.translate((-x0, -y0)).scale((k, k))
    grid = SD.Grid([-0.1, -0.1], [(x1 - x0) * k + 0.1, HAMZA + 0.1], PITCH)
    big = SD._raster([np.asarray(q) for q in shape.to_polygons()], grid)
    if seated:      # over its own letter, which is not the tallest of the piece
        column = int(np.nonzero(np.logical_or.reduce(old))[1].mean())
        near = round(0.8 / PITCH)
        tip = np.flatnonzero(r.body[:, column - near:column + near].any(1))[-1]
    else:
        rows = np.flatnonzero(r.body.any(1))
        tip = rows[-1] if above else rows[0]
        column = int(np.nonzero(r.body[tip - (3 if above else -3)])[0].mean())
    air = round(0.38 / PITCH)
    row = tip + air if above else tip - air - len(big)
    wide = big.shape[1]
    mark = np.zeros((len(r.body), r.body.shape[1] + 2 * wide), bool)
    left = wide + column - big.shape[1] // 2
    mark[row:row + len(big), left:left + big.shape[1]] = big
    pad = ((0, 0), (wide, wide))
    out = _Raster(r.text, r.start, np.pad(r.mask, pad), r.col - wide, r.v0, tuple(np.pad(q, pad) for q in parts))
    out.body, out.hamza = np.pad(r.body, pad), mark
    return out


def _grouped(marks: np.ndarray, near: float) -> list[list[np.ndarray]]:
    """The separate marks, those with less than `near` mm of air between them listed together."""
    lab, n = ndi.label(marks, np.ones((3, 3)))
    groups = []
    for k in range(1, n + 1):
        mine = [lab == k]
        reach = _dilated(mine[0], SD._disk(round(near / PITCH)))
        apart = []
        for g in groups:
            if any((reach & q).any() for q in g):
                mine += g
            else:
                apart.append(g)
        groups = [*apart, mine]
    return groups


def _gathered(marks: np.ndarray) -> np.ndarray:
    """A letter's two or three dots drawn in towards their middle until DOT_GAP of air is left, as good naskh sets them."""
    out = np.zeros_like(marks)
    for group in _grouped(marks, 0.7):
        if not 1 < len(group) <= 3:
            out |= np.logical_or.reduce(group)
            continue
        centres = [np.argwhere(q).mean(0) for q in group]
        middle = np.mean(centres, axis=0)
        for scale in np.arange(0.4, 1.01, 0.025):
            moved_to = [np.roll(q, np.round((scale - 1) * (c - middle)).astype(int), (0, 1))
                        for q, c in zip(group, centres)]
            if all((a & b).sum() * PITCH ** 2 <= 0.03 for a, b in itertools.combinations(moved_to, 2)):
                break
        out |= np.logical_or.reduce(moved_to)
    return out


def _new_eyes(a: np.ndarray, b: np.ndarray) -> bool:
    """Would the two together close a space that neither closes alone? A new loop reads as another letter."""
    ink = [m.any(k) for k in (1, 0) for m in (a | b,)]
    box = tuple(slice(max(int(np.argmax(i)) - 2, 0), len(i) - int(np.argmax(i[::-1])) + 2) for i in ink)
    a, b = np.pad(a[box], 16), np.pad(b[box], 16)

    def closed(m):      # a slit under 2 * NOTCH shuts as well: a file cannot open it and the eye reads it shut
        m = _closed(m, NOTCH)
        return (ndi.binary_fill_holes(m) & ~m).sum()
    return (closed(a | b) - closed(a) - closed(b)) * PITCH ** 2 > 0.02


def _contact(a: np.ndarray, b: np.ndarray, patches: int = 1) -> bool:
    """Do the two overlap by a sound neck: CONTACT long and a fifth of a millimetre deep, in at most `patches` places
    (two dots may both touch)?"""
    lab, n = ndi.label(a & b, np.ones((3, 3)))
    if not 0 < n <= patches:
        return False
    spans = [((r.stop - r.start) * PITCH, (c.stop - c.start) * PITCH) for r, c in ndi.find_objects(lab)]
    return any(max(s) >= CONTACT and min(s) >= 0.2 for s in spans)


def _slid(mask: np.ndarray, rows: int = 0, cols: int = 0) -> np.ndarray:
    return np.roll(mask, (rows, cols), (0, 1))       # the canvas has room round the word: nothing wraps


def _touching(split: list) -> list:
    """Letters that do not join, drawn together until they rest on each other: from the left, each next piece comes in
    until a sound neck forms that closes no new loop and keeps both pieces' dots free. Where there is no such place it
    stays where it was, and a bar behind holds it."""
    out, placed, taken = [], np.zeros_like(split[0][0]), np.zeros_like(split[0][0])
    gone = 0
    for body, marks in split:
        body, marks = _slid(body, cols=-gone), _slid(marks, cols=-gone)
        if out:
            air = _dilated(taken, SD._disk(round(NECK / PITCH)))
            clear = _dilated(placed, SD._disk(round(NECK / PITCH)))
            first = None
            for k in range(0, round(5.0 / PITCH), 2):
                near, dots = _slid(body, cols=-k), _slid(marks, cols=-k)
                if (dots & clear).any() or (near & air).any():
                    break       # a dot of either would run into the other letter
                if not (near & placed).any():
                    continue
                first = k if first is None else first
                if (k - first) * PITCH > 0.45:      # a touch, not one letter run into the other
                    break
                if (near & placed).sum() > 2 * CONTACT / PITCH * 0.6 / PITCH:
                    break       # pushed into the letter
                if _contact(placed, near) and not _new_eyes(placed, near):
                    body, marks, gone = near, dots, gone + k
                    break
        placed, taken = placed | body, taken | marks
        out.append((body, marks))
    return out


def _onto_letters(split: list) -> list:
    """Each letter's dots (and a hamza) moved straight down or up until they rest on it, two or three touching each
    other; where that would close a loop, touch another letter or take them far from their place, they stay."""
    bodies = [b for b, _ in split]
    out = []
    for i, (own, mine) in enumerate(split):
        others = np.logical_or.reduce([b | m for j, (b, m) in enumerate(split) if j != i] or [np.zeros_like(own)])
        air = _dilated(others, SD._disk(round(NECK / PITCH)))
        kept = np.zeros_like(mine)
        rest = mine.copy()
        for group in _grouped(mine, DOT_GAP + 0.15):
            dots = np.logical_or.reduce(group)
            rest &= ~dots
            rows, cols = np.nonzero(dots)
            column = own[:, cols.min():cols.max() + 1].any(1)
            below, above = np.flatnonzero(column[:rows.min()]), np.flatnonzero(column[rows.max():])
            gap_below = rows.min() - below[-1] if below.size else np.inf
            gap_above = above[0] if above.size else np.inf
            way = -1 if gap_below <= gap_above else 1
            moved, first = dots, None
            for k in range(2, round(3.0 / PITCH), 2):
                there = _slid(dots, rows=way * k)
                if (there & (air | kept | rest)).any():
                    break
                if not (there & own).any():
                    continue
                first = k if first is None else first
                if (k - first) * PITCH > 0.7:       # a pointed dot goes further in before its neck is long enough
                    break
                if (there & own).sum() > 0.5 * dots.sum():
                    break
                if _contact(own, there, 3) and not _new_eyes(own | kept, there):
                    moved = there
                    break
            kept |= moved
        out.append((own, kept | rest))
    assert len(out) == len(bodies)
    return out


def _crevices(metal: np.ndarray) -> np.ndarray:
    """The slits and sharp corners narrower than 2 * NOTCH, as metal; none that would shut a mouth into a new hole."""
    fill = _closed(metal, NOTCH) & ~metal
    was = ndi.binary_fill_holes(metal) & ~metal
    now = ndi.binary_fill_holes(metal | fill) & ~(metal | fill)
    lab, _ = ndi.label(now)
    new = np.isin(lab, list(set(np.unique(lab[now])) - set(np.unique(lab[now & was]))))
    bits, _ = ndi.label(fill, np.ones((3, 3)))
    return fill & ~np.isin(bits, list(set(np.unique(bits[ndi.binary_dilation(new, iterations=2) & fill])) - {0}))


def _calm(body: np.ndarray, base: int) -> np.ndarray:
    """The underside of joined letters as one calm line: the small notches the font leaves where letters meet, filled.
    Only shallow ones, with the stroke right above them; no eye is closed and no tooth is touched."""
    filled = _closed(body, 1.4) & ~body
    near = _dilated(body, SD._disk(round(0.3 / PITCH)))
    above = np.zeros_like(body)
    for k in range(1, round(0.45 / PITCH)):
        above[:-k] |= body[k:]
    under = np.zeros_like(body)
    for k in range(1, round(1.2 / PITCH)):
        under[k:] |= body[:-k]
    more = body | (filled & near & above & ~under & ~ndi.binary_fill_holes(body))
    more[base + round(0.4 / PITCH):] = body[base + round(0.4 / PITCH):]       # round the baseline only
    return body if _new_eyes(body, more) else more


def _hidden_end(end: np.ndarray, width: float, front: np.ndarray) -> bool:
    """A bar that ends at this cell is out of sight: its round end lies wholly behind the front."""
    disc = _bar(front.shape, end, end, width)
    return bool(front[disc].all()) and bool(disc.any())


def _runs(mask: np.ndarray, rows) -> dict:
    """{row: (first, last) column} of the rows of `rows` that hold metal."""
    out = {}
    for row in rows:
        cols = np.flatnonzero(mask[row])
        if len(cols):
            out[row] = (int(cols[0]), int(cols[-1]))
    return out


def _span(a: np.ndarray, b: np.ndarray, bad: np.ndarray, band: range, what: str) -> np.ndarray:
    """The shortest level bar from letter `a` to letter `b` on its right, behind both, never across an open eye."""
    half = round(BAR / 2 / PITCH)
    for rows in (band, range(half, len(a) - half)):      # beside the baseline if it can, else where the letters meet
        left, right = _runs(a, rows), _runs(b, rows)
        both = sorted(left.keys() & right.keys(), key=lambda row: (right[row][0] - left[row][1], row))
        for row in both:
            c0, c1 = left[row][1], right[row][0]
            if (c1 - c0) * PITCH > BAR_REACH:
                break
            for sink in (round(0.6 / PITCH), round(0.45 / PITCH), round(0.35 / PITCH)):
                ends = np.array([row, c0 - sink], float), np.array([row, c1 + sink], float)
                bar = _bar(a.shape, *ends, BAR)
                if not (bar & bad).any() and all(_hidden_end(e, BAR, a | b) for e in ends):
                    return bar
    raise LetteringError(f"lettering, back bar of {what}: no level bar of {BAR_REACH:.0f} mm or less between two letters "
                         f"that keeps out of the eyes; raise or engrave it on a plate")


def _held_from_behind(split: list, style: Style, base: int, what: str) -> tuple[np.ndarray, np.ndarray, list]:
    """What holds an Arabic name from behind, the two rings, and the rings' (row, column). → (back, rings, centres)"""
    bodies = [b for b, _ in split]
    body = np.logical_or.reduce(bodies)
    eyes = ndi.binary_fill_holes(body) & ~body
    band = range(base, base + int(0.4 * style.height / PITCH))
    back = np.zeros_like(body)
    for k in range(1, len(bodies)):
        a, b = np.logical_or.reduce(bodies[:k]), bodies[k]
        if not _contact(a, b):
            back |= _span(bodies[k - 1], b, eyes, band, what)
    for own, mine in split:     # one neck for a letter's dots, behind, to its own piece only
        others = body & ~own
        target = np.argwhere(own & ~eyes)[::7]
        for group in _grouped(mine, DOT_GAP + 0.15):
            dots = np.logical_or.reduce(group)
            if _contact(own, dots, 3):
                continue
            rows = np.flatnonzero(dots.any(1))
            hamza = (rows[-1] - rows[0]) * PITCH >= 3.0
            middle = np.argwhere(dots).mean(0)
            if hamza:       # from its own lower (upper) stroke, so that nothing shows inside it
                cells = np.argwhere(dots)
                far = ndi.distance_transform_edt(~own)[dots]
            off = target - middle
            cost = np.hypot(*off.T) + (0 if hamza else 2 * np.abs(off[:, 1]))        # straight under or over its dots
            for k in np.argsort(cost):
                end = target[k]
                start = middle
                if hamza:
                    near = cells[np.argmin(np.hypot(*(cells - end).T) + far / 10)]
                    start = near + (near - end) / max(np.linalg.norm(near - end), 1e-9) * (0.15 / PITCH)
                if np.linalg.norm(end - start) * PITCH > REACH:
                    continue
                deeper = end + (end - start) / max(np.linalg.norm(end - start), 1e-9) * (0.4 / PITCH)
                neck = _bar(body.shape, start, deeper, NECK_W)
                ties = [_bar(body.shape, middle, np.argwhere(q).mean(0), NECK_W) for q in group if len(group) > 1]
                held = np.logical_or.reduce([neck, *ties])
                if not (held & (eyes | others)).any() and _hidden_end(deeper, NECK_W, own):
                    back |= held
                    break
            else:
                raise LetteringError(f"lettering, dots of {what}: a dot has no short way behind to its own letter; "
                                     f"raise or engrave it on a plate")
    rings, centres = _rings_on(split, what) or _rings(split, back, what)
    return back | rings[1], rings[0], centres


def _rings_on(split: list, what: str) -> tuple[tuple, list] | None:
    """Two rings at one height resting directly on the end letters or their shoulders; None when no height takes both."""
    letters = np.logical_or.reduce([b | m for b, m in split])
    body = np.logical_or.reduce([b for b, _ in split])
    marks = np.logical_or.reduce([m for _, m in split])
    outer, out = EYE_HOLE_R + EYE_WALL, round((EYE_HOLE_R + EYE_WALL) / PITCH)
    ink = np.flatnonzero(letters.any(0))[[0, -1]]
    near_dot = _dilated(marks, SD._disk(round(NECK / PITCH)))
    free = ndi.distance_transform_edt(~letters) * PITCH     # how far from the writing: the ring's hole stays open
    low = int(np.argwhere(letters)[:, 0].mean() + 0.7 / PITCH)
    r, c = np.ogrid[-out:out + 1, -out:out + 1]
    away = np.hypot(r, c) * PITCH
    disc, ring = away <= outer, (away <= outer) & (away >= EYE_HOLE_R)
    best = None
    for row in range(low, min(int(np.flatnonzero(letters.any(1))[-1]), len(letters) - out - 1), 6):
        found = []
        for side in (-1, 1):
            start = int(ink[int(side > 0)])
            for column in range(start + side * out, start - side * 2 * out, -side * 2):
                if not out <= column < letters.shape[1] - out:
                    continue
                box = slice(row - out, row + out + 1), slice(column - out, column + out + 1)
                if not (disc & body[box]).any():
                    continue
                if (disc & near_dot[box]).any() or free[row, column] < EYE_HOLE_R + 0.3:
                    break
                if 0.25 <= (ring & body[box]).sum() * PITCH ** 2 <= 1.3:
                    whole = np.zeros_like(letters)
                    whole[box] = disc
                    if _new_eyes(letters, whole):       # a space shut between ring and letter reads as a loop
                        continue
                    found.append((row, column, box))
                    break
        if len(found) == 2:
            cost = abs(row - low - round(0.8 / PITCH))
            if best is None or cost < best[0]:
                best = cost, found
    if best is None:
        return None
    rings = np.zeros_like(letters)
    for _, _, box in best[1]:
        rings[box] |= ring
    return (rings, np.zeros_like(rings)), [(row, column) for row, column, _ in best[1]]


def _rings(split: list, back: np.ndarray, what: str) -> tuple[tuple, list]:
    """Two rings at one height above the middle of the metal, each beside its end letter's body and held from behind.
    → ((rings, their back bars), [(row, column) of the left and the right])"""
    bodies = [b for b, _ in split]
    letters = np.logical_or.reduce([b | m for b, m in split])
    marks = np.logical_or.reduce([m for _, m in split])
    eyes = ndi.binary_fill_holes(letters) & ~letters
    rows, cols = np.ogrid[:letters.shape[0], :letters.shape[1]]
    outer, out, sink = EYE_HOLE_R + EYE_WALL, round((EYE_HOLE_R + EYE_WALL) / PITCH), round(0.55 / PITCH)
    ink = np.flatnonzero(letters.any(0))[[0, -1]]      # a ring stands at the end of the word, never inside it
    low = int(np.argwhere(letters)[:, 0].mean() + 0.6 / PITCH)
    tall = int(0.8 / PITCH)
    name = np.logical_or.reduce(bodies)
    points = np.argwhere(name & ~ndi.binary_erosion(name))[::3]
    wanted = low + round(1.0 / PITCH)
    # how far each cell is from the writing kept at its distance, and from a dot: a ring fits where both exceed its radius
    near = ndi.distance_transform_edt(~_dilated(letters, SD._disk(round(RING_AIR / PITCH) - 1))) * PITCH
    dot = ndi.distance_transform_edt(~marks) * PITCH
    for stem in (True, False):      # first on a stroke that runs on above and below, never on a tail's tip
        best = None
        for row in range(low, int(np.flatnonzero(letters.any(1))[-1]), 4):
            found = []
            for side in (-1, 1):
                column = int(ink[int(side > 0)]) + side * (out + round(0.5 / PITCH))      # clear of the whole word
                while 0 <= column < near.shape[1] and near[row, column] <= outer:
                    column += side * 2
                if not out <= column < near.shape[1] - out or dot[row, column] <= outer:
                    break
                centre = np.array([row, column], float)
                far = np.hypot(*(points - centre).T) * PITCH - outer
                held = None
                for k in np.argsort(far)[:int((far <= BAR_REACH).sum())]:     # the shortest way behind to a stroke
                    end = points[k]
                    if stem and not (name[min(end[0] + tall, len(name) - 1), end[1] - tall:end[1] + tall].any()
                                     and name[max(end[0] - tall, 0), end[1] - tall:end[1] + tall].any()):
                        continue
                    way = (end - centre) / np.linalg.norm(end - centre)
                    bar = _bar(letters.shape, centre + way * (EYE_HOLE_R + 0.45) / PITCH, end + way * sink, RING_BAR)
                    if not (bar & eyes).any() and _hidden_end(end + way * sink, RING_BAR, name):
                        held = float(far[k]), abs(int(end[0]) - row) * PITCH, bar
                        break
                if held is None:
                    break
                found.append((row, column, *held))
            if len(found) == 2:     # near the wanted height, short and level
                cost = abs(row - wanted) * PITCH + sum(f[2] + f[3] for f in found)
                if best is None or cost < best[0]:
                    best = cost, found
        if best:
            break
    else:
        raise LetteringError(f"lettering, rings of {what}: no height at which both stand beside the end letters; raise "
                             f"or engrave it on a plate")
    rings, bars, centres = np.zeros_like(letters), np.zeros_like(letters), []
    for row, column, _, _, bar in best[1]:
        disc = np.hypot(rows - row, cols - column) * PITCH <= outer
        rings |= disc & (np.hypot(rows - row, cols - column) * PITCH >= EYE_HOLE_R)
        bars |= bar
        centres.append((row, column))
    return (rings, bars), centres


def _dilated(mask: np.ndarray, footprint: np.ndarray) -> np.ndarray:
    """ndi.binary_dilation by a round footprint (SD._disk), by distance: the same cells, many times faster on wide ones."""
    if not mask.any():
        return mask.copy()
    r = len(footprint) // 2
    return ndi.distance_transform_edt(~mask) <= math.sqrt(r * r + 0.5)


def _closed(mask: np.ndarray, radius: float) -> np.ndarray:
    """Every inside corner and gap that a round of `radius` does not fit filled, also inside an eye: a hole the round
    fits into stays open."""
    n = round(radius / PITCH)
    grown = _dilated(np.pad(mask, n + 1), SD._disk(n))
    closed = ~_dilated(~grown, SD._disk(n))[n + 1:-n - 1, n + 1:-n - 1]
    return mask | closed


def _mouths_opened(metal: np.ndarray) -> np.ndarray:
    """A mouth too narrow to saw, which closing the corners would shut into a new loop (the hamza's), widened: 4 cells,
    0.1 mm, off each lip."""
    closed = _closed(metal, NOTCH)
    born = ndi.binary_fill_holes(closed) & ~closed & ~(ndi.binary_fill_holes(metal) & ~metal)
    if not born.any():
        return metal
    plugs, _ = ndi.label(closed & ~metal)
    shut = np.unique(plugs[ndi.binary_dilation(born, np.ones((3, 3)))])
    return metal & ~ndi.binary_dilation(np.isin(plugs, shut[shut > 0]), SD._disk(4))


def _cleaned(metal: np.ndarray, body: np.ndarray, eye: float) -> np.ndarray:
    """What reads as a cutting fault filled: sharp notches, where dots meet and in a font's own stem, and the pinholes
    a seated dot closes off. No eye of a letter is."""
    metal = _closed(metal, NOTCH)
    return metal | (_filled_slits(metal, 2 * eye) & ~ndi.binary_fill_holes(body))


def _joints(pieces: list[np.ndarray], rows: tuple[int, int]) -> tuple[np.ndarray, list]:
    """A bar from each piece level to the next where they stand apart, in the baseline rows, and what each bridges."""
    out, bars = np.zeros_like(pieces[0]), []
    for a, b in pairwise(pieces):
        if not (a & b).any():
            ends = _level(a, b, rows)
            out |= _joint(a, b, *ends, JOINT)
            bars.append(_bridged(*ends))
    return out, bars


def _filled_slits(metal: np.ndarray, width: float) -> np.ndarray:
    """The openings narrower than `width` that joined letters leave between them: too small to cast or polish."""
    lab, n = ndi.label(ndi.binary_fill_holes(metal) & ~metal)
    if not n:
        return np.zeros_like(metal)
    inside = ndi.maximum(ndi.distance_transform_edt(lab > 0), lab, range(1, n + 1))
    return np.isin(lab, 1 + np.flatnonzero(2 * inside * PITCH < width))


def set_strokes(text: str, style: Style) -> Strokes:
    """The word's strokes at castable gauges."""
    word = TS.shape(text, style.font)
    rasters, eye = _legible(word, style)
    if style.mode == "cut_out":     # before the spacing: a dot takes its place by its letter first
        if TS.FONTS[style.font].kufic and TS.is_arabic(word.text):     # two outside readers took a ha's foot for a dot
            raise LetteringError(f"lettering, cut out of {word.text!r}: kufic is not offered as a cut-out plate, its "
                                 f"letters read as others; raise or engrave it on a plate, or cut out in naskh")
        layered = _set_back(word)
        if layered:     # room for a hamza and rings, the same rows for every piece
            tall = int(math.ceil(5.0 / PITCH))
            for r in rasters:
                r.body, r.mask = (np.pad(m, ((tall, tall), (0, 0))) for m in (r.body, r.mask))
                r.parts = tuple(np.pad(q, ((tall, tall), (0, 0))) for q in r.parts)
                r.v0 -= tall * PITCH
            rasters = [_hamza(r) if set(r.text) & set("أإؤئ") else r for r in rasters]
        for r in rasters:
            r.marks = _seated(r.body, r.parts, repr(word.text), necked=not layered)
            if layered:
                r.marks = _gathered(r.marks)
            if r.hamza is not None:
                r.marks |= r.hamza
            if layered:     # the dots stand free: nothing between a dot and its letter is filled
                clean = _mouths_opened(_cleaned(r.body, r.body, GAUGES["cut_out"].eye))
                r.body = _closed(_calm(clean, int(round(-r.v0 / PITCH))), NOTCH) & ~r.marks     # no inside corner a file cannot work
                r.mask = r.body | r.marks
            else:
                r.mask = _cleaned(r.body | r.marks, r.body, GAUGES["cut_out"].eye)
                r.body = r.mask & ~(r.marks & ~r.body)
    layered = style.mode == "cut_out" and _set_back(word)
    cols = _columns(rasters, style, word.text, layered)
    pad = int(math.ceil((5.0 if layered else 1.0) / PITCH))     # room for the rings beside the ends
    split = _side_by_side(rasters, cols, pad)
    if layered:
        split = _onto_letters(_touching(split))
    masks = [b | m for b, m in split]
    letters = np.logical_or.reduce(masks)
    joints, bars, back, centres = np.zeros_like(letters), [], None, []
    if style.mode == "cut_out":
        eyes = np.logical_or.reduce([ndi.binary_fill_holes(b) & ~b for b, _ in split])
        base = pad + int(round(-rasters[0].v0 / PITCH))     # the row of the baseline
        rows = (base + int(0.5 * JOINT / PITCH), base + int(0.2 * style.height / PITCH))
        if layered:
            back, joints, centres = _held_from_behind(split, style, base, repr(word.text))
        else:
            joints, bars = _joints(masks, rows)
            joints |= _filled_slits(letters | (joints & ~eyes), GAUGES["cut_out"].eye)
        if layered:     # crevices where two things rest on each other, too small to cast or polish, filled
            joints |= _filled_slits(letters | joints, GAUGES["cut_out"].eye)
            joints |= _crevices(letters | joints)
        joints &= ~letters & (~eyes if not layered else True)
    i, j = np.nonzero(letters)
    if style.mirror:
        masks, joints = [m[:, ::-1] for m in masks], joints[:, ::-1]
        split, j = [(b[:, ::-1], m[:, ::-1]) for b, m in split], letters.shape[1] - 1 - j
    middle = np.array([j.min() + j.max() + 1, i.min() + i.max() + 1]) / 2 * PITCH
    size = np.array(letters.shape[::-1]) - 0.5      # half a cell less: Grid rounds the count up
    bails = [tuple((np.array([c + 0.5, r + 0.5]) * PITCH - middle).tolist()) for r, c in centres]
    return Strokes(word.text, SD.Grid(-middle, -middle + size * PITCH, PITCH),
                   [(r.text, m) for r, m in zip(rasters, masks)],
                   np.logical_or.reduce([b for b, _ in split]), np.logical_or.reduce([m for _, m in split]), joints,
                   eye, bails=bails, bars=bars, back=back)


# --- Bail eyes ------------------------------------------------------------------------------------------------

def _grown(s: Strokes, n: int) -> Strokes:
    """The same strokes on a grid with n more cells on every side (a one-layer plate)."""
    g = s.grid
    grid = SD.Grid(g.lo - n * PITCH, g.lo + (np.array(g.shape[::-1]) + n - 0.5) * PITCH, PITCH)
    return replace(s, grid=grid, pieces=[(t, np.pad(m, n)) for t, m in s.pieces],
                   bodies=np.pad(s.bodies, n), marks=np.pad(s.marks, n), joints=np.pad(s.joints, n))


def _holes(mask: np.ndarray) -> int:
    """The openings wide enough to stay open: a narrower crevice is filled."""
    return ndi.label(ndi.binary_fill_holes(mask) & ~mask & ~_filled_slits(mask, GAUGES["cut_out"].eye))[1]


def _with_bails(s: Strokes) -> Strokes:
    """Two eyes at one height, outside the first and the last letter, so the plate hangs level. Each stands NECK off
    every letter, dot and open eye on its own short neck to the end letter's stroke, at the height nearest the top where
    both sides can without shutting a letter's mouth (a new loop reads as another letter)."""
    if s.back is not None:      # an Arabic name has its rings already
        return s
    s = _grown(s, int(math.ceil(2.5 * (EYE_HOLE_R + EYE_WALL) / PITCH)))
    cut = (s.letters | s.joints) & ~_mouths_opened(s.letters | s.joints)    # also between two pieces
    s = replace(s, bodies=s.bodies & ~cut, marks=s.marks & ~cut, joints=s.joints & ~cut,
                pieces=[(t, m & ~cut) for t, m in s.pieces])
    metal = s.letters | s.joints
    eyes = ndi.binary_fill_holes(s.letters) & ~s.letters
    U, V = s.grid.centres()
    outer = EYE_HOLE_R + EYE_WALL
    ends = [s.bodies & (U < U[s.bodies].min() + 2.0), s.bodies & (U > U[s.bodies].max() - 2.0)]
    low = float(V[metal].mean()) + 0.1
    wanted = max(min(V[e].max() for e in ends) - EYE_WALL, low + 0.4)
    u_body, v_body = U[s.letters], V[s.letters]
    air = SD._disk(round(NECK / PITCH))
    near_marks = _dilated(s.marks, air)
    whole = _holes(_closed(metal, NOTCH))       # an eye that shuts a letter's mouth makes a new loop, another letter
    shutting = None     # the nearest height at which an eye would shut a mouth: only for a letter with no other
    for level in sorted(np.arange(low, v_body.max(), 0.1), key=lambda v: abs(v - wanted)):
        dv = v_body - level
        near = np.abs(dv) < outer + NECK
        if not near.any():
            continue
        half = np.sqrt((outer + NECK) ** 2 - dv[near] ** 2)
        centres = [(float((u_body[near] - half).min()), float(level)),
                   (float((u_body[near] + half).max()), float(level))]
        discs = [np.hypot(U - u, V - v) for u, v in centres]
        necks = [_neck(r <= outer, s.bodies, s.marks, JOINT) for r in discs]    # each eye to the end letter's stroke
        if any(n is None for n in necks):
            continue
        loops = [(r <= outer) | n for r, n in zip(discs, necks)]
        if any((near_marks & (r <= outer)).any() or (eyes & loop).any()
               for r, loop in zip(discs, loops)):
            continue
        if _holes(_closed(metal | loops[0] | loops[1], NOTCH)) == whole:
            break
        shutting = shutting or (centres, discs, loops)
    else:
        if shutting is None:
            raise LetteringError(f"lettering, bail eyes of {s.text!r}: no height at which both miss every dot and eye; "
                                 f"raise or engrave it on a plate")
        centres, discs, loops = shutting       # the é's aperture: every height of its ring closes it
    holes = (discs[0] < EYE_HOLE_R) | (discs[1] < EYE_HOLE_R)
    joints = (s.joints | loops[0] | loops[1]) & ~s.letters & ~holes
    metal = s.letters | joints      # the whole plate, joined: its corners are opened to what a file can work
    ringed = metal | ((loops[0] | loops[1]) & ~holes)
    fillet = _closed(ringed, FILLET) & ~_closed(metal, FILLET) & ~eyes      # only what the eye itself adds
    metal = _closed(ringed | fillet, NOTCH) & ~holes
    metal |= _filled_slits(metal, GAUGES["cut_out"].eye) & ~holes
    joints = metal & ~s.letters
    return replace(s, joints=joints, bails=centres)


# --- Solids ---------------------------------------------------------------------------------------------------

@dataclass
class LetteredPiece:
    solid: m3d.Manifold
    text: str
    style: Style
    strokes: Strokes
    chart: object               # relief.PlaneChart or relief.BandChart: w = 0 on the back or in the bore ...
    top: float                  # ... and the plain surface at w = top
    depth: float                # letters stand up or go in by this (0: cut out)
    report: dict
    at: tuple = (0.0, 0.0)      # (u, v) of the word's centre on the chart; `strokes` are already moved there
    mirror: bool = False       # cut right to left, for a seal; `strokes` are already mirrored

    def mesh(self) -> trimesh.Trimesh:
        return SD.seats.manifold_to_trimesh(self.solid)


def _distance(mask: np.ndarray, blur: float = 1.0) -> np.ndarray:
    """Signed distance (mm, negative inside) on relief's (u, v) sample order; `blur` cells of it take off the steps."""
    d = np.where(mask, 0.5 - ndi.distance_transform_edt(mask), ndi.distance_transform_edt(~mask) - 0.5)
    return ndi.gaussian_filter(d * PITCH, blur).T


def _slab(chart, grid: SD.Grid, d2: np.ndarray, w0: float, w1: float, edge: float, behind=None) -> m3d.Manifold:
    """The strokes from w0 to w1 over the chart, edges rounded; `behind` is (d2, w1) of metal held in one with them;
    with it, the strokes are their own plate from w0 and the other reaches from 0 to its w1."""
    n = np.array(d2.shape)
    lo = grid.lo + 2.5 * PITCH                          # relief.grid adds two samples before lo and after hi
    hi = lo + (n - 5) * PITCH

    def height(U, V, W, sl):
        out = relief.rounded_slab(d2[sl][:, :, None], W, w0, w1, edge)
        if behind is None:
            return out
        return np.minimum(out, relief.rounded_slab(behind[0][sl][:, :, None], W, 0.0, behind[1], edge))
    return relief.chart_solid(chart, height, [*lo, (w0 if behind is None else 0.0) - 0.1], [*hi, w1 + 0.1], PITCH)


def _one_body(solid: m3d.Manifold, what: str) -> m3d.Manifold:
    """The solid without slivers under 1 µm (an STL file would tear them open), or an error when it is not one closed
    body once written to a file and loaded again."""
    solid = solid.simplify(1e-3)
    parts = [p for p in solid.decompose() if abs(p.volume()) > 1e-3]
    if solid.status() != m3d.Error.NoError or len(parts) != 1:
        raise LetteringError(f"lettering, solid of {what}: {len(parts)} bodies instead of 1 ({solid.status()})")
    mesh = SD.seats.manifold_to_trimesh(parts[0])
    filed = trimesh.Trimesh(mesh.vertices.astype(np.float32), mesh.faces, process=True)      # corners merged as on load
    if not filed.is_watertight:
        raise LetteringError(f"lettering, solid of {what}: the file would not be closed ({len(mesh.faces)} faces)")
    return parts[0]


def _held(metal: np.ndarray, width: float, what: str) -> None:
    """Raises when the plate hangs together only by a neck narrower than `width`."""
    n = ndi.label(ndi.binary_opening(metal, SD._disk(int(0.5 * width / PITCH) - 2)))[1]   # two cells of grid error
    if n != 1:
        raise LetteringError(f"lettering, joints of {what}: {n} parts hang together by necks under {width:.2f} mm")


def _style(mode: str, font: str, height: float, stroke: float | None, mirror: bool = False) -> Style:
    floor = GAUGES[mode].stroke
    if stroke is not None and stroke < floor:
        raise LetteringError(f"lettering, stroke width: {stroke:.2f} is under the {mode} floor of {floor:.2f}")
    if mode == "cut_out" and font in TS.FONTS and not TS.FONTS[font].cut_out:
        raise LetteringError(f"lettering, cut out: {font} is not offered as a cut-out plate, its bridges would read as "
                             f"strokes; raise or engrave it on a plate, or cut out in naskh")
    least = TS.FONTS[font].least if font in TS.FONTS else 0.0
    if height < least:
        raise LetteringError(f"lettering, letter height: {height:.2f} is under the {least:.1f} that {font} needs for "
                             f"its tapered strokes")
    return Style(mode, font, float(height), float(stroke or floor), mirror)


def _report(p: LetteredPiece) -> LetteredPiece:
    lo, hi = np.reshape(p.solid.bounding_box(), (2, 3))
    s = SD.stroke_stats(p.strokes.letters, PITCH, stroke_floor=p.style.stroke)
    p.report |= {"text": p.text, "mode": p.style.mode, "letter_height_mm": round(p.style.height, 2),
                 "stroke_mm": s["stroke_width_mm"], "eye_mm": round(min(p.strokes.eye_mm, 99.0), 2),
                 "depth_mm": round(p.depth, 2), "size_mm": [round(float(x), 2) for x in hi - lo],
                 "volume_mm3": round(p.solid.volume(), 1)}
    return p


def name_plate(text: str, height: float = 8.0, thickness: float | None = None, font: str = "script",
               stroke: float | None = None) -> LetteredPiece:
    """The name cut out of sheet: letters, dots and accents in one closed body with a bail eye at each end. An Arabic
    name is 1.4 thick, its holding metal 0.8 thick behind the front face."""
    layered = any(TS.is_arabic(c) for c in text)
    least = FRONT + BACK - FUSE
    thickness = thickness or (least if layered else 1.2)
    if layered and thickness < least - 1e-9:
        raise LetteringError(f"lettering, name plate: {thickness:.2f} thick, under {least:.2f}: the letters' {FRONT:.2f} "
                             f"plate and the {BACK:.2f} bar behind it")
    if thickness < _PIERCED["bridge"]:
        raise LetteringError(f"lettering, name plate: {thickness:.2f} thick, under {_PIERCED['bridge']:.2f}")
    style = _style("cut_out", font, height, stroke)
    strokes = _with_bails(set_strokes(text, style))
    for length, angle in strokes.bars:
        if length > TOUCH and angle > SLANT:
            raise LetteringError(f"lettering, name plate of {text!r}: it needs a bridge {length:.1f} long at {angle:.0f} "
                                 f"degrees that would read as a stroke; raise or engrave it on a plate")
    metal = strokes.letters | strokes.joints
    whole = metal if strokes.back is None else metal | strokes.back
    _held(whole, _PIERCED["bridge"], repr(text))
    chart = relief.PlaneChart(ex=(1, 0, 0), ey=(0, 0, 1))
    if strokes.back is None:
        solid = _slab(chart, strokes.grid, _distance(metal), 0.0, thickness, EDGE_R)
    else:       # the outline is smoothed: the font's curves come in short straight pieces that ribbed the walls
        solid = _slab(chart, strokes.grid, _distance(metal, 4.0), thickness - FRONT, thickness, 0.18,
                      (_distance(strokes.back, 4.0), BACK))
    V = strokes.grid.centres()[1]
    return _report(LetteredPiece(
        _one_body(solid, repr(text)), strokes.text, style, strokes, chart, thickness, 0.0,
        {"bails": [[round(float(c), 2) for c in b] for b in strokes.bails], "bail_hole_mm": 2 * EYE_HOLE_R,
         "bails_above_centre_mm": round(float(strokes.bails[0][1] - V[metal].mean()), 2)}))


def cut_depth(strokes: Strokes, style: Style) -> float:
    """How far raised letters stand up, or engraved ones go in."""
    gauge = GAUGES[style.mode]
    wide = SD.RULES["aspect_max"] * style.stroke
    return min(gauge.depth, wide) if style.mode == "raised" else min(gauge.depth, wide, strokes.eye_mm)


def moved(s: Strokes, at) -> Strokes:
    """The same strokes centred at `at` instead of (0, 0)."""
    g = s.grid
    return replace(s, grid=SD.Grid(g.lo + at, g.lo + at + (np.array(g.shape[::-1]) - 0.5) * g.pitch, g.pitch))


def mirrored(s: Strokes) -> Strokes:
    """The same strokes right to left, as a seal is cut."""
    return replace(s, pieces=[(t, m[:, ::-1]) for t, m in s.pieces], bodies=s.bodies[:, ::-1], joints=s.joints[:, ::-1],
                   back=None if s.back is None else s.back[:, ::-1])


def _apply(plain: m3d.Manifold, chart, top: float, thickness: float, strokes: Strokes, style: Style):
    """The word raised from or cut into a plain solid with its surface at w = top. → (solid, depth of the letters)"""
    d2, what, depth = _distance(strokes.letters), repr(strokes.text), cut_depth(strokes, style)
    if style.mode == "raised":
        return _one_body(plain + _slab(chart, strokes.grid, d2, top - EMBED, top + depth, 0.1), what), depth
    under = SD.RULES["metal_under_min"]
    if thickness - depth < under:
        raise LetteringError(f"lettering, engraving of {what}: {thickness - depth:.2f} left under a {depth:.2f} deep cut, "
                             f"under {under:.2f}; it needs metal {under + depth:.2f} thick")
    return _one_body(plain - _slab(chart, strokes.grid, d2, top - depth, top + 0.5, 0.1), what), depth


def _surface_style(mode: str, font: str, height: float, stroke: float | None) -> Style:
    if mode not in ("raised", "engraved"):
        raise LetteringError(f"lettering, mode: {mode!r} is not raised or engraved")
    return _style(mode, font, height, stroke)


def _ink_size(strokes: Strokes) -> np.ndarray:
    """Width and height of the letters."""
    i, j = np.nonzero(strokes.letters)
    return np.array([np.ptp(j) + 1, np.ptp(i) + 1]) * PITCH


def lettered_plate(text: str, mode: str, height: float = 4.0, thickness: float = 1.5, font: str = "naskh",
                   stroke: float | None = None, mirror: bool = False) -> LetteredPiece:
    """A bar pendant with the word raised or engraved on it and a bail eye at each end. mirror: a seal."""
    style = replace(_surface_style(mode, font, height, stroke), mirror=mirror)
    strokes = set_strokes(text, style)
    a, b = (float(x) for x in _ink_size(strokes) / 2 + 2 * MARGIN)
    x = a + EYE_HOLE_R
    chart = relief.PlaneChart(ex=(1, 0, 0), ey=(0, 0, 1))

    def field(U, V, W, sl):
        d = relief.rect_sdf(U, V, a, b, 0.3 * b)
        for side in (-1, 1):
            r = np.hypot(U - side * x, V)
            d = np.maximum(np.minimum(d, r - EYE_HOLE_R - EYE_WALL), EYE_HOLE_R - r)
        return relief.rounded_slab(d, W, 0.0, thickness, EDGE_R)
    end = x + EYE_HOLE_R + EYE_WALL
    side = max(b, EYE_HOLE_R + EYE_WALL)
    plain = relief.chart_solid(chart, field, [-end, -side, 0.0], [end, side, thickness], 2 * PITCH)
    solid, depth = _apply(plain, chart, thickness, thickness, strokes, style)
    return _report(LetteredPiece(solid, strokes.text, style, strokes, chart, thickness, depth,
                                 {"bails": [[round(-x, 2), 0.0], [round(x, 2), 0.0]], "bail_hole_mm": 2 * EYE_HOLE_R}))


def _band(id_mm: float, width: float, thickness: float, edge: float = 0.25) -> m3d.Manifold:
    """A plain ring, flat inside, its edges rounded; finger axis Y."""
    r0 = id_mm / 2
    core = m3d.CrossSection.square((thickness - 2 * edge, width - 2 * edge)).translate((r0 + edge, edge - width / 2))
    profile = core.offset(edge, m3d.JoinType.Round, circular_segments=32)
    return profile.revolve(512).rotate((-90, 0, 0))


def lettered_band(text: str, mode: str, id_mm: float, width: float = 5.0, thickness: float = 1.7,
                  font: str = "naskh", height: float | None = None, stroke: float | None = None) -> LetteredPiece:
    """A ring with the word on its outside, centred at the top. height: None makes them as large as the band has room for."""
    room = np.array([MAX_ARC * math.pi * (id_mm + 2 * thickness), width - 2 * MARGIN])      # along and across the band
    style = _surface_style(mode, font, height or room[1], stroke)
    strokes = set_strokes(text, style)
    if height is None:      # the size follows the letter height, all but the strokes held at the floor: two steps settle
        for _ in range(3):
            style = replace(style, height=style.height * float((room / _ink_size(strokes)).min()) * 0.995)
            strokes = set_strokes(text, style)
    for size, limit, what in zip(_ink_size(strokes), room, ("long", "tall")):
        if size > limit:
            raise LetteringError(f"lettering, ring of {text!r}: the word is {size:.1f} {what} and the band has room for "
                                 f"{limit:.1f} (inside diameter {id_mm:.1f}, width {width:.1f})")
    chart = relief.BandChart(id_mm / 2 + thickness)         # u is measured on the outside, where the letters are
    solid, depth = _apply(_band(id_mm, width, thickness), chart, 0.0, thickness, strokes, style)
    return _report(LetteredPiece(solid, strokes.text, style, strokes, chart, 0.0, depth, {}))


# --- Reading the finished file --------------------------------------------------------------------------------

def _flat(mesh: trimesh.Trimesh, chart) -> np.ndarray:
    """The mesh's triangles in the chart's (u, v, w). A ring is unrolled from its top; the triangles across the seam at
    the bottom, opposite the word, are left out."""
    tri = np.asarray(mesh.triangles, float)
    if isinstance(chart, relief.PlaneChart):
        return (tri - chart.o) @ np.stack([chart.ex, chart.ey, chart.ez], 1)
    x, y, z = np.moveaxis(tri, -1, 0)
    th = np.arctan2(x, z)
    keep = np.ptp(th, axis=1) < math.pi
    return np.stack([th * chart.r0, y, np.hypot(x, z) - chart.r0], -1)[keep]


def _surface(mesh: trimesh.Trimesh, chart, step: float):
    """The height w of the outermost metal over a (u, v) grid, -inf where there is none. → (grid, heights)"""
    cross, uv = mesh_rays.lattice(_flat(mesh, chart), step)
    w = np.full(cross.n_rays, -np.inf)
    np.maximum.at(w, cross.ray, cross.dist)
    columns = len(np.unique(uv[:, 0]))
    w = w.reshape(columns, -1).T
    lo = uv[0] - step / 2
    return SD.Grid(lo, lo + (np.array(w.shape[::-1]) - 0.5) * step, step), w


def _measured(w: np.ndarray, p: LetteredPiece, step: float) -> np.ndarray:
    """The cells that belong to letters: any metal of a cut-out plate, what stands above or lies below the surface."""
    if p.style.mode == "cut_out":      # of a layered name, the front alone is read
        return np.isfinite(w) if p.strokes.back is None else w > p.top - SETBACK / 2
    if p.style.mode == "raised":
        return w > p.top + p.depth / 2
    n = int(round(0.3 / step))      # the rounded edge of the plate lies lower too
    inner = ndi.binary_erosion(w > p.top - p.depth - 0.1, SD._disk(n))
    return inner & (w < p.top - p.depth / 2)


def _on(grid: SD.Grid, source: SD.Grid, mask: np.ndarray) -> np.ndarray:
    """A mask looked up at the centres of another grid's cells; False outside."""
    U, V = grid.centres()
    j, i = (np.floor((a - o) / source.pitch).astype(int) for a, o in zip((U, V), source.lo))
    inside = (i >= 0) & (j >= 0) & (i < source.shape[0]) & (j < source.shape[1])
    out = np.zeros(grid.shape, bool)
    out[inside] = mask[i[inside], j[inside]]
    return out


def read_back(mesh: trimesh.Trimesh, p: LetteredPiece, text: str | None = None, step: float = 0.04) -> dict:
    """Is `text` (default: the piece's own) what stands on the mesh? The strokes are measured with rays and compared
    with the word set again from the text. Every piece must be there, with nothing that makes it another letter."""
    want = set_strokes(p.text if text is None else text, p.style)
    want = moved(mirrored(want) if p.mirror else want, p.at)
    grid, w = _surface(mesh, p.chart, step)
    # only the word's own patch of the chart: a rim or a claw elsewhere on the piece is no letter
    patch = _on(grid, p.strokes.grid, np.ones(p.strokes.grid.shape, bool))
    seen = _measured(w, p, step) & patch
    if p.style.mode == 'engraved':      # a cut letter has the face round it; low metal that runs out of the patch is
        lab, _ = ndi.label(seen)        # the face's own edge (a signet's table), not a letter
        seen &= ~np.isin(lab, np.unique(lab[patch & ~ndi.binary_erosion(patch)]))
    allowed = _on(grid, p.strokes.grid, ndi.binary_dilation(p.strokes.joints, _disc(SD.INK_TOL)))
    targets = [(t, _on(grid, want.grid, m)) for t, m in want.pieces]
    letters = np.logical_or.reduce([m for _, m in targets])
    whole = SD.ink_match(seen, letters, step, allowed)
    near = np.argmin([ndi.distance_transform_edt(~m) for _, m in targets], axis=0)      # each cell's nearest piece
    pieces = [{"piece": t} | SD.ink_match(seen & ((near == k) | m), m, step, allowed | (near != k))
              for k, (t, m) in enumerate(targets)]
    ok = whole["ok"] and whole["iou"] >= READ_WHOLE and all(q["ok"] and q["iou"] >= READ_PIECE for q in pieces)
    stats = SD.stroke_stats(seen, step, stroke_floor=p.style.stroke) if seen.any() else {}
    return {"text": want.text, "ok": bool(ok), "whole": whole, "pieces": pieces,
            "stroke_mm": stats.get("stroke_width_mm")}
