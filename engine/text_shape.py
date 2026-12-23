"""Text to outlines: whole words shaped by HarfBuzz, so letters join, kern and run in the right direction.

    word = shape("سارة", "naskh")      # → Word: its pieces from left to right, outlines at cap height 1
    units("Sara سارة")                  # → the parts a line of text is set from, left to right

A **piece** is what one stroke of the pen makes: letters that touch, with their dots and accents ("سا", "ر", "ة"). The
Unicode bidirectional algorithm (python-bidi) orders runs of different direction; HarfBuzz picks the joined letter
forms, the ligatures and the places of the marks. Each run is drawn in a font that has its script (FONTS). A character
the font does not have raises LetteringError with the character and the font: never an empty box.

Lengths are in cap heights: the height of the font's own H is 1, the baseline is y = 0. In the Arabic fonts the
alif fixes the unit instead, so one letter height gives an alif of the same height in every script.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import uharfbuzz as hb
from bidi import algorithm as bidi

FONT_DIR = Path(__file__).resolve().parent / "fonts"
CURVE_STEPS = 12    # straight pieces per outline curve: under 0.001 cap heights from the true curve


class LetteringError(ValueError):
    """A text cannot be set. The message names the step, the part and the number."""


@dataclass(frozen=True)
class Font:
    """One vendored font file (engine/fonts/README.md has the licences) and the weight a variable font is set to."""
    file: str
    weight: int | None = None
    arabic: bool = False
    pull: float = 0.5       # how far a cut-out plate may move its pieces together, × the letter height
    least: float = 0.0      # the smallest letter height
    cut_out: bool = True    # offered as a cut-out plate
    kufic: bool = False     # its dots are set as rhombs side by side, clear of the letters


FONTS = {
    "script": Font("Pacifico-Regular.ttf"),
    "naskh": Font("NotoNaskhArabic.ttf", 700, True),     # Arabic, with a bold Latin serif of the same project
    # their letters and dots stack and cascade: moved far, they slide into each other and the word stops being the script
    "kufic": Font("ReemKufi.ttf", 700, True, 0.1, kufic=True),
    # no level baseline: a cut-out would need slanted bridges, which read as strokes the word does not have
    "ruqah": Font("ArefRuqaa-Bold.ttf", arabic=True, cut_out=False),
    # its tapered tails measure under the stroke floor in smaller letters
    "nastaliq": Font("NotoNastaliqUrdu.ttf", 700, True, least=4.5, cut_out=False),
}
ARABIC_FONT = "naskh"       # for the Arabic of a text whose font is a Latin one


@dataclass(frozen=True)
class Glyph:
    cluster: int                    # index of its first character in the text
    outline: m3d.CrossSection


@dataclass(frozen=True)
class Piece:
    """Letters that touch, with their marks: characters start..end of the text."""
    text: str
    start: int
    outline: m3d.CrossSection


@dataclass(frozen=True)
class Word:
    text: str
    pieces: tuple[Piece, ...]       # from left to right
    advance: float

    @property
    def outline(self) -> m3d.CrossSection:
        return m3d.CrossSection.batch_boolean([p.outline for p in self.pieces], m3d.OpType.Add)


# --- Characters and direction ---------------------------------------------------------------------------------

def normal(text: str) -> str:
    """The composed form (e + accent → é), the form every comparison of texts uses."""
    return unicodedata.normalize("NFC", text)


def is_arabic(text: str) -> bool:
    return any("ARABIC" in unicodedata.name(c, "") for c in text)


def _levels(text: str) -> list[int]:
    """The bidirectional embedding level of every character: odd = right to left."""
    kept = [i for i, c in enumerate(text) if unicodedata.bidirectional(c) != "BN"]      # joiners have no direction
    plain = "".join(text[i] for i in kept)
    store = bidi.get_empty_storage()
    store["base_level"] = bidi.get_base_level(plain)
    store["base_dir"] = "LR"[store["base_level"]]
    bidi.get_embedding_levels(plain, store)
    bidi.explicit_embed_and_overrides(store)
    bidi.resolve_weak_types(store)
    bidi.resolve_neutral_types(store, False)
    bidi.resolve_implicit_levels(store, False)
    if len(store["chars"]) != len(plain):
        raise LetteringError(f"lettering, direction of {text!r}: it holds explicit direction marks, remove them")
    levels, known = [0] * len(text), dict(zip(kept, (c["level"] for c in store["chars"])))
    for i in range(len(text)):
        levels[i] = known.get(i, levels[i - 1] if i else store["base_level"])
    return levels


@dataclass(frozen=True)
class Run:
    start: int
    end: int
    rtl: bool
    arabic: bool


def runs(text: str) -> list[Run]:
    """Stretches of one direction and one script, from left to right as they are read off the piece."""
    levels, script, last = _levels(text), [], None
    for c in text:                                  # spaces, digits and signs go with the letters before them
        if is_arabic(c):
            last = True
        elif unicodedata.category(c)[0] == "L":
            last = False
        script.append(last)
    first = next((s for s in script if s is not None), False)
    script = [first if s is None else s for s in script]
    out, start = [], 0
    for i in range(1, len(text) + 1):
        if i == len(text) or (levels[i], script[i]) != (levels[start], script[start]):
            out.append((levels[start], Run(start, i, bool(levels[start] % 2), script[start])))
            start = i
    for level in range(max((lv for lv, _ in out), default=0), 0, -1):       # rule L2: highest level first
        i = 0
        while i < len(out):
            j = i
            while j < len(out) and out[j][0] >= level:
                j += 1
            out[i:j] = out[i:j][::-1]
            i = max(j, i + 1)
    return [run for _, run in out]


# --- HarfBuzz -------------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _hb_font(name: str) -> tuple[hb.Font, float]:
    """The font and its unit of length in font units: the cap height, or for Arabic fonts the alif scaled to naskh."""
    if name not in FONTS:
        raise LetteringError(f"lettering, font: {name!r} is not one of {sorted(FONTS)}")
    spec = FONTS[name]
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(FONT_DIR / spec.file))))
    if spec.weight:
        font.set_variations({"wght": spec.weight})
    if not spec.arabic or name == ARABIC_FONT:
        return font, float(_glyph_outline(font, font.get_nominal_glyph(ord("H"))).bounds()[3])
    naskh, cap = _hb_font(ARABIC_FONT)
    return font, _alif(font) * cap / _alif(naskh)


class _Pen:
    """Collects a glyph's contours as polylines."""

    def __init__(self):
        self.contours: list[list] = []

    def move(self, x, y, _):
        self.contours.append([(x, y)])

    def line(self, x, y, _):
        self.contours[-1].append((x, y))

    def quadratic(self, cx, cy, x, y, _):
        self._curve((cx, cy), (x, y))

    def cubic(self, ax, ay, bx, by, x, y, _):
        self._curve((ax, ay), (bx, by), (x, y))

    def _curve(self, *points):
        """de Casteljau through the last point and `points`."""
        t = np.linspace(0, 1, CURVE_STEPS + 1)[1:, None]
        p = [np.asarray(q, float)[None] for q in (self.contours[-1][-1], *points)]
        while len(p) > 1:
            p = [(1 - t) * a + t * b for a, b in zip(p, p[1:])]
        self.contours[-1] += [tuple(q) for q in p[0]]


