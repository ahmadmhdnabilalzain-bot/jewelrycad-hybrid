"""Earring backs: a lever back and an omega back. The cast metal is only what the piece needs (an eye, a post seat);
the wire, lever, post and clip are bought and are modelled so their movement and hold can be checked.

lever_back  +Y is up when worn, +Z the front of the piece, the ear loop lies in the YZ plane.
    half a  eye (cast, on top of the piece), bought frame: closed ring, front plate, ear wire, pivot ears, rivet
    half b  bought lever; Joint.motion swings it open (negative degrees about +X)
omega_back  +Z is the front of the piece, its back face is z = 0, the post runs to -Z. The halves part along Z,
            not along Y as other joints do, because that is the way a post leaves an ear.
    half a  seat (cast), bought post soldered into it, clip plate, clip rivet
    half b  bought clip arm; its tongue sits in the post's notch; Joint.motion lifts it off

The post is soldered into the seat (Joint.soldered): the two hold as one body.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np

import findings as F

from .base import (Anchor, Body, CLEARANCE, Joint, JointError, MIN_ENGAGE, Motion, box, cylinder_x, rivet,
                   union)

# -- lever back -------------------------------------------------------------------------------------------------------
# height: bought finding (16-16.6 sourced; 14 and 18 inferred). eye: cast (ID, wire), drop eye 1.6/0.8 (earring122)
# to the flat loop ID 2.1 (KOCANLI); the wire has to pass the bought ring's ID 1.25.
LEVER_SIZES = {"small": (14.0, 1.6, 0.8), "medium": (16.0, 1.85, 0.8), "large": (18.0, 2.1, 0.8)}
PLATE = (2.2, 0.6)  # front plate width and thickness (findings.lever_back)
LEVER_D = 1.0  # the lever's section; inferred
PIVOT = (2.2, -1.2)  # (y, z) of the lever's pivot; inferred
PIVOT_PIN, PIVOT_HOLE, PIVOT_R = 0.6, 0.72, 0.7  # inferred
EAR_X = (0.65, 1.15)  # pivot ears across the lever; inferred
CATCH_IN = 1.0  # how deep the wire tip sits in the lever's cup; inferred
CATCH_PLAY = 0.1  # radial play of the tip in the cup; inferred
CATCH_AT = (8.0, -8.7)  # (y, z) of the cup mouth at height 16: loop width 9.4 (Halstead S750)
LEVER_OPEN_DEG = 45.0
TAB = 1.0  # solder / fuse tab below the eye; inferred

# -- omega back -------------------------------------------------------------------------------------------------------
# clip plate Ø (friction back 5 mm standard; 4 and 6 inferred) and how far the arm loops out from the post
OMEGA_SIZES = {"small": (4.0, 4.0), "medium": (5.0, 4.6), "large": (6.0, 5.4)}
OMEGA_POST_D = 1.07  # heavy post .042" (Stuller Guardian 23357)
OMEGA_POST_LEN = F.RULES["post_len"]
NOTCH_DEPTH = 0.55  # inferred: the drawn-wire friction groove (0.08) cannot hold a clip
NOTCH_Z = (-0.6, 0.4)  # notch below / above the tongue centre: room for the tongue's arc as it lifts
TONGUE_T = 0.5  # inferred
TONGUE_GAP = 0.05  # tongue tip to notch floor
RUN_GAP = 0.075  # radial play of the post in the clip plate and of the clip on its rivet; inferred
CLIP_T = 0.6  # clip plate; inferred
CLIP_Z = -4.7  # front face of the clip plate: seat 1.2 + lobe up to 3.6 (earlobe_thickness)
ARM_D = 1.2  # inferred
OMEGA_HINGE_Y, OMEGA_HINGE_Z = -2.4, CLIP_Z - CLIP_T - 0.7
OMEGA_OPEN_DEG = 60.0


def _sizes(table: dict, size: str, what: str):
    if size not in table:
        raise JointError(f"{what}: unknown size {size!r}, one of {list(table)}")
    return table[size]


def _wire(points_yz, d: float):
    """Round wire in the YZ plane through (y, z) points."""
    return F.wire_path([(0.0, y, z) for y, z in points_yz], d)


def _ring(inner_d: float, wire: float, axis: str):
    return F.to_manifold(F.torus(inner_d, wire, axis))


def _clevis(y: float, z: float, root_z: float, r: float):
    """Two ears at (y, z) reaching from the plate face at root_z, for a rivet along X."""
    out = []
    for x in ((-EAR_X[1], -EAR_X[0]), (EAR_X[0], EAR_X[1])):
        out.append(cylinder_x(x[0], x[1], r).translate([0, y, z]))
        out.append(box(x, (y - r, y + r), sorted((z, root_z))))
    return union(out)


def _pin_bore(y: float, z: float):
    return cylinder_x(-3, 3, PIVOT_HOLE / 2).translate([0, y, z])


def _pivot_pin(y: float, z: float):
    return rivet(EAR_X[1], PIVOT_HOLE, PIVOT_PIN).translate([0, y, z])


def lever_back(karat: int = 18, size: str = "medium") -> Joint:
    """A bought lever back with the piece's cast eye hung in its closed ring. Origin: the ring's centre."""
    height, eye_id, eye_wire = _sizes(LEVER_SIZES, size, "lever back")
    w, ring_id = F.RULES["lever_wire"], F.RULES["lever_loop_id"]
    eye_wire = F.karat_value(eye_wire, "round", karat)
    if eye_wire >= ring_id - 0.1:
        raise JointError(f"lever back: eye wire {eye_wire} does not pass the ring ID {ring_id}")
    ring_r, eye_r = (ring_id + w) / 2, (eye_id + eye_wire) / 2
    eye_y = -eye_r  # the eye's top wire lies at the ring's centre
    tab_low = eye_y - eye_r - eye_wire / 2 - TAB
    eye = union([_ring(eye_id, eye_wire, "Z").translate([0, eye_y, 0]),
                 box((-eye_id / 2, eye_id / 2), (tab_low, eye_y - eye_r), (-eye_wire / 2, eye_wire / 2))])

    k = height / 16.0
    top = height - ring_r - w / 2 - w / 2  # the wire's centre line at its highest
    py, pz = PIVOT
    my, mz = CATCH_AT[0] * k, CATCH_AT[1] * k
    radius = np.hypot(my - py, mz - pz)
    ty, tz = (mz - pz) / radius, -(my - py) / radius  # the way the cup leaves the tip as the lever opens

    def along(s: float) -> tuple:
        return (my + s * ty, mz + s * tz)

    plate_top = 0.45 * height
    ear_wire = _wire([(plate_top - 0.5, 0.0), (0.66 * height, -0.2 * k), (0.84 * height, -1.4 * k), (top, -4.0 * k),
                      (0.78 * height, -6.3 * k), along(-2.0), along(-1.0), along(0.0),
                      along(CATCH_IN - w / 2)], w)  # the wire's ball end makes up the last w / 2
    plate = box((-PLATE[0] / 2, PLATE[0] / 2), (ring_r, plate_top), (-PLATE[1] / 2, PLATE[1] / 2))
    frame = union([_ring(ring_id, w, "X"), plate, ear_wire,
                   _clevis(py, pz, -PLATE[1] / 2 + 0.1, PIVOT_R)]) - _pin_bore(py, pz)

    cup_r = w / 2 + CATCH_PLAY + 0.4
    cup_len = CATCH_IN + 0.6
    tilt = np.degrees(np.arctan2(-ty, tz))  # turns +Z onto (ty, tz)

    def on_axis(r: float, s0: float, s1: float):
        solid = m3d.Manifold.cylinder(float(s1 - s0), float(r), float(r), 48).translate([0, 0, float(s0)])
        return solid.rotate([float(tilt), 0, 0]).translate([0, float(my), float(mz)])

    lever = union([cylinder_x(-LEVER_D / 2, LEVER_D / 2, PIVOT_R).translate([0, py, pz]),
                   _wire([(py, pz), (2.3, -4.2 * k), (3.2 * k, -7.2 * k), (5.2 * k, -9.3 * k),
                          along(cup_len)], LEVER_D),
                   on_axis(cup_r, 0.0, cup_len)])
    lever = lever - on_axis(w / 2 + CATCH_PLAY, -0.5, CATCH_IN + 0.15) - _pin_bore(py, pz)

    spec = {"item": "lever-back ear wire", "spec": f"{w:.2f} mm wire, ≈ {height:.0f} mm, open ring ID {ring_id}",
            "karat": karat, "qty": 1, "note": "open the ring, hang the cast eye in it, close it"}
    bodies = (Body("eye", eye, "a"), Body("frame", frame, "a", cast=False, bought=spec),
              Body("pin", _pivot_pin(py, pz), "a", cast=False), Body("lever", lever, "b", cast=False))
    anchors = {"a": Anchor((0, tab_low, 0), (0, -1, 0), eye_id, eye_wire),
               "b": Anchor((0, top, -4.0 * k), (0, 1, 0), w, w)}  # in the ear: nothing is fused here
    dims = {"height": height, "wire": w, "loop_id": ring_id, "eye_id": eye_id, "eye_wire": eye_wire,
            "engage": CATCH_IN, "pin_axis": (0.0, py, pz)}
    notes = ("the lever is held shut by the bought finding's own spring, which is not modelled",)
    if karat in (21, 22):
        notes += (f"{karat}k springs: {F.spring_note(karat)}",)
    return Joint("lever back", bodies, anchors, CLEARANCE,
                 Motion("rotate", (1, 0, 0), -LEVER_OPEN_DEG, 0.0, (0.0, py, pz)), dims=dims, notes=notes)


def omega_back(karat: int = 18, size: str = "medium") -> Joint:
    """A cast post seat with a bought post and omega clip. Origin: the post axis on the piece's back face."""
    plate_d, reach = _sizes(OMEGA_SIZES, size, "omega back")
    d_post = max(OMEGA_POST_D, F.karat_table()["ear_post"].get(int(karat), OMEGA_POST_D))
    r = d_post / 2
    boss_d, boss_h, depth = F.RULES["post_boss_d"], F.RULES["post_boss_h"], F.RULES["post_hole_depth"]
    engage = NOTCH_DEPTH - TONGUE_GAP - 2 * RUN_GAP
    if engage < MIN_ENGAGE:
        raise JointError(f"omega back: clip engages the notch by {engage:.2f} < {MIN_ENGAGE}")

    def rod(radius: float, z0: float, z1: float):
        return m3d.Manifold.cylinder(float(z1 - z0), float(radius), float(radius), 64).translate([0, 0, float(z0)])

    hole_top = -boss_h + depth
    seat = rod(boss_d / 2, -boss_h, 0.0) - rod(r + 0.025, -boss_h - 1, hole_top)
    tip = hole_top - OMEGA_POST_LEN
    notch_z = tip + F.RULES["post_notch_from_tip"]
    floor = -(r - NOTCH_DEPTH)  # the flat of the notch, on the -Y side
    post = rod(r, tip, hole_top) - box((-r - 1, r + 1), (-r - 1, floor),
                                       (notch_z + NOTCH_Z[0], notch_z + NOTCH_Z[1]))

    hy, hz = OMEGA_HINGE_Y, OMEGA_HINGE_Z
    low = CLIP_Z - CLIP_T
    plate = union([rod(plate_d / 2, low, CLIP_Z),
                   box((-EAR_X[1], EAR_X[1]), (hy - PIVOT_R, 0.0), (low, CLIP_Z)),
                   _clevis(hy, hz, low + 0.1, PIVOT_R)]) - rod(r + RUN_GAP, low - 1, CLIP_Z + 1) - _pin_bore(hy, hz)
    plate -= box((-EAR_X[0], EAR_X[0]), (-plate_d, hy + 0.5), (low - 0.01, CLIP_Z + 1))  # the arm swings up here
    loop = _wire([(hy, hz), (-reach * 0.85, hz - 0.8), (-reach, notch_z), (-reach * 0.8, tip - 0.4),
                  (-reach * 0.5, tip - 0.2), (-1.9, notch_z)], ARM_D)
    tongue = box((-0.4, 0.4), (-2.0, floor - TONGUE_GAP), (notch_z - TONGUE_T / 2, notch_z + TONGUE_T / 2))
    arm = union([cylinder_x(-EAR_X[0] + 0.15, EAR_X[0] - 0.15, PIVOT_R).translate([0, hy, hz]),
                 loop, tongue]) - _pin_bore(hy, hz)

    post_spec = {"item": "omega-back post", "karat": karat, "qty": 1,
                 "spec": f"Ø{d_post:.2f} × {OMEGA_POST_LEN:.0f} mm, one-sided notch {NOTCH_DEPTH} deep × "
                         f"{NOTCH_Z[1] - NOTCH_Z[0]:.1f} long, {notch_z - tip:.0f} mm from the tip, hard {karat}k",
                 "note": "solder into the cast seat with the notch facing down"}
    clip_spec = {"item": "omega clip", "spec": f"hinged O-back, plate Ø{plate_d:.0f} mm", "karat": karat, "qty": 1}
    bodies = (Body("seat", seat, "a"), Body("post", post, "a", cast=False, bought=post_spec),
              Body("plate", plate, "a", cast=False, bought=clip_spec),
              Body("pin", _pivot_pin(hy, hz), "a", cast=False), Body("arm", arm, "b", cast=False))
    anchors = {"a": Anchor((0, 0, 0), (0, 0, 1), boss_d, boss_d),
               "b": Anchor((0, -reach, notch_z), (0, 0, -1), ARM_D, ARM_D)}  # behind the ear: nothing fused
    keepout = {"a": rod(plate_d / 2, tip - 1, -boss_h)}  # the lobe, the post and the clip
    dims = {"post_d": d_post, "post_len": OMEGA_POST_LEN, "engage": round(engage, 3), "plate_d": plate_d,
            "lobe": round(-boss_h - CLIP_Z, 2), "boss_d": boss_d, "boss_h": boss_h, "pin_axis": (0.0, hy, hz)}
    return Joint("omega back", bodies, anchors, CLEARANCE,
                 Motion("rotate", (1, 0, 0), -OMEGA_OPEN_DEG, 0.0, (0.0, hy, hz)), keepout=keepout, dims=dims,
                 soldered=(("seat", "post"),),
                 notes=("the arm is held down by the clip's own spring, which is not modelled",))
