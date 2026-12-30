"""N5: a solitaire in a square four-claw box, hung between two chain ends, from one front photo.

    PYTHONPATH=engine python agent/pieces/N5/build.py N5.input.png out/        # both weights, sheet

Cast: the head with its two chain eyes (one body). Bought: the machine cable chain and its clasp (never in the STL).
Read on the photo (834 px; the stone is 134 px wide, so 0.0485 mm a px once the order says 6.5 mm):
- the box is seen from below: the posts' back edges lie 87 px under the stone's middle and the stone is 132 px high for 134 px
  wide, so 13 degrees and a box 1.8 mm deeper than the stone's tip;
- a claw is one corner of the box: 33 px along the top, 29 px down the side, its inner side bulging just over the stone;
- the chain eyes are small loops lying flat, seen on edge: 18 px of each stand out of the box;
- to the right of the stone a hair of gold runs unbroken from the upper claw to the lower one: a side rail between the posts,
  flush with a box a hair wider than the stone, seen because the lens stands a little to the right;
- the chain: a diamond-cut cable, a link every 27.5 px (left and right, near the head and far from it), every link planed
  flat; it hangs twisted at the head, and lies flat after about five links on the left and three to four on the right.
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import camera, checklist, claws, look, solids, versions
from bench.piece import Piece
from bench.sizes import size
from cad import chains
from cad import contour as K
from cad import heads
from cad.bracelets import chain as wire_tube
from final_check import ReadStones

STONE = size('stone')           # mm, 1.00 ct brilliant: the order's decision, the photo gives no scale
PX = 134                        # the stone's width on the photo, and the head's: the stone reaches the box's faces
CENTRE = (413, 638.5)          # the stone's middle on the photo
MM = STONE / PX                 # mm per px
TILT, SIDE = -13.0, -0.5        # deg: the box is seen a little from below, and from the right: its feet stand to the right
R = STONE / 2
HALF = R + 0.03                 # the box: a hair wider than the stone
POST = 33 * MM                  # corner post, square
ZG = heads.girdle_z('round', STONE)                     # girdle bottom above the seat plane
CROWN = heads.proportions('round', STONE)
ZT = ZG + CROWN['girdle']                                # girdle top
BACK = ZG - CROWN['pavilion'] - 1.8                      # the box's back: the depth of the undersides on the photo
EDGE = 0.25                     # rounding of the box's edges
CLAW_REACH = 0.20               # the claw's inner side goes this far over the stone's edge, at its middle
CLAW_NOSE = EDGE                # the claw's rolled edge: the box's own, or a seam shows where the claw stands on its post
CLAW_ARMS, CLAW_END = (33 * MM, 29.5 * MM), 0.10     # its arms along the box's top and down its side; how thick their ends are, less the roll
CLAW_LOW = 35.6 * MM            # the two lower claws reach further up the side
CLAW_TOP, CLAW_IN = 1.0, 0.42   # a cushion: its highest place over the girdle, this far in from the corner's rounding both ways
CLAW_DOME, CLAW_FALL = 0.34, 0.22   # how it curves down on all sides (per mm squared); and falls towards the stone (per mm)
FOOT_GAP = 26 * MM              # the opening in the middle of each face's base
FOOT_IN = 0.36                  # the feet lie back from the faces
FOOT_H, FOOT_W = 1.9, 0.8       # their height (in z) and thickness
FOOT_FILLET = 0.18              # where a foot runs into its post
RAIL_AT, RAIL_W = (-2.2, -1.15), 0.62      # side rail, z from and to: it lies on the feet, clear of the seat ring (beside it a slit of 0.06 mm); thickness
RING_R, RING_D = 2.3, 0.95      # seat ring under the stone that joins the four posts
EYE_ID, EYE_WIRE, EYE_OUT = 0.6, size('eye wire'), 0.90     # a loop each side; it stands EYE_OUT out of the box
EYE_AT = (53 * MM + 0.6 * np.sin(np.radians(-TILT))) / np.cos(np.radians(TILT)), -0.6   # y, z: read at 53 px over the middle
LIGHT = dict(ring=0.75, foot_h=1.3, foot_w=0.62, bore=2.62, rail=0.52, rail_at=(-2.0, -1.2))       # the light one: what is not seen from the front gets thinner
WIRE, LINK_W, LINK_L = 0.28, 1.05, 27.5 * MM + 2 * 0.28     # diamond-cut cable chain, straight-sided links
CUT = 0.70                      # what the diamond cut leaves of its width, both ways: 14 px
END_LINK = (0.25, 1.05, 1.95)   # the oval link that goes round each eye: wire, width, length
TWISTED, ROLL = {'left': 6.2, 'right': 3.7}, 45.0     # mm from its first link on that the cable hangs twisted, then it turns flat
CHAIN_MM = 450.0                # the bought chain with its clasp
CHAIN_PX = {                    # middle line of the chain on the photo, from the head upwards
    'left': [(326.6, 574), (311.4, 550), (299.5, 526), (286.4, 502), (274.2, 478), (260.7, 454), (247.5, 430), (234.1, 406),
             (207.9, 358), (179.8, 310), (151.6, 262), (123.1, 214), (94.8, 166), (60.0, 107)],
    'right': [(496.3, 574), (511.5, 550), (526.6, 526), (542.3, 502), (556.8, 478), (572.4, 454), (587.3, 430), (603.3, 406),
              (633.1, 358), (660.8, 310), (688.0, 262), (714.2, 214), (740.3, 166), (772.0, 107)]}
SIGNS = [(-1, 1), (1, 1), (1, -1), (-1, -1)]


def rolled(centres, r: float) -> m3d.Manifold:
    """The body a ball of radius r fills when it goes over the hull of the centres: flat or domed faces, rolled edges."""
    ball = np.asarray(m3d.Manifold.sphere(r, 72).to_mesh().vert_properties)[:, :3]
    return m3d.Manifold.hull_points((np.asarray(centres, float)[:, None] + ball[None]).reshape(-1, 3))


def box(x, y, z, r: float) -> m3d.Manifold:
    (x0, x1), (y0, y1), (z0, z1) = sorted(x), sorted(y), sorted(z)
    return rolled([(a, b, c) for a in (x0 + r, x1 - r) for b in (y0 + r, y1 - r) for c in (z0 + r, z1 - r)], r)


def claw(down: float) -> m3d.Manifold:
    """The claw of the corner (+, +): the post's corner carried up over the girdle, a broad soft cushion that falls towards
    the stone, and an inner side that bulges over its edge. down: how far it reaches along the box's side."""
    r, out = CLAW_NOSE, HALF - CLAW_NOSE
    ends = np.array([[HALF - CLAW_ARMS[0] + r, out], [out, HALF - down + r]])
    corner = np.array([out, out])
    t = np.linspace(0, 1, 41)[:, None]
    outer = np.where(t < 0.5, ends[0] + (corner - ends[0]) * 2 * t, corner + (ends[1] - corner) * (2 * t - 1))    # along the box's edges
    first, last = ends - [[0, CLAW_END], [CLAW_END, 0]]
    nose = np.full(2, (R - CLAW_REACH + r) / np.sqrt(2))
    inner = (1 - t) ** 2 * first + 2 * t * (1 - t) * (2 * nose - (first + last) / 2) + t ** 2 * last                # over the stone
    top = []
    for s in np.linspace(0, 1, 21):
        xy = outer + s * (inner - outer)
        z = ZT + CLAW_TOP - r - CLAW_DOME * ((xy - corner + CLAW_IN) ** 2).sum(1) - CLAW_FALL * (corner - xy).sum(1) / np.sqrt(2)
        top.append(np.column_stack([xy, z]))
    # its outer walls run down past the rounded top of the post: ended there, they left a groove round the box
    walls = [np.column_stack([line, np.full(len(line), z)]) for line, z in ((outer, ZT - 0.45), (inner, ZT + 0.1))]
    return rolled(np.vstack([*top, *walls]), r)


