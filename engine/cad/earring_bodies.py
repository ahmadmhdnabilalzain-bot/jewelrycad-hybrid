"""The bodies of studs, drops and chandeliers. Stone heads are the pendant's (cad.pendant_build), named forms the
pendant forms (cad.pendant_forms), drops, eyes and jump rings the jointed library (engine/parts.py).

Each builder takes the element's params and returns Made: the castings of ONE earring (left), the top one first with
its fitting. Jump rings are bought, soldered shut at the bench."""
from __future__ import annotations

from dataclasses import replace

import manifold3d as m3d
import numpy as np

import parts as P
import seats
from cad import earring_fit as FIT
from cad import pendant_build as PB
from cad import pendant_forms as PF
from cad.earring_item import Item, Made, one_body, seated, solidify
from cad.types import PlanGap, StonePlacement

BUTTON_T = 1.4         # own choice: thickness of a button or plate, over CONVENTIONS' casting wall
RING_CLASH_MM3 = 1e-3  # mesh noise between a jump ring and the eyes it threads
LETTERED = ("letter", "name")


def _field(face_d: float, p: dict) -> list[dict]:
    """Stone dicts for a pave field on a round face of face_d, nearest the centre first, `count` of them."""
    d, count = float(p["melee_mm"]), int(p["field_count"])
    face = m3d.CrossSection.circle(max(face_d / 2 - PB.PAVE_MARGIN_MM, d / 2), 96)
    points = PB._field_points(face, d + PB.PAVE_WEB_MM)[:count]
    z = BUTTON_T / 2 + seats.girdle_level("round", d)
    return [{"shape": "round", "size_mm": (d,), "position": (float(x), float(y), z), "direction": (0.0, 0.0, 1.0),
             "setting": "pave"} for x, y in points]


def _plate(name: str, p: dict, karat: int) -> Item:
    """A round button, with a pave field when the element has one."""
    d = float(p["size"])
    disc = m3d.Manifold.cylinder(BUTTON_T, d / 2, d / 2, 128, True)
    stones = _field(d, p) if p.get("field_count") else []
    return seated(disc, stones, name, karat, p.get("field_group"))


def _head(name: str, p: dict, karat: int) -> Item:
    """A stone's own head (claw, bezel, halo, cluster) with its stones; centre and ring get their own groups."""
    parts = PB._head_parts(p["head"], karat, name)
    item = solidify(parts, name, p.get("stone_group"))
    if p["head"].get("ring_group") is None:
        return item
    centre = max(item.stones, key=lambda s: min(s[0].size_mm))[0]
    return replace(item, stones=[(s, g if s is centre else p["head"]["ring_group"]) for s, g in item.stones])


def _form(name: str, p: dict) -> Item:
    try:
        form = PF.build_form(p["form"], size=float(p["size"]), text=p.get("text"))
    except ValueError as e:
        raise PlanGap(f"{name}: {e}") from e
    return Item(name, one_body(form.body, name), lettering=p["form"] in LETTERED)


def _figure(name: str, p: dict, ref) -> Item:
    solid, _info, _ = PB._figure(p, name, ref)
    return Item(name, one_body(solid, name))


def body_of(name: str, p: dict, karat: int, ref=None) -> Item:
    """The one solid named by p['body']: head, form, figure or plate."""
    kind = p["body"]
    if kind == "head":
        return _head(name, p, karat)
    if kind == "form":
        return _form(name, p)
    if kind == "figure":
        return _figure(name, p, ref)
    if kind == "plate":
        return _plate(name, p, karat)
    raise PlanGap(f"{name}: no earring body {kind!r}")


def stud(name: str, p: dict, karat: int, ref=None) -> Made:
    item, bought, report = FIT.fit(body_of(name, p, karat, ref), p["fitting"], karat)
    return Made([item], list(bought), report)


def _part_item(name: str, part: P.Part, group: int | None) -> Item:
    """A part of engine/parts.py as a casting; its stones are renamed to the item."""
    stones = [(StonePlacement.from_export(s, part=name), group) for s in part.stones]
    return Item(name, one_body(part.man, name), stones)


