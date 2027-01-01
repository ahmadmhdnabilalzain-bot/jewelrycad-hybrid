"""Claws and beads as CAST for stones set after casting, from the head as drawn CLOSED over the stones.

    cast, report = open_claws(closed_metal, stones)       # hand `cast` to the sign-off, keep `closed_metal` for pictures

A head drawn like the photo has its claws pushed over the crown, so no setter can put the stone in. For every stone with
metal over it: the metal above the girdle that reaches over the stone is taken off, and its own section at the girdle
goes straight up again, as long as the bent claw was plus the filing allowance. Nothing stands in the stone's drop path
(its outline, from the girdle up), and no seat or notch is added: the setter cuts them (SPB-015/017, stones.md).
The same rule raises a pave or bead seat's beads without pushing them over. A stone with nothing over it is left alone.

Debugging: `report` has one row per opened claw (stone, tip length, how far it reached in); ClawError names the stone.
"""
from __future__ import annotations

from dataclasses import replace

import manifold3d as m3d
import numpy as np
import trimesh

import export
import seats
from cad import quality

from . import held

from .stone_plan import OVER_SHARE

FILING_MM = 0.2             # PR-028: cleanup takes up to this; added to prong tips and bead pins only
REACH_MM, REACH_D = 0.6, 0.25   # a claw over a stone stands at most this far outside its girdle: mm, share of the width
FIT_MM = 0.02               # the drop path is this much wider than the girdle, per side
SECTION_MM = 0.0002         # the girdle section is smoothed by this: finer facets than the surface check counts
INSET_MM = 0.005            # the riser stands this far inside the claw's own walls: no two faces on one plane
DOME_MM, DOME_SHARE, DOME_STEPS = 0.4, 0.4, 48     # the claw's end: radius, its share of the section, smoothness
EVEN_MM = 0.06              # longest side of the outline that is lofted into the end
SAME_MM = 0.005             # outline points nearer than this are one: their slivers turn sharply in the written file
SOFT_MM = 0.3               # radius that turns the section's facets into small arcs
PRONG_MM, BEAD_MM = 0.45, 0.25    # casting floors (CHECKLIST, Metal): a thinner riser does not fill
SEEN_MM3 = 1e-4             # as stone_plan._closed_over
# (segments a turn, dome steps, longest side mm, how far inside the drawn claw's walls the riser stands) of a claw's end.
# A bracelet has a claw end on every link: at LINKED the file stays under the face cap and reads as the drawn piece does;
# simplifying the fine ends instead left slivers that read 20-30 um. Its inset is small because the drawn claw's round tip
# crosses the riser's wall: at 0.005 that crease turned 7.6 deg on every claw of a basket
FINE_END, LINKED_END = (360, DOME_STEPS, EVEN_MM, INSET_MM), (144, 32, 0.07, 0.001)
BEHIND_MM = 0.7             # a lip turned in over the back of a stone put in from behind stands at most this far behind it (ours)
ELSEWHERE_MM3 = 0.05        # boolean noise and dropped crumbs, not a change anyone sees
# A claw cast upright over the stone's edge has its foot in the seat; the setter cuts it away with the bearing (_feet).
BUR_MM = 0.1                # the bur takes this much more than the stone's own body. Our judgement, no source
PAVILION_SHARE = 0.5        # a foot goes no deeper than this share of the pavilion, however deep the seat. Our judgement
SEVERED_MM = 0.1            # a finished claw thinner than this under its tip is cut through. Our judgement
ROOT_SHARE = 0.9        # of a worn claw's root, and of its metal, that must stand in the casting. Our judgement
FOOT_STEP = 0.05            # mm between the heights at which a claw is read


class ClawError(ValueError):
    pass


def _placement(stone) -> np.ndarray:
    """3 x 4 from the stone's own frame (length x, width y, table +z, girdle at 0) to the piece."""
    x, y, axis = export._frame(stone)
    return np.column_stack([x, y, axis, np.asarray(stone.position, float)])


def _inverse(place: np.ndarray) -> np.ndarray:
    rot = place[:, :3].T
    return np.column_stack([rot, -rot @ place[:, 3]])


def _outline(stone, n: int = 96) -> np.ndarray:
    length, width = stone.dims
    return np.asarray(export._outline(stone.shape, length, width, n), float)


def _prism(section: m3d.CrossSection, z0: float, z1: float) -> m3d.Manifold:
    return m3d.Manifold.extrude(section, z1 - z0).translate([0, 0, z0])


def _reach_in(part: m3d.Manifold, outline: np.ndarray) -> float:
    """How far inside the girdle's outline the part goes, measured along rays from the stone's axis."""
    angle = np.arctan2(outline[:, 1], outline[:, 0])
    order = np.argsort(angle)
    v = np.asarray(part.to_mesh().vert_properties)[:, :3]
    edge = np.interp(np.arctan2(v[:, 1], v[:, 0]), angle[order], np.hypot(*outline[order].T), period=2 * np.pi)
    return float(max(0.0, (edge - np.hypot(v[:, 0], v[:, 1])).max()))


