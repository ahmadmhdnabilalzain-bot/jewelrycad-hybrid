"""Everything above the bird: the cast cartouche, two belcher chains, two figure-eight links, pin and small pearl.

All (u, v) are shown px of the photo (frame.py). Depths (z) cannot be read from one front photo: they are decisions.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh

from cad import chains
from frame import Parts, length, mm

SEG = 96
ENAMEL_DEPTH = 0.3          # mm, champleve cell

# --- cartouche, read on the 4x zoom of the top -----------------------------------------------------------
LOOP_C, LOOP_R, LOOP_HOLE_R = (806, 228), 48, 20          # round bail: outer and hole radius, px
LOOP_HALF_Z = 0.7                                         # decision: a flat cast loop 1.4 mm thick
LOOP_NECK = [(778, 255), (835, 255), (842, 272), (852, 282), (764, 282), (775, 272)]
AXIS_U = 808                                              # upright of collar and bell
COLLAR_V, COLLAR_R = (276, 306), 47                       # disc top/bottom, radius
BAND_V = (284, 297)                                       # the blue enamel band
BELL = [(303, 36), (315, 40), (330, 54), (345, 64), (362, 70), (380, 72), (392, 66), (398, 48)]  # (v, half width)
BELL_Z = 0.68                                             # plan is oval: about +-1.8 mm deep
LEDGE = [(712, 396), (722, 386), (765, 383), (808, 378), (852, 383), (900, 378), (914, 388),
         (900, 402), (850, 410), (808, 404), (765, 414), (722, 408)]   # the bar the three eyes hang from
LEDGE_HALF_Z = 0.7
EYES = {"left": ((733, 437), 34, 14), "middle": ((810, 408), 38, 17), "right": ((896, 428), 34, 14)}
EYE_HALF_Z = 0.5
# leaf ornament: middle lines as (u, v, radius px)
ARCH = [(778, 385, 7), (770, 362, 8), (776, 338, 9), (803, 325, 9), (828, 336, 9), (838, 358, 8), (828, 383, 7)]
LEAVES = [
    [(795, 392, 8), (762, 388, 9), (738, 372, 8), (728, 352, 7), (737, 340, 6)],     # left outer curl
    [(790, 390, 7), (766, 372, 8), (752, 352, 7), (754, 342, 6)],                    # left inner curl
    [(820, 392, 8), (852, 385, 9), (875, 368, 8), (886, 344, 7), (878, 332, 6)],     # right outer curl
    [(824, 390, 7), (846, 368, 8), (860, 350, 7), (856, 340, 6)],                    # right inner curl
]
BARS = [[(716, 397, 9), (738, 390, 8), (772, 392, 7)], [(844, 392, 7), (882, 385, 8), (906, 377, 9)]]  # ledge rims
DROP = [(806, 345, 6), (806, 360, 7), (808, 377, 10)]                                # central knob

# --- hanging parts ---------------------------------------------------------------------------------------
# the bird's cast side rings, as the body module casts them (interface)
RING_LEFT, RING_RIGHT = (632, 1223), (1027, 1263)
CAST_RING_OD, CAST_RING_WIRE = 2.6, 0.55
UPPER_JR = (1.8, 0.6)                                     # inner d, wire: photo ring about 3 mm over all
LOWER_JR = (1.4, 0.6)                                     # passes the cast ring's 1.5 mm hole
JR_TURN = 70.0                                            # deg out of the front plane: seen 1.1 mm wide
BELCHER_WIRE, BELCHER_WIDTH = 0.32, 1.7                   # links 45 px across, band 8 px
CHAIN_LEFT = [(728, 500), (720, 550), (715, 625), (702, 680), (690, 750), (682, 825), (677, 900), (670, 975),
              (660, 1050), (652, 1125)]
CHAIN_RIGHT = [(895, 507), (907, 575), (917, 650), (927, 725), (937, 800), (950, 875), (965, 950), (975, 1025),
               (990, 1100), (1005, 1175)]
LINK_U = 812
LINK_WIRE = 0.5
LINKS_V = [(414, 466, 522), (508, 556, 618)]              # top wire, waist, bottom wire of each link
TOP_LOBE_R, LOW_LOBE_R = 0.85, 0.75                       # mm, middle of the wire
PIN_EYE_V, PIN_EYE_R, PIN_WIRE = 604, 0.55, 0.5           # top wire of the pin's eye
PEARL_C, PEARL_HALF_W, PEARL_V = (815, 743), 63, (672, 815)
PEARL_HALF_Z = 2.2
PIN_DEPTH_V, DRILL_PLAY = 752, 0.03


# --- small solids ----------------------------------------------------------------------------------------
def mesh_of(solid: m3d.Manifold) -> trimesh.Trimesh:
    m = solid.to_mesh()
    return trimesh.Trimesh(np.array(m.vert_properties)[:, :3], np.array(m.tri_verts), process=False)


def union(solids) -> m3d.Manifold:
    return m3d.Manifold.batch_boolean(list(solids), m3d.OpType.Add)


def tube(points, radii, n: int = 72) -> m3d.Manifold:
    """A round wire through the points, its radius running from one to the next; round ends."""
    balls = [m3d.Manifold.sphere(r, n).translate(list(p)) for p, r in zip(points, radii)]
    return union(m3d.Manifold.batch_hull([a, b]) for a, b in zip(balls, balls[1:]))


def smooth(points: np.ndarray, per: int = 5) -> np.ndarray:
    """Catmull-Rom through the rows (any number of columns)."""
    p = np.vstack([points[0], points, points[-1]])
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for t in np.linspace(0, 1, per, endpoint=False):
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array([*out, points[-1]])


def cross_section(pixels) -> m3d.CrossSection:
    return m3d.CrossSection([[mm(u, v)[:2] for u, v in pixels]], m3d.FillRule.NonZero)


def circle(pixel, r_px: float) -> m3d.CrossSection:
    return m3d.CrossSection.circle(length(r_px), SEG).translate(list(mm(*pixel)[:2]))


def plate(shape: m3d.CrossSection, half_z: float, round_r: float = 0.25) -> m3d.Manifold:
    """A flat cast plate, z = +-half_z, its front and back edges rounded."""
    layers = []
    for a in np.linspace(0, np.pi / 2, 7):
        inset = round_r * (1 - np.cos(a))
        h = half_z - round_r + round_r * np.sin(a)
        section = shape.offset(-inset, m3d.JoinType.Round, circular_segments=SEG) if inset else shape
        layers.append(section.extrude(2 * h).translate([0, 0, -h]))
    return union(layers)


def turned(profile_rv) -> m3d.Manifold:
    """A body turned about the cartouche's upright; profile rows (radius mm, v px)."""
    pts = [(r, mm(AXIS_U, v)[1]) for r, v in profile_rv]
    pts = [(0.0, pts[0][1]), *pts, (0.0, pts[-1][1])]
    cs = m3d.CrossSection([pts], m3d.FillRule.NonZero)
    return cs.revolve(SEG * 2).rotate([-90, 0, 0]).translate([mm(AXIS_U, 0)[0], 0, 0])


