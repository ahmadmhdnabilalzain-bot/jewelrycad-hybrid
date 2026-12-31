"""Curb and cable link bracelets: separate solid cast links, interlocked as cast, a bought lobster clasp.

The ordered length is the taut one, as a jeweller measures it: laid out and pulled straight, clasp included. The
links are cast apart, so the run is cast shorter by the play of its joints, measured on the finished links.

Curb: identical oval loops, each twisted about the run so the chain lies flat, top and bottom cut flat (the diamond
cut). Cable: oval rings alternating flat and upright. Links are cast MIN 0.3 mm apart.

The curb's proportions were searched for the thinnest, densest loop that keeps 0.3 mm to both neighbours; they are
near designer file 91 (8.9 across, links climbing over each other). check.verify measures the result."""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

import findings as F

from . import check, ends, seat, sizing
from .model import BraceletError, Design, Gem, Piece

GAP = 0.305  # cast clearance: the castability rule's 0.3 mm, plus what a faceted wire takes off it
CUT_DEPTH = 0.4  # flat cut: what stays above the highest centreline point, in wire radii
SEAT_SINK = 0.4  # a basket's lower gallery sinks this far into the link's side
# the print-detail bar (detail_metrics.PRINTER: edges <= 0.1 mm, turns <= 5 deg): sides round the wire, spacing along it
SIDES, STEP = 76, 0.095
SLICE = 0.002  # thickness of the cross-section a stretched link is bridged with


CURB_WIRE, CABLE_WIRE = 1.8, 1.4  # round wire at 18k


@dataclass(frozen=True)
class Link:
    """One link style, mm; the centreline is a superellipse twisted and flattened."""
    wire: float  # round wire diameter
    half_length: float  # centreline semi-axis along the run
    half_width: float  # centreline semi-axis across
    squareness: float  # superellipse exponent: 2 is an ellipse
    pitch: float  # centre to centre
    twist_deg: float  # turn about the run per pitch of travel
    flatten: float  # centreline height factor after the twist
    cut: bool  # top and bottom cut flat
    upright_every_other: bool


def curb_link(wire: float) -> Link:
    """9.0 x 9.0 at 1.8 wire, from a clearance search: >= 0.3 to the links one and two away, <= 0.4 of pull per
    joint. Every length grows with the wire, so the gaps only grow."""
    s = wire / CURB_WIRE
    return Link(wire, 3.6 * s, 3.6 * s, 2.0, 5.05 * s, 80.0, 0.65, True, False)


def cable_link(wire: float) -> Link:
    """The tightest oval that keeps GAP to the links one and two away. A short link keeps a joint's play (wire +
    2 GAP) under check.py's escape reach, so each joint is proven on its own."""
    half_length = 1.5 * (wire + GAP)
    return Link(wire, half_length, 1.35 * wire, 2.5, 2 * half_length - wire - GAP, 0.0, 1.0, False, True)


LINKS = {"curb": (curb_link, CURB_WIRE), "cable": (cable_link, CABLE_WIRE)}


def scaled(kind: str, karat: int, wire: float | None = None) -> Link:
    """The style with the karat's wire floor; `wire`: a finer 18k wire than the style's own."""
    style, own = LINKS[kind]
    return style(F.karat_value(wire or own, "round", karat))


def evenly(loop: np.ndarray, step: float = STEP) -> np.ndarray:
    """A closed polyline resampled at an even spacing of at most `step`."""
    closed = np.vstack([loop, loop[:1]])
    along = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))]
    at = np.linspace(0.0, along[-1], int(np.ceil(along[-1] / step)), endpoint=False)
    return np.column_stack([np.interp(at, along, axis) for axis in closed.T])


