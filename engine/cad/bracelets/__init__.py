"""Bracelets, bangles and cuffs built from a reading and an order (proof brief 03). Units mm.

    from cad import bracelets as K
    design = K.read(spec, K.Order(wrist_mm=170), karat=18)   # reading.py: the family, the stones, the decisions
    piece = K.build(design)                                  # the family's builder
    report = K.verify(piece, design)                         # check.py: raises BraceletError naming every failure

Families (FAMILIES: kind -> module): each module has `build(design: Design) -> Piece`.
Modules: model.py (types), sizing.py (the ordered length or diameter), reading.py (DesignSpec -> Design),
seat.py (one stone in a real seat), ends.py (end eyes, rings, lobster clasp), check.py (the finished solids).

Frames. Flexible bracelets lie flat and straight as worn-closed-length: links along +X from x = 0, width Y, stone
tables +Z. Bangles and cuffs: the opening lies in the XZ plane, the band's width along Y (the arm axis).
"""
from __future__ import annotations

from importlib import import_module

from .check import failures, verify
from .model import BraceletError, Design, Gem, Order, Piece
from .reading import read

FAMILIES = {"tennis": "line", "line": "line", "station": "station", "charm": "station", "curb": "chain",
            "cable": "chain", "bangle_slip_on": "bangle", "bangle_hinged": "bangle", "cuff": "bangle",
            "strip": "bangle"}


def build(design: Design) -> Piece:
    if design.kind not in FAMILIES:
        raise BraceletError(f"no builder for bracelet kind {design.kind!r}; known: {sorted(FAMILIES)}")
    return import_module(f"{__name__}.{FAMILIES[design.kind]}").build(design)


__all__ = ["BraceletError", "Design", "FAMILIES", "Gem", "Order", "Piece", "build", "failures", "read", "verify"]
