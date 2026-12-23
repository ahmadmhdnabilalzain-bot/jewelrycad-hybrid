"""Chance crevices closed with metal: the slits of 0.02 to 0.1 mm between a bead, a seat and a wall that no resin printer
resolves and that hold investment in the cast.

    metal, report = close(metal, stones, order, limit_mm=.13)      # stones: the export.Stone list of the sign-off
    report -> {'closed': [{mm, at}, ...], 'left': [{mm, at}, ...]}

limit_mm: twice the pixel of the printer that must print it (`machines.table`: its 'why' gives the figure). Only the
places that `machines.too_fine` names are touched: each is filled as far as a ball of that size cannot enter, and every
stone's own room, and its way in from above, is cut free of the filler. What is `left` needs a design change (move the
bead, widen the slit): a drawn line or a slot narrower than the limit must be redrawn, not filled, so read the report.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh
from job import release_memory
from scipy import ndimage

import export
import seats

from . import clay, machines

ROUND_MM = 0.02        # the ball is this much wider than the limit, so that what it leaves measures over it
CELLS = 9              # grid cells across the ball
HALF_BOX_MM = 1.1      # half the side of the cube that is worked on round a place
RIM_MM = 0.25          # of it at the walls, where metal outside the cube would have counted, nothing is filled
NEAR_MM = 0.5          # a filler further than this from the place named belongs to something else
ROOT_MM = 0.05         # how far the filler reaches into the metal
SINK_CELLS = 0.6       # and how far it stays under the skin, so that it changes no surface beside the crevice
FLAT_MM = 0.01         # few flat facets: fine ones on a filler this narrow only carry the grid's noise into the detail gate
TAPER_CELLS = 5
STONE_ROOM_MM = 0.02   # kept free all round a stone
WAY_IN_MM = 1.0        # and above it
ROUNDS = 5             # a filled crevice may leave a shorter one at its end


def close(metal: trimesh.Trimesh, stones, order, limit_mm: float) -> tuple[trimesh.Trimesh, dict]:
    before = seats.trimesh_to_manifold(metal)
    solid, closed, left = close_solid(before, [_room(s) for s in stones], order, limit_mm)
    return (metal if solid is before else seats.manifold_to_trimesh(solid)), {'closed': closed, 'left': left}


def plug(metal: trimesh.Trimesh, stones, order, limit_mm: float, ball_mm: float = 0.26, rounds: int = 3,
         ) -> tuple[trimesh.Trimesh, list[dict]]:
    """(metal, left): for the slits that `close` leaves, a small ball of metal at each place under limit_mm, cut free of
    every stone's room. Blunter than `close` (it stands proud of the skin), so run it after, and LOOK at the places."""
    solid = seats.trimesh_to_manifold(metal)
    rooms = [_room(s) for s in stones]
    left = _search(solid, order, limit_mm)
    for turn in range(rounds):
        if not left:
            break
        for place in left:
            ball = m3d.Manifold.sphere((ball_mm + 0.06 * turn) / 2, 24).translate(tuple(place['at']))
            near = _near(rooms, [ball])
            fill = m3d.Manifold.batch_boolean([ball, *near], m3d.OpType.Subtract) if near else ball
            bodies = sorted((solid + fill).decompose(), key=lambda b: b.volume())
            if any(b.volume() >= seats.CRUMB_MM3 for b in bodies[:-order.bodies]):
                raise ValueError(f'crevices: filling would drop a body of {bodies[-order.bodies - 1].volume():.2f} mm3; '
                                 f'the order has {order.bodies}')
            solid = m3d.Manifold.compose(bodies[-order.bodies:])          # a crumb of a cut ball is not a casting
        left = _search(solid, order, limit_mm)
    return seats.manifold_to_trimesh(solid), left


def close_solid(solid: m3d.Manifold, rooms, order, limit_mm: float, ours=lambda at: True, simplify_mm: float = 0.0,
                ) -> tuple[m3d.Manifold, list[dict], list[dict]]:
    """(metal, closed, left). rooms: solids that stay free. ours: which places may be filled; the others are only left.
    simplify_mm: how the metal is simplified before it is handed over, so that this is what gets measured.
    The whole piece is searched first and last, a minute or more each; in between only round the places that were filled."""
    closed, left = [], _search_whole(solid, order, limit_mm)
    todo = [g for g in left if ours(g['at'])]
    for turn in range(ROUNDS):
        fillers = [f for g in todo if (f := _filler(solid, np.array(g['at']), limit_mm + ROUND_MM * (1 + turn))) is not None]
        if not fillers:
            break
        filler = m3d.Manifold.batch_boolean([m3d.Manifold.batch_boolean(fillers, m3d.OpType.Add)] + _near(rooms, fillers),
                                            m3d.OpType.Subtract)
        solid = seats.one_casting((solid + filler).simplify(simplify_mm), 'crevices.close_solid')
        after = _search_round(solid, todo, order, limit_mm)
        if not after or turn == ROUNDS - 1:
            left = _search_whole(solid, order, limit_mm)
            after = [g for g in left if ours(g['at'])]
        closed += [g for g in todo if not _named(g, after)]
        todo = after
    return solid, closed, todo + [g for g in left if not ours(g['at'])]


