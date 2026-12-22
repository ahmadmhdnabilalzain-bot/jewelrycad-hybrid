"""The one place the CAD path decides what kind of piece it designs and builds.

A category plugs in with one row of BUILDERS: two functions and how the piece is sized. Everything round them is shared
and knows no finger, shank or head: the coverage of the reading (cad.coverage), the stone counts, the declared bodies,
the union and its clean-up (cad.plan.build, to_mesh), the child process (cad.isolate), the gates (cad.quality,
cad.content) and the job's steps.

    design(spec, fit, *, id_mm, us_size, karat, overrides, stone_type) -> cad.intent.DesignIntent
        elements each with `covers` (the coverage keys they answer), stones each with `part` and `group`, `counts` and
        `missing` from cad.coverage, `cast_bodies` (the separate cast solids the design has: 2 for a pair of earrings);
        id_mm None unless the category is worn on a finger.
    build(d, ref, karat) -> cad.types.Assembly
        d: the intent as a dict. Parts named after their elements (or `<element>_<what>`), each with the stones it
        seats, `meta["report"]` the list of what was built. Raises PlanGap by name, never improvises."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from importlib import import_module

from cad.types import PlanGap


@dataclass(frozen=True)
class Builder:
    design: str           # "module:function", imported when used (the modules import this one)
    build: str
    on_finger: bool       # sized by an inner diameter, finger along Y, head at +Z: the ring-only rules apply
    sized_by_order: bool = False  # design takes order={'length_mm'|'wrist_mm': mm}: the ordered length or hand size
    needs_sketch: bool = True     # False: designed from the reading alone, so the job buys no 3D sketch

    def designer(self) -> Callable:
        return _function(self.design)

    def builder(self) -> Callable:
        return _function(self.build)


BUILDERS = {
    "ring": Builder("cad.intent:ring_intent", "cad.plan:build_ring", on_finger=True),
    "pendant": Builder("cad.pendant_intent:design", "cad.pendant_build:build", on_finger=False),
    "necklace": Builder("cad.necklaces:design", "cad.necklaces:build", on_finger=False, sized_by_order=True,
                        needs_sketch=False),
    "bracelet": Builder("cad.bracelets.planner:design", "cad.bracelets.planner:build", on_finger=False,
                        sized_by_order=True, needs_sketch=False),
    "earring": Builder("cad.earring_intent:design", "cad.earring_build:build", on_finger=False),
}


def _function(where: str) -> Callable:
    module, name = where.split(":")
    return getattr(import_module(module), name)


def of(category: str) -> Builder:
    """The category's builder; PlanGap naming the category when the CAD library has none."""
    if category not in BUILDERS:
        raise PlanGap(f"piece.category = {category}: the CAD library builds only {', '.join(sorted(BUILDERS))}")
    return BUILDERS[category]


def of_intent(d: dict) -> str:
    """The category of a design intent's dict; recorded intents without one are all rings."""
    return d.get("category") or "ring"
