"""Rings designed as one piece (brief 16): band and motif drawn together, where no separate head stands on a band.

Each module of MODULES was traced on one or two training photos (analysis/retired_path, finding FF-09): a ring it has
not seen is not recognised, and a passing test says nothing about new rings.

A design module declares `TEMPLATE_PREFIX`, `matches(spec)`, `design(ctx) -> Design` and
`build(intent_dict, element_dict, karat) -> list[Part]`, and is listed in MODULES. cad.intent asks `designer_for`
before it composes a band and a head; cad.plan asks `builder_for` when an element's template is one of these.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from importlib import import_module
from types import ModuleType

from cad.types import PlanGap

MODULES: tuple[str, ...] = ("cad.shank_loop", "cad.shank_wire", "cad.shank_types_bands", "cad.shank_star")


@dataclass(frozen=True)
class Context:
    """What a design module reads: the (re-imagined) DesignSpec, its recommendation, the order's finger hole and
    alloy, and the intent's report list (append what was decided and why)."""
    spec: object
    rec: object
    id_mm: float
    karat: int
    report: list


@dataclass
class Design:
    """One designed ring. elements: cad.intent.Element (each claims its asks in `covers`); stones:
    cad.intent.StoneIntent, `part` naming the element that seats them. band_w / band_t: the plain back of the band;
    top: the highest metal over the finger axis; footprint: (x, y) half extents of what stands at the head."""
    elements: list
    stones: list
    band_w: float
    band_t: float
    top: float
    footprint: tuple[float, float]
    joints: list = field(default_factory=list)


def _modules() -> list[ModuleType]:
    return [import_module(name) for name in MODULES]


def designer_for(spec) -> ModuleType | None:
    """The one module that designs this reading whole, or None. Two claiming one reading is a bug, named."""
    found = [m for m in _modules() if m.matches(spec)]
    if len(found) > 1:
        raise PlanGap(f"two ring designers claim one reading: {[m.__name__ for m in found]}")
    return found[0] if found else None


def builder_for(template: str) -> ModuleType | None:
    return next((m for m in _modules() if template.startswith(m.TEMPLATE_PREFIX)), None)
