"""Where a stud's post stands (SURFACE-05): on metal, never in the air behind a ring, a shell or a basket.

    seat = post_seat(body, karat=18, keep_clear=cutters)
    seat.metal, seat.boss, seat.anchor, seat.post, seat.bought, seat.report

The back face is -Z (findings.py: face XY, front +Z). The boss goes where a disc of its own diameter bears on metal
over at least MIN_BEARING of its area, at or above the centre of mass (a post under it lets the stud nod forward), no
further to its side than the boss's own radius (a post beside it lets the stud turn on the ear) and as near to it as
possible. Where no such place exists (an open ring, a hollow back, a basket) a flat bar as wide as the boss and BAR_T
thick is laid across the back first. The join is proven (`_join`: shared volume, no new body, a hollow body stays
hollow) and the bearing is measured again on the finished metal. Used by cad.earring_build and engine/earring.py.
Units mm."""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

import findings as F
from cad import pendant_hang as PH

MIN_BEARING = 0.8       # SURFACE-05 self-check: the boss bears on at least this share of its base
BAR_T = 1.2             # SURFACE-05: thickness of the bridge bar
STEP_MM = 0.25          # grid of the search over the back face
SINK_MM = 0.3           # the boss stands this deep in the face (findings.post_seat: z 0.3)
HOLE_TOP_MM = 0.1       # findings.post_seat: the blind hole ends this far in front of the face
CLEAR_MM3 = 1e-3        # mesh noise: a boss sharing less than this with a seat cutter is clear of it
CROSS_D = 1.0           # the cross bar under a culet that hangs below the basket
CULET_GAP = 0.2         # the air between that culet and the metal under it
BAR_BACK = (0.0, 0.4, 0.8, 1.0)  # own choice: how far a bar is set back; over BAR_T it would not touch
BAR_TRIES = (0.15, 0.0, 0.3, 0.45)  # own choice: bar height above the centre of mass, share of the body's height


class PostError(ValueError):
    """No place for the post: the message names the step and the number."""


@dataclass
class PostSeat:
    """The stud with its post boss. `boss` and `bar` are cast (already in `metal`); `post` is bought."""
    metal: m3d.Manifold
    boss: m3d.Manifold
    bar: m3d.Manifold
    anchor: np.ndarray          # the boss axis on the face it stands on
    post: m3d.Manifold
    bought: list
    report: list
    bearing: float              # share of the boss base that lies on metal


def _disc(x: float, y: float, z0: float, z1: float, r: float) -> m3d.Manifold:
    return m3d.Manifold.cylinder(float(z1 - z0), float(r), float(r), 48).translate([float(x), float(y), float(z0)])


def _share(metal: m3d.Manifold, x: float, y: float, z: float, r: float) -> float:
    """Share of the disc that has metal right in front of a boss standing on the face at z (its front is at z + SINK_MM,
    so the boss itself is not counted in the finished stud)."""
    slab = _disc(x, y, z + SINK_MM + 0.01, z + SINK_MM + 0.03, r)
    return float((metal ^ slab).volume() / slab.volume())


def bearing_at(body: m3d.Manifold, x: float, y: float, r: float) -> tuple[float, float] | None:
    """(z of the face, share of the disc on metal) for a boss of radius r at (x, y); None with no metal there.
    The face is the backmost metal under the disc."""
    bb = body.bounding_box()
    under = body ^ _disc(x, y, bb[2] - 1.0, bb[5] + 1.0, r)
    if under.is_empty():
        return None
    z = under.bounding_box()[2]
    return float(z), _share(body, x, y, z, r)


def _candidates(body: m3d.Manifold, com: np.ndarray, r: float) -> list[tuple[float, float]]:
    """Grid points at or above `com` (the centre of mass, or the asked spot) and at most r to its side, nearest first."""
    side = np.floor(r / STEP_MM)
    xs = com[0] + STEP_MM * np.arange(-side, side + 1)
    ys = com[1] + STEP_MM * np.arange(np.ceil(max(body.bounding_box()[4] - com[1], 0.0) / STEP_MM) + 1)
    points = [(float(x), float(y)) for x in xs for y in ys]
    return sorted(points, key=lambda p: np.hypot(p[0] - com[0], p[1] - com[1]))


