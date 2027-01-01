"""Does what opens, closes or moves really do so? Answered from the metal, never from a word in the order.

    failing, notes = closures.check(sent, order, assembly, findings, castings)     # checklist.sign_off calls it
    lines = closures.sheet(order, assembly)                                        # what the workshop's sheet must say

`sent` is the written casting(s); assembly (cad.bracelets.model.Piece) names the bodies; findings the bought parts.
One way of declaring: model.Piece.closures (Closure) and model.Piece.pins (Pin). Every closure answers four things:

    1 keeps it shut   a bite measured along the way the catch gives, a thread, friction, a pin that stops the opening
    2 opens           nothing solid stands in the path, over the whole travel; the finger reaches what it presses
    3 goes together   every pin has a straight way in, threaded loops are cast together, nothing that moves is one
                      solid with what it moves against; every name a hinge says is taken out is a body that comes out
    4 spring          room to bend, and 1.5 x t x travel / length2 under the yield of the state it is delivered in

Answered without a declaration, from the bodies' own shape: pins and rivets (way in, a peened head), ear posts (the
back goes on; a screw thread's hand is read off the post), bought clasps and jump rings. A built clasp, a lever and a
catch cannot be guessed. While REFUSE_UNDECLARED is off, a missing declaration is a remark (the lead's ruling, until
the table of stored pieces is seen); what is measured and fails is refused either way.
Brooch pins and catches are bench.pin_catch's; hinge swings bench.hinge's.

Limits:
    spring strain     yield of the DECLARED state / E 85 GPa (E as joints/box_clasp had it; no source row). 18k yellow,
                      karat_min_dimensions.csv ys.18k.corti.gb, confidence L, column assignment unverified: as cast 90
                      MPa (its annealed figure), cold worked 300, cast and age hardened 360 (the low end). Hardened
                      only in 18k yellow or rose. 21k/22k as cast or cold worked, times ratio.strength. No state: as cast.
    wear              over 0.25 % is a remark (lead's ruling)
    0.1 mm bite       left after filing and polishing (CD-050: polishing takes about 0.1)
    peened head       the designers' rivet (joints.base: bore + 0.6 across, 0.5 high)
    finger            our judgement, no source: a nail's edge 1.2 across reaches what is pressed
    thread play       our judgement, no source: 0.015 mm a side at least (cad.earring_hoop's seat has 0.02)
    ear back          knowledge/decisions earring: a friction back about 5 mm across; 2 mm of post left to the lobe
                      (our judgement, no source: more room needed is said, not refused)
"""
from __future__ import annotations

import dataclasses
import math
import re
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import trimesh

import seats
from joints.base import Motion, HEAD_T, RIVET_HEAD_OVER, rotation_about
from joints.catches import spring_limit
from joints.check import _threaded, escape_offset

TOUCH_MM3 = 1e-3            # overlap that is a rounding error
WEAR = 0.0025
MIN_BITE = 0.1
BENT = 0.02                 # mm off a straight line: less is the mesh
CAST_SLIT = 0.2             # a narrower slit casts shut (lead's ruling, no source row)
GIVE_STEP, FAR_GIVE = 0.02, 3.0
REFUSE_UNDECLARED = False   # the one switch: True once the lead has seen the table of stored pieces
ENGAGE_PLAY = 0.02          # facets on a designed bite
PEEN_WIDER = RIVET_HEAD_OVER + 0.21 + 0.05      # over the pin: the bore's play and the head's bearing
PEEN_HIGH = HEAD_T + 0.05
NAIL_MM = 1.2
THREAD_PLAY = 0.015
NUT_MM, LOBE_LEFT = 5.0, 2.0
STEP = 0.15                 # mm along a slide, under the thinnest wall of any joint
NEAR_SHUT = 4.0             # mm of a turn's farthest metal that is stepped finely
DEG = 3.0
HOW = ('declare it: model.Piece.closures=[bench.closures.Closure(name, moves=(part,), path=(joints.base.Motion(...),), '
       "holds='undercut', catch=((x, y, z), (x, y, z)), spring=Spring(body, bend=(x, y, z), state='hardened', "
       "steps=('solder', 'harden', 'polish'), size=(length, thick)))], pins=[Pin(name, way=(x, y, z))]")
TIE_NOTE = 'tie bar: bought clip, fit not measured: try it before setting stones'
NEEDS = re.compile(r'clasp|tongue|latch|lever|omega|catch|toggle|locket|\blid\b|safety|swivel')


@dataclass(frozen=True)
class Spring:
    """The leaf that bends. root, tip: two points on its middle line (mm); bend: the way it is pressed, which is the way
    it lets the catch go. state: 'cast' (the same as none) | 'cold worked' | 'hardened'. steps: the workshop's steps in
    order, ('solder', 'harden', 'polish'). size: (length, thickness) where the leaf is no straight one to measure."""
    body: str
    root: tuple = ()
    tip: tuple = ()
    bend: tuple = ()
    state: str = ''
    steps: tuple = ()
    size: tuple = ()


@dataclass(frozen=True)
class Thread:
    male: str
    female: str | None          # None: the mate is bought and not modelled
    pitch: float
    origin: tuple
    axis: tuple                 # from the male's root towards its free end


@dataclass(frozen=True)
class Fitting:
    """A bought catch in a seat of the piece. It holds by its maker's spring, which is not ours to measure; what is ours
    is the seat. body: the fitting's name among the bought bodies; kind: what is bought; size: the trade's (mm), which the
    body as modelled must have; metal: as ordered ('18k yellow gold'); way: the way it comes out of its seat."""
    body: str
    kind: str
    size: tuple
    metal: str
    way: tuple


@dataclass(frozen=True)
class Closure:
    name: str                   # 'clasp', 'hinge', 'lever back': the word a refusal uses
    moves: tuple                # names of the bodies that move to open
    path: tuple = ()            # joints.Motion, one after another, 0 = shut
    pressed: tuple = ()         # (name, solid) while the finger presses or the spring is bent
    holds: str = ''             # 'undercut' | 'thread' | 'friction' | 'pin' | 'bought' (the finding's own spring)
    spring: Spring | None = None
    thread: Thread | None = None
    touch: tuple = ()           # ((x, y, z), way out of the piece from there): where the finger presses
    catch: tuple = ()           # (low, high) of a box round the springy bit of the moving metal
    filed: float = 0.0          # mm the bench takes off the catch as cast
    pin: tuple = ()             # (a pin's name, the way it is drawn out): with it in the piece does not open
    free: tuple = ()            # pairs of linked links left free, (name, name): a shut ring opens only while they bend
    pose: tuple = ()            # (name, 4x4 rigid) for a body written elsewhere than it sits shut (a flat line): put there
                                # while this closure is read, never written. Everything else here is said in that shut shape
    fitting: Fitting | None = None  # holds='bought' with a catch of its own that is seated in the piece


@dataclass(frozen=True)
class Pin:
    """A pin that is put in at the bench. way: along the pin, the way it comes OUT. formed: the end that is made after
    it is in ('out' or 'in' end of the way), else ''."""
    name: str
    way: tuple
    formed: str = ''
    with_open: str = ''         # a closure's name: the pin is put in while that one is open
    cement: str = ''            # the bought body it is set into with wet cement: its way in is into that one
    ends: tuple = ()            # loose bodies riveted over or screwed on the pin's ends, after it is in: they keep it


# ------------------------------------------------------------------------------------------------------- the bodies

def _words(name: str) -> str:
    return name.lower().replace('_', ' ')


def _meet(a: m3d.Manifold, b: m3d.Manifold) -> float:
    return abs((a ^ b).volume())


def _sum(solids) -> m3d.Manifold:
    solids = list(solids)
    return m3d.Manifold.compose(solids) if solids else m3d.Manifold()


def _points(solid: m3d.Manifold) -> np.ndarray:
    return np.asarray(solid.to_mesh().vert_properties)[:, :3]


