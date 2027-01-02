"""Pair of granulated hoop earrings with domed rows, hand-built from one museum photo. Photo to signed-off pair.

    PYTHONPATH=engine python agent/pieces/rehearsal_r3/build.py <photo> <out> [standard|light]

Frame of one earring: the hoop lies in XZ, ring axis Y, front face -Y, back face +Y, +Z up. A place on the hoop
is (theta, phi): theta runs round the hoop (0 = +X, 90 = top, -90 = bottom), phi round the tube (0 = outer crest,
90 = front edge, 180 = the opening). Hoop, disc and both cameras were solved together by least squares on the museum's
large photo (both earrings as two views of one shape, the museum's 14 x 17 mm held): domes, wire, rim and outline miss
by 2 px on the 900 px photo.
"""
import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine')]

import seats
from bench import checklist, forms, look, solids
from bench.camera import Camera
from bench.part_library import granules as part
from bench.piece import Piece, own_photo

# --- shape, mm (solved on the photo) ---------------------------------------------------------------------------------
HOOP_A, HOOP_B = 5.93, 6.14            # half axes of the tube's middle line: across, up
TUBE_R, TUBE_W = (0.88, 0.96), (2.66, 1.945)   # half section of the tube at theta 0 and at 180: through the wall of the
#                                        hoop, along the ring axis. The hoop narrows away from the granulated end
FORWARD = 0.30                         # mm the tube stands further front at theta 0 than from the top on: the photo's front edge there
SLIM, SLIM_TO = 0.54, 50                 # mm the far flank is drawn in where the hoop runs into the granulated end, and to what theta
SECTION_POWER = 1.72                   # 2 = ellipse; this one is a lens with a round edge
HOOP_SPAN = (-48.0, 221.0)             # theta: from the granulated end round to the back of the disc
DISC_AT = np.array([-3.30, 1.282, -6.20])      # middle of the disc
DISC_AHEAD = np.array([0.9829, 0.1337, 0.1268])  # square to it, towards the granulated end
WIRE_AT, RIM_AT = 2.80, 3.22           # radius of the plain wire and of the toothed rim round it
SIZE_X, SIZE_Z = 14.0, 17.0            # the order: over all
# The granulated end: (theta or None, share of the way to the disc) carries the hoop's middle line over to the disc's.
BULB_HALF = ((1.00, 2.08), (1.62, 2.22), (2.12, 2.36), (2.40, 2.52), (2.70, 2.70))   # half section: up-down, along the axis

# --- ornament (each mark read on the photo's left earring: x, y, height in px of the 900 px photo) --------------------
FRONT = ((332.5, 418.7, 24), (336.7, 391.2, 25), (340.8, 360.3, 26), (340.3, 331.2, 28), (329.2, 302, 27), (317.5, 276.2, 27),
         (301.2, 257, 25), (291, 253.5, 25), (280.8, 253.3, 25), (267, 257.3, 23), (259.5, 278.7, 21), (248.7, 297.8, 22), (239.7, 318.7, 23),
         (241.7, 351.7, 24), (246.7, 378.3, 24), (245.8, 407.8, 24), (254, 431, 23))
