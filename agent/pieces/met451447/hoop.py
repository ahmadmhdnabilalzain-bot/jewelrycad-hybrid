"""The fluted hoop of the Met armlet (57.88a-c) and its rear hinge: castings 'right', 'left' and 'pin_rear'. All mm.

    parts() -> {'right': Trimesh, 'left': Trimesh, 'pin_rear': Trimesh}     # closed, in place

Read from the photographs (DT485 unwrapped onto the hoop, wb-57.88d, e, f, i):
- one left-handed twist all round, a groove every ~3.1 mm; one groove climbs the tube once in ~15.5 mm, so five starts;
- every groove carries a wire: four two-strand ropes, then a plain one. Beside the right clasp collar some are bare;
- at the back the left half ends in a wider sheet collar with ridges along its lip, and the right half goes inside it. A
  pin stands through both: a plain ball on top of the collar, a granulated dome below, where the pin is drawn out.

Decided here, because no photograph shows it:
- the right half ends in a ball inside the collar, whose lip is cut back outside: the hinge opens 45 degrees;
- three knuckles inside (right, left, right) between the collar's two walls;
- the pin is parallel to the front one (frame.pin_axis), or the front knuckles jam as the hoop opens. So it leans 14 degrees to
  the wrist, as the dome's place in DT485 asks too, and 19 along the tube; the collar's lip slants with it;
- the ball on top is a blind socket of the left half. The pin goes in from below with its lug along the keyway (towards
  the left half, hinge closed), then half a turn: the lug lies on the left knuckle and the pin cannot drop out.
  The right half holds it too: the lug has one knuckle of the right half close above it and one close below the left's.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import shapely
import trimesh
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[3] / 'engine')]

import frame as F
from clasp_forms import GRAIN, Bulb, pear_outline
from bench.strands import SINK, STRAND, STRAND_OFF, WIRE_MIN

# The twist
STARTS, PITCH = 5, 4.2
LEAD = STARTS * PITCH           # a groove goes once round the tube in this length of hoop
FLUTE = 0.6                     # depth of the grooves in the sheet, sharp at their bottom
GROOVE = 0.4                    # and what is open of it: the wires lie in solder, or closed pockets would stay below them
# Twisted by hand: the original's grooves are not evenly spaced nor evenly deep
DRIFT = ((0.55, 47.0, 0.4),)     # the twist runs ahead and behind: (mm, wave length, phase). Only in long waves: short ones break up
                                # the light on a ribbon, which on the original is one calm band
UNEVEN = 0.13                   # radians: how far the five grooves stand from even places round the tube
SHALLOW = 0.15                  # a groove loses up to this share of its depth in places
INNER_SQUEEZE = 0.6             # the bend and the drift shorten the pitch this much at most: the wall is set for that
RIB = PITCH * INNER_SQUEEZE * np.cos(np.arctan2(LEAD, 2 * np.pi * F.TUBE_R))     # that narrowest pitch, square to a groove
FADE = (F.COLLAR_OVERLAP, F.COLLAR_OVERLAP + 1.5)     # from the clasp end: plain round tube, then full flutes

# The wires in the grooves
ROPE, ROPE_LEAD = 0.6, 1.2      # over all; the original is about 0.45 with a turn in 0.7
ROPE_STEP = 0.08                # mesh length along a rope: its outer side bends away from the hoop
ROPE_CORE = 0.41                # diameter of the rope's solid heart: a strand alone, 0.33, is too thin for wax casting
PLAIN = 0.5                     # half sunk in its groove, or it would hang free between two ribs
PLAIN_START = 0                 # this one of the five grooves has the plain wire
WIRE_R = F.TUBE_R - 0.2         # the wires' middle line, from the hoop's: their tops are level with the ribs
PLAIN_R = WIRE_R - 0.18         # and the plain wire's
WIRE_SUNK = 0.25                # deeper by this at the clasp end, inside the wall
WIRE_FROM = 0.6                 # mm from the clasp end
# between mesh lines across the grooves; the last one inside, under a groove
OUTER_STEP, INNER_STEP, BEND_STEP = 0.12, 0.12, 0.075
WIRE_STEP, TUBE_STEP = 0.5, 0.185     # mesh length along a plain wire, and along the tube, whose grid follows the grooves

# The rear joint, in its own axes: u along the hoop towards the left half, y up, z outwards; the pin is u = z = 0
PAD_R, PAD_TOP = (2.75, 1.95), F.TUBE_R + 0.05       # the right half ends in a ball round the hinge, fluted as the tube. A smooth round stands
                                # on it round the pin's hole, and below round the keyway too: a wire cut by them left a blade
BALL_END = 2.7                  # it is cut open here
CAVITY_R = F.TUBE_R + 0.6       # inside of the collar: 57.88e and f show air all round the tube in it; the swing needs it
COLLAR_R = CAVITY_R + F.WALL + 0.3          # over the ribs: the tube's flutes and wires run on over the collar to its rim, and under
                                            # a groove, filled with its wire, the wall stays one wall
SWELL = 0.25                                # mm: how softly the tube goes over into the collar
RIM_PLAIN, RIM_FADE = 1.8, 1.5              # behind the lip: as far as the roll and the rope lie the collar is plain, then the flutes begin
SHOULDER = 2.0                  # beyond this u the collar closes, as a ball, onto the left tube
# The collar's rim round the joint: (degrees from outside towards +y, u). It gives way only where the right half swings against it
# (measured: the hoop turned 45 degrees about the pin, and 0.4), arches close over the next half at the top, before the ball, runs
# close by the pin's hole below (57.88e), and stands forward at the wrist
RIM = ((-172, -3.9), (-158, -4.7), (-142, -5.4), (-128, -6.0), (-112, -6.2), (-98, -5.6), (-90, -3.3), (-83, -1.0), (-68, 0.7),
       (-52, 1.6), (-37, 2.1), (-22, 2.4), (-7, 2.4), (7, 2.2), (22, 1.5), (37, 0.8), (52, 0.4), (68, 0.2), (83, 0.2), (98, 0.1),
       (112, -0.3), (128, -0.9), (142, -1.5), (158, -2.2))
RIM_FOREMOST = min(u for _, u in RIM)
ROLL = 1.2                      # the lip is rolled over: one smooth wire as thick as the collar's wall, its front on the rim
ROPE_AT = 1.38                  # and the rope beside it
ROPE_BACK = 2.1                 # under the dome the rope ends this far from the pin's axis
KNUCKLE_R, KNUCKLE_Y = 2.1, 0.85            # one wall round the bore; the left knuckle is |y| < KNUCKLE_Y, so low
                                            # that the lug above it also meets the right knuckle under it
WEB_Z = 1.65                                # half width of the arm that carries it, as high as the knuckle
BRIDGE_U, BRIDGE_Y = (7.6, 8.6), 0.6        # the cross plate the arm stands on, and its half height

# The pin
PIN_R = 1.0
LUG_REACH, LUG_WIDTH, LUG_HEIGHT = 1.75, 1.1, 1.0
SKEW = float(np.arcsin(F.pin_axis() @ F.hoop_tangent(F.HINGE_DEG)))      # radians: how far the pin's top goes along the tube
LEAN = float(np.arctan2(F.pin_axis() @ np.cross(F.hoop_tangent(F.HINGE_DEG), (0, 1, 0)), F.pin_axis()[1]))    # and outwards
OUT_AT = COLLAR_R / np.cos(SKEW)            # where the pin comes through the collar
SOCKET_R, SOCKET_Y = 2.5, OUT_AT + 0.9      # the ball sits down on the collar
SOCKET_WALL = 0.6                       # mm round the bore under the socket's ball
SOCKET_END = SOCKET_Y + SOCKET_R - 1.0      # the pin's hole runs up to one wall under the socket's top
SHANK_SHOWN = 1.8               # bare pin between collar and dome (57.88e): the dome's flat side stands 19 degrees askew to it
DOME_OFF = 1.3                  # the dome's middle beside the pin's, towards the wrist: 57.88e shows it off centre
DOME_R, DOME_RIM = 2.8, 0.5     # the dome is hollow under a flat lid, with two drains of this radius and place
DRAIN_R, DRAIN_AT = 0.5, ((-1.3, -0.3), (1.3, -0.3))

ROUND = 96                      # facets of the hinge's round surfaces
POCKET = 0.01                   # mm3: a film or closed void this small between a wire and its groove is no part
SEEN_IN, SEEN_FADE = 26.0, 5.0  # one looks this far into the tube at the open rear joint: there the light version's wall
                                # is the standard one, and gets thin over the next SEEN_FADE mm
KEYS = ('right', 'left', 'pin_rear')


@dataclass(frozen=True)
class Arc:
    """The hoop's middle line by its length s, from the clasp end at frame.CLASP_DEG towards increasing theta."""
    theta: np.ndarray
    length: np.ndarray

    @classmethod
    def measured(cls) -> Arc:
        theta = np.linspace(F.CLASP_DEG - 25, 385 - F.CLASP_DEG, 20001)
        t = np.radians(theta)
        run = np.hypot(F.A * np.cos(t), F.B * np.sin(t))
        length = np.r_[0, np.cumsum((run[1:] + run[:-1]) / 2 * np.diff(t))]
        return cls(theta, length - np.interp(F.CLASP_DEG, theta, length))

    def at(self, theta_deg: float) -> float:
        return float(np.interp(theta_deg, self.theta, self.length))

    def wound(self) -> np.ndarray:
        """How far the twist has come at each of `length`: the length itself, now ahead and now behind."""
        return self.length + sum(d * np.sin(2 * np.pi * self.length / wave + turn) for d, wave, turn in DRIFT)

    def twist(self, s, phi) -> np.ndarray:
        """The angle round the tube, at length s, of the line at angle phi of the untwisted tube."""
        return 2 * np.pi * np.interp(s, self.length, self.wound()) / LEAD + phi + UNEVEN * np.sin(2 * phi + 1)

    def crosses(self, phi: float, psi: float) -> np.ndarray:
        """Every length at which that line comes past the angle psi."""
        turns = (self.twist(self.length, phi) - psi) / (2 * np.pi)
        return np.interp(np.arange(np.ceil(turns[0]), turns[-1]), turns, self.length)

    def place(self, s, psi, r) -> np.ndarray:
        """Points at radius r round the middle line; psi 0 is away from the wrist, 90 degrees is +Y."""
        t = np.radians(np.interp(s, self.length, self.theta))
        middle = np.stack([F.A * np.sin(t), 0 * t, F.B * np.cos(t)], -1)
        out = np.stack([F.B * np.sin(t), 0 * t, F.A * np.cos(t)], -1)
        out /= np.linalg.norm(out, axis=-1, keepdims=True)
        r = np.asarray(r)[..., None]
        return middle + r * (np.cos(psi)[..., None] * out + np.sin(psi)[..., None] * np.array([0, 1, 0]))


