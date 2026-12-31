"""Everything above the bird: the cast cartouche, two belcher chains, two figure-eight links, pin and small pearl.

All (u, v) are shown px of the photo (frame.py). Depths (z) cannot be read from one front photo: they are decisions.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh
from shapely.geometry import Point, Polygon

import seats
from scipy.interpolate import PchipInterpolator
from bench.links import figure_eight, tapered_wire
from bench.pearls import peg_floor, drilled_pearl
from frame import Parts, length, mm
from bench.solids import joined as union

SEG = 96
WIRE_STEP, SIMPLIFY = 0.03, 0.001      # mm: coarser turns the cartouche's facets over the 5 degree detail bar
ENAMEL_DEPTH = 0.3          # mm, champleve cell

# --- cartouche, read on the 4x zoom of the top -----------------------------------------------------------
LOOP_C, LOOP_R, LOOP_HOLE_R = (806, 228), 48, 20          # round bail: outer and hole radius, px
LOOP_HALF_Z = 0.7                                         # decision: a flat cast loop 1.4 mm thick
LOOP_NECK = [(762, 245), (775, 271), (772, 282), (845, 282), (840, 271), (850, 245), (826, 257), (786, 257)]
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
CUP = ((803, 357), (38, 37), 1.25, 0.36)      # the open flower: middle, half sizes px, depth mm and its wall
BUD = [(804, 353, 7), (804, 364, 10), (805, 378, 8)]                                 # stands out of the cup
BUD_OUT = 0.75                                # mm the bud's face stands before the bell's skin
LEAVES = [
    [(795, 392, 8), (762, 385, 9), (737, 368, 8), (729, 348, 7), (736, 334, 6), (746, 338, 6)],     # left outer curl
    [(790, 390, 7), (767, 372, 9), (750, 355, 9), (746, 344, 8)],                    # left inner curl
    [(820, 392, 8), (852, 384, 9), (872, 368, 8), (881, 348, 7), (879, 332, 6), (888, 337, 6)],     # right outer curl
    [(824, 390, 7), (846, 374, 9), (861, 357, 9), (861, 344, 8)],                    # right inner curl
]
BARS = [[(716, 397, 9), (738, 390, 8), (772, 392, 7)], [(844, 392, 7), (882, 385, 8), (906, 377, 9)]]  # ledge rims
CURL_OUT = 0.6                                # mm the leaves' tips turn out towards the eye

# --- hanging parts ---------------------------------------------------------------------------------------
# the bird's cast side rings, as the body module casts them (interface)
RING_LEFT, RING_RIGHT = (632, 1223), (1027, 1263)
CAST_RING_OD, CAST_RING_WIRE = 3.3, 0.7
LINK_ROOM = 0.1                 # mm the shoulder keeps from a chain's last links
UPPER_JR = (2.0, 0.6)                                     # inner d, wire: photo ring about 3 mm over all
JR_TURN = 70.0                                            # deg out of the front plane: seen 1.1 mm wide
BAND = (0.26, 0.7)                                       # chain links are rolled from flat band: thick, wide, mm
HOOK = (0.81, 0.82)                                       # tip of the first and last link past the ring wire it hangs on, mm
BAND_LINK = (1.74, 2.25)                                  # a link over all, across and along the run
CHAIN_LEFT = [(728, 500), (720, 550), (715, 625), (702, 680), (690, 750), (682, 825), (677, 900), (670, 975),
              (660, 1050), (652, 1125)]
CHAIN_RIGHT = [(895, 507), (907, 575), (917, 650), (927, 725), (937, 800), (950, 875), (970, 950), (982, 1025),
               (995, 1100), (1005, 1175)]
LINK_U = 812
LINK_WIRE = 0.5
LINKS_V = [(414, 466, 522), (508, 556, 618)]              # top wire, waist, bottom wire of each link
TOP_LOBE_R, LOW_LOBE_R = 0.85, 0.75                       # mm, middle of the wire
PIN_EYE_V, PIN_EYE_R, PIN_WIRE = 604, 0.55, 0.5           # top wire of the pin's eye
PEARL_C, PEARL_HALF_W, PEARL_V = (815, 743), 63, (672, 815)
PEARL_HALF_Z = 2.2
PIN_DEPTH_V = 752
PIN_STEM = peg_floor(18)        # mm: the bought pin's shaft in the pearl, the post floor bench.pearls holds
RIB_FLOOR = 0.45               # mm: the finest rib end read on the photo (6 px radius), sunk in the bell


# --- small solids ----------------------------------------------------------------------------------------
def mesh_of(solid: m3d.Manifold) -> trimesh.Trimesh:
    return seats.manifold_to_trimesh(solid)


def smooth(points: np.ndarray, per: int = 5) -> np.ndarray:
    """Catmull-Rom through the rows (any number of columns): the rows of a leaf's sheet."""
    p = np.vstack([points[0], points, points[-1]])
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for t in np.linspace(0, 1, per, endpoint=False):
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array([*out, points[-1]])