def four(corner: m3d.Manifold) -> list[m3d.Manifold]:
    return [corner.rotate([0, 0, a]) for a in (0, 90, 180, 270)]


def corners(upper: m3d.Manifold, lower: m3d.Manifold) -> list[m3d.Manifold]:
    """The part of the corner (+, +) at all four: the two at the box's top alike, and the two at its foot."""
    return [(upper if sy > 0 else lower).scale([sx, sy, 1]) for sx, sy in SIGNS]


def feet(h: float, w: float) -> list[m3d.Manifold]:
    """From each post's foot along both faces towards the middle: with the gap between, each face reads as an open C. Each runs
    into its post with a hollow fillet, its underside flush with the post's."""
    f, inner = FOOT_FILLET, HALF - POST
    parts = [((FOOT_GAP / 2, inner + 0.4), 0.0)]
    d = f * (1 - np.cos(np.linspace(0, np.pi / 2, 6)))                     # from the post outwards, and how much wider it is there
    g = f * (1 - np.sin(np.linspace(0, np.pi / 2, 6)))
    out = []
    for lo, hi in zip(range(5), range(1, 6)):
        pts = []
        for x, grow in ((inner + (EDGE + 0.1 if lo == 0 else -d[lo]), g[lo]), (inner - d[hi], g[hi])):
            pts += [(x + EDGE, y, z) for y in (HALF - FOOT_IN + grow - EDGE, HALF - FOOT_IN - w - grow + EDGE) for z in (BACK + EDGE, BACK + h + grow - EDGE)]
        parts.append((pts, None))
    for shape, grow in parts:
        one = rolled(shape, EDGE) if grow is None else box(shape, (HALF - FOOT_IN, HALF - FOOT_IN - w), (BACK, BACK + h), EDGE)
        out += [one, one.mirror([1, -1, 0])]
    return [q for part in out for q in four(part)]


