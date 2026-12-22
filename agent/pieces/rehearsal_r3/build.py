"""Pair of granulated hoop earrings with domed rows, hand-built from one museum photo. Photo to signed-off pair.

    PYTHONPATH=engine python agent/pieces/rehearsal_r3/build.py <photo> <out> [standard|light]

Frame of one earring: the hoop lies in XZ, ring axis Y, front face -Y, back face +Y, +Z up. A place on the hoop
is (theta, phi): theta runs round the hoop (0 = +X, 90 = top, -90 = bottom), phi round the tube (0 = outer crest,
90 = front face). All shape numbers below were solved by least squares from 36 clicked domes, the disc's rim, the outline
and the disc's middle, both earrings of the photo as two views of one shape (mean miss 3 px on the 900 px photo).
"""
import sys
from dataclasses import dataclass
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine')]

import seats
from bench import checklist, crevices, forms, look
from bench.camera import Camera
from bench.piece import Piece

# --- shape, mm (solved on the photo, then scaled to the museum's 14 x 17) --------------------------------------------
HOOP_A, HOOP_B = 4.71, 6.14            # half axes of the tube's middle line: across, up
TUBE_R, TUBE_W = 1.70, 2.15            # half section of the tube: radial, along the ring axis (set by the see-through
SECTION_POWER = 1.7                    # opening in the photo; 2 = ellipse, lower pinches the sides and opens the hole)
BULB_R, BULB_W = 1.80, 0.10           # what the granulated end adds to them at the bottom
END_DEG = -95.0                        # where the tube stops at the disc
LEFT_END_DEG = 212.0                   # the other end stops here, hidden behind the disc: the ear goes into this gap
DISC_R, DISC_T = 3.90, 0.90            # radius and thickness of the end disc
SIZE_X, SIZE_Z = 14.0, 17.0            # the order: over all

# --- ornament (counted and sized on the photo) -----------------------------------------------------------------------
# A row of touching domes: phi, (first, last) theta, dome diameter at given thetas (graded as the photo's).
ROWS = (
    (84, (-24, 212), ((-24, 1.85), (40, 1.70), (100, 1.55), (212, 1.50))),     # front face, round the opening
    (4, (-18, 34), ((-18, 1.70), (34, 1.60))),                                 # outer side, front
    (-62, (-12, 24), ((-12, 1.30), (24, 1.20))),                               # outer side, far
    (-84, (-24, 212), ((-24, 1.85), (40, 1.70), (100, 1.55), (212, 1.50))),    # back face, never seen: mirrored
)
COLLARS = ((-40, 1.65, 10), (-82, 1.70, 10))     # theta, dome diameter, domes round the tube
DOME_RISE, DOME_DEEP = 0.19, 0.32      # of the diameter: how proud a dome stands, its half depth (low, broad domes)
DOME_PITCH = 1.08                      # of the diameter, along a row: a hair of skin shows between two
DOME_JITTER = 0.06                     # of the diameter: hand-made domes differ
GRANULE_D = 0.35                       # smallest bead the designers cast on a skin (gems_settings/README.md)
GRANULE_PITCH = 0.95                   # of the diameter, along a row and between rows: packed, they cast as one texture
GRANULE_ZONE = (-77.0, -45.0)          # theta, between the two collars
GRANULE_SINK = 0.30                    # of the diameter, into the skin so that they cast as one with it
BEADS, BEAD_D = 46, 0.50               # the disc's beaded rim
WIRE_D = 0.50                          # the plain wire inside it
RIDGE_H = 0.15                         # the soft ridge along the crown

# --- hidden side and weight (decisions) ------------------------------------------------------------------------------
POST_D = 0.90                          # hinged post across the gap, drawn wire (earring_findings.csv posts 0.76-0.90)
PIN_D = 0.65                           # hinge pin through the far end (riveted wire)
SLOT_W, SLOT_DEPTH = 1.00, 2.20        # the slot that takes the post's eye
CATCH_DEPTH = 0.55                     # blind seat for the post's tip in the back of the disc
WALL = 0.70                            # lightweight: wall of the hollow tube
VENT_D = 1.6                           # holes that let the investment out, on the back face
VENT_AT = (-10.0, 175.0)
SLIT_MM = 0.13                         # slits narrower than this are filled (twice the finest common resin pixel)
NEEDLE_MM = 0.0002                     # simplify after filling: collapses zero-area triangles, moves nothing visible
STEP = 0.05                            # field step, mm
SEG = 20                               # facets round a granule or a bar: narrower than the printer resolves
SEG_DISC = 48                          # round the disc's edge and its wire: detail_metrics bars 5 deg between wide facets
SEG_BEAD = 80                          # round a bead of the disc's rim, for the same bar