def _unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def to_plain(c) -> dict:
    """A Closure or a Pin as numbers and names (jeweller/handover.py); pressed meshes cross beside it."""
    return {f.name: (dataclasses.asdict(v) if dataclasses.is_dataclass(v)
                     else [dataclasses.asdict(m) for m in v] if f.name == 'path'
                     else [n for n, _ in v] if f.name == 'pressed' else v)
            for f in dataclasses.fields(c) for v in [getattr(c, f.name)]}


def _numbers(x):
    """Nested lists of numbers back into tuples; anything else stops the build from being read."""
    if isinstance(x, (list, tuple)):
        return tuple(_numbers(v) for v in x)
    x = float(x)
    if not math.isfinite(x):
        raise ValueError('a closure with a number that is none')
    return x


def pin_from(row: dict) -> Pin:
    return Pin(str(row['name']), _numbers(row['way']), str(row['formed']), str(row.get('with_open', '')),
               str(row.get('cement', '')), tuple(map(str, row.get('ends', ()))))


def closure_from(row: dict, pressed: list) -> Closure:
    spring, thread, pin = row['spring'], row['thread'], row['pin']
    if spring is not None:
        spring = Spring(str(spring['body']), *(_numbers(spring[k]) for k in ('root', 'tip', 'bend')), str(spring['state']),
                        tuple(map(str, spring['steps'])), _numbers(spring['size']))
    if thread is not None:
        female = thread['female']
        thread = Thread(str(thread['male']), None if female is None else str(female), float(thread['pitch']),
                        _numbers(thread['origin']), _numbers(thread['axis']))
    path = tuple(Motion(str(m['kind']), _numbers(m['axis']), float(m['lo']), float(m['hi']), _numbers(m['origin']))
                 for m in row['path'])
    fitting = row.get('fitting')
    if fitting is not None:
        fitting = Fitting(str(fitting['body']), str(fitting['kind']), _numbers(fitting['size']), str(fitting['metal']),
                          _numbers(fitting['way']))
    return Closure(str(row['name']), tuple(map(str, row['moves'])), path, tuple(zip(map(str, row['pressed']), pressed)),
                   str(row['holds']), spring, thread, _numbers(row['touch']), _numbers(row['catch']), float(row['filed']),
                   (str(pin[0]), _numbers(pin[1])) if pin else (),
                   tuple((str(a), str(b)) for a, b in row.get('free', ())),
                   tuple((str(n), _numbers(m)) for n, m in row.get('pose', ())), fitting)


def _bodies(metal, assembly, findings) -> tuple[dict, dict]:
    """(cast, bought): name -> Manifold."""
    bought = {n: seats.trimesh_to_manifold(m) for n, m in findings}
    if assembly is None:
        shells = seats.trimesh_to_manifold(metal).decompose()
        return {f'casting {i}': s for i, s in enumerate(shells, 1)}, bought
    for n, m in assembly.hardware:
        if not any(_same(m, other) for other in bought.values()):
            bought[n] = m
        else:                               # one body under two names (hardware and finding): the assembly's counts
            bought = {k: v for k, v in bought.items() if not _same(m, v)} | {n: m}
    return dict(assembly.parts), bought


def _same(a: m3d.Manifold, b: m3d.Manifold) -> bool:
    return bool(np.allclose(a.bounding_box(), b.bounding_box(), atol=0.02)
                and abs(a.volume() - b.volume()) <= 0.01 * max(a.volume(), 1e-9))


# ------------------------------------------------------------------------------------------------------------- pins

def _slides_out(pin: m3d.Manifold, way: np.ndarray, rest: m3d.Manifold) -> float | None:
    """None when `pin` leaves along `way` touching nothing, else how far it got."""
    along = _points(pin) @ way
    box = np.reshape(rest.bounding_box(), (2, 3))
    far = float(max(box[0] @ way, box[1] @ way, along.max()) - along.min()) + 0.5 if not rest.is_empty() else 1.0
    for t in np.arange(0.0, far + STEP, STEP):
        if _meet(rest, pin.translate((way * t).tolist())) > TOUCH_MM3:
            return float(t)
    return None


def _axis(solid: m3d.Manifold) -> np.ndarray:
    """The axis of a turned part. From the faces' normals, by area: the two directions across a solid of revolution
    weigh the same, the axis is the odd one. Exact on the mesh: a spread of sampled points is degrees off on a stubby one."""
    mesh = seats.manifold_to_trimesh(solid)
    normals = np.asarray(mesh.face_normals)
    w, v = np.linalg.eigh((normals * np.asarray(mesh.area_faces)[:, None]).T @ normals)      # ascending
    return v[:, 0] if w[1] - w[0] > w[2] - w[1] else v[:, 2]


def _head(pin: m3d.Manifold, way: np.ndarray) -> tuple[float, float, float]:
    """(pin diameter, head diameter, head height) at the end of the pin towards `way`."""
    mesh = seats.manifold_to_trimesh(pin)
    pts, faces = trimesh.sample.sample_surface(mesh, 20_000, seed=0)
    t = np.asarray(pts) @ way
    centre = (pts - np.outer(t, way)).mean(0)
    r = np.linalg.norm(pts - np.outer(t, way) - centre, axis=1)
    side = np.abs(np.asarray(mesh.face_normals)[faces] @ way) < 0.3
    pin_r = float(np.median(r[side]))                       # by area: the shank is most of a pin's side
    edges = np.arange(t.max(), t.min() - 0.05, -0.05)
    high = 0.0
    for low in edges[1:]:
        here = r[(t >= low) & (t <= low + 0.05)]
        if not len(here):
            continue
        if here.max() > pin_r + 0.04:
            high = float(t.max() - low)
        elif high or t.max() - low > 2.0:       # a rounded tip is narrower than the wire before the head begins
            break
    wide = r[t >= t.max() - max(high, 0.05)]
    return 2 * pin_r, 2 * float(wide.max()), high


def _wire(pin: m3d.Manifold, way: np.ndarray) -> m3d.Manifold | None:
    """The pin before either end was peened; None when an end is too big to have been peened from its own wire."""
    bare = pin
    for end in (way, -way):
        d, wide, high = _head(pin, end)
        if wide > d + PEEN_WIDER or high > PEEN_HIGH:
            return None
        if high:
            bare = bare.trim_by_plane((-end).tolist(), -(float((_points(pin) @ end).max()) - high - 0.01))
    return bare


def _bend(pin: m3d.Manifold, way: np.ndarray) -> tuple[float, float]:
    """(how far the pin's middle line leaves a straight one, the wire's thickness), heads left out."""
    side = _unit(np.cross(way, [1.0, 0, 0] if abs(way[0]) < 0.9 else [0, 1.0, 0]))
    frame = np.column_stack([side, np.cross(way, side), way])
    local = pin.transform(np.column_stack([frame.T, np.zeros(3)]))         # the pin's chord along Z
    z0, z1 = local.bounding_box()[2], local.bounding_box()[5]
    at, mids, thick, broad = [], [], [], []
    for z in np.linspace(z0, z1, 15)[1:-1]:
        box = local.slice(float(z)).bounds()
        at.append(z)
        mids.append(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2))
        thick.append(min(box[2] - box[0], box[3] - box[1]))
        broad.append(max(box[2] - box[0], box[3] - box[1]))
    d = float(np.median(thick))                                             # most of a pin's length is wire
    # the wire's own slices: no head, collar or lug in them, and no turned-down or slotted end
    wire = (np.array(broad) <= d + 0.05) & (np.array(thick) >= d - 0.05)
    at, mids = np.array(at)[wire], np.array(mids)[wire]
    if len(at) < 4:
        return 0.0, d
    line = np.column_stack([at, np.ones_like(at)])
    off = mids - line @ np.linalg.lstsq(line, mids, rcond=None)[0]          # a tilted axis is not a bend
    return float(np.ptp(off, axis=0).max()), d


