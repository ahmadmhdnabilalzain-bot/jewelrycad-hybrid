"""glbr0031 from its photo: a princess line bracelet in rose gold, 28 linked box settings and a three-stone box clasp.

Run from the repo root:  python agent/pieces/glbr0031/build.py photo.png out_dir

Flat working frame (s, y, r): s along the bracelet measured at the centreline radius R0, y across it (the photo's up),
r the distance from the wrist's axis. `flow` bends it round the wrist: the photo shows the piece bent like that, its
edges are curved and its gaps radial. Stones and their seats are placed after the bend and stay flat.
Every size is read on the photo through the camera of `CAMERA` unless its comment names a rule.
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))

import export
import seats
import stone_policy
from bench import checklist, look
from bench.camera import Camera
from bench.live import Part
from bench.piece import Piece, own_photo
from cad.bracelets import model, seat
from final_check import ReadStones
from joints.base import rivet, union

LENGTH = 180.0                   # ordered, at the centreline of the closed bracelet
R0 = LENGTH / (2 * math.pi)
UNITS = 31.2253                  # round the loop in link pitches: 28 links, the clasp takes the other 3.2253
LINKS, FIRST = 28, -14           # links lie in pitches -14 .. 14, the front seam of the photo at 0
PITCH = LENGTH / UNITS
CLASP = LENGTH - LINKS * PITCH
CAMERA = dict(turn=(0.2818, -0.0320, -0.0045), dist=174.74, px_per_mm=45.3049, cx=1683.73, cy=1618.80)
PHOTO_PX = 3367

STONE = 5.5                      # princess, 312 px of the 340 px front pitch: the calibrated 5.5 mm
KIND, KARAT, COLOUR = 'cz', 18, 'rose'
# The zirconias are cast in place (agent/skills/stones.md): fit of the seat and hole under the culet are the policy's
SEAT = stone_policy.construction_rules(KIND, 'princess', STONE, KARAT, 'prong', True, gold_colour=COLOUR)['seat_params']
HOLE_D = SEAT['hole_ratio'] * STONE          # 2.48 mm (ST-E08)
DIAMOND_MAX = stone_policy.STONE_TYPES['diamond_natural']['cip_max_mm']
REMARKS = (
    f'Stones: 31 cubic zirconias, princess {STONE} mm, pressed into the print and cast in place. The claws are drawn '
    'closed over the stones; after casting inspect every stone and tighten the claws.',
    f'Diamonds of {STONE} mm need another claw: they may be cast in place only up to {DIAMOND_MAX:g} mm, and these '
    'claws leave a setter less than 0.45 mm of metal beside the girdle. Do not set diamonds in this model.',
    'Rose gold with stones in place is high risk: no early quench, cool slowly in the flask. Cast one test link first.',
)
GIRDLE = 30.6                    # radius of the girdle plane
BACK, FRONT, HALF = 26.37, 31.15, 3.2      # back face, claw faces, half the width
WALL = 0.8                       # frame seen from the back
CLAW = 1.06                      # square claw pads (1.15 mm on the front face)
RAIL = (28.95, 30.1)             # the upper side rail; below it the long side window
EDGE = 0.07                      # the broken edge of every bar
GAP = 0.33                       # between links: 0.30 at the back face (findings.MIN_CLEARANCE); the photo has 0.22

EYE_HALF = 0.6                   # link strap, 1.2 mm wide in the photo
STRAP, RUN, BAR = 0.55, 0.32, 0.65   # strap metal, running gap (MIN_CLEARANCE), the bar it goes round
EYE_AT = 0.7                     # centre of the strap's bend inside the next link
EYE_R = STRAP + RUN + BAR / 2
EYE_Z = BACK + EYE_R

BOX_A = -CLASP / 2 + GAP / 2     # the clasp's long half, two stones, from here to the mouth
BOX_HALF, BOX_WALL = 3.45, 0.95  # the clasp stands wider than the links
MOUTH = -CLASP / 2 + 2.2253 * PITCH
BOX_END = MOUTH - GAP / 2
STONE_IN = 3.44                  # clasp stones from the ends of the long half
TONGUE = (27.24, 27.72)           # the spring lies between the back frame and the stones' tips
BACK_T = 0.56                    # back frame of the long half: the tongue runs 0.3 over it
TAB_LOW, PRESS = 1.6, 0.6       # the catch tab hangs down to here; travel of the button
STRAP_S = (4.55, 7.15)           # safety strap, from the long half's end


def rbox(s, y, r, edge: float = EDGE) -> m3d.Manifold:
    """A bar between three (low, high) ranges, its edges broken at 45 degrees (polishing rounds them)."""
    lo, hi = np.array([s[0], y[0], r[0]]), np.array([s[1], y[1], r[1]])
    if np.any(hi - lo <= 2 * edge):
        raise ValueError(f'glbr0031 bar: no room for {edge} mm edges in s {s}, y {y}, r {r}')
    corners = []
    for k in range(4):                 # the corners of each broken face, then where three broken edges meet
        a, b = (lo + edge, hi - edge) if k < 3 else (lo + edge / 2, hi - edge / 2)
        if k < 3:
            a[k], b[k] = lo[k], hi[k]
        corners += [(x, u, v) for x in (a[0], b[0]) for u in (a[1], b[1]) for v in (a[2], b[2])]
    return m3d.Manifold.hull_points(np.array(corners))


def flow(solid: m3d.Manifold, angle: float) -> m3d.Manifold:
    """The flat part bent round the wrist, its s = 0 at `angle`."""
    def bend(p):
        q = np.array(p)
        a = p[:, 0] / R0 + angle
        q[:, 0], q[:, 2] = p[:, 2] * np.sin(a), p[:, 2] * np.cos(a)
        return q
    clean = solid.as_original().simplify(1e-3)      # one face per plane, or the bend folds the slivers between bars
    return clean.refine_to_length(0.6).warp_batch(bend)


def stone_at(s: float, angle: float) -> export.Stone:
    a = s / R0 + angle
    return export.Stone('princess', (STONE, STONE), (GIRDLE * math.sin(a), 0.0, GIRDLE * math.cos(a)),
                        (math.sin(a), 0.0, math.cos(a)), 'prong', (math.cos(a), 0.0, -math.sin(a)))


def both(y0: float, y1: float) -> tuple:
    return (y0, y1), (-y1, -y0)


def claws(s0: float, s1: float, half: float = HALF) -> list:
    """Four square claws round the stone that sits between s0 and s1, on posts that reach the back frame."""
    out = []
    for s in ((s0, s0 + CLAW), (s1 - CLAW, s1)):
        out += [rbox(s, y, (RAIL[0], FRONT)) for y in both(half - CLAW, half)]
        out += [rbox(s, y, (BACK, RAIL[1])) for y in both(half - WALL, half)]
    return out


def slot() -> m3d.Manifold:
    """What the neighbour's strap needs of an end wall at s = 0 (its outer face): a slot, open to the back."""
    half = EYE_HALF + RUN
    return m3d.Manifold.cube([WALL + 1.0, 2 * half, EYE_Z + EYE_R + RUN - BACK + 1]).translate([-0.5, -half, BACK - 1])


