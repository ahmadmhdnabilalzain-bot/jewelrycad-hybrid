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
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine')]

import seats
from bench import checklist, forms, look, solids
from bench.camera import Camera
from bench.piece import Piece, own_photo

# --- shape, mm (solved on the photo) ---------------------------------------------------------------------------------
HOOP_A, HOOP_B = 5.93, 6.14            # half axes of the tube's middle line: across, up
TUBE_R, TUBE_W = (0.88, 0.96), (2.56, 1.945)   # half section of the tube at theta 0 and at 180: through the wall of the
#                                        hoop, along the ring axis. The hoop narrows away from the granulated end
SECTION_POWER = 1.62                   # 2 = ellipse; this one is a lens with a soft edge
HOOP_SPAN = (-48.0, 221.0)             # theta: from the granulated end round to the back of the disc
DISC_AT = np.array([-3.365, 1.282, -6.274])      # middle of the disc
DISC_AHEAD = np.array([0.9829, 0.1337, 0.1268])  # square to it, towards the granulated end
WIRE_AT, RIM_AT = 2.87, 3.34           # radius of the plain wire and of the toothed rim round it
SIZE_X, SIZE_Z = 14.0, 17.0            # the order: over all
# The granulated end: (theta or None, share of the way to the disc) carries the hoop's middle line over to the disc's.
BULB_HALF = ((1.00, 2.36), (1.55, 2.42), (2.10, 2.50), (2.45, 2.58), (2.66, 2.72))   # half section: up-down, along the axis

# --- ornament (each mark read on the photo's left earring: x, y, height in px of the 900 px photo) --------------------
FRONT = ((332.5, 418.7, 24), (336.7, 391.2, 25), (340.8, 360.3, 26), (340.3, 331.2, 28), (329.2, 302, 27), (317.5, 276.2, 27),
         (301.2, 257, 25), (280.8, 253.3, 25), (267, 257.3, 23), (259.5, 278.7, 21), (248.7, 297.8, 22), (239.7, 318.7, 23),
         (241.7, 351.7, 24), (246.7, 378.3, 24), (245.8, 407.8, 24), (254, 431, 23))
CREST = ((385.3, 313.7, 26), (390.5, 346.7, 28), (394.7, 378.7, 26), (389.2, 411.2, 26))
NECK = ((390, 435.5, 24), (364.5, 432, 28), (341.7, 451, 26), (319.5, 439, 27), (303.5, 446.5, 24), (286, 458, 22))
BY_DISC = ((284.5, 490, 23), (298, 511, 20))          # on the granulated end, against the wire
FAR = (-23.0, 213.0, 18, 26)           # the row on the far edge: first and last theta, how many, height in px. The photo shows it
FAR_PHI = (-84.0, -62.0)                       # edge on, at the right outline and through the opening
EDGE = 0.89                            # the front row caps the hoop's edge, so that it shows from both sides: share of TUBE_W
EDGE_OFF = 0.25                        # mm one may lie off the middle of the edge
LEAN = 1.6                             # how far a dome of the fold turns to the viewer
DOME_RISE, DOME_DEEP = 0.25, 0.36      # of the diameter: how proud a dome stands, its half depth
GRANULE_D = ((0.42, 0.50), (0.35, 0.38))   # two sizes, as the photo's; 0.35: smallest bead the designers cast on a skin (gems_settings/README.md)
GRANULATED = ((270, 470), (286, 469), (303, 459), (319, 449), (342, 452), (364, 434), (390, 436), (412, 430))  # px: below this
GRANULE_PITCH = 0.93                   # of the diameter: they touch and cast as one texture
GRANULE_SINK = 0.36                    # of the diameter, into the skin
TEETH, TOOTH = 54, (0.40, 0.235, 0.40) # the disc's rim: teeth counted on the photo; half: across the rim, along it, up
RIM_CORE = 0.30                        # half thickness of the ring the teeth sit on
WIRE_D = 0.38                          # the plain wire inside it
DISC_T = 0.80                          # thickness of the disc

# --- hidden side and weight (decisions) ------------------------------------------------------------------------------
POST_D, POST_LONG = 0.90, 13.0         # ear post, drawn wire (earring_findings.csv posts 0.76-0.90), soldered on. Long: the lobe sits 5.3
#                                        from its root, then 4 of lobe and 3.5 of back (bench.lobe); the longest stock post is 12.7 (28350)
WORN_LEAN = {False: 11, True: 12}           # degrees the pair looks down on the ear, worn.py: the customer is told
POST_ON = 8                            # it stands on this dome of the far row, at the top of the back
WALL = 0.70                            # lightweight: wall of the hollow
HOLLOW = (0.15, 0.70)                  # share of the granulated end that is hollow; its round ends reach on
VENT_D = 2.05                          # one hole lets resin and investment out (2 mm asked), on the side against the neck, turned up by
VENT_UP = 44.0                         # this many degrees: hoop, disc and arm hide them from every free side
STEP = 0.05                            # field step, mm
SEG = 20                               # facets round a granule: narrower than the printer resolves
SEG_FINE = 80                          # round the rim, wire and teeth: detail_metrics bars 5 deg between wide facets