CREST = ((385.3, 313.7, 26), (390.5, 346.7, 28), (394.7, 378.7, 26), (389.2, 411.2, 26))
NECK = ((390, 435.5, 24), (364.5, 432, 28), (341.7, 451, 26), (319.5, 439, 27), (303.5, 446.5, 24), (286, 458, 22))
BY_DISC = ((284.5, 490, 23), (298, 511, 20))          # on the granulated end, against the wire
FAR = (-23.0, 213.0, 18, 26)           # the row on the far edge: first and last theta, how many, height in px. The photo shows it
FAR_PHI = (-84.0, -62.0)                       # edge on, at the right outline and through the opening
EDGE = 0.89                            # where the hoop's front edge lies: share of TUBE_W
EDGE_LEAN = 0.7                        # how far the edge row turns to the viewer, as the photo's full rounds show
EDGE_SIZE, EDGE_ON = 0.92, 0.45         # of the mark, where they stand free before the opening; less than this towards the viewer is edge
LEAN = 1.6                             # how far a dome of the fold turns to the viewer
DOME_RISE, DOME_DEEP = 0.23, 0.36      # of the diameter: how proud a dome stands, its half depth
DOME_WIDE, DOME_UNEVEN = 1.20, 0.05     # across, of the mark: they nearly touch in the rows; and how far one differs from the next
DOME_FOOT = 0.09                       # mm, soft foot of a dome
GRANULE_D = (0.35, 0.30, 0.25)         # three sizes, as the photo's 0.1 to 0.25 do not cast; the small ones fill what the big ones leave
GRANULE_SHARE = (0.35, 0.40, 0.25)     # of the places where a big one has room: the photo mixes them everywhere
GRANULATED = ((270, 470), (286, 469), (303, 459), (319, 449), (342, 452), (364, 434), (390, 436), (412, 430))  # px: below this
GRANULE_PITCH = 1.10                   # of the two half diameters: they all but touch, and the neck makes one skin of them
TEETH, TOOTH = 46, (0.44, 0.29, 0.44)  # the disc's rim: 0.44 mm a rib; half: across the rim, along it, up
TOOTH_UNEVEN = 0.10                    # share by which a rib's place and size differ from the next
TOOTH_FOOT = 0.08                      # mm: how softly a rib runs into the next and into the rim; a bare crease is finer than printers hold
RIDGE = ((299, 416.5), (308, 413.5), (317, 407), (325, 397.5), (331, 387))     # px: the hoop's front edge runs on as a fine ridge
RIDGE_HALF, RIDGE_SOFT = 0.17, 0.6     # mm: into the disc's wire, and the hollow under it is the trumpet's throat
RIM_CORE = 0.25                        # half thickness of the ring the teeth sit on
WIRE_D, WIRE_UP = 0.38, 0.50            # the plain wire inside it, and how far before the disc's middle it lies
DISC_T = 0.80                          # thickness of the disc

# --- hidden side and weight (decisions) ------------------------------------------------------------------------------
POST_D, POST_LONG = 0.90, 13.0         # ear post, drawn wire (earring_findings.csv posts 0.76-0.90), soldered on. Long: the lobe sits 5.3
#                                        from its root, then 4 of lobe and 3.5 of back (bench.lobe); the longest stock post is 12.7 (28350)
WORN_LEAN = {False: (7, 12), True: (8, 13)}  # degrees the pair looks down, worn.py: in a lobe with its back on, and loose on its post; the customer is told
POST_ON = 9                            # it stands on this dome of the far row, at the top of the back
WALL = 0.70                            # lightweight: wall of the hollow
HOLLOW = (0.15, 0.70)                  # share of the granulated end that is hollow; its round ends reach on
VENT_D = 2.05                          # one hole lets resin and investment out (2 mm asked), on top of the bulb behind the ridge: the hoop over it,
VENT_UP, VENT_ON, VENT_LIP = 80.0, 11, 0.90     # the disc and the arm hide it. Turned up by so many degrees, at which of the bulb's 25 stations; gold round it
STEP = 0.04                            # field step, mm

WORN = np.array([[1.0, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]])     # as delivered: faces +Z, hangs along +Y

# --- the photo -------------------------------------------------------------------------------------------------------
PHOTO_PX = (900, 678)
SOLVED = {   # left and right earring: rotvec on the start view, ln(lens mm), ln(focal px), where the hoop's middle falls (px)
    'L': ((0.0557, -0.1489, -0.0941), 5.511, 8.4748, 322.00, 360.48),
    'R': ((-0.0312, -0.2615, -0.0728), 5.559, 8.5146, 572.63, 358.03),
}


def _unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _ease(x, a: float, b: float):
    s = np.clip((x - a) / (b - a), 0, 1)
    return s * s * (3 - 2 * s)


def slim(deg):
    """Half of what the far flank is drawn in by: the front edge stays."""
    return SLIM / 2 * (1 - _ease(np.asarray(deg, float), 0, SLIM_TO))


def middle(deg):
    t = np.radians(deg)
    return np.stack([HOOP_A * np.cos(t), -FORWARD * (1 - _ease(np.asarray(deg, float), 15, 100)) - slim(deg), HOOP_B * np.sin(t)], -1)


def section(deg):
    """(through the wall, along the ring axis): the tube's half section at theta."""
    s = np.clip(np.asarray(deg, float) / 180, 0, 1)
    thick, wide = (np.interp(s, (0, 1), ends) for ends in (TUBE_R, TUBE_W))
    return thick, wide - slim(deg)


