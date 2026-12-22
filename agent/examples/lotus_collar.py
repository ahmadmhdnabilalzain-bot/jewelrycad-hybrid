"""Worked example: a lotus collar, from a drawing in numbers to signed-off castings. No photo: every constant is a
design decision, stated once below.

    python agent/examples/lotus_collar.py out/ [--look]          # from the repository's root, engine environment

A lotus round a bezel-set brilliant, hung high from one leafy branch that runs from under its petals to the chain: two
flexible sections on each side, whose leaves lie over each other like laurel and shrink all the way. The last leaf of a
section reaches over its joint: it hides the jump ring and stops the next section from flipping over.

Frame of every part: X along the necklace, Y up to the neck, Z to the viewer; z = 0 is the plane of the joints. A petal
or leaf is one skin lofted along its midrib, so it is smooth at any size. No two are the same: `varied` changes each one
a little, from a fixed seed, and the left side is drawn anew, not mirrored.
"""
from __future__ import annotations

import argparse
import itertools
import math
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import brentq

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))
import castability
import export
import gem_weight
import joints
import seats
from bench import camera, checklist, look, versions
from bench.piece import Piece
from cad import heads, necklaces
from cad.bracelets import seat
from cad.types import Assembly, Part
from final_check import ReadStones
from joints import rings

LENGTH = 450.0                   # the closed necklace, clasp included
KARAT = 18
CHAIN = necklaces.ChainSpec('cable', width=1.6)      # strong enough for the front, fine enough to let it lead
STONE = 8.0                      # the principal brilliant
ACCENT = {'inner': 3.0, 'outer': 2.5}                # the brilliant that sits among the leaves of each section
BEZEL_WALLS = {8.0: (.85, .42), 3.0: (.55, .36), 2.5: (.55, .36)}   # by stone: wall at the girdle, at the lip. Over the
# bench rule's lip (0.30, 0.25): wax-jet patterns fill from 0.30-0.40 mm (bench.machines)

# half width along the length, as a share of the widest
PETAL = ((0.0, .36), (.28, .78), (.56, 1.0), (.8, .80), (.93, .54), (1.0, .36))
LEAF = ((0.0, .22), (.2, .66), (.42, 1.0), (.7, .80), (.9, .44), (1.0, .26))
NOSE = 0.75                      # every tip ends in a round of this radius: soft to the skin, no snag for cloth
EDGE = 0.52                      # thickness of the rounded edge
BODY = 0.68                      # thickness at the middle
RIB_WIDTH, RIB_HEIGHT = 0.45, 0.36                   # the midrib on the face: half width of the ridge, height
VEIN_AT, VEIN_WIDTH, VEIN_DEPTH = .52, .10, .06      # polished face: one soft vein each way, shares of the half width
RIPPLE, RIPPLE_DEPTH = 1.1, .055                     # engraved face: side veins this far apart along the midrib, depth
FLAT_BELOW = 0.5                 # half width where the cup is half gone: a narrow tip as deep as the belly would fold
RINGS_MM, ACROSS_MM, ROUND = 0.095, .08, 14          # skin: spacing along, spacing across, points round an edge

STEM = 1.9                       # the bar that carries a joint, at its thick end
STEM_END = 1.4
SIMPLIFY = 0.0004                # mm: the unions' slivers go, no facet moves further
JOINT = rings.joint_sizes(KARAT)
# how far each joint of the front must turn, (axis, degrees): 25 up round the neck and 25 back round the body (a section
# is 22 deg of a 450 mm round), 12 the other way for a hand that lifts it
DRAPE = (((0, 0, 1), 25.0), ((0, 0, 1), -12.0), ((0, 1, 0), 25.0), ((0, 1, 0), -12.0))

FLIP = 90                        # degrees a section may roll about the necklace's line: under this it cannot turn over
STRIKE = 0.1                     # mm3 two leaves would share when one stops the other: less is a touch that slips past


@dataclass(frozen=True)
class Petal:
    """A petal or a leaf. foot: where its midrib starts; toward: its direction in the face plane, degrees from +X;
    midrib: (out, up) mm from the foot; width: at the belly; cup: how far the edges rise over the middle, share of the
    half width; sweep: mm the tip bends to the left of its direction; roll: how far one edge turns over, share of the
    half width (+ the left edge, - the right); twist: degrees the tip turns about the midrib; wave: how far the edges
    undulate, share of the half width; engraved: side veins all over its face, for a satin finish against the polished
    ones."""
    name: str
    foot: tuple[float, float, float]
    toward: float
    midrib: tuple[tuple[float, float], ...]
    width: float
    cup: float
    outline: tuple[tuple[float, float], ...]
    sweep: float = 0.0
    roll: float = 0.0
    twist: float = 0.0
    wave: float = 0.0
    engraved: bool = False

    def scaled(self, k: float) -> Petal:
        return replace(self, midrib=tuple((x * k, z * k) for x, z in self.midrib), width=self.width * k,
                       sweep=self.sweep * k)


