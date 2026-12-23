"""The bracelet row of cad.categories: `design` turns the reading and the ordered size into a DesignIntent (one element
holding the Design), `build` turns that intent into the Assembly of its cast parts. The families do the building."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, replace

from cad import coverage
from cad.intent import DesignIntent, Element, StoneIntent
from cad.types import Assembly, Part, PlanGap, StonePlacement

from . import build as build_design
from . import read, verify
from .model import BEADED_BOX, Design, Gem, Order, Piece
from .reading import DOUBLE_STRAND

ELEMENT = "bracelet"
# findings bought and fitted at the bench: claimed because they are on the bench list (Piece.bought), not cast
BOUGHT_CLASPS = {"clasp.box": "box clasp", "clasp.spring_ring": "spring ring clasp", "clasp.lobster": "lobster clasp"}
FITTED = ("jump_ring", "safety_catch", "finding.safety_catch")
TUBE_STATIONS = "chain_station"  # the chain is bought, stations and all
# the reading's techniques each surface answers
SURFACE_TECHNIQUES = {"pave": ("setting.pave", "pave"), "braid": ("braid", "weave", "woven"), "rope": ("rope", "twist")}


def design(spec, fit, *, id_mm, us_size, karat, overrides, stone_type, order: dict | None = None) -> DesignIntent:
    """cad.categories: a bracelet has no finger hole, so id_mm / us_size / fit do not size it; `order` does."""
    d = read(spec, _order(order), int(karat or 18))
    piece = build_design(d)  # the number of cast solids and the stones laid are the build's own
    name = piece.parts[0][0]
    stones, laid = _stone_intents(d, piece, f"{ELEMENT}_{name}")
    params = asdict(d)
    params["findings"] = sorted(d.findings)
    element = Element(ELEMENT, "finding", f"bracelet.{d.kind}", "cad.bracelets", params=params,
                      covers=_covers(spec, d, piece))
    it = DesignIntent(spec.piece.type, None, d.karat, spec.metal.colour or "yellow", spec.symmetry, elements=[element],
                      stones=stones, category="bracelet", cast_bodies=len(piece.parts))
    # a flexible bracelet repeats its links to the ordered length: its stone count follows the length
    repeated = {i: laid[i] for i in range(len(spec.stones))} if d.kind in ("tennis", "line") else None
    it.counts = coverage.counts(spec, it.stones, repeated)
    it.missing = coverage.gaps(spec, it.elements, it.counts)
    it.report = [{"element": e, "photo": spec.piece.type, "sketch": "-", "intent": what, "why": why}
                 for e, what, why in d.decisions]
    it.notes = [*piece.notes, *(f"not built: {x}" for x in d.unbuilt)]
    return it


def _order(order: dict | None) -> Order:
    order = order or {}
    return Order(**{k: float(order[k]) for k in ("length_mm", "wrist_mm", "inner_mm") if order.get(k) is not None})


def _stone_intents(d: Design, piece: Piece, part: str) -> tuple[list[StoneIntent], Counter]:
    """Each placed stone with the reading group it answers (same cut and size; groups fill in order)."""
    room = [[g, g.count] for g in d.gems]
    out, laid = [], Counter()
    for s in piece.stones:
        same = [r for r in room if r[0].shape == s.shape and abs(r[0].width - s.dims[1]) < 0.02]
        slot = next((r for r in same if r[1] > 0), same[-1] if same else room[0])
        slot[1] -= 1
        laid[slot[0].group] += 1
        out.append(StoneIntent(s.shape, s.size_mm, s.position, s.direction, s.setting, part, slot[0].group, s.x_axis))
    return out, laid


def _covers(spec, d: Design, piece: Piece) -> list[str]:
    """The reading's asks (cad.coverage keys) this build answers. Anything else stays missing and cad.plan refuses
    the design by name."""
    findings = {f.type for f in spec.findings}
    covers = [f"finding:{f}" for f in findings if f in BOUGHT_CLASPS or f in FITTED]
    if any("chain" in b["item"] for b in piece.bought):  # a bought chain answers the chain and its stations
        covers += [f"finding:{f}" for f in findings if f.startswith("chain.") or f == TUBE_STATIONS]
    words = SURFACE_TECHNIQUES.get(d.surface, ())
    covers += [f"technique:{t}" for t in spec.techniques if any(w in t for w in words)]
    if spec.openwork and d.gems:
        covers.append("openwork")
    if BEADED_BOX in piece.heads:  # a low box on the band is the peg head read; its bead tips are the granulation
        covers += ["head.style"] if spec.head and spec.head.style == "head.peg" else []
        covers += [f"technique:{t}" for t in spec.techniques if t == "granulation"]
    return sorted(covers)


def design_of(params: dict) -> Design:
    p = dict(params)
    p["order"] = Order(**p["order"])
    p["gems"] = tuple(Gem(**g) for g in p["gems"])
    p["findings"] = frozenset(p["findings"])
    p["decisions"] = tuple(tuple(x) for x in p["decisions"])
    p["unbuilt"] = tuple(p["unbuilt"])
    return Design(**p)


def bought_list(d: Design, piece: Piece) -> list[dict]:
    """The bench list: the builder's bought findings, with the clasp the reading shows."""
    read_clasp = next((BOUGHT_CLASPS[f] for f in sorted(d.findings) if f in BOUGHT_CLASPS), None)
    out = []
    for item in piece.bought:
        if item["item"] == "cable chain":
            if TUBE_STATIONS in d.findings:
                item = item | {"item": "cable chain with tube stations"}
            if DOUBLE_STRAND in d.unbuilt:
                item = item | {"qty": 2 * item.get("qty", 1), "spec": item["spec"] + "; two strands each side"}
        if read_clasp and item["item"] == "lobster clasp" and read_clasp != "lobster clasp":
            item = item | {"item": read_clasp, "spec": "bought, soldered to the end rings"}
        out.append(item)
    built = any(item["item"].startswith("safety catch") for item in piece.bought)
    if d.findings & {"safety_catch", "finding.safety_catch"} and not built:
        out.append({"item": "safety catch", "spec": "figure-eight, soldered beside the clasp", "karat": d.karat,
                    "qty": 1})
    return out


def build(intent: dict, ref, karat: int) -> Assembly:
    """cad.categories: the Design of the intent's one element, built and checked (check.verify raises otherwise)."""
    element = next((e for e in intent["elements"] if e["name"] == ELEMENT), None)
    if element is None:
        named = ", ".join(e["name"] for e in intent["elements"]) or "none"
        raise PlanGap(f"bracelet: the intent has no {ELEMENT!r} element (elements: {named}); design it from a reading")
    d = replace(design_of(element["params"]), karat=int(karat))
    piece = build_design(d)
    checked = verify(piece, d)
    asm = Assembly(meta={"report": [{"element": ELEMENT, "built": element["template"], "checked": checked}],
                         "bought": bought_list(d, piece)})
    for i, (name, solid) in enumerate(piece.parts):  # placements are absolute: the stones ride on the first part
        stones = [StonePlacement.from_export(s, f"{ELEMENT}_{name}") for s in piece.stones] if i == 0 else []
        asm.add(Part(f"{ELEMENT}_{name}", "connector", solid, stones))
    return asm