# --- the cartouche ---------------------------------------------------------------------------------------
def bail_loop() -> m3d.Manifold:
    return plate(circle(LOOP_C, LOOP_R) - circle(LOOP_C, LOOP_HOLE_R) + cross_section(LOOP_NECK), LOOP_HALF_Z)


def collar() -> m3d.Manifold:
    r = length(COLLAR_R)
    top, bottom = COLLAR_V
    return turned([(r - 0.1, top), (r, top + 3), (r, bottom - 3), (r - 0.1, bottom)])


def enamel_ring(outer: float) -> m3d.Manifold:
    """The band: from the cell's floor out to `outer` mm."""
    floor = length(COLLAR_R) - ENAMEL_DEPTH
    return turned([(outer, BAND_V[0]), (outer, BAND_V[1])]) - turned([(floor, BAND_V[0] - 8), (floor, BAND_V[1] + 8)])


def bell() -> m3d.Manifold:
    body = turned([(length(r), v) for v, r in BELL])
    x = mm(AXIS_U, 0)[0]
    return body.translate([-x, 0, 0]).scale([1, 1, BELL_Z]).translate([x, 0, 0])


def skin_z(u: float, v: float) -> float:
    """Front of the bell at (u, v), mm; 0 beyond its side."""
    half = np.interp(v, [b[0] for b in BELL], [b[1] for b in BELL])
    return BELL_Z * length(float(np.sqrt(max(half ** 2 - (u - AXIS_U) ** 2, 0.0))))


def rib_point(u: float, v: float, r: float, side: int, lift: float) -> np.ndarray:
    return mm(u, v, side * max(skin_z(u, v) + lift * length(r), 0.35))