def varied(p: Petal, rng: np.random.Generator) -> Petal:
    """The petal as a hand would repeat it: never the same length, width, direction, curl or edge."""
    a = rng.uniform(-1, 1, 7)
    rolled = float(rng.choice([-1, 1]) * rng.choice([0, .2, .34]))
    p = p.scaled(1 + .08 * a[0])
    return replace(p, width=p.width * (1 + .09 * a[1]), toward=p.toward + 4.5 * a[2], cup=p.cup * (1 + .25 * a[3]),
                   sweep=p.sweep + .07 * p.width * a[4], twist=p.twist + 9 * a[5], wave=.10 * a[6], roll=rolled)


# --- the skins ------------------------------------------------------------------------------------------------------

def skin(name: str, loops: np.ndarray) -> m3d.Manifold:
    """The closed solid through equal loops of points (loops, points, 3), closed by a fan at both ends."""
    count, around = loops.shape[:2]
    at = np.arange(count * around).reshape(count, around)
    a, b, c, d = at[:-1], np.roll(at[:-1], -1, 1), at[1:], np.roll(at[1:], -1, 1)
    first, last = count * around, count * around + 1
    faces = [np.stack(t, -1).reshape(-1, 3) for t in (
        (a, b, d), (a, d, c), (np.full(around, first), np.roll(at[0], -1), at[0]),
        (np.full(around, last), at[-1], np.roll(at[-1], -1)))]
    points = np.vstack([loops.reshape(-1, 3), loops[0].mean(0), loops[-1].mean(0)])
    mesh = trimesh.Trimesh(points, np.vstack(faces), process=False)
    if mesh.volume < 0:
        mesh.invert()
    solid = seats.trimesh_to_manifold(mesh)
    if solid.status() != m3d.Error.NoError or solid.volume() <= 0:
        raise ValueError(f'{name}: its skin is not a solid ({solid.status()}, {solid.volume():.3f} mm3)')
    return solid


def unit(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def midrib(p: Petal) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(share of the length, points, directions along, directions out of the face) of the petal's middle line."""
    knots = np.asarray(p.midrib, float)
    along = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(knots, axis=0), axis=1))]
    curve = CubicSpline(along / along[-1], knots)
    before = 1 - NOSE / along[-1]                        # even steps, then even turns round the tip
    turns = np.linspace(0, math.pi / 2, math.ceil(math.pi / 2 * NOSE / RINGS_MM))
    u = np.r_[np.linspace(0, before, math.ceil(before * along[-1] / RINGS_MM))[:-1],
              before + (1 - before) * np.sin(turns)]
    out, up = curve(u).T
    turn = math.radians(p.toward)
    ahead, left = np.array([math.cos(turn), math.sin(turn), 0]), np.array([-math.sin(turn), math.cos(turn), 0])
    points = np.asarray(p.foot) + out[:, None] * ahead + up[:, None] * [0, 0, 1] + (p.sweep * u ** 2)[:, None] * left
    tangent = unit(np.gradient(points, u, axis=0))
    flat = np.cross(tangent, left)                       # out of the face, before the sweep turns the petal
    side = unit(np.cross(flat, tangent))
    return u, points, tangent, np.cross(tangent, side)


def face_line(p: Petal, u: float, x: np.ndarray, half: float) -> np.ndarray:
    """Height of the petal's middle sheet across its width: cup, turned edge, undulation; flat at a narrow tip."""
    v = x / half
    fade = half / (half + FLAT_BELOW)
    turned = np.clip(v * math.copysign(1, p.roll), 0, None) ** 4 * abs(p.roll) * math.sin(math.pi * u) ** 2
    return fade * half * (p.cup * v ** 2 + turned + p.wave * math.sin(3 * math.pi * u) * v ** 3)