def _even(points: np.ndarray, side: float) -> np.ndarray:
    """The same closed outline with no side longer than `side` and no two corners nearer than SAME_MM. A straight side
    drawn as one 1.3 mm edge beside the fine arcs of the corners makes the dome long slivers: they look ragged, and
    bench.nicks reads them as dents. So do corners a few thousandths apart, which rounding a hollow side leaves."""
    apart = [points[0]]
    for p in points[1:]:
        if np.linalg.norm(p - apart[-1]) >= SAME_MM:
            apart.append(p)
    if np.linalg.norm(apart[-1] - apart[0]) < SAME_MM:
        apart.pop()
    points = np.asarray(apart)
    out = []
    for a, b in zip(points, np.roll(points, -1, 0)):
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / side)))
        out.extend(a + (b - a) * (np.arange(n)[:, None] / n))
    return np.asarray(out)


def _claw_end(section: m3d.CrossSection, length: float, mesh: tuple = FINE_END) -> m3d.Manifold:
    """The riser with a domed end, as a claw is cast: a flat cut end has a hard edge and reads as unfinished. One loft
    of rings with the same corners, so that the faces are even strips and the dome reads as one smooth surface."""
    segments, steps, side, _ = mesh
    soft = min(SOFT_MM, DOME_SHARE * float(np.sqrt(section.area())) / 2)      # the section's facets become small arcs
    rounded = section.offset(-soft, m3d.JoinType.Miter, 2.0).offset(soft, m3d.JoinType.Round, 2.0, segments)
    section = rounded if rounded.area() > 0 else section
    points = np.asarray(max(section.to_polygons(), key=len), float)
    middle = points.mean(0)
    reach = float(np.linalg.norm(points - middle, axis=1).min())
    dome = min(DOME_MM, DOME_SHARE * float(np.sqrt(section.area())), DOME_SHARE * 2 * reach, length / 2)
    angles = np.linspace(0.0, np.pi / 2, steps)
    rings = [(1.0, -0.02)] + [(1.0 - dome * (1.0 - np.cos(a)) / reach, length - dome + dome * np.sin(a)) for a in angles]
    points = _even(points, side)    # after middle and reach, which the points' spacing would move: the shape is unchanged
    n = len(points)
    verts = np.vstack([np.column_stack([middle + (points - middle) * k, np.full(n, z)]) for k, z in rings])
    i, j = np.arange(n), (np.arange(n) + 1) % n
    faces = []
    for r in range(len(rings) - 1):
        low, high = r * n, (r + 1) * n
        faces += [np.column_stack([low + i, low + j, high + j]), np.column_stack([low + i, high + j, high + i])]
    caps = np.asarray(m3d.triangulate([points]))
    faces += [caps[:, ::-1], caps + (len(rings) - 1) * n]
    end = m3d.Manifold(m3d.Mesh(np.asarray(verts, np.float32), np.asarray(np.vstack(faces), np.uint32)))
    if end.status() != m3d.Error.NoError or end.volume() <= 0:
        raise ClawError(f'the claw end does not close ({end.status()}, {end.volume():.3f} mm3)')
    return end


def _floor(stone) -> float:
    """The thinnest riser that fills: a prong's floor (CHECKLIST, Metal), a bead's or lip's is the wire's."""
    return PRONG_MM if stone.setting == 'prong' else BEAD_MM


def _claws_of(local: m3d.Manifold, stone, path: m3d.CrossSection,
              mesh: tuple = FINE_END) -> list[tuple[m3d.Manifold, float]]:
    """(riser that carries the claw up again, reach in) for each claw over this stone, in the stone's frame."""
    outline = _outline(stone)
    d = float(min(stone.dims))
    near = m3d.CrossSection([outline.tolist()]).offset(max(REACH_MM, REACH_D * d), m3d.JoinType.Round, 2.0, 96)
    over = _prism(m3d.CrossSection([(OVER_SHARE * outline).tolist()]), 0.05 * d, 0.55 * d)
    out = []
    for part in (local ^ _prism(near, 0.0, d)).decompose():
        if (part ^ over).volume() <= SEEN_MM3:
            continue                                        # stands beside the stone: not over it
        section = (part.slice(0.01) - path).offset(-mesh[3], m3d.JoinType.Miter, 2.0).simplify(SECTION_MM)
        if section.offset(-_floor(stone) / 2, m3d.JoinType.Miter, 2.0).area() <= 0:
            raise ClawError(f'{stone.shape} {d:g} mm at {np.round(stone.position, 2).tolist()}: less than {_floor(stone)} mm '
                            'of the drawn claw stands beside the girdle, so no claw can be cast for a setter; make room '
                            'for it, share it with the next stone, or order the stones cast in place')
        reach = _reach_in(part, outline)
        length = part.bounding_box()[5] + reach + FILING_MM
        out.append((_claw_end(section, length, mesh), reach))
    return out