def _drop_part(p: dict, karat: int, last: bool = True) -> P.Part:
    """The hanging drop: a bezel stone, a pave plate or a polished plate, its top eye at the origin."""
    shape, length = p["drop_shape"], float(p["drop_length"])
    if p["drop"] == "stone":
        return P.drop(shape, float(p["drop_stone_mm"]), karat=karat, last=last)
    if p["drop"] == "pave":
        return P.pave_drop(shape, length, melee=float(p["melee_mm"]), karat=karat, last=last)
    return P.bar_link(length, max(0.5 * length, 2.6), karat=karat, inlay=None)


def _top(name: str, p: dict, karat: int, eyes: int, spread: float | None = None) -> tuple[Item, list]:
    """The top casting with `eyes` cast eyes under it, and their centres."""
    top = body_of(name, p["top"], karat)
    host = top.solid
    if spread and spread * (eyes - 1) > 0:
        host = one_body(host + _eye_bar(host, spread * (eyes - 1)), f"{name} strand bar")
    metal, at, _yaws = P.bottom_eyes(host, eyes, karat, "row", spread)
    return replace(top, solid=one_body(metal, f"{name} bottom eyes")), at


def _eye_bar(top: m3d.Manifold, span: float) -> m3d.Manifold:
    """A round bar under the top casting, long enough to carry eyes `span` apart (a chandelier's strands)."""
    x0, y0, z0, x1, _, z1 = top.bounding_box()
    x, z = (x0 + x1) / 2, (z0 + z1) / 2
    d = min(BUTTON_T, z1 - z0)
    ball = m3d.Manifold.sphere(d / 2, 32)
    return m3d.Manifold.batch_hull([ball.translate([x + side * span / 2, y0 + d / 2, z]) for side in (-1, 1)])


def _ring_clear(ring: m3d.Manifold, items: list, step: str) -> None:
    for item in items:
        clash = (ring ^ item.solid).volume()
        if clash > RING_CLASH_MM3:
            raise PlanGap(f"{step}: the jump ring stands {clash:.3f} mm³ inside {item.name}")


def _strand(name: str, at, p: dict, links: int, karat: int, above: Item) -> tuple[list, list]:
    """Links and the drop hung under the eye `at` of `above`: (castings, bought jump rings)."""
    items, rings, eye, parent = [], [], np.asarray(at, float), above
    for i in range(links + 1):
        last = i == links
        label = f"{name}_{i + 1}"
        part = _drop_part(p, karat, last=True) if last else P.bar_link(float(p["link_length"]), 1.8, karat=karat,
                                                                      inlay=None)
        placed, (_, ring), dims = P.hang(eye, part, karat)
        item = _part_item(label, placed, p.get("drop_group"))
        _ring_clear(ring, [parent, item], label)
        items.append(item)
        rings.append(dims["bought"])
        if not last:
            eye, parent = np.asarray(placed.bottom[0], float), item
    return items, rings


def drop(name: str, p: dict, karat: int, ref=None) -> Made:
    """A drop: with a post, a top casting and the drop on a jump ring; with a hook or lever, the drop alone."""
    fitting = p["fitting"]
    if fitting in FIT.HANGERS and not p.get("top_stone"):
        part = _drop_part(p, karat)
        item, bought, report = FIT.fit(_part_item(name, part, p.get("drop_group")), fitting, karat, has_eye=True)
        return Made([item], list(bought), report)
    top, eyes = _top(name, p, karat, 1)
    top, bought, report = FIT.fit(top, fitting, karat)
    items, rings = _strand(name, eyes[0], p, 0, karat, top)
    return Made([top, *items], [*bought, *rings], report)


def chandelier(name: str, p: dict, karat: int, ref=None) -> Made:
    """A top casting with `strands` drops under it, the middle ones one link longer."""
    n = int(p["strands"])
    sizes = P.joint_sizes(karat)
    width = _drop_part(p, karat).man.bounding_box()
    spread = max(width[3] - width[0], sizes["eye_od"]) + 0.6
    top, eyes = _top(name, p, karat, n, spread)
    top, bought, report = FIT.fit(top, p["fitting"], karat)
    items, rings = [top], []
    for k, eye in enumerate(eyes):
        links = 1 if abs(k - (n - 1) / 2) < n / 4 else 0
        hung, used = _strand(f"{name}_s{k + 1}", eye, p, links, karat, top)
        items += hung
        rings += used
    return Made(items, [*bought, *rings], [*report, f"{n} strands, {len(rings)} jump rings per ear"])