def wire(points, diameters, floor: float = RIB_FLOOR) -> m3d.Manifold:
    return seats.trimesh_to_manifold(tapered_wire(points, diameters, floor=floor, step=WIRE_STEP))


def outline(pixels) -> Polygon:
    return Polygon([mm(u, v)[:2] for u, v in pixels])


def disc(pixel, r_px: float) -> Polygon:
    return Point(*mm(*pixel)[:2]).buffer(length(r_px), quad_segs=SEG // 4)


def plate(shape: Polygon, half_z: float, round_r: float = 0.25, rise: float | None = None) -> m3d.Manifold:
    """A flat cast plate, z = +-half_z, its front and back edges rounded over round_r in the plane and `rise` in depth
    (None: round_r); the outline's holes stay open."""
    rise = round_r if rise is None else rise
    rings = [np.array(r.coords)[:-1].tolist() for r in (shape.exterior, *shape.interiors)]
    inner = m3d.CrossSection(rings, m3d.FillRule.EvenOdd).offset(-round_r, m3d.JoinType.Round, circular_segments=SEG)
    core = inner.simplify(1e-3).extrude(2 * (half_z - rise)).translate([0, 0, rise - half_z])
    return core.minkowski_sum(m3d.Manifold.sphere(1.0, 72).scale([round_r, round_r, rise]))


def washer(centre, r_px: float, hole_px: float, half_z: float, round_r: float, rise: float) -> m3d.Manifold:
    """A flat ring in the front plane, its edges rounded like a plate's."""
    a, b = length(hole_px), length(r_px)
    q = np.linspace(0, np.pi / 2, 20)
    top = np.c_[np.r_[b - round_r + round_r * np.sin(q), a + round_r - round_r * np.cos(q[::-1])[::-1]],
                np.r_[half_z - rise + rise * np.cos(q), half_z - rise + rise * np.sin(q)]]
    outer, inner = top[:20], top[20:]
    section = np.vstack([inner, outer, outer[::-1] * [1, -1], inner[::-1] * [1, -1]])
    return m3d.Manifold.revolve(m3d.CrossSection([section], m3d.FillRule.NonZero), SEG).translate(list(mm(*centre)))


def turned(profile_rv) -> m3d.Manifold:
    """A body turned about the cartouche's upright; profile rows (radius mm, v px)."""
    pts = [(r, mm(AXIS_U, v)[1]) for r, v in profile_rv]
    pts = [(0.0, pts[0][1]), *pts, (0.0, pts[-1][1])]
    cs = m3d.CrossSection([pts], m3d.FillRule.NonZero)
    return cs.revolve(SEG * 2).rotate([-90, 0, 0]).translate([mm(AXIS_U, 0)[0], 0, 0])


# --- the cartouche ---------------------------------------------------------------------------------------
def bail_loop() -> m3d.Manifold:
    return washer(LOOP_C, LOOP_R, LOOP_HOLE_R, LOOP_HALF_Z, 0.45, 0.6) + plate(outline(LOOP_NECK), LOOP_HALF_Z, 0.3, 0.5)


def collar() -> m3d.Manifold:
    r = length(COLLAR_R)
    top, bottom = COLLAR_V
    return turned([(r - 0.1, top), (r, top + 3), (r, bottom - 3), (r - 0.1, bottom)])


def enamel_ring(outer: float) -> m3d.Manifold:
    """The band: from the cell's floor out to `outer` mm."""
    floor = length(COLLAR_R) - ENAMEL_DEPTH
    return turned([(outer, BAND_V[0]), (outer, BAND_V[1])]) - turned([(floor, BAND_V[0] - 8), (floor, BAND_V[1] + 8)])


def bell() -> m3d.Manifold:
    rows, half = np.array(BELL, float).T                  # a smooth profile: straight pieces kink over the detail bar
    fine = np.linspace(rows[0], rows[-1], 120)
    body = turned([(length(r), v) for v, r in zip(fine, PchipInterpolator(rows, half)(fine))])
    x = mm(AXIS_U, 0)[0]
    return body.translate([-x, 0, 0]).scale([1, 1, BELL_Z]).translate([x, 0, 0])


def skin_z(u: float, v: float) -> float:
    """Front of the bell at (u, v), mm; 0 beyond its side."""
    half = np.interp(v, [b[0] for b in BELL], [b[1] for b in BELL])
    return BELL_Z * length(float(np.sqrt(max(half ** 2 - (u - AXIS_U) ** 2, 0.0))))


def rib_point(u: float, v: float, r: float, side: int, lift: float) -> np.ndarray:
    out = CURL_OUT * float(np.clip((abs(u - AXIS_U) - 36) / 40, 0, 1))
    return mm(u, v, side * (max(skin_z(u, v) + lift * length(r), 0.35) + out))


def ornament(line, side: int, lift: float = 0.35) -> m3d.Manifold:
    """A leaf rib lying on the bell, sunk into it by part of its radius. side: +1 front, -1 back."""
    return wire([rib_point(u, v, r, side, lift) for u, v, r in line], [2 * length(r) for *_, r in line])


def leaf_web(line, side: int) -> m3d.Manifold:
    """Ties a curl to the bell where it runs out past the bell's side."""
    tip = rib_point(*line[len(line) // 2], side, 0.35)
    return wire([mm(AXIS_U, 385, side * 0.4), tip], (0.9, 0.6))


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


def flower(side: int) -> m3d.Manifold:
    """The open cup on the bell with its rolled lip, and the bud that hangs out of it."""
    (u, v), half, deep, wall = CUP
    at = mm(u, v, skin_z(u, v) - 0.35)
    ball = m3d.Manifold.sphere(1.0, 2 * SEG)
    a, b = (length(h) for h in half)
    outer = ball.scale([a, b, deep]).translate(list(at))
    inner = ball.scale([a - wall, b - wall, deep - 0.1]).translate([*at[:2], at[2] + 0.42])
    lip_z = at[2] + 0.62
    k = np.sqrt(1 - (0.62 / deep) ** 2)
    turn = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    lip = seats.trimesh_to_manifold(tapered_wire(np.c_[at[0] + (a * k - wall / 2) * np.cos(turn), at[1] + (b * k - wall / 2) * np.sin(turn),
                                                 np.full(24, lip_z)], RIB_FLOOR, floor=RIB_FLOOR, step=WIRE_STEP, closed=True))
    cup = (outer - inner).trim_by_plane([0, 0, -1], -lip_z) + lip
    front = skin_z(u, v) + BUD_OUT
    bud = wire([mm(p, q, front - length(r) - (0.45 if i == 0 else 0.0)) for i, (p, q, r) in enumerate(BUD)],
               [2 * length(r) for *_, r in BUD])
    whole = cup + bud + wire([mm(804, 356, 0.4), mm(804, 356, front - 0.5)], (0.5, 0.5))
    return whole if side > 0 else whole.mirror([0, 0, 1])


def leaves() -> list[m3d.Manifold]:
    out = []
    for side in (1, -1):                       # decision: the hidden back repeats the front
        out += [flower(side)]
        out += [ornament(line, side) for line in LEAVES] + [leaf_web(line, side) for line in LEAVES]
        out += [leaf_blade(*LEAVES[:2], side), leaf_blade(*LEAVES[2:], side)]
        out += [wire([mm(u, v, side * 0.5) for u, v, _ in bar], [2 * length(r) for *_, r in bar]) for bar in BARS]
    return out


def eyes() -> m3d.Manifold:
    return union(washer(c, r, hole, EYE_HALF_Z, 0.32, 0.42) for c, r, hole in EYES.values())


def through_holes() -> m3d.Manifold:
    """Kept open through everything that meets the eyes and the bail."""
    holes = [(c, hole) for c, _, hole in EYES.values()] + [(LOOP_C, LOOP_HOLE_R)]
    return union(m3d.Manifold.cylinder(8, length(hole), length(hole), SEG, center=True).translate(list(mm(*c)))
                 for c, hole in holes)


def cartouche() -> m3d.Manifold:
    bodies = [bail_loop(), collar(), bell(), plate(outline(LEDGE), LEDGE_HALF_Z), eyes(), *leaves()]
    return union(bodies) - through_holes()


# --- bought parts ----------------------------------------------------------------------------------------
def jump_ring(centre, inner: float, gauge: float, turn_deg: float) -> m3d.Manifold:
    """turn_deg about the upright: 0 faces front, 90 is seen edge-on."""
    a, t = np.linspace(0, 2 * np.pi, 24, endpoint=False), np.radians(turn_deg)
    r = (inner + gauge) / 2
    points = np.asarray(centre) + r * np.c_[np.cos(a) * np.cos(t), np.sin(a), -np.cos(a) * np.sin(t)]
    return seats.trimesh_to_manifold(tapered_wire(points, gauge, floor=gauge, closed=True))


def upper_ring(eye: str, turn: float) -> tuple[np.ndarray, m3d.Manifold]:
    """The ring hanging in a side eye, and the point of its lowest wire."""
    c, _, hole = EYES[eye]
    inner, wire = UPPER_JR
    radius = (inner + wire) / 2
    top = mm(*c) + [0, -length(hole) + wire / 2 + 0.14, 0]     # rests in the eye, clear of its two faces
    centre = top - [0, radius, 0]
    return centre - [0, radius, 0], jump_ring(centre, inner, wire, turn)


def band_link(grow: float = 0.0) -> m3d.Manifold:
    """One bought chain link, its hole along Z and its run along Y: a flat band, rounded outside. grow: mm all round."""
    r = BAND_LINK[0] / 2 - BAND[0] - grow
    thick, wide = (q + 2 * grow for q in BAND)
    t = np.linspace(-np.pi / 2, np.pi / 2, 25)
    dome = np.c_[r + 0.6 * thick + 0.4 * thick * np.cos(t), wide / 2 * np.sin(t)]
    ring = m3d.Manifold.revolve(m3d.CrossSection([np.vstack([[r, -wide / 2], dome, [r, wide / 2]])]), SEG)
    return ring.scale([1, BAND_LINK[1] / BAND_LINK[0], 1])


def belcher(start: np.ndarray, middle, end: np.ndarray, turn: float, grow: float = 0.0) -> list[m3d.Manifold]:
    """Its first link is drawn round the upper ring's wire, its last round the lower ring's; each stands square to the
    next. The upper
    ring stands `turn` degrees off the front, the cast ring faces it: the chain's quarter turns make up the difference. The pitch is the taut one or just under it, so that the links never touch."""
    between = [mm(u, v) for u, v in middle if start[1] - 2.5 > mm(u, v)[1] > end[1] + 2.5]
    path = smooth(np.array([start + [0, HOOK[0], 0], *between, end - [0, HOOK[1], 0]]), 20)
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    thick, wide = BAND
    a, b = BAND_LINK[0] / 2 - thick, (BAND_LINK[0] / 2 - thick) * BAND_LINK[1] / BAND_LINK[0]
    taut = 2 * b * np.sqrt(1 - (wide / 2 / a) ** 2) - 0.05     # the edges of two bands meet first
    count = int(np.ceil((along[-1] - BAND_LINK[1]) / taut)) + 1
    count += count % 2                                         # the first link faces the viewer, the last is edge-on
    at = np.linspace(BAND_LINK[1] / 2, along[-1] - BAND_LINK[1] / 2, count)
    link, out = band_link(grow), []
    for i, s in enumerate(at):
        c, d = (np.array([np.interp(q, along, path[:, k]) for k in range(3)]) for q in (s, s + 0.4))
        run = (c - d) / np.linalg.norm(c - d)
        a = np.radians(np.interp(s, at[[0, -1]], [abs(turn), 90.0]))
        face = np.array([-np.sign(turn) * np.cos(a), 0.0, np.sin(a)])
        z = face - (face @ run) * run
        z /= np.linalg.norm(z)
        x = np.cross(run, z)
        x, z = (x, z) if i % 2 == 0 else (-z, x)
        out.append(link.transform(np.column_stack([x, run, z, c])))
    return out


def chain_links(eye: str, ring_px, middle, turn: float) -> list[m3d.Manifold]:
    """The upper ring and every link below it."""
    start, top = upper_ring(eye, turn)
    end = mm(*ring_px) + [0, (CAST_RING_OD - CAST_RING_WIRE) / 2, 0]                 # the cast ring's highest wire
    return [top, *belcher(start, middle, end, turn)]


def chains() -> dict:
    return {"left": chain_links("left", RING_LEFT, CHAIN_LEFT, JR_TURN), "right": chain_links("right", RING_RIGHT, CHAIN_RIGHT, -JR_TURN)}


def chain_side(name: str, eye: str, ring_px, middle, turn: float) -> list:
    top, *links = chain_links(eye, ring_px, middle, turn)
    return [(f"jump_ring_{name}", mesh_of(top)), (f"chain_{name}", trimesh.util.concatenate([mesh_of(q) for q in links]))]


def link_rooms(room: float = LINK_ROOM) -> list[m3d.Manifold]:
    """The space each chain's last links need beside their cast ring: the shoulder stands close behind the left one."""
    out = []
    for eye, ring_px, middle, turn in (("left", RING_LEFT, CHAIN_LEFT, JR_TURN), ("right", RING_RIGHT, CHAIN_RIGHT, -JR_TURN)):
        end = mm(*ring_px) + [0, (CAST_RING_OD - CAST_RING_WIRE) / 2, 0]
        out += belcher(upper_ring(eye, turn)[0], middle, end, turn, grow=room)[-2:]
    return out


def link(top_v: float, waist_v: float, bottom_v: float) -> trimesh.Trimesh:
    """A bought figure-eight link: its upper loop turned a quarter so that each passes through the next."""
    top, waist, bottom = (mm(LINK_U, v)[1] for v in (top_v, waist_v, bottom_v))
    over_all = top - bottom + LINK_WIRE
    mesh, _ = figure_eight(over_all, (2 * TOP_LOBE_R + LINK_WIRE, 2 * LOW_LOBE_R + LINK_WIRE), LINK_WIRE, turn=90,
                           upper=(top - waist + LINK_WIRE / 2) / over_all, at=mm(LINK_U, waist_v), floor=LINK_WIRE)
    return mesh


def pin_eye_centre() -> np.ndarray:
    return mm(LINK_U, PIN_EYE_V) - [0, PIN_EYE_R, 0]


def small_pearl():
    """The oval drop, drilled from the top, and the shaft of its pin. Both from bench.pearls; the shaft is its peg,
    long enough to reach the pin's eye. The pin is bought: the shaft goes with the findings, not the casting."""
    across, along = 2 * length(PEARL_HALF_W), length(PEARL_V[1] - PEARL_V[0])
    centre = mm(*PEARL_C)
    to_eye = mm(LINK_U, PEARL_V[0])[1] - (pin_eye_centre()[1] - PIN_EYE_R)
    return drilled_pearl((2 * PEARL_HALF_Z, across, along), centre, axis=(0, -1, 0), peg=PIN_STEM,
                         depth=length(PIN_DEPTH_V - PEARL_V[0]), root=-to_eye)


def pearl_pin(shaft: trimesh.Trimesh) -> m3d.Manifold:
    eye = jump_ring(pin_eye_centre(), 2 * PIN_EYE_R - PIN_WIRE, PIN_WIRE, 90.0)
    return eye + seats.trimesh_to_manifold(shaft)


def hole_centre() -> np.ndarray:
    """Middle of the bail loop's opening, mm (the opening runs along Z)."""
    return mm(*LOOP_C)


def build() -> Parts:
    cell = enamel_ring(length(COLLAR_R) + 0.2)
    findings = chain_side("left", "left", RING_LEFT, CHAIN_LEFT, JR_TURN)
    findings += chain_side("right", "right", RING_RIGHT, CHAIN_RIGHT, -JR_TURN)
    findings += [(f"figure_eight_{i}", link(*v)) for i, v in enumerate(LINKS_V, 1)]
    drop = small_pearl()
    findings += [("pearl_pin", mesh_of(pearl_pin(drop.peg)))]
    return Parts(metal=[mesh_of(cartouche().simplify(SIMPLIFY))], cuts=[mesh_of(cell)],
                 fills=[("enamel_blue", mesh_of(enamel_ring(length(COLLAR_R)))), ("pearl", drop.pearl)],
                 findings=findings)