def check_as_set(as_set: trimesh.Trimesh, metal: trimesh.Trimesh, stones) -> None:
    """The drawn look may differ from the cast metal only where claws stand: over and just round each stone, above its
    girdle, and where the setter's bur cuts a cast claw's foot out of the seat (_feet). Behind the back of a stone that goes
    in from behind (extra['from_behind']), BEHIND_MM deep, its lip is turned in. Else the judge would see another piece than
    the file."""
    if not len(stones):
        raise ClawError('as_set without stones: there is no claw that could differ')
    zones = []
    for stone in stones:
        low = -BEHIND_MM if stone.extra.get('from_behind') else -0.05
        zones.append(_prism(_round_stone(stone), low, 2 * float(min(stone.dims))).transform(_placement(stone)))
    a, b = _bodies(as_set), _bodies(metal)
    if not a or not b:
        raise ClawError(f'as_set has {len(a)} bodies and the cast metal {len(b)}: nothing to compare')
    round_stones = m3d.Manifold.batch_boolean(zones, m3d.OpType.Add)
    missing, added = _alone(a, b, round_stones), _alone(b, a, round_stones)
    if missing + added <= ELSEWHERE_MM3:                                        # one limit for the whole piece
        return
    feet = _kept_feet(as_set, metal, stones, a, b)      # asked only of a piece that is refused without it
    if feet:
        added = _alone(b, a, m3d.Manifold.batch_boolean([round_stones, *(f['foot'] for f in feet)], m3d.OpType.Add))
    if missing + added > ELSEWHERE_MM3:
        raise ClawError(f'as_set differs from the cast metal by {missing + added:.2f} mm3 away from the stones')
    cut = [f for f in feet if f['severed']]
    if cut:
        raise ClawError(f"the bearing cuts {len(cut)} claws through, the first on stone {cut[0]['stone'] + 1} at "
                        f"{cut[0]['at']}: {cut[0]['left_mm']:.2f} mm is left {cut[0]['left_at']:+.2f} mm from the girdle")


def speaks_for(as_set: trimesh.Trimesh, metal: trimesh.Trimesh, stones) -> set[int]:
    """The stones (from 0) whose seat may be read on the metal as worn, because a cast claw's foot fills it in the casting
    (bench.gem_fit). Only where check_as_set passes, the setter cuts a foot out of that stone's seat, and the casting has
    the gold for what the worn metal shows there: nothing of its seat is missing from the casting, and every claw that
    holds the stone stands on a claw of the casting with at least as much metal to bend."""
    try:
        check_as_set(as_set, metal, stones)
    except ClawError:
        return set()
    footed = {f['stone'] for f in _kept_feet(as_set, metal, stones)}
    bodies, out = (_bodies(metal), _bodies(as_set)), set()
    for n in sorted(footed):
        stone = stones[n]
        place, near, size = _placement(stone), _round_stone(stone), float(min(stone.dims))
        here = _prism(near, -size, 2 * size).transform(place)
        cast, done = (m3d.Manifold.batch_boolean([b ^ here for b in side if _meet(b, here)],
                                                 m3d.OpType.Add).transform(_inverse(place)) for side in bodies)
        gem = seats.trimesh_to_manifold(export.gem_mesh(stone)).transform(_inverse(place))
        bears = gem.minkowski_sum(m3d.Manifold.sphere(BUR_MM, 12)).trim_by_plane((0, 0, -1), 0.0)       # what it rests on
        lost = (done - cast) ^ bears                            # piece by piece: two meshes leave dust along every face
        if any(p.volume() > SEEN_MM3 for p in lost.decompose()):
            continue
        inside = _prism(m3d.CrossSection([(OVER_SHARE * _outline(stone)).tolist()]), 0.0, 2 * size)
        up = (cast ^ _prism(near, 0.0, 2 * size)).decompose()
        for claw in (done ^ _prism(near, 0.0, 2 * size)).decompose():
            if (claw ^ inside).volume() <= SEEN_MM3:
                continue                                        # stands beside the stone: does not hold it
            root = claw.slice(0.02)
            stands = root ^ cast.slice(0.02)
            gold = sum(c.volume() for c in up if (c ^ _prism(root, 0.0, 0.1)).volume() > SEEN_MM3)     # what is bent
            if root.is_empty() or stands.area() < ROOT_SHARE * root.area() or gold < ROOT_SHARE * claw.volume():
                break
        else:
            out.add(n)
    return out


def bearings(as_set: trimesh.Trimesh, metal: trimesh.Trimesh, stones) -> list[dict]:
    """One row per claw whose foot the setter cuts out of the seat: stone (from 0), at, depth_mm under the girdle, cut_mm3
    (the whole cut), cast_mm and left_mm (how thick the claw is before the cut and after it, at the height where what is
    left is thinnest between its root and its rounded tip), left_at (that height, mm from the girdle), share (the largest
    part of a claw's thickness that the cut takes at any one height under its rounded tip)."""
    feet = _kept_feet(as_set, metal, stones)
    return [{k: v for k, v in f.items() if k not in ('foot', 'severed')} for f in feet]


def bearing_remark(as_set: trimesh.Trimesh, metal: trimesh.Trimesh, stones, density: float) -> tuple[str, ...]:
    """The line for the setter, who cuts these bearings by hand. density: g per cm3. Empty where no claw has a foot."""
    rows = bearings(as_set, metal, stones)
    if not rows:
        return ()
    cut, thin = [r['cut_mm3'] for r in rows], min(rows, key=lambda r: r['left_mm'])
    of = sorted({r['stone'] + 1 for r in rows})
    names = f'{of[0]} to {of[-1]}' if of == list(range(of[0], of[-1] + 1)) and len(of) > 2 else ', '.join(map(str, of))
    sizes = sorted({round(float(min(stones[k - 1].dims)), 2) for k in of})
    size = ' and '.join(f'{v:g}' for v in sizes)
    return (f'BEARINGS, cut by hand: {len(rows)} claws, on stone{"s" if len(of) > 1 else ""} {names} ({size} mm). Each claw is cast over the edge of its '
            f'stone with its foot in the seat. Cut it to the stone with a 90 degree bur, down to {max(r["depth_mm"] for r in rows):.2f} '
            f'mm under the girdle: about {np.mean(cut):.2f} mm3 a claw, {sum(cut) * density / 1000:.2f} g in all. The cut takes up '
            f'to {100 * max(r['share'] for r in rows):.0f} % of a claw (GIA: 40 to 50; others: a third). LEFT at the thinnest: {thin["left_mm"]:.2f} mm of '
            f'{thin["cast_mm"]:.2f}, at stone {thin["stone"] + 1}, {abs(thin["left_at"]):.2f} mm '
            f'{"over" if thin["left_at"] >= 0 else "under"} the girdle, before polishing.',)