def _turns_out(pin: m3d.Manifold, way: np.ndarray, rest: m3d.Manifold, ends) -> int:
    """The turn about its own axis after which the pin draws straight out, as a bayonet's does; 0 when there is none."""
    side = _unit(np.cross(way, [1.0, 0, 0] if abs(way[0]) < 0.9 else [0, 1.0, 0]))
    frame = np.column_stack([side, np.cross(way, side), way])
    local = pin.transform(np.column_stack([frame.T, np.zeros(3)]))
    z0, z1 = local.bounding_box()[2], local.bounding_box()[5]
    boxes = [local.slice(float(z)).bounds() for z in np.linspace(z0, z1, 15)[1:-1]]
    middle = frame @ [*np.median([((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for b in boxes], axis=0), 0.0]
    K = np.array([[0, -way[2], way[1]], [way[2], 0, -way[0]], [-way[1], way[0], 0]])
    for sense in (1, -1):
        for turn in range(15, 181, 15):
            a = math.radians(sense * turn)
            R = np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K
            turned = pin.transform(np.column_stack([R, middle - R @ middle]))
            if _meet(rest, turned) > TOUCH_MM3:
                break                              # it cannot be turned further this way
            if any(_slides_out(turned, out, rest) is None for out in ends):
                return turn
    return 0


def _placed(solid: m3d.Manifold, matrix) -> m3d.Manifold:
    return solid.transform(np.asarray(matrix, float)[:3])


def _posed(c: Closure, bodies: dict) -> tuple[dict, str]:
    """(the bodies as they sit with `c` shut, why its pose cannot be taken)."""
    out = dict(bodies)
    for n, matrix in c.pose:
        if n not in bodies:
            return bodies, f'{c.name}: its pose moves {n}, and there is no such body'
        m = np.asarray(matrix, float)
        if not (m.shape == (4, 4) and np.allclose(m[3], [0, 0, 0, 1]) and np.allclose(m[:3, :3] @ m[:3, :3].T, np.eye(3), atol=1e-6)
                and np.linalg.det(m[:3, :3]) > 0):
            return bodies, f'{c.name}: the pose of {n} is no rigid motion: it may only move and turn, never scale or mirror'
        out[n] = _placed(bodies[n], m)
    for n, _ in c.pose:
        if met := next((k for k, v in out.items() if k != n and _meet(out[n], v) > TOUCH_MM3), None):
            return bodies, f'{c.name}: posed shut, {n} runs into {met} ({_meet(out[n], out[met]):.3f} mm3)'
    return out, ''


def _opened(c: Closure, bodies: dict) -> dict:
    """The bodies with `c` open: what it moves taken to the end of its path, pressed as it is while opening."""
    bodies = _posed(c, bodies)[0]
    matrices = dict(c.pose)
    pressed = {n: _placed(s, matrices[n]) if n in matrices else s for n, s in c.pressed}
    out = dict(bodies)
    for n in c.moves:
        solid = pressed.get(n, bodies[n])
        for motion in c.path:
            solid = solid.transform(motion.matrix(float(motion.hi)))
        out[n] = solid
    return out


def _pin_state(name: str, declared: Pin | None, bodies: dict, cast: dict, closures: tuple, screwed: set):
    """(what the pin goes into, why that state may not be claimed): the piece as it is when the pin is put in."""
    there = bodies
    if declared and declared.with_open:
        c = next((c for c in closures if c.name == declared.with_open and c.path and set(c.moves) <= set(bodies)), None)
        if c is None:
            return None, f'{name}: said to go in with "{declared.with_open}" open and no closure of that name opens'
        there = _opened(c, bodies)
    if declared and declared.cement:
        clasps = {n for c in closures for n in (*c.moves, *c.pin[:1])}
        if name in clasps or 'clasp' in _words(name):
            return None, f'{name}: it carries a clasp: cement may not hold it'
        if name in cast or declared.cement in cast or declared.cement not in bodies:
            return None, f'{name}: only a bought part is set in cement, into a bought part; "{declared.cement}" or the pin is not'
        return there[declared.cement], ''
    later = set(declared.ends) if declared else set()             # they go on after the pin is in
    return _sum(v for k, v in there.items() if k != name and k not in screwed and k not in later), ''


def _left_free(c: Closure, bodies: dict, links) -> tuple[dict, str]:
    """The bodies without the pairs of links left free, or why a pair may not be."""
    linked = {frozenset(pair) for pair in links}
    out = dict(bodies)
    for a, b in c.free:
        named = [n for n in (a, b) if re.search('clasp|tongue|box|safety', _words(n))
                 or (c.spring and n == c.spring.body)]
        if frozenset((a, b)) not in linked or a not in bodies or b not in bodies or named:
            return bodies, f'{c.name}: {a} and {b} cannot be left free: only two links of the line that are linked'
        out.pop(a, None)
        out.pop(b, None)
    return out, ''


def _pin_failures(name: str, pin: m3d.Manifold, declared: Pin | None, rest: m3d.Manifold, threaded: bool = False) -> tuple[list[str], list[str]]:
    said = f'{name}: '                  # measured, so refused whether or not anything is declared
    if _meet(rest, pin) > TOUCH_MM3:
        return [f'{said}it cannot be put in: the pin is one solid with what it turns in ({_meet(rest, pin):.3f} mm3 of it '
                'lie in the metal)'], []
    way = _unit(declared.way) if declared else _axis(pin)
    bend, d = _bend(pin, way)
    if not threaded and BENT <= bend <= d / 2:     # a thread's turns are no bend             # more than that is a formed part, which the way in below judges
        return [f'{name}: drawn bent {bend:.2f} mm: a pin is straight stock. Draw it and every bore it passes on one straight '
                'line'], []
    ends = (way, -way)
    formed = declared.formed if declared else ''
    if not formed:
        for out in ((way,) if declared else ends):
            if _slides_out(pin, out, rest) is None:
                return [], [f'{name}: has a straight way in']
    if not formed and (turn := _turns_out(pin, way, rest, (way,) if declared else ends)):
        return [], [f'{name}: has a way in: turned {turn}° it draws straight out, as a bayonet; what locks it at the delivered '
                    'turn is not measured']
    # a declared pin goes in as cast unless it says which end is made afterwards; an undeclared one is a modelled rivet,
    # drawn as it ends up, so either head may be the peened one
    tries = [{'out': way, 'in': -way}[formed]] if formed else [] if declared else list(ends)
    why = [] if tries else ['say which end is made after it is in (Pin.formed), if one is']
    for end in tries:                       # that end is made after the pin is in: it went in with that end first
        d, wide, high = _head(pin, end)
        if wide > d + PEEN_WIDER or high > PEEN_HIGH:
            why.append(f'the end {wide:.2f} mm across and {high:.2f} high cannot be peened from a {d:.2f} mm wire')
            continue
        top = float((_points(pin) @ end).max())
        bare = pin.trim_by_plane((-end).tolist(), -(top - high - 0.01)) if high else pin
        if _slides_out(bare, -end, rest) is None:
            return [], [f'{name}: put in, then its {wide:.2f} mm head is peened at the bench']
        why.append('with that head left to peen, the other end still does not pass')
    if not declared and (bare := _wire(pin, way)) is not None:      # a rivet drawn finished: both its heads are peened
        if any(_slides_out(bare, out, rest) is None for out in ends):
            return [], [f'{name}: a plain wire goes through, then both its heads are peened at the bench']
    return [f'{said}it cannot be put in: no straight way, either end first ({"; ".join(why) or "something stands in it"}). '
            'A ball or cap that is put on after is a body of its own, with its thread or joint declared'], []


# ------------------------------------------------------------------------------------------------------------ threads

def _surface(solid: m3d.Manifold, origin, axis) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(along, round, radius) of points on the solid's sides, about the axis."""
    mesh = seats.manifold_to_trimesh(solid)
    pts, faces = trimesh.sample.sample_surface(mesh, 60_000, seed=0)
    u = _unit(axis)
    side = np.abs(np.asarray(mesh.face_normals)[faces] @ u) < 0.8
    q = np.asarray(pts)[side] - origin
    z = q @ u
    radial = q - np.outer(z, u)
    e1 = _unit(np.cross(u, [1.0, 0, 0] if abs(u[0]) < 0.9 else [0, 1.0, 0]))
    return z, np.arctan2(radial @ np.cross(u, e1), radial @ e1), np.linalg.norm(radial, axis=1)


def _winding(z: np.ndarray, phi: np.ndarray, r: np.ndarray, pitch: float) -> tuple[float, float]:
    """How strongly the radius winds right and left at this pitch."""
    bins = np.floor(z / pitch).astype(int)
    bins -= bins.min()
    r = r - (np.bincount(bins, r) / np.maximum(np.bincount(bins), 1))[bins]     # the taper and the plain part go out
    return tuple(abs(np.mean(r * np.exp(2j * math.pi * (z / pitch - h * phi / (2 * math.pi))))) for h in (1, -1))


def _hand(right: float, left: float) -> str | None:
    if max(right, left) < 0.003 or max(right, left) < 3 * min(right, left):
        return None
    return 'right' if right > left else 'left'


def thread_hand(solid: m3d.Manifold, origin, axis, pitch: float, within: m3d.Manifold | None = None) -> str | None:
    """'right' or 'left' as the surface winds at this pitch; None: no thread of that pitch."""
    z, phi, r = _surface(solid, origin, axis)
    if within is not None:          # the stretch inside the threaded hole: a head on the same pin drowns the thread
        hole = (_points(within) - origin) @ _unit(axis)
        here = (z >= hole.min()) & (z <= hole.max())
        if here.sum() < 500:
            return None
        z, phi, r = z[here], phi[here], r[here]
    if (hand := _hand(*_winding(z, phi, r, pitch))) is not None:
        return hand
    long = max(6 * pitch, 1.5)          # a short thread at the end of a long part is lost in the mean of the whole
    found = []
    for low in np.arange(z.min(), z.max() - long / 2, long / 4):
        here = (z >= low) & (z < low + long)
        if here.sum() < 2000:
            continue
        right, left = _winding(z[here], phi[here], r[here], pitch)
        if _hand(right, left) and max(right, left) > 5 * r[here].std() / math.sqrt(here.sum()):    # above the sampling noise
            found.append((max(right, left), _hand(right, left)))
    return max(found)[1] if found else None


def hand_at_any_pitch(solid: m3d.Manifold, origin, axis) -> str | None:
    """The same with the pitch unknown, 0.18 to 0.55 mm: the hand at the pitch that winds strongest. The steps are fine
    because twenty turns lose the phase on a pitch 0.002 out."""
    surface = _surface(solid, origin, axis)
    return _hand(*max((_winding(*surface, float(p)) for p in np.arange(0.18, 0.55, 0.001)), key=max))


def _thread_failures(c: Closure, bodies: dict) -> tuple[list[str], list[str]]:
    t, name = c.thread, c.name
    male = bodies[t.male]
    hand = thread_hand(male, t.origin, t.axis, t.pitch, None if t.female is None else bodies[t.female])
    if hand is None:
        return [f'{name}: nothing keeps it shut: {t.male} has no thread of {t.pitch} mm pitch'], []
    if hand != 'right':
        return [f'{name}: the thread of {t.male} has the wrong hand, left: no bought back screws onto it'], []
    if t.female is None:
        return [], [f'{name}: right-hand thread of {t.pitch} mm read off {t.male}; its back is bought']
    female = bodies[t.female]
    if _meet(male, female) > TOUCH_MM3:
        return [f'{name}: the thread has no clearance: {t.male} and {t.female} are one solid'], []
    if (gap := male.min_gap(female, 0.5)) < THREAD_PLAY:
        return [f'{name}: the thread has too little clearance: {gap:.3f} mm of play between {t.male} and {t.female}, at '
                f'least {THREAD_PLAY} mm'], []
    u = _unit(t.axis)

    def screwed(turns: float) -> m3d.Manifold:
        return female.transform(rotation_about(t.origin, u, 360.0 * turns)).translate((u * t.pitch * turns).tolist())

    for k in range(1, 8 * 6 + 1):
        if (met := _meet(male, screwed(k / 8))) > TOUCH_MM3:
            return [f'{name}: it cannot be opened: {t.female} jams on {t.male} after {k / 8:g} turns ({met:.4f} mm3): '
                    'wrong hand, another pitch or no clearance'], []
    if max(_meet(male, female.translate((u * t.pitch * f).tolist())) for f in (0.25, 0.5, 0.75)) <= TOUCH_MM3:
        return [f'{name}: nothing keeps it shut: {t.female} pulls straight off {t.male}'], []
    return [], [f'{name}: right-hand thread {t.pitch} mm, {gap:.3f} mm play a side, held against a straight pull']


# ------------------------------------------------------------------------------------------------- declared closures

def _values(motion, moving: m3d.Manifold):
    """The values of one motion to look at, after its start. A turn is stepped by what its farthest metal travels while it
    is near shut, where a catch is: coarse degrees on a long arm jump over it."""
    lo, hi = float(motion.lo), float(motion.hi)
    step = DEG if motion.kind == 'rotate' else STEP
    cuts = [lo, hi]
    fine = step
    if motion.kind == 'rotate' and not moving.is_empty():
        axis, at = _unit(motion.axis), np.asarray(motion.origin, float)
        out = _points(moving) - at
        radius = float(np.linalg.norm(out - np.outer(out @ axis, axis), axis=1).max())
        if radius > 0 and (fine := math.degrees(STEP / radius)) < step:
            near = math.degrees(NEAR_SHUT / radius)
            if abs(hi - lo) > near:
                cuts = [lo, lo + math.copysign(near, hi - lo), hi]
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        each = min(fine, step) if i == 0 else step
        yield from (float(v) for v in np.linspace(a, b, max(2, int(math.ceil(abs(b - a) / each)) + 1))[1:])


def _walk(moving: m3d.Manifold, path, fixed: m3d.Manifold):
    """(motion number, value, overlap solid) for each step of the path; a motion starts where the last one ended."""
    for i, motion in enumerate(path):
        for value in _values(motion, moving):
            yield i, value, moving.transform(motion.matrix(value)) ^ fixed
        moving = moving.transform(motion.matrix(float(motion.hi)))


def _first_hit(moving, path, fixed):
    for i, value, met in _walk(moving, path, fixed):
        if abs(met.volume()) > TOUCH_MM3:
            return path[i], value, met
    return None


def _bite(moving: m3d.Manifold, path, fixed: m3d.Manifold, across) -> float:
    """How deep the shut shape catches: the widest its overlap gets, along `across`."""
    depth = 0.0
    for _, _, met in _walk(moving, path, fixed):
        if abs(met.volume()) > TOUCH_MM3:
            for piece in met.decompose():
                if piece.volume() > TOUCH_MM3 / 4:
                    along = _points(piece) @ across
                    depth = max(depth, float(along.max() - along.min()))
    return depth


def _faces_along(mesh, origin, way) -> np.ndarray:
    """Distances from `origin` along `way` at which the surface is crossed."""
    hits = mesh.ray.intersects_location([origin], [way], multiple_hits=True)[0]
    d = np.sort((hits - origin) @ way) if len(hits) else np.array([])
    return d[np.r_[True, np.diff(d) > 1e-4]] if len(d) else d


def _state_failure(s: Spring, casting: bool) -> str:
    """Does the declared state fit the metal and the order of work? '' when it does."""
    if s.state == 'cold worked' and casting:
        return 'a casting is not cold worked: the leaf has to be a body of its own, of rolled or drawn stock'
    if s.state != 'hardened':
        return ''
    steps = list(s.steps)
    if 'harden' not in steps:
        return 'called hardened and no step hardens it (Spring.steps)'
    last = len(steps) - 1 - steps[::-1].index('harden')
    if 'solder' in steps[last:]:
        return 'soldered after it is hardened: soft again'
    if 'polish' in steps[:last]:
        return 'hardened after polishing: harden after the last soldering and before polishing'
    return ''


def sheet(order, assembly=None) -> list[str]:
    """What the workshop's sheet has to say of the closures; known before anything is measured."""
    lines = []
    for c in getattr(assembly, 'closures', ()):
        if c.fitting is not None:
            lines.append(f'{c.name}: bought fitting: sizes declared, not measured; buy the fitting first and check it '
                         'against the casting')
        if c.spring is None:
            continue
        state = c.spring.state or 'cast'
        how = {'cast': 'left as cast: do not bend it to fit',
               'cold worked': 'of cold worked sheet or wire: do not anneal it, keep heat off it',
               'hardened': 'cast, then age hardened after the last soldering and before polishing; no heat afterwards '
                           '(a laser weld far from the spring is allowed)'}
        lines.append(f'{c.name}: the spring is delivered {state}: {how.get(state, state)}')
    if order.kind == 'tie_bar' and not getattr(assembly, 'closures', ()):
        lines.append(TIE_NOTE)
    return lines


def _free_failure(s: Spring, casting: m3d.Manifold, thick: float) -> str:
    """Cut through at the declared root, the leaf must come off as a body of its own. '' when it does."""
    root, tip = np.asarray(s.root, float), np.asarray(s.tip, float)
    bend = _unit(s.bend)
    d = _unit((tip - root) - bend * float((tip - root) @ bend))   # along the arm at its root: a U's tip lies beside it
    inside = lambda p: abs((casting ^ m3d.Manifold.cube((0.02,) * 3, True).translate(p.tolist())).volume()) > 1e-9
    reach = []                                                    # how far the arm's own section goes at the root
    for way in (-bend, bend):
        k = 0
        while k < 200 and inside(root + d * 0.02 + way * 0.02 * (k + 1)):
            k += 1
        reach.append(0.02 * k)
    wide = max(thick, sum(reach)) + 0.04
    middle = root + bend * (reach[1] - reach[0]) / 2
    slab = m3d.Manifold.cube((60.0, wide, 2 * CAST_SLIT), True).transform(       # that section only: what lies beside stays
        np.column_stack([np.cross(bend, d), bend, d, middle]))
    dot = lambda p: m3d.Manifold.cube((0.06,) * 3, True).translate(p.tolist())
    holds = lambda body, p: abs((body ^ dot(p)).volume()) > 1e-9
    section = [c for c in (casting ^ slab).decompose() if holds(c, root)]
    if not section:
        return f'there is no metal at its declared root {root.round(2).tolist()}'
    cut = np.reshape(_sum(section).bounding_box(), (2, 3))        # a box a little proud of the section: taking the section
    proud = m3d.Manifold.cube((cut[1] - cut[0] + 0.02).tolist()).translate((cut[0] - 0.01).tolist())    # itself leaves skins
    bodies = [b for b in (casting - (proud ^ slab)).decompose() if b.volume() > 1e-4]
    leaf = [b for b in bodies if holds(b, tip - d * 0.2)]
    if not leaf:
        return f'there is no metal at its declared tip {tip.round(2).tolist()}'
    held = [b for b in bodies if holds(b, root - d * (CAST_SLIT + 0.1))]
    others = _sum(b for b in bodies if b is not leaf[0])
    gap = leaf[0].min_gap(others, CAST_SLIT + 0.1) if not others.is_empty() else np.inf
    if held and holds(leaf[0], root - d * (CAST_SLIT + 0.1)):
        return 'the leaf does not come free: cut at its root it is still joined to what it should spring against'
    if gap < CAST_SLIT - 1e-3:
        return (f'the leaf does not come free: a slit of {gap:.2f} mm is all that parts it from the metal beside it, and under '
                f'{CAST_SLIT} mm casts shut')
    return ''


def _spring_failures(c: Closure, bite: float, bodies: dict, cast: dict, karat: int, colour: str):
    s, name = c.spring, c.name
    if s is None:
        return [f'{name}: no answer to whether its spring stays elastic: declare the leaf (Closure.spring)'], []
    if why := _state_failure(s, s.body in cast):
        return [f'{name}: the spring: {why}'], []
    limit, why = spring_limit(s.state, karat, colour)
    if limit is None:
        return [f'{name}: the spring: {why}'], []
    shut, bent = bodies[s.body], dict(c.pressed).get(s.body)
    notes = []
    if s.size:
        (length, t), travel = s.size, bite
        notes.append(f'{name}: the leaf\'s size {length:g} x {t:g} is declared, not measured')
        if not (s.root and s.tip):
            notes.append(f'{name}: the leaf\'s freedom from its casting is not measured: declare its root and tip (Spring)')
        elif why := _free_failure(s, shut, t):
            return [f'{name}: the spring: {why}'], []
    else:
        bend, root, tip = _unit(s.bend), np.asarray(s.root, float), np.asarray(s.tip, float)
        length = float(np.linalg.norm(tip - root))
        leaf = seats.manifold_to_trimesh(shut)
        other = seats.manifold_to_trimesh(_sum(v for k, v in bodies.items() if k != s.body))
        thick, travel, room = [], 0.0, []
        for x in (0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.93):
            p = root + (tip - root) * x
            ahead, behind = _faces_along(leaf, p, bend), _faces_along(leaf, p, -bend)
            if not (len(ahead) % 2 and len(behind) % 2):
                return [f'{name}: the declared spring is not the metal of {s.body}: at {p.round(2).tolist()} there is '
                        'none'], []
            thick.append(float(ahead[0] + behind[0]))
            if bent is not None and x > 0.8:          # near the tip: nearer the root a facet's error grows tenfold
                face = _faces_along(seats.manifold_to_trimesh(bent), p - bend * (behind[0] + 2.0), bend)
                went = float(face[0] - 2.0) if len(face) else 0.0
                travel = max(travel, went / ((3 * x ** 2 - x ** 3) / 2))
            front = p + bend * (ahead[0] + 1e-3)
            free = [d[0] for d in (_faces_along(leaf, front, bend), _faces_along(other, front, bend)) if len(d)]
            room.append((min(free, default=np.inf), bite * (3 * x ** 2 - x ** 3) / 2, p))
        for free, need, p in room:
            if free + ENGAGE_PLAY < need:
                return [f'{name}: the spring has no room to travel: at {p.round(2).tolist()} it has {free:.2f} mm and '
                        f'must give {need:.2f}'], []
        if bent is None:
            travel = bite                             # what it must give to let go
        elif travel + ENGAGE_PLAY < bite:
            return [f'{name}: the spring travels {travel:.2f} mm and the catch is {bite:.2f} deep: it cannot be opened'], []
        t = float(np.median(thick))
        if why := _free_failure(s, shut, t):           # its own body: what it mates with is checked apart from it
            return [f'{name}: the spring: {why}'], []
    strain = 1.5 * t * travel / length ** 2
    state = {'': 'as cast', 'cast': 'as cast'}.get(s.state, s.state)
    said = (f'{name}: a {length:.1f} mm leaf {t:.2f} thick bent {travel:.2f} mm strains {100 * strain:.2f} % '
            f'(1.5 t d / L2), limit {100 * limit:.2f} % {state} in {karat}k')
    if strain > limit:
        by = ' (by the sizes declared, not measured)' if s.size else ''
        return [f'{said}: over the yield limit, it stays bent{by}'], []
    if strain > WEAR:
        notes.append(f'{name}: over {100 * WEAR:.2f} % at every opening: it will wear; say so to the customer')
    return [], [said, *notes]


def _least_give(c: Closure, moving: m3d.Manifold, fixed: m3d.Manifold) -> tuple[float, str]:
    """(how far the catch has to give to pass, why it never passes), over the whole path."""
    low, high = np.asarray(c.catch, float)
    box = m3d.Manifold.cube((high - low).tolist()).translate(low.tolist())
    catch, rest = moving ^ box, moving - box
    if abs(catch.volume()) < TOUCH_MM3:
        return 0.0, 'there is no metal where the catch is declared'
    if _first_hit(rest, c.path, fixed):
        return 0.0, 'it cannot be opened: metal that does not spring runs into the rest'
    give, bite = _unit(c.spring.bend), 0.0
    for motion in c.path:
        for value in _values(motion, moving):
            m = motion.matrix(value)
            gone, way = catch.transform(m), np.asarray(m)[:3, :3] @ give
            need = next((d for d in np.arange(0.0, FAR_GIVE + GIVE_STEP, GIVE_STEP)
                         if _meet(gone.translate((way * d).tolist()), fixed) <= TOUCH_MM3), None)
            if need is None:
                return 0.0, 'it cannot be opened: the catch does not pass however far it gives'
            bite = max(bite, float(need))
        moving, catch = moving.transform(motion.matrix(float(motion.hi))), catch.transform(motion.matrix(float(motion.hi)))
    return bite, ''


def _pin_closure(c: Closure, bodies: dict) -> tuple[list[str], list[str]]:
    name, way = c.pin
    if name not in bodies:
        return [f'{c.name}: nothing keeps it shut: there is no pin {name}'], []
    pin = bodies[name]
    if _slides_out(pin, _unit(way), _sum(v for k, v in bodies.items() if k != name)) is not None:
        return [f'{c.name}: {name} cannot be drawn out or put in: it runs into the metal'], []
    moving = _sum(bodies[n] for n in c.moves)
    if _first_hit(moving, c.path, pin) is None:
        return [f'{c.name}: {name} holds nothing: the piece opens with it in'], []
    if _first_hit(moving, c.path, _sum(v for k, v in bodies.items() if k not in (*c.moves, name))):
        return [f'{c.name}: it cannot be opened: with {name} out the two sides still run into each other'], []
    return [], [f'{c.name}: held by {name}, drawn out to open']


def _open_failures(c: Closure, bodies: dict):
    """(failing, []) when it cannot be opened as drawn, else None."""
    name = c.name
    fixed = _sum(v for k, v in bodies.items() if k not in c.moves)
    pressed = dict(c.pressed)
    opening = _sum(pressed.get(n, bodies[n]) for n in c.moves)
    fixed_open = _sum(pressed.get(k, v) for k, v in bodies.items() if k not in c.moves)
    if pressed and (met := _meet(opening, fixed_open) - _meet(_sum(bodies[n] for n in c.moves), fixed)) > TOUCH_MM3:
        return [f'{name}: it cannot be opened: pressed, it runs into metal before the catch is free ({met:.3f} mm3)'], []
    if c.holds != 'friction' and (hit := _first_hit(opening, c.path, fixed_open)):
        motion, value, met = hit
        at = np.round(np.mean(np.reshape(met.bounding_box(), (2, 3)), axis=0), 1).tolist()
        return [f'{name}: it cannot be opened: something is in the way at {at}, {motion.kind} {value:.1f} of '
                f'{motion.hi:g} ({abs(met.volume()):.3f} mm3)'], []
    if c.touch:
        at, out = np.asarray(c.touch[0], float), _unit(c.touch[1])
        side = _unit(np.cross(out, [1.0, 0, 0] if abs(out[0]) < 0.9 else [0, 1.0, 0]))
        nail = m3d.Manifold.cylinder(8.0, NAIL_MM / 2, NAIL_MM / 2, 24).transform(
            np.column_stack([side, np.cross(out, side), out, at + out * 0.05]))
        if _meet(nail, _sum(v for k, v in bodies.items() if k not in c.moves)) > TOUCH_MM3:
            return [f'{name}: it cannot be opened: the finger does not reach where it presses, at {at.round(1).tolist()}'], []
    elif c.pressed:
        return [f'{name}: no answer to how it opens: where does the finger press (Closure.touch)?'], []

    return None


def _goes_in(part: m3d.Manifold, way: np.ndarray, metal: m3d.Manifold) -> bool:
    """A straight way out of the seat, and from somewhere along it a straight way off the piece: a catch is brought into
    a hoop from inside its ring and set down into its seat, not pushed through the far side."""
    box = np.reshape(metal.bounding_box(), (2, 3))
    for k, d in enumerate(np.arange(0.0, float(np.linalg.norm(box[1] - box[0])), STEP)):
        moved = part.translate((way * d).tolist())
        if _meet(metal, moved) > TOUCH_MM3:
            return False
        if k % 4 == 0 and d > 0.5 and any(_slides_out(moved, a * sign, metal) is None
                                          for a in (way, *np.eye(3)) for sign in (1, -1)):
            return True
    return True


def _fitting_failures(c: Closure, bodies: dict, cast: dict, karat: int):
    f, name = c.fitting, c.name
    if f.body in cast:
        return [f'{name}: nothing keeps it shut: {f.body} is cast metal called bought, and a casting has no maker\'s '
                'spring'], []
    if f.body not in bodies:
        return [f'{name}: nothing keeps it shut: there is no bought body {f.body}'], []
    if not f.kind.strip() or len(f.size) != 3 or min(f.size) <= 0:
        return [f'{name}: the bought fitting is not named by kind and size'], []
    fitting = bodies[f.body]
    box = np.reshape(fitting.bounding_box(), (2, 3))
    if not np.allclose(sorted(box[1] - box[0]), sorted(f.size), atol=0.1):
        got = ' x '.join(f'{v:.1f}' for v in box[1] - box[0])
        return [f'{name}: the bought fitting is drawn {got} mm and its size is said to be another'], []
    metal = f.metal.lower()
    if 'gold' not in metal or f'{karat}k' not in metal:
        return [f'{name}: a fitting of {f.metal} is not put on a {karat}k gold piece'], []
    metalwork = _sum(cast.values())
    if (met := _meet(fitting, metalwork)) > TOUCH_MM3:
        return [f'{name}: the bought fitting does not fit its seat ({met:.3f} mm3 shared)'], []
    stopped = sum(_meet(metalwork, fitting.translate((np.array(way) * sign * 0.2).tolist())) > TOUCH_MM3
                  for way in np.eye(3) for sign in (1, -1))
    if fitting.min_gap(metalwork, 0.2) > 0.06 or stopped < 4:
        return [f'{name}: nothing holds it in its seat: the fitting can move {6 - stopped} of 6 ways, and it takes four '
                'walls to solder or weld it to'], []
    if not _goes_in(fitting, _unit(f.way), metalwork):
        return [f'{name}: the bought fitting cannot be put into its seat: there is metal in the way'], []
    moving = _sum(bodies[n] for n in c.moves)
    if not c.path or _first_hit(moving, c.path, fitting) is None:
        return [f'{name}: nothing keeps it shut: what opens never meets the catch'], []
    if opens := _open_failures(c, bodies):
        return opens
    size = ' x '.join(f'{v:g}' for v in f.size)
    return [], [f'{name}: bought {f.kind} {size} mm, {f.metal}: it holds by its maker\'s word, not measured by us',
                f'{name}: bought fitting: sizes declared, not measured; buy the fitting first and check it against the '
                'casting']


def _closure_failures(c: Closure, cast: dict, bought: dict, shells: list, others: tuple, karat: int, colour: str):
    bodies = {**cast, **bought}
    name = c.name
    written = cast
    if c.pose:
        bodies, why = _posed(c, bodies)
        if why:
            return [why], []
        matrices = dict(c.pose)
        c = dataclasses.replace(c, pressed=tuple((n, _placed(s, matrices[n]) if n in matrices else s) for n, s in c.pressed))
        cast, bought = {n: bodies[n] for n in cast}, {n: bodies[n] for n in bought}
    lost = [n for n in c.moves if n not in bodies]
    if lost or not c.moves:
        return [f'{name}: the {name} cannot be opened: {lost[0] if lost else "nothing"} is not a body of its own, it is '
                'one solid with the piece'], []
    fixed = _sum(v for k, v in bodies.items() if k not in c.moves)
    moving = _sum(bodies[n] for n in c.moves)
    if c.holds != 'friction':
        if (met := _meet(moving, fixed)) > TOUCH_MM3:
            return [f'{name}: it cannot be opened: {" and ".join(c.moves)} is one solid with what it moves against '
                    f'({met:.3f} mm3 shared)'], []
    for n in c.moves:
        if n in written and not any(_same(written[n], s) for s in shells):
            return [f'{name}: it cannot be opened: in the written file {n} is one solid with the rest of the piece'], []
    if c.thread:
        if gone := [n for n in (c.thread.male, c.thread.female) if n and n not in bodies]:
            return [f'{name}: nothing keeps it shut: there is no body {gone[0]}'], []
        return _thread_failures(c, bodies)
    if not c.path or all(m.hi == m.lo for m in c.path):
        return [f'{name}: no answer to how it opens: declare the path (Closure.path)'], []
    if c.pin:
        return _pin_closure(c, bodies)
    if c.fitting is not None:
        return _fitting_failures(c, bodies, cast, karat)
    if c.holds == 'undercut' and c.catch:
        return _snap(c, bodies, cast, karat, colour)
    opens = _open_failures(c, bodies)

    # what keeps it shut (asked before the path: a spring with no room says so, not only that something is in the way)
    if c.holds == 'bought':
        if any(n in cast for n in c.moves):
            return [f'{name}: nothing keeps it shut: a cast part has no maker\'s spring'], []
        return opens or ([], [f'{name}: opens freely along its path; held by the bought finding\'s own spring'])
    if c.holds == 'friction':
        bite = _meet(moving, fixed)
        if bite <= TOUCH_MM3:
            return [f'{name}: nothing keeps it shut: no friction, {" and ".join(c.moves)} touches nothing it grips'], []
        return opens or ([], [f'{name}: held by friction, {bite:.4f} mm3 of bite'])
    if c.holds == 'pin':
        if opens:
            return opens
        if not any(o.thread and set(c.moves) & {o.thread.male, o.thread.female} for o in others) and not c.pressed:
            return [f'{name}: no answer to what keeps the pin in: it slides out by itself (a screwed ball, a catch or '
                    'friction, declared)'], []
        return [], [f'{name}: opens by drawing the pin']
    if c.holds != 'undercut':
        return [f'{name}: no answer to what keeps it shut (Closure.holds)'], []
    if c.pressed:
        rest, shut_path = fixed, c.path
    else:
        rest, shut_path = fixed, c.path[1:]        # a toggle: without its first turn it does not come through
    hit = _first_hit(moving, shut_path, rest) if shut_path else None
    if hit is None:
        return [f'{name}: nothing keeps it shut: not pressed, it comes apart without catching on anything'], []
    if c.spring is None:
        box = np.reshape(hit[2].bounding_box(), (2, 3))
        bite = float((box[1] - box[0]).min())
        if not c.pressed:
            return opens or ([], [f'{name}: held by an undercut'])
    else:
        bite = _bite(moving, shut_path, rest, _unit(c.spring.bend))
    if worn := _worn_off(c, bite):
        return worn, []
    bad, notes = _spring_failures(c, bite - c.filed, bodies, cast, karat, colour)
    if bad:
        return bad, notes
    return opens or ([], [f'{name}: held by an undercut {bite - c.filed:.2f} mm deep', *notes])


def _worn_off(c: Closure, bite: float) -> list[str]:
    if bite - c.filed >= MIN_BITE - ENGAGE_PLAY / 2:
        return []
    return [f'{c.name}: nothing keeps it shut: the catch bites {bite - c.filed:.2f} mm, gone after polishing '
            f'(at least {MIN_BITE})']


def _snap(c: Closure, bodies: dict, cast: dict, karat: int, colour: str):
    """A catch on a spring, by the least it has to give (bought pins are not metal that holds: a half turns on them)."""
    if c.spring is None:
        return [f'{c.name}: no answer to what gives: declare the spring (Closure.spring)'], []
    moving = _sum(bodies[n] for n in c.moves)
    fixed = _sum(v for k, v in bodies.items() if k not in c.moves and (k in cast or not re.search(r'pin', _words(k))))
    bite, why = _least_give(c, moving, fixed)
    if why:
        return [f'{c.name}: {why}'], []
    if bite == 0.0:
        return [f'{c.name}: nothing keeps it shut: it opens without the spring giving'], []
    if worn := _worn_off(c, bite):
        return worn, []
    bad, notes = _spring_failures(c, bite - c.filed, bodies, cast, karat, colour)
    if bad:
        return bad, notes
    filed = f'; file the catch by {c.filed:g} mm' if c.filed else ''
    return [], [f'{c.name}: snaps behind {bite - c.filed:.2f} mm of metal{filed}', *notes]


def _removed_failures(assembly, bodies: dict, excused: set) -> list[str]:
    """Every name a hinge says is taken out to open is a body of its own that does come out, one after another: what has
    left no longer stands in the way of the next."""
    names = sorted({n for h in getattr(assembly, 'hinges', ()) for n in h.removed})
    out = [f'{n}: the hinge says it is taken out and it is not a body of its own, it is one solid with the piece'
           for n in names if n not in bodies]
    there = dict(bodies)
    for n in excused:                       # these leave by their own declared way (a turn, a thread)
        there.pop(n, None)
    waiting = [n for n in names if n in there]
    while waiting:
        free = None
        for name in waiting:
            u, rest = _axis(there[name]), _sum(v for k, v in there.items() if k != name)
            if any(_slides_out(there[name], way, rest) is None for way in (u, -u)):
                free = name
                break
        if free is None:
            break
        waiting.remove(free)
        del there[free]
    return out + [f'{name}: it cannot be taken out: the hinge says removed, and no straight way is open (a turn first is '
                  'declared in model.Piece.closures)' for name in waiting]


def _post_failures(name: str, post: m3d.Manifold, metal: m3d.Manifold, rest: m3d.Manifold, threaded: bool):
    """A bought ear post: it stands in the casting and its back can be put on from the free end."""
    u = _axis(post)
    along = _points(post) @ u
    centre = _points(post).mean(0)
    ends = [centre + u * (e - centre @ u) for e in (along.min(), along.max())]
    mesh = seats.manifold_to_trimesh(metal)
    near = trimesh.proximity.closest_point(mesh, np.array(ends))[1]
    root, tip = (ends[0], ends[1]) if near[0] < near[1] else (ends[1], ends[0])
    out = _unit(tip - root)
    if min(near) > 1.0:
        return [f'{name}: it is joined to nothing: the nearer end is {min(near):.1f} mm from the metal'], []
    if max(near) <= 1.0:                    # both ends held: a hoop's post across its gap, no stud
        return [f'{name}: no answer to what keeps it shut, how it opens and whether what gives stays elastic (a post held '
                f'at both ends, as in a hinged hoop): {HOW}'], []
    long = float(np.linalg.norm(tip - root))
    crossed = _faces_along(mesh, root - out * 1e-3, out)          # an odd count: the root is sunk in the casting
    sunk = float(crossed[0]) if len(crossed) % 2 and crossed[0] < long else 0.0
    side = _unit(np.cross(out, [1.0, 0, 0] if abs(out[0]) < 0.9 else [0, 1.0, 0]))
    turn = np.column_stack([side, np.cross(out, side), out])

    def in_the_way(lobe):                 # the back, from the lobe's far face to past the tip
        sweep = m3d.Manifold.cylinder(max(long - sunk - lobe, 1.0) + 3.0, NUT_MM / 2, NUT_MM / 2, 48)
        return _meet(sweep.transform(np.column_stack([turn, root + out * (sunk + lobe)])), rest)

    if (met := in_the_way(LOBE_LEFT)) <= TOUCH_MM3:
        notes = [f'{name}: the back goes on from the free end with nothing in its way']
    else:                                 # no source for a lobe's thickness: how much room there is, if there is any
        room = next((round(float(v), 1) for v in np.arange(LOBE_LEFT, long - sunk - 1.0 + 1e-6, 0.1)
                     if in_the_way(v) <= TOUCH_MM3), None)
        if room is None:
            return [f'{name}: its back cannot be put on: metal stands within {NUT_MM / 2} mm of the post all along it '
                    f'({met:.3f} mm3)'], []
        notes = [f'{name}: the back goes on when the lobe is over {room:.1f} mm; say so to the customer, or lengthen the post']
    if threaded:
        hand = hand_at_any_pitch(post, root, out)
        if hand is None:
            return [f'{name}: nothing keeps the back on: named a screw post and no thread is on it'], []
        if hand != 'right':
            return [f'{name}: the thread has the wrong hand, left: no bought back screws onto it'], []
        notes.append(f'{name}: right-hand thread read off the post')
    return [], notes


def check(metal, order, assembly=None, findings=(), castings=()) -> tuple[list[str], list[str]]:
    """(why a closure of this piece does not work, what the sheet says of it)."""
    if order.kind == 'brooch':
        return [], []                       # bench.pin_catch.brooch_failures answers for the pin and catch
    declared = tuple(getattr(assembly, 'closures', ()))
    pins = {p.name: p for p in getattr(assembly, 'pins', ())}
    named = [n for n, _ in findings]
    if assembly is not None:
        held = [(n, seats.trimesh_to_manifold(m)) for n, m in findings]
        alias = {n for n, m in held for h, other in assembly.hardware if n != h and _same(m, other)}
        named = [n for n in named if n not in alias]                   # one body under two names: the hardware's counts
        named += [n for n, _ in (*assembly.parts, *assembly.hardware)]
    items = [b['item'] for b in getattr(assembly, 'bought', ())]
    bought_clasp = any('clasp' in _words(i) for i in items)
    needs = sorted({n for n in named if NEEDS.search(_words(n))})
    hinged = getattr(assembly, 'kind', '') == 'bangle_hinged'
    opens = hinged or bool(needs) or (order.kind == 'bracelet' and not order.bangle and not bought_clasp)
    loose = [n for n in named if re.search(r'\b(pin|rivet|post)\b|pin$|post', _words(n))]
    linked = bool(castings and getattr(assembly, 'links', ()))
    removed = any(h.removed for h in getattr(assembly, 'hinges', ()))
    if not (declared or pins or opens or loose or bought_clasp or linked or removed or order.kind == 'tie_bar'):
        return [], []
    cast, bought = _bodies(metal, assembly, findings)
    bodies = {**cast, **bought}
    whole = seats.trimesh_to_manifold(metal)
    shells = whole.decompose()
    karat = int(order.karat.rstrip('k'))
    failing, notes, asked = [], [], []             # asked: what only a declaration can answer
    answers = [c for c in declared if not re.search('safety|guard|hinge', _words(c.name))]     # those keep nothing shut alone
    if opens and not answers:
        what = ', '.join(needs) or ('a hinged bangle' if hinged else f'a {order.kind}')
        asked.append(f'clasp: no answer to what keeps it shut, how it opens, how it goes together and whether its spring '
                     f'holds ({what}): {HOW}')
    if order.kind == 'tie_bar' and not declared:
        notes.append(TIE_NOTE)
    if bought_clasp:
        notes.append('clasp: bought, with the maker\'s spring; not modelled, so not measured')
    turned = {n for c in declared if any(m.kind == 'rotate' for m in c.path) for n in c.moves}
    turned |= {c.pin[0] for c in declared if c.pin}
    screwed = {c.thread.female for c in declared if c.thread and c.thread.female}
    for name in sorted({*pins, *(n for n in loose if n in bought or re.search(r'\b(pin|rivet)\b', _words(n)))}):
        if name not in bodies:
            failing.append(f'{name}: it cannot be put in: it is not a body of its own, it is one solid with the piece')
            continue
        rest, barred = _pin_state(name, pins.get(name), bodies, cast, declared, screwed)
        if barred:
            failing.append(barred)
            continue
        if name in screwed:
            continue                        # its way on is the thread, which _thread_failures turns it off by
        if name in turned:
            continue                        # its closure's path, turn and all, is its way out and in
        post = 'post' in _words(name) and order.kind == 'earrings' and name not in pins
        if post:
            bad, said = _post_failures(name, bodies[name], whole, _sum(v for k, v in bodies.items() if k != name),
                                       bool(re.search('screw|thread', _words(name))))
        else:
            bad, said = _pin_failures(name, bodies[name], pins.get(name), rest,
                                      any(c.thread and name in (c.thread.male, c.thread.female) for c in declared))
        for line in bad:
            (asked if 'no answer' in line else failing).append(line)
        notes += said
    excused = turned | {n for c in declared if c.thread for n in (c.thread.male, c.thread.female) if n}
    failing += _removed_failures(assembly, bodies, excused)
    for c in declared:
        kept, why = _left_free(c, cast, getattr(assembly, 'links', ()))
        if why:
            failing.append(why)
            continue
        loose_ends = set(cast) - set(kept)
        shown = c if not loose_ends else dataclasses.replace(c, moves=tuple(n for n in c.moves if n not in loose_ends))
        bad, said = _closure_failures(shown, kept, bought, shells, declared, karat, order.colour)
        failing += bad
        notes += said
    threaded, held = _loop_failures(assembly, castings)
    failing += threaded
    asked += held
    asked = [line if 'declare it:' in line else f'{line}; {HOW}' for line in asked]
    if REFUSE_UNDECLARED:
        failing += asked
    else:
        notes += asked
    return failing, notes


def _linked(a: m3d.Manifold, b: m3d.Manifold, step: float = 0.3) -> bool:
    """Neither gets away from the other: with _threaded (a loop through an opening), two loops. Not split.threaded: its reach is one ring's width, and two linked rings can
    move further than that against each other."""
    x, y = (np.reshape(s.bounding_box(), (2, 3)) for s in (a, b))
    if not ((x[0] < y[1]).all() and (y[0] < x[1]).all()):
        return False
    reach = float(np.ptp(x, 0).max() + np.ptp(y, 0).max())
    return escape_offset(a, b, reach=reach, step=step, tilts=False) is None


def _loop_failures(assembly, castings) -> tuple[list[str], list[str]]:
    """(refused, asked). Two loops threaded through each other can only be cast threaded, in one file. Held with no loop
    through any opening is a catch or a trap: how it goes together is then asked for."""
    if assembly is None or not castings:
        return [], []
    files = [seats.trimesh_to_manifold(c[1]).decompose() for c in castings]
    home = {n: [i for i, shells in enumerate(files) if any(_same(m, s) for s in shells)] for n, m in assembly.parts}
    solids, out, asked = dict(assembly.parts), [], []
    released = dict(solids)                     # as they are put together: what a press gives way has given way
    for h in (*getattr(assembly, 'hinges', ()), *getattr(assembly, 'closures', ())):
        released.update(h.pressed)
    for a, b in assembly.links:
        if not (a in solids and b in solids and home[a] and home[b] and not set(home[a]) & set(home[b])
                and _linked(released[a], released[b])):                     # no way out, the catch pressed
            continue
        opened = (_opened(c, released) for c in getattr(assembly, 'closures', ())
                  if c.path and not c.pose and {a, b} & set(c.moves) and set(c.moves) <= set(released))
        if any(not _linked(o[a], o[b], step=0.1) for o in opened):          # nor with a declared latch turned open
            continue
        if _threaded(solids[a], solids[b]) or _threaded(solids[b], solids[a]):
            out.append(f'{a} and {b}: they cannot be put together: two closed loops threaded through each other, cast in '
                       'two files, neither with a gap or a cut. If a catch gives between them, declare it pressed (Closure.pressed)')
        else:
            asked.append(f'{a} and {b}: no answer to how they go together: cast apart, and neither comes away from the other. '
                         'If a catch gives, declare it pressed (Closure.pressed)')
    return out, asked