@dataclass(frozen=True)
class Half:
    """One hoop half on the arc: s from `clasp` (its open clasp end) to `rear` (inside the hinge)."""
    clasp: float
    rear: float
    plain_from: float           # the flutes are gone at this s, FADE long, where the end goes inside the collar
    bare_to_seam: bool          # the wires begin at the seam on the wrist side, as beside the right clasp collar
    ball: bool = False          # its rear end is the ball round the hinge, with the flutes and wires running on over it
    over_collar: float = 0.0    # the outside runs on this far past `rear`, over the rear joint's collar

    def full(self, s) -> np.ndarray:
        """0 where the tube is plain for a collar, 1 where the flutes have their depth."""
        length = FADE[1] - FADE[0]
        x = np.clip(np.minimum((s - self.clasp) * np.sign(self.rear - self.clasp) - FADE[0], self.plain_from - s) / length, 0, 1)
        return x * x * (3 - 2 * x)

    def collar(self, arc: Arc, s: np.ndarray, psi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(radius of the outside without its flutes, share of the flutes) there: the tube's, swelling over the collar."""
        base, share = np.full(np.broadcast(s, psi).shape, F.TUBE_R), np.ones(np.broadcast(s, psi).shape)
        if not (self.over_collar or self.ball):
            return base, share
        s, psi = (np.array(v) for v in np.broadcast_arrays(s, psi))
        near = s < self.rear + 12 if self.over_collar else s > self.rear - 8
        u, y = F.hoop_tangent(F.HINGE_DEG), np.array([0.0, 1.0, 0.0])
        axes = np.column_stack([u, y, np.cross(u, y)])
        start = (arc.place(s[near], psi[near], np.zeros(near.sum())) - F.hoop_point(F.HINGE_DEG)) @ axes
        way = (arc.place(s[near], psi[near], np.ones(near.sum())) - F.hoop_point(F.HINGE_DEG)) @ axes - start

        def reach(from_, along, round_=COLLAR_R):       # to a round about the origin; 0 where it is not met
            a, b, c = (along ** 2).sum(-1), (from_ * along).sum(-1), (from_ ** 2).sum(-1) - round_ ** 2
            return (-b + np.sqrt(np.clip(b * b - a * c, 0, None))) / a * (b * b > a * c)
        if self.ball:
            over = reach(start, way, F.TUBE_R)
            base[near] = np.where(start[:, 0] + over * way[:, 0] > 0, np.minimum(over, F.TUBE_R), F.TUBE_R)
            return base, share
        barrel = reach(start[:, 1:], way[:, 1:])
        ball = reach(start - (SHOULDER, 0, 0), way)
        far = np.where(start[:, 0] + barrel * way[:, 0] <= SHOULDER, barrel, ball)
        base[near] = F.TUBE_R + SWELL * np.logaddexp(0, (far - F.TUBE_R) / SWELL)
        at = start + far[:, None] * way
        at[:, 1:] *= COLLAR_R / np.maximum(np.linalg.norm(at[:, 1:], axis=1, keepdims=True), 1e-6)
        rim = _rim_line(0.0)
        off, which = cKDTree(rim).query(at)
        behind = (np.where(at[:, 0] > rim[which, 0], off, -off) - RIM_PLAIN) / RIM_FADE
        x = np.clip(behind, 0, 1)
        share[near] = x * x * (3 - 2 * x)
        return base, share

    def spans(self, under_collar: float) -> tuple[float, float]:
        """The half's two ends in order, its clasp end moved out by that much."""
        return tuple(sorted((self.clasp + np.sign(self.clasp - self.rear) * under_collar, self.rear)))


def _groove(k: int) -> float:
    """Angle of groove k on the untwisted tube."""
    return -2 * np.pi * k / STARTS


def _depth(s: np.ndarray, phi: np.ndarray) -> np.ndarray:
    """Share of its full depth that the fluting has there."""
    return 1 - SHALLOW * (0.5 + 0.5 * np.sin(s / 9 + 2 * phi))


def _outer_rib(x: np.ndarray) -> np.ndarray:
    """Radius of the outside with its solder, x in pitches from a groove."""
    return F.TUBE_R - GROOVE * np.cos(np.pi * x) ** 2


def _sheet_rib(x: np.ndarray) -> np.ndarray:
    """Radius of the sheet itself."""
    return F.TUBE_R - FLUTE * (1 - np.abs(np.sin(np.pi * x)))


def _inner_rib(x: np.ndarray, wall: float) -> np.ndarray:
    """Radius of the inside: the sheet moved in by its wall square to the surface, not merely along the radius."""
    d = np.linspace(-wall, wall, 161)
    return np.min(_sheet_rib(x[..., None] + d / RIB) - np.sqrt(wall ** 2 - d ** 2), axis=-1)


def _rib_grid(inner: bool) -> np.ndarray:
    """Mesh lines over one pitch, 0 to 1 from groove to groove. Inside, under a groove, the wall bends
    round it on a radius of one WALL: there the lines stand closer."""
    if not inner:
        return np.arange(round(PITCH / OUTER_STEP)) / round(PITCH / OUTER_STEP)
    bend = F.skin_wall() * np.sin(np.arctan(np.pi * FLUTE / RIB)) / RIB     # half the bend's width, in pitches
    n = int(np.ceil(bend * PITCH / BEND_STEP))
    near = np.linspace(-bend, bend, 2 * n + 1)
    far = np.linspace(bend, 1 - bend, round((1 - 2 * bend) * PITCH / INNER_STEP) + 1)[1:-1]
    return np.sort(np.r_[near % 1, far])


def _manifold(name: str, vertices: np.ndarray, faces: np.ndarray) -> m3d.Manifold:
    solid = m3d.Manifold(m3d.Mesh(np.asarray(vertices, np.float32), np.asarray(faces, np.uint32)))
    if solid.status() != m3d.Error.NoError or solid.volume() <= 0:
        raise ValueError(f'{name}: not a solid ({solid.status()}, {solid.volume():.3f} mm3)')
    return solid


def _skin(name: str, rings: np.ndarray, caps: np.ndarray) -> m3d.Manifold:
    """A closed solid from rings of points (ring, place, xyz) and the middle of its two end faces."""
    n, m, _ = rings.shape
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij')
    a, b = i * m + j, i * m + (j + 1) % m
    # the diagonal b -> a + m is the short one where the rings turn with the twist
    sides = np.concatenate([np.stack([a, b, a + m], -1), np.stack([b, b + m, a + m], -1)]).reshape(-1, 3)
    k, last = np.arange(m), (n - 1) * m
    first_cap = np.stack([np.full(m, n * m), (k + 1) % m, k], -1)
    last_cap = np.stack([np.full(m, n * m + 1), last + k, last + (k + 1) % m], -1)
    faces = np.concatenate([sides, first_cap, last_cap])
    points = np.concatenate([rings.reshape(-1, 3), caps])
    return _manifold(name, points, _outward(points, faces))


def _outward(points: np.ndarray, faces: np.ndarray) -> np.ndarray:
    return faces[:, ::-1] if trimesh.Trimesh(points, faces, process=False).volume < 0 else faces


def _net(rows: int, lines: int, shift: int) -> np.ndarray:
    """Triangles of a tube's net of rows x lines points whose last line meets the first one `shift` rows lower down. Both
    ends are closed by a fan, from the points number rows * lines and the one after."""
    at = np.arange(rows * lines).reshape(rows, lines)
    wide = np.column_stack([at, np.r_[np.full(shift, -1), at[:rows - shift, 0]]])
    cells = np.stack([wide[:-1, :-1], wide[:-1, 1:], wide[1:, 1:], wide[1:, :-1]], -1).reshape(-1, 4)
    cells = cells[(cells >= 0).all(1)]
    faces = cells[:, [[0, 1, 2], [0, 2, 3]]].reshape(-1, 3)
    low = np.r_[at[0], at[1:shift + 1, -1]]
    high = np.r_[at[-1], at[rows - 1 - shift:-1, 0]]
    fans = [np.stack([np.full(len(low), rows * lines), np.roll(low, -1), low], -1),
            np.stack([np.full(len(high), rows * lines + 1), high, np.roll(high, -1)], -1)]
    return np.concatenate([faces, *fans])


def _beyond(arc: Arc, s: float, way: int) -> m3d.Manifold:
    """All the room past the hoop's cross-section at length s; way: +1 towards increasing s, or -1."""
    here, ahead = arc.place(np.array([s, s + 0.01]), np.zeros(2), np.zeros(2))
    u = way * (ahead - here) / np.linalg.norm(ahead - here)
    y = np.array([0.0, 1.0, 0.0])
    return _box((0, 30), (-25, 25), (-25, 25)).transform(np.column_stack([u, y, np.cross(u, y), here]))


def _tube(name: str, arc: Arc, half: Half, inner: bool) -> m3d.Manifold:
    """The solid inside the hoop's outer or inner skin. Its net runs along the grooves, so that each stays one sharp line,
    and square to them, where its facets turn least against each other."""
    lo, hi = half.spans(F.INTO_COLLAR)
    if inner:
        lo, hi = lo - TUBE_STEP, hi + TUBE_STEP
    lo -= half.over_collar if not inner else 0
    x = np.concatenate([k + _rib_grid(inner) for k in range(STARTS)])
    around = 2 * np.pi * F.TUBE_R
    shift = round(LEAD * around ** 2 / (around ** 2 + LEAD ** 2) / TUBE_STEP)  # rows that a square line drops in one turn
    s = np.arange(lo - TUBE_STEP, hi + (shift + 2) * TUBE_STEP, TUBE_STEP)
    ss = s[:, None] - shift * TUBE_STEP * x / STARTS
    phi = np.broadcast_to(2 * np.pi * x / STARTS, ss.shape)
    full = half.full(ss) * _depth(ss, phi)
    base, fluted = half.collar(arc, ss, arc.twist(ss, phi)) if not inner else (F.TUBE_R, 1.0)
    full = full * fluted
    radius = base + full * (_outer_rib(x) - F.TUBE_R)
    if inner:
        deep, thin = (F.TUBE_R - w + full * (_inner_rib(x % 1, w) - F.TUBE_R + w) for w in (F.WALL, F.skin_wall()))
        seen = np.clip(1 + (SEEN_IN - np.abs(ss - half.rear)) / SEEN_FADE, 0, 1)
        radius = thin + seen * (deep - thin)
    ends = np.array([ss[0].mean(), ss[-1].mean()])
    skin = arc.place(ss, arc.twist(ss, phi), radius).reshape(-1, 3)
    points = np.concatenate([skin, arc.place(ends, np.zeros(2), np.zeros(2))])
    solid = _manifold(name, points, _outward(points, _net(len(s), len(x), shift)))
    return solid - _beyond(arc, lo, -1) - _beyond(arc, hi, 1)


def _swept(name: str, middle: np.ndarray, up: np.ndarray, section: np.ndarray, turn: np.ndarray) -> m3d.Manifold:
    """A section, given as points (angle, radius), swept along points; it is turned by `turn` at each of them.
    up: a direction square to the path at each point, where the section's angle is 0."""
    along = np.gradient(middle, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    up = up - (up * along).sum(1, keepdims=True) * along
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    side = np.cross(along, up)
    a, r = section[None, :, 0] + turn[:, None], section[:, 1, None]
    rings = middle[:, None] + r * (np.cos(a)[..., None] * up[:, None] + np.sin(a)[..., None] * side[:, None])
    return _skin(name, rings, middle[[0, -1]])


def _wire(name: str, middle: np.ndarray, up: np.ndarray, diameter: float) -> m3d.Manifold:
    """A round wire along points; up: a direction square to the wire at each point."""
    if diameter < WIRE_MIN:
        raise ValueError(f'{name}: wire {diameter:.3f} mm, at least {WIRE_MIN} mm casts')
    n = F.wire_facets(diameter / 2)
    section = np.column_stack([np.arange(n) * 2 * np.pi / n, np.full(n, diameter / 2)])
    return _swept(name, middle, up, section, np.zeros(len(middle)))


def _rope_section() -> np.ndarray:
    """(angle, radius) round two strands that lie on a solid heart."""
    n = 2 * int(np.ceil(F.wire_facets(ROPE / 2) / 2))
    a = np.arange(n) * 2 * np.pi / n
    off, r = STRAND_OFF * ROPE, STRAND * ROPE / 2
    strands = off * np.abs(np.cos(a)) + np.sqrt(np.clip(r ** 2 - (off * np.sin(a)) ** 2, 0, None))
    return np.column_stack([a, np.maximum(strands, ROPE_CORE / 2)])


def _rope(name: str, middle: np.ndarray, up: np.ndarray) -> m3d.Manifold:
    """Two strands turned round each other along points, as one body."""
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(middle, axis=0), axis=1))]
    at = np.linspace(0, length[-1], int(np.ceil(length[-1] / ROPE_STEP)) + 1)
    middle = np.stack([np.interp(at, length, c) for c in middle.T], -1)
    up = np.stack([np.interp(at, length, c) for c in up.T], -1)
    return _swept(name, middle, up, _rope_section(), 2 * np.pi * at / ROPE_LEAD)


