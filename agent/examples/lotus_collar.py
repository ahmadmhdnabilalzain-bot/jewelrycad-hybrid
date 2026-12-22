"""Worked example: a lotus collar, from a drawing in numbers to signed-off castings. No photo: every constant is a
design decision, stated once below.

    python agent/examples/lotus_collar.py out/ [--look]          # from the repository's root, engine environment

A lotus in full bloom (three rings of cupped petals round a bezel-set brilliant with its stamens) between two palmettes
of lotus petals on each side, joined by jump rings that hide under the petal tips; then a bought chain and clasp.

Frame of every part: X along the necklace, Y up to the neck, Z to the viewer; z = 0 is the plane of the joints. A petal
is one skin lofted along its midrib, so it is smooth at any size; petals flow into a common root and are united once.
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
import joints
import seats
from bench import camera, checklist, look, versions
from bench.piece import Piece
from cad import heads, necklaces
from cad.types import Assembly, Part
from final_check import ReadStones
from joints import rings

LENGTH = 450.0                   # the closed necklace, clasp included
KARAT = 18
CHAIN = necklaces.ChainSpec('cable', width=1.6)      # strong enough for the front, fine enough to let it lead
STONE = 8.0                      # the principal brilliant
ACCENT = {'inner': 3.0, 'outer': 2.5}                # the brilliant at the root of each palmette
BEZEL_WALLS = {8.0: (.85, .42), 3.0: (.55, .36), 2.5: (.55, .36)}   # by stone: wall at the girdle, at the lip. Over the
# bench rule's lip (0.30, 0.25): wax-jet patterns fill from 0.30-0.40 mm (bench.machines)

# a petal's half width along its length, as a share of its widest: narrow root, full belly, drawn-out point
OUTLINE = ((0.0, .30), (.25, .76), (.5, 1.0), (.75, .78), (.9, .41), (1.0, .10))
EDGE = 0.52                      # thickness of the petal's rounded edge
BODY = 0.68                      # thickness at its middle
RIB_WIDTH, RIB_HEIGHT = 0.45, 0.42                   # the midrib on the face: half width of the ridge, height
VEINS, VEIN_WIDTH, VEIN_DEPTH = (.5,), .09, .06      # a side vein each way: place and width as shares of the half width
FLAT_BELOW = 0.5                 # half width where the cup is half gone: a narrow tip as deep as the belly would fold
RINGS_MM, ACROSS, ROUND = 0.12, 84, 14               # skin: spacing along, points across a face, points round an edge

STEM = 1.9                       # the bar that carries a joint, at its thick end
STEM_END = 1.4
SIMPLIFY = 0.0008                # mm: the unions' slivers go, no facet moves further
JOINT = rings.joint_sizes(KARAT)
# how far each joint of the front must turn, (axis, degrees): 25 up round the neck and 25 back round the body (a section
# is 22 deg of a 450 mm round), 12 the other way for a hand that lifts it
DRAPE = (((0, 0, 1), 25.0), ((0, 0, 1), -12.0), ((0, 1, 0), 25.0), ((0, 1, 0), -12.0))


@dataclass(frozen=True)
class Petal:
    """foot: where its midrib starts; toward: its direction in the face plane, degrees from +X; midrib: (out, up) mm
    from the foot; width: at the belly; cup: how far the edges rise over the middle, share of the half width; sweep:
    mm the tip bends to the left of its direction."""
    name: str
    foot: tuple[float, float, float]
    toward: float
    midrib: tuple[tuple[float, float], ...]
    width: float
    cup: float
    sweep: float = 0.0

    def scaled(self, k: float) -> Petal:
        return replace(self, midrib=tuple((x * k, z * k) for x, z in self.midrib), width=self.width * k,
                       sweep=self.sweep * k)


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
    u = np.linspace(0, 1, math.ceil(along[-1] / RINGS_MM))
    out, up = curve(u).T
    turn = math.radians(p.toward)
    ahead, left = np.array([math.cos(turn), math.sin(turn), 0]), np.array([-math.sin(turn), math.cos(turn), 0])
    points = np.asarray(p.foot) + out[:, None] * ahead + up[:, None] * [0, 0, 1] + (p.sweep * u ** 2)[:, None] * left
    tangent = unit(np.gradient(points, axis=0))
    flat = np.cross(tangent, left)                       # out of the face, before the sweep turns the petal
    side = unit(np.cross(flat, tangent))
    return u, points, tangent, np.cross(tangent, side)


def section(p: Petal, half: float) -> np.ndarray:
    """One closed section of a petal, (across, out of the face): a cupped sheet, midrib and veins on its face, round
    edges."""
    half = max(half - EDGE / 2, .02)                     # the round edge makes up the rest
    x = np.linspace(-half, half, ACROSS)
    v = x / half
    cup = p.cup * half / (half + FLAT_BELOW)
    middle = np.stack([x, cup * half * v ** 2], 1)
    out = unit(np.stack([-2 * cup * v, np.ones(ACROSS)], 1))
    thick = (BODY - (BODY - EDGE) * v ** 2) / 2
    full = min(1.0, half / 2)                            # ridge and veins run out where the petal is narrow
    ridge = RIB_HEIGHT * full * np.exp(-(x / (RIB_WIDTH * (.4 + .6 * full))) ** 2)
    veins = sum(VEIN_DEPTH * full * np.exp(-((np.abs(v) - at) / VEIN_WIDTH) ** 2) for at in VEINS)
    face = middle + out * (thick + ridge - veins)[:, None]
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


def petal(p: Petal) -> m3d.Manifold:
    u, points, ahead, out = midrib(p)
    half = p.width / 2 * CubicSpline(*np.transpose(OUTLINE))(u)
    across = np.cross(out, ahead)
    flat = np.stack([section(p, h) for h in half])
    loops = points[:, None] + flat[..., :1] * across[:, None] + flat[..., 1:] * out[:, None]
    return skin(p.name, capped(loops, ahead[-1], EDGE / 2))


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


def root_ring(at: tuple, radius: float, half_width: float, half_height: float) -> m3d.Manifold:
    """The ring that the petals grow out of: open in the middle for light and cleaning."""
    oval = m3d.CrossSection.circle(1.0, 64).scale((half_width, half_height)).translate((radius, 0))
    return m3d.Manifold.revolve(oval, math.ceil(2 * np.pi * (radius + half_width) / RINGS_MM)).translate(at)


# --- the bloom ------------------------------------------------------------------------------------------------------

BLOOM_JOINT = 10.6               # from the bloom's middle to its eyes
BLOOM_ROOT = ((0, 0, .45), 5.6, 1.25, .85)           # root ring: middle, radius, half width, half height
BLOOM_STONE_FOOT = .75           # height of the bezel's foot
LEAN = 0.9                       # mm the petals' tips bend up towards the light, most at the sides
LONGER_BELOW = .16               # the lower petals are this much longer, the upper ones shorter: the bloom hangs
WHORLS = (                       # name, petals, first one's direction, foot (radius, height), midrib, width, cup
    ('outer', 8, 0.0, (5.6, .35), ((0, 0), (2.4, 1.3), (5.6, 3.3), (8.7, 4.4), (11.4, 3.4)), 8.8, .40),
    ('middle', 8, 22.5, (5.7, .8), ((0, 0), (1.5, 1.7), (3.9, 4.2), (6.2, 5.5), (8.6, 4.8)), 7.5, .46),
    ('inner', 8, 0.0, (5.9, 1.0), ((0, 0), (.5, 1.8), (1.6, 4.1), (3.0, 5.6), (5.1, 5.5)), 5.0, .50))
STAMENS, STAMEN_D, ANTHER_D = 24, .75, 1.05


def whorl(name: str, count: int, first: float, foot: tuple, line: tuple, width: float, cup: float) -> list[Petal]:
    out = []
    for i in range(count):
        toward = first + 360 * i / count
        a = math.radians(toward)
        p = Petal(f'{name} petal {i + 1}', (foot[0] * math.cos(a), foot[0] * math.sin(a), foot[1]), toward, line, width,
                  cup, LEAN * math.cos(a))
        out.append(p.scaled(1 - LONGER_BELOW * math.sin(a)))
    return out


def stamens(bezel: Part) -> m3d.Manifold:
    """Filaments fused to the bezel's wall, each with its anther under the lip, where the setter's tool still passes."""
    wall = STONE / 2 + bezel.meta['wall']
    lip = BLOOM_STONE_FOOT + bezel.meta['height']
    out = []
    for i in range(STAMENS):
        a = 2 * np.pi * (i + .5) / STAMENS
        away = np.array([math.cos(a), math.sin(a), 0])
        line = [away * (wall - .12) + [0, 0, .9], away * (wall + .03) + [0, 0, 2.6],
                away * (wall + .3) + [0, 0, lip - 1.1]]
        ball = m3d.Manifold.sphere(ANTHER_D / 2, 48).translate(line[-1].tolist())
        out += [bar(f'stamen {i + 1}', line, [STAMEN_D] * 3, 32), ball]
    return m3d.Manifold.batch_boolean(out, m3d.OpType.Add)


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
    bezel = bezel_at(STONE, 0, 0, BLOOM_STONE_FOOT)
    end = BLOOM_JOINT - eye_reach()
    arms = [bar(f'arm {side:+d}', [(side * 5.6, 0, .2), (side * 8, 0, 0), (side * end, 0, 0)],
                [STEM, STEM_END + .2, EYE_FOOT]) for side in (-1, 1)]
    petals = [petal(p) for w in WHORLS for p in whorl(*w)]
    metal, stones = united('bloom', [root_ring(*BLOOM_ROOT), stamens(bezel), *arms, *petals], bezel)
    return necklaces.Casting(metal, stones, left=(-end, 0, 0), right=(end, 0, 0))


# --- the palmettes --------------------------------------------------------------------------------------------------

EYE_FOOT = 1.15                  # thickness of a stem where it meets its eye
HUB = (4.6, -.7)                 # the accent stone, seen from the inner eye: a little below the line of the joints
ACCENT_FOOT = .55                # height of the accent's bezel
PALMETTE_ROOT = .3, .75, .75     # root ring: height of its middle, half width, half height
SPAN = 24.0                      # from eye to eye of the inner palmette
PALMETTES = {'inner': 1.0, 'outer': .78}             # size of each, against the drawing below
SPRAY = (                        # name, direction, height of the foot, midrib, width, cup, sweep
    ('front', -7.0, 1.0, ((0, 0), (5, 1.5), (11, 2.9), (17, 3.5), (23.2, 3.1)), 7.8, .38, 4.4),
    ('low', -40.0, .45, ((0, 0), (4, 1.0), (9, 2.0), (13, 2.3), (17, 2.0)), 7.0, .38, 3.0),
    ('high', 30.0, .45, ((0, 0), (4, 1.0), (8, 1.9), (11.5, 2.2), (15, 1.9)), 6.4, .38, -2.2),
    ('low wing', -78.0, .1, ((0, 0), (3, .7), (6.5, 1.4), (9, 1.6), (11.5, 1.3)), 5.8, .38, 3.4),
    ('high wing', 72.0, .1, ((0, 0), (3, .7), (5.5, 1.3), (7.7, 1.5), (9.8, 1.2)), 5.2, .38, -2.8))


def palmette(which: str) -> necklaces.Casting:
    """A spray of petals to the right of the bloom, grown from one accent stone. Its long petal covers a joint."""
    k, d = PALMETTES[which], ACCENT[which]
    x, y, span = HUB[0], HUB[1], HUB[0] + (SPAN - HUB[0]) * k
    bezel = bezel_at(d, x, y, ACCENT_FOOT)
    r = d / 2 + bezel.meta['wall'] - .25                # the petals grow from under the bezel's wall
    solids = [root_ring((x, y, PALMETTE_ROOT[0]), r, *PALMETTE_ROOT[1:])]
    for name, toward, foot, line, width, cup, sweep in SPRAY:
        a = math.radians(toward)
        at = (x + r * math.cos(a), y + r * math.sin(a), foot)
        solids.append(petal(Petal(f'{which} {name} petal', at, toward, line, width, cup, sweep).scaled(k)))
    left, right = eye_reach(), span - eye_reach()
    solids += [bar(f'{which} root', [(left, 0, 0), (left + 1.2, -.1, 0), (x - r, y, .2)], [EYE_FOOT, STEM_END, STEM]),
               bar(f'{which} stem', [(x + r, y, .2), ((x + span) / 2, y - .5, .25), (right, 0, 0)],
                   [STEM, STEM, EYE_FOOT])]
    metal, stones = united(f'{which} palmette', solids, bezel)
    return necklaces.Casting(metal, stones, left=(left, 0, 0), right=(right, 0, 0))


def mirrored(c: necklaces.Casting) -> necklaces.Casting:
    def flip(p: tuple) -> tuple:
        return -p[0], p[1], p[2]
    return replace(c, solid=c.solid.mirror((1, 0, 0)), left=flip(c.right), right=flip(c.left),
                   stones=tuple(replace(s, position=flip(s.position), direction=flip(s.direction)) for s in c.stones))


# --- the necklace ---------------------------------------------------------------------------------------------------

def collar() -> necklaces.Necklace:
    inner, outer = palmette('inner'), palmette('outer')
    front = (mirrored(outer), mirrored(inner), bloom(), inner, outer)
    n = necklaces.make(necklaces.Order('bib', LENGTH, KARAT, CHAIN, parts=front))
    stiff = stiff_joints(n, len(front))
    if stiff:
        raise ValueError('drape: ' + '; '.join(stiff))
    return n


def ring_middle(n: necklaces.Necklace, name: str) -> np.ndarray:
    return np.reshape(n.body(name).solid.bounding_box(), (2, 3)).mean(0)


def stiff_joints(n: necklaces.Necklace, sections: int) -> list[str]:
    """The joints of the front that cannot turn by DRAPE without metal on metal."""
    out = []
    for i in range(1, sections):
        a, b = n.body(f'section_{i}').solid, n.body(f'section_{i + 1}').solid
        middle = ring_middle(n, f'section_ring_{i}')
        for axis, deg in DRAPE:
            shared = joints.check.overlap(a, b.transform(joints.rotation_about(middle, axis, deg)))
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
