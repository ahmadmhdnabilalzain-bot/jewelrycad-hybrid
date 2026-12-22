"""Heads a reading names that have their own designer and builder (brief 17): the one place intent and plan ask.

`design(style, ctx)` -> HeadDesign (the intent's elements and stones) or None when no module draws that head;
`build(d, element, karat)` -> the placed Parts of an element whose template is in TEMPLATES. A module adds a head by
registering its two functions in _HEADS; intent.head and plan.build_ring never change for it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable


@dataclass(frozen=True)
class HeadContext:
    """What a head designer may read: the reading, the recommendation, the band under the head and the report."""
    spec: object
    rec: object
    bandinfo: dict   # intent's band numbers: r0 (bore radius), tt (thickness at the head), wt (width at the head)
    report: list


@dataclass
class HeadDesign:
    elements: list
    stones: list                # intent.StoneIntent
    top: float                  # the head's top over the finger, mm
    footprint: tuple            # (across the finger's circumference, along the finger), mm
    joints: list = field(default_factory=list)


Designer = Callable[[HeadContext], "HeadDesign | None"]
Builder = Callable[[dict, dict, int], list]


def _heads() -> dict[str, tuple[str, Designer, Builder]]:
    """style -> (template, designer, builder)."""
    from cad import clusters as C
    return {"head.flower_cluster": (C.FLOWER, C.design_flower, C.build_flower)}


def design(style: str | None, ctx: HeadContext) -> HeadDesign | None:
    entry = _heads().get(style or "")
    return entry[1](ctx) if entry else None


def builder_of(template: str) -> Builder | None:
    return next((b for t, _, b in _heads().values() if t == template), None)