def _groove_wires(name: str, arc: Arc, half: Half) -> list[m3d.Manifold]:
    out = []
    lo, hi = sorted((half.clasp, half.rear))
    lo -= half.over_collar
    lo, hi = (lo + WIRE_FROM, hi) if half.clasp < half.rear else (lo, hi - WIRE_FROM)
    for k in range(STARTS):
        start = lo
        if half.bare_to_seam:                                       # psi = pi, first time round
            seams = arc.crosses(_groove(k), np.pi)
            start = seams[seams >= lo][0]
        s = np.linspace(start, hi, round((hi - start) / LEAD * 2 * np.pi * F.TUBE_R / WIRE_STEP))
        psi = arc.twist(s, _groove(k))
        base, fluted = half.collar(arc, s, psi)
        sunk = WIRE_SUNK * (1 - half.full(s) * fluted)          # the wires go into the wall at the clasp end and under the collar's trim
        middle = arc.place(s, psi, base + (PLAIN_R if k == PLAIN_START else WIRE_R) - F.TUBE_R - sunk)
        up = arc.place(s, psi, F.TUBE_R + 9) - middle           # from over the collar's bell too: nearer, the rope's twist turned over
        if k == PLAIN_START:
            out.append(_wire(f'{name} plain wire', middle, up, PLAIN))
        else:
            out.append(_rope(f'{name} rope {k}', middle, up))
    return out