def frame(deg, phi):
    """(point on the hoop's skin, outward normal). The section is the superellipse |u/r|^p + |v/w|^p = 1."""
    t, p = np.radians(deg), np.radians(phi)
    n = _unit(np.stack([np.cos(t) / HOOP_A, np.zeros_like(t), np.sin(t) / HOOP_B], -1))
    y = np.array([0.0, 1.0, 0.0])
    c, s = np.cos(p), np.sin(p)
    thick, wide = section(deg)
    u = np.sign(c) * np.abs(c) ** (2 / SECTION_POWER)
    v = np.sign(s) * np.abs(s) ** (2 / SECTION_POWER)
    point = middle(deg) + n * (thick * u)[..., None] - y * (wide * v)[..., None]
    normal = _unit(n * (np.sign(u) * np.abs(u) ** (SECTION_POWER - 1) / thick)[..., None]
                   - y * (np.sign(v) * np.abs(v) ** (SECTION_POWER - 1) / wide)[..., None])
    return point, normal


def tube(inset: float = 0.0, span=HOOP_SPAN) -> forms.Limb:
    deg = np.linspace(*span, 73)
    return forms.Limb(middle(deg), np.stack(section(deg)[::-1], 1) - inset, side=(0.0, 1.0, 0.0),
                      power=SECTION_POWER)


def bulb(inset: float = 0.0, span=(0.0, 1.0)) -> forms.Limb:
    """The granulated end: from the hoop's lower right, swelling, square onto the disc."""
    t0 = np.radians(HOOP_SPAN[0] + 14)
    a, b = middle(HOOP_SPAN[0] + 14), DISC_AT + DISC_AHEAD * 0.35
    da = 8.5 * _unit(np.array([HOOP_A * np.sin(t0), 0, -HOOP_B * np.cos(t0)]))
    s = np.linspace(*span, 25)[:, None]
    line = (a * (2 * s**3 - 3 * s**2 + 1) + da * (s**3 - 2 * s**2 + s) + b * (3 * s**2 - 2 * s**3)
            - 7.0 * DISC_AHEAD * (s**3 - s**2))
    half = np.stack([np.interp(s[:, 0], np.linspace(0, 1, len(BULB_HALF)), [h[k] for h in BULB_HALF]) for k in (1, 0)], 1)
    return forms.Limb(line, half - inset, side=(0.0, 1.0, 0.0), power=2.0)


def plain() -> list[forms.Stroke]:
    """The skin under the ornament."""
    mouth = _ring(RIM_AT, 0.0, RIM_CORE), _ring(WIRE_AT, WIRE_UP, WIRE_D / 2)
    return [forms.Stroke(tube(), 'add', 0.0), forms.Stroke(bulb(), 'add', 0.5), forms.Stroke(_plate(), 'add', 0.15),
            forms.Stroke(ridge(), 'add', RIDGE_SOFT), *(forms.Stroke(q, 'add', 0.09) for q in mouth)]


def _ring(radius: float, lift: float, half: float) -> forms.Shape:
    """A round wire bent round the disc's axis."""
    def of(p):
        v = p - DISC_AT
        along = v @ DISC_AHEAD
        return np.hypot(np.linalg.norm(v - along[:, None] * DISC_AHEAD, axis=1) - radius, along - lift) - half
    return forms.Shape(of, np.stack([DISC_AT - radius - 1, DISC_AT + radius + 1]))


def _plug(at, way, radius: float, low: float, high: float, edge: float = 0.0) -> forms.Shape:
    """A round plug about the line from `at` along `way`, from `low` to `high` mm; edge: radius of its rims."""
    mid, half = at + way * (low + high) / 2, (high - low) / 2

    def of(p):
        v = p - mid
        along = v @ way
        q = np.stack([np.linalg.norm(v - along[:, None] * way, axis=1) - radius, np.abs(along) - half], -1) + edge
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - edge
    reach = np.hypot(radius, half)
    return forms.Shape(of, np.stack([mid - reach, mid + reach]))


def _plate() -> forms.Shape:
    return _plug(DISC_AT, DISC_AHEAD, RIM_AT, -DISC_T / 2, DISC_T / 2, 0.1)


