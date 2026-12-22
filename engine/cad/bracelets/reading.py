"""DesignSpec -> Design: which family, which stones at which calibrated sizes, which surface, and every element of
the reading that no bracelet builder makes (listed in `unbuilt`, never dropped silently)."""
from __future__ import annotations

import re

import recommend as R

from .model import BraceletError, Design, Gem, Order

# words in the piece type / subtypes / techniques / notes / findings -> the surface or family (whole words only)
_SURFACE_WORDS = {"braid": ("braid", "braided", "plait", "plaited", "woven", "weave"),
                  "rope": ("rope", "twisted")}
# a "mixed" group is cycled through GLBR-0013's repeating sequence of cuts, with each cut's length / width
MIXED_CYCLE = (("oval", 1.0, 0.8), ("pear", 1.25, 0.8), ("emerald", 1.0, 0.75), ("heart", 1.0, 1.0),
               ("round", 1.0, 1.0))
_UNBUILT = {"relief.figurative": "figurative relief (general body / figure path, briefs 01, 02)",
            "texture.hammered": "hammered texture (brief 08)", "texture.scale": "scale texture (brief 08)",
            "granulation": "granulation (ornament)", "engraving.hand": "hand engraving (brief 08)",
            "engraving.machine": "machine engraving (brief 08)", "safety_catch": "safety catch (brief 15)",
            "finding.safety_catch": "safety catch (brief 15)"}


def _words(spec) -> str:
    bits = [spec.piece.type, *spec.piece.subtypes, *spec.techniques, *spec.motifs, spec.notes or ""]
    bits += [f"{f.type} {f.detail}" for f in spec.findings]
    return " ".join(map(str, bits)).lower()


def _has(text: str, words) -> str | None:
    return next((w for w in words if re.search(rf"\b{re.escape(w)}\b", text)), None)


def _kind(spec, text: str) -> tuple[str, str]:
    t = spec.piece.type
    types = (t, *spec.piece.subtypes)
    for prefix, kind in (("bracelet.tennis", "tennis"), ("bracelet.line", "line"), ("bracelet.station", "station"),
                         ("bracelet.charm", "charm"), ("bracelet.cuff", "cuff"),
                         ("bracelet.bangle.hinged", "bangle_hinged"), ("bracelet.bangle.slip_on", "bangle_slip_on"),
                         ("bracelet.bangle", "bangle_slip_on")):
        if any(x.startswith(prefix) for x in types[:1]):
            return kind, f"piece type {t}"
    if t.startswith(("bracelet.link", "bracelet.bolo")):
        if _has(text, ("curb", "cuban")):
            return "curb", "a curb link"
        if _has(text, _SURFACE_WORDS["braid"]):
            return "strip", "a woven strip"
        if any(g.arrangement in ("cluster", "halo") for g in spec.stones):
            return "station", "links made of stone clusters"
        if any(g.arrangement == "line" for g in spec.stones):
            return "line", "links carrying a line of stones"
        return "cable", f"{t}: oval cable links"
    raise BraceletError(f"reading: {t!r} is not a bracelet type this builder knows")


def _surface(spec, text: str) -> tuple[str, str]:
    for surface, words in _SURFACE_WORDS.items():
        word = _has(text, words)
        if word:
            return surface, f"the reading says {word!r}"
    if any(g.arrangement == "pave_field" for g in spec.stones):
        return "pave", "a pave field was read"
    return "plain", "no surface technique read"


def read(spec, order: Order = Order(), karat: int = 18) -> Design:
    if spec.piece.category != "bracelet":
        raise BraceletError(f"reading: category {spec.piece.category!r} is not a bracelet")
    text = _words(spec)
    kind, why = _kind(spec, text)
    decisions = [("family", kind, why)]
    surface, why = _surface(spec, text)
    decisions.append(("surface", surface, why))
    rec = R.recommend(spec, karat=karat)
    main = spec.main_stone()
    order_of = sorted(range(len(spec.stones)), key=lambda i: spec.stones[i] is not main)
    gems = []
    for i in order_of:
        g, size = spec.stones[i], rec.stones[i]["size"]
        material = "diamond" if g.colour in ("colourless", "white") else g.colour
        L, W = float(size["length"]), float(size["width"])
        if g.shape == "mixed":
            n = len(MIXED_CYCLE)
            gems += [Gem(g.role, shape, round(L * fl, 2), round(L * fw, 2), (g.count + n - 1 - k) // n, g.setting,
                         g.arrangement, material) for k, (shape, fl, fw) in enumerate(MIXED_CYCLE)]
            decisions.append(("stones", "mixed cuts cycled " + ", ".join(c[0] for c in MIXED_CYCLE), "GLBR-0013"))
        else:
            gems.append(Gem(g.role, g.shape, L, W, int(g.count), g.setting, g.arrangement, material))
        decisions.append(("stones", f"{g.count} x {g.shape} {size['length']}x{size['width']}", str(size["rule"])))
    found = [*spec.techniques, *(f.type for f in spec.findings)]
    unbuilt = tuple(dict.fromkeys(_UNBUILT[x] for x in found if x in _UNBUILT))
    return Design(kind, order, tuple(gems), int(karat), surface, frozenset(f.type for f in spec.findings),
                  tuple(decisions), unbuilt)