def bar(s: float) -> m3d.Manifold:
    return rbox((s, s + WALL), (-EYE_HALF - RUN - 0.4, EYE_HALF + RUN + 0.4), (EYE_Z - BAR / 2, EYE_Z + BAR / 2), 0.1)


def eye(s: float) -> m3d.Manifold:
    """The closed strap that leaves the end face at s, goes round the next link's bar and comes back: one rounded
    section swept round a stadium whose near bend is buried in the end wall."""
    bend, soft, half = EYE_R - STRAP / 2, 0.12, np.array([STRAP / 2, EYE_HALF])
    near, far, turn = EYE_R - WALL + 0.02, GAP + EYE_AT, np.linspace(-np.pi / 2, np.pi / 2, 41)
    path = [(far, a) for a in turn] + [(near, a + np.pi) for a in turn]
    corner = np.linspace(0, np.pi / 2, 13)
    section = np.array([(half - soft) * sign + soft * np.array([np.cos(q + a), np.sin(q + a)])
                        for q, sign in ((0, (1, 1)), (np.pi / 2, (-1, 1)), (np.pi, (-1, -1)), (1.5 * np.pi, (1, -1)))
                        for a in corner])
    rings = [np.c_[c + (bend + section[:, 0]) * np.cos(a), section[:, 1], EYE_Z + (bend + section[:, 0]) * np.sin(a)]
             for c, a in path]
    n, k = len(path), len(section)
    i, j = (g.ravel() for g in np.meshgrid(np.arange(n), np.arange(k), indexing='ij'))
    p, q, u, v = i * k + j, (i + 1) % n * k + j, i * k + (j + 1) % k, (i + 1) % n * k + (j + 1) % k
    ring = m3d.Manifold(m3d.Mesh(np.vstack(rings).astype(np.float32),
                                 np.vstack([np.c_[p, u, q], np.c_[q, u, v]]).astype(np.uint32)))
    if ring.status() != m3d.Error.NoError or ring.volume() <= 0:
        raise ValueError(f'glbr0031 strap: not a solid ({ring.status()}, {ring.volume():.3f} mm3)')
    return ring.translate([s, 0, 0])