def seat_ring(d: float) -> m3d.Manifold:
    z = ZG - CROWN['pavilion'] * (1 - RING_R / R) - 0.15
    ring = m3d.CrossSection.circle(d / 2, 64).translate([RING_R, 0]).revolve(288).translate([0, 0, z])
    # its bearing turned smooth, a hair wider than the seat tool, whose 72 flat sides show as bands without the stone
    tip, hole = ZG - CROWN['pavilion'], R * heads.HEAD_RULES['hole_ratio'] + 0.003
    cone = m3d.Manifold.cylinder(CROWN['pavilion'], 0.003, R + 0.003, 288).translate([0, 0, tip])
    return ring - cone - m3d.Manifold.cylinder(9, hole, hole, 288, True)


def eyes() -> tuple[m3d.Manifold, m3d.Manifold]:
    """A loop each side, lying flat, half sunk in the post; and the openings, cut free through the post's side."""
    r, (y, z) = (EYE_ID + EYE_WIRE) / 2, EYE_AT
    x = HALF + EYE_OUT - EYE_WIRE / 2 - r
    ring = m3d.CrossSection.circle(EYE_WIRE / 2, 72).translate([r, 0]).revolve(144).rotate([90, 0, 0])
    hole = m3d.Manifold.cylinder(EYE_WIRE + 0.02, EYE_ID / 2, EYE_ID / 2, 96, True).rotate([90, 0, 0])
    return K.union([ring.translate([s * x, y, z]) for s in (-1, 1)]), K.union([hole.translate([s * x, y, z]) for s in (-1, 1)])


