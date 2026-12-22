"""Bracelets in the full-CAD path (cad.intent / cad.plan): the intent is one element holding the Design, and the
build is that family's builder."""
from __future__ import annotations

import time
from dataclasses import asdict

from cad.intent import DesignIntent, Element
from cad.types import Assembly, Part, StonePlacement

from . import build as build_design
from . import read, verify
from .model import Design, Gem, Order

TEMPLATE = "bracelet."


def intent(spec, *, order: Order = Order(), karat: int = 18) -> DesignIntent:
    design = read(spec, order, karat)
    params = asdict(design)
    params["findings"] = sorted(design.findings)
    element = Element("bracelet", "finding", TEMPLATE + design.kind, "cad.bracelets", params=params)
    report = [{"element": e, "photo": spec.piece.type, "sketch": "-", "intent": what, "why": why}
              for e, what, why in design.decisions]
    report += [{"element": "not built", "photo": x, "sketch": "-", "intent": "left out", "why": "no builder"}
               for x in design.unbuilt]
    colour = spec.metal.colour or "yellow"
    return DesignIntent(spec.piece.type, 0.0, int(karat), colour, spec.symmetry, elements=[element], report=report)


def design_of(params: dict) -> Design:
    p = dict(params)
    p["order"] = Order(**p["order"])
    p["gems"] = tuple(Gem(**g) for g in p["gems"])
    p["findings"] = frozenset(p["findings"])
    p["decisions"] = tuple(tuple(d) for d in p["decisions"])
    p["unbuilt"] = tuple(p["unbuilt"])
    return Design(**p)


def is_bracelet(intent_dict: dict) -> bool:
    return any(e["template"].startswith(TEMPLATE) for e in intent_dict["elements"])


def build(intent_dict: dict) -> tuple[Assembly, dict]:
    t0 = time.time()
    element = next(e for e in intent_dict["elements"] if e["template"].startswith(TEMPLATE))
    design = design_of(element["params"])
    piece = build_design(design)
    checked = verify(piece, design)
    asm = Assembly(meta={"intent": {"piece": intent_dict["piece"]}, "bought": piece.bought, "notes": piece.notes})
    for i, (name, solid) in enumerate(piece.parts):  # the stones ride on the first part: placements are absolute
        stones = [StonePlacement.from_export(s, name) for s in piece.stones] if i == 0 else []
        asm.add(Part(name, "connector", solid, stones))
    report = [{"element": "bracelet", "built": element["template"], "checked": checked}]
    asm.meta["report"] = report
    asm.meta["seconds"] = round(time.time() - t0, 1)
    return asm, {"report": report, "parts": [p.name for p in asm.parts], "stones": len(asm.stones()),
                 "seconds": asm.meta["seconds"]}
