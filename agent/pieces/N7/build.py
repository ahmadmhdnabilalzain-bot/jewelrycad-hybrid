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
from cad.bracelets import bangle, bangle_hinge, model, seat, sizing
from cad.bracelets.bangle_curves import Curve, manifold, one_body, oval_curve, stations, sweep
from cad.bracelets.bangle_surfaces import Band
from final_check import ReadStones

INSIDE = 180.0              # mm, ordered: inside perimeter
KARAT = 18
PHOTO_PX = 846
# Camera: outer width 704 px, tube 53 px at the front and 48 px at the back, their middles 67 px apart (63 read, 67 on the overlay)
TUBE_D = 5.2
PX_PER_MM, DISTANCE, TILT = 9.71, 581.0, math.asin(67 / (9.71 * 57.5))
CENTRE = (416.0, 412.0)
WALL = 1.0                  # both halves are hollow, open by a slot the photo does not show
SLOT, FRONT_SLOT_DEG, BACK_SLOT_DEG = 2.2, 0.0, -60.0   # its direction, from the wrist towards the photo's bottom
FACET, STEP, ROUND = 0.085, 0.4, 72     # mm round the tube and along it; sides of a small round (5 deg a facet)
BOXES_PX = (193, 335, 484, 637)
BOX, BOX_RISE = 6.5, 1.0    # side of a box; its face over the tube
CUP_D, CUP_FLOOR = 4.8, 4.9    # the round well, 0.4 clear of the claws; its floor over the inner face
STONE, STONE_LIFT = 3.2, 1.6   # 33 px; girdle over the box's face
CLAWS, CLAW_D, CLAW_RISE = 6, 0.6, 0.35
LIGHT_HOLE = 1.6
BEAD_D, STEM_D, BEAD_AT = 1.1, 0.8, (-2.2, 0.0, 2.2)     # three on each long side
ROPES_PX = ((115, 161), (233, 292), (366, 434), (506, 570), (660, 709))    # each: over the top, under the bottom
ROPE_D, ROPE_PITCH, ROPE_SINK = 0.75, 1.1, 0.22     # 0.55 on the photo, thickened to cast; one full twist
ROPE_FROM, ROPE_TO = -15.0, 195.0    # degrees round the tube, 0 = photo's top, 90 = the front
EYES = ((-6.0, 90.0), (2.5, 0.0))    # safety chain's eyes: u, direction in degrees from outward to the photo's top


def photo_camera() -> Camera:
    s, c = math.sin(TILT), math.cos(TILT)
    return Camera(np.array([[1.0, 0, 0], [0, c, -s], [0, s, c]]), DISTANCE, PX_PER_MM * DISTANCE, *CENTRE,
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


def hollow(curve: Curve, u0: float, u1: float, slot_deg: float) -> m3d.Manifold:
    """The tube's inside, with the slot that lets the investment out."""
    us, a, mid = stations(u0, u1, STEP), math.radians(slot_deg), TUBE_D / 2
    flat = np.array([(-SLOT / 2, -mid - 1), (SLOT / 2, -mid - 1), (SLOT / 2, 0), (-SLOT / 2, 0)])
    slot = flat @ np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]) + [0, mid]
    return tube(curve, mid - WALL, u0, u1) + sweep(curve, us, np.broadcast_to(slot, (len(us), 4, 2)))


def rope(curve: Curve, u_top: float, u_bottom: float) -> m3d.Manifold:
    """A two-strand twisted wire laid half round the tube, its own fine sweep."""
    ride = (TUBE_D + ROPE_D) / 2 - ROPE_SINK
    phi = np.radians(np.linspace(ROPE_FROM, ROPE_TO, 200))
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
    r = ROPE_D / 2 * (0.84 + 0.16 * np.cos(2 * t))       # two strands as one soft section, no knife crease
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


