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

from .stone_plan import OVER_SHARE

FILING_MM = 0.2             # PR-028: cleanup takes up to this; added to prong tips and bead pins only
REACH_MM, REACH_D = 0.6, 0.25   # a claw over a stone stands at most this far outside its girdle: mm, share of the width
FIT_MM = 0.02               # the drop path is this much wider than the girdle, per side
SECTION_MM = 0.0002         # the girdle section is smoothed by this: finer facets than the surface check counts
INSET_MM = 0.005            # the riser stands this far inside the claw's own walls: no two faces on one plane
DOME_MM, DOME_SHARE, DOME_STEPS = 0.4, 0.4, 48     # the claw's end: radius, its share of the section, smoothness
EVEN_MM = 0.06              # longest side of the outline that is lofted into the end
SOFT_MM = 0.3               # radius that turns the section's facets into small arcs
PRONG_MM, BEAD_MM = 0.45, 0.25    # casting floors (CHECKLIST, Metal): a thinner riser does not fill
SEEN_MM3 = 1e-4             # as stone_plan._closed_over
# (segments a turn, dome steps, longest side mm, how far inside the drawn claw's walls the riser stands) of a claw's end.
# A bracelet has a claw end on every link: at LINKED the file stays under the face cap and reads as the drawn piece does;
# simplifying the fine ends instead left slivers that read 20-30 um. Its inset is small because the drawn claw's round tip
# crosses the riser's wall: at 0.005 that crease turned 7.6 deg on every claw of a basket
FINE_END, LINKED_END = (360, DOME_STEPS, EVEN_MM, INSET_MM), (144, 32, 0.07, 0.001)
ELSEWHERE_MM3 = 0.05        # boolean noise and dropped crumbs, not a change anyone sees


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
    """The same closed outline with no side longer than `side`. A straight side drawn as one 1.3 mm edge beside the fine
    arcs of the corners makes the dome long slivers: they look ragged, and bench.nicks reads them as dents."""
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
    girdle. Else the judge would see another piece than the file."""
    if not len(stones):
        raise ClawError('as_set without stones: there is no claw that could differ')
    zones = []
    for stone in stones:
        d = float(min(stone.dims))
        near = m3d.CrossSection([_outline(stone).tolist()]).offset(max(REACH_MM, REACH_D * d) + 0.1,
                                                                   m3d.JoinType.Round, 2.0, 96)
        zones.append(_prism(near, -0.05, 2 * d).transform(_placement(stone)))
    a, b = _bodies(as_set), _bodies(metal)
    if not a or not b:
        raise ClawError(f'as_set has {len(a)} bodies and the cast metal {len(b)}: nothing to compare')
    round_stones = m3d.Manifold.batch_boolean(zones, m3d.OpType.Add)
    outside = _alone(a, b, round_stones) + _alone(b, a, round_stones)           # one limit for the whole piece
    if outside > ELSEWHERE_MM3:
        raise ClawError(f'as_set differs from the cast metal by {outside:.2f} mm3 away from the stones')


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
    def meet(p, q) -> bool:
        p, q = np.array(p.bounding_box()), np.array(q.bounding_box())
        return bool(np.all(p[:3] <= q[3:]) and np.all(q[:3] <= p[3:]))
    total = 0.0
    for body in bodies:
        for other in others:
            if not body.is_empty() and meet(body, other):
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