def _draw_funcs() -> hb.DrawFuncs:
    f = hb.DrawFuncs()
    f.set_move_to_func(lambda x, y, pen: pen.move(x, y, None))
    f.set_line_to_func(lambda x, y, pen: pen.line(x, y, None))
    f.set_quadratic_to_func(lambda cx, cy, x, y, pen: pen.quadratic(cx, cy, x, y, None))
    f.set_cubic_to_func(lambda ax, ay, bx, by, x, y, pen: pen.cubic(ax, ay, bx, by, x, y, None))
    f.set_close_path_func(lambda pen: None)
    return f


_DRAW = _draw_funcs()


def _glyph_outline(font: hb.Font, gid: int) -> m3d.CrossSection:
    pen = _Pen()
    font.draw_glyph(gid, _DRAW, pen)
    rings = [np.asarray(c, float) for c in pen.contours if len(c) >= 3]
    return m3d.CrossSection(rings, m3d.FillRule.NonZero) if rings else m3d.CrossSection()


def _alif(font: hb.Font) -> float:
    """The height of an isolated alif as shaped: some fonts keep nothing at its nominal glyph."""
    buf = hb.Buffer()
    buf.add_str("\u0627")
    buf.guess_segment_properties()
    hb.shape(font, buf)
    boxes = np.array([_glyph_outline(font, i.codepoint).translate((0, p.y_offset)).bounds()
                      for i, p in zip(buf.glyph_infos, buf.glyph_positions)])
    boxes = boxes[np.isfinite(boxes).all(1)]
    return float(boxes[:, 3].max() - boxes[:, 1].min())


def _shape_run(text: str, run: Run, name: str, x: float) -> tuple[list[Glyph], float]:
    """The run's glyphs in cap heights from pen position x, and the pen position after it."""
    font, cap = _hb_font(name)
    buf = hb.Buffer()
    buf.add_str(text, run.start, run.end - run.start)     # the whole text is context, clusters index into it
    buf.guess_segment_properties()
    buf.direction = "rtl" if run.rtl else "ltr"
    # Reem Kufi's required ligatures stack the dots of a yeh over a jeem, where they read as another letter
    hb.shape(font, buf, {"rclt": False} if FONTS[name].kufic else None)
    out, dots = [], []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        c = text[info.cluster]
        if info.codepoint == 0:
            raise LetteringError(f"lettering, glyphs of {text!r}: the font {FONTS[name].file} has no {c!r} "
                                 f"(U+{ord(c):04X} {unicodedata.name(c, 'unnamed')})")
        gid, glyph = info.codepoint, font.glyph_to_string(info.codepoint)
        if FONTS[name].kufic and glyph.startswith("twodotsvertical"):
            gid = font.glyph_from_string(glyph.split(".")[0].replace("vertical", "horizontal"))
        shape_ = _glyph_outline(font, gid)
        if not shape_.is_empty():
            at = (x + pos.x_offset / cap, pos.y_offset / cap)
            placed = Glyph(info.cluster, shape_.scale((1 / cap, 1 / cap)).translate(at))
            (dots if FONTS[name].kufic and "dot" in glyph and "Dotless" not in glyph else out).append(placed)
            if dots and dots[-1] is placed:
                dots[-1] = (placed, -1 if "below" in glyph else 1 if "above" in glyph else 0)
        x += pos.x_advance / cap
    return out + _rhombs(dots, out), x


