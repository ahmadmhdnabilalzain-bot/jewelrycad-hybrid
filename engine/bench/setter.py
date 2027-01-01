"""Can a setter get in? Every stone set after casting has to go down into its seat, and a tool has to reach every claw
or bead that is closed over it: in millimetres to spare, per stone and tool.

    rows = setter.room(sent, stones, as_set)                    # sent: the metal as cast; as_set: claws pushed over
    failing, notes = setter.problems(sent, stones, as_set, rows)
    setter.tightest(rows)                                       # one line for the sheet

The way in: the girdle's disc (the ellipse of a round or oval, else the cut outline), from just over the seat along one direction within LEAN of the stone's axis; its own claws
and beads are no hindrance (they are pushed over afterwards). The tool: a rounded tip touching the claw or bead on the
side it comes from, widening behind. Read on points sampled on the metal. A number is how much wider per side the disc or
the tool could be in its best direction; under 0 nothing gets in. Other stones are not in the way here.
A wall that `as_set` shows pressed onto its stone is tried all the way round, and its tightest place is the number.

A stone that is set before a separate part is soldered on says so, export.Stone.extra['set_before'] = 'the flower': it
becomes a note with its place, not a refusal. Stones cast in place need no setter.

A flat-backed stone that goes in from the back of the piece, against a frame cast in its final place, says so too,
extra['from_behind'] = True: its way is read behind its flat back, with the frame in the metal, and no tool is asked at
the frame, which nobody pushes (bench.held reads whether it stands over the stone's edge).

Sizes: the pusher (0.5 tip, 2.4 wide 8 mm up) and the graver (0.3, 2.0) are the tools the lead measured rg154 with; they
are no pool rows. The pool's beading tools run from 0.25 (PV-041), no. 5 is 0.45 (PV-044). A claw or bead is refused only
when the pusher cannot get to it.
"""
from __future__ import annotations

from functools import lru_cache

import numba as nb
import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from matplotlib.path import Path
from scipy.spatial import cKDTree

import export
import rays
from bench import held
from cad import quality

TOOLS = {'pusher': (0.5, 2.4), 'graver': (0.3, 2.0)}       # (tip across, across LONG_MM further up)
LONG_MM = 8.0
REFUSE_BY = 'pusher'
CLOSE_MM = 0.1              # less to spare than this passes with a warning (the lead's)
LEAN_DEG = 30.0             # from the stone's axis; rg154's setter leaned 10 to 20 degrees. Our judgement, no source
DIRECTIONS = 1200
REACH_MM = 10.0             # a tool's blade: nothing further off is in its way
CAP_MM = 1.0                # more room than this is not told apart
FIELD_MM = 0.01             # grid of the distance to a cut outline
TIP_MM = 0.03               # the stone may tip this much on its way in
START_MM = 0.05             # the disc starts this far over the girdle
SPACING_MM = 0.05           # metal points near a stone
FAR_MM, FAR_SPACING = 2.0, 0.12                             # and coarser further off
OWN_MM = 0.5                # its own claws stand at most this far over the crown
BEAD_HIGH = 0.5             # its own beads at most this far over the girdle (our builds raise them 0.4)
TOUCH_MM = 0.1              # holding metal lies this close to the stone
CROWN = 0.16                # x width: the crown's height
JOIN_MM = 0.12              # holding points closer than this are one claw or bead
TOP_MM = 0.25               # a claw's or bead's top: this much of it, down from its highest
BEAD_BODY, CLAW_BODY = 0.3, 0.4                    # half a bead or claw across, round the middle of its top
BEAD_MM = 0.3               # a bead reaches this far from where it touches the stone
CLAW_MM = 0.7               # a claw over the stone reaches this far from where it touches it (claws 0.53 across and up)
BEADS = ('pave', 'bead')
MIN_POINTS = 6              # fewer is a crumb, not a claw
ON_MM = 0.07                # a metal point this close to a claw's or bead's own points is part of it
WALL_STEP_DEG = 15          # a wall is pushed over all the way round: tried at this many degrees
WALL_PUSHED_MM = 0.35       # and what lies this close to the tool's tip is the gold it pushes (our setting lips, sizes.yaml)
SAME_MM = 0.2               # two stones' beads this close are one shared bead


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


