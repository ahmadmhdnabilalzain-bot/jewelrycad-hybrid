"""Can a setter get in? Every stone set after casting has to go down into its seat, and a tool has to reach every claw
or bead that is closed over it.

    failing, notes = setter.problems(sent, stones, as_set)       # sent: the metal as cast; as_set: claws pushed over

Read with straight rays against the metal, from each place outwards. The way in: a disc just inside the girdle's outline,
from just over the seat (its own claws and beads aside), along one direction within LEAN of the stone's axis. The tool: a rod that starts at the
bead tool's tip and widens behind it, ending on the claw or bead, along one such direction. One free direction is enough. Both are kinder than
the bench (a real tool thickens behind its tip, other stones are not in the way here), so a refusal means no tool at all.

A stone that is set before a separate part is soldered on says so, export.Stone.extra['set_before'] = 'the flower': it
becomes a note with its place, not a refusal. Stones cast in place need no setter.

Sizes: tool tip 0.45 mm (PV-044, GRS beading tool no. 5; the pool's runs go from 0.25, PV-041). No claw pusher's size is
in the pool: claws are read with the same rod.
"""
from __future__ import annotations

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import export
import rays
from cad import quality

TOOL_MM = 0.45              # the tool's tip, across
TAPER_DEG = 6.0             # the blade widens behind its tip, to about 2.2 mm at 8 mm out (our judgement, no source)
LEAN_DEG = 60.0             # from the stone's axis: flatter than this no bead is formed (our judgement, no source in the pool)
DIRECTIONS = 320
REACH_MM = 10.0             # a tool's blade: nothing further off is in its way
INSET = 0.97                # the disc that goes in, of the girdle's outline: the stone may tip a hair on the way
OWN_MM = 0.5                # its own claws and beads stand at most this far over the crown (BEAD_HIGH builds use 0.4)
START_MM = 0.05             # the disc starts this far over the girdle
TOUCH_MM = 0.1              # holding metal lies this close to the stone
CROWN = 0.16                # x width: the crown's height
JOIN_MM = 0.12              # holding points closer than this are one claw or bead
UP = 0.5                    # a face turned this far towards the tool's side is a top
OWN_REACH_MM = 0.06         # a ray's hit this close to a claw's or bead's own metal is on it
TOP_MM = 0.25               # a claw's or bead's top lies this close over its holding metal
BEAD_MM = 0.3              # a bead reaches this far from where it touches the stone
CLAW_MM = 0.7               # a claw over the stone reaches this far from where it touches it (claws 0.53 across and up)
BEADS = ('pave', 'bead')
MIN_POINTS = 6              # fewer is a crumb, not a claw
TRIES = 24                  # places tried on one claw or bead


def _directions(axis) -> np.ndarray:
    """Unit vectors within LEAN_DEG of `axis`, the straightest first."""
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    u = np.cross(a, (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0))
    u /= np.linalg.norm(u)
    v = np.cross(a, u)
    z = 1 - (1 - np.cos(np.radians(LEAN_DEG))) * np.arange(DIRECTIONS) / (DIRECTIONS - 1)
    turn = np.arange(DIRECTIONS) * np.pi * (3 - 5 ** 0.5)
    s = np.sqrt(1 - z * z)
    return np.outer(z, a) + np.outer(s * np.cos(turn), u) + np.outer(s * np.sin(turn), v)


def _free(solid, origins, directions, own: cKDTree | None = None) -> bool:
    """No ray from `origins` along `directions` meets metal within REACH_MM; metal of `own` claws or beads not counted."""
    for p, d in zip(origins, np.broadcast_to(directions, np.shape(origins))):
        start = 0.0
        for end in (*rays.STEPS_MM, REACH_MM):
            a, b = p + start * d, p + end * d
            hits = solid.ray_cast(tuple(a), tuple(b))
            if hits and (own is None or np.isfinite(own.query(
                    [a + h.distance * (b - a) for h in hits], distance_upper_bound=OWN_REACH_MM)[0]).sum() < len(hits)):
                return False
            start = end
    return True


def _way_in(solid, stone, axis, x, y, own: cKDTree | None) -> bool:
    """Whether a disc of the stone's girdle goes straight from just over its seat out into the open."""
    edge = np.asarray(export._outline(stone.shape, *stone.dims, 24), float)
    flat = np.vstack([(0, 0), INSET * edge, 0.5 * edge[::3]])
    height = 0.5 * quality.GIRDLE * min(stone.dims) + START_MM
    disc = np.asarray(stone.position, float) + flat[:, :1] * x + flat[:, 1:] * y + height * axis
    return any(_free(solid, disc, d, own) for d in _directions(axis))


def _reached(solid, points, axis) -> bool:
    """Whether the tool's tip can stand on one of `points` with its blade running free."""
    r = TOOL_MM / 2
    for d in _directions(axis):
        u = np.cross(d, axis if abs(d @ axis) < 0.9 else np.roll(axis, 1))
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        turn = np.linspace(0, 2 * np.pi, 8, endpoint=False)
        out = np.outer(np.cos(turn), u) + np.outer(np.sin(turn), v)
        widening = np.vstack([d, d + np.tan(np.radians(TAPER_DEG)) * out])
        widening /= np.linalg.norm(widening, axis=1)[:, None]
        for p in points:
            blade = np.vstack([p + 0.02 * d, p + r * d + 0.85 * r * out])    # the rounded tip, then the blade's skin
            if _free(solid, blade, widening):
                return True
    return False