def centreline(link: Link, stretch: float = 0.0, side: int = 1, n: int = 4000) -> np.ndarray:
    """The closed wire axis, centred on the link, evenly spaced. `stretch` lengthens the half on the `side` end
    (+1 / -1) by a straight piece at the middle, where the twist is zero; the other half keeps its shape."""
    t = np.linspace(-np.pi / 2, np.pi / 2, n // 2 + 1)
    bulge = 2 / link.squareness
    near = np.c_[link.half_length * np.abs(np.cos(t)) ** bulge,  # the +x half, from -y to +y
                 link.half_width * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** bulge]
    shift = {1: (stretch, 0.0), -1: (0.0, -stretch)}[side]
    xy = np.vstack([near + [shift[0], 0.0], -near + [shift[1], 0.0]])  # the straight pieces join the halves
    xy = xy[np.r_[True, np.linalg.norm(np.diff(xy, axis=0), axis=1) > 1e-9]]
    nominal = xy[:, 0] - np.clip(xy[:, 0], min(shift), max(shift))
    angle = -np.radians(link.twist_deg) / link.pitch * nominal
    return evenly(np.c_[xy[:, 0], xy[:, 1] * np.cos(angle), xy[:, 1] * np.sin(angle) * link.flatten],
                  STEP * min(1.0, link.wire / CABLE_WIRE))  # a finer wire bends tighter: closer points


def _frames(path: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Two unit normals per point of a closed path, carried along it with no jump where it closes."""
    tangent = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    seed = np.array([0.0, 0.0, 1.0])
    normals = []
    for t in (*tangent, tangent[0]):
        seed = seed - t * (seed @ t)
        seed /= np.linalg.norm(seed)
        normals.append(seed)
    first, last = normals[0], normals.pop()
    drift = np.arctan2(np.cross(first, last) @ tangent[0], first @ last)
    u = np.array(normals)
    v = np.cross(tangent, u)
    a = -drift * np.arange(len(path))[:, None] / len(path)
    return u * np.cos(a) + v * np.sin(a), v * np.cos(a) - u * np.sin(a)


def tube(path: np.ndarray, diameter: float, sides: int = SIDES) -> m3d.Manifold:
    """A closed round wire along a closed path."""
    u, v = _frames(path)
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    ring = np.cos(a)[None, :, None] * u[:, None] + np.sin(a)[None, :, None] * v[:, None]
    verts = (path[:, None] + diameter / 2 * ring).reshape(-1, 3)
    n = len(path)
    i, j = np.meshgrid(np.arange(n), np.arange(sides), indexing="ij")
    p00 = i * sides + j
    p10 = (i + 1) % n * sides + j
    p01 = i * sides + (j + 1) % sides
    p11 = (i + 1) % n * sides + (j + 1) % sides
    tris = np.r_[np.stack([p00, p11, p10], -1).reshape(-1, 3), np.stack([p00, p01, p11], -1).reshape(-1, 3)]
    mesh = m3d.Mesh(vert_properties=np.asarray(verts, np.float32), tri_verts=np.asarray(tris, np.uint32))
    out = m3d.Manifold(mesh)
    if out.status() != m3d.Error.NoError:
        raise BraceletError(f"chain: the link wire is not a closed solid ({out.status()})")
    return out if out.volume() > 0 else m3d.Manifold(m3d.Mesh(vert_properties=mesh.vert_properties,
                                                             tri_verts=mesh.tri_verts[:, ::-1].copy()))


def link_solid(link: Link, stretch: float = 0.0, side: int = 1) -> m3d.Manifold:
    """One link centred on the origin, lying flat (curb) or as a flat ring (cable). `stretch` lengthens the half on
    the `side` end by straight pieces cut in at the middle: a swept tube folds into itself where they meet the twist."""
    out = tube(centreline(link), link.wire)
    if link.cut:
        half = float(np.abs(centreline(link)[:, 2]).max()) + CUT_DEPTH * link.wire / 2
        reach = 4 * (link.half_length + link.half_width)
        out = out ^ m3d.Manifold.cube([reach, reach, 2 * half], True)
    if not stretch:
        return out
    moved = [side * stretch, 0.0, 0.0]
    ends = [out.trim_by_plane((-side, 0.0, 0.0), 0.0), out.trim_by_plane((side, 0.0, 0.0), 0.0).translate(moved)]
    cut = out ^ m3d.Manifold.cube([SLICE, 4 * (link.half_width + link.wire), 4 * link.wire], True)
    bridges = [m3d.Manifold.batch_hull([face, face.translate(moved)]) for face in cut.decompose()]
    return m3d.Manifold.batch_boolean([*ends, *bridges], m3d.OpType.Add)


def layout(link: Link, run: float, play: float) -> tuple[int, float]:
    """(number of links, stretch of each end link) for a chain `run` long pulled taut, outer tip to outer tip,
    each joint giving `play`."""
    single = 2 * link.half_length + link.wire
    step = link.pitch + play
    n = int((run - single) // step) + 1
    if n < 3:
        raise BraceletError(f"chain: a {run:.1f} mm run holds {max(n, 0)} links, at least 3 are needed")
    return n, (run - single - (n - 1) * step) / 2


def links_along(link: Link, run: float, play: float) -> list:
    """The links as cast, from x = 0: all identical but the two end links, which take up the remainder."""
    n, stretch = layout(link, run, play)
    plain = link_solid(link)
    first = link.half_length + link.wire / 2 + stretch
    out = []
    for i in range(n):
        at_end = i in (0, n - 1)
        m = link_solid(link, stretch, -1 if i == 0 else 1) if at_end else plain
        if link.upright_every_other and i % 2:
            m = m.rotate([90, 0, 0])
        out.append(m.translate([first + i * link.pitch, 0, 0]))
    return out


def joint_play(a: m3d.Manifold, b: m3d.Manifold, reach: float) -> float:
    """How far b can be pulled along +X before it meets the linked a (to 0.002 mm)."""
    def meets(x: float) -> bool:
        return (a ^ b.translate([x, 0, 0])).volume() > check.OVERLAP_MM3

    if meets(0.0) or not meets(reach):
        raise BraceletError(f"chain: two neighbouring links overlap, or are not linked (no contact in {reach:.2f} mm)")
    low, high = 0.0, reach
    while high - low > 0.002:
        mid = (low + high) / 2
        low, high = (low, mid) if meets(mid) else (mid, high)
    return low


def plays(link: Link, links: list) -> list[float]:
    """The play of every joint, measured on these solids; identical joints are measured once."""
    seen: dict = {}
    out = []
    for a, b in zip(links, links[1:]):
        key = check.shape_key(a, b)
        if key not in seen:
            seen[key] = joint_play(a, b, link.wire)
        out.append(seen[key])
    return out


def _stone_hosts(link: Link, n: int, count: int) -> list:
    """(link index, side) per stone: in pairs on the two sides of flat interior links, spread along the run."""
    flat = [i for i in range(1, n - 1) if not (link.upright_every_other and i % 2)]
    pairs = (count + 1) // 2
    if pairs > len(flat):
        raise BraceletError(f"chain: {count} stones, only {2 * len(flat)} places on {len(flat)} flat links")
    picked = [flat[int((k + 0.5) * len(flat) / pairs)] for k in range(pairs)]
    return [(i, side) for i in picked for side in (1, -1)][:count]


def set_stones(link: Link, links: list, gems: tuple, karat: int) -> list:
    """Fuse one basket per stone onto a link's side (in `links`); returns the placed stones."""
    wanted: list[Gem] = [g for g in gems for _ in range(g.count)]
    if not wanted:
        return []
    baskets = {g: seat.basket(g.shape, g.length, g.width, karat, g.material, room=False) for g in set(wanted)}
    stones = []
    for gem, (i, side) in zip(wanted, _stone_hosts(link, len(links), len(wanted))):
        b = baskets[gem]
        bb = links[i].bounding_box()
        metal, stone = seat.placed(b, (bb[0] + bb[3]) / 2, side * link.half_width,
                                   link.wire / 2 - SEAT_SINK - b.bottom)
        links[i] = links[i] + metal
        gap = min(check.gap_under(links[i], links[j], check.MIN_GAP) for j in (i - 1, i + 1))
        if gap < check.MIN_GAP:
            raise BraceletError(f"chain: the {gem.length} x {gem.width} {gem.shape} basket on link {i} leaves "
                                f"{gap:.3f} mm to its neighbour (needs {check.MIN_GAP})")
        stones.append(stone)
    return stones


def cast_links(link: Link, run: float, gems: tuple, karat: int) -> tuple[list, list, list]:
    """(links with their stones, stones, joint plays) for a chain `run` long pulled taut. The count and the end links
    are laid out with the play of a plain joint; if the finished joints give something else, once more with theirs."""
    play = joint_play(*links_along(link, 5 * link.pitch, 0.0)[1:3], link.wire)
    for _ in range(2):
        links = links_along(link, run, play)
        stones = set_stones(link, links, gems, karat)
        joints = plays(link, links)
        if abs(cast_run(links) + sum(joints) - run) <= check.SIZE_TOL / 2:
            break
        play = sum(joints) / len(joints)
    return links, stones, joints


def cast_run(links: list) -> float:
    """Outer tip to outer tip as cast."""
    return links[-1].bounding_box()[3] - links[0].bounding_box()[0]


def _notes(design: Design, link: Link, links: list, joints: list, size_how: str) -> list:
    notes = [f"size: {size_how}, pulled taut", f"{len(links)} links, pitch {link.pitch:.2f}, wire {link.wire:.2f} mm",
             f"cast {sum(joints):.1f} mm shorter than it pulls out ({max(joints):.2f} mm play per joint): the run of "
             f"links measures {cast_run(links):.1f} mm as cast"]
    if design.surface != "plain":
        notes.append(f"surface {design.surface!r} is not made on chain links (stones sit in baskets)")
    return notes + [f"not built: {x}" for x in design.unbuilt]


def build(design: Design) -> Piece:
    if design.kind not in LINKS:
        raise BraceletError(f"chain: kind {design.kind!r} is not one of {sorted(LINKS)}")
    link = scaled(design.kind, design.karat, design.wire_mm)
    target, size_how = sizing.flexible_length(design)
    closing = ends.closing_length(design.karat)
    links, stones, joints = cast_links(link, target - closing, design.gems, design.karat)
    taut = cast_run(links) + sum(joints)
    notes = _notes(design, link, links, joints, size_how)
    fittings = []
    for i, direction in ((0, -1), (len(links) - 1, 1)):
        x = links[i].bounding_box()[0 if direction < 0 else 3]
        fitting = ends.end(x, 0.0, direction, design.karat)
        links[i] = links[i] + fitting.eye
        fittings.append(fitting)
    names = [f"link_{i:03d}" for i in range(len(links))]
    pairs = [(names[1], names[0]), *zip(names, names[1:]),
             (names[0], fittings[0].ring_name), (names[-1], fittings[1].ring_name)]
    return Piece(design.kind, list(zip(names, links)), size_mm=float(taut + closing), target_mm=target,
                 stones=stones, hardware=[(f.ring_name, f.ring) for f in fittings], links=pairs,
                 bought=ends.bought(design.karat, design.findings), notes=notes)