@nb.njit(cache=False)
def _disc_room(rel, dirs, a, x, y, h0, half_l, half_w, cap, field):
    """The most room, over `dirs`, that the girdle has on every side as it moves out from height h0: its ellipse, or
    with a `field` (_outline_field) its cut outline."""
    best = -cap
    for k in range(len(dirs)):
        d = dirs[k]
        da = d @ a
        ux, uy, dx, dy = 0.0, 0.0, d @ x, d @ y
        low = cap
        for i in range(len(rel)):
            h = rel[i, 0] * a[0] + rel[i, 1] * a[1] + rel[i, 2] * a[2]
            if h < h0:
                continue
            s = (h - h0) / da
            ux = rel[i, 0] * x[0] + rel[i, 1] * x[1] + rel[i, 2] * x[2] - s * dx
            uy = rel[i, 0] * y[0] + rel[i, 1] * y[1] + rel[i, 2] * y[2] - s * dy
            if field.size:
                gx, gy = (ux + half_l + cap) / FIELD_MM, (uy + half_w + cap) / FIELD_MM
                m, n = int(np.floor(gx)), int(np.floor(gy))
                if m < 0 or n < 0 or m + 1 >= field.shape[0] or n + 1 >= field.shape[1]:
                    continue                                    # further off than is told apart
                fx, fy = gx - m, gy - n
                room = ((field[m, n] * (1 - fx) + field[m + 1, n] * fx) * (1 - fy)
                        + (field[m, n + 1] * (1 - fx) + field[m + 1, n + 1] * fx) * fy)
            else:
                room = (np.sqrt((ux / half_l) ** 2 + (uy / half_w) ** 2) - 1.0) * min(half_l, half_w)
            if room < low:
                low = room
                if low <= best:
                    break
        if low > best:
            best = low
            if best >= cap:
                break
    return best


def _outline(stone) -> str | tuple:
    """The cut whose outline the stone has: a flat-backed one may carry another's (export.FLAT_BACK)."""
    return export.flat_outline(stone) if stone.shape == 'cabochon' else stone.shape


@lru_cache(maxsize=64)
def _outline_field(shape: str | tuple, L: float, W: float) -> np.ndarray:
    """Signed distance to the cut girdle outline (export._outline, the stone the 3DM holds), negative inside it, on a
    FIELD_MM grid reaching CAP_MM past its box. Empty for a round or oval stone, whose outline is the ellipse."""
    if shape in ('round', 'oval', 'cabochon'):
        return np.zeros((0, 0))
    line = np.asarray(export._outline(shape, L, W, 2048), float)
    u = np.arange(-L / 2 - CAP_MM, L / 2 + CAP_MM + 2 * FIELD_MM, FIELD_MM)
    v = np.arange(-W / 2 - CAP_MM, W / 2 + CAP_MM + 2 * FIELD_MM, FIELD_MM)
    at = np.c_[np.repeat(u, len(v)), np.tile(v, len(u))]
    closed = np.vstack([line, line[:1]])
    step = np.diff(closed, axis=0)
    along = np.r_[0.0, np.cumsum(np.linalg.norm(step, axis=1))]
    t = np.arange(0.0, along[-1], FIELD_MM / 4)                 # a straight side has few points of its own
    dense = np.c_[np.interp(t, along, closed[:, 0]), np.interp(t, along, closed[:, 1])]
    far = cKDTree(dense).query(at)[0]
    return np.where(Path(line).contains_points(at), -far, far).reshape(len(u), len(v))


