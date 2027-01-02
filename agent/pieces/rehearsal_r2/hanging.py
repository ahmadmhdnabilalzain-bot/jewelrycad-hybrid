"""Everything above the bird: the cast cartouche, two belcher chains, two loop-in-loop links, pin and small pearl.

All (u, v) are shown px of the photo (frame.py). Depths (z) cannot be read from one front photo: they are decisions.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh
from shapely.geometry import Polygon

import cap
import seats
from bench.links import tapered_wire
from bench.pearls import peg_floor, drilled_pearl
from frame import RING_Z, Parts, length, mm

SEG = 96
SIMPLIFY = 0.001            # mm: coarser turns the cartouche's facets over the 5 degree detail bar
ENAMEL_DEPTH = 0.3          # mm, champleve cell

# --- the cartouche itself is cap.py --------------------------------------------------------------------
LOOP_C = cap.LOOP_C
AXIS_U = 808                                              # upright of collar and bell
COLLAR_R = 47                                             # its radius
BAND_V = (284, 297)                                       # the blue enamel band
EYES = cap.EYES

# --- hanging parts ---------------------------------------------------------------------------------------
# the bird's cast side rings, as the body module casts them (interface)
RING_LEFT, RING_RIGHT = (632, 1223), (1027, 1263)
CAST_RING_OD, CAST_RING_WIRE = 3.3, 0.7
LINK_ROOM = 0.1                 # mm the shoulder keeps from a chain's last links
UPPER_JR = (2.0, 0.6)                                     # inner d, wire: photo ring about 3 mm over all
RING_RISE = 0.25                                          # mm the ring's wire rides over the lowest point of its eye, clear of the ear's faces
JR_TURN = 70.0                                            # deg out of the front plane: seen 1.1 mm wide
BAND = (0.26, 0.64)                                      # chain links are rolled from flat band: thick, wide, mm
HOOK = (0.78, 0.74)                                       # tip of the first and last link past the ring wire it hangs on, mm
LAST_DROP = 0.03                                          # mm
BAND_LINK = (1.80, 2.05)                                  # a link over all, across and along the run: nearly round
CHAIN_LEFT = [(728, 500), (720, 550), (715, 625), (702, 680), (690, 750), (682, 825), (677, 900), (670, 975),
              (660, 1050), (652, 1125)]
CHAIN_RIGHT = [(895, 507), (907, 575), (917, 650), (927, 725), (937, 800), (950, 875), (970, 950), (982, 1025),
               (995, 1100), (1005, 1175)]
LINK_U = 812
# the middle links, loop in loop: one wire ring folded in half, so two strands lie side by side above and two pear-shaped
# loops hang below, one behind the other. Each row: top bend, widest place, bottom bend (middle of the wire, shown v), half
# width of the loop and half the room between front and back strands at the top, mm
LINK_WIRE, STRANDS, LOOPS = 0.42, 0.24, 0.235             # half the two strands' spacing, and half the two loops' spacing, mm
LINKS = [(413.2, 508, 529.5, 0.80, 0.92), (512.5, 598, 625.5, 0.87, 0.76)]
PIN_EYE_V, PIN_EYE_R, PIN_WIRE = 609, 0.80, 0.5           # top wire of the pin's eye
PEARL_C, PEARL_HALF_W, PEARL_V = (815, 743), 63, (672, 815)
PEARL_HALF_Z = 2.2
PIN_DEPTH_V = 752
PIN_STEM = peg_floor(18)        # mm: the bought pin's shaft in the pearl, the post floor bench.pearls holds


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


def plate(shape: Polygon, half_z: float, round_r: float = 0.25, rise: float | None = None) -> m3d.Manifold:
    """A flat cast plate, z = +-half_z, its front and back edges rounded over round_r in the plane and `rise` in depth
    (None: round_r); the outline's holes stay open."""
    rise = round_r if rise is None else rise
    rings = [np.array(r.coords)[:-1].tolist() for r in (shape.exterior, *shape.interiors)]
    inner = m3d.CrossSection(rings, m3d.FillRule.EvenOdd).offset(-round_r, m3d.JoinType.Round, circular_segments=SEG)
    core = inner.simplify(1e-3).extrude(2 * (half_z - rise)).translate([0, 0, rise - half_z])
    return core.minkowski_sum(m3d.Manifold.sphere(1.0, 72).scale([round_r, round_r, rise]))


def turned(profile_rv) -> m3d.Manifold:
    """A body turned about the cartouche's upright; profile rows (radius mm, v px)."""
    pts = [(r, mm(AXIS_U, v)[1]) for r, v in profile_rv]
    pts = [(0.0, pts[0][1]), *pts, (0.0, pts[-1][1])]
    cs = m3d.CrossSection([pts], m3d.FillRule.NonZero)
    return cs.revolve(SEG * 2).rotate([-90, 0, 0]).translate([mm(AXIS_U, 0)[0], 0, 0])


# --- the cartouche ---------------------------------------------------------------------------------------
def enamel_ring(outer: float) -> m3d.Manifold:
    """The band: from the cell's floor out to `outer` mm."""
    floor = length(COLLAR_R) - ENAMEL_DEPTH
    return turned([(outer, BAND_V[0]), (outer, BAND_V[1])]) - turned([(floor, BAND_V[0] - 8), (floor, BAND_V[1] + 8)])


def cartouche() -> m3d.Manifold:
    return cap.cap(turned)