# --- the rear joint, in (u, y, z) ---

def _in_place(solid: m3d.Manifold) -> m3d.Manifold:
    u = F.hoop_tangent(F.HINGE_DEG)
    y = np.array([0.0, 1.0, 0.0])
    return solid.transform(np.column_stack([u, y, np.cross(u, y), F.hoop_point(F.HINGE_DEG)]))


def _pin_axes() -> np.ndarray:
    """The pin's own axes, as columns in the joint's; the middle one runs up the pin."""
    c, k = np.cos(SKEW), np.sin(SKEW)
    y = np.array([k, c * np.cos(LEAN), c * np.sin(LEAN)])
    u = np.array([1.0, 0, 0]) - k * y
    u /= np.linalg.norm(u)
    return np.column_stack([u, y, np.cross(u, y)])


def _on_pin(solid: m3d.Manifold) -> m3d.Manifold:
    """In place, for what follows the pin: turned about the middle of the round ball and collar, which therefore fit."""
    return _in_place(solid.transform(np.column_stack([_pin_axes(), np.zeros(3)])))


def _post(r: float, y0: float, y1: float) -> m3d.Manifold:
    return m3d.Manifold.cylinder(y1 - y0, r, r, ROUND).rotate((-90, 0, 0)).translate((0, y0, 0))