@nb.njit(cache=False)
def _tool_room(q, top, dirs, tip, slope, reach, cap):
    """The most room, over `dirs`, round a tool whose rounded tip touches `top` on the side it comes from."""
    best = -cap
    for k in range(len(dirs)):
        dx, dy, dz = dirs[k]
        at = 0
        far = -1e30
        for j in range(len(top)):
            along = top[j, 0] * dx + top[j, 1] * dy + top[j, 2] * dz
            if along > far:
                far, at = along, j
        cx, cy, cz = top[at, 0] + tip * dx, top[at, 1] + tip * dy, top[at, 2] + tip * dz
        low = cap
        for i in range(len(q)):
            wx, wy, wz = q[i, 0] - cx, q[i, 1] - cy, q[i, 2] - cz
            t = min(max(wx * dx + wy * dy + wz * dz, 0.0), reach)
            off = np.sqrt((wx - t * dx) ** 2 + (wy - t * dy) ** 2 + (wz - t * dz) ** 2)
            room = off - (tip + slope * t)
            if room < low:
                low = room
                if low <= best:
                    break
        if low > best:
            best = low
            if best >= cap:
                break
    return best


def _normals(metal: trimesh.Trimesh, points) -> np.ndarray:
    """The metal's outward direction at each of `points` on it: of the triangle it lies on."""
    return metal.face_normals[trimesh.proximity.closest_point(metal, points)[2]] if len(points) else np.zeros((0, 3))


def _holders(metal: trimesh.Trimesh, centres: cKDTree, stone, body, x, y, axis) -> list[tuple[np.ndarray, np.ndarray]]:
    """Each claw or bead over the stone: (all of it over the girdle, its top, the middle its body stands round)."""
    lo, hi = body.bounds[0] - 0.9, body.bounds[1] + 0.9      # its claws stand past the stone itself
    M = quality._metal_near(metal, lo, hi, 0.04, centres)
    if not len(M):
        return []
    pos = np.asarray(stone.position, float)
    rel = M - pos
    h = rel @ axis
    girdle = 0.5 * quality.GIRDLE * min(stone.dims)
    # nothing of its own stands higher than this: a bead is low, so a post passing close by it is not part of it
    cap = girdle + (BEAD_HIGH if stone.setting in BEADS else CROWN * min(stone.dims) + OWN_MM)
    above = M[(h > girdle) & (h < cap)]
    near = (h > girdle) & (h < cap) & (quality.girdle_depth(body, pos, x, y, rel @ x, rel @ y) > 0.0)
    M = M[near]
    if len(M):
        S = np.asarray(trimesh.sample.sample_surface(body, 4000, seed=0)[0])
        M = M[quality.within(S, M, TOUCH_MM) | quality.inside_convex(body, M)]
    if len(M) < MIN_POINTS:
        return []
    pairs = cKDTree(M).query_pairs(JOIN_MM, output_type='ndarray')
    graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(M), len(M)))
    count, label = connected_components(graph, directed=False)
    reach = BEAD_MM if stone.setting in BEADS else CLAW_MM
    out = []
    for k in range(count):
        P = M[label == k]
        if len(P) < MIN_POINTS:
            continue
        whole = above[np.isfinite(cKDTree(P).query(above, distance_upper_bound=reach)[0])]
        whole = np.vstack([P, whole])
        height = (whole - pos) @ axis
        top = whole[height > height.max() - TOP_MM]
        up = _normals(metal, top) @ axis > 0.0                  # the plate's face beside a sunk bead is not its top
        top = top[up] if up.sum() >= MIN_POINTS else top
        # all of it: what stands round its top, so that the far side of a bead is not in its own way
        middle = top.mean(0)
        body_r = BEAD_BODY if stone.setting in BEADS else CLAW_BODY
        whole = np.vstack([whole, above[_in_body(above, pos, axis, girdle, cap, middle, body_r)]])
        out.append((whole, top, (pos, axis, girdle, cap, middle, body_r)))
    return out


def _in_body(points, pos, axis, girdle, cap, middle, body_r) -> np.ndarray:
    """Which points stand within a claw's or bead's body: round the middle of its top, over the girdle and no higher."""
    h = (points - pos) @ axis
    flat = (points - middle) - np.outer((points - middle) @ axis, axis)
    return (h > girdle) & (h < cap) & (np.linalg.norm(flat, axis=1) < body_r)


