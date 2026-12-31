"""Heads a reading names that have their own designer and builder (brief 17): the one place intent and plan ask.

`design(style, ctx)` -> HeadDesign (the intent's elements and stones) or None when no module draws that head;
`build(d, element, karat)` -> the placed Parts of an element whose template is in TEMPLATES. A module adds a head by
registering its two functions in _heads; intent.head and plan.build_ring never change for it.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True)
class HeadContext:
    """What a head designer may read: the reading, the recommendation, the band under the head and the report."""
    spec: object
    rec: object
    bandinfo: dict   # intent's band numbers: r0 (bore radius), tt (thickness at the head), wt (width at the head)
    report: list
    karat: int       # the order's: claws and walls of a soft gold are heavier


@dataclass
class HeadDesign:
    elements: list
    stones: list                # intent.StoneIntent
    top: float                  # the head's top over the finger, mm
    footprint: tuple            # (across the finger's circumference, along the finger), mm
    joints: list = field(default_factory=list)
    fit_band: Callable | None = None  # (band elements, report) -> None: what the head changes in the band under it


Designer = Callable[[HeadContext], "HeadDesign | None"]
Builder = Callable[[dict, dict, int], list]


def _heads() -> list[tuple[str, str, Designer, Builder]]:
    """(style, template, designer, builder). Several heads may share a style: each designer reads the reading's
    motifs and stones and returns None when the head it draws is not that one."""
    from cad import clusters as C
    from cad import eye_halo as V
    from cad import eye_head as E
    from cad import motif_heads as M
    return [("head.flower_cluster", C.FLOWER, C.design_flower, C.build_flower),
            ("head.dome_pave", E.EYE, E.design_eye, E.build_eye),
            ("head.halo", V.EYE_HALO, V.design_eye_halo, V.build_eye_halo),
            ("head.none_openwork", M.STAR, M.design_star, M.build_star),
            ("head.none_openwork", M.LOOPS, M.design_loops, M.build_loops),
            ("head.none_openwork", M.SCROLLS, M.design_scrolls, M.build_scrolls),
            ("head.cluster", M.GINKGO, M.design_ginkgo, M.build_ginkgo)]


def design(style: str | None, ctx: HeadContext) -> HeadDesign | None:
    for head_style, _, designer, _ in _heads():
        if head_style == style and (drawn := designer(ctx)) is not None:
            return drawn
    return None


def builder_of(template: str) -> Builder | None:
    return next((b for _, t, _, b in _heads() if t == template), None)