def link() -> m3d.Manifold:
    """One link over s = 0 .. PITCH, flat, its seat not yet cut."""
    s0, s1 = GAP / 2, PITCH - GAP / 2
    wall = rbox((s0, s0 + WALL), (-HALF, HALF), (BACK, RAIL[1])) - slot().translate([s0, 0, 0])
    parts = [*claws(s0, s1), wall, bar(s0), rbox((s1 - WALL, s1), (-HALF, HALF), (BACK, RAIL[1])), eye(s1)]
    for y in both(HALF - WALL, HALF):
        parts += [rbox((s0, s1), y, RAIL), rbox((s0, s1), y, (BACK, BACK + WALL))]
    return union(parts)


# --- the clasp, flat, s = 0 at its middle ------------------------------------------------------------------------

def clasp_box() -> m3d.Manifold:
    """The long half: two stones, open back, the catch tab, the button's slot, the hinge of the safety."""
    s0, s1 = BOX_A, BOX_END
    a, b = clasp_stones()[:2]
    middle = (a + b) / 2
    parts = [*claws(s0, middle - 0.08, BOX_HALF), *claws(middle + 0.08, s1, BOX_HALF),
             *[rbox((s, s + WALL), (-BOX_HALF, BOX_HALF), (BACK, RAIL[1])) for s in (s0, s1 - WALL)],
             rbox((middle - 0.5, middle + 0.5), (-BOX_HALF, BOX_HALF), (RAIL[0], RAIL[1])),
             rbox((s0, s1), (-BOX_HALF, BOX_HALF), (BACK, BACK + BACK_T))
             - m3d.Manifold.cube([s1 - s0 - 2 * WALL, 2 * (BOX_HALF - BOX_WALL), 3]).translate(
                 [s0 + WALL, BOX_WALL - BOX_HALF, BACK - 1])]
    parts += [rbox((s0, s1), y, (BACK, RAIL[1])) for y in both(BOX_HALF - BOX_WALL, BOX_HALF)]
    clear = [slot().translate([s0, 0, 0]), along(s0 + STRAP_S[0] - PLAY, s0 + STRAP_S[1] + PLAY, KNUCKLE_R + RUN),
             m3d.Manifold.cube([WALL + 1.0, TAB_LOW + 2.4, 1.2]).translate([s1 - WALL - 0.5, -2.4, BACK + BACK_T]),
             m3d.Manifold.cube([1.14 + 0.5, 5, 1.2]).translate([s1 - 1.14, 0.2, BACK + BACK_T])]
    room = m3d.Manifold.cube([s1 - s0 - 2 * WALL, 2 * (BOX_HALF - BOX_WALL) - 0.02, 1.3]).translate(
        [s0 + WALL, 0.01 - (BOX_HALF - BOX_WALL), BACK + BACK_T])
    body = union(parts) - union([*clear, room])
    tab = rbox((s1 - 2.4, s1 - 1.2), (TAB_LOW, BOX_HALF - 0.2), (BACK + 0.1, 28.1), 0.15)
    return union([body, bar(s0), tab, *safety_knuckles()])


