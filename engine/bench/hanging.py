"""How a piece hangs on its wearer: where every free part comes to rest, which way its face then looks, what it touches
there, and whether a drop can swing. Statics on the finished solids, no physics engine.

    part = from_bail('pendant', metal, order.bail, rings_between=1)        # or Free(name, solid, pivot, ...)
    report = hang([part], fixed={'jump ring': ring, 'chain': links})       # report.lines(), report.failures

A free part turns about its pivot, the point where it bears on what holds it, until its centre of mass lies under that
point, one hinge axis at a time: `roll` about the wearer's front direction, then `nod` about the horizontal across it.
An axis its joint does not leave free is taken from its holder. A part that hangs from another (`Free.on`) pulls on it
with its whole weight at its own pivot; along a locked axis, at its centre of mass. Gravity does not decide which way a
part faces round the vertical; the rings it hangs on do (`ring_turn`). All angles are from the delivered pose.

Not measured: friction, the body under the piece (a pendant resting on the chest), how a chain drapes under the load.
The sweeps turn a part and see what it hits, in steps of at most SWEEP_STEP_MM at its far end: not the turn round the
vertical, not free parts that have not come to rest yet, and drops move rigidly with the part that is being turned.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import manifold3d as m3d
import numpy as np
import trimesh

from cad import pendant_hang
from seats import trimesh_to_manifold

from .bail import Bail, bearing_point, check_bail

MAX_ROLL_DEG = pendant_hang.MAX_TILT_DEG    # in the face plane
MAX_NOD_DEG = 10.0          # own choice: the face looks down or up; 1.5 % foreshortened at this angle
SWING_DEG = 20.0            # own choice: the least a drop swings each way before it clacks against metal
SWEEP_STEP_DEG = 2.0
SWEEP_STEP_MM = 0.2         # the far end of a part moves no more than this between two looks
PIVOT_REACH_MM = 1.5        # a bearing point lies on the part's metal, or a chain's radius from it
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
    turn_deg: float = 0.0                       # round the vertical, as its rings seat it on its holder (ring_turn)
    swing_deg: float = 0.0                      # a drop: it must swing this far each way (SWING_DEG); 0: not asked
    density: float = 1.0                        # against the other parts': 1 for one alloy throughout, stones ignored
    reach_mm: float = PIVOT_REACH_MM            # how far the pivot may lie from the part: more for a bangle on a wrist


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
    """A pendant on its cast bail: it turns about the wire that lies in the top of the opening. Refused when the opening
    is not closed or the wire does not pass it (bench.bail); how it then tips is measured here."""
    if bad := [f for f in check_bail(metal, bail) if f.startswith(('pendant.bail', 'pendant.chain'))]:
        raise HangError(f'hanging.bail: {name}: {"; ".join(bad)}')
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
    for part in order:
        _check_pivot(part, solids[part.name])
    loads = _loads(order, solids, wear.basis())
    moves: dict[str, np.ndarray] = {}
    rests: dict[str, Rest] = {}
    for part in order:
        moves[part.name], rests[part.name] = _settle(part, order, solids, still, moves, rests, loads, wear.basis())
    swung = [_swung(rests[p.name], order, solids, still, moves, (across, front)) for p in order]
    crosses, touches = _meetings(order, solids, still, moves)
    return Report(tuple(swung), crosses, touches, _judge(order, swung, crosses), moves)


def _settle(part: Free, order, solids, still, moves, rests, loads, basis) -> tuple[np.ndarray, Rest]:
    """One part at rest: carried to where its holder took its pivot, turned as its rings seat it, then rolled and then
    nodded as far as it can get, the nod worked out from the roll that was reached."""
    across, up, front = basis
    holder = rests.get(part.on)
    pivot = _apply(moves.get(part.on, np.eye(4)), part.pivot)
    turn = part.turn_deg + (holder.turn_deg if holder else 0.0)
    move = _about(up, turn, pivot) @ _shift(pivot - np.asarray(part.pivot, float))
    d = _apply(move, loads[part.name]) - pivot
    others = _others(part, order, solids, still, moves)
    angles, stops = {}, []
    for axis, way in (('roll', front), ('nod', across)):
        if axis in part.axes:
            target = _angle(d, basis, axis, part.name)
            angles[axis], what = _sweep(solids, part, order, moves, move, way, pivot, target, others)
            if what:
                stops.append((axis, angles[axis], what))
        else:
            angles[axis] = getattr(holder, f'{axis}_deg') if holder else 0.0
        turned = _about(way, angles[axis], pivot)
        move, d = turned @ move, turned[:3, :3] @ d
    return move, _rest(part.name, angles, turn, move, basis, tuple(stops))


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


def _check_pivot(part: Free, solid: m3d.Manifold) -> None:
    mark = m3d.Manifold.sphere(0.01, 8).translate([float(v) for v in part.pivot])
    if not _boxes_meet(mark, solid, part.reach_mm) or solid.min_gap(mark, part.reach_mm + 0.01) > part.reach_mm:
        raise HangError(f'hanging.pivot: the pivot {np.round(part.pivot, 2).tolist()} of {part.name} is more than '
                        f'{part.reach_mm} mm from its metal')


def _loads(order: list[Free], solids: dict, basis) -> dict[str, np.ndarray]:
    """Where each part's weight acts, its own and that of everything hanging from it: at their pivots, and along an axis
    the joint locks, at their own centres of mass."""
    across, up, front = basis
    total = {p.name: p.density * solids[p.name].volume() for p in order}
    moment = {p.name: total[p.name] * pendant_hang.centre_of_mass(solids[p.name]) for p in order}
    for p in reversed(order):
        if p.on is None:
            continue
        pivot = np.asarray(p.pivot, float)
        off = moment[p.name] / total[p.name] - pivot
        locked = [axis for axis in AXES if axis not in p.axes]
        at = pivot + sum((off @ v) * v for v, keep in ((across, 'roll' in locked), (up, bool(locked)),
                                                       (front, 'nod' in locked)) if keep)
        total[p.on] += total[p.name]
        moment[p.on] = moment[p.on] + total[p.name] * at
    return {name: moment[name] / total[name] for name in total}


def _angle(d: np.ndarray, basis, axis: str, name: str) -> float:
    """Degrees about one axis that bring the weight at `d` from the pivot under it."""
    if np.linalg.norm(d) < 1e-6:
        raise HangError(f'hanging.rest: the pivot of {name} is its centre of mass, so it has no rest position')
    across, up, front = basis
    side, down = d @ (across if axis == 'roll' else front), -(d @ up)
    return math.degrees(math.atan2(side, down)) * (-1 if axis == 'roll' else 1)


def _shift(by: np.ndarray) -> np.ndarray:
    m = np.eye(4)
    m[:3, 3] = by
    return m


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


def _group(part: Free, order, solids, moves: dict, base: np.ndarray, turned: np.ndarray) -> m3d.Manifold:
    """The part and its drops, each where it rests (the part's `base` until then), turned together."""
    return m3d.Manifold.compose([_moved(solids[n], turned @ (base if n == part.name else moves.get(n, base)))
                                 for n in _subtree(part, order)])


def _step_deg(group: m3d.Manifold, pivot: np.ndarray) -> float:
    lo, hi = np.reshape(group.bounding_box(), (2, 3))
    far = float(np.linalg.norm(np.maximum(np.abs(lo - pivot), np.abs(hi - pivot))))
    return min(SWEEP_STEP_DEG, math.degrees(SWEEP_STEP_MM / far))


def _sweep(solids, part, order, moves, base, axis, pivot, target: float, others: dict) -> tuple[float, str]:
    """Turn the part from `base` towards `target` degrees; (degrees reached, what stopped it or ''). What it already
    crosses before it moves does not stop it: that is reported as a crossing."""
    if abs(target) < 1e-9 or not others:
        return target, ''
    start = _group(part, order, solids, moves, base, np.eye(4))
    before = {name: _shared(start, o) for name, o in others.items()}
    reached = 0.0
    for step in np.linspace(0.0, target, math.ceil(abs(target) / _step_deg(start, pivot)) + 1)[1:]:
        now = _group(part, order, solids, moves, base, _about(axis, float(step), pivot))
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
                reached, what = _sweep(solids, part, order, moves, moves[part.name], way, pivot, sign * part.swing_deg,
                                       others)
                swing.append((axis, sign, abs(reached), what))
    return replace(rest, swing=tuple(swing))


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


def _rest(name: str, angles: dict, turn: float, move: np.ndarray, basis, stops: tuple) -> Rest:
    front = basis[2]
    normal = move[:3, :3] @ front
    off = math.degrees(math.acos(float(np.clip(normal @ front, -1, 1))))
    return Rest(name, round(angles['roll'], 2), round(angles['nod'], 2), turn, round(off, 2),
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
            if what and free < need - 1e-9:
                bad.append(f'hanging.swing: {r.name} swings only {free:.0f} deg in {axis} ({sign:+d}) before it hits '
                           f'{what}, needs {need:.0f}')
    bad += [f'hanging.cross: {a} stands {v:.3f} mm3 through {b} at rest' for a, b, v in crosses]
    return tuple(bad)