def _column(body: m3d.Manifold, com: np.ndarray, r: float) -> m3d.Manifold:
    """The part of the body the discs of `_candidates` can touch: the search is many booleans, a sketch many triangles."""
    x0, y0, z0, x1, y1, z1 = body.bounding_box()
    low = float(com[1] - r - STEP_MM)
    return body ^ m3d.Manifold.cube([4 * r + 2 * STEP_MM, max(y1 - low, STEP_MM) + 1.0, z1 - z0 + 2.0]).translate(
        [float(com[0] - 2 * r - STEP_MM), low, z0 - 1.0])


def _find(body: m3d.Manifold, com: np.ndarray, r: float, clear: m3d.Manifold, boss: m3d.Manifold
          ) -> tuple[float, float, float] | None:
    """(x, y, face z) of the first candidate that bears and whose boss stays out of every seat."""
    near = _column(body, com, r)
    for x, y in _candidates(body, com, r):
        found = bearing_at(near, x, y, r)
        if found and found[1] >= MIN_BEARING and (boss.translate([x, y, found[0]]) ^ clear).volume() <= CLEAR_MM3:
            return x, y, found[0]
    return None


def _bar(body: m3d.Manifold, com: np.ndarray, width: float, rise: float) -> m3d.Manifold | None:
    """A flat bar along X behind the body at height com_y + rise, its ends in the metal left and right of the centre, and
    never shorter than it is wide (a pad behind a strip narrower than the boss). None where one side has no metal or an
    end would hang free."""
    x0, _, z0, x1, _, z1 = body.bounding_box()
    y = float(com[1] + rise)
    strip = m3d.Manifold.cube([x1 - x0 + 2.0, width, z1 - z0 + 2.0]).translate([x0 - 1.0, y - width / 2, z0 - 1.0])
    metal = body ^ strip
    if metal.is_empty():
        return None
    verts = np.asarray(metal.to_mesh().vert_properties)[:, :3]
    left, right = verts[verts[:, 0] < com[0]], verts[verts[:, 0] > com[0]]
    if not len(left) or not len(right):
        return None
    ends = []
    for side, pts in ((1, left), (-1, right)):
        inner = pts[:, 0].max() if side > 0 else pts[:, 0].min()
        near = pts[np.abs(pts[:, 0] - inner) <= BAR_T]
        ends.append((inner - side * BAR_T, float(near[:, 2].min())))
    z = max(e[1] for e in ends)  # the shallower end decides, so both ends run into metal
    lo, hi = sorted((ends[0][0], ends[1][0]))
    lo, hi = min(max(lo, x0), com[0] - width / 2), max(min(hi, x1), com[0] + width / 2)
    bar = m3d.Manifold.cube([hi - lo, width, BAR_T]).translate([lo, y - width / 2, z])
    held = (body ^ bar).split_by_plane([1.0, 0.0, 0.0], float(com[0]))
    return bar if min(part.volume() for part in held) >= PH.MIN_OVERLAP_MM3 else None


def _bars(body: m3d.Manifold, com: np.ndarray, width: float, height: float, clear: m3d.Manifold):
    """Bridge bars to try, in order: level with the back first, then set further back (behind a stone's culet)."""
    for back in BAR_BACK:
        for share in BAR_TRIES:
            bar = _bar(body, com, width, share * height)
            if bar is None:
                continue
            bar = bar.translate([0.0, 0.0, -back])
            if (bar ^ clear).volume() <= CLEAR_MM3:
                yield bar


def _cross(body: m3d.Manifold, clear: m3d.Manifold, width: float) -> tuple[m3d.Manifold, np.ndarray]:
    """For a stone whose culet hangs below an open basket, as a bench does it: a wire across under the culet, tied up
    into the basket on both sides, with a pad in its middle for the post. -> (bar and pad, (x, y) of the stone's axis)."""
    c = clear.bounding_box()
    x, y, culet = (c[0] + c[3]) / 2, (c[1] + c[4]) / 2, c[2]
    z = culet - CULET_GAP - CROSS_D / 2
    v = np.asarray(body.to_mesh().vert_properties)[:, :3]
    low = v[v[:, 2] < body.bounding_box()[2] + CROSS_D]              # the basket's lowest wire
    reach = float(np.hypot(low[:, 0] - x, low[:, 1] - y).max()) - CROSS_D / 2
    ball = lambda dx, up: m3d.Manifold.sphere(CROSS_D / 2, 24).translate((x + dx, y, up))     # noqa: E731
    made = m3d.Manifold.batch_hull([ball(-reach, z), ball(reach, z)])
    for dx in (-reach, reach):
        made += m3d.Manifold.batch_hull([ball(dx, z), ball(dx, body.bounding_box()[2] + CROSS_D / 2)])
    made += m3d.Manifold.cylinder(CROSS_D, width / 2, width / 2, 96).translate([float(x), float(y), float(z - CROSS_D / 2)])
    return made, np.array([x, y])