def clasp_stones() -> tuple:
    return BOX_A + STONE_IN, BOX_END - STONE_IN, (MOUTH + CLASP / 2) / 2


def tongue() -> m3d.Manifold:
    """The U-shaped spring: rooted in the short half (lower arm), round, and back to the catch step and the button."""
    turn, m = BOX_A + 2.3, BOX_END
    outer, inner = [], []
    for t in np.linspace(-np.pi / 2, np.pi / 2, 25):      # the bend, low enough to follow the step out under the tab
        outer.append((turn + 1.7 * (1 - np.cos(t)), -0.25 + 1.83 * np.sin(t)))
        inner.append((turn + 0.6 + 1.1 * (1 - np.cos(t)), -0.025 + 1.025 * np.sin(t)))
    root = [(m + 2.1, -1.05), (m + 2.1, -2.08)]
    step = [(m - 4.3, 1.58), (m - 3.5, 2.08), (m - 2.72, 2.08), (m - 2.72, 1.28), (m + 0.02, 1.28),
            (m + 0.02, 0.5), (m - 2.2, 0.5), (m - 3.2, 1.0)]
    outline = [*root, *outer, *step, *inner[::-1]]
    flat = m3d.CrossSection([np.array(outline)[::-1]], m3d.FillRule.NonZero)
    flat = flat.offset(-0.12, m3d.JoinType.Round, 2.0, 96).offset(0.24, m3d.JoinType.Round, 2.0, 96).offset(
        -0.12, m3d.JoinType.Round, 2.0, 96)
    blade = flat.extrude(TONGUE[1] - TONGUE[0]).translate([0, 0, TONGUE[0]])
    foot = rbox((MOUTH + GAP / 2 + 0.1, MOUTH + 2.0), (-2.08, -1.05), (BACK + 0.1, TONGUE[1]))
    neck = rbox((m - 0.8, m), (0.6, BOX_HALF + PRESS + 0.6), TONGUE)
    return union([blade, foot, neck, button(m)])


def button(s: float) -> m3d.Manifold:
    """The scalloped thumb piece over the seam: five lobes along a 4.4 mm shell."""
    z, y = sum(TONGUE) / 2, BOX_HALF + PRESS + 0.05
    ball = m3d.Manifold.sphere(1.0, 96)
    shell = ball.scale([2.2, 0.7, 0.95]).translate([0, 0.7, 0])
    lobes = [ball.scale([0.5, h, 1.0]).translate([x, 0.75, 0])
             for x, h in ((-1.5, 0.5), (-0.7, 0.85), (0.0, 0.65), (0.7, 0.85), (1.5, 0.5))]
    cut = m3d.Manifold.cube([6, 1, 4], True).translate([0, -0.4, 0])
    return (union([shell, *lobes]) - cut).translate([s, y, z])


def clasp_short() -> m3d.Manifold:
    """The short half: one stone over a floor with a hole for the investment, the tongue's root, the first strap."""
    s0, s1 = MOUTH + GAP / 2, CLASP / 2 - GAP / 2
    hole = m3d.Manifold.cylinder(2.0, HOLE_D / 2, HOLE_D / 2, 128).translate([clasp_stones()[2], 0, BACK - 0.4])
    parts = [*claws(s0, s1, BOX_HALF), eye(s1), tongue(),
             rbox((s0, s1), (-BOX_HALF, BOX_HALF), (BACK + 0.45, BACK + 0.83)) - hole]
    parts += [rbox((s, s + WALL), (-BOX_HALF, BOX_HALF), (BACK, RAIL[1])) for s in (s0, s1 - WALL)]
    parts += [rbox((s0, s1), y, (BACK, RAIL[1])) for y in both(BOX_HALF - BOX_WALL, BOX_HALF)]
    return union(parts)


PIN_D, PIN_HOLE, KNUCKLE_R, PLAY = 0.8, 1.01, 0.9, 0.36      # a 0.8 mm rivet and its bore
AXIS = (BOX_HALF + 0.9, BACK + 0.75)                 # (y, r) of the safety's hinge, on the top face near the back
KNUCKLE = 1.05