def _box(u: tuple, y: tuple, z: tuple) -> m3d.Manifold:
    lo, hi = np.array([u, y, z], float).T
    return m3d.Manifold.cube(tuple(hi - lo)).translate(tuple(lo))


def _ball(r: float, at: tuple = (0, 0, 0)) -> m3d.Manifold:
    return m3d.Manifold.sphere(r, ROUND).translate(at)


def _rim(turn: np.ndarray) -> np.ndarray:
    """u of the collar's rim at an angle round the joint (radians, from outside towards +y)."""
    a, u = np.array(RIM, float).T
    a, u = np.radians(np.r_[a - 360, a, a + 360]), np.tile(u, 3)
    return PchipInterpolator(a, u)((np.asarray(turn) + np.pi) % (2 * np.pi) - np.pi)


@cache
def _rim_line(back: float) -> np.ndarray:
    """Points (u, y, z) on the collar's round all along its rim, that far behind it, from the top round once; the last is the first."""
    turn = np.linspace(-3 * np.pi, 3 * np.pi, 2161)
    smooth = gaussian_filter1d(_rim(turn), 8)
    line = shapely.LineString(np.stack([turn * COLLAR_R, smooth], 1))
    if back:
        line = line.offset_curve(back)
    top = np.pi / 2 - LEAN                              # the ends overlap, under the ball on top
    flat = np.asarray(line.coords)
    flat = flat[np.argsort(flat[:, 0])] if flat[0, 0] > flat[-1, 0] else flat
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(flat, axis=0), axis=1))]
    ends = [np.interp(a * COLLAR_R, flat[:, 0], length) for a in (top - 2 * np.pi, top)]
    at = np.linspace(*ends, 361)
    s, u = (np.interp(at, length, c) for c in flat.T)
    r = np.sqrt(COLLAR_R ** 2 - np.clip(u - SHOULDER, 0, None) ** 2)
    return np.stack([u, r * np.sin(s / COLLAR_R), r * np.cos(s / COLLAR_R)], -1)


