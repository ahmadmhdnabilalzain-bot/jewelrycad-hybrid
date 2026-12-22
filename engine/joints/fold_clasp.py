"""Fold-over clasp (watch-band style): a cover riveted to half a, folding over the frame of half b and snapping onto
its catch bar, with a second catch (the safety detent).

    half a  base plate under the frame, hinge knuckles at its -Y end, two sprung ears with a bump each (+Y end)
    cover   turns on the bought pin; a rigid finger and a spring tongue with a lip grip the bar, side walls hold
            the frame across, one hole per wall takes the ear's bump
    half b  closed frame: the catch bar, two arms, a cross piece and the shank the host fuses to
    pin     bought rivet, axis along X

The joint is modelled closed. The cover is not side b, so Joint.motion cannot describe it: its swing is a turn
about +X through dims['pin_axis'] by 0..dims['open_deg']. Release.shapes holds the cover sprung and swung open and
the base with its ears sprung out; side b then lifts off along +Z. The springs are modelled as rigid shifts of the
tongue and of the ears, not as bending.
"""
from __future__ import annotations

import numpy as np

import findings as F

from .base import (Anchor, Body, CLEARANCE, Joint, JointError, MIN_ENGAGE, Motion, Release, box, cylinder_x,
                   rivet,
                   rotation_about, union)
from .hinge import SCALES

SIZES = {"small": 6.0, "medium": 9.0, "large": 14.0}  # strap width, mm (inferred: fine to wide bracelet)
BAR_D = 1.2  # catch bar and frame thickness: designer tongue 1.1-1.56 (sizing_findings "box clasp tongue")
PLATE_T = F.RULES["box_wall"]  # cover, base, walls and ears (GLBR-0031)
ARM_W = F.RULES["hinge_wall"]  # frame arms
SPRING_T = 0.7  # spring tongue and finger (FCW-068)
LIP_T = 0.6  # inferred
LIP_UNDER = CLEARANCE + 0.4  # lip past the bar's side; the frame's play (CLEARANCE) leaves 0.4 of catch
DETENT = 0.4  # ear bump past the wall face; inferred, >= MIN_ENGAGE
BUMP_R = 0.35  # inferred; leaves a 0.5 rim of wall around the hole
KNUCKLE_W = 1.2  # each base knuckle along X; inferred
ANCHOR_T = 1.4  # inferred
EAR_FLEX = 0.5  # how far a pressed ear springs out: more than DETENT
OPEN_DEG = 120.0
MIN_WINDOW = 2.0  # spring tongue width below this is too weak to cast; inferred


def _dims(width: float, karat: int) -> dict:
    """Every derived length of the clasp; y = 0, z = 0 is the catch bar's axis."""
    def k(v: float) -> float:
        return F.karat_value(v, "flat", karat)

    c = CLEARANCE
    d = {"width": width, "rb": k(BAR_D) / 2, "t": k(PLATE_T), "arm": k(ARM_W), "spring": k(SPRING_T),
         "lip_t": k(LIP_T), "knuckle_w": k(KNUCKLE_W), "d_pin": k(SCALES["rivet"]["pin"])}
    d["tongue_w"] = width - 2 * d["arm"] - 2 * c
    if d["tongue_w"] < MIN_WINDOW:
        raise JointError(f"fold clasp: width {width} leaves a {d['tongue_w']:.2f} mm spring tongue, "
                         f"needs {MIN_WINDOW}")
    d["hole"] = d["d_pin"] + F.RULES["hinge_hole"] - F.RULES["hinge_pin"]
    d["knuckle_r"] = d["hole"] / 2 + k(SCALES["rivet"]["wall"])
    d["under"] = d["rb"] + c  # cover underside = -(base top)
    d["y_pin"] = -(d["rb"] + c + d["spring"] + 1.0 + d["knuckle_r"])
    d["z_pin"] = -d["under"] + d["knuckle_r"] + 0.15
    d["leg0"] = d["rb"] + c
    d["leg1"] = d["leg0"] + d["spring"]
    d["lip0"] = d["rb"] - LIP_UNDER
    d["flex"] = LIP_UNDER + c
    d["cover_end"] = d["leg1"] + 1.0
    d["cross0"] = d["leg1"] + d["flex"] + 0.5
    d["cross1"] = d["cross0"] + 1.2
    d["b_end"] = d["cross1"] + 1.5
    d["a_end"] = d["y_pin"] - 2.6
    d["xc"] = width / 2 + c + d["t"]  # cover half width
    d["xk"] = d["xc"] - d["knuckle_w"] - c  # cover knuckle half width
    d["y_detent"] = d["cover_end"] - 1.5
    d["z_detent"] = 0.55
    return d


def _bore(d: dict):
    return cylinder_x(-d["xc"] - 1, d["xc"] + 1, d["hole"] / 2).translate([0, d["y_pin"], d["z_pin"]])


def _cover(d: dict, sprung: bool):
    xc, xk, tw, under, top = d["xc"], d["xk"], d["tongue_w"] / 2, d["under"], d["under"] + d["t"]
    wide = d["y_pin"] + d["knuckle_r"] + CLEARANCE  # full width only clear of the base knuckles
    shift = d["flex"] if sprung else 0.0
    tongue = union([box((-tw, tw), (d["leg0"], d["leg1"]), (-under - d["lip_t"], under + 0.1)),
                    box((-tw, tw), (d["lip0"], d["leg0"] + 0.1), (-under - d["lip_t"], -under))])
    parts = [cylinder_x(-xk, xk, d["knuckle_r"]).translate([0, d["y_pin"], d["z_pin"]]),
             box((-xk, xk), (d["y_pin"], wide + 0.1), (under, top)),
             box((-xc, xc), (wide, d["cover_end"]), (under, top)),
             box((-tw, tw), (-d["leg1"], -d["leg0"]), (0.0, under + 0.1)),
             tongue.translate([0, shift, 0])]
    for x in ((-xc, -d["width"] / 2 - CLEARANCE), (d["width"] / 2 + CLEARANCE, xc)):
        parts.append(box(x, (wide, d["cover_end"]), (-under + CLEARANCE, top)))
    window = cylinder_x(-xc - 1, xc + 1, BUMP_R + CLEARANCE).translate([0, d["y_detent"], d["z_detent"]])
    keep = box((-d["width"] / 2, d["width"] / 2), (d["a_end"], d["cover_end"]), (-9, 9))
    return union(parts) - _bore(d) - (window - keep)