def relief(p: Petal, u: float, x: np.ndarray, half: float) -> np.ndarray:
    """What stands on the petal's face: the midrib, and one soft vein each way or the engraver's side veins."""
    full = min(1.0, half / 2) * (1 - u ** 8)             # all of it runs out where the petal is narrow and at its tip
    ridge = RIB_HEIGHT * full * np.exp(-(x / (RIB_WIDTH * (.4 + .6 * full))) ** 2)
    if not p.engraved:
        return ridge - VEIN_DEPTH * full * np.exp(-((np.abs(x / half) - VEIN_AT) / VEIN_WIDTH) ** 2)
    along = u * p.midrib[-1][0] - np.abs(x)
    clear = (1 - np.exp(-(x / RIB_WIDTH) ** 2)) * (1 - (x / half) ** 6) * full
    return ridge - RIPPLE_DEPTH / 2 * clear * (1 - np.cos(2 * np.pi * along / RIPPLE))


def section(p: Petal, u: float, half: float, count: int) -> np.ndarray:
    """One closed section of a petal, (across, out of the face): the sheet with its relief, and round edges."""
    half -= EDGE / 2                                     # the round edge makes up the rest
    x = np.linspace(-half, half, count)
    y = face_line(p, u, x, half)
    out = unit(np.stack([-np.gradient(y, x, edge_order=2), np.ones(count)], 1))
    middle = np.stack([x, y], 1)
    thick = (EDGE + (BODY - EDGE) * min(1.0, half / 2) * (1 - (x / half) ** 2)) / 2
    face = middle + out * (thick + relief(p, u, x, half))[:, None]
    back = middle - out * thick[:, None]
    a = np.linspace(0, np.pi, ROUND + 2)[1:-1, None]

    def edge(end: int, away: int) -> np.ndarray:
        outward = away * np.array([out[end, 1], -out[end, 0]])
        return middle[end] + EDGE / 2 * (np.cos(a) * out[end] + np.sin(a) * outward)
    return np.vstack([face, edge(-1, 1), back[::-1], edge(0, -1)[::-1]])


def capped(loops: np.ndarray, ahead: np.ndarray, reach: float) -> np.ndarray:
    """The loops with a round end of `reach` mm after the last one."""
    centre = loops[-1].mean(0)
    a = np.linspace(0, np.pi / 2, ROUND)[1:-1, None, None]
    return np.vstack([loops, centre + (loops[-1] - centre) * np.cos(a) + ahead * reach * np.sin(a)])


