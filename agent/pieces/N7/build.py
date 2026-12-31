"""Hinged oval bangle N7: polished tube, five runs of rope wire, four beaded boxes with a six-claw round each.

    python agent/pieces/N7/build.py N7.input.png out/

Unfinished, NOT castable: stopped after three quick rounds by a change of priorities, see NOTES.md. Pixels are the photo's own (846 wide).
Bangle frame: opening in XZ, front +Z, up in the photo +Y; u runs from the clasp (+X) over the front to the hinge.
The strip frame of bangle_curves has its y pointing DOWN in the photo.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine')]

import export
import seats
from bench import checklist, look
from bench.camera import Camera
from bench.piece import Piece, own_photo
from cad import heads
from cad.bracelets import bangle, bangle_hinge, model, sizing
from cad.bracelets.bangle_curves import Curve, manifold, one_body, oval_curve, stations, sweep
from cad.bracelets.bangle_surfaces import Band
from final_check import ReadStones

INSIDE = 180.0              # mm, ordered: inside perimeter
KARAT = 18
PHOTO_PX = 846
# Camera: outer width 704 px, tube 53 px at the front and 48 px at the back, their middles 67 px apart (63 read, 67 on the overlay)
TUBE_D = 5.2
PX_PER_MM, DISTANCE, TILT, ROLL = 9.78, 643.6, 0.1181, -0.0036        # fitted to the front's lower edge, the back's upper one, the gap
# between and both ends: 1.6 px over 88 readings. Ovals from 0.80 to 0.96 fit alike, so the trade oval stays: the photo cannot tell
CENTRE = (415.6, 410.8)
WALLS = {'standard': 0.75, 'lightweight': 0.55}         # both halves are hollow, open by a slot the photo does not show. decided
HIDDEN, BOX_CLEAR = (100.0, 88.0), 5.2    # the light version thins the tube only where nothing sees it: middle and half of that side,
# degrees of the section, 90 = straight out; and mm of the tube either side of a box's middle
SLOT, FRONT_SLOT_DEG, BACK_SLOT_DEG = 2.2, 0.0, -60.0   # its direction, from the wrist towards the photo's bottom
FACET, STEP, ROUND = 0.085, 0.4, 72     # mm round the tube and along it; sides of a small round (5 deg a facet)
BOXES_PX = (193, 335, 484, 637)
BOX, BOX_RISE, BOX_THICK = (6.5, 5.8), 1.0, 1.9    # photo: a box along and across the tube, 6.8 x 6.1 over its grains; its face over the tube; how far its sides stand straight
WELL, WELL_ROUND = (4.4, 4.2), 1.5      # photo: deep, open, its corners soft; along and across the tube
WELL_LOW, WELL_STEP = (5.0, 3.6), 4.1   # inside the tube it is narrower, or the tube's wall would go; from this height up it is WELL
PLATE, CORNER = 0.85, (5.0, 4.2)         # unseen: under the frame's plate the corners are hollowed, so no corner is a lump
WELL_FLOOR, FLOOR, LIGHT_HOLE = 2.0, 0.7, 1.5       # the ring the claws stand on, deep in the tube; light to the wrist through it
GRAIN, GRAIN_PITCH, GRAIN_ROOM = (0.42, 0.46, 0.52), 0.42, 0.33         # photo: the frame and the box's sides are covered with fine grains
STONE, STONE_LIFT = 3.2, 2.0   # 33 px; photo: the stone stands well clear of the frame on tall claws
CLAWS, CLAW_D, CLAW_RISE, CLAW_FOOT, RING_D = 6, 0.70, 0.35, 1.05, 0.55        # photo: they lean out to the stone; the foot's radius
BEAD_D, STEM_D, BEAD_AT = 1.12, 0.95, (-2.25, 0.0, 2.25)     # three on each long side
BEAD_OUT = 0.60, 0.80, 0.76                # photo: right to left; the middle ones reach the back half's edge and part the gap, the right ones do not
ROPES_PX = ((122, 161), (235, 292), (376, 434), (504, 570), (668, 709))    # each: over the top, under the bottom
ROPE_D, ROPE_PITCH, ROPE_SINK = 0.80, 1.1, 0.22     # 0.55 on the photo, thickened to cast; one full twist: two marks of 5.4 px
ROPE_FROM, ROPE_TO = -15.0, 195.0    # degrees round the tube, 0 = photo's top, 90 = the front
HINGE_WIDE, HINGE_DEEP, HINGE_LONG = 6.0, 5.5, (-3.4, 3.4)      # photo: a slim block, 58 px high, on the tube's outside only; it closes round the leaves
HINGE_LEAF = 1.6                         # mm: the leaves end inside the block
HINGE_SOLID = 3.4                       # mm of the tube either side of the seam left solid for the hinge's leaves
LATCH_WIDE, LATCH_OUT = 5.04, 1.2       # the engine's clasp drawn to fit inside the round tube, and how far out it lies
RECESS_AT, RECESS_Z = 2.38, (-3.1, -1.25)      # mm from the tube's middle plane; along the bangle from the seam
TAB = (1.1, 0.75, 1.65, 7.0)            # photo: a small tab on the outside of the front half at the seam: thick, from u, to u, reach
ROSETTES = ((6.2, 80.0, 3.2), (-8.0, 80.0, 3.5))        # photo: two pointed rosettes on top at the clasp, clear of its window: u, direction, height over the axis


def photo_camera() -> Camera:
    s, c = math.sin(TILT), math.cos(TILT)
    r = np.array([[math.cos(ROLL), -math.sin(ROLL), 0], [math.sin(ROLL), math.cos(ROLL), 0], [0, 0, 1.0]])
    return Camera(r @ np.array([[1.0, 0, 0], [0, c, -s], [0, s, c]]), DISTANCE, PX_PER_MM * DISTANCE, *CENTRE,
                  PHOTO_PX, PHOTO_PX)


def u_under(cam: Camera, curve: Curve, px: float, y: float, z: float) -> float:
    """Where along the front half the photo's column `px` meets the point (y, z) of the section."""
    u = np.linspace(0.02, 0.48, 2000) * curve.length
    x = cam.project(curve.bend(np.c_[u, np.full_like(u, y), np.full_like(u, z)]))[0][:, 0]
    if not x.min() < px < x.max():
        raise ValueError(f'N7: photo column {px} is outside the front half ({x.min():.0f} to {x.max():.0f})')
    return float(np.interp(-px, -x, u))