# --- bought parts ----------------------------------------------------------------------------------------
def jump_ring(centre, inner: float, gauge: float, turn_deg: float) -> m3d.Manifold:
    """turn_deg about the upright: 0 faces front, 90 is seen edge-on."""
    a, t = np.linspace(0, 2 * np.pi, 24, endpoint=False), np.radians(turn_deg)
    r = (inner + gauge) / 2
    points = np.asarray(centre) + r * np.c_[np.cos(a) * np.cos(t), np.sin(a), -np.cos(a) * np.sin(t)]
    return seats.trimesh_to_manifold(tapered_wire(points, gauge, floor=gauge, closed=True))


def upper_ring(eye: str, turn: float) -> tuple[np.ndarray, m3d.Manifold]:
    """The ring hanging in a side eye, and the point of its lowest wire."""
    c, hole = EYES[eye]
    inner, wire = UPPER_JR
    radius = (inner + wire) / 2
    top = mm(*c) + [0, -length(hole) + wire / 2 + RING_RISE, 0]     # rests in the eye, clear of its two faces
    centre = top - [0, radius, 0]
    return centre - [0, radius, 0], jump_ring(centre, inner, wire, turn)


def band_link(grow: float = 0.0) -> m3d.Manifold:
    """One bought chain link, its hole along Z and its run along Y: a flat band, rounded outside. grow: mm all round."""
    r = BAND_LINK[0] / 2 - BAND[0] - grow
    thick, wide = (q + 2 * grow for q in BAND)
    t = np.linspace(-np.pi / 2, np.pi / 2, 49 if grow else 25)            # the room is milled into cast gold: no facet of 5 degrees
    dome = np.c_[r + 0.6 * thick + 0.4 * thick * np.cos(t), wide / 2 * np.sin(t)]
    ring = m3d.Manifold.revolve(m3d.CrossSection([np.vstack([[r, -wide / 2], dome, [r, wide / 2]])]), 2 * SEG if grow else SEG)
    return ring.scale([1, BAND_LINK[1] / BAND_LINK[0], 1])


def belcher(start: np.ndarray, middle, end: np.ndarray, turn: float, grow: float = 0.0) -> list[m3d.Manifold]:
    """Its first link is drawn round the upper ring's wire, its last round the lower ring's; each stands square to the
    next. The upper
    ring stands `turn` degrees off the front, the cast ring faces it: the chain's quarter turns make up the difference. The pitch is the taut one or just under it, so that the links never touch."""
    depth = lambda y: np.interp(y, [end[1], start[1]], [end[2], start[2]])            # a hanging chain runs straight from ring to ring
    between = [[*p[:2], depth(p[1])] for p in (mm(u, v) for u, v in middle) if start[1] - 2.5 > p[1] > end[1] + 2.5]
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
    return [*out[:-1], out[-1].translate((-LAST_DROP * run).tolist())]            # the last hangs free of the ring, and the one above it too


def chain_links(eye: str, ring_px, middle, turn: float) -> list[m3d.Manifold]:
    """The upper ring and every link below it."""
    start, top = upper_ring(eye, turn)
    end = mm(*ring_px, RING_Z) + [0, (CAST_RING_OD - CAST_RING_WIRE) / 2, 0]                 # the cast ring's highest wire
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
        end = mm(*ring_px, RING_Z) + [0, (CAST_RING_OD - CAST_RING_WIRE) / 2, 0]
        out += belcher(upper_ring(eye, turn)[0], middle, end, turn, grow=room)[-2:]
    return out


def link(top_v: float, wide_v: float, low_v: float, half: float, room: float) -> trimesh.Trimesh:
    """One folded ring. Followed from the left strand's top: down in front, round the front loop, up the right strand, over the
    top to the back, and the same way round behind."""
    x0 = mm(LINK_U, 0)[0]
    top, wide, low = (mm(LINK_U, v)[1] for v in (top_v, wide_v, low_v))
    over = np.radians([0, 22, 45, 67, 90])
    bend = np.c_[np.full(5, -STRANDS), top - room * (1 - np.cos(over)), room * np.sin(over)]       # from the crown to the front
    tall = wide - low                                       # the loop's lower half is an ellipse
    turn = np.radians(np.linspace(-90, 0, 9))
    loop = np.c_[half * np.sin(turn), wide - tall * np.cos(turn), np.full(9, LOOPS)]
    gap = bend[-1, 1] - wide
    k = np.array([0.30, 0.62])[:, None]
    ease = k * k * (3 - 2 * k)
    flank = np.c_[-STRANDS - (half - STRANDS) * np.array([0.10, 0.62]), bend[-1, 1] - gap * k[:, 0], (room + (LOOPS - room) * ease)[:, 0]]
    side = np.vstack([bend, flank, loop])                   # the left half of the front, crown to lowest point
    front = np.vstack([side, side[-2::-1] * [-1, 1, 1]])
    behind = front[::-1][1:-1] * [1, 1, -1]
    points = np.vstack([front, behind]) + [x0, 0, 0]
    return tapered_wire(points, LINK_WIRE, floor=LINK_WIRE, closed=True)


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
    findings += [(f"figure_eight_{i}", link(*v)) for i, v in enumerate(LINKS, 1)]
    drop = small_pearl()
    findings += [("pearl_pin", mesh_of(pearl_pin(drop.peg)))]
    return Parts(metal=[mesh_of(cartouche().simplify(SIMPLIFY))], cuts=[mesh_of(cell)],
                 fills=[("enamel_blue", mesh_of(enamel_ring(length(COLLAR_R)))), ("pearl", drop.pearl)],
                 findings=findings)