WORN = np.array([[1.0, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]])     # as delivered: faces +Z, hangs along +Y

# --- the photo -------------------------------------------------------------------------------------------------------
PHOTO_PX = (900, 678)
SOLVED = {   # left and right earring: rotvec on the start view, ln(lens mm), ln(focal px), where the hoop's middle falls (px)
    'L': ((0.0557, -0.1489, -0.0941), 5.511, 8.4748, 322.00, 360.48),
    'R': ((-0.0312, -0.2615, -0.0728), 5.559, 8.5146, 572.63, 358.03),
}


def _unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def middle(deg):
    t = np.radians(deg)
    return np.stack([HOOP_A * np.cos(t), np.zeros_like(t), HOOP_B * np.sin(t)], -1)


def section(deg):
    """(through the wall, along the ring axis): the tube's half section at theta."""
    s = np.clip(np.asarray(deg, float) / 180, 0, 1)
    return tuple(np.interp(s, (0, 1), ends) for ends in (TUBE_R, TUBE_W))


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
    a, b = np.array([HOOP_A * np.cos(t0), 0, HOOP_B * np.sin(t0)]), DISC_AT + DISC_AHEAD * 0.35
    da = 6.5 * _unit(np.array([HOOP_A * np.sin(t0), 0, -HOOP_B * np.cos(t0)]))
    s = np.linspace(*span, 25)[:, None]
    line = (a * (2 * s**3 - 3 * s**2 + 1) + da * (s**3 - 2 * s**2 + s) + b * (3 * s**2 - 2 * s**3)
            - 7.0 * DISC_AHEAD * (s**3 - s**2))
    half = np.stack([np.interp(s[:, 0], np.linspace(0, 1, len(BULB_HALF)), [h[k] for h in BULB_HALF]) for k in (1, 0)], 1)
    return forms.Limb(line, half - inset, side=(0.0, 1.0, 0.0), power=2.0)


def plain() -> list[forms.Stroke]:
    """The skin under the ornament."""
    return [forms.Stroke(tube(), 'add', 0.0), forms.Stroke(bulb(), 'add', 0.5)]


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
    for x, y, high in FRONT:                                                   # they cap the hoop's edge
        d, out, at = high / cam.px_per_mm, np.array([0.0, -1.0, 0.0]), _on_sight(cam, x, y)
        row = np.linspace(-70, 235, 1221)
        line = middle(row) - np.c_[0 * row, EDGE * section(row)[1], 0 * row]
        edge = line[0]
        for _ in range(4):
            at = at + sight * (edge[1] - at[1]) / sight[1]
            edge = line[int(np.argmin(np.linalg.norm(line - at, axis=1)))]
        off = float(np.linalg.norm(at - edge))
        at = edge + (at - edge) * min(1.0, EDGE_OFF / max(off, 1e-9))          # held by the metal, however the mark falls
        near.append((at + out * d * (DOME_DEEP - DOME_RISE), out, d))
    crest = [_seen(cam, body, sight, *q) for q in CREST]
    for mark in NECK + BY_DISC:                                                # these lean out of the fold, as the photo shows them
        q, n, d = _seen(cam, body, sight, *mark)
        lean = _unit(n + LEAN * max(0.0, 0.8 - float(-n @ sight)) * -sight)
        near.append((q + lean * 0.12 * d * (n @ -sight < 0.6), lean, d))
    far = [(*frame(np.float64(t), np.interp(t, (60, 160), FAR_PHI)), FAR[3] / cam.px_per_mm) for t in np.linspace(*FAR[:3])]
    behind = []
    for p, n, d in near[len(FRONT):]:
        behind.append((p * (1, -1, 1), n * (1, -1, 1), d))
    keep: list = []
    for q in near + crest + far + behind:                                      # a mirrored one gives way to one that is seen
        if all(np.linalg.norm(q[0] - k[0]) > 0.42 * (q[2] + k[2]) for k in keep):
            keep.append(q)
    return tuple(keep)


def _seen(cam: Camera, body: trimesh.Trimesh, sight, x: float, y: float, high: float) -> tuple:
    """The place of the skin that the photo shows at pixel (x, y), its normal, the dome's diameter."""
    at = _on_sight(cam, x, y)
    hit = body.ray.intersects_location([at - sight * 40], [sight])[0]
    if not len(hit):
        raise ValueError(f'dome mark ({x}, {y}) falls beside the skin')
    q = hit[int(np.argmin(hit @ sight))]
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
                      (diameter * 0.54, diameter * 0.54, DOME_DEEP * diameter), axes)