def _normals(metal: trimesh.Trimesh, points) -> np.ndarray:
    """The metal's outward direction at each of `points` on it: of the triangle it lies on."""
    return metal.face_normals[trimesh.proximity.closest_point(metal, points)[2]] if len(points) else np.zeros((0, 3))


def _holders(metal: trimesh.Trimesh, centres: cKDTree, stone, body, x, y, axis) -> tuple[list[np.ndarray], cKDTree | None]:
    """(each claw or bead over the stone, as points on its top; the metal that is those claws and beads)."""
    lo, hi = body.bounds[0] - 0.9, body.bounds[1] + 0.9      # its claws stand past the stone itself
    M = quality._metal_near(metal, lo, hi, 0.04, centres)
    if not len(M):
        return [], None
    pos = np.asarray(stone.position, float)
    rel = M - pos
    h = rel @ axis
    girdle = 0.5 * quality.GIRDLE * min(stone.dims)
    near = (h > girdle) & (h < girdle + CROWN * min(stone.dims) + OWN_MM)
    near &= quality.girdle_depth(body, pos, x, y, rel @ x, rel @ y) > quality.STONE['contact_mm']
    around, ha = M[h > 0], h[h > 0]
    ha_tree = cKDTree(around) if len(around) else None
    M, h = M[near], h[near]
    if len(M):
        S = np.asarray(trimesh.sample.sample_surface(body, 4000, seed=0)[0])
        touch = quality.within(S, M, TOUCH_MM) | quality.inside_convex(body, M)
        M, h = M[touch], h[touch]
    if len(M) < MIN_POINTS:
        return [], None
    # the claws and beads themselves: what touches the stone, and the metal just round that up to their own height
    low = ha < girdle + CROWN * min(stone.dims) + OWN_MM
    own = cKDTree(np.vstack([M, around[low & np.isfinite(cKDTree(M).query(around, distance_upper_bound=BEAD_MM if stone.setting in BEADS else CLAW_MM)[0])]]))
    pairs = cKDTree(M).query_pairs(JOIN_MM, output_type='ndarray')
    graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(M), len(M)))
    count, label = connected_components(graph, directed=False)
    out = []
    for k in range(count):
        P, hk = M[label == k], h[label == k]
        if len(P) < MIN_POINTS:
            continue
        # the tool forms a claw or bead on its top: the up-facing metal just over what holds the stone
        ids = np.unique(np.concatenate([np.asarray(i, int) for i in ha_tree.query_ball_point(P, TOP_MM)]))
        ids = ids[(ha[ids] > np.median(hk)) & (_normals(metal, around[ids]) @ axis > UP)]
        T = around[ids] if len(ids) >= MIN_POINTS else P
        T = T[np.argsort(-((T - pos) @ axis))]
        out.append(T[np.unique(np.linspace(0, len(T) - 1, TRIES).astype(int))])
    return out, own


def problems(metal: trimesh.Trimesh, stones, as_set: trimesh.Trimesh | None = None) -> tuple[list[str], list[str]]:
    """(what no setter can do, what the piece says is done before a part is soldered on), each line naming its stone."""
    failing, notes = [], []
    stones = [s for s in stones if not getattr(s, 'extra', {}).get('cast_in_place')]
    if not stones:
        return failing, notes
    closed = metal if as_set is None else as_set
    cast, formed = rays._solid(metal), rays._solid(closed)
    if cast is None or formed is None:
        return ['setter: not measured, the metal is no closed solid'], notes
    centres = cKDTree(closed.triangles_center)
    cast_centres = centres if as_set is None else cKDTree(metal.triangles_center)
    for i, s in enumerate(stones):
        se = quality._export_stone(s)
        body = quality.stone_body(s)
        x, y, axis = quality.export_frame(se)
        holders, _ = _holders(closed, centres, se, body, x, y, axis)
        said = []
        # the way in is read on the metal as cast; its own claws and beads, which the setter pushes over, are no hindrance
        _, own = _holders(metal, cast_centres, se, body, x, y, axis)
        if not _way_in(cast, se, axis, x, y, own):
            said.append('cannot be got into its seat from any side')
        missed = [P[0] for P in holders if not _reached(formed, P, axis)]
        if missed:
            said.append(f"no {TOOL_MM:g} mm tool reaches {len(missed)} of {len(holders)} claws or beads, one at "
                        f"{np.round(missed[0], 2).tolist()}")
        if not said:
            continue
        line = (f"stone {i} ({se.shape} {min(se.dims):g} mm) at {np.round(np.asarray(se.position, float), 2).tolist()}: "
                f"{'; '.join(said)}")
        if part := getattr(s, 'extra', {}).get('set_before'):
            notes.append(f'{line}. The piece says it is set before {part} is soldered on')
        else:
            failing.append(line)
    return failing, notes
