"""The types every bracelet builder shares."""
from __future__ import annotations

from dataclasses import dataclass, field

KINDS = ("tennis", "line", "station", "charm", "curb", "cable", "bangle_slip_on", "bangle_hinged", "cuff", "strip")
BANGLE_KINDS = ("bangle_slip_on", "bangle_hinged", "cuff", "strip")  # built by bangle.py
SURFACES = ("plain", "braid", "rope", "pave")
BEADED_BOX = "beaded_box"  # a square box head with bead-tipped corner posts (bangle_stones.py)


class BraceletError(ValueError):
    """A bracelet that cannot be built or fails its checks; the message names the step, the part and the number."""


@dataclass(frozen=True)
class Order:
    """What the customer ordered; every field optional (sizing.py fills the standard size and says so).
    length_mm: closed length of a flexible bracelet, clasp included. wrist_mm: wrist circumference.
    inner_mm: inner diameter of a slip-on bangle / inner major axis of an oval bangle or cuff."""
    length_mm: float | None = None
    wrist_mm: float | None = None
    inner_mm: float | None = None
    default_mm: float | None = None  # the length when none is ordered and no wrist one applies (an anklet)


@dataclass(frozen=True)
class Gem:
    """One group of identical stones as read and sized (calibrated): `count` over the whole piece."""
    role: str  # design_spec.ROLES
    shape: str
    length: float
    width: float
    count: int
    setting: str  # design_spec.SETTINGS
    arrangement: str  # design_spec.ARRANGEMENTS
    material: str = "diamond"
    group: int = 0  # the reading's stone group (a "mixed" group is split into one Gem per cut)
    head: str = ""  # a head read for this group in place of the setting's own: BEADED_BOX


@dataclass(frozen=True)
class Design:
    kind: str  # KINDS
    order: Order = Order()
    gems: tuple = ()  # Gem, the reading's order (main stone group first)
    karat: int = 18
    wire_mm: float | None = None  # a link chain's 18k wire, where the style's own is too heavy (an anklet)
    surface: str = "plain"  # SURFACES (bangle family)
    findings: frozenset = frozenset()  # the reading's finding ids
    decisions: tuple = ()  # (element, what, why) strings, for the report
    unbuilt: tuple = ()  # elements read in the photo that this builder does not make: never silently lost
    light: bool = False  # the lighter version: gold out where no wearing view shows it (row 122); line and tennis only

    def __post_init__(self):
        if self.kind not in KINDS:
            raise BraceletError(f"design kind {self.kind!r} not in {KINDS}")
        if self.surface not in SURFACES:
            raise BraceletError(f"design surface {self.surface!r} not in {SURFACES}")


@dataclass(frozen=True)
class Hinge:
    """How a hinged piece opens (bench.hinge turns it). motion: joints.Motion 'rotate', 0 shut, hi the opening named."""
    motion: object
    moves: tuple  # names of the parts and hardware that turn
    removed: tuple = ()  # taken out to open, as a clasp's pin
    pressed: tuple = ()  # (name, solid) as it is while a button is held in
    mouth_at: tuple | None = None
    mouth_mm: float | None = None  # the way in the wearer needs, near mouth_at


@dataclass
class Piece:
    """A built bracelet, in its closed (worn) position.
    parts: (name, Manifold) the cast metal, each entry ONE closed body; the STL is their disjoint union.
    hardware: (name, Manifold) bought solids in place (pins, jump rings): in the 3DM, never cast.
    links: (name_a, name_b) pairs of parts/hardware that must hold each other; a is the end a bought pin is fixed
    at, so declare a pin as (body it sits in, pin) (check.link_failures).
    size_mm: the measured closed size: the centreline length of a flexible bracelet, the inner diameter or inner
    major axis of a bangle / cuff; target_mm: what the order asks for. stones: export.Stone, one per seat."""
    kind: str
    parts: list
    size_mm: float
    target_mm: float
    stones: list = field(default_factory=list)
    hardware: list = field(default_factory=list)
    links: list = field(default_factory=list)
    bought: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    heads: set = field(default_factory=set)  # the Gem.head kinds really built
    # a curved lay only: (name_a, name_b, (x, y, z)) where each pair of parts turns, all round the loop, clasp included.
    # The worn length is the line through these points (bench.checklist.joint_length).
    joints: list = field(default_factory=list)
    hinges: list = field(default_factory=list)  # bench.hinge.Hinge: a hinged piece declares how it opens
    closures: list = field(default_factory=list)  # bench.closures.Closure: what keeps it shut, how it opens
    pins: list = field(default_factory=list)      # bench.closures.Pin: the way each pin goes in
    soldered: list = field(default_factory=list)  # (name, name) pairs soldered at the bench: they hold as one body
    castings: tuple = ()  # tuples of part names, one per casting file, where the parts are not cast in one

    def solid(self, name: str):
        for n, m in (*self.parts, *self.hardware):
            if n == name:
                return m
        raise BraceletError(f"{self.kind}: no part {name!r}")

    def metal(self):
        """The cast metal as one Manifold of disjoint bodies."""
        import manifold3d as m3d
        return m3d.Manifold.compose([m for _, m in self.parts])