def tip_round(p: Petal, u: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Shares of the width and of the thickness that are left near the tip: a round nose, seen from the front and the
    side."""
    long = np.linalg.norm(np.diff(p.midrib, axis=0), axis=1).sum()
    left = np.maximum((1 - u) * long, .002)              # mm to the end; at 0 the last section would be a point
    return tuple(np.sqrt(1 - np.clip(1 - left / r, 0, 1) ** 2) for r in (NOSE, EDGE / 2))


def petal(p: Petal) -> m3d.Manifold:
    u, points, ahead, out = midrib(p)
    wide, thick = tip_round(p, u)
    half = p.width / 2 * CubicSpline(*np.transpose(p.outline))(u) * wide
    full = np.maximum(half, EDGE)                        # a narrower section is this one, squeezed
    count = math.ceil(p.width / ACROSS_MM)
    flat = np.stack([section(p, t, h, count) for t, h in zip(u, full)])
    flat *= np.stack([half / full, thick], 1)[:, None]
    across, turn = np.cross(out, ahead), np.radians(p.twist * u)[:, None]
    across, out = across * np.cos(turn) + out * np.sin(turn), out * np.cos(turn) - across * np.sin(turn)
    return skin(p.name, points[:, None] + flat[..., :1] * across[:, None] + flat[..., 1:] * out[:, None])


def bar(name: str, points, diameters, around: int = 64) -> m3d.Manifold:
    """A round bar through the points, its thickness given at each, with round ends."""
    points = np.asarray(points, float)
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    t = np.linspace(0, s[-1], max(8, math.ceil(s[-1] / RINGS_MM)))
    line = CubicSpline(s, points)(t) if len(points) > 2 else points[0] + t[:, None] * unit(points[1] - points[0])
    ahead = unit(np.gradient(line, axis=0))
    side = unit(np.cross(ahead, [0, 0, 1] if abs(ahead[0, 2]) < .8 else [1, 0, 0]))
    over = np.cross(side, ahead)
    a = np.linspace(0, 2 * np.pi, around, endpoint=False)[None, :, None]
    r = PchipInterpolator(s, np.asarray(diameters, float) / 2)(t)
    loops = line[:, None] + r[:, None, None] * (np.cos(a) * side[:, None] + np.sin(a) * over[:, None])
    loops = capped(loops, ahead[-1], r[-1])
    return skin(name, capped(loops[::-1], -ahead[0], r[0]))


# --- the bloom ------------------------------------------------------------------------------------------------------

BLOOM_JOINT = (10.0, 7.2, 1.1)   # the bloom's eyes, from its middle: high, so that it hangs, and forward, so that its
# weight stays close under them
TIPS_FORWARD = 20.0              # degrees: how far the bloom's face may nod when it hangs free from its two joints
BLOOM_STONE_FOOT = 1.2           # height of the bezel's foot
# the lotus's own cup between the stone and the petals, a bright cove that closes the flower's floor: (radius, height)
COVE = ((4.75, 3.5), (5.2, 2.5), (6.0, 1.7), (7.2, 1.15), (8.4, .75))
COVE_T = 0.8
LEAN = 0.9                       # mm the petals' tips bend up towards the light, most at the sides
LONGER_BELOW = .13               # the lower petals are this much longer, the upper ones shorter
WHORLS = (                       # name, petals, first one's direction, foot (radius, height), midrib, width, cup
    ('outer', 9, -90.0, (6.6, .3), ((0, 0), (2.6, 1.3), (5.6, 3.0), (8.4, 3.9), (10.6, 3.9)), 8.8, .28),
    ('middle', 7, 90.0, (6.6, .8), ((0, 0), (1.7, 1.6), (3.9, 3.4), (6.2, 4.5), (8.2, 4.5)), 7.4, .34),
    ('inner', 7, -90.0, (6.6, 1.2), ((0, 0), (1.0, 1.4), (2.3, 3.0), (3.8, 4.1), (5.4, 4.3)), 5.0, .38))
SEPAL = ((0, 0), (2.4, 2.4), (6.0, 3.9), (10.0, 4.7), (13.5, 4.9))           # its midrib: high enough for the ring
SEEDS = {'bloom': 11, 'left inner': 21, 'left outer': 22, 'right inner': 31, 'right outer': 24}
STAMENS = ((-10.0, 5.75, .85), (0.0, 6.3, 1.05), (10.0, 5.75, .85))       # three beads on the cove in each gap between
# the inner petals: degrees from the gap's middle, radius, size


def whorl(rng: np.random.Generator, name: str, count: int, first: float, foot: tuple, line: tuple, width: float,
          cup: float) -> list[Petal]:
    out = []
    for i in range(count):
        toward = first + 360 * i / count
        a = math.radians(toward)
        p = Petal(f'{name} petal {i + 1}', (foot[0] * math.cos(a), foot[0] * math.sin(a), foot[1]), toward, line, width,
                  cup, PETAL, sweep=LEAN * math.cos(a), engraved=name == 'outer')
        out.append(varied(p.scaled(1 - LONGER_BELOW * math.sin(a)), rng))
    return out


def sepals() -> list[Petal]:
    """The leaf that reaches from under the petals over each joint: the branch grows out of the flower."""
    right = Petal('right sepal', (7.4, 6.3, 1.4), 18.0, SEPAL, 6.0, .30, LEAF, sweep=1.4)
    left = replace(right, name='left sepal', foot=(-7.4, 6.3, 1.4), toward=162.0, width=5.6, sweep=-1.0)
    return [right, left]


def cove() -> m3d.Manifold:
    """The turned cup that the petals grow out of, with its beads of stamens."""
    line = np.asarray(COVE)
    r = np.linspace(line[0, 0], line[-1, 0], 40)
    top = np.stack([r, PchipInterpolator(*line.T)(r)], 1)
    normal = unit(np.stack([-np.gradient(top[:, 1], r), np.ones(len(r))], 1))
    under = top - COVE_T * normal
    wall = m3d.CrossSection([np.vstack([top, under[::-1]])[::-1]])
    wall = wall.offset(-.15, m3d.JoinType.Round, circular_segments=48).offset(.15, m3d.JoinType.Round,
                                                                             circular_segments=48)
    _, count, first, *_ = WHORLS[-1]
    beads = []
    for gap, (aside, radius, size) in itertools.product(range(count), STAMENS):
        a = math.radians(first + 360 * (gap + .5) / count + aside)
        height = float(PchipInterpolator(*line.T)(radius)) + .12 * size
        beads.append(m3d.Manifold.sphere(size / 2, 48).translate((radius * math.cos(a), radius * math.sin(a), height)))
    turned = m3d.Manifold.revolve(wall, math.ceil(2 * np.pi * COVE[-1][0] / RINGS_MM))
    return m3d.Manifold.batch_boolean([turned, *beads], m3d.OpType.Add)


def united(name: str, solids: list, bezel: Part) -> tuple[m3d.Manifold, tuple]:
    """(the casting with its seat cut, its stones); every solid must have grown into the others."""
    asm = Assembly([Part(name, 'ornament', m3d.Manifold.batch_boolean(solids, m3d.OpType.Add)), bezel])
    metal = asm.union().simplify(SIMPLIFY)
    bodies = [b for b in metal.decompose() if b.volume() > castability.MIN_SOLID_MM3]    # less is dust of the cut
    if len(bodies) != 1:
        raise ValueError(f'{name}: {len(bodies)} separate bodies, expected 1: volumes '
                         f'{sorted(round(b.volume(), 3) for b in bodies)[:-1]} mm3 hang free')
    return bodies[0], tuple(asm.export_stones())


def bezel_at(diameter: float, x: float, y: float, foot: float) -> Part:
    head = heads.bezel_head('round', diameter, diameter, karat=KARAT, walls=BEZEL_WALLS[diameter],
                            material='cubic_zirconia', name=f'bezel {diameter}')
    frame = np.eye(4)
    frame[:3, 3] = x, y, foot - head.meta['bottom']
    return heads.place(head, frame)


def eye_reach() -> float:
    """From an eye's middle to the point of the metal it is cast onto (necklaces.Casting)."""
    return JOINT['eye_od'] / 2 - rings.EMBED


def bloom() -> necklaces.Casting:
    rng = np.random.default_rng(SEEDS['bloom'])
    bezel = bezel_at(STONE, 0, 0, BLOOM_STONE_FOOT)
    x, y, z = BLOOM_JOINT
    end = x - eye_reach()
    arms = [bar(f'arm {side:+d}', [(side * 5.0, 4.0, 1.1), (side * 7.2, 6.5, 1.2), (side * end, y, z)],
                [.9, STEM_END + .2, EYE_FOOT]) for side in (-1, 1)]
    petals = [petal(p) for p in [q for w in WHORLS for q in whorl(rng, *w)] + sepals()]
    metal, stones = united('bloom', [cove(), *arms, *petals], bezel)
    return necklaces.Casting(metal, stones, left=(-end, y, z), right=(end, y, z))


def nod(c: necklaces.Casting) -> tuple[float, float, float]:
    """How a casting hangs from its two eyes: (mm its centre of gravity lies under them, mm in front of them, degrees
    its face nods until the one is under the other)."""
    parts = [(seats.manifold_to_trimesh(c.solid), export.DENSITY[f'gold_{KARAT}k_yellow'])]
    parts += [(seats.manifold_to_trimesh(seat.gem_solid(s)), gem_weight.density(s.material)) for s in c.stones]
    mass = np.array([m.volume * density for m, density in parts])
    centre = mass @ np.array([m.center_mass for m, _ in parts]) / mass.sum()
    drop, forward = c.left[1] - centre[1], centre[2] - c.left[2]
    tilt = math.degrees(math.atan2(forward, drop))
    if tilt > TIPS_FORWARD:
        raise ValueError(f'bloom: centre of gravity {drop:.2f} mm under its joints and {forward:.2f} mm in front: '
                         f'it nods {tilt:.0f} deg, at most {TIPS_FORWARD:.0f}')
    return drop, forward, tilt


# --- the branch -----------------------------------------------------------------------------------------------------

EYE_FOOT = 1.15                  # thickness of a stem where it meets its eye
SPAN = {'inner': 31.0, 'outer': 28.0}                # from eye to eye
SAG = 1.6                        # mm a section's stem bows down between its joints: a chord of the round of the neck
LEAF_LONG, LEAF_SHORT = 15.0, 7.0                    # the leaves at the bloom and at the chain; between them they
# shrink by the same share for every mm, over both sections
LEAF_WIDTH = .40                 # share of the length
LEAF_STEP = .46                  # from one pair to the next, share of the length: more than half of each is covered
LEAF_SPREAD = (36.0, 20.0)       # degrees from the stem, at the bloom and at the chain
LEAF_LINE = ((0, 0), (.22, .085), (.5, .17), (.78, .215), (1, .20))        # the midrib, shares of the length
LEAF_FIRST = 2.0                 # from the left eye to the first leaf
FIRST_LOW, FIRST_WIDE = {'inner': .35, 'outer': .7}, {'inner': 8.0, 'outer': 16.0}
# the first pair rises this share of the others and spreads these degrees more: it turns under the leaf over its
# joint, and strikes it when the section rolls
LEAF_FOOT = .35                  # height of the foot
# the leaf over a joint: (out, up) mm from its foot, which is COVER_FROM mm before the eye; high enough for the ring
COVER = {'inner': ((0, 0), (2.6, 2.3), (6.0, 3.5), (10.5, 4.2), (15.5, 4.4)),
         'outer': ((0, 0), (1.8, 1.9), (4.2, 2.7), (6.6, 2.8), (8.6, 2.4))}
COVER_WIDTH = {'inner': 6.2, 'outer': 3.2}
COVER_FROM = 5.0
ACCENT_AT = {'inner': (14.0, 2.4), 'outer': (10.4, -2.0)}                  # the accent, from the left eye
ACCENT_FOOT = .9


def along_branch(which: str, x: float) -> tuple[float, float, float]:
    """(share of the way from the bloom to the chain, length of a leaf there, its angle from the stem)."""
    whole = SPAN['inner'] + JOINT['pitch'] + SPAN['outer']
    t = (x + (SPAN['inner'] + JOINT['pitch'] if which == 'outer' else 0)) / whole
    return t, LEAF_LONG * (LEAF_SHORT / LEAF_LONG) ** t, LEAF_SPREAD[0] + (LEAF_SPREAD[1] - LEAF_SPREAD[0]) * t


def stem_y(which: str, x: float) -> float:
    t = x / SPAN[which]
    return -4 * SAG * t * (1 - t)


def leaves(which: str, rng: np.random.Generator) -> list[Petal]:
    """Leaves on both sides of the stem by turns, polished and engraved by turns, none where the accent sits; then the
    one that covers the joint."""
    out, x, side = [], LEAF_FIRST, -1
    while x < SPAN[which] - COVER_FROM - 1:
        _, length, spread = along_branch(which, x)
        ax, ay = ACCENT_AT[which]
        rise, wider = (FIRST_LOW[which], FIRST_WIDE[which]) if len(out) < 2 else (1.0, 0.0)
        if side * ay < 0 or not -.75 * length < x - ax < ACCENT[which] / 2:
            line = tuple((a * length, b * length * rise) for a, b in LEAF_LINE)
            p = Petal(f'{which} leaf {len(out) + 1}', (x, stem_y(which, x), LEAF_FOOT), side * (spread + wider),
                      line, LEAF_WIDTH * length, .34, LEAF, sweep=-side * .10 * length, twist=side * 10,
                      engraved=len(out) // 2 % 2 == 1)
            out.append(varied(p, rng))
        x, side = x + (LEAF_STEP * length / 2 if len(out) > 1 else .6), -side      # the first two are a pair
    x = SPAN[which] - COVER_FROM
    cover = Petal(f'{which} cover leaf', (x, stem_y(which, x), LEAF_FOOT), 1.5, COVER[which], COVER_WIDTH[which], .30,
                  PETAL, sweep=.4)
    return [*out, cover]


def branch(side: str, which: str) -> necklaces.Casting:
    """A section to the right of the bloom: the stem with its leaves and its accent."""
    d, (x, y) = ACCENT[which], ACCENT_AT[which]
    bezel = bezel_at(d, x, y + stem_y(which, x), ACCENT_FOOT)
    left, right = eye_reach(), SPAN[which] - eye_reach()
    xs = np.linspace(left, right, 7)
    thick = [EYE_FOOT, *np.linspace(*((STEM, 1.7) if which == 'inner' else (1.7, STEM_END)), 5), EYE_FOOT]
    stem = bar(f'{which} stem', [(v, stem_y(which, v) - stem_y(which, left), 0) for v in xs], thick)
    stalk = bar(f'{which} stalk', [(x - 2.6, stem_y(which, x - 2.6), .1), (x - 1, stem_y(which, x) + .6 * y, .5),
                                   (x, stem_y(which, x) + y - math.copysign(d / 2, y), ACCENT_FOOT + .5)],
                [1.4, 1.3, 1.2])
    grown = [petal(p) for p in leaves(which, np.random.default_rng(SEEDS[f'{side} {which}']))]
    metal, stones = united(f'{side} {which} section', [stem, stalk, *grown], bezel)
    return necklaces.Casting(metal, stones, left=(left, 0, 0), right=(right, 0, 0))


def mirrored(c: necklaces.Casting) -> necklaces.Casting:
    def flip(p: tuple) -> tuple:
        return -p[0], p[1], p[2]
    return replace(c, solid=c.solid.mirror((1, 0, 0)), left=flip(c.right), right=flip(c.left),
                   stones=tuple(replace(s, position=flip(s.position), direction=flip(s.direction)) for s in c.stones))


# --- the necklace ---------------------------------------------------------------------------------------------------

def collar() -> necklaces.Necklace:
    centre = bloom()
    drop, forward, tilt = nod(centre)
    print(f'bloom: centre of gravity {drop:.2f} mm under its joints, {forward:.2f} mm in front: nods {tilt:.0f} deg')
    front = (mirrored(branch('left', 'outer')), mirrored(branch('left', 'inner')), centre, branch('right', 'inner'),
             branch('right', 'outer'))
    n = necklaces.make(necklaces.Order('bib', LENGTH, KARAT, CHAIN, parts=front))
    faults = stiff_joints(n, len(front)) + loose_joints(n, len(front))
    if faults:
        raise ValueError('drape: ' + '; '.join(faults))
    return n


def ring_middle(n: necklaces.Necklace, name: str) -> np.ndarray:
    return np.reshape(n.body(name).solid.bounding_box(), (2, 3)).mean(0)


def shared_when_turned(n: necklaces.Necklace, joint: int, axis: tuple, deg: float) -> float:
    """mm3 that the two sections at a joint share when the second one is turned about the middle of their ring."""
    a, b = n.body(f'section_{joint}').solid, n.body(f'section_{joint + 1}').solid
    middle = ring_middle(n, f'section_ring_{joint}')
    return joints.check.overlap(a, b.transform(joints.rotation_about(middle, axis, deg)))


def flip_stops(n: necklaces.Necklace, joint: int) -> tuple[int, int]:
    """Degrees (back, forward) that a section rolls about the necklace's line before its neighbour's leaves stop it."""
    def stop(way: int) -> int:
        return next((d for d in range(5, 181, 5) if shared_when_turned(n, joint, (1, 0, 0), way * d) > STRIKE), 180)
    return stop(-1), stop(1)


def loose_joints(n: necklaces.Necklace, sections: int) -> list[str]:
    stops = {i: flip_stops(n, i) for i in range(1, sections)}
    print('each section rolls at most (back, forward) deg on the one before:', stops)
    return [f'section_{i + 1} rolls {max(s)} deg on section_{i} before a leaf stops it, at most {FLIP}'
            for i, s in stops.items() if max(s) > FLIP]


def stiff_joints(n: necklaces.Necklace, sections: int) -> list[str]:
    """The joints of the front that cannot turn by DRAPE without metal on metal."""
    out = []
    for i, (axis, deg) in itertools.product(range(1, sections), DRAPE):
        shared = shared_when_turned(n, i, axis, deg)
        if shared > joints.check.OVERLAP_MM3:
            out.append(f'section_{i} and section_{i + 1} share {shared:.3f} mm3 at {deg:+.0f} deg about {axis}')
    return out


def piece(n: necklaces.Necklace) -> Piece:
    """What is cast, on its tray, with the bought parts laid out below it."""
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(m) for _, m in n.parts])
    bought = [(b.name, seats.manifold_to_trimesh(b.solid)) for b in n.assembled if not b.cast]
    ends = np.array([m.bounds for _, m in bought])
    down = [0, metal.bounds[0, 1] - ends[:, 1, 1].max() - 5, 0]
    findings = tuple((name, m.apply_translation(down)) for name, m in bought)
    order = checklist.Order('necklace', f'{KARAT}k', 'yellow', bodies=len(n.parts), design='lotus_collar',
                            length_mm=LENGTH, built_length_mm=n.length_mm)
    ordered = [ReadStones('centre', 'round', 1, STONE), *(ReadStones('accent', 'round', 2, d) for d in ACCENT.values())]
    return Piece(metal, list(n.stones), order, view(metal.bounds), ordered, findings)