def _search(solid: m3d.Manifold, order, limit_mm: float) -> list[dict]:
    return machines.too_fine(seats.manifold_to_trimesh(solid), order, limit_mm)


def _search_whole(solid: m3d.Manifold, order, limit_mm: float) -> list[dict]:
    """`_search` on the whole piece, which takes the most memory of all steps: what the steps before it freed goes back
    first (1 GB on a pave ring of 1.6 M faces)."""
    release_memory()
    return _search(solid, order, limit_mm)


def _search_round(solid: m3d.Manifold, places, order, limit_mm: float) -> list[dict]:
    """What is clearly still open in a cube round each of these places. The samples lie closer there than on the whole
    piece, so a slit right at the limit is left for `_search` to judge."""
    out = []
    for place in places:
        cube = m3d.Manifold.cube((2 * HALF_BOX_MM,) * 3, True).translate(tuple(place['at']))
        for g in _search(solid ^ cube, order, limit_mm - ROUND_MM):
            inside = np.abs(np.subtract(g['at'], place['at'])).max() < HALF_BOX_MM - RIM_MM
            if inside and not _named(g, out):
                out.append(g)
    return out


def _named(place: dict, places: list[dict]) -> bool:
    return any(np.linalg.norm(np.subtract(place['at'], p['at'])) < machines.SAME_PLACE_MM for p in places)


def _room(stone) -> m3d.Manifold:
    """The stone with its clearance and the way it comes in, along its table normal."""
    body = export.gem_mesh(stone)
    _, _, up = export._frame(stone)
    middle = np.asarray(stone.position, float)
    grown = middle + (body.vertices - middle) * (1 + 2 * STONE_ROOM_MM / min(stone.dims))
    return m3d.Manifold.hull_points(np.vstack([grown, grown + up * WAY_IN_MM]))


def _near(rooms, fillers) -> list[m3d.Manifold]:
    """The rooms whose box meets a filler's."""
    boxes = np.array([f.bounding_box() for f in fillers])
    return [r for r in rooms if (b := np.array(r.bounding_box())) is not None
            and ((boxes[:, :3] <= b[3:]) & (boxes[:, 3:] >= b[:3])).all(1).any()]


def _filler(solid: m3d.Manifold, at: np.ndarray, ball_mm: float) -> m3d.Manifold | None:
    """What a ball of ball_mm cannot reach round `at`, rooted in the metal beside it."""
    cube = m3d.Manifold.cube((2 * HALF_BOX_MM,) * 3, True).translate(tuple(at))
    part = solid ^ cube
    if part.is_empty():
        return None
    step, r = ball_mm / CELLS, ball_mm / 2
    here = clay._from_mesh(seats.manifold_to_trimesh(part), step, None)
    metal = here.field < 0
    out = ndimage.distance_transform_edt(~metal) * step
    free = out >= r + step / 2                                     # where the ball's middle can be
    skin = r + step / 2 - ndimage.distance_transform_edt(~free) * step     # the closed form's own distance field
    offsets = [here.lo[k] + np.arange(n) * step - at[k] for k, n in enumerate(metal.shape)]
    x, y, z = np.meshgrid(*offsets, indexing='ij', sparse=True)
    inside = np.maximum(np.maximum(abs(x), abs(y)), abs(z)) < HALF_BOX_MM - RIM_MM
    fill = (skin < -step) & ~metal & inside
    labels, n = ndimage.label(ndimage.binary_opening(fill))        # without the film that the grid leaves on slanted walls
    if not n:
        return None
    far = ndimage.minimum(np.broadcast_to(np.sqrt(x ** 2 + y ** 2 + z ** 2), fill.shape), labels, np.arange(1, n + 1))
    core = np.isin(labels, 1 + np.flatnonzero(far < NEAR_MM))
    if not core.any():
        return None
    fill &= ndimage.binary_dilation(core, iterations=TAPER_CELLS)  # its thin ends back: a filler cut short leaves a pit
    root = ndimage.distance_transform_edt(~fill) * step - ROOT_MM
    field = np.maximum(ndimage.gaussian_filter(skin, .7) + SINK_CELLS * step, root).astype(np.float32)
    grown = np.pad(field, 1, constant_values=step)
    mesh = clay.Clay(grown, here.lo - step, step).mesh()
    mesh.merge_vertices()
    return seats.trimesh_to_manifold(mesh).simplify(FLAT_MM)