def _capsule(r: float) -> m3d.Manifold:
    """The round inside or outside of the collar: a cylinder along u that a ball closes beyond SHOULDER."""
    start = RIM_FOREMOST - 2
    barrel = m3d.Manifold.cylinder(SHOULDER - start, r, r, ROUND).rotate((0, 90, 0)).translate((start, 0, 0))
    return barrel + _ball(r, (SHOULDER, 0, 0))


def _before_lip() -> m3d.Manifold:
    """All the room before the collar's rim, up to the middle of its roll."""
    line = _rim_line(ROLL / 2)[:-1:3]
    turn = np.arctan2(line[:, 1], line[:, 2])
    round_ = np.stack([0 * turn, np.sin(turn), np.cos(turn)], -1)
    u = np.array([1.0, 0, 0])
    rings = [-20 * u + 14 * round_, *(line[:, :1] * u + r * round_ for r in (14, *np.arange(10.5, 7.9, -0.25), 7))]
    return _skin('before the rim', np.stack(rings), np.stack([-20 * u, line[:, 0].mean() * u]))


def _on_rim(back: float) -> tuple[np.ndarray, np.ndarray]:
    """The line that far behind the rim, and outwards from it."""
    points = _rim_line(back)
    return points, np.stack([np.clip(points[:, 0] - SHOULDER, 0, None), points[:, 1], points[:, 2]], -1) / COLLAR_R