def circle(radius: float) -> np.ndarray:
    n = 4 * math.ceil(math.pi * radius / (2 * FACET))
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.c_[radius * np.cos(t), TUBE_D / 2 + radius * np.sin(t)]


def tube(curve: Curve, radius: float, u0: float, u1: float) -> m3d.Manifold:
    closed = u1 - u0 >= curve.length - 1e-9
    us, section = stations(u0, u1, STEP, closed), circle(radius)
    return sweep(curve, us, np.broadcast_to(section, (len(us), *section.shape)), closed)


def eased(radius: float) -> np.ndarray:
    """The inside's section where an eye reaches in, through the slot or a box: the standard's wall there, `radius` only on the
    side turned away from the wrist, which nothing sees."""
    full = TUBE_D / 2 - WALLS['standard']
    n = 4 * math.ceil(math.pi * radius / (2 * FACET))
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)                                # 90 degrees: straight out from the wrist
    from_out = np.abs((np.degrees(t) - HIDDEN[0] + 180) % 360 - 180)
    k = np.clip((HIDDEN[1] - from_out) / 15, 0, 1)
    r = full + (radius - full) * k * k * (3 - 2 * k)
    return np.c_[r * np.cos(t), TUBE_D / 2 + r * np.sin(t)]


def hollow(curve: Curve, u0: float, u1: float, slot_deg: float, wall: float, boxes=None) -> m3d.Manifold:
    """The tube's inside, with the slot that lets the investment out."""
    us, a, mid = stations(u0, u1, STEP), math.radians(slot_deg), TUBE_D / 2
    out, axis = SLOT / 2 * (mid + 1) / mid, .15                    # its sides point to the tube's axis, or its edges are blades
    flat = np.array([(-out, -mid - 1), (out, -mid - 1), (axis, 0), (-axis, 0)])
    slot = flat @ np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]) + [0, mid]
    slot = sweep(curve, us, np.broadcast_to(slot, (len(us), 4, 2)))
    if wall == WALLS['standard']:
        return tube(curve, mid - wall, u0, u1) + slot
    if boxes is None:                                           # the back half, its slot turned down: hidden on its outer side
        seen = eased(mid - wall)
        inside = sweep(curve, us, np.broadcast_to(seen, (len(us), *seen.shape)))
    else:                                                       # the front half, its slot at the wrist: hidden all round but at the boxes
        inside = tube(curve, mid - WALLS['standard'], u0, u1)
        ends = [u0, *(b + d for b in sorted(boxes) for d in (-BOX_CLEAR, BOX_CLEAR)), u1]
        inside += m3d.Manifold.batch_boolean([tube(curve, mid - wall, a, b) for a, b in zip(ends[::2], ends[1::2]) if b - a > 1], m3d.OpType.Add)
    return inside + slot