# --- the photo -------------------------------------------------------------------------------------------------------
PHOTO_PX = (900, 678)
SOLVED = {   # left and right earring: rotvec on the start view, ln(lens mm), ln(focal px), where the hoop's middle falls (px)
    'L': ((0.0487, -0.0592, -0.1175), 5.511, 8.3375, 326.34, 363.34),
    'R': ((-0.0635, -0.1908, -0.0876), 5.559, 8.389, 577.29, 362.13),
}


def _unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


class Hoop:
    """The tube's surface. kx, kz: scale of the middle line so that the built piece measures the ordered size."""

    def __init__(self, kx: float = 1.0, kz: float = 1.0):
        self.a, self.b = HOOP_A * kx, HOOP_B * kz

    def middle(self, deg):
        t = np.radians(deg)
        return np.stack([self.a * np.cos(t), np.zeros_like(t), self.b * np.sin(t)], -1)

    def half(self, deg):
        """(radial, axial) half section at theta."""
        t = np.radians(deg)
        in_bulb = (np.cos(t) > 0) & (np.sin(t) < 0)
        low = np.where(in_bulb, np.sin(t) ** 2, 0.0)
        thin = 1 - 0.15 * np.clip((np.asarray(deg, float) - 200) / 60, 0, 1)      # the far end tapers into the disc
        return (TUBE_R + BULB_R * low) * thin, (TUBE_W + BULB_W * low) * thin

    def frame(self, deg, phi):
        """(point on the skin, outward normal). The section is the superellipse |u/r|^p + |v/w|^p = 1."""
        t, p = np.radians(deg), np.radians(phi)
        n = _unit(np.stack([np.cos(t) / self.a, np.zeros_like(t), np.sin(t) / self.b], -1))
        r, w = self.half(deg)
        y = np.array([0.0, 1.0, 0.0])
        c, s = np.cos(p), np.sin(p)
        u = np.sign(c) * np.abs(c) ** (2 / SECTION_POWER)
        v = np.sign(s) * np.abs(s) ** (2 / SECTION_POWER)
        point = self.middle(deg) + n * (r * u)[..., None] - y * (w * v)[..., None]
        normal = _unit(n * (np.sign(u) * np.abs(u) ** (SECTION_POWER - 1) / r)[..., None]
                       - y * (np.sign(v) * np.abs(v) ** (SECTION_POWER - 1) / w)[..., None])
        return point, normal


def tube(hoop: Hoop, start: float, end: float, inset: float = 0.0) -> forms.Limb:
    deg = np.linspace(start, end, 73)
    r, w = hoop.half(deg)
    return forms.Limb(hoop.middle(deg), np.stack([w - inset, r - inset], 1), side=(0.0, 1.0, 0.0), power=SECTION_POWER)


def dome(hoop: Hoop, deg: float, phi: float, diameter: float) -> forms.Ball:
    point, n = hoop.frame(np.float64(deg), np.float64(phi))
    side = _unit(np.cross(n, (0.0, 1.0, 0.0) if abs(n[1]) < 0.9 else (1.0, 0.0, 0.0)))
    rise = diameter * DOME_RISE
    axes = (tuple(side), tuple(np.cross(n, side)), tuple(n))
    return forms.Ball(tuple(point + n * (rise - DOME_DEEP * diameter)),
                      (diameter / 2, diameter / 2, DOME_DEEP * diameter), axes)


def row_of_domes(hoop: Hoop, phi: float, span, sizes) -> list[tuple[float, float, float]]:
    """Domes side by side along a row: each next one a mean diameter further along the skin."""
    deg = np.linspace(*span, 600)
    point, _ = hoop.frame(deg, np.full_like(deg, phi))
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(point, axis=0), axis=1))]
    size = np.interp(deg, [t for t, _ in sizes], [d for _, d in sizes])
    out, at = [], 0.0
    while at <= run[-1]:
        t, d = float(np.interp(at, run, deg)), float(np.interp(at, run, size))
        out.append((t, float(phi), d))
        at += d * DOME_PITCH
    return out