def _round_stone(stone) -> m3d.CrossSection:
    """Where the claws of this stone stand, from above."""
    return m3d.CrossSection([_outline(stone).tolist()]).offset(max(REACH_MM, REACH_D * float(min(stone.dims))) + 0.1,
                                                               m3d.JoinType.Round, 2.0, 96)


def _thick(section: m3d.CrossSection) -> float:
    """The widest circle that fits into it, mm."""
    section, lo, hi = section.simplify(0.002), 0.0, 4.0
    while hi - lo > 0.004:
        k = (lo + hi) / 2
        lo, hi = (k, hi) if section.offset(-k / 2, m3d.JoinType.Round, 2.0, 48).area() > 1e-6 else (lo, k)
    return lo


def _kept_feet(as_set: trimesh.Trimesh, metal: trimesh.Trimesh, stones, *bodies) -> list[dict]:
    """_feet, once for the same metal and stones: 4 s a stone, and a sign-off asks for a piece several times."""
    key = hash(as_set), hash(metal), repr(stones)               # a trimesh hashes its vertices and faces
    if key not in _FEET:
        while len(_FEET) >= 4:
            del _FEET[next(iter(_FEET))]
        _FEET[key] = _feet(*(bodies or (_bodies(as_set), _bodies(metal))), stones)
    return _FEET[key]


_FEET: dict = {}


def _feet(as_set: list[m3d.Manifold], metal: list[m3d.Manifold], stones) -> list[dict]:
    """What the setter's bur takes from each cast claw under the girdle, the rows of `bearings` with 'foot' (in the piece)
    and 'severed'. A foot is metal of the cast that the finished piece lacks, inside the stone's body grown by BUR_MM,
    under a claw's own metal at the girdle and in one with what the bur takes from that claw above it. It reaches as deep
    as the finished seat touches the stone there without a break, and at most PAVILION_SHARE of the pavilion."""
    out = []
    ball = m3d.Manifold.sphere(BUR_MM, 12)
    for n, stone in enumerate(stones):
        place, size = _placement(stone), float(min(stone.dims))
        inverse, near = _inverse(place), _round_stone(stone)
        gem = seats.trimesh_to_manifold(export.gem_mesh(stone)).transform(inverse)
        pavilion = -gem.bounding_box()[2]
        room = _prism(near, -PAVILION_SHARE * pavilion - 0.5, 2 * size)
        here = room.transform(place)
        cast, done = (m3d.Manifold.batch_boolean([body ^ here for body in bodies if _meet(body, here)],
                                                 m3d.OpType.Add).transform(inverse) for bodies in (metal, as_set))
        taken = cast - done
        if (taken ^ _prism(near, -pavilion, -0.05)).volume() <= SEEN_MM3:
            continue
        grown = gem.minkowski_sum(ball)
        parts = [p for p in taken.decompose() if p.volume() > SEEN_MM3]
        for claw in (cast ^ _prism(near, 0.0, 2 * size)).decompose():
            root = claw.slice(0.02)
            own = [p for p in parts if p.bounding_box()[2] < -0.05 and (p ^ claw).volume() > SEEN_MM3]
            if root.is_empty() or not own:
                continue
            depth = _seat_depth(done, gem, root, PAVILION_SHARE * pavilion)
            bur = _prism(root, -depth, 0.0) ^ grown if depth else m3d.Manifold()
            # what is still in one with the claw's own cut once only the bur's reach counts
            cut = [q for p in own for q in (p ^ (bur + _prism(near, -0.001, 2 * size))).decompose()
                   if (q ^ claw).volume() > SEEN_MM3 and q.bounding_box()[2] < -0.05]
            if not cut:
                continue
            foot = m3d.Manifold.batch_boolean(cut, m3d.OpType.Add)
            low = max(foot.bounding_box()[2], -depth)
            column = root.offset(BUR_MM, m3d.JoinType.Round, 2.0, 48)
            before, after = _widths(cast, column, low), _widths(done, column, low)
            height, left, severed = _thinnest(after)
            uncut = max((w for z, w in before if abs(z - height) < 0.6 * FOOT_STEP), default=0.0)
            share = max((1 - w / u for (_, u), (_, w) in zip(before, _shaft(after)) if u > 0), default=0.0)
            middle = np.mean(root.bounds()[::2]), np.mean(root.bounds()[1::2]), 0.0
            out.append({'stone': n, 'at': np.round(place[:, :3] @ middle + place[:, 3], 2).tolist(), 'depth_mm': round(-low, 2),
                        'cut_mm3': round((foot ^ grown).volume(), 3), 'cast_mm': round(uncut, 3), 'share': round(share, 2),
                        'left_mm': round(left, 3), 'left_at': round(height, 2),
                        'foot': (foot ^ bur).transform(place), 'severed': severed})
    return out