def rope(curve: Curve, u_top: float, u_bottom: float) -> m3d.Manifold:
    """A two-strand twisted wire laid half round the tube, its own fine sweep."""
    ride = (TUBE_D + ROPE_D) / 2 - ROPE_SINK
    phi = np.radians(np.linspace(ROPE_FROM, ROPE_TO, 1000))      # 5 degrees of twist a ring
    u = u_top + (u_bottom - u_top) * (phi / np.pi)
    path = curve.bend(np.c_[u, -ride * np.cos(phi), TUBE_D / 2 + ride * np.sin(phi)])
    out = path - curve.bend(np.c_[u, 0 * u, 0 * u + TUBE_D / 2])
    along = np.gradient(path, axis=0)
    along /= np.linalg.norm(along, axis=1)[:, None]
    out -= np.einsum('ij,ij->i', out, along)[:, None] * along
    out /= np.linalg.norm(out, axis=1)[:, None]
    side = np.cross(along, out)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    n, m = len(path), 72
    t = np.linspace(0, 2 * np.pi, m, endpoint=False)
    r = ROPE_D / 2 * (0.78 + 0.22 * np.cos(2 * t))       # two strands as one soft section, no knife crease
    a = t[None] + 2 * np.pi * s[:, None] / ROPE_PITCH
    rings = path[:, None] + r[None, :, None] * (np.cos(a)[..., None] * out[:, None] + np.sin(a)[..., None] * side[:, None])
    i, j = (g.ravel() for g in np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij'))
    k = (j + 1) % m
    quads = np.r_[np.c_[i * m + j, (i + 1) * m + k, (i + 1) * m + j], np.c_[i * m + j, i * m + k, (i + 1) * m + k]]
    fan = np.arange(1, m - 1)
    caps = np.r_[np.c_[0 * fan, fan + 1, fan], (n - 1) * m + np.c_[0 * fan, fan, fan + 1]]
    return manifold(rings.reshape(-1, 3), np.r_[quads, caps])


def cylinder(d: float, z0: float, z1: float) -> m3d.Manifold:
    return m3d.Manifold.cylinder(z1 - z0, d / 2, d / 2, max(ROUND, math.ceil(math.pi * d / FACET))).translate([0, 0, z0])


def soft_box(wide: float, high: float, corner: float) -> m3d.CrossSection:
    return m3d.CrossSection.square([wide - 2 * corner, high - 2 * corner], True).offset(corner, m3d.JoinType.Round, 2.0, ROUND)


def along(outline: m3d.CrossSection, pitch: float) -> tuple[np.ndarray, np.ndarray]:
    """Points every `pitch` along an outline, and which way is out of it."""
    ring = np.asarray(outline.to_polygons()[0])
    ring = np.vstack([ring, ring[:1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))]
    at = np.linspace(0, s[-1], round(s[-1] / pitch), endpoint=False)
    p, q = (np.c_[np.interp((at + d) % s[-1], s, ring[:, 0]), np.interp((at + d) % s[-1], s, ring[:, 1])] for d in (0, 1e-3))
    t = (q - p) / np.linalg.norm(q - p, axis=1)[:, None]
    return p, np.c_[t[:, 1], -t[:, 0]]


def clear_of_well(p: np.ndarray) -> np.ndarray:
    return np.hypot(*np.maximum(np.abs(p) - np.array(WELL) / 2 + WELL_ROUND, 0).T) > WELL_ROUND + .08


def grains(face: float) -> list[m3d.Manifold]:
    """photo: three rows of fine grains on the frame, and rows down the box's sides."""
    out, rng = [], np.random.default_rng(7)

    def lay(p, n, z, down):
        for q, m, d in zip(p, n, rng.choice(GRAIN, len(p))):            # laid by hand: sizes and places vary a little
            x, y = q + rng.uniform(-.05, .05) * m
            out.append(m3d.Manifold.sphere(d / 2, 28).translate([x, y, z + rng.uniform(-.05, .03) - down]))
    laid = []
    for inset in (.25, .60, .95):
        p, n = along(soft_box(BOX[0] - 2 * inset, BOX[1] - 2 * inset, max(.3, 1.6 * inset)), GRAIN_PITCH)
        out_of = clear_of_well(p)                                           # none half cut by the well
        lay(p[out_of], n[out_of], face - .09, 0)
        laid += list(p[out_of])
    for q in rng.uniform(-1, 1, (6000, 2)) * (np.array(BOX) / 2 - .22):     # and one wherever a bare spot is left
        if clear_of_well(q[None])[0] and np.linalg.norm(np.array(laid) - q, axis=1).min() > GRAIN_ROOM:
            lay(q[None], np.zeros((1, 2)), face - .09, 0)
            laid.append(q)
    p, n = along(soft_box(*BOX, .3), GRAIN_PITCH)
    for down in (.38, .84, 1.30):
        lay(p - .09 * n, n, face, down)
    return out


def box_head() -> tuple[m3d.Manifold, m3d.Manifold, m3d.Manifold, float]:
    """(metal, what is cut before the claws, claws with their seat and the ring they stand on) about the tube's inner face,
    and the girdle height."""
    face = TUBE_D + BOX_RISE
    girdle = face + STONE_LIFT
    slab = m3d.Manifold.extrude(soft_box(*BOX, .3), BOX_THICK).translate([0, 0, face - BOX_THICK])
    foot = m3d.Manifold.extrude(soft_box(BOX[0] - 1.2, 5.0, .3), .1).translate([0, 0, TUBE_D / 2 + .3])       # photo: it narrows into the tube
    metal = [m3d.Manifold.hull(slab + foot), *grains(face)]
    for x, stands in zip(BEAD_AT, BEAD_OUT):
        for side in (-1, 1):
            at = (x, side * (BOX[1] / 2 + stands), face - 0.62)
            metal.append(cylinder(STEM_D, 0, 1.2).rotate([90, 0, 0]).translate([x, at[1] + (1.2 if side < 0 else 0), at[2]]))
            metal.append(m3d.Manifold.sphere(BEAD_D / 2, ROUND).translate(at))
    well = m3d.Manifold.batch_boolean([m3d.Manifold.extrude(soft_box(*wide, r), top - low).translate([0, 0, low]) for wide, r, low, top in (
        (WELL_LOW, .5, WELL_FLOOR, WELL_STEP + .1), (WELL, WELL_ROUND, WELL_STEP, 9), (CORNER, .5, WELL_STEP, face - PLATE))], m3d.OpType.Add)
    floor = m3d.Manifold.extrude(soft_box(WELL_LOW[0] + .8, 3.6, 1.2), FLOOR).translate([0, 0, WELL_FLOOR - FLOOR])
    claws, reach = [floor - cylinder(LIGHT_HOLE, -1, WELL_FLOOR + 1)], STONE / 2 + 0.1
    foot, top = WELL_FLOOR - .1, girdle + CLAW_RISE
    lean = math.degrees(math.atan2(reach - CLAW_FOOT, girdle - foot))
    for k in range(CLAWS):                                              # photo: one of them straight up
        long = (top - foot) / math.cos(math.radians(lean))
        claw = cylinder(CLAW_D, 0, long) + m3d.Manifold.sphere(CLAW_D / 2, ROUND).translate([0, 0, long])
        claws.append(claw.rotate([0, lean, 0]).translate([CLAW_FOOT, 0, foot]).rotate([0, 0, 360 * (k + .5) / CLAWS]))
    low = girdle - 2.1
    ring = m3d.CrossSection.circle(RING_D / 2, ROUND).translate([CLAW_FOOT + (low - foot) * math.tan(math.radians(lean)), 0])
    claws.append(m3d.Manifold.revolve(ring, 2 * ROUND).translate([0, 0, low]))       # ties the claws under the stone
    cutter = heads.seat_cutter('round', STONE, STONE, 1.0, hole_ratio=None)                 # tagged: the checks read each seat by it
    level = seats.seat_level(('head', 'round', STONE, STONE, ()))
    held = m3d.Manifold.batch_boolean(claws, m3d.OpType.Add) - cutter.translate([0, 0, girdle - level])
    return m3d.Manifold.batch_boolean(metal, m3d.OpType.Add), well, held, girdle


def drop(a, b, da: float, db: float) -> m3d.Manifold:
    """A petal: one ball drawn out into a smaller one."""
    return m3d.Manifold.hull(m3d.Manifold.sphere(da / 2, 36).translate(list(a)) + m3d.Manifold.sphere(db / 2, 36).translate(list(b)))


def rosette(curve: Curve, u: float, deg: float, height: float) -> m3d.Manifold:
    """photo: a little burst of pointed petals; what the safety chain's ends were soldered under."""
    a = math.radians(deg)
    frame = curve.frame(u, -height * math.sin(a), TUBE_D / 2 + height * math.cos(a), (-math.sin(a), math.cos(a)))
    parts = [cylinder(1.6, 1.8 - height, .4), m3d.Manifold.sphere(.48, 48).translate([0, 0, 1.25])]
    for n, r0, z0, r1, z1, d0, d1, turn in ((9, .5, .3, 1.75, .45, .82, .42, 0), (7, .25, .7, 1.15, 1.35, .66, .42, .5)):
        for k in range(n):
            c = np.array([math.cos(2 * np.pi * (k + turn) / n), math.sin(2 * np.pi * (k + turn) / n)])
            parts.append(drop([*(r0 * c), z0], [*(r1 * c), z1], d0, d1))
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add).transform(frame)