def _wall_places(stone, metal, pos, x, y, axis) -> np.ndarray:
    """The top of the gold just outside a stone set in a wall, every WALL_STEP_DEG degrees round it."""
    ring = export.girdle_outline(stone, 720)
    turn = np.degrees(np.arctan2(ring[:, 1], ring[:, 0])) % 360
    ring = ring[[int(np.argmin(np.abs((turn - a + 180) % 360 - 180))) for a in range(0, 360, WALL_STEP_DEG)]]
    ring = ring * (1 + 0.1 / np.linalg.norm(ring, axis=1))[:, None]
    high = float(max(stone.dims)) + 5.0
    start = pos + ring[:, :1] * x + ring[:, 1:] * y + high * axis
    down = rays.first_hit(metal, start, np.tile(-axis, (len(start), 1)))[0]
    return (start - down[:, None] * axis)[np.isfinite(down) & (down < high + 1.0)]


def _others(points, whole, body) -> np.ndarray:
    """The points that are not this claw or bead: off its sampled metal, and outside its body. The body is told by place,
    so a point of the bead that falls between two samples is not left standing in its tool's way."""
    near = np.isfinite(cKDTree(whole).query(points, distance_upper_bound=ON_MM)[0])
    return points[~near & ~_in_body(points, *body)]


def room(metal: trimesh.Trimesh, stones, as_set: trimesh.Trimesh | None = None) -> list[dict]:
    """Per stone set after casting: {'stone', 'stone_spare_mm', 'beads': [{'at', 'pusher', 'graver'}]}, a claw or bead
    shared by two stones listed once. Spare millimetres, under 0 for none; capped at CAP_MM."""
    stones = list(stones)
    if all(getattr(s, 'extra', {}).get('cast_in_place') for s in stones):   # none to set: sampling the metal takes minutes
        return []
    closed = metal if as_set is None else as_set
    centres = cKDTree(closed.triangles_center)
    cast_centres = centres if as_set is None else cKDTree(metal.triangles_center)
    every = {id(m): quality._metal_near(m, m.bounds[0] - 0.1, m.bounds[1] + 0.1, FAR_SPACING, c)
             for m, c in ((closed, centres), (metal, cast_centres))}
    out, seen = [], []
    for i, s in enumerate(stones):
        if getattr(s, 'extra', {}).get('cast_in_place'):
            continue
        se = quality._export_stone(s)
        body = quality.stone_body(s)
        x, y, axis = quality.export_frame(se)
        pos = np.asarray(se.position, float)
        L, W = se.dims

        def around(m, c):
            far = every[id(m)]
            d = np.linalg.norm(far - pos, axis=1)
            near = quality._metal_near(m, pos - FAR_MM, pos + FAR_MM, SPACING_MM, c)
            return np.vstack([near, far[d < REACH_MM]])         # all of it: a large face's centre may lie outside the box

        cast = around(metal, cast_centres)
        behind = bool(getattr(s, 'extra', {}).get('from_behind'))
        if behind and se.shape != 'cabochon':
            raise ValueError(f'stone {i}: only a flat-backed stone is read from behind, this one is {se.shape}')
        for w, _, its in [] if behind else _holders(metal, cast_centres, se, body, x, y, axis):
            cast = _others(cast, w, its)
        h0, way = (START_MM, -axis) if behind else (0.5 * quality.GIRDLE * W + START_MM, axis)
        dirs = _directions(way)
        row = {'stone': i, 'shape': se.shape, 'size_mm': float(min(se.dims)), 'at': pos.round(2).tolist(),
               'set_before': getattr(s, 'extra', {}).get('set_before'), 'beads': []}
        row['stone_spare_mm'] = round(float(_disc_room(cast - pos, dirs, way, x, y, h0, L / 2, W / 2, CAP_MM,
                                                       _outline_field(_outline(se), L, W))), 3)
        if behind:
            row['behind'] = held.behind(closed, s)
        formed = around(closed, centres)
        if as_set is not None and held.walled(se):              # pressed onto the stone all round: no claw with a middle
            tight = {}
            for at in _wall_places(se, closed, pos, x, y, way):
                far = np.linalg.norm(formed - at, axis=1)
                rest = formed[far > WALL_PUSHED_MM][np.argsort(far[far > WALL_PUSHED_MM])]
                for name, (tip, wide) in TOOLS.items():
                    spare = round(float(_tool_room(rest, at[None], dirs, tip / 2, (wide - tip) / 2 / LONG_MM, REACH_MM, CAP_MM)), 3)
                    if spare < tight.get(name, (np.inf,))[0]:
                        tight[name] = spare, at.round(2).tolist()
            if tight:
                row['beads'] = row['touches'] = [{'at': tight[REFUSE_BY][1]} | {k: v[0] for k, v in tight.items()}]
            out.append(row)
            continue
        for whole, top, its in [] if behind else _holders(closed, centres, se, body, x, y, axis):
            middle = top.mean(0)
            shared = next((b for at, b in seen if np.linalg.norm(at - middle) < SAME_MM), None)
            if shared is None:
                rest = _others(formed, whole, its)
                rest = rest[np.argsort(np.linalg.norm(rest - middle, axis=1))]      # the nearest first: it stops sooner
                shared = {'at': middle.round(2).tolist()}
                for name, (tip, wide) in TOOLS.items():
                    shared[name] = round(float(_tool_room(rest, top, dirs, tip / 2, (wide - tip) / 2 / LONG_MM,
                                                          REACH_MM, CAP_MM)), 3)
                seen.append((middle, shared))
                row['beads'].append(shared)
            row.setdefault('touches', []).append(shared)
        out.append(row)
    return out