def _lip_roll() -> m3d.Manifold:
    """The rolled lip, over the whole thickness of the collar's wall."""
    points, out = (a[:-1] for a in _on_rim(ROLL / 2))
    middle = points + (CAVITY_R + ROLL / 2 - COLLAR_R) * out
    along = np.roll(middle, -1, 0) - np.roll(middle, 1, 0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    up = out - (out * along).sum(1, keepdims=True) * along
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    n, m = len(middle), F.wire_facets(ROLL / 2)
    a = np.arange(m)[None, :, None] * 2 * np.pi / m
    rings = middle[:, None] + ROLL / 2 * (np.cos(a) * up[:, None] + np.sin(a) * np.cross(along, up)[:, None])
    i, j = np.meshgrid(np.arange(n), np.arange(m), indexing='ij')       # one ring without ends: two butt ends left a slit in the metal
    a, b, c, d = (((i + k) % n * m + (j + q) % m) for k, q in ((0, 0), (0, 1), (1, 1), (1, 0)))
    faces = np.concatenate([np.stack([a, b, d], -1), np.stack([b, c, d], -1)]).reshape(-1, 3)
    return _manifold('rolled lip', rings.reshape(-1, 3), _outward(rings.reshape(-1, 3), faces))


def _lip_rope() -> m3d.Manifold:
    """The rope beside the roll, on the collar's outside."""
    # the rope passes the pin's hole at a tangent: cut with the hole, a strand of it stood there as a 0.07 mm blade
    middle, up = (a[:-1] for a in _on_rim(ROPE_AT))
    along = middle @ _pin_axes()[:, 1]
    free = (along > 0) | (np.sqrt((middle ** 2).sum(axis=1) - along ** 2) > ROPE_BACK)
    first = int(np.flatnonzero(free & ~np.roll(free, 1))[0])
    middle, up, free = (np.roll(a, -first, axis=0) for a in (middle, up, free))
    return _rope('collar rope', middle[free], up[free])


def _bore() -> m3d.Manifold:
    """What the pin needs to go in and turn: its hole up into the socket, and the keyway for its lug."""
    half = LUG_WIDTH / 2 + F.CLEAR
    top = KNUCKLE_Y + LUG_HEIGHT + 2 * F.CLEAR
    return _join([_post(PIN_R + F.CLEAR, -20, SOCKET_END), _box((0, LUG_REACH + F.CLEAR), (-20, top), (-half, half)),
                  _box((0, KNUCKLE_R + 0.1), (F.WALL - F.TUBE_R, top), (-half, half)),    # leaves no sliver of the knuckles
                  # the arm is two plates; a cut just as high as the arm would leave a film
                  _box((0, BRIDGE_U[0]), (-KNUCKLE_Y - F.CLEAR, KNUCKLE_Y + F.CLEAR), (-half, half))])


def _join(solids: list[m3d.Manifold]) -> m3d.Manifold:
    return m3d.Manifold.batch_boolean(solids, m3d.OpType.Add)


def _right(arc: Arc) -> m3d.Manifold:
    hinge = arc.at(F.HINGE_DEG)
    half = Half(0.0, hinge + BALL_END + 1, plain_from=hinge + BALL_END + 9, bare_to_seam=True, ball=True)
    here = _in_place(_box((-200, BALL_END), (-100, 100), (-100, 100)))
    pad = _on_pin(_post(PAD_R[0], -20, -5) + _post(PAD_R[1], 5, 20)) ^ _in_place(_ball(PAD_TOP))
    skin = _join([_tube('right outside', arc, half, inner=False), *_groove_wires('right', arc, half), pad]) ^ here
    within = F.TUBE_R - GROOVE - F.WALL + 0.1                               # a groove is full of its wire, the wall is one wall there
    # the two rooms overlap: where they only touched, a skin without thickness stood across the ball
    hollow = _tube('right inside', arc, replace(half, ball=False), inner=True) ^ _in_place(
        _box((-200, 0.05), (-100, 100), (-100, 100)) + (_ball(within) ^ _box((0, BALL_END + 1), (-20, 20), (-20, 20))))
    low = _post(KNUCKLE_R, -20, -KNUCKLE_Y - F.CLEAR)
    high = _post(KNUCKLE_R, KNUCKLE_Y + LUG_HEIGHT + 2 * F.CLEAR, 20)
    knuckles = (low + high) ^ _ball(F.TUBE_R - GROOVE - 0.1)
    return skin - hollow + _on_pin(knuckles) - _on_pin(_bore())


def _left(arc: Arc) -> m3d.Manifold:
    half = Half(arc.at(360 - F.CLASP_DEG), arc.at(F.HINGE_DEG) + SHOULDER, np.inf, bare_to_seam=False)
    over = replace(half, over_collar=9.5)                                   # past the slanting lip, where it is cut
    tube = _tube('left outside', arc, over, inner=False)
    skin = _join([tube, *_groove_wires('left', arc, over), _in_place(_lip_rope())])
    hollow = _tube('left inside', arc, half, inner=True) + _in_place(_capsule(CAVITY_R) + _before_lip())
    arm = _box((0, BRIDGE_U[1]), (-KNUCKLE_Y, KNUCKLE_Y), (-WEB_Z, WEB_Z))
    bridge = _box(BRIDGE_U, (-BRIDGE_Y, BRIDGE_Y), (-20, 20))
    knuckle = _on_pin(_post(KNUCKLE_R, -KNUCKLE_Y, KNUCKLE_Y) + arm + bridge) ^ tube
    # under its middle the ball draws in faster than the pin's bore: a foot one wall round the bore, or it ends in a blade
    foot = _post(PIN_R + F.CLEAR + SOCKET_WALL, CAVITY_R - 1, SOCKET_Y)
    socket = _on_pin(_ball(SOCKET_R, (0, SOCKET_Y, 0)) + foot) - _in_place(_capsule(CAVITY_R))
    return skin - hollow + _in_place(_lip_roll()) + knuckle + socket - _on_pin(_bore())


def _dome_grains(y: float) -> list[m3d.Manifold]:
    """The clasp's granules, spread as evenly, over the half ball whose middle is at y, below its rim."""
    dome = Bulb(pear_outline(2 * DOME_R, 2 * DOME_R, 0), DOME_R, below_deg=90)
    down = np.array([[1.0, 0, 0, 0], [0, 0, -1, y], [0, 1, 0, 0]])                 # the dome's top looks down the pin
    return [g.transform(down) for g in dome.granulated(start=0, end_deg=84)]


def _pin() -> m3d.Manifold:
    """The pin as worn: its lug turned away from the keyway."""
    head = -OUT_AT - SHANK_SHOWN
    lug = (_post(LUG_REACH, KNUCKLE_Y + F.CLEAR, KNUCKLE_Y + F.CLEAR + LUG_HEIGHT)
           ^ _box((-LUG_REACH, 0), (-20, 20), (-LUG_WIDTH / 2, LUG_WIDTH / 2)))
    rim = _post(DOME_R + GRAIN - SINK, head - DOME_RIM, head)
    middle, below = (0, head - DOME_RIM, 0), _box((-9, 9), (-30, head), (-9, 9))
    dome = _join([_ball(DOME_R, middle) ^ below, rim, *_dome_grains(head - DOME_RIM)])
    room = _ball(DOME_R - F.WALL, middle) ^ _box((-9, 9), (-30, head - F.WALL), (-9, 9))
    drains = [_post(DRAIN_R, head - DOME_RIM - 1, head + 1).translate((u, 0, z)) for u, z in DRAIN_AT]
    shank = _post(PIN_R, head - DOME_RIM - DOME_R + F.WALL / 2, SOCKET_END - F.CLEAR)
    return _on_pin(_join([shank, lug, (dome - _join([room, *drains])).translate((0, 0, -DOME_OFF))]))


def _casting(name: str, solid: m3d.Manifold) -> trimesh.Trimesh:
    # at the precision of the file, which can pinch off films without volume; a closed void has negative volume
    pieces = m3d.Manifold(solid.to_mesh()).decompose()
    bodies = [p for p in pieces if p.volume() > POCKET]
    if len(bodies) != 1:
        raise ValueError(f'{name}: {len(bodies)} bodies, must be one; mm3: {[round(b.volume(), 4) for b in bodies]}')
    void = -min(p.volume() for p in pieces)
    if void > POCKET:
        raise ValueError(f'{name}: a closed void of {void:.3f} mm3 cannot drain, at most {POCKET} is filled')
    mesh = bodies[0].to_mesh()
    out = trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=False)
    if not out.is_watertight:
        raise ValueError(f'{name}: the mesh of {len(out.faces)} faces is not watertight')
    return out


def parts() -> dict[str, trimesh.Trimesh]:
    """The three castings this module owns."""
    arc = Arc.measured()
    solids = (_right(arc), _left(arc), _pin())
    return {name: _casting(name, solid) for name, solid in zip(KEYS, solids)}