def close(body: m3d.Manifold, curve: Curve, inner: tuple) -> bangle_hinge.Halves:
    """photo: the round tube runs to its open seam; no collar. The engine's two-arm clasp lies inside the tube, its barbs in a window on
    each side: press both, lift by the tab, and the front half swings up about the hinge pin. The hinge is the engine's."""
    H, J, a = bangle_hinge, bangle_hinge.J, inner[0] / 2
    joint = J.hinge(HINGE_WIDE - H.HINGE_MARGIN, KARAT, scale='rivet', leaf_len=HINGE_LEAF)
    axis_x = -(a + HINGE_DEEP - joint.dims['od'] / 2 - H.HINGE_OVER)
    clasp = H.latch(Band('plain', LATCH_WIDE, TUBE_D, 2.0), a + LATCH_OUT, axis_x, KARAT)
    big = 4 * a
    top = body ^ J.base.box((-big, big), (-big, big), (H.SPLIT / 2, big))
    bottom = body ^ J.base.box((-big, big), (-big, big), (-big, -H.SPLIT / 2))
    placed = joint.placed(np.array([[0, 0, -1, axis_x], [-1, 0, 0, 0], [0, 1, 0, 0]], float))
    reach = joint.dims['od'] / 2 + J.CLEARANCE
    notch = J.base.box((-big, axis_x), (-big, big), (-reach, reach))
    # a shallow recess for thumb and finger round each window: without it the window's corners run out to nothing on the round tube
    for side in (-1, 1):
        bottom -= J.base.box((a, a + TUBE_D), tuple(sorted((side * RECESS_AT, side * TUBE_D))), RECESS_Z)
    top, bottom = placed.fuse(top - clasp.top_cut - notch, 'b'), placed.fuse(bottom - clasp.bottom_cut - notch, 'a')
    motion = J.Motion('rotate', placed.motion.axis, 0.0, H.OPEN_DEG, placed.motion.origin)
    shut, pressed = (one_body(top + arms, 'the front half') for arms in (clasp.arms, clasp.arms_pressed))
    return H.Halves(shut, one_body(bottom, 'the back half'), placed.body('pin').solid, pressed, motion, placed.bought, clasp.strain)