@cache
def granules() -> tuple:
    """(middle, diameter) of the granules, thrown on by chance; none where a dome or the wire sits."""
    body, chance = skin(), np.random.default_rng(5)
    points, face = trimesh.sample.sample_surface(body, 400000, seed=7)
    normal = body.face_normals[face]
    seen = points.copy()
    seen[:, 1] = -np.abs(seen[:, 1])                                           # the far side as the near one
    px = np.asarray(cameras()['L'].project(seen)[0])
    ok = (px[:, 1] > np.interp(px[:, 0], *zip(*GRANULATED))) & ((points - DISC_AT) @ DISC_AHEAD > 0.5)
    points, normal = points[ok], normal[ok]
    for at, _, d in domes():
        far = np.linalg.norm(points - at, axis=1) > d / 2 + 0.05
        points, normal = points[far], normal[far]
    tree, out = cKDTree(points), []
    for low, high in GRANULE_D:                                                # the big ones by chance, then small ones between
        free = np.ones(len(points), bool)
        for at, d, _ in out:
            free[tree.query_ball_point(at, GRANULE_PITCH * (d + low) / 2)] = False
        for i in chance.permutation(len(points)):
            if free[i]:
                d = float(chance.uniform(low, high))
                out.append((points[i], d, normal[i]))
                free[tree.query_ball_point(points[i], GRANULE_PITCH * (d + (low + high) / 2) / 2)] = False
    return tuple((at + n * d * (0.5 - GRANULE_SINK), d) for at, d, n in out)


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


def _turned(profile) -> m3d.Manifold:
    """A ring turned about the disc's axis: profile (radius, lift), ccw."""
    f = disc_frame()
    ring = m3d.CrossSection([profile]).revolve(SEG_FINE * 3)
    return ring.transform(np.column_stack([f.e1, f.e2, DISC_AHEAD, DISC_AT]))


def disc() -> list[m3d.Manifold]:
    """The end plate with a plain wire and the toothed rim."""
    f, a = disc_frame(), np.linspace(0, 2 * np.pi, SEG_FINE, endpoint=False)
    plate = _turned([(0, -DISC_T / 2), (RIM_AT, -DISC_T / 2 + 0.1), (RIM_AT, DISC_T / 2 - 0.1), (0, DISC_T / 2)])
    core = _turned([(RIM_AT + RIM_CORE * np.cos(t), RIM_CORE * np.sin(t)) for t in a])
    wire = _turned([(WIRE_AT + WIRE_D / 2 * np.cos(t), 0.42 + WIRE_D / 2 * np.sin(t)) for t in a])
    one = m3d.Manifold.sphere(1.0, SEG_FINE).scale(TOOTH)
    teeth = []
    for t in np.linspace(0, 2 * np.pi, TEETH, endpoint=False):
        out = np.cos(t) * f.e1 + np.sin(t) * f.e2
        teeth.append(one.transform(np.column_stack([out, np.cross(DISC_AHEAD, out), DISC_AHEAD, f.at(t, RIM_AT, 0.0)])))
    return [plate, core, wire, *teeth]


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
        rod = (m3d.Manifold.cylinder(0.6, r + 0.3, r + 0.3, 64) + m3d.Manifold.cylinder(4.0, r + 0.05, r + 0.05, 64)).translate((0, 0, -0.03))
    return rod.transform(np.column_stack([e1, np.cross(way, e1), way, start]))


VENT_WAY = np.array([0.0, np.cos(np.radians(VENT_UP)), np.sin(np.radians(VENT_UP))])


def vents() -> np.ndarray:
    """Where the lightweight's hole starts; it runs to the far side."""
    return np.asarray(bulb().points)[[8]]


FLAT = 0.35                            # mm taken off the dome's hidden back: the flat the post stands on, as wide as the post


def body(light: bool) -> list[forms.Stroke]:
    work = plain() + [forms.Stroke(dome(*q), 'add', 0.05) for q in domes()]
    if light:
        work.append(forms.Stroke(bulb(WALL, HOLLOW), 'cut', 0.1))
        for at in vents():
            work.append(forms.Stroke(forms.Limb([at, at + 4.5 * VENT_WAY], VENT_D / 2, side=(1.0, 0.0, 0.0)), 'cut', 0.05))
    return work


def earring(light: bool = False, step: float = STEP) -> trimesh.Trimesh:
    """One casting."""
    metal = seats.trimesh_to_manifold(forms.mesh(body(light), step)).simplify(0.0004)
    beads = [m3d.Manifold.sphere(d / 2, SEG).translate([float(v) for v in c]) for c, d in granules()
             if not light or c[1] < 0 or min(np.linalg.norm(np.cross(c - v, VENT_WAY)) for v in vents()) > VENT_D / 2 + 0.05]
    metal = m3d.Manifold.batch_boolean([metal, *disc(), *beads], m3d.OpType.Add)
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
    fit = (f'Solder after casting: 18k ear post, wire {POST_D} mm, {POST_LONG} mm, on the back face; it leans 50 degrees '
           'from the face so that it stays out of the front view. Cut it to the wearer\'s lobe once the back is on.')
    worn = (f'Tell the customer BEFORE PAYING: worn, these hoops lean about {WORN_LEAN[light]} degrees forward (they look down), because their '
            'weight hangs in front of a hidden post, as the photo\'s look asks. Supply 2 large support backs, plain discs of about 10 mm, 18k '
            'yellow, bought: they spread the pull on the lobe, they do not take the lean away.')
    remarks = (fit, worn, 'The two earrings are identical, not a mirrored pair: so the photo shows them.')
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
