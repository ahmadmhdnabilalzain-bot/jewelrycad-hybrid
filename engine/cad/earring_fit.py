"""The fitting on an earring's top casting: post with push or screw back, French hook, lever back, omega.

A post or omega stands on the back (cad.earring_post). A hook or lever back hangs through a cast eye on top, which is
made here when the casting has none. Posts, clips, hooks and levers are bought: named on the spec sheet, never cast."""
from __future__ import annotations

from dataclasses import replace

import manifold3d as m3d
import numpy as np

import findings as F
import parts as P
from cad import earring_post as POST
from cad.earring_item import Item, one_body
from cad.types import PlanGap
from joints import earwire

POSTS = ("push_back", "screw_back", "omega")
HANGERS = ("french_hook", "lever_back")
FITTINGS = POSTS + HANGERS
PAVILION = 0.43       # a brilliant's pavilion depth over its width
CULET_ROOM = 0.15     # own choice: air under and round the culet
SCREW_POST_D = 0.9    # threaded post, sizing_findings/earring_findings.csv: 0.81 to 1.0 mm (Stuller 24065: 0.86)


def _screw_bought(karat: int) -> list:
    return [{"item": "threaded ear post", "spec": f"Ø{SCREW_POST_D:.2f} mm, hard {karat}k", "karat": karat, "qty": 1},
            {"item": "screw ear back", "spec": "threaded nut, 5 mm pad", "karat": karat, "qty": 1}]


def _on_back(item: Item, fitting: str, karat: int, at) -> tuple[Item, list, list]:
    boss, bought = None, None
    if fitting == "omega":
        joint = earwire.omega_back(karat)
        boss = joint.cast_half("a").translate([0.0, 0.0, POST.SINK_MM])
        bought = joint.bought
    rooms = [_room(stone) for stone, _ in item.stones]
    keep = m3d.Manifold.batch_boolean(rooms, m3d.OpType.Add) if rooms else None
    try:
        seat = POST.post_seat(item.solid, karat, keep_clear=keep, boss=boss, at=at)
    except (POST.PostError, ValueError) as e:
        raise PlanGap(f"{item.name}: {fitting}: {e}") from e
    if fitting == "screw_back":
        bought = _screw_bought(karat)
    return replace(item, solid=one_body(seat.metal, f"{item.name} {fitting}")), bought or seat.bought, seat.report


def _room(stone) -> m3d.Manifold:
    """The room a stone needs under its girdle (pavilion and culet), which no fitting may fill."""
    w, long = min(stone.size_mm), max(stone.size_mm)
    deep = PAVILION * w + CULET_ROOM
    cone = m3d.Manifold.cylinder(deep, CULET_ROOM, w / 2, 32).translate([0.0, 0.0, -deep]).scale([long / w, 1.0, 1.0])
    z = np.asarray(stone.direction, float)
    if stone.x_axis is None:
        x = np.cross([0.0, 1.0, 0.0] if abs(z[1]) < 0.9 else [1.0, 0.0, 0.0], z)
    else:
        x = np.asarray(stone.x_axis, float)
    x = x - z * float(x @ z)
    x /= np.linalg.norm(x)
    return cone.transform(np.column_stack([x, np.cross(z, x), z, np.asarray(stone.position, float)]).tolist())


def _top_eye(item: Item, karat: int) -> tuple[Item, list]:
    try:
        metal, at = P.top_eye_xy(item.solid, karat)
    except ValueError as e:
        raise PlanGap(f"{item.name}: top eye: {e}") from e
    return replace(item, solid=one_body(metal, f"{item.name} top eye")), [
        f"cast eye on top at x {at[0]:.2f}, y {at[1]:.2f}"]


def fit(item: Item, fitting: str, karat: int, *, has_eye: bool = False, at=None) -> tuple[Item, list, list]:
    """(the casting with its fitting's metal, bought parts of one ear, report lines). has_eye: the casting already has
    a top eye for a hook or lever. at: (x, y) the post should stand near (default: the centre of mass)."""
    if fitting in POSTS:
        return _on_back(item, fitting, karat, at)
    if fitting not in HANGERS:
        raise PlanGap(f"{item.name}: fitting {fitting!r}: one of {', '.join(FITTINGS)}")
    report = []
    if not has_eye:
        item, report = _top_eye(item, karat)
    eye_id = P.joint_sizes(karat)["eye_id"]
    if fitting == "french_hook":
        return item, [F.french_hook(karat).bought], report
    wire = F.RULES["lever_wire"]
    if eye_id <= wire:
        raise PlanGap(f"{item.name}: lever back: eye ID {eye_id} does not take the ring wire {wire}")
    return item, earwire.lever_back(karat).bought, report