def box_head() -> tuple[m3d.Manifold, m3d.Manifold, m3d.Manifold, float]:
    """(metal, what is cut before the claws, claws with their seat) about the tube's inner face, and the girdle height."""
    face = TUBE_D + BOX_RISE
    girdle = face + STONE_LIFT
    block = m3d.CrossSection.square([BOX - 0.6, BOX - 0.6], True).offset(0.3, m3d.JoinType.Round, 2.0, 32)
    metal = [m3d.Manifold.extrude(block, face - TUBE_D / 2).translate([0, 0, TUBE_D / 2])]
    for x in BEAD_AT:
        for side in (-1, 1):
            at = (x, side * (BOX / 2 + 0.45), face - 0.7)
            metal.append(cylinder(STEM_D, 0, 1.2).rotate([90, 0, 0]).translate([x, at[1] + (1.2 if side < 0 else 0), at[2]]))
            metal.append(m3d.Manifold.sphere(BEAD_D / 2, ROUND).translate(at))
    well = cylinder(CUP_D, CUP_FLOOR, face + 1) + cylinder(LIGHT_HOLE, -1, CUP_FLOOR + 0.1)
    claws = []
    for k in range(CLAWS):
        a = 2 * np.pi * (k + 0.25) / CLAWS
        at = [(STONE / 2 + 0.1) * math.cos(a), (STONE / 2 + 0.1) * math.sin(a), 0]
        tip = m3d.Manifold.sphere(CLAW_D / 2, ROUND).translate([0, 0, girdle + CLAW_RISE])
        claws.append((cylinder(CLAW_D, CUP_FLOOR - 0.3, girdle + CLAW_RISE) + tip).translate(at))
    gem = export.Stone('round', (STONE,), (0, 0, girdle), (0, 0, 1), 'prong', (1, 0, 0))
    held = m3d.Manifold.batch_boolean(claws, m3d.OpType.Add) - seat.gem_solid(gem, seat.FIT)
    return m3d.Manifold.batch_boolean(metal, m3d.OpType.Add), well, held, girdle


def safety_eye(curve: Curve, u: float, deg: float) -> m3d.Manifold:
    a = math.radians(deg)
    reach = TUBE_D / 2 + 1.15
    frame = curve.frame(u, -reach * math.sin(a), TUBE_D / 2 + reach * math.cos(a), (-math.sin(a), math.cos(a)))
    ring = m3d.CrossSection.circle(0.45, ROUND).translate([1.05, 0])
    return m3d.Manifold.revolve(ring, 2 * ROUND).rotate([90, 0, 0]).transform(frame)


def castings(cam: Camera) -> tuple[bangle_hinge.Halves, list[export.Stone], tuple]:
    """Both halves closed on each other, the stones, and the inner oval."""
    inner, _ = sizing.oval_inner(model.Order(length_mm=INSIDE))
    curve = oval_curve(inner, TUBE_D / 2)
    body = tube(curve, TUBE_D / 2, 0.0, curve.length)
    metal, well, claws, girdle = box_head()
    frames = [curve.frame(u_under(cam, curve, px, 0, TUBE_D + BOX_RISE), 0, 0) for px in BOXES_PX]
    ropes = [rope(curve, u_under(cam, curve, a, -TUBE_D / 2, TUBE_D / 2), u_under(cam, curve, b, TUBE_D / 2, TUBE_D / 2))
             for a, b in ROPES_PX]
    body = m3d.Manifold.batch_boolean([body, *ropes, *(metal.transform(f) for f in frames),
                                       *(safety_eye(curve, *e) for e in EYES)], m3d.OpType.Add)
    half = curve.length / 2
    body -= hollow(curve, bangle_hinge.TOP_BLOCK, half - bangle_hinge.HINGE_BLOCK, FRONT_SLOT_DEG)
    body -= hollow(curve, half + bangle_hinge.HINGE_BLOCK, curve.length - bangle_hinge.BOTTOM_BLOCK, BACK_SLOT_DEG)
    body = m3d.Manifold.batch_boolean([body, *(well.transform(f) for f in frames)], m3d.OpType.Subtract)
    body = m3d.Manifold.batch_boolean([body, *(claws.transform(f) for f in frames)], m3d.OpType.Add)
    body = one_body(body, 'the tube with its boxes and ropes')
    stones = [export.Stone('round', (STONE,), tuple(f[:, 3] + girdle * f[:, 2]), tuple(f[:, 2]), 'prong', tuple(f[:, 0]))
              for f in frames]
    end, joint = bangle_hinge.end_band(Band('plain', TUBE_D, TUBE_D, 2.0), KARAT)
    return bangle_hinge.close_halves(body, end, joint, inner, KARAT), stones, inner


def build(photo: Path) -> Piece:
    own_photo(photo, '846x846:000000000000000000000000049a0883'
                   '08cf03600000000000000000000000000000000000000000000000001100c21ce7300490000000000000000000000000')
    cam = photo_camera()
    halves, stones, inner = castings(cam)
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