def _rhombs(dots: list[tuple[Glyph, int]], letters: list[Glyph]) -> list[Glyph]:
    """Each round dot as a rhomb, moved up or down (way) until it stands clear of every letter and other dot."""
    ink = m3d.CrossSection.batch_boolean([g.outline for g in letters], m3d.OpType.Add)
    out = []
    for dot, way in dots:
        boxes = [(r.min(0), r.max(0)) for r in map(np.asarray, dot.outline.to_polygons())]
        rhombs = []
        for lo, hi in boxes:
            (cx, cy), r = (lo + hi) / 2, 0.58 * float((hi - lo).max())
            rhombs.append(m3d.CrossSection([[(cx + r, cy), (cx, cy + r), (cx - r, cy), (cx, cy - r)]]))
        placed = m3d.CrossSection.batch_boolean(rhombs, m3d.OpType.Add)
        while way and not (placed.offset(0.12, m3d.JoinType.Round) ^ ink).is_empty():
            placed = placed.translate((0, 0.02 * way))
        ink += placed
        out.append(Glyph(dot.cluster, placed))
    return out


def _pieces(text: str, glyphs: list[Glyph], breaks: set[int]) -> list[Piece]:
    """Glyphs that share a cluster or touch, joined. breaks: indexes where a new run starts (never joined over)."""
    owner = list(range(len(glyphs)))

    def root(i):
        while owner[i] != i:
            i = owner[i]
        return i
    for i, a in enumerate(glyphs):
        for j in range(i + 1, len(glyphs)):
            b = glyphs[j]
            if a.cluster == b.cluster or not (a.outline ^ b.outline).is_empty():
                owner[root(j)] = root(i)
    groups: dict[int, list[Glyph]] = {}
    for i, g in enumerate(glyphs):
        groups.setdefault(root(i), []).append(g)
    starts = sorted({g.cluster for g in glyphs} | breaks | {i for i, c in enumerate(text) if c == " "} | {len(text)})
    out = []
    for members in groups.values():
        chars = sorted({k for g in members for k in range(g.cluster, starts[starts.index(g.cluster) + 1])})
        outline = m3d.CrossSection.batch_boolean([g.outline for g in members], m3d.OpType.Add)
        out.append(Piece("".join(text[k] for k in chars), chars[0], outline))
    return sorted(out, key=lambda p: p.outline.bounds()[0] + p.outline.bounds()[2])


@lru_cache(maxsize=256)
def shape(text: str, font: str = "naskh") -> Word:
    """The text set on one line in `font`; a Latin font leaves the Arabic to ARABIC_FONT."""
    text = normal(text).strip()
    if not text:
        raise LetteringError("lettering, text: it is empty")
    arabic = font if font in FONTS and FONTS[font].arabic else ARABIC_FONT
    glyphs, x, order = [], 0.0, runs(text)
    for run in order:
        more, x = _shape_run(text, run, arabic if run.arabic else font, x)
        glyphs += more
    if not glyphs:
        raise LetteringError(f"lettering, glyphs of {text!r}: nothing to draw")
    return Word(text, tuple(_pieces(text, glyphs, {r.start for r in order})), x)


@lru_cache(maxsize=256)
def units(text: str) -> tuple[tuple[str, int], ...]:
    """(part, index of its first character) from left to right: every Latin character on its own, every joined piece
    of Arabic as a whole (its letters cannot be set apart), every space."""
    text = normal(text)
    out = []
    for run in runs(text):
        if not run.arabic:
            out += [(text[i], i) for i in range(run.start, run.end)][::-1 if run.rtl else 1]
            continue
        words, start = [], run.start
        for i in range(run.start, run.end + 1):
            if i == run.end or text[i] == " ":
                if i > start:
                    word = _shape_run(text, Run(start, i, run.rtl, True), ARABIC_FONT, 0.0)[0]
                    words.append([(p.text, p.start) for p in _pieces(text, word, {start, i})])
                if i < run.end:
                    words.append([(" ", i)])
                start = i + 1
        out += [u for w in (words[::-1] if run.rtl else words) for u in w]
    return tuple(out)