def along(s0: float, s1: float, r: float, seg: int = 96) -> m3d.Manifold:
    return m3d.Manifold.cylinder(s1 - s0, r, r, seg).rotate([0, 90, 0]).translate([s0, *AXIS])


def safety_knuckles() -> list:
    a, b = BOX_A + STRAP_S[0], BOX_A + STRAP_S[1]
    out = []
    for s0, s1 in ((a - PLAY - KNUCKLE, a - PLAY), (b + PLAY, b + PLAY + KNUCKLE)):
        foot = rbox((s0, s1), (BOX_HALF - 0.4, AXIS[0]), (AXIS[1] - 0.65, AXIS[1] + KNUCKLE_R))
        out.append(along(s0, s1, KNUCKLE_R) + foot - along(s0 - 1, s1 + 1, PIN_HOLE / 2))
    return out


def safety() -> tuple:
    """(strap, bought pin): it folds over the back, hooks under the lower side with a lip for the thumb below.
    Its peg stands inside the tongue's bend, so a tongue whose spring has let go still cannot leave the box."""
    a, b = BOX_A + STRAP_S[0], BOX_A + STRAP_S[1]
    plate = (BACK - RUN - 0.9, BACK - RUN)
    low = -BOX_HALF - RUN - 0.9
    parts = [along(a, b, KNUCKLE_R), rbox((a, b), (low - 1.0, AXIS[0] + 0.55), plate, 0.15),
             rbox((a, b), (AXIS[0] - 0.4, AXIS[0] + KNUCKLE_R), (plate[0], AXIS[1]), 0.15),
             rbox((a, b), (low, low + 0.9), (plate[0], BACK + 2.2), 0.15),
             rbox((a + 0.5, a + 1.4), (-0.65, 0.45), (plate[0] + 0.2, TONGUE[1]), 0.1)]
    strap = union(parts) - along(a - 1, b + 1, PIN_HOLE / 2)
    half = (b - a) / 2 + PLAY + KNUCKLE
    return strap, rivet(half, PIN_HOLE, PIN_D).translate([(a + b) / 2, *AXIS])


# --- the piece ---------------------------------------------------------------------------------------------------

def seated(solid: m3d.Manifold, stones: list, name: str) -> m3d.Manifold:
    for s in stones:
        solid = solid - seat.gem_solid(s, SEAT['fit_mm'])
    solid = solid.as_original().simplify(5e-4)
    bodies = [b for b in solid.decompose() if b.volume() > 0.01]
    if len(bodies) != 1:
        raise ValueError(f'glbr0031 {name}: {len(bodies)} separate pieces {[round(b.volume(), 2) for b in bodies]}')
    return bodies[0]


def clasp_angle() -> float:
    """The clasp's middle, opposite the front."""
    return math.pi + (UNITS / 2 - LINKS / 2 - CLASP / PITCH / 2) * PITCH / R0


def bracelet() -> model.Piece:
    parts, stones = [], []
    flat, step = link(), PITCH / R0
    one, seat_stone = flow(flat, 0.0), stone_at(PITCH / 2, 0.0)
    one = seated(one, [seat_stone], 'link')
    for i in range(LINKS):
        a = (FIRST + i) * step
        parts.append((f'link_{i + 1:02d}', one.rotate([0, math.degrees(a), 0])))
        stones.append(stone_at(PITCH / 2, a))
    back = clasp_angle()
    gems = [stone_at(s, back) for s in clasp_stones()]
    parts.append(('clasp_box', seated(flow(clasp_box(), back), gems[:2], 'clasp box')))
    parts.append(('clasp_tongue', seated(flow(clasp_short(), back), gems[2:], 'clasp tongue')))
    strap, pin = (flow(x, back) for x in safety())
    parts.append(('safety', seated(strap, [], 'safety')))
    names = [n for n, _ in parts[:LINKS + 2]]
    links = [*zip(names, names[1:]), (names[-1], names[0]), ('clasp_box', 'safety_pin'), ('clasp_box', 'safety')]
    return model.Piece('tennis', parts, LENGTH, LENGTH, [*stones, *gems], [('safety_pin', pin)], links,
                       [{'item': 'hinge pin wire', 'spec': f'{PIN_D} mm, riveted', 'karat': 18, 'qty': 1}])