def ridge() -> forms.Shape:
    """The hoop's edge, run on into the disc's wire as the photo shows it (RIDGE): the funnel's upper lip. The far side,
    which the photo does not show, has none."""
    cam, f = cameras()['L'], disc_frame()
    wire = f.at(np.linspace(0, 2 * np.pi, 1441), WIRE_AT, WIRE_UP)
    row = np.linspace(-60, 30, 361)
    edge = middle(row) - np.c_[0 * row, EDGE * section(row)[1], 0 * row]
    ends = [line[int(np.argmin(np.linalg.norm(cam.project(line)[0] - mark, axis=1)))] for line, mark in ((wire, RIDGE[0]), (edge, RIDGE[-1]))]
    sight, marks = -_unit(cam.towards_viewer), np.array(RIDGE, float)
    share = np.r_[0, np.cumsum(np.linalg.norm(np.diff(marks, axis=0), axis=1))]
    deep = np.interp(share / share[-1], (0, 1), [q @ sight for q in ends])
    line = np.array([(q := _on_sight(cam, *m)) + sight * (d - q @ sight) for m, d in zip(marks, deep)])
    share = (share / share[-1])[:, None]
    line = line + (1 - share) * (ends[0] - line[0]) + share * (ends[1] - line[-1])
    top = CubicSpline(share[:, 0], line)(np.linspace(0, 1, 80))
    core = np.asarray(bulb().middle)
    foot = core[np.argmin(np.linalg.norm(core[None] - top[:, None], axis=2), axis=1)]
    foot = gaussian_filter1d(top + 0.6 * (foot - top), 6, axis=0, mode='nearest')             # a sheet: it stands in the bulb

    def of(p):
        out = np.full(len(p), np.inf)
        for a, b in zip(top, foot):
            v, w = p - a, b - a
            out = np.minimum(out, np.linalg.norm(v - np.clip(v @ w / (w @ w), 0, 1)[:, None] * w, axis=1))
        return out - RIDGE_HALF
    both = np.r_[top, foot]
    return forms.Shape(of, np.stack([both.min(0) - RIDGE_HALF, both.max(0) + RIDGE_HALF]))


@cache
def skin() -> trimesh.Trimesh:
    return forms.mesh(plain(), 0.09)


@cache
def domes() -> tuple:
    """(place on the skin, normal, diameter) of every dome. A mark of the photo runs down its sight line to the skin; the
    far side, which the photo does not show, mirrors the near one."""
    cam, body = cameras()['L'], skin()
    sight = -_unit(cam.towards_viewer)
    near = []
    row = np.linspace(-70, 235, 1221)
    line = middle(row) - np.c_[0 * row, EDGE * section(row)[1], 0 * row]
    for mark in FRONT:                                                         # on the skin near its edge, turned to the viewer
        q, n, d = _seen(cam, body, sight, *mark)
        if -n @ sight < EDGE_ON:                                               # the edge itself hides the skin there: it caps the edge
            q, n = line[int(np.argmin(np.linalg.norm(cam.project(line)[0] - mark[:2], axis=1)))], np.array([0.0, -1.0, 0.0])
            q = q - 0.06 * d * sight
        near.append((q, _unit(n - EDGE_LEAN * sight), (EDGE_SIZE if mark[0] > 290 else 1.0) * d))
    crest = [_seen(cam, body, sight, *q) for q in CREST]
    for mark in NECK + BY_DISC:                                                # these lean out of the fold, as the photo shows them
        q, n, d = _seen(cam, body, sight, *mark)
        lean = _unit(n + LEAN * max(0.0, 0.8 - float(-n @ sight)) * -sight)
        near.append((q + lean * 0.12 * d * (n @ -sight < 0.6), lean, d))
    far = [(*frame(np.float64(t), np.interp(t, (60, 160), FAR_PHI)), FAR[3] / cam.px_per_mm) for k, t in enumerate(np.linspace(*FAR[:3])) if k != POST_ON + 1]          # the post passes there
    behind = []
    for p, n, d in near[len(FRONT):]:
        if np.linalg.norm(p * (1, -1, 1) - vent()) < VENT_D / 2 + VENT_LIP + 0.6 * d:         # the lighter version's hole stays clear of beads
            continue
        behind.append((trimesh.proximity.closest_point(body, [p * (1, -1, 1)])[0][0], n * (1, -1, 1), d))
    keep: list = []
    for i, q in enumerate(near + crest + far + behind):                        # a mirrored one gives way to one that is seen
        close = 0.36 if i < len(near) else 0.45
        if all(np.linalg.norm(q[0] - k[0]) > close * (q[2] + k[2]) for k in keep):
            keep.append(q)
    return tuple(keep)