def castings(cam: Camera, wall: float) -> tuple[bangle_hinge.Halves, list[export.Stone], tuple]:
    """Both halves closed on each other, the stones, and the inner oval."""
    inner, _ = sizing.oval_inner(model.Order(length_mm=INSIDE))
    curve = oval_curve(inner, TUBE_D / 2)
    half = curve.length / 2
    metal, well, claws, girdle = box_head()
    middles = [u_under(cam, curve, px, 0, TUBE_D + BOX_RISE) for px in BOXES_PX]
    frames = [curve.frame(u, 0, 0) for u in middles]
    ropes = [rope(curve, u_under(cam, curve, a, -TUBE_D / 2, TUBE_D / 2), u_under(cam, curve, b, TUBE_D / 2, TUBE_D / 2))
             for a, b in ROPES_PX]
    a, b = HINGE_LONG
    block = m3d.Manifold.hull(m3d.Manifold.batch_boolean([m3d.Manifold.sphere(.35, 48).translate([x, y, z]) for x in (a + .35, b - .35)
                              for y in (.35 - HINGE_WIDE / 2, HINGE_WIDE / 2 - .35) for z in (2.6, HINGE_DEEP - .35)],
                              m3d.OpType.Add)).transform(curve.frame(half, 0, 0))
    tab = drop([0, 0, 0], [0, 0, TAB[3] - 5], TAB[0], TAB[0]).translate([TAB[1] + .5, 0, 5 - .55]) + \
        drop([0, 0, 0], [0, 0, TAB[3] - 5], TAB[0], TAB[0]).translate([TAB[2], 0, 5 - .55])
    body = m3d.Manifold.batch_boolean([tube(curve, TUBE_D / 2, 0.0, curve.length), *ropes, *(metal.transform(f) for f in frames), block,
                                       m3d.Manifold.hull(tab).transform(curve.frame(0, 0, 0)), *(rosette(curve, *r) for r in ROSETTES)],
                                      m3d.OpType.Add)
    body -= hollow(curve, bangle_hinge.TOP_BLOCK, half - HINGE_SOLID, FRONT_SLOT_DEG, wall, middles)
    body -= hollow(curve, half + HINGE_SOLID, curve.length - bangle_hinge.BOTTOM_BLOCK, BACK_SLOT_DEG, wall)
    body = m3d.Manifold.batch_boolean([body, *(well.transform(f) for f in frames)], m3d.OpType.Subtract)
    body = m3d.Manifold.batch_boolean([body, *(claws.transform(f) for f in frames)], m3d.OpType.Add)
    body = one_body(body, 'the tube with its boxes and ropes')
    stones = [export.Stone('round', (STONE,), tuple(f[:, 3] + girdle * f[:, 2]), tuple(f[:, 2]), 'prong', tuple(f[:, 0]))
              for f in frames]
    return close(body, curve, inner), stones, inner


