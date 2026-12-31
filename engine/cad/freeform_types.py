"""Shared types of the general body (engine/cad/freeform.py, brief 01): what the caller asks for, the functional
CAD features, the error every step raises, and the rules that have one home here.

Units mm. Frame: the canonical ring frame of engine/cad/types.py (finger axis Y, head +Z); a piece without a finger
keeps its front towards +Z and hangs or is worn with +Y up.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# Wall floor of the exact functional CAD (under a stone, behind a scooped back), mm. engine/castability.py warns below
# 0.25 (wire, plate, structural: CONVENTIONS §4, designers ship 0.22-0.30).
MIN_WALL_MM = 0.60
# Floor the sketch's own shape is thickened to. CONVENTIONS §4: the engine floor is what designers ship, never a safer
# number of our own; 0.35 keeps a margin for the surface fit and clears castability's prong fail line (0.33).
SHAPE_FLOOR_MM = 0.35
MAX_ADDED_SHARE = 0.05  # walls may add this share of the sketch's volume; past it the shape would be another: refused
MIN_PRONG_MM = 0.50   # castability.THRESHOLDS['prong']['warn']


class FreeformError(ValueError):
    """A step of the general body failed. The message names the step, the part and the number."""

    def __init__(self, step: str, part: str, message: str):
        super().__init__(f"freeform {step} [{part}]: {message}")
        self.step, self.part = step, part


def _unit(v, what: str) -> tuple:
    a = np.asarray(v, float)
    n = float(np.linalg.norm(a))
    if not np.isfinite(a).all() or n < 1e-9:
        raise FreeformError("request", what, f"{v!r} is not a direction")
    return tuple(a / n)


@dataclass
class FingerHole:
    """The exact finger hole: an inner diameter `id_mm` around `axis` through `centre`, cut through the whole body.
    `min_band_mm` of metal is guaranteed around the hole across the band the body already has there."""
    id_mm: float
    axis: tuple = (0.0, 1.0, 0.0)
    centre: tuple = (0.0, 0.0, 0.0)
    min_band_mm: float = 1.0       # castability.THRESHOLDS['shank']['warn']

    def __post_init__(self):
        if not 8.0 <= self.id_mm <= 30.0:
            raise FreeformError("request", "finger_hole", f"inner diameter {self.id_mm} mm is not a finger size")
        self.axis = _unit(self.axis, "finger_hole.axis")


@dataclass
class Seat:
    """One exact stone seat (engine/seats.py) on the body. `position` is near the surface where the stone goes and
    `direction` its table normal; the builder puts the seat on the body's surface along that line."""
    shape: str
    size_mm: tuple                 # (d,) round, or (L, W)
    position: tuple
    direction: tuple = (0.0, 0.0, 1.0)
    setting: str = "prong"         # cad.types.SETTINGS: prong, claw, bezel, pave, bead, flush
    x_axis: tuple | None = None
    material: str = "diamond"
    n_prongs: int = 4

    def __post_init__(self):
        self.size_mm = tuple(float(v) for v in np.atleast_1d(self.size_mm))
        if not self.size_mm or min(self.size_mm) <= 0:
            raise FreeformError("request", "seat", f"stone size {self.size_mm!r}")
        self.direction = _unit(self.direction, "seat.direction")


@dataclass
class Back:
    """The back of a piece: `flat` cuts a plane face, `scooped` hollows it from behind, keeping `wall_mm` of metal.
    `normal` points out of the back. `depth_mm` of the body is taken off by the flat cut."""
    style: str = "flat"            # flat | scooped
    normal: tuple = (0.0, 0.0, -1.0)
    depth_mm: float = 0.3
    wall_mm: float = 0.8

    def __post_init__(self):
        if self.style not in ("flat", "scooped"):
            raise FreeformError("request", "back", f"style {self.style!r} is not 'flat' or 'scooped'")
        self.normal = _unit(self.normal, "back.normal")


@dataclass
class Pad:
    """An exact attachment pad: a boss of `diameter_mm` and `height_mm` grown from the body's surface along
    `direction`, fused into the body, where a bail, post or clasp is soldered or cast on."""
    purpose: str                   # bail | post | clasp
    direction: tuple = (0.0, 1.0, 0.0)
    position: tuple | None = None  # None: the outermost point of the body along `direction`, over its balance point
    diameter_mm: float = 2.0
    height_mm: float = 0.8

    def __post_init__(self):
        if self.purpose not in ("bail", "post", "clasp"):
            raise FreeformError("request", "pad", f"purpose {self.purpose!r} is not bail, post or clasp")
        self.direction = _unit(self.direction, "pad.direction")


@dataclass
class Request:
    """What to build. Give `size_mm` (largest extent of the finished piece) or, for a ring, `finger_hole`
    (the sketch is then scaled so its own hole fits it). `part` names the piece or the one part being built."""
    part: str = "body"
    kind: str = "ring"             # ring | bangle | bracelet | pendant | earrings | necklace | brooch | part
    size_mm: float | None = None
    finger_hole: FingerHole | None = None
    seats: list[Seat] = field(default_factory=list)
    back: Back | None = None
    pads: list[Pad] = field(default_factory=list)
    symmetry: str | None = None    # 'mirror' or None
    min_wall_mm: float = MIN_WALL_MM
    shape_floor_mm: float = SHAPE_FLOOR_MM
    bodies: int = 1                # separate bodies the piece is made of (a pair of earrings: 2)
    karat: int = 18
    hold: list = field(default_factory=list)   # ((x, y, z), radius) mm: named holes, wires, claws the walls leave alone
    draft: bool = False            # coarser grid and faces, about half the time: to look at and measure, never delivered
    band_known: tuple | None = None  # freeform_function.fill_band's reading of the finger band, set by freeform.build
    framed: bool = False           # the sketch already stands in the canonical frame at the ordered size (the ring's
    #                                hole on its axis at id_mm): it is placed as given, so places measured on it hold

    def __post_init__(self):
        if self.size_mm is None and self.finger_hole is None:
            raise FreeformError("request", self.part, "needs size_mm or finger_hole to know the size of the piece")
        if self.size_mm is not None and not 2.0 <= self.size_mm <= 600.0:
            raise FreeformError("request", self.part, f"size {self.size_mm} mm is outside 2..600")
        if self.bodies < 1:
            raise FreeformError("request", self.part, f"bodies {self.bodies} < 1")
