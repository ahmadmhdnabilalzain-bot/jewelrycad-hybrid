"""The full-CAD shared contract (analysis/FULL_CAD.md, track A, issue #288). Every track builds against these types:

- `Ref`: the reference a piece is designed from: the Tripo mesh (a 3D sketch, never delivered), the photo, the
  DesignSpec reading and the finger size.
- `StonePlacement`: one stone in a real seat (girdle centre, table normal, the seat's part).
- `Part`: one built element (head, setting, shank, ...) as an exact solid, with the stones it seats.
- `Component`: the protocol of a builder: `fit(ref, region) -> params` measures, `build(params) -> [Part]` constructs.
- `Assembly`: the parts → one metal solid, the stones, and the delivered mesh at production tessellation.

Frame: the engine's canonical ring frame (pipeline.canonicalise, used by rebuild.py, seats.py, shank.py and job.py):
the bore centred on the origin, the FINGER AXIS ALONG Y, the head on +Z. (FULL_CAD.md's draft says finger axis Z;
this module keeps the frame every existing builder and the delivered files already use.) Units mm.

Shapes: a CadQuery `Workplane` / `Shape` (exact BREP, tessellated at CHORD_MM / ANGLE_DEG) or a manifold3d `Manifold`
(swept and warped parts that are meshes by construction, already built at their own resolution).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

import numpy as np

FRAME = "canonical ring frame: bore centred on the origin, finger axis Y, head +Z, mm"
ROLES = ("head", "setting", "shank", "gallery", "ornament", "figure", "finding", "connector")
SETTINGS = ("prong", "claw", "bezel", "halo", "pave", "bead", "channel", "flush", "bar", "tension", "cluster")
# production tessellation of exact CAD (#280): chord error and normal angle of the delivered mesh
CHORD_MM = 0.005
ANGLE_DEG = 5.0


class PlanGap(RuntimeError):
    """Something the reading asks for that the libraries cannot build: the job stops with this name, it never improvises
    a stand-in and never leaves it out."""


@dataclass
class Ref:
    """What a piece is designed from. `mesh` (trimesh, in FRAME, or None) is a reference only, like a designer's sketch:
    measure it, never deliver its surface. `spec` is the DesignSpec reading (engine/design_spec.py), `rec` the
    recommendation (sizes per CONVENTIONS) when one exists, `id_mm` the finished inner diameter (None for non-rings)."""
    spec: Any
    mesh: Any = None
    photo: str | None = None
    id_mm: float | None = None
    rec: Any = None
    karat: int = 18
    extra: dict = field(default_factory=dict)


@dataclass
class StonePlacement:
    """One stone in a real seat. size_mm: (d,) round or (L, W); position = girdle centre; direction = table normal (out
    of the seat); x_axis = the length direction of a fancy cut; part = the name of the Part that seats it."""
    shape: str
    size_mm: tuple
    position: tuple
    direction: tuple = (0.0, 0.0, 1.0)
    setting: str = "prong"
    x_axis: tuple | None = None
    material: str = "diamond"
    part: str | None = None

    def __post_init__(self):
        self.size_mm = tuple(float(v) for v in np.atleast_1d(self.size_mm))
        self.position = tuple(float(v) for v in self.position)
        d = np.asarray(self.direction, float)
        if not np.isfinite(d).all() or np.linalg.norm(d) < 1e-9:
            raise ValueError(f"stone direction {self.direction!r} is not a direction")
        self.direction = tuple(d / np.linalg.norm(d))
        if self.x_axis is not None:
            x = np.asarray(self.x_axis, float)
            self.x_axis = tuple(x / np.linalg.norm(x))
        if self.setting not in SETTINGS:
            raise ValueError(f"setting {self.setting!r} not in {SETTINGS}")
        if min(self.size_mm) <= 0:
            raise ValueError(f"stone size {self.size_mm!r}")

    def to_export(self):
        """The export.Stone of this placement (3DM gem body, renders)."""
        import export
        return export.Stone(self.shape, self.size_mm, self.position, self.direction, self.setting, self.x_axis,
                            self.material, {"part": self.part} if self.part else {})

    @classmethod
    def from_export(cls, s, part: str | None = None) -> "StonePlacement":
        setting = s.setting if s.setting in SETTINGS else "prong"
        return cls(s.shape, tuple(s.size_mm), tuple(s.position), tuple(s.direction), setting,
                   None if s.x_axis is None else tuple(s.x_axis), s.material, part or (s.extra or {}).get("part"))


@dataclass
class Part:
    """One built element. `shape`: an exact CadQuery solid (Workplane / Shape) or a manifold3d Manifold. `cutters`:
    solids removed from the WHOLE assembly after the union (seats, light holes, a head's seat through the shank top),
    so a part can cut into its neighbours the way a designer's boolean does; `retainers`: solids added after the
    cuts (prongs, beads), so no seat cut notches them (seats.apply_settings' order)."""
    name: str
    role: str
    shape: Any
    stones: list[StonePlacement] = field(default_factory=list)
    cutters: list[Any] = field(default_factory=list)
    retainers: list[Any] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.role not in ROLES:
            raise ValueError(f"part role {self.role!r} not in {ROLES}")
        for s in self.stones:
            s.part = s.part or self.name


@runtime_checkable
class Component(Protocol):
    """A builder (tracks B, C, D, E). Pure and deterministic: no network, no Tripo calls.
    fit(ref, region): measure the reference (and the reading) for this component's parameters; region is the
    component's place in the plan (e.g. {"role": "head", "stones": [...]}), returns a plain dict.
    build(params): the parts, in FRAME, respecting the CONVENTIONS gauges and the karat rules."""
    name: str

    def fit(self, ref: Ref, region: dict) -> dict: ...

    def build(self, params: dict) -> list[Part]: ...


def _to_manifold(shape, chord: float, angle_deg: float):
    import manifold3d as m3d
    import seats
    if isinstance(shape, m3d.Manifold):
        return shape
    return seats.cq_to_manifold(shape, chord, math.radians(angle_deg))


def _batch(shapes, op):
    import manifold3d as m3d
    shapes = [s for s in shapes if not s.is_empty()]
    if not shapes:
        return m3d.Manifold()
    return m3d.Manifold.batch_boolean(shapes, op) if len(shapes) > 1 else shapes[0]


@dataclass
class Assembly:
    """The parts of one piece. union() → one metal Manifold: every part's shape added, every cutter removed, every
    retainer added (in that order); stones() → every part's placements; to_mesh() → the delivered trimesh."""
    parts: list[Part] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    def add(self, *parts: Part) -> "Assembly":
        names = {p.name for p in self.parts}
        for p in parts:
            if p.name in names:
                raise ValueError(f"duplicate part name {p.name!r}")
            names.add(p.name)
            self.parts.append(p)
        return self

    def by_role(self, role: str) -> list[Part]:
        return [p for p in self.parts if p.role == role]

    def stones(self) -> list[StonePlacement]:
        return [s for p in self.parts for s in p.stones]

    def union(self, chord: float = CHORD_MM, angle_deg: float = ANGLE_DEG):
        import detail_metrics
        import manifold3d as m3d
        conv = lambda xs: [_to_manifold(x, chord, angle_deg) for x in xs]  # noqa: E731
        metal = _batch(conv([p.shape for p in self.parts]), m3d.OpType.Add)
        cut = _batch(conv([c for p in self.parts for c in p.cutters]), m3d.OpType.Add)
        if not cut.is_empty():
            metal = metal - cut
        keep = _batch(conv([r for p in self.parts for r in p.retainers]), m3d.OpType.Add)
        if not keep.is_empty():
            metal = metal + keep
        # a large pave is past the face budget mostly on flat splits the booleans leave: merging those (1 nm) takes an
        # eighth of them and moves no surface
        if metal.num_tri() > detail_metrics.DELIVER_FACES:
            metal = metal.simplify(1e-6)
        return metal

    def to_mesh(self, chord: float = CHORD_MM, angle_deg: float = ANGLE_DEG):
        """The delivered metal at production tessellation (#280: never decimated)."""
        import seats
        man = self.union(chord, angle_deg)
        if man.status().name != "NoError" or man.is_empty():
            raise ValueError(f"the assembly is not a solid: {man.status()}")
        return seats.manifold_to_trimesh(man)

    def export_stones(self) -> list:
        return [s.to_export() for s in self.stones()]