def _seen(cam: Camera, body: trimesh.Trimesh, sight, x: float, y: float, high: float) -> tuple:
    """The place of the skin that the photo shows at pixel (x, y), its normal, the dome's diameter."""
    at = _on_sight(cam, x, y)
    hit = body.ray.intersects_location([at - sight * 40], [sight])[0]
    if len(hit):
        q = hit[int(np.argmin(hit @ sight))]
    else:                                                                      # just off the edge: the nearest skin
        q, off, _ = (v[0] for v in trimesh.proximity.closest_point(body, [at]))
        if off > 1.5 * high / cam.px_per_mm:
            raise ValueError(f'dome mark ({x}, {y}) falls {off:.2f} mm beside the skin')
    near = np.linalg.norm(body.triangles_center - q, axis=1) < 0.4
    near &= body.face_normals @ body.face_normals[np.argmin(np.linalg.norm(body.triangles_center - q, axis=1))] > 0.3
    return q, _unit(body.face_normals[near].sum(0)), high / cam.px_per_mm


def _on_sight(cam: Camera, x: float, y: float) -> np.ndarray:
    """The point of the plane through the hoop's middle that the camera shows at pixel (x, y)."""
    right, up = cam.rot[0], cam.rot[1]
    q = np.zeros(3)
    for _ in range(6):
        u, v = np.asarray(cam.project(q[None])[0])[0]
        q = q + (right * (x - u) - up * (y - v)) / cam.px_per_mm
    return q


def dome(point, n, diameter: float) -> forms.Ball:
    side = _unit(np.cross(n, (0.0, 1.0, 0.0) if abs(n[1]) < 0.9 else (1.0, 0.0, 0.0)))
    axes = (tuple(side), tuple(np.cross(n, side)), tuple(n))
    return forms.Ball(tuple(point + n * diameter * (DOME_RISE - DOME_DEEP)),
                      (*(diameter / 2 * DOME_WIDE * (1 + DOME_UNEVEN * np.sin(np.array((7.0, 11.0)) * point.sum() * 2))), DOME_DEEP * diameter), axes)


@cache
def granules() -> tuple:
    """(middle, diameter) of the granules, thrown on by chance; none where a dome or the wire sits."""
    body, chance = skin(), np.random.default_rng(5)
    points, face = trimesh.sample.sample_surface(body, 400000, seed=7)
    normal = body.face_normals[face]
    seen = points.copy()
    seen[:, 1] = -np.abs(seen[:, 1])                                           # the far side as the near one
    px = np.asarray(cameras()['L'].project(seen)[0])
    ok = (px[:, 1] > np.interp(px[:, 0], *zip(*GRANULATED))) & ((points - DISC_AT) @ DISC_AHEAD > WIRE_UP + WIRE_D / 2)
    points, normal = points[ok], normal[ok]
    for at, _, d in domes():
        far = np.linalg.norm(points - at, axis=1) > DOME_WIDE * d / 2 + 0.02
        points, normal = points[far], normal[far]
    clear = np.linalg.norm(points - vent(), axis=1) > VENT_D / 2 + 0.55           # bare round the lighter version's hole, in both
    points, normal = points[clear], normal[clear]
    tree, out = cKDTree(points), []
    sizes, gap = np.array(GRANULE_D), np.full((len(points), 2), np.inf)        # from each place to the two nearest granules
    while True:                                                                # each next one into the closest nook, as grain settles
        room = [GRANULE_PITCH * d / 2 for d in sizes]
        fits = [k for k in range(len(sizes)) if (gap[:, 0] >= room[k]).any()]
        if not fits:
            break
        k = max(fits[0], int(chance.choice(len(sizes), p=GRANULE_SHARE)))      # the big ones first have to find room
        free = np.flatnonzero(gap[:, 0] >= room[k])
        i = free[np.argmin(gap[free].sum(1))] if out else free[0]
        out.append((points[i], sizes[k], normal[i]))
        near = np.array(tree.query_ball_point(points[i], 1.2))
        away = np.linalg.norm(points[near] - points[i], axis=1) - GRANULE_PITCH * sizes[k] / 2
        gap[near] = np.sort(np.c_[gap[near], away], axis=1)[:, :2]
    return tuple((at + n * d * (0.5 - part.SUNK), d) for at, d, n in out)


