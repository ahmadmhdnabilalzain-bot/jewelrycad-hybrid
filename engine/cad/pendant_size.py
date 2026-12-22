"""How big a pendant (or another hung piece) is: the one rule, for the CAD path and the mesh path (SURFACE-07).

Priority: the ordered size; else the size the photo's main stone implies (its width over its width-to-piece ratio);
else a typical size of the piece type, which the report flags. Sizes are the largest dimension of the body in mm,
without the bail.
"""
from __future__ import annotations

from dataclasses import dataclass

ORDER_RANGE_MM = (5.0, 120.0)  # outside it an ordered pendant length is a typo, not a piece
STONE_RANGE_MM = (6.0, 90.0)   # a size implied by the photo's stone outside this is a misread ratio: not used

# (size_mm, source), first piece-type prefix that matches wins
TYPICAL_PENDANT = (
    ("pendant.solitaire", 12.0, "house default: a stone head with its bail; no catalogue figure in knowledge/"),
    ("pendant.drop", 45.0, "proportions.yaml non_ring.drop_length comfortable 40-60; KOCANLi 45.4"),
    ("pendant.locket", 25.0, "engine/weight.py OTHER_MODEL default_size_mm (pendant)"),
    ("pendant.medallion", 25.0, "engine/weight.py OTHER_MODEL default_size_mm (pendant)"),
    ("pendant.charm.key", 35.0, "house default: a key's length/bow ratio 3 (analysis/pairs/GROUP_nonring.md)"),
    ("pendant.charm", 18.0, "house default: taxonomy pendant.charm 'small dangling element'"),
    ("pendant.bar", 35.0, "house default: a name or bar plate"),
    ("pendant.", 20.0, "audit 2026-12-21 SURFACE-07: pendant default 20 mm"),
)
# the mesh path's other hung categories (engine/nonring.py), looked up by the same prefix rule
TYPICAL_OTHER = {
    "necklace": (30.0, "engine/weight.py OTHER_MODEL default_size_mm (necklace centre)"),
    "earring.stud": (8.0, "audit 2026-12-21 SURFACE-07: stud 8 mm"),
    "earring.huggie": (12.0, "audit 2026-12-21 SURFACE-07: huggie 12 mm"),
    "earring": (25.0, "audit 2026-12-21 SURFACE-07: drop / hoop 25 mm"),
}


@dataclass(frozen=True)
class Size:
    mm: float
    basis: str   # "order" | "stone" | "typical"
    why: str

    def as_report(self) -> dict:
        out = {"size_mm": round(self.mm, 2), "basis": self.basis, "why": self.why}
        if self.basis == "typical":
            out["warning"] = (f"size {self.mm:g} mm is a typical {self.why.split(':')[0]} value, not measured: "
                              "confirm it with the customer")
        return out


def typical(piece_type: str, category: str) -> tuple[float, str]:
    if category == "pendant":
        for prefix, mm, source in TYPICAL_PENDANT:
            if piece_type.startswith(prefix):
                return mm, source
    for key in (piece_type, category):
        for prefix, found in TYPICAL_OTHER.items():  # the longer prefixes come before "earring"
            if key.startswith(prefix):
                return found
    return TYPICAL_PENDANT[-1][1], TYPICAL_PENDANT[-1][2]


def from_stone(spec, rec=None) -> Size | None:
    """main stone width / (stone width over piece width, as the reading saw it)."""
    g = spec.main_stone()
    if g is None or g.size_ref != "piece_width" or not g.size_rel:
        return None
    width = None
    if rec is not None:
        width = rec.stones[spec.stones.index(g)]["size"].get("width")
    width = width or g.size_mm_est
    if not width:
        return None
    mm = float(width) / float(g.size_rel)
    if not STONE_RANGE_MM[0] <= mm <= STONE_RANGE_MM[1]:
        return None
    return Size(mm, "stone", f"main stone {width:g} mm is {g.size_rel:g} of the piece in the photo")


def size_of(spec, *, order_mm: float | None = None, rec=None) -> Size:
    if order_mm is not None:
        if not ORDER_RANGE_MM[0] <= float(order_mm) <= ORDER_RANGE_MM[1]:
            raise ValueError(f"size: ordered length {order_mm} mm is outside {ORDER_RANGE_MM[0]:g}-{ORDER_RANGE_MM[1]:g} mm")
        return Size(float(order_mm), "order", "the ordered length")
    found = from_stone(spec, rec)
    if found is not None:
        return found
    mm, source = typical(spec.piece.type, spec.piece.category)
    return Size(mm, "typical", f"{spec.piece.type}: {source}")