def domes(hoop: Hoop) -> list[tuple[float, float, float]]:
    """(theta, phi, diameter) of every dome."""
    out = [q for phi, span, sizes in ROWS for q in row_of_domes(hoop, phi, span, sizes)]
    for deg, d, count in COLLARS:
        out += [(float(deg), float(phi), d) for phi in np.arange(count) * 360 / count]
    jitter = 1 + np.random.default_rng(3).uniform(-DOME_JITTER, DOME_JITTER, len(out))
    return [(t, p, d * float(k)) for (t, p, d), k in zip(out, jitter)]


def granules(hoop: Hoop) -> list[np.ndarray]:
    """Middles of the granules: close rows round the bulb, each row shifted half a step; none where a dome sits."""
    step = GRANULE_PITCH * GRANULE_D
    along = np.linspace(*GRANULE_ZONE, 200)
    crest = hoop.frame(along, np.zeros_like(along))[0]
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(crest, axis=0), axis=1))]
    taken = [(hoop.frame(np.float64(t), np.float64(p))[0], d) for t, p, d in domes(hoop)]
    out: list[np.ndarray] = []
    for i, at in enumerate(np.arange(0, run[-1], step * 0.87)):
        deg = np.full(721, np.interp(at, run, along))
        phi = np.linspace(0, 360, 721)
        point, normal = hoop.frame(deg, phi)
        round_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(point, axis=0), axis=1))]
        count = int(round_[-1] / step)
        marks = (np.arange(count) + 0.5 * (i % 2)) * round_[-1] / count
        for k in np.searchsorted(round_, marks).clip(0, 720):
            if all(np.linalg.norm(point[k] - c) > d / 2 for c, d in taken):
                out.append(point[k] + normal[k] * GRANULE_D * (0.5 - GRANULE_SINK))
    return out


def _sphere(centre, radius: float, seg: int = SEG) -> m3d.Manifold:
    return m3d.Manifold.sphere(radius, seg).translate([float(v) for v in centre])


def _capsule(p0, p1, radius: float, seg: int = SEG) -> m3d.Manifold:
    return m3d.Manifold.batch_hull([_sphere(p0, radius, seg), _sphere(p1, radius, seg)])


@dataclass(frozen=True)
class DiscFrame:
    centre: np.ndarray
    ahead: np.ndarray                  # square to the disc, towards the bulb
    up: np.ndarray                     # in the disc, towards the hoop's middle


def disc_frame(hoop: Hoop) -> DiscFrame:
    t = np.radians(END_DEG)
    ahead = _unit(np.array([-hoop.a * np.sin(t), 0.0, hoop.b * np.cos(t)]))
    up = np.cross(ahead, (0.0, 1.0, 0.0))
    return DiscFrame(hoop.middle(np.float64(END_DEG)), ahead, up if up[2] > 0 else -up)


def disc(hoop: Hoop) -> list[m3d.Manifold]:
    """The end plate, square to the tube at its end, with a plain wire and a ring of beads on the face the photo shows."""
    frame = disc_frame(hoop)
    centre, ahead = frame.centre, frame.ahead
    e1 = np.array([0.0, 1.0, 0.0])
    e2 = np.cross(ahead, e1)

    def at(angle: float, radius: float, lift: float) -> np.ndarray:
        return centre + radius * (np.cos(angle) * e1 + np.sin(angle) * e2) + lift * ahead
    round_ = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    plate = m3d.Manifold.batch_hull([_sphere(at(a, DISC_R - DISC_T / 2, 0.0), DISC_T / 2, SEG_DISC) for a in round_])
    wire = [_capsule(at(a, DISC_R - 0.85, DISC_T / 2), at(b, DISC_R - 0.85, DISC_T / 2), WIRE_D / 2,
                     SEG_DISC)
            for a, b in zip(round_, np.roll(round_, -1))]
    beads = [_capsule(at(a, DISC_R - 0.38, DISC_T * 0.30), at(a, DISC_R - 0.10, DISC_T * 0.18), BEAD_D / 2, SEG_BEAD)
             for a in np.linspace(0, 2 * np.pi, BEADS, endpoint=False)]
    return [plate, *wire, *beads]