def grain(places) -> forms.Shape:
    """The granules as one skin: where two stand close, a soft neck joins them, so no pit is left between them."""
    at, half = np.array([c for c, _ in places]), np.array([d for _, d in places]) / 2
    tree, neck = cKDTree(at), part.neck(2 * half.max())

    def of(p):
        far, i = tree.query(p, k=7)
        d = np.sort(far - half[i], axis=1)
        out = d[:, 0]
        for k in range(1, d.shape[1]):
            out = forms._join(out, d[:, k], neck)
        return out
    return forms.Shape(of, np.stack([at.min(0) - 0.3, at.max(0) + 0.3]))


@dataclass(frozen=True)
class DiscFrame:
    e1: np.ndarray
    e2: np.ndarray

    def at(self, angle, radius: float, lift: float) -> np.ndarray:
        a = np.asarray(angle, float)[..., None]
        return DISC_AT + radius * (np.cos(a) * self.e1 + np.sin(a) * self.e2) + lift * DISC_AHEAD


def disc_frame() -> DiscFrame:
    e1 = _unit(np.cross(DISC_AHEAD, (0.0, 0.0, 1.0)))
    return DiscFrame(e1, np.cross(DISC_AHEAD, e1))


def ribs() -> list[forms.Ball]:
    """The ribs of the end plate's rim; plate, core and plain wire are part of the skin."""
    f = disc_frame()
    teeth, chance = [], np.random.default_rng(3)
    for t in np.linspace(0, 2 * np.pi, TEETH, endpoint=False) + chance.uniform(-1, 1, TEETH) * TOOTH_UNEVEN * 2 * np.pi / TEETH:
        half = np.array(TOOTH) * (1 + TOOTH_UNEVEN * chance.uniform(-1, 1, 3) * (0.6, 1, 0.6))
        out = np.cos(t) * f.e1 + np.sin(t) * f.e2
        teeth.append(forms.Ball(tuple(f.at(t, RIM_AT, 0.0)), tuple(half), (tuple(out), tuple(np.cross(DISC_AHEAD, out)), tuple(DISC_AHEAD))))
    return teeth


def post(seat: bool = False) -> m3d.Manifold:
    """The ear post on the far side, run along the photo camera's line of sight so that it hides behind the hoop.
    seat: instead, what is filed off the dome under it (a flat, not a hole: a hole there leaves walls too thin to cast)."""
    way = -cameras()['L'].towards_viewer
    deg = np.linspace(*FAR[:3])[POST_ON]
    base, normal = frame(np.float64(deg), np.interp(deg, (60, 160), FAR_PHI))
    ball = dome(base, normal, FAR[3] / cameras()['L'].px_per_mm)
    half = np.array(ball.half)
    start = np.array(ball.centre) + way * (1 / np.linalg.norm(np.array(ball.axes) @ way / half) - FLAT)
    e1 = _unit(np.cross(way, (0.0, 0.0, 1.0)))
    r = POST_D / 2
    rod = m3d.Manifold.cylinder(POST_LONG, r, r, 64)
    if seat:                                                                      # 0.03 mm for the solder, and a bed where it passes the hoop
        rod = (m3d.Manifold.cylinder(1.2, r + 0.3, r + 0.3, 64) + m3d.Manifold.cylinder(4.0, r + 0.05, r + 0.05, 64)).translate((0, 0, -0.03))
    return rod.transform(np.column_stack([e1, np.cross(way, e1), way, start]))


VENT_WAY = np.array([0.0, np.cos(np.radians(VENT_UP)), np.sin(np.radians(VENT_UP))])


@cache
def vent() -> np.ndarray:
    """Where the lightweight's hole leaves the skin: the bulb's bare top."""
    at = np.asarray(bulb().points)[VENT_ON]
    hit = skin().ray.intersects_location([at], [VENT_WAY])[0]
    return hit[int(np.argmax(hit @ VENT_WAY))]


FLAT = 0.35                            # mm taken off the dome's hidden back: the flat the post stands on, as wide as the post