def _real(solid: m3d.Manifold) -> tuple[list[m3d.Manifold], list[m3d.Manifold]]:
    """(bodies, closed voids) without the kernel's crumbs; decompose lists a void as a piece of negative volume."""
    pieces = [p for p in solid.decompose() if abs(p.volume()) >= PH.CRUMB_MM3]
    return [p for p in pieces if p.volume() > 0], [p for p in pieces if p.volume() < 0]


def _join(body: m3d.Manifold, part: m3d.Manifold, name: str) -> m3d.Manifold:
    """body + part, proven to be joined and to close in no new air. The body's own voids stay (pendant_hang.fuse fills
    them: a hollow stud came back solid)."""
    shared = (body ^ part).volume()
    metal = body + part
    (before, voids_before), (after, voids) = _real(body), _real(metal)
    if len(after) > len(before) or shared < PH.MIN_OVERLAP_MM3:
        raise PostError(f"{name}: loose: {len(after)} bodies (was {len(before)}), {shared:.3f} mm³ shared "
                        f"(needs {PH.MIN_OVERLAP_MM3})")
    if len(voids) > len(voids_before):
        raise PostError(f"{name}: closes in {len(voids) - len(voids_before)} air pockets")
    return metal


def post_seat(body: m3d.Manifold, karat: int = 18, keep_clear: m3d.Manifold | None = None,
              length: float = F.RULES["post_len"], boss: m3d.Manifold | None = None, at=None) -> PostSeat:
    """The stud `body` with a cast boss on its back and the bought post in it. keep_clear: seat cutters the boss
    must not sit in. boss: another cast seat than the plain post boss (omega), its front SINK_MM in front of the face
    at z = 0. at: (x, y) the post should stand at or above (a climber's lower end). PostError when neither the face nor a bridge bar can carry it."""
    if body.is_empty():
        raise PostError("post seat: the body is empty")
    clear = keep_clear if keep_clear is not None else m3d.Manifold()
    finding = F.post_seat(karat)
    boss = finding.manifold() if boss is None else boss
    r = finding.dims["boss_d"] / 2
    com = PH.centre_of_mass(body)
    if at is not None:
        com = np.array([at[0], at[1], com[2]], float)
    metal, bar, report = body, m3d.Manifold(), []
    spot = None
    if not clear.is_empty() and clear.bounding_box()[2] < body.bounding_box()[2]:       # a culet below the basket
        bar, axis = _cross(body, clear, 2 * r)
        metal = _join(body, bar, "cross bar under the culet")
        found = bearing_at(metal, *axis, r)
        if not found or found[1] < MIN_BEARING or (boss.translate([*axis, found[0]]) ^ clear).volume() > CLEAR_MM3:
            raise PostError("post seat: no post fits on a cross bar under this culet, on the stone's axis")
        spot = (*axis, found[0])
        report.append(f"cross bar {CROSS_D} mm under the culet, {CULET_GAP} mm clear, the post in its middle")
    if spot is None:
        spot = _find(body, com, r, clear, boss)
    if spot is None:
        height = body.bounding_box()[4] - body.bounding_box()[1]
        for made in _bars(body, com, 2 * r, height, clear):
            try:
                bridged = _join(body, made, "post bridge bar")
            except PostError:
                continue  # set this far back it no longer holds: try the next place
            spot = _find(bridged, com, r, clear, boss)
            if spot is not None:
                metal, bar = bridged, made
                report.append(f"post bridge bar {2 * r:.1f} x {BAR_T} mm: no face of the body carries a "
                              f"{2 * r:.1f} mm boss")
                break
    if spot is None:
        raise PostError(f"post seat: no place bears {MIN_BEARING:.0%} of a {2 * r:.1f} mm boss, with or without a "
                        f"{BAR_T} mm bridge bar")
    x, y, z = spot
    boss = boss.translate([x, y, z])
    metal = _join(metal, boss, "post boss") - (boss.hull() - boss)  # the face must not fill the end of the post's hole
    bearing = _share(metal, x, y, z, r)
    post = F.ear_post(karat, length)
    placed = post.manifold().translate([x, y, z + HOLE_TOP_MM])
    report.append(f"post boss at x {x:.2f}, y {y:.2f} (centre of mass y {com[1]:.2f}), bearing {bearing:.0%}")
    return PostSeat(metal, boss, bar, np.array([x, y, z]), placed, F.bought_list([post]), report, bearing)