@dataclass(frozen=True)
class Closure:
    """The hinged post: pivot in the far end's slot, tip seated in the back face of the disc."""
    pivot: np.ndarray
    tip: np.ndarray                    # on the disc's back face
    along: np.ndarray                  # unit, pivot to tip


def closure(hoop: Hoop) -> Closure:
    end = hoop.middle(np.float64(LEFT_END_DEG))
    t = np.radians(LEFT_END_DEG)
    ahead = _unit(np.array([-hoop.a * np.sin(t), 0.0, hoop.b * np.cos(t)]))
    pivot = end - ahead * (SLOT_DEPTH - 0.8)
    face = disc_frame(hoop)
    tip = face.centre - face.ahead * (DISC_T / 2) + face.up * 1.0
    return Closure(pivot, tip, _unit(tip - pivot))


def _bar(p0, p1, diameter: float) -> m3d.Manifold:
    return _capsule(p0, p1, diameter / 2)


def closure_cuts(hoop: Hoop) -> list[m3d.Manifold]:
    """Slot and pin hole in the far end, the blind seat in the disc."""
    c = closure(hoop)
    y = np.array([0.0, 1.0, 0.0])
    side = _unit(np.cross(c.along, y))
    slot = m3d.Manifold.batch_hull([_sphere(c.pivot + c.along * u + side * v, SLOT_W / 2)
                                    for u in (-0.3, 3.0) for v in (-2.6, 0.1)])      # -v: opens outward, unseen
    pin = _bar(c.pivot - y * 4, c.pivot + y * 4, PIN_D)
    seat = _bar(c.tip - c.along * 1.0, c.tip + c.along * CATCH_DEPTH, POST_D + 0.05)
    return [slot, pin, seat]


def body(hoop: Hoop, light: bool) -> list[forms.Stroke]:
    work = [forms.Stroke(tube(hoop, END_DEG, LEFT_END_DEG), 'add', 0.0)]
    work += [forms.Stroke(dome(hoop, *q), 'add', 0.07) for q in domes(hoop)]
    crown = np.linspace(35, 150, 40)
    ridge = hoop.frame(crown, np.zeros_like(crown))[0]
    work.append(forms.Stroke(forms.Limb(ridge - hoop.frame(crown, np.zeros_like(crown))[1] * (0.45 - RIDGE_H), 0.45,
                                        side=(0.0, 1.0, 0.0)), 'add', 0.6))
    if light:
        work.append(forms.Stroke(tube(hoop, END_DEG + 14, LEFT_END_DEG - 26, WALL), 'cut', 0.1))
        for deg in VENT_AT:
            start = hoop.middle(np.float64(deg))
            out = start + (0.0, float(hoop.half(np.float64(deg))[1]) + 1.5, 0.0)
            work.append(forms.Stroke(forms.Limb([start, out], VENT_D / 2, side=(1.0, 0.0, 0.0)), 'cut', 0.05))
    return work


def earring(light: bool = False, kx: float = 1.0, kz: float = 1.0, step: float = STEP) -> trimesh.Trimesh:
    """One casting, hinge slot, pin hole and post seat cut."""
    hoop = Hoop(kx, kz)
    skin = seats.trimesh_to_manifold(forms.mesh(body(hoop, light), step)).simplify(0.0004)
    extras = disc(hoop) + [_sphere(q, GRANULE_D / 2) for q in granules(hoop)]
    metal = m3d.Manifold.batch_boolean([skin, *extras], m3d.OpType.Add)
    for cut in closure_cuts(hoop):
        metal = metal - cut
    parts = sorted(metal.decompose(), key=lambda m: -m.volume())
    if len(parts) > 1 and parts[1].volume() > 0.01:
        raise ValueError(f'earring: {len(parts)} separate bodies, the second has {parts[1].volume():.3f} mm3')
    return seats.manifold_to_trimesh(parts[0])