def _seat_depth(done: m3d.Manifold, gem: m3d.Manifold, root: m3d.CrossSection, most: float) -> float:
    """How far under the girdle the finished metal lies on the stone below this claw without a break, at most `most`."""
    depth, side = 0.0, root.offset(BUR_MM, m3d.JoinType.Round, 2.0, 48)
    while depth + FOOT_STEP <= most:
        z = -(depth + FOOT_STEP)
        ring = gem.slice(z).offset(BUR_MM, m3d.JoinType.Round, 2.0, 48)
        if (done.slice(z) ^ side ^ ring).area() < 1e-3:
            break
        depth += FOOT_STEP
    return depth


def _widths(metal: m3d.Manifold, column: m3d.CrossSection, low: float) -> list[tuple[float, float]]:
    """(height, thickness) of the claw in this column, from its root to the top of its metal."""
    top = (metal ^ _prism(column, low, 100.0)).bounding_box()[5]
    return [(float(z), _thick(metal.slice(float(z)) ^ column)) for z in np.arange(low, top, FOOT_STEP)]


def _thinnest(widths: list) -> tuple[float, float, bool]:
    """(height, thickness, cut through) where a claw is thinnest under its rounded tip. Cut through: nothing of it is left
    over the girdle, or somewhere it is under SEVERED_MM with thicker metal over that."""
    if not widths or widths[-1][0] < 0.1:
        return 0.0, 0.0, True
    for k, (z, w) in enumerate(widths):
        if w < SEVERED_MM and any(v > w + 0.02 for _, v in widths[k + 1:]):
            return z, w, True
    z, w = min(_shaft(widths), key=lambda q: q[1])
    return z, w, False