def build_head(light: bool = False, as_set: bool = False):
    """(metal, stones). As cast its claws stand straight up beside the stone's way in; as_set: laid over it, as on the photo."""
    ring, foot_h, foot_w, rail = (LIGHT[k] for k in ('ring', 'foot_h', 'foot_w', 'rail')) if light else (RING_D, FOOT_H, FOOT_W, RAIL_W)
    # a post has its claw's own footprint and ends inside it: a rounded top beside the claw's foot leaves a pocket
    top = ZT + 0.15 + EDGE if as_set else ZT + CLAW_TOP + CLAW_REACH + claws.FILING_MM
    posts = K.union(corners(*(box((HALF - CLAW_ARMS[0], HALF), (HALF - down, HALF), (BACK, top), EDGE) for down in (CLAW_ARMS[1], CLAW_LOW))))
    if light:                                                            # the posts' inner corners, behind the stone
        posts -= m3d.Manifold.cylinder(ZG - BACK, LIGHT['bore'], LIGHT['bore'], 160).translate([0, 0, BACK - 0.5])
    loops, holes = eyes()
    side = box((HALF - rail, HALF), (-HALF + 0.6, HALF - 0.6), LIGHT['rail_at'] if light else RAIL_AT, 0.2)
    metal = K.union([posts, side, side.scale([-1, 1, 1]), *feet(foot_h, foot_w), seat_ring(ring), loops]) - holes
    metal = metal - heads.seat_cutter('round', STONE, STONE, depth=abs(BACK) + 0.5)
    if as_set:
        # only the claws are cut by the faceted stone: over the seat's smooth cone its facets leave ragged streaks
        # and the post ends under the stone: its inner corner, left standing, made a second ledge under the claw's curve
        metal = metal - m3d.Manifold.cylinder(9, R, R, 288).translate([0, 0, ZG])
        metal = metal + (K.union(corners(claw(CLAW_ARMS[1]), claw(CLAW_LOW))) - heads.gem_solid('round', STONE, STONE, grow=0.0).translate([0, 0, ZG]))
    else:
        way_in = R + claws.FIT_MM
        metal = metal - m3d.Manifold.cylinder(9, way_in, way_in, 256).translate([0, 0, ZG + CROWN['girdle'] / 2])
    casting = solids.only_body(metal.simplify(0.0003), 'N5 head')
    gem = export.Stone('round', (STONE,), (0.0, 0.0, ZG + CROWN['girdle'] / 2), (0.0, 0.0, 1.0), 'prong', (1.0, 0.0, 0.0))
    return seats.manifold_to_trimesh(casting), [gem]


def photo_camera() -> camera.Camera:
    return camera.facing((834, 834), MM, CENTRE, tilt_deg=(TILT, SIDE))


def oval_link(wire: float, width: float, length: float) -> m3d.Manifold:
    """One oval link along +X from its lower end's middle at the origin, lying in XY."""
    b, a = (width - wire) / 2, (length - wire) / 2
    t = np.linspace(-np.pi / 2, np.pi / 2, 97)
    end = np.c_[a - b + b * np.cos(t), b * np.sin(t)]
    path = np.vstack([end, -end])
    return wire_tube.tube(wire_tube.evenly(np.c_[path, np.zeros(len(path))], wire / 8), wire, 32).translate([a, 0, 0])


def planed(link: m3d.Manifold) -> m3d.Manifold:
    """A link after the diamond cut: planed flat on four sides, half way between its own plane and the next link's."""
    v = np.asarray(link.to_mesh().vert_properties)[:, :3]
    middle = (v.min(0) + v.max(0)) / 2
    along, wide, thick = np.linalg.svd(v - v.mean(0), full_matrices=False)[2]
    if np.linalg.det([along, wide, thick]) < 0:
        thick = -thick
    a, b = (wide + thick) / np.sqrt(2), (thick - wide) / np.sqrt(2)
    bar = m3d.Manifold.cube([9, CUT, CUT], True)
    return link ^ bar.transform(np.column_stack([along, a, b, middle]))