def photo_camera() -> Camera:
    c = CAMERA
    return Camera(Rotation.from_rotvec(c['turn']).as_matrix(), c['dist'], c['px_per_mm'] * c['dist'], c['cx'], c['cy'],
                  PHOTO_PX, PHOTO_PX)


# --- the parts of the live bench: each is computed again only when what it is made of changes -----------------------

def links_part() -> m3d.Manifold:
    one = seated(flow(link(), 0.0), [stone_at(PITCH / 2, 0.0)], 'link')      # one link cut, then turned round the wrist
    return m3d.Manifold.compose([one.rotate([0, math.degrees((FIRST + i) * PITCH / R0), 0]) for i in range(LINKS)])


def clasp_box_part() -> m3d.Manifold:
    back = clasp_angle()
    return seated(flow(clasp_box(), back), [stone_at(s, back) for s in clasp_stones()[:2]], 'clasp box')


def clasp_tongue_part() -> m3d.Manifold:
    back = clasp_angle()
    return seated(flow(clasp_short(), back), [stone_at(clasp_stones()[2], back)], 'clasp tongue')


def safety_part() -> m3d.Manifold:
    return seated(flow(safety()[0], clasp_angle()), [], 'safety')


def pin_part() -> m3d.Manifold:
    return flow(safety()[1], clasp_angle())


def stones_part() -> list:
    step, back = PITCH / R0, clasp_angle()
    return [*[stone_at(PITCH / 2, (FIRST + i) * step) for i in range(LINKS)], *[stone_at(s, back) for s in clasp_stones()]]


def parts(photo) -> list[Part]:
    made = [('links', links_part), ('clasp_box', clasp_box_part), ('clasp_tongue', clasp_tongue_part),
            ('safety', safety_part), ('pin', pin_part)]
    return [*[Part(name, make, material=COLOUR) for name, make in made], Part('stones', stones_part)]


def camera_of(photo) -> Camera:
    return photo_camera()


def build(photo) -> Piece:
    own_photo(photo, '3367x3367:0000000000000000000000b803971c'
                   '473e030a4f025800000000000000000000000000000000000000001d00ec60e0b8c07cf4b03da000000000000000000000')
    made = bracelet()
    order = checklist.Order('bracelet', f'{KARAT}k', COLOUR, bodies=len(made.parts), design='glbr0031',
                            length_mm=LENGTH, built_length_mm=made.size_mm, stone=KIND, before_casting=True)
    pins = tuple((n, seats.manifold_to_trimesh(m)) for n, m in made.hardware)
    return Piece(seats.manifold_to_trimesh(made.metal()), made.stones, order, photo_camera(),
                 [ReadStones('centre', 'princess', 31, STONE)], pins, made, remarks=REMARKS)


def pictures(photo, piece: Piece, out: Path) -> None:
    import trimesh
    gems = look.gems(piece.stones)
    over = look.outline(photo, piece.camera, trimesh.util.concatenate([piece.metal, *gems]))
    over['image'].save(out / 'outline.png')
    print('outline', over['overlap'])
    shown = trimesh.util.concatenate([piece.metal, *[m for _, m in piece.findings]])
    views = look.render(shown, gems, piece.camera, out / 'views', 'rose', size=1000, samples=16)
    look.sheet(photo, views).save(out / 'sheet.jpg', quality=52, optimize=True)


def main(photo: str, out: str, what: str = 'all') -> int:
    out, t = Path(out), time.time()
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    print(f'built in {time.time() - t:.0f} s, {len(piece.metal.faces)} faces, {piece.metal.volume:.0f} mm3')
    if what in ('all', 'look'):
        pictures(photo, piece, out)
    if what == 'look':
        return 0
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones,
                             findings=piece.findings, assembly=piece.assembly, remarks=piece.remarks)
    print('castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'], '| g', rep['grams'])
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:4]))