def sized(light: bool) -> tuple[trimesh.Trimesh, float, float]:
    """The casting at the ordered size: a coarse build is measured, the middle line scaled, then built fine."""
    kx = kz = 1.0
    for _ in range(2):
        ext = earring(False, kx, kz, step=0.095).extents
        kx += (SIZE_X - ext[0]) / (2 * HOOP_A)
        kz += (SIZE_Z - ext[2]) / (2 * HOOP_B)
    fine = earring(light, kx, kz)
    order = checklist.Order('earrings', '18k', 'yellow', design='rehearsal_r3')
    # close_solid, not close: only it simplifies what was filled; a filled slit can leave a needle the STL gate refuses
    solid, closed, left = crevices.close_solid(seats.trimesh_to_manifold(fine), [], order, SLIT_MM,
                                               simplify_mm=NEEDLE_MM)
    print(f"slits under {SLIT_MM} mm: {len(closed)} closed, {len(left)} left")
    return seats.manifold_to_trimesh(solid), kx, kz


def hinge_parts(kx: float, kz: float) -> trimesh.Trimesh:
    """The bought or bench-made post with its eye, and the hinge pin, shut."""
    c = closure(Hoop(kx, kz))
    y = np.array([0.0, 1.0, 0.0])
    half = float(Hoop(kx, kz).half(np.float64(LEFT_END_DEG))[1])            # riveted flush
    eye = m3d.Manifold.cylinder(SLOT_W - 0.1, 0.75, 0.75, 32, True).rotate([90, 0, 0]).translate([float(v) for v in c.pivot])
    post = _bar(c.pivot, c.tip + c.along * (CATCH_DEPTH - 0.1), POST_D) + eye
    post = post - _bar(c.pivot - y * 2, c.pivot + y * 2, PIN_D)
    pin = _bar(c.pivot - y * half, c.pivot + y * half, PIN_D - 0.05)
    return trimesh.util.concatenate([seats.manifold_to_trimesh(post), seats.manifold_to_trimesh(pin)])


def cameras() -> dict[str, Camera]:
    """The two solved cameras (one per earring of the photo)."""
    al = np.radians(50)
    towards = _unit(np.array([np.sin(al), -np.cos(al), 0.1]))
    right = np.array([np.cos(al), np.sin(al), 0.0])
    right = _unit(right - (right @ towards) * towards)
    start = np.stack([right, np.cross(towards, right), towards])
    out = {}
    for name, (turn, ldist, lfocal, cx, cy) in SOLVED.items():
        out[name] = Camera(Rotation.from_rotvec(turn).as_matrix() @ start, float(np.exp(ldist)), float(np.exp(lfocal)),
                           cx, cy, *PHOTO_PX)
    return out


def poses(cams: dict, shift: float) -> tuple:
    """Where each delivered casting (side by side at -shift, +shift) lies in the left earring's camera."""
    ref, out = cams['L'], []
    for name, x in (('L', -shift), ('R', shift)):
        cam = cams[name]
        k = cam.px_per_mm / ref.px_per_mm
        t = np.eye(4)
        t[:3, :3] = ref.rot.T @ cam.rot * k
        t[:3, 3] = ref.rot.T @ ((cam.cx - ref.cx) / ref.px_per_mm, -(cam.cy - ref.cy) / ref.px_per_mm, 0.0)
        home = np.eye(4)
        home[0, 3] = -x
        out.append(t @ home)
    return tuple(out)


def build(photo, light: bool = False) -> Piece:
    one, kx, kz = sized(light)
    shift = SIZE_X / 2 + 3
    pair = trimesh.util.concatenate([one.copy().apply_translation((x, 0, 0)) for x in (-shift, shift)])
    posts = tuple((f'hinged post {i}', hinge_parts(kx, kz).apply_translation((x, 0, 0)))
                  for i, x in enumerate((-shift, shift), 1))
    cams = cameras()
    name = 'rehearsal_r3_light' if light else 'rehearsal_r3'
    order = checklist.Order('earrings', '18k', 'yellow', bodies=2, design=name)
    remarks = (f'Fit after casting: 18k hinged post, wire {POST_D} mm with an eye in the {SLOT_W} mm slot, riveted pin '
               f'{PIN_D} mm; spring the tip into the seat in the disc.',
               'The two earrings are identical: the form is its own mirror image.')
    return Piece(pair, [], order, cams['L'], [], posts, poses=poses(cams, shift), remarks=remarks)


def main(photo: str, out: str, kind: str = 'standard') -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo, light=kind == 'light')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones,
                             findings=piece.findings, remarks=piece.remarks)
    print('castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'], '| g', rep['grams'])
    piece.camera.save(out / 'camera.json')
    look.beside_photo(photo, piece, out / 'views')[0].save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:4]))