def ornament(line, side: int, lift: float = 0.35) -> m3d.Manifold:
    """A leaf rib lying on the bell, sunk into it by part of its radius. side: +1 front, -1 back."""
    rows = smooth(np.array(line, float))
    return tube([rib_point(u, v, r, side, lift) for u, v, r in rows], [length(r) for *_, r in rows])


def leaf_web(line, side: int) -> m3d.Manifold:
    """Ties a curl to the bell where it runs out past the bell's side."""
    tip = rib_point(*line[len(line) // 2], side, 0.35)
    return tube([mm(AXIS_U, 385, side * 0.4), tip], [0.45, 0.3])


def leaf_blade(outer, inner, side: int) -> m3d.Manifold:
    """The thin sheet of a leaf between its two curls, sunk under their ribs."""
    def row(line):
        p = smooth(np.array(line, float))
        at = np.linspace(0, len(p) - 1, 12)
        p = np.array([[np.interp(t, np.arange(len(p)), p[:, k]) for k in range(3)] for t in at])
        return [rib_point(u, v, r, side, 0.0) for u, v, r in p]
    a, b = row(outer), row(inner)
    ball = lambda q: m3d.Manifold.sphere(0.17, 72).translate(list(q))
    return union(m3d.Manifold.batch_hull([ball(q) for q in (a[i], a[i + 1], b[i], b[i + 1])]) for i in range(11))


def leaves() -> list[m3d.Manifold]:
    out = []
    for side in (1, -1):                       # decision: the hidden back repeats the front
        out += [ornament(ARCH, side), ornament(DROP, side, 0.8)]
        out += [ornament(line, side) for line in LEAVES] + [leaf_web(line, side) for line in LEAVES]
        out += [leaf_blade(*LEAVES[:2], side), leaf_blade(*LEAVES[2:], side)]
        out += [tube([mm(u, v, side * 0.5) for u, v, _ in bar], [length(r) for *_, r in bar]) for bar in BARS]
    return out


def eyes() -> m3d.Manifold:
    return union(plate(circle(c, r) - circle(c, hole), EYE_HALF_Z, 0.2) for c, r, hole in EYES.values())


def through_holes() -> m3d.Manifold:
    """Kept open through everything that meets the eyes and the bail."""
    holes = [(c, hole) for c, _, hole in EYES.values()] + [(LOOP_C, LOOP_HOLE_R)]
    return union(circle(c, hole).extrude(8).translate([0, 0, -4]) for c, hole in holes)


def cartouche() -> m3d.Manifold:
    bodies = [bail_loop(), collar(), bell(), plate(cross_section(LEDGE), LEDGE_HALF_Z), eyes(), *leaves()]
    return union(bodies) - through_holes()


# --- bought parts ----------------------------------------------------------------------------------------
def jump_ring(centre, inner: float, wire: float, turn_deg: float) -> m3d.Manifold:
    """turn_deg about the upright: 0 faces front, 90 is seen edge-on."""
    ring = m3d.CrossSection.circle(wire / 2, 24).translate([(inner + wire) / 2, 0]).revolve(SEG)
    return ring.rotate([0, turn_deg, 0]).translate(list(centre))


def upper_ring(eye: str, turn: float) -> tuple[np.ndarray, m3d.Manifold]:
    """The ring hanging in a side eye, and the point of its lowest wire."""
    c, _, hole = EYES[eye]
    inner, wire = UPPER_JR
    radius = (inner + wire) / 2
    top = mm(*c) + [0, -length(hole) + wire / 2 + 0.14, 0]     # rests in the eye, clear of its two faces
    centre = top - [0, radius, 0]
    return centre - [0, radius, 0], jump_ring(centre, inner, wire, turn)


def lower_ring(ring_px, turn: float) -> tuple[np.ndarray, m3d.Manifold]:
    """The ring through a cast side ring, and the point of its highest wire."""
    inner, wire = LOWER_JR
    radius = (inner + wire) / 2
    cast_top = mm(*ring_px) + [0, (CAST_RING_OD - CAST_RING_WIRE) / 2, 0]
    bottom = cast_top - [0, CAST_RING_WIRE / 2 + wire / 2 + 0.03, 0]
    centre = bottom + [0, radius, 0]
    return centre + [0, radius, 0], jump_ring(centre, inner, wire, turn)


def belcher(start: np.ndarray, middle, end: np.ndarray) -> m3d.Manifold:
    """Its first link is drawn round the upper ring's wire, its run ends round the lower ring's."""
    hook = 0.62                                                # tip of a link past the wire it hangs on
    between = [mm(u, v) for u, v in middle if start[1] - 0.5 > mm(u, v)[1] > end[1] + 0.5]
    path = [start + [0, hook, 0], *between, end - [0, hook, 0]]
    return chains.drape("belcher", path, BELCHER_WIRE, BELCHER_WIDTH, up=(0, 0, 1)).metal()


def chain_side(name: str, eye: str, ring_px, middle, turn: float) -> list:
    start, top = upper_ring(eye, turn)
    end, bottom = lower_ring(ring_px, turn)
    return [(f"jump_ring_{name}_top", mesh_of(top)), (f"chain_{name}", mesh_of(belcher(start, middle, end))),
            (f"jump_ring_{name}_bottom", mesh_of(bottom))]


def lobe(wire_end: float, waist: float, radius: float, across: int) -> m3d.Manifold:
    """One drop-shaped loop of a figure-eight link: pointed at the waist, round at its far end (wire_end y, mm).
    across: 0 = the loop faces the front (XY), 2 = it is seen edge-on (ZY)."""
    way = np.sign(wire_end - waist)
    centre = wire_end - way * radius
    open_angle = np.arccos(np.clip(radius / abs(centre - waist), -1, 1))
    angle = np.linspace(-(np.pi - open_angle), np.pi - open_angle, 25)
    arc = np.c_[radius * np.sin(angle), centre + way * radius * np.cos(angle)]
    origin = mm(LINK_U, 0)
    points = [origin + [x if across == 0 else 0, y - origin[1], x if across == 2 else 0]
              for x, y in np.vstack([[0, waist], arc, [0, waist]])]
    return tube(points, [LINK_WIRE / 2] * len(points), 16)


def figure_eight(top_v: float, waist_v: float, bottom_v: float) -> m3d.Manifold:
    """Its upper loop is turned a quarter against the lower one, so that each passes through the next."""
    top, waist, bottom = (mm(LINK_U, v)[1] for v in (top_v, waist_v, bottom_v))
    return lobe(top, waist, TOP_LOBE_R, 2) + lobe(bottom, waist, LOW_LOBE_R, 0)


def pearl_pin() -> m3d.Manifold:
    centre = mm(LINK_U, PIN_EYE_V) - [0, PIN_EYE_R, 0]
    eye = jump_ring(centre, 2 * PIN_EYE_R - PIN_WIRE, PIN_WIRE, 90.0)
    stem = tube([centre - [0, PIN_EYE_R, 0], mm(LINK_U, PIN_DEPTH_V)], [PIN_WIRE / 2] * 2)
    return eye + stem


def pearl() -> m3d.Manifold:
    """A small oval pearl, a little fuller below, drilled from the top for the pin."""
    half_h = length((PEARL_V[1] - PEARL_V[0]) / 2)
    body = m3d.Manifold.sphere(1.0, 96).scale([length(PEARL_HALF_W), half_h, PEARL_HALF_Z])
    body = body.warp(lambda p: (p[0] * (1 - 0.06 * p[1] / half_h), p[1], p[2] * (1 - 0.06 * p[1] / half_h)))
    body = body.translate(list(mm(*PEARL_C)))
    hole = PIN_WIRE / 2 + DRILL_PLAY
    floor = mm(LINK_U, PIN_DEPTH_V)[1] - hole
    top = mm(LINK_U, PEARL_V[0])[1] + 0.5
    drill = m3d.Manifold.cylinder(top - floor, hole, hole, 32).rotate([-90, 0, 0])
    return body - drill.translate([mm(LINK_U, 0)[0], floor, 0])


def hole_centre() -> np.ndarray:
    """Middle of the bail loop's opening, mm (the opening runs along Z)."""
    return mm(*LOOP_C)


def build() -> Parts:
    cell = enamel_ring(length(COLLAR_R) + 0.2)
    findings = chain_side("left", "left", RING_LEFT, CHAIN_LEFT, JR_TURN)
    findings += chain_side("right", "right", RING_RIGHT, CHAIN_RIGHT, -JR_TURN)
    findings += [(f"figure_eight_{i}", mesh_of(figure_eight(*v))) for i, v in enumerate(LINKS_V, 1)]
    findings += [("pearl_pin", mesh_of(pearl_pin()))]
    return Parts(metal=[mesh_of(cartouche().simplify(0.002))], cuts=[mesh_of(cell)],
                 fills=[("enamel_blue", mesh_of(enamel_ring(length(COLLAR_R)))), ("pearl", mesh_of(pearl()))],
                 findings=findings)