def _shaft(widths: list) -> list:
    """The heights under the rounded tip: a finished tip is thin because it is rounded, not because it was cut."""
    if not widths:
        return []
    low, top, middle = widths[0][0], widths[-1][0], widths[len(widths) // 2][1]
    return [q for q in widths if q[0] <= max(top - min(middle, 1.2) / 2, low + (top - low) / 3) + 1e-9]


def _meet(p, q) -> bool:
    p, q = np.array(p.bounding_box()), np.array(q.bounding_box())
    return bool(np.all(p[:3] <= q[3:]) and np.all(q[:3] <= p[3:]))


def _bodies(mesh: trimesh.Trimesh) -> list[m3d.Manifold]:
    """The separate bodies, each with its closed cavities. decompose() gives a cavity as a body of its own, inside out."""
    shells = seats.trimesh_to_manifold(mesh).decompose() if len(mesh.faces) else []
    solid = sorted((s for s in shells if s.volume() > 0), key=lambda s: s.volume())
    for shell in shells:
        if shell.volume() < 0:
            skin = seats.manifold_to_trimesh(shell)
            void = seats.trimesh_to_manifold(trimesh.Trimesh(skin.vertices, skin.faces[:, ::-1], process=False))
            home = next((i for i, s in enumerate(solid) if (void - s).volume() < 1e-6 * void.volume()), None)
            if home is None:
                raise ClawError('a cavity that lies in no body: the mesh is inside out')
            solid[home] = solid[home] - void
    return solid


def _alone(bodies: list, others: list, spare: m3d.Manifold) -> float:
    """mm3 of `bodies` that is in none of `others` nor in `spare`. Body by body: a written file is rounded, so its walls
    cross the drawn ones everywhere, and a bracelet of 1.7 M faces took more than 13 GB in one subtraction (now 4)."""
    total = 0.0
    for body in bodies:
        for other in others:
            if not body.is_empty() and _meet(body, other):
                body = body - other
        total += (body - spare).volume()
    return total


def check_written(as_set: trimesh.Trimesh, sent: trimesh.Trimesh, stones, bodies: int = 1) -> None:
    """check_as_set on the written file: the drawn metal cleaned as the file was (export.clean_for_stl), or the faces
    the cleaning welded and turned over count as another piece (a line bracelet: 0.08 mm3 spread over its links)."""
    check_as_set(export.clean_for_stl(as_set, bodies=bodies)[0], sent, stones)


def open_claws(metal: trimesh.Trimesh, stones, mesh: tuple = FINE_END) -> tuple[trimesh.Trimesh, list[dict]]:
    """(the metal as cast, one report row per claw raised). Stones with nothing over them change nothing, and nothing
    else does: only what stands in an opened stone's drop path is taken off."""
    man = seats.trimesh_to_manifold(metal)
    raised, drops, report = [], [], []
    for i, stone in enumerate(stones):
        place = _placement(stone)
        d = float(min(stone.dims))
        path = m3d.CrossSection([_outline(stone).tolist()]).offset(FIT_MM, m3d.JoinType.Round, 2.0, 96)
        claws = _claws_of(man.transform(_inverse(place)), stone, path, mesh)
        for riser, reach in claws:
            raised.append(riser.transform(place))
            report.append({'stone': i, 'tip_mm': round(riser.bounding_box()[5], 3), 'reach_in_mm': round(reach, 3)})
        if claws:
            drops.append(_prism(path, 0.0, 2 * d).transform(place))
    if not report:
        return metal, []

    def union(solids: list) -> m3d.Manifold:
        return m3d.Manifold.batch_boolean(solids, m3d.OpType.Add)
    cast = (man + union(raised)) - union(drops)
    bodies, before = cast.decompose(), len(man.decompose())
    crumbs = [b for b in bodies if b.volume() < 0.01]
    if len(bodies) - len(crumbs) != before:
        raise ClawError(f'opening the claws left {len(bodies) - len(crumbs)} bodies where there were {before}')
    cast = union([b for b in bodies if b.volume() >= 0.01])
    return seats.manifold_to_trimesh(cast), report


DEEPEST_CUT_MM = 0.5        # a graver goes no deeper below a grain's middle to raise it (ours)
ROOM = 1.01                 # what is cut out for a moved claw: its drawn solid this much wider
ROOT_MM = 0.02              # a moved claw or rim keeps a foot in its stump, so the two weld and do not just touch
CRUMB_MM3 = 0.01            # a body under this is a sliver the cut left (open_claws drops the same); dropping takes gold
LIP_BAND_MM = 0.8           # of a wall thicker than this only this much beside the stone is pushed: a lip's own height (ours)
PUSH_MM = 0.4               # a rim standing further than this outside the stone is not pushed over it (ours)


def _pushed_rim(man: m3d.Manifold, stone, read: tuple, spoken: list, others: list = ()) -> tuple[m3d.Manifold, m3d.Manifold, m3d.Manifold] | None:
    """(the cast wall round a stone, the same gold pushed over its edge, the
    room it was taken from), or None where no wall is in reach. In the
    stone's outline as unit circle, every point goes to r'^2 = r^2 - c*up^2: a ring keeps its area, so each level keeps
    its gold and the wall thickens as it closes, as a pushed lip does."""
    gap, top, thick, edge = read
    full = max(edge + 0.05, 0.05)                           # from here up the wall goes the whole way
    if not -held.LIP_MM < gap <= PUSH_MM or top <= 0.05:
        return None                                          # over the stone already, or too far out to be laid on it
    place = _placement(stone)
    half = np.abs(np.asarray(_outline(stone))).max(0)
    deep = thick > LIP_BAND_MM                               # a tray or a collar: its far side stays where it was cast
    still = 1.0 + (max(gap, 0.0) + LIP_BAND_MM) / half.min()            # in the outline's unit circle: nothing beyond moves
    reach = half * still if deep else half + max(gap, 0.0) + thick + 0.1
    outer = m3d.Manifold.cylinder(top + 0.05, 1.0, 1.0, 180).scale((*reach, 1.0))
    room = outer.transform(place)                            # from the girdle's level to the rim's top
    here, mine = np.asarray(stone.position, float), float(max(stone.dims)) / 2
    for other in others:                                     # a neighbour's rim is the neighbour's: split halfway
        apart = np.asarray(other.position, float) - here
        d, theirs = float(np.linalg.norm(apart)), float(max(other.dims)) / 2
        if 1e-6 < d < mine + theirs + 2 * held.NEAR_MM:
            n = apart / d
            room = room.trim_by_plane(tuple(-n), -(float(n @ here) + d * mine / (mine + theirs)))
    wall = man ^ room
    if spoken:                                               # gold between two stones is moved once
        wall -= m3d.Manifold.batch_boolean(spoken, m3d.OpType.Add)
    wall = wall.transform(_inverse(place))
    foot = (man ^ outer.translate((0, 0, -ROOT_MM)).transform(place)).transform(_inverse(place))
    foot = foot.trim_by_plane((0.0, 0.0, -1.0), -ROOT_MM) ^ outer.translate((0, 0, -ROOT_MM))
    if wall.is_empty():
        return None
    mouth = 1.0 + gap / half.min()
    c = mouth ** 2 - (1.0 - held.LIP_MM / half.min()) ** 2
    gem = seats.trimesh_to_manifold(export.gem_mesh(stone)).transform(_inverse(place))
    heights = np.linspace(0.0, top + 0.05, 64)
    stands = np.array([max((float(np.hypot(*(np.asarray(q) / half).T).max()) for q in gem.slice(float(z)).to_polygons()), default=0.0)
                       for z in np.maximum(heights, 1e-3)])      # how far out the stone itself stands at each height

    def unit(v):
        return np.hypot(v[:, 0] / half[0], v[:, 1] / half[1])

    def bend(p, c=c, full=full):
        r = np.maximum(unit(p), 1e-9)
        up = np.clip(p[:, 2] / full, 0.0, 1.0)
        p = p.copy()
        if deep:                                            # the band sinks first: the pull is read where the gold ends up
            p[:, 2] = np.where(p[:, 2] > 0.0, np.interp(p[:, 2], *sunk), p[:, 2])
            up = np.clip(p[:, 2] / full, 0.0, 1.0)
        # never into the stone: a level stops where it meets it, and so keeps all its gold
        pull = np.minimum(c * up ** 2, np.maximum(mouth ** 2 - np.interp(p[:, 2], heights, stands) ** 2, 0.0))
        if deep:    # the push dies out across the band, and the band sinks by what it gains in width: the same gold
            pull = pull * np.clip((still ** 2 - r ** 2) / (still ** 2 - mouth ** 2), 0.0, 1.0)
        p[:, :2] *= (np.sqrt(np.maximum(r ** 2 - pull, 0.0)) / r)[:, None]
        return p
    if deep:
        level = np.linspace(0.0, 2 * (top + 0.05), 256)
        wider = 1.0 + np.minimum(c * np.clip(level / full, 0.0, 1.0) ** 2,
                                 np.maximum(mouth ** 2 - np.interp(level, heights, stands) ** 2, 0.0)) / (still ** 2 - mouth ** 2)
        was = np.r_[0.0, np.cumsum((wider[1:] + wider[:-1]) / 2 * np.diff(level))]      # the height that gold stood at
        sunk = (was, level)
    body = wall + foot if deep else (wall + foot).simplify(0.002)      # simplifying would move the faces the band shares
    return wall.transform(place), body.refine_to_length(0.15).warp_batch(bend).transform(place), room


def press(metal: trimesh.Trimesh, stones, claws: list = ()) -> trimesh.Trimesh:
    """THE set state of a casting: its own claws and rims pushed over the stones, never gold drawn again.
    claws: the solids the claws are drawn as when set, which say only how far in each tip goes; the cast claw is sheared
    there. Every walled stone (held.walled) has its cast rim closed until it stands held.LIP_MM over the edge. Both keep
    their gold.

    A piece calls it once, with its stones and the claws it draws as set (its placed pegs), and hands the result over as
    the set state; claws=() where only rims are pushed:
        as_set = claws.press(metal, stones, [peg.translate(at) for at in places])

    Proved before the result is returned, else ClawError: no more gold than is cast and none lost (held.GOLD_TOL_MM3 a
    stone), no body loose, every stone retained. It bends claws and rims; for grains use raise_grains."""
    man = seats.trimesh_to_manifold(metal)
    stones = [quality._export_stone(s) for s in stones]
    bent, taken = [], []
    gems = [seats.trimesh_to_manifold(export.gem_mesh(s)) for s in stones]
    for claw in claws:
        centre = np.array(claw.bounding_box()).reshape(2, 3).mean(0)
        k = min(range(len(stones)), key=lambda i: np.linalg.norm(centre - np.asarray(stones[i].position, float)))
        place = _placement(stones[k])
        back = _inverse(place)
        z0 = -0.05 * float(min(stones[k].dims))                     # the bearing: nothing under it moves
        high = (0.0, 0.0, 1.0), z0
        drawn = claw.transform(back).trim_by_plane(*high)
        rooted = (man ^ claw).transform(back).trim_by_plane((0.0, 0.0, 1.0), z0 - ROOT_MM)    # what moves, with a foot
        cast = rooted.trim_by_plane(*high)
        if drawn.is_empty() or cast.is_empty():
            continue
        out = np.array(cast.bounding_box()).reshape(2, 3).mean(0)[:2]
        out /= np.linalg.norm(out)

        def tip_in(solid) -> float:
            v = np.asarray(solid.to_mesh().vert_properties)[:, :3]
            return float((v[v[:, 2] > v[:, 2].max() - 0.05, :2] @ out).min())
        top = cast.bounding_box()[5]
        shift = max(tip_in(cast) - tip_in(drawn), 0.0)

        face = tip_in(cast)
        gem = gems[k].transform(back)
        heights = np.linspace(z0, top, 64)
        stands = np.array([max((float((np.asarray(q) @ out).max()) for q in gem.slice(float(z)).to_polygons()), default=0.0)
                           for z in heights])                         # how far out the stone stands, towards this claw

        def bend(v, out=out, z0=z0, top=top, shift=shift, face=face, heights=heights, stands=stands):
            up = np.clip((v[:, 2] - z0) / (top - z0), 0.0, 1.0)
            v = v.copy()
            # never into the stone, as a rim: gold driven into it would be trimmed off and lost
            pull = np.minimum(shift * up ** 2, np.maximum(face - np.interp(v[:, 2], heights, stands), 0.0))
            v[:, :2] -= pull[:, None] * out
            return v
        x0, y0, _, x1, y1, _ = claw.transform(back).bounding_box()
        mid = np.array([(x0 + x1) / 2, (y0 + y1) / 2, 0.0])
        room = claw.transform(back).translate(tuple(-mid)).scale((ROOM, ROOM, 1.0)).translate(tuple(mid))
        taken.append(room.trim_by_plane(*high).transform(place))      # no face shared with the casting: no slivers
        bent.append(rooted.refine_to_length(0.1).warp_batch(bend).transform(place))   # the foot is the stump's own gold
    read = held.rims(metal, stones)   # where each rim stands on the casting
    rooms = []
    for k, stone in enumerate(stones):
        pushed = _pushed_rim(man, stone, read[k], rooms, stones[:k] + stones[k + 1:]) if k in read and held.walled(stone) else None
        if pushed:
            taken.append(pushed[2])          # the room, not the wall in it: no face shared with what stays
            bent.append(pushed[1])
            rooms.append(pushed[2])
    if not bent:
        _proved(man, man, stones)
        return metal
    union = lambda solids: m3d.Manifold.batch_boolean(solids, m3d.OpType.Add)
    shut = (man - union(taken)) + (union(bent) - union(gems))
    kept = [b for b in shut.decompose() if b.volume() > CRUMB_MM3]      # faces shared with the casting leave empty shells
    if len(kept) > sum(b.volume() > CRUMB_MM3 for b in man.decompose()):
        raise ClawError(f'setting left {len(kept)} bodies: a claw or a rim came loose')
    out = seats.manifold_to_trimesh(union(kept))
    made = held.gold_lines(metal, out, stones)
    if made:
        raise ClawError('; '.join(made))
    _proved(man, seats.trimesh_to_manifold(out), stones)
    return out


def _proved(cast: m3d.Manifold, shut: m3d.Manifold, stones) -> None:
    """What press promises of its result. Bending never loses gold, and a set stone is retained (cad.quality)."""
    lost = cast.volume() - shut.volume()
    if lost > held.GOLD_TOL_MM3 * len(stones):
        raise ClawError(f'press: {lost:.2f} mm3 of gold lost over {len(stones)} stones ({held.GOLD_TOL_MM3} mm3 a stone allowed): '
                        'more stands within reach than the claw or rim to be bent, and it would be squeezed into the stone')
    loose = [f'stone {r["stone"]} ({r["setting"]}): {w}' for r in quality.stone_checks(shut, stones)['rows'] if not r['retained']
             for w in r['problems'] if w.startswith('not retained')]
    if loose:
        raise ClawError('press: ' + '; '.join(loose[:held.SHEET_STONES]) + (f' and {len(loose) - held.SHEET_STONES} more' if len(loose) > held.SHEET_STONES else '')
                        + '. press bends claws and rims; for a grain cut the post as deep as its grain takes (claws.raise_grains)')


def raise_grains(metal: trimesh.Trimesh, stones, grains: list) -> trimesh.Trimesh:
    """The set state of grains, rolled over from cast posts or raised from the face by a graver: gold moves and what it
    left shows. grains: the beads as drawn when set (manifolds). Whatever stands in a grain's place above its middle (a
    post) goes into it; what is still wanting is cut from the face behind it, a groove running out from the stone, no
    deeper than it has to be. Refused by name where there is no gold to take. press()'s companion for beads."""
    man = seats.trimesh_to_manifold(metal)
    stones = [quality._export_stone(s) for s in stones]
    gems = m3d.Manifold.batch_boolean([seats.trimesh_to_manifold(export.gem_mesh(s)) for s in stones], m3d.OpType.Add)
    shut = man
    for n, grain in enumerate(grains):
        centre = np.array(grain.bounding_box()).reshape(2, 3).mean(0)
        stone = min(stones, key=lambda s: np.linalg.norm(centre - np.asarray(s.position, float)))
        place = _placement(stone)
        back = _inverse(place)
        x0, y0, z0, x1, y1, z1 = grain.transform(back).bounding_box()
        at, r = np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]), max(x1 - x0, y1 - y0) / 2
        out = at[:2] / max(np.linalg.norm(at[:2]), 1e-9)
        turn = float(np.degrees(np.arctan2(out[1], out[0])))
        head = m3d.Manifold.cylinder(6 * r, 1.15 * r, 1.15 * r, 64).translate((*at[:2], at[2])).transform(place)
        bead = grain - gems
        after = (shut - head) + bead
        wanting = after.volume() - shut.volume()
        if wanting > 0:
            def groove(deep: float) -> m3d.Manifold:
                """A graver's chip: as wide as the grain where it meets it, running to a point behind it."""
                floor = [(0.9 * r, -r, -deep), (0.9 * r, r, -deep), (4.5 * r, 0.0, -deep)]
                roof = [(x, y, 3 * r) for x, y, _ in floor]
                return m3d.Manifold.hull_points(floor + roof).rotate((0, 0, turn)).translate(tuple(at)).transform(place)
            low, high = -r, DEEPEST_CUT_MM
            if (after ^ (groove(high) - bead)).volume() < wanting:
                raise ClawError(f'grain {n}: no gold behind it to raise {wanting:.3f} mm3 from (no gold for it)')
            for _ in range(20):
                mid = (low + high) / 2
                low, high = (mid, high) if (after ^ (groove(mid) - bead)).volume() < wanting else (low, mid)
            after -= groove(high) - bead
        shut = after
    kept = [b for b in shut.decompose() if b.volume() > CRUMB_MM3]
    if len(kept) > sum(b.volume() > CRUMB_MM3 for b in man.decompose()):
        raise ClawError(f'raising the grains left {len(kept)} bodies: a grain or a chip came loose')
    out = seats.manifold_to_trimesh(m3d.Manifold.batch_boolean(kept, m3d.OpType.Add))
    made = held.gold_refusal(metal, out, stones)
    if made:
        raise ClawError('; '.join(made))
    return out


def open_piece(piece):
    """A bench.piece.Piece drawn closed: the same piece with `metal` as cast and `as_set` as drawn. A linked piece is
    opened part by part, so the assembly checks see the metal that is delivered."""
    stones = list(piece.stones)
    if piece.assembly is None:
        cast, report = open_claws(piece.metal, stones)
        return replace(piece, metal=cast, as_set=piece.metal) if report else piece
    parts, changed = [], False
    for name, body in piece.assembly.parts:
        lo, hi = np.array(body.bounding_box()).reshape(2, 3)
        near = [s for s in stones if np.all(np.asarray(s.position) > lo - max(s.dims))
                and np.all(np.asarray(s.position) < hi + max(s.dims))]
        cast, report = open_claws(seats.manifold_to_trimesh(body), near, LINKED_END)
        changed |= bool(report)
        parts.append((name, seats.trimesh_to_manifold(cast) if report else body))
    if not changed:
        return piece
    assembly = replace(piece.assembly, parts=parts)
    return replace(piece, metal=seats.manifold_to_trimesh(assembly.metal()), assembly=assembly, as_set=piece.metal)