def chain(cam) -> list[tuple[str, object]]:
    """The bought chain as the photo shows it, in the plane of the eyes: a long link round each eye, then the cable."""
    out, z_eye = [], EYE_AT[1]
    pull = cam.rays(np.array([CENTRE], float))[1][0]                       # the way we look: links lie square to it
    for name, px in CHAIN_PX.items():
        origin, dirs = cam.rays(np.array(px, float))
        path = origin + dirs * ((z_eye - origin[2]) / dirs[:, 2])[:, None]
        sign = np.sign(path[0, 0])
        bar = np.array([sign * (HALF + EYE_OUT - EYE_WIRE / 2), EYE_AT[0], z_eye])     # the eye's outer side
        wire, width, length = END_LINK
        way = path[2] - bar
        way /= np.linalg.norm(way)
        low = bar - way * (EYE_WIRE / 2 + wire / 2 + 0.02)
        up = -pull - way * (-pull @ way)
        up /= np.linalg.norm(up)
        turn = np.eye(4)
        turn[:3, :3], turn[:3, 3] = np.column_stack([way, np.cross(up, way), up]), low
        first = oval_link(wire, width, length).transform(turn[:3])
        start = low + way * (length - wire - (wire + WIRE) / 2 - 0.02 - WIRE / 2)     # the cable's first link hooks in here
        line = np.vstack([start, path[2:]])
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        at = np.arange(0, along[-1], 0.6)
        line = np.column_stack([np.interp(at, along, c) for c in line.T])
        tangent = np.gradient(line, axis=0)
        tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
        face = -pull - tangent * (tangent @ -pull)[:, None]
        face /= np.linalg.norm(face, axis=1, keepdims=True)
        roll = np.radians(90 - ROLL * np.clip((at - TWISTED[name]) / 2.0, 0, 1))[:, None]
        ups = np.cos(roll) * face + np.sin(roll) * np.cross(tangent, face)
        # drawn from its far end, so that the last link, which must hook in, is the one that ends exactly at the path's end
        links = chains.drape('paperclip', line, WIRE, LINK_W, LINK_L, up=ups).links
        links = [planed(link) for link in links]
        body = m3d.Manifold.compose([first, *links])
        out.append((f'chain_{name}', seats.manifold_to_trimesh(body)))
    return out


def build(photo=None, light: bool = False) -> Piece:
    """Cast with the claws open for the setter; the pictures show them as set."""
    cam = photo_camera()
    metal, gems = build_head(light)
    drawn, _ = build_head(light, as_set=True)
    wide = 2 * (HALF + EYE_OUT)
    order = checklist.Order('necklace', '18k', 'rose', design='N5', length_mm=round(wide, 2), chain_bought_mm=round(CHAIN_MM - wide, 1),
                            stone_counts={'head.prong_4': (1, 0)})
    remarks = (f'bought, not cast: 18k rose diamond-cut cable chain, wire {WIRE:g}, link {LINK_L:.2f} x {LINK_W:g} mm, in two equal lengths, with a lobster clasp: '
               f'{CHAIN_MM:g} mm round, head and clasp included',
               f'an oval link {END_LINK[2]:g} x {END_LINK[1]:g} mm, wire {END_LINK[0]:g}, goes round each eye; solder it shut')
    return Piece(metal, gems, order, cam, [ReadStones('centre', 'round', 1, STONE)], tuple(chain(cam)), as_set=drawn, remarks=remarks,
                 built=(('head.prong_4', 1), ('chain.cable', 2), ('bail.fixed', 2)))


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    rep = versions.two_versions(piece, out, lighter=build(photo, light=True), photo=photo)
    for name in ('standard', 'lightweight'):
        r = rep[name]
        print(name, rep['lightweight_reason'] if r is None else (r['castable'], r['failing'], r['notes'], r['grams']))
    look.beside_photo(photo, piece, out / 'views')[0].save(out / 'sheet.png')
    return 0 if rep['standard']['castable'] and rep['lightweight'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