def body(light: bool) -> list[forms.Stroke]:
    work = plain() + [forms.Stroke(dome(*q), 'add', DOME_FOOT) for q in domes()] + [forms.Stroke(grain(granules()), 'add', 0.06)]
    work += [forms.Stroke(q, 'add', TOOTH_FOOT) for q in ribs()]
    if light:
        hollow = (forms.Stroke(bulb(WALL, HOLLOW), 'add', 0.0), forms.Stroke(_plug(vent(), VENT_WAY, VENT_D / 2 + VENT_LIP, -2.2, 3.0), 'cut', 0.3),
                  forms.Stroke(bulb(VENT_LIP + 0.1, HOLLOW), 'add', 0.1))                     # a thicker wall round the hole
        work += [forms.Stroke(hollow, 'cut', 0.1), forms.Stroke(_plug(vent(), VENT_WAY, VENT_D / 2, -3.0, 3.0), 'cut', 0.1)]
    return work


def earring(light: bool = False, step: float = STEP) -> trimesh.Trimesh:
    """One casting."""
    metal = seats.trimesh_to_manifold(forms.mesh(body(light), step)).simplify(0.0004)
    return seats.manifold_to_trimesh(solids.only_body(metal - post(seat=True), 'earring'))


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
        aside = np.array([(cam.cx - ref.cx) / ref.px_per_mm, -(cam.cy - ref.cy) / ref.px_per_mm, 0.0])
        sight = _unit(np.array([0.0, 0.0, ref.dist]) - aside)                  # standing aside it is seen from there: turned
        axis = np.cross((0.0, 0.0, 1.0), sight)                                # so, it shows what its own camera sees
        turn = Rotation.from_rotvec(axis * (np.arcsin(np.linalg.norm(axis)) / max(np.linalg.norm(axis), 1e-12))).as_matrix()
        t[:3, :3] = ref.rot.T @ turn @ cam.rot * k
        t[:3, 3] = ref.rot.T @ aside
        home = np.eye(4)
        home[0, 3] = -x
        out.append(t @ WORN.T @ home)
    return tuple(out)


def build(photo, light: bool = False) -> Piece:
    own_photo(photo, '900x678')
    one = earring(light)
    shift = SIZE_X / 2 + 3
    pair = trimesh.util.concatenate([one.copy().apply_transform(WORN).apply_translation((x, 0, 0)) for x in (-shift, shift)])
    stud = seats.manifold_to_trimesh(post())
    posts = tuple((f'ear post {i}', stud.copy().apply_transform(WORN).apply_translation((x, 0, 0))) for i, x in enumerate((-shift, shift), 1))
    cams = cameras()
    name = 'rehearsal_r3_light' if light else 'rehearsal_r3'
    order = checklist.Order('earrings', '18k', 'yellow', bodies=2, design=name, piece_type='earring.hoop', length_mm=SIZE_Z)
    fit = (f'Solder after casting: 18k ear post, wire {POST_D} mm, {POST_LONG} mm, on the flat of the back face. It does not stand straight out: '
           'the angle between post and back face is 31 degrees, not 90, so that it stays out of the front view. Cut it to the wearer\'s lobe once the back is on.')
    worn = (f'Tell the customer BEFORE PAYING: worn, these hoops lean forward about {WORN_LEAN[light][0]} degrees (they look down), and up to '
            f'{WORN_LEAN[light][1]}, turned some 10 to the side, where the hole in the lobe is loose or stretched, because their '
            'weight hangs in front of a hidden post, as the photo\'s look asks. Supply 2 large support backs, plain discs of about 10 mm, 18k '
            'yellow, bought: they spread the pull on the lobe, they do not take the lean away.')
    low, high = (d * (1 - part.SUNK) for d in (min(GRANULE_D), max(GRANULE_D)))
    grains = (f'The grains on the lower end are a cast texture, not separate balls: {min(GRANULE_D):g} to {max(GRANULE_D):g} mm across, sunk into the '
              f'gold and standing {low:.2f} to {high:.2f} mm proud. Polish that end with a soft brush only: a felt wheel or a long tumble wears their '
              'tops flat, and what is polished off does not come back. Clean the polish out of the hollows between them.')
    remarks = (fit, worn, grains, 'The two earrings are identical, not a mirrored pair: so the photo shows them.')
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