# --- the pictures ---------------------------------------------------------------------------------------------------

def view(bounds: np.ndarray, tilt=(0.0, 0.0), size: tuple = (1600, 1200)) -> camera.Camera:
    """A distant lens, turned by `tilt` degrees, that takes in the bounds."""
    corners = np.array(list(itertools.product(*np.transpose(bounds)))) @ camera.facing(size, 1.0, (0, 0), tilt).rot.T
    lo, hi = corners.min(0), corners.max(0)
    scale = 1.08 * max((hi[0] - lo[0]) / size[0], (hi[1] - lo[1]) / size[1])
    middle = (lo + hi) / 2 / scale
    return camera.facing(size, scale, (size[0] / 2 - middle[0], size[1] / 2 + middle[1]), tilt)


def worn(n: necklaces.Necklace) -> list[necklaces.Body]:
    """The bodies on a round, each rigid section a chord of it from joint to joint, the bloom lowest. necklaces.worn
    takes a section's whole box for its chord; petals that reach over the joint then pull the front apart."""
    sections = sum(b.name.startswith('section_') and b.cast for b in n.assembled)
    stops = np.array([ring_middle(n, name)[0] for name in (
        'chain_left_end_b', *(f'section_ring_{i}' for i in range(1, sections)), 'chain_right_end_a')])
    end, chords = max(b.solid.bounding_box()[3] for b in n.assembled), np.diff(stops)
    round_mm = brentq(lambda r: (end - chords.sum()) / r + 2 * np.arcsin(chords / 2 / r).sum() - 2 * np.pi,
                      chords.max(), end)
    turned = np.r_[0, stops[0] / round_mm + np.r_[0, np.cumsum(2 * np.arcsin(chords / 2 / round_mm))], 2 * np.pi]
    lowest = turned[1:-1].mean()

    def on_round(angle: float) -> np.ndarray:
        return round_mm * np.array([math.sin(angle), -math.cos(angle), 0])

    placed = []
    for b in n.assembled:
        for solid in b.solid.decompose() if b.chain else [b.solid]:
            if b.cast:                                   # section_i hangs between stops i - 1 and i
                i = int(b.name.removeprefix('section_'))
                a, c = turned[i] - lowest, turned[i + 1] - lowest
                x, angle, at = stops[i - 1:i + 1].mean(), (a + c) / 2, (on_round(a) + on_round(c)) / 2
            else:
                x = sum(solid.bounding_box()[::3]) / 2
                angle = np.interp(x, [0, *stops, end], turned) - lowest
                at = on_round(angle)
            move = joints.rotation_about((0, 0, 0), (0, 0, 1), math.degrees(angle))
            move[:, 3] = move[:, :3] @ [-x, 0, 0] + at
            placed.append(replace(b, solid=solid).moved(move))
    return placed