def _base(d: dict, sprung: bool):
    xc, under, c = d["xc"], d["under"], CLEARANCE
    low = -under - d["t"]
    plate = box((-xc, xc), (d["a_end"], d["cover_end"]), (low, -under))
    slot = box((-d["tongue_w"] / 2 - c, d["tongue_w"] / 2 + c),
               (d["lip0"] - c, d["leg1"] + d["flex"] + c), (low - 1, -under + 1))
    r, y, z = d["knuckle_r"], d["y_pin"], d["z_pin"]
    parts = [plate - slot, box((-xc, xc), (d["a_end"], y - r), (low, low + ANCHOR_T))]
    for x in ((-xc, -xc + d["knuckle_w"]), (xc - d["knuckle_w"], xc)):
        parts.append(cylinder_x(x[0], x[1], r).translate([0, y, z]))
        parts.append(box(x, (y - r, y + r), (-under - 0.1, z)))
    y_range = (d["y_detent"] - 1.5, d["y_detent"] + 1.5)
    for side in (-1, 1):
        root = sorted((side * (xc - 0.2), side * (xc + c + d["t"])))
        parts.append(box(root, y_range, (low, -under)))
        wall = sorted((side * (xc + c), side * (xc + c + d["t"])))
        bump_x = sorted((side * (xc - DETENT), side * (xc + c + 0.1)))
        ears = union([box(wall, y_range, (low, d["z_detent"] + 1.0)),
                      cylinder_x(bump_x[0], bump_x[1], BUMP_R).translate([0, d["y_detent"], d["z_detent"]])])
        parts.append(ears.translate([side * (EAR_FLEX if sprung else 0.0), 0, 0]))
    return union(parts) - _bore(d)


def _frame(d: dict):
    half, rb = d["width"] / 2, d["rb"]
    parts = [cylinder_x(-half, half, rb),
             box((-half, -half + d["arm"]), (0, d["cross0"] + 0.1), (-rb, rb)),
             box((half - d["arm"], half), (0, d["cross0"] + 0.1), (-rb, rb)),
             box((-half, half), (d["cross0"], d["b_end"]), (-rb, rb))]
    return union(parts)


def fold_clasp(width: float = SIZES["medium"], karat: int = 18) -> Joint:
    """A fold-over clasp for a strap or bracelet `width` mm wide (X); half a to -Y, half b to +Y."""
    d = _dims(width, karat)
    xc, under, c = d["xc"], d["under"], CLEARANCE
    low, top = -under - d["t"], under + d["t"]
    if min(LIP_UNDER - c, DETENT) < MIN_ENGAGE:
        raise JointError(f"fold clasp: catch {LIP_UNDER - c:.2f} or detent {DETENT} below {MIN_ENGAGE}")
    pin = rivet(xc, d["hole"], d["d_pin"]).translate([0, d["y_pin"], d["z_pin"]])
    bought = {"item": "hinge pin wire", "spec": f"Ø{d['d_pin']:.2f} × {2 * xc + 2.5:.1f} mm, hard {karat}k",
              "karat": karat, "qty": 1, "note": "riveted at the bench: peen both ends to the head shown in the 3DM"}
    bodies = (Body("base", _base(d, False), "a"), Body("cover", _cover(d, False), "a"),
              Body("frame", _frame(d), "b"), Body("pin", pin, "a", cast=False, bought=bought))
    anchors = {"a": Anchor((0, d["a_end"], low + ANCHOR_T / 2), (0, -1, 0), 2 * xc, ANCHOR_T),
               "b": Anchor((0, d["b_end"], 0), (0, 1, 0), width, 2 * d["rb"])}
    axis = (0.0, d["y_pin"], d["z_pin"])
    sprung = _cover(d, True)
    opened = sprung.transform(rotation_about(axis, (1, 0, 0), OPEN_DEG))
    release = Release("press the two ears out, pull the tongue off the bar and swing the cover open",
                      {"cover": opened, "base": _base(d, True)}, Motion("slide", (0, 0, 1), 0.0, 5.0))
    swept = union(sprung.transform(rotation_about(axis, (1, 0, 0), float(a)))
                  for a in np.linspace(0, OPEN_DEG, 9)[1:])
    wide = xc + c + d["t"] + EAR_FLEX
    keepout = {"a": swept, "b": box((-wide, wide), (d["y_pin"], d["cover_end"] + c), (low - c, top + c))}
    dims = {"width": width, "engage": round(LIP_UNDER - c, 3), "detent": DETENT, "pin": d["d_pin"],
            "pin_axis": axis, "open_deg": OPEN_DEG, "outer": (round(2 * (xc + c + d["t"]), 3),
                                                             round(d["b_end"] - d["a_end"], 3), round(top - low, 3))}
    notes = ("cover, base and frame are cast apart and assembled on the bought pin",)
    if karat in (21, 22):
        notes += (f"tongue and ears in {karat}k: {F.spring_note(karat)}",)
    return Joint("fold-over clasp", bodies, anchors, c, release=release, keepout=keepout, dims=dims, notes=notes)
