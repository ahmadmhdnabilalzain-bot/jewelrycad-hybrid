"""DesignSpec -> Design: which family, which stones at which calibrated sizes, which surface, and every element of
the reading that no bracelet builder makes (listed in `unbuilt`, never dropped silently)."""
from __future__ import annotations

import re
from dataclasses import replace

import recommend as R

from .model import BANGLE_KINDS, BEADED_BOX, BraceletError, Design, Gem, Order

ANKLET_MM = 240.0  # taxonomy bracelet.anklet: 9-10 in fits most adult women
# the finest cable a casting gives: below 0.87 its links come closer than the 0.3 mm casting gap (chain.cable_link)
ANKLET_WIRE_MM = 0.9

# words in the piece type / subtypes / techniques / notes / findings -> the surface or family (whole words only)
_SURFACE_WORDS = {"braid": ("braid", "braided", "plait", "plaited", "woven", "weave"),
                  "rope": ("rope", "twisted")}
DOUBLE_STRAND = "second chain strand (on the bench list; one strand is modelled)"
# each cut's length and width as shares of the group's read size
CUT_ASPECT = {"round": (1.0, 1.0), "oval": (1.0, 0.8), "pear": (1.25, 0.8), "emerald": (1.0, 0.75),
              "heart": (1.0, 1.0), "marquise": (1.6, 0.8), "princess": (1.0, 1.0), "baguette": (1.5, 0.6),
              "cushion": (1.0, 1.0)}
# a "mixed" group that names fewer than two cuts is cycled through these (GLBR-0013's sequence)
MIXED_DEFAULT = ("oval", "pear", "emerald", "heart", "round")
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
    if t.startswith(("bracelet.tennis", "bracelet.line")) and any(g.arrangement == "cluster" for g in spec.stones):
        return "station", f"{t}, but its stones are read in clusters"
    for prefix, kind in (("bracelet.tennis", "tennis"), ("bracelet.line", "line"), ("bracelet.station", "station"),
                         ("bracelet.charm", "charm"), ("bracelet.cuff", "cuff"),
                         ("bracelet.bangle.hinged", "bangle_hinged"), ("bracelet.bangle.slip_on", "bangle_slip_on"),
                         ("bracelet.bangle", "bangle_slip_on")):
        if any(x.startswith(prefix) for x in types[:1]):
            return kind, f"piece type {t}"
    if t.startswith(("bracelet.link", "bracelet.bolo", "bracelet.anklet")):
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


def _mixed_cuts(detail: str) -> tuple:
    """The cuts a mixed group names, in the order named (GLBR-0013: "round, oval, pear, ..."), else MIXED_DEFAULT."""
    found = [(m.start(), cut) for cut in CUT_ASPECT for m in [re.search(rf"\b{cut}\b", detail.lower())] if m]
    return tuple(cut for _, cut in sorted(found)) if len(found) > 1 else MIXED_DEFAULT


def _head(group) -> str:
    """BEADED_BOX for a round claw-set stone read in a box with beaded posts, else the setting's own head."""
    detail = (group.setting_detail or "").lower()
    boxed = _has(detail, ("box",)) and _has(detail, ("bead", "beads", "beaded"))
    return BEADED_BOX if boxed and group.setting == "prong" and group.shape == "round" else ""


def _unbuilt(spec, kind: str, gems: list) -> tuple:
    """Everything read that no bracelet builder makes."""
    out = [_UNBUILT[x] for x in [*spec.techniques, *(f.type for f in spec.findings)] if x in _UNBUILT]
    if kind in BANGLE_KINDS and any(g.head == BEADED_BOX for g in gems):  # its beads are the granules
        out = [x for x in out if x != _UNBUILT["granulation"]]
    if "clasp.box" in {f.type for f in spec.findings}:
        if kind in ("tennis", "line"):  # line.py casts the box clasp and, when read, its safety catch
            out = [x for x in out if x != _UNBUILT["safety_catch"]]
        elif kind in ("curb", "cable", "strip", "bangle_slip_on", "cuff"):  # station.py says its own
            out.append("box clasp cast on the piece (a bought one goes on the end rings)")
    if any("double strand" in f.detail.lower() for f in spec.findings):
        out.append(DOUBLE_STRAND)
    if any(g.shape == "heart" for g in gems):
        out.append("heart cut (export.py has no heart outline: built square)")
    return tuple(dict.fromkeys(out))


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
            cuts = _mixed_cuts(g.setting_detail or "")
            n = len(cuts)
            gems += [Gem(g.role, cut, round(L * CUT_ASPECT[cut][0], 2), round(L * CUT_ASPECT[cut][1], 2),
                         (g.count + n - 1 - k) // n, g.setting, g.arrangement, material, i) for k, cut in enumerate(cuts)]
            decisions.append(("stones", "mixed cuts cycled " + ", ".join(cuts), g.setting_detail or "GLBR-0013"))
        else:
            gems.append(Gem(g.role, g.shape, L, W, int(g.count), g.setting, g.arrangement, material, i, _head(g)))
        decisions.append(("stones", f"{g.count} x {g.shape} {size['length']}x{size['width']}", str(size["rule"])))
    if spec.piece.type.startswith("bracelet.anklet") and order.length_mm is None:
        order = replace(order, default_mm=ANKLET_MM)
        decisions.append(("length", f"{ANKLET_MM:.0f} mm", "an anklet with no size ordered: assumed"))
    wire = ANKLET_WIRE_MM if spec.piece.type.startswith("bracelet.anklet") and kind == "cable" else None
    return Design(kind, order, tuple(gems), int(karat), surface=surface, findings=frozenset(f.type for f in spec.findings),
                  decisions=tuple(decisions), unbuilt=_unbuilt(spec, kind, gems), wire_mm=wire)