def pictures(n: necklaces.Necklace, out: Path) -> None:
    """The necklace closed round the neck, then its front near, straight on, from below, and from behind."""
    bodies = worn(n)
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(b.solid) for b in bodies])
    stones = look.gems([s for b in bodies for s in b.stones])
    front = [b for b in bodies if b.cast]
    near = trimesh.util.concatenate([seats.manifold_to_trimesh(b.solid) for b in front])
    heart = seats.manifold_to_trimesh(next(b.solid for b in front if b.stones[0].dims[0] == STONE))
    wide = (1800, 800)
    shots = {'worn': (view(metal.bounds, size=(1400, 1500)), 1500),
             'front': (view(near.bounds, size=wide), 1800),
             'bloom': (view(heart.bounds, size=(1300, 1300)), 1300),
             'low': (view(near.bounds, (-50.0, 0.0), wide), 1800),
             'behind': (view(near.bounds, (0.0, 180.0), wide), 1800)}
    for name, (cam, size) in shots.items():
        look.render(metal, stones, cam, out / name, views=('photo',), size=size, samples=64)


def main(argv: list[str]) -> int:
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument('out', type=Path)
    ask.add_argument('--look', action='store_true', help='only the pictures, without the sign-off')
    args = ask.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    n = collar()
    print(f'length {n.length_mm:.2f} mm, castings {len(n.parts)}, stones {len(n.stones)}, bought {n.findings}')
    pictures(n, args.out / 'views')
    if args.look:
        return 0
    rep = versions.two_versions(piece(n), args.out)
    made = {k: rep[k] for k in ('standard', 'lightweight') if rep[k]}
    for name, r in made.items():
        print(name, 'castable', r['castable'], r['weight'], 'failing', r['failing'], 'notes', r['notes'])
    print('lightweight:', rep['lightweight_reason'] or 'delivered')
    return 0 if all(r['castable'] for r in made.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