def build(photo: Path, light: bool = False) -> Piece:
    own_photo(photo, '846x846:000000000000000000000000049a0883'
                   '08cf03600000000000000000000000000000000000000000000000001100c21ce7300490000000000000000000000000')
    cam = photo_camera()
    halves, stones, inner = castings(cam, WALLS['lightweight' if light else 'standard'])
    parts = [('bangle_top', halves.top), ('bangle_bottom', halves.bottom)]
    linked = model.Piece('bangle_hinged', parts, bangle.inner_axis([m for _, m in parts], inner), inner[0], stones,
                         hardware=[('hinge_pin', halves.pin)],
                         links=[('bangle_top', 'bangle_bottom'), ('bangle_top', 'hinge_pin')], bought=halves.bought,
                         hinges=[model.Hinge(halves.motion, ('bangle_top',),
                                             pressed=(('bangle_top', halves.top_pressed),))])
    order = checklist.Order('bracelet', f'{KARAT}k', 'yellow', bodies=2, design='N7', bangle=True, length_mm=INSIDE)
    return Piece(seats.manifold_to_trimesh(linked.metal()), stones, order, cam,
                 [ReadStones('accent', 'round', 4, STONE)],
                 (('hinge pin', seats.manifold_to_trimesh(halves.pin)),), linked,
                 castings=tuple((name, seats.manifold_to_trimesh(m)) for name, m in parts))


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(Path(photo))
    over = look.outline(photo, piece.camera, piece.metal)
    over['image'].save(out / 'outline.png')
    print('faces', len(piece.metal.faces), 'outline', over['overlap'], flush=True)
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones,
                             findings=piece.findings, assembly=piece.assembly)
    print(json.dumps({k: rep[k] for k in ('castable', 'failing', 'notes', 'grams')}, indent=1), flush=True)
    views = look.render(piece.metal, look.gems(piece.stones), piece.camera, out / 'views', 'yellow')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
