"""How a piece hangs on its wearer: where every free part comes to rest, which way its face then looks, what it touches
there, and whether a drop can swing. Statics on the finished solids, no physics engine.

    part = from_bail('pendant', metal, order.bail, rings_between=1)        # or Free(name, solid, pivot, ...)
    report = hang([part], fixed={'jump ring': ring, 'chain': links})       # report.lines(), report.failures

A free part turns about its pivot, the point where it bears on what holds it, until its centre of mass lies under that
point, one hinge axis at a time: `roll` about the wearer's front direction, `nod` about the horizontal across it. A part
that hangs from another (`Free.on`) pulls on it with its whole weight at its own pivot, which is exact for a free hinge.
Gravity does not decide which way a part faces round the vertical; the rings it hangs on do (`ring_turn`).

Not measured: friction, the body under the piece (a pendant resting on the chest), how a chain drapes under the load.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import trimesh

from cad import pendant_hang
from seats import trimesh_to_manifold

from .bail import Bail, bearing_point

MAX_ROLL_DEG = pendant_hang.MAX_TILT_DEG    # in the face plane
MAX_NOD_DEG = 10.0          # own choice: the face looks down or up; 1.5 % foreshortened at this angle
SWING_DEG = 20.0            # own choice: the least a drop swings each way before it clacks against metal
SWEEP_STEP_DEG = 2.0
CROSS_MM3 = pendant_hang.MAX_BLOCK_MM3      # more shared volume than this is one solid through another
TOUCH_MM = 0.05             # nearer than this is bearing on each other
AXES = ('roll', 'nod')


class HangError(ValueError):
    """The hanging question cannot be asked; the message names the step, the part and the number."""


@dataclass(frozen=True)
class Wear:
    """The wearer in the piece's own coordinates: which way is up and which way the face should look."""
    up: tuple = (0.0, 1.0, 0.0)
    front: tuple = (0.0, 0.0, 1.0)

    def basis(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(across, up, front), right-handed unit vectors."""
        up, front = _unit(self.up, 'Wear.up'), _unit(self.front, 'Wear.front')
        if abs(up @ front) > 1e-6:
            raise HangError(f'hanging.wear: front {self.front} is not square to up {self.up}')
        return np.cross(up, front), up, front


@dataclass(frozen=True, eq=False)
class Free:
    """One part that moves by its own weight, as delivered."""
    name: str
    solid: m3d.Manifold | trimesh.Trimesh       # everything rigid with it, soldered findings included
    pivot: tuple                                # the point it turns about, on what holds it
    on: str | None = None                       # the Free part it hangs from; None: from something fixed
    axes: tuple = AXES                          # the hinges its joint leaves free
    turn_deg: float = 0.0                       # round the vertical, as its rings seat it (ring_turn)
    swing_deg: float = 0.0                      # a drop: it must swing this far each way; 0: not asked


@dataclass(frozen=True)
class Rest:
    """Where one part comes to rest. Angles are from the delivered pose."""
    name: str
    roll_deg: float             # + : its foot moves to the wearer's +across side
    nod_deg: float              # + : its face looks down
    turn_deg: float             # round the vertical
    front_deg: float            # between its face at rest and the wearer's front
    faces: str                  # forward | sideways | down | up | back
    stops: tuple = ()           # (axis, degrees reached, what is in the way): the rest above cannot be reached
    swing: tuple = ()           # (axis, sign, degrees free, what stops it or '')


@dataclass(frozen=True)
class Report:
    parts: tuple
    crosses: tuple              # (part, other, mm3 shared) at rest
    touches: tuple              # (part, other) at rest
    failures: tuple
    moves: dict                 # part name -> 4x4, delivered pose to rest

    def lines(self) -> list[str]:
        out = []
        for r in self.parts:
            out.append(f'{r.name}: faces {r.faces}, {r.front_deg:.1f} deg off (roll {r.roll_deg:+.1f}, nod '
                       f'{r.nod_deg:+.1f}, turn {r.turn_deg:.0f})')
            out += [f'{r.name}: stops at {deg:+.1f} deg of {axis} against {what}' for axis, deg, what in r.stops]
            out += [f'{r.name}: swings {"+" if sign > 0 else "-"}{free:.0f} deg in {axis}'
                    + (f', then hits {what}' if what else ' or more') for axis, sign, free, what in r.swing]
        out += [f'crosses: {a} through {b}, {v:.3f} mm3' for a, b, v in self.crosses]
        out += [f'touches: {a} on {b}' for a, b in self.touches]
        return out + [f'FAIL {f}' for f in self.failures]


def ring_turn(opening_axis: str, rings_between: int) -> float:
    """Degrees the face turns round the vertical. The chain runs across the wearer (X), and each ring through a ring is
    a quarter turn on: a bail opening across (X) takes the chain itself or an even number of jump rings, an opening
    front to back (Z) an odd number. Anything else hangs edge on."""
    if opening_axis not in ('X', 'Z'):
        raise HangError(f'hanging.rings: the bail opening runs along {opening_axis!r}, not X or Z')
    if rings_between < 0:
        raise HangError(f'hanging.rings: {rings_between} jump rings between chain and bail')
    return 0.0 if (opening_axis == 'X') == (rings_between % 2 == 0) else 90.0


def from_bail(name: str, metal: trimesh.Trimesh, bail: Bail, rings_between: int, **more) -> Free:
    """A pendant on its cast bail: it turns about the wire that lies in the top of the opening."""
    top = bearing_point(metal, bail)
    return Free(name, metal, tuple(top - (0.0, bail.chain_mm / 2, 0.0)), turn_deg=ring_turn(bail.axis, rings_between),
                **more)


def hang(free: list[Free], fixed: dict | None = None, wear: Wear = Wear()) -> Report:
    """Rest every free part, holders before what hangs from them, then look at what meets what."""
    across, up, front = wear.basis()
    order = _holders_first(free)
    solids = {p.name: _manifold(p.solid, p.name) for p in order}
    still = {name: _manifold(s, name) for name, s in (fixed or {}).items()}
    if clash := sorted(set(solids) & set(still)):
        raise HangError(f'hanging.parts: {clash} are both free and fixed')
    mass = {name: (s.volume(), pendant_hang.centre_of_mass(s)) for name, s in solids.items()}
    loads = _loads(order, mass)
    moves: dict[str, np.ndarray] = {}
    rests, failures = [], []
    for part in order:
        holder = moves.get(part.on, np.eye(4))
        pivot = _apply(holder, part.pivot)
        turned = _about(up, part.turn_deg, pivot) @ holder
        angles = _angles(_apply(turned, loads[part.name]) - pivot, (across, up, front), part.axes, part.name)
        move, stops = turned, []
        others = _others(part, order, solids, still, moves)
        for axis, way in (('roll', front), ('nod', across)):
            reached, what = _sweep(solids, part, order, move, way, pivot, angles[axis], others)
            if what:
                stops.append((axis, reached, what))
            angles[axis] = reached
            move = _about(way, reached, pivot) @ move
        moves[part.name] = move
        rests.append(_rest(part, angles, move, (across, up, front), tuple(stops)))
    rests = [_swung(r, order, solids, still, moves, (across, front)) for r in rests]
    crosses, touches = _meetings(order, solids, still, moves)
    failures = _judge(order, rests, crosses)
    return Report(tuple(rests), crosses, touches, failures, moves)


# --- statics -------------------------------------------------------------------------------------------------

def _unit(v, what: str) -> np.ndarray:
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    if not n > 0:
        raise HangError(f'hanging.wear: {what} is {v.tolist()}')
    return v / n


def _manifold(solid, name: str) -> m3d.Manifold:
    out = solid if isinstance(solid, m3d.Manifold) else trimesh_to_manifold(solid)
    if not out.volume() > 0:
        raise HangError(f'hanging.solid: {name} has a volume of {out.volume():.4f} mm3, so it is not a closed solid')
    return out


def _holders_first(free: list[Free]) -> list[Free]:
    names = [p.name for p in free]
    if len(set(names)) != len(names):
        raise HangError(f'hanging.parts: the names repeat: {names}')
    for p in free:
        if p.on is not None and p.on not in names:
            raise HangError(f'hanging.parts: {p.name} hangs on {p.on!r}, which is not a free part')
        if unknown := set(p.axes) - set(AXES):
            raise HangError(f'hanging.parts: {p.name} has hinge axes {sorted(unknown)}, not {AXES}')
    done: list[Free] = []
    while len(done) < len(free):
        ready = [p for p in free if p not in done and (p.on is None or p.on in [q.name for q in done])]
        if not ready:
            raise HangError(f'hanging.parts: {[p.name for p in free if p not in done]} hang on each other in a ring')
        done += ready
    return done


def _loads(order: list[Free], mass: dict) -> dict[str, np.ndarray]:
    """Where each part's weight acts, its own and that of everything hanging from it (at their pivots)."""
    total = {name: m for name, (m, _) in mass.items()}
    moment = {name: m * c for name, (m, c) in mass.items()}
    for p in reversed(order):
        if p.on is not None:
            total[p.on] += total[p.name]
            moment[p.on] = moment[p.on] + total[p.name] * np.asarray(p.pivot, float)
    return {name: moment[name] / total[name] for name in total}


def _angles(d: np.ndarray, basis, axes: tuple, name: str) -> dict[str, float]:
    """Degrees of roll, then of nod, that bring the weight at `d` from the pivot under it, as far as the joint allows."""
    if np.linalg.norm(d) < 1e-6:
        raise HangError(f'hanging.rest: the pivot of {name} is its centre of mass, so it has no rest position')
    across, up, front = basis
    a, down, f = d @ across, -(d @ up), d @ front
    roll = -math.degrees(math.atan2(a, down)) if 'roll' in axes else 0.0
    height = math.hypot(a, down) if 'roll' in axes else down
    nod = math.degrees(math.atan2(f, height)) if 'nod' in axes else 0.0
    return {'roll': roll, 'nod': nod}


def _about(axis: np.ndarray, deg: float, point: np.ndarray) -> np.ndarray:
    m = trimesh.transformations.rotation_matrix(math.radians(deg), axis, point)
    return np.asarray(m, float)


def _apply(m: np.ndarray, p) -> np.ndarray:
    return m[:3, :3] @ np.asarray(p, float) + m[:3, 3]


def _moved(solid: m3d.Manifold, m: np.ndarray) -> m3d.Manifold:
    return solid.transform(m[:3, :4])


# --- collisions ----------------------------------------------------------------------------------------------

def _boxes_meet(a: m3d.Manifold, b: m3d.Manifold, pad: float) -> bool:
    x, y = np.reshape(a.bounding_box(), (2, 3)), np.reshape(b.bounding_box(), (2, 3))
    return bool((x[0] <= y[1] + pad).all() and (y[0] <= x[1] + pad).all())


def _shared(a: m3d.Manifold, b: m3d.Manifold) -> float:
    return (a ^ b).volume() if _boxes_meet(a, b, 0.0) else 0.0


def _subtree(part: Free, order: list[Free]) -> list[str]:
    names = [part.name]
    for p in order:
        if p.on in names and p.name not in names:
            names.append(p.name)
    return names


def _others(part: Free, order, solids, still, moves) -> dict[str, m3d.Manifold]:
    """What the part and its drops can run into while it turns: the fixed solids and the parts already at rest."""
    mine = _subtree(part, order)
    placed = {name: _moved(solids[name], m) for name, m in moves.items() if name not in mine}
    return {**still, **placed}


def _group(part: Free, order, solids, move: np.ndarray) -> m3d.Manifold:
    return m3d.Manifold.compose([_moved(solids[name], move) for name in _subtree(part, order)])


def _sweep(solids, part, order, move, axis, pivot, target: float, others: dict) -> tuple[float, str]:
    """Turn the part from `move` towards `target` degrees; (degrees reached, what stopped it or ''). What it already
    crosses before it moves does not stop it: that is reported as a crossing."""
    if abs(target) < 1e-9 or not others:
        return target, ''
    start = _group(part, order, solids, move)
    before = {name: _shared(start, o) for name, o in others.items()}
    reached = 0.0
    for step in np.linspace(0.0, target, math.ceil(abs(target) / SWEEP_STEP_DEG) + 1)[1:]:
        now = _group(part, order, solids, _about(axis, float(step), pivot) @ move)
        for name, other in others.items():
            if _shared(now, other) > before[name] + CROSS_MM3:
                return float(reached), name
        reached = float(step)
    return float(target), ''


def _swung(rest: Rest, order, solids, still, moves, axes) -> Rest:
    """How far a drop turns each way from rest, up to the degrees it was asked for."""
    part = next(p for p in order if p.name == rest.name)
    if part.swing_deg <= 0:
        return rest
    across, front = axes
    pivot = _apply(moves.get(part.on, np.eye(4)), part.pivot)
    others = _others(part, order, solids, still, moves)
    swing = []
    for axis, way in (('roll', front), ('nod', across)):
        for sign in (1, -1):
            if axis in part.axes:
                reached, what = _sweep(solids, part, order, moves[part.name], way, pivot, sign * part.swing_deg, others)
                swing.append((axis, sign, abs(reached), what))
    return Rest(**{**rest.__dict__, 'swing': tuple(swing)})


def _meetings(order, solids, still, moves) -> tuple[tuple, tuple]:
    """(crossings, touches) at rest, every free part against every other part."""
    placed = {p.name: _moved(solids[p.name], moves[p.name]) for p in order}
    everything = {**still, **placed}
    crosses, touches, seen = [], [], set()
    for name, solid in placed.items():
        for other, o in everything.items():
            if other == name or (other, name) in seen:
                continue
            seen.add((name, other))
            volume = _shared(solid, o)
            if volume > CROSS_MM3:
                crosses.append((name, other, round(volume, 4)))
            elif _boxes_meet(solid, o, TOUCH_MM) and solid.min_gap(o, 2 * TOUCH_MM) < TOUCH_MM:
                touches.append((name, other))
    return tuple(crosses), tuple(touches)


# --- reading the result --------------------------------------------------------------------------------------

def _faces(normal: np.ndarray, basis) -> str:
    _, up, front = basis
    if normal @ up < -0.707:
        return 'down'
    if normal @ up > 0.707:
        return 'up'
    ahead = normal @ front
    return 'forward' if ahead > 0.707 else 'back' if ahead < -0.707 else 'sideways'


def _rest(part: Free, angles: dict, move: np.ndarray, basis, stops: tuple) -> Rest:
    front = basis[2]
    normal = move[:3, :3] @ front
    off = math.degrees(math.acos(float(np.clip(normal @ front, -1, 1))))
    return Rest(part.name, round(angles['roll'], 2), round(angles['nod'], 2), part.turn_deg, round(off, 2),
                _faces(normal, basis), stops)


def _judge(order, rests, crosses) -> tuple:
    bad = []
    for r in rests:
        if r.faces != 'forward':
            bad.append(f'hanging.faces: {r.name} faces {r.faces}, {r.front_deg:.1f} deg off the front')
        if abs(r.roll_deg) > MAX_ROLL_DEG:
            bad.append(f'hanging.roll: {r.name} comes to rest {r.roll_deg:+.1f} deg rolled, limit {MAX_ROLL_DEG}')
        if abs(r.nod_deg) > MAX_NOD_DEG:
            way = 'down' if r.nod_deg > 0 else 'up'
            bad.append(f'hanging.nod: {r.name} looks {abs(r.nod_deg):.1f} deg {way}, limit {MAX_NOD_DEG}')
        need = next(p for p in order if p.name == r.name).swing_deg
        for axis, sign, free, what in r.swing:
            if free < min(need, SWING_DEG) - 1e-9 and what:
                bad.append(f'hanging.swing: {r.name} swings only {free:.0f} deg in {axis} ({sign:+d}) before it hits '
                           f'{what}, needs {min(need, SWING_DEG):.0f}')
    bad += [f'hanging.cross: {a} stands {v:.3f} mm3 through {b} at rest' for a, b, v in crosses]
    return tuple(bad)