def tightest(rows) -> str:
    """One line for the sheet: the least room a stone and a tool have."""
    if not rows:
        return ''
    a = min(rows, key=lambda r: r['stone_spare_mm'])
    said = [f"stone {a['stone']} has {a['stone_spare_mm']:.2f} mm to spare on its way in"]
    beads = [(b, r) for r in rows for b in r['beads']]
    for name in TOOLS if beads else ():
        b, r = min(beads, key=lambda p: p[0][name])
        said.append(f"the {name} {b[name]:.2f} mm at a claw or bead of stone {r['stone']}")
    return 'tightest: ' + ', '.join(said)


def close_calls(rows) -> list[str]:
    """A warning per stone whose claws or beads pass with under CLOSE_MM to spare, each with its place."""
    out = []
    for row in rows:
        tight = [b for b in row.get('touches', ()) if 0 <= b[REFUSE_BY] < CLOSE_MM]
        if tight:
            out.append(f"warning: stone {row['stone']}: under {CLOSE_MM:g} mm to spare for the {TOOLS[REFUSE_BY][0]:g} mm "
                       f"{REFUSE_BY} at " + ', '.join(f"{b['at']} ({b[REFUSE_BY]:.2f})" for b in tight)
                       + ': a setter should look')
    return out


def problems(metal: trimesh.Trimesh, stones, as_set: trimesh.Trimesh | None = None,
             rows: list[dict] | None = None) -> tuple[list[str], list[str]]:
    """(what no setter can do, what the piece says is done before a part is soldered on), each line naming its stone."""
    failing, notes = [], []
    for row in room(metal, stones, as_set) if rows is None else rows:
        said = []
        if back := row.get('behind'):
            if back['share'] < held.HELD_MIN or back['bare_deg'] > held.BARE_REFUSE_DEG:
                said.append(f"goes in from behind, and there nothing closes over its back: {back['share']:.0%} of the way round "
                            f"(at least {held.HELD_MIN:.0%}), {back['bare_deg']} degrees bare in one stretch")
        if row['stone_spare_mm'] < -TIP_MM:
            said.append(f"cannot be got into its seat from any side ({-row['stone_spare_mm']:.2f} mm short)")
        missed = [b for b in row.get('touches', ()) if b[REFUSE_BY] < 0]
        if missed:
            worst = min(missed, key=lambda b: b[REFUSE_BY])
            said.append(f"no {TOOLS[REFUSE_BY][0]:g} mm {REFUSE_BY} reaches {len(missed)} of {len(row['touches'])} claws "
                        f"or beads, one at {worst['at']} ({-worst[REFUSE_BY]:.2f} mm short)")
        if not said:
            continue
        line = f"stone {row['stone']} ({row['shape']} {row['size_mm']:g} mm) at {row['at']}: {'; '.join(said)}"
        if part := row['set_before']:
            notes.append(f'{line}. The piece says it is set before {part} is soldered on')
        else:
            failing.append(line)
    return failing, notes
