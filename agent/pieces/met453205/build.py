"""Stamp seal, Metropolitan Museum of Art 453205 (1983.135.11), attributed to Turkey, 18th century: a round plate cut with
writing round a star of lines, on a flat stem that narrows to a drilled ball.

    python agent/pieces/met453205/build.py cut DP299947.jpg front.png      # the museum's picture -> the cut-out used here
    python agent/pieces/met453205/build.py front.png out/ [light]          # from the repository's root, engine environment

The original is silver; this one is 22k gold. The writing is `writing.marks`: the photo's own cuts, checked on the finished
metal by bench.traced. Plate, stem and ball were read on the side view (DP304313), whose tilt the face's ellipse gives.
Two frames, mm. On the face: x right, y up, z towards the viewer, the face at 0. The piece as it hangs: +Y up the stem,
+Z along the hole through the ball.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import shapely
import trimesh
from PIL import Image
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator
from skimage import measure
from skimage.morphology import disk, skeletonize

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[3] / 'engine')]
import seats
import writing
from bench import look, traced
from bench.bail import Bail
from bench.camera import facing
from bench.checklist import Order
from bench.piece import Piece, own_photo
from bench.sizes import size

PHOTO_MARK = '1720x1700:00f0005c05de0cb714cf2f19551125156553265922770c930ccf018e027800e007003e807a20f208cb30d0e6aa24d2289aac8924cc88d324e2307a3039800f00'
K, MIDDLE = writing.PX_PER_MM, (860.0, 832.0)
LOOKS_UP = 10.0                          # degrees: the photo sees the plate's lower side, and the ring 1.5 % flat
MARGIN = 0.32                            # mm from the border line to the plate's edge
PLATE = size('plate')
EDGE = 0.18                              # the plate's edges are eased by this
WIDE = [(0, 5.0), (8.6, 5.0), (8.9, 4.86), (10.5, 3.92), (12.5, 3.15), (14.5, 2.55), (17.0, 2.0), (20.0, 1.66), (24.0, 1.6)]     # half, at mm under the face
THICK, NECK, WALL = size('stem thick') / 2, size('neck thick') / 2, size('light wall')
BACK = 1                                 # the stem's back flat looks this way along the hole: -Z of the hanging piece
BALL, BALL_AT, HOLE = size('ball'), 24.7, size('hole')
HOLE_TURN = -48.0                        # degrees on the face's plane: the way the hole runs, square to the stem's wide sides
DEEP, STEEP = size('cut deep'), np.tan(np.radians(62))                   # the graver's floor, and its walls
FINE = 0.035                             # mm: the cuts' own mesh
SMOOTH = 0.0006                          # mm: what the mesh may be simplified by
ROUND = 0.03                             # mm: the graver's point and the foot of its walls
HAIR = 3                                 # px each side of the middle of a hairline, or of a hair's breadth of gold between two cuts: 0.12 mm
EVEN = 2.4                               # px: the cuts' edges are evened over this, or their walls look beaded in the light
CHAIN = 1.2
RECUT = 0.3                              # mm: a line narrower than this is recut by hand after casting


def turned() -> np.ndarray:
    """Rows: the hanging piece's X, Y and Z on the face's frame."""
    a = np.radians(HOLE_TURN)
    hole = -np.array([np.cos(a), np.sin(a), 0])      # +Z: the flat that the museum's side photo shows
    up = np.array([0, 0, -1.0])
    return np.stack([np.cross(up, hole), up, hole])


def face_camera():
    return facing(writing.WINDOW, 1 / K, MIDDLE, tilt_deg=(-LOOKS_UP, 0.0))


def camera():
    cam = face_camera()
    return replace(cam, rot=cam.rot @ turned().T)


def to_px(p: np.ndarray) -> np.ndarray:
    return face_camera().project(np.c_[p, np.zeros(len(p))])[0]


def to_mm(px: np.ndarray) -> np.ndarray:
    """Pixels of the photo's window -> the face's plane."""
    lens, way = face_camera().rays(px)
    return (lens - way * (lens[2] / way[..., 2:3]))[..., :2]


@lru_cache(maxsize=2)
def marks(photo) -> tuple:
    return writing.marks(photo)


def _hairs(mask: np.ndarray) -> np.ndarray:
    """The middles of the thin places, made as wide as a line or a gap must be to outlive the evening of the edges."""
    return nd.binary_dilation(skeletonize(mask) & (nd.distance_transform_edt(mask) <= HAIR + 1), disk(HAIR))


@lru_cache(maxsize=2)
def outlines(photo) -> m3d.CrossSection:
    """The cuts' edges in mm: only the pixels' own stairs are smoothed away, and a hair is as wide as a graver's finest line."""
    seen = marks(photo)[0]
    kept = (seen & ~_hairs(~seen)) | _hairs(seen)
    soft = nd.gaussian_filter(kept.astype(float), EVEN)
    loops = [to_mm(c[:, ::-1] - 1) for c in measure.find_contours(np.pad(soft, 1), .5)]
    loops = [np.asarray(shapely.LineString(p).simplify(SMOOTH).coords)[:-1] for p in loops if len(p) > 8]
    return m3d.CrossSection(loops, m3d.FillRule.EvenOdd)


@lru_cache(maxsize=2)
def depths(photo) -> np.ndarray:
    """How deep the graver went at every px of the window, mm; under 0 outside the cuts. The bottom of a V and the foot of a wall
    are rounded over ROUND, as a graver's point and the casting leave them."""
    flat = outlines(photo)
    lines = shapely.union_all([shapely.LinearRing(q) for q in flat.to_polygons()])
    shapely.prepare(lines)
    w, h = writing.WINDOW
    inside = traced.filled([to_px(q) for q in flat.to_polygons()], (h, w))
    near = nd.binary_dilation(inside, disk(8))
    y, x = np.nonzero(near)
    off = shapely.distance(lines, shapely.points(to_mm(np.c_[x, y].astype(float)))) * STEEP
    deep = np.full((h, w), -8 / K * STEEP)
    deep[y, x] = np.where(inside[y, x], np.minimum(off, DEEP), -off)
    return nd.gaussian_filter(deep, ROUND * K)


@lru_cache(maxsize=2)
def cuts(photo) -> m3d.Manifold:
    """The graver's cuts: walls that lean, a V where the line is thin and a floor where it is wide."""
    flat, deep = outlines(photo), nd.spline_filter(depths(photo), 3)

    def sink(v):
        v = np.array(v)
        low = v[:, 2] < .025
        v[low, 2] = -nd.map_coordinates(deep, to_px(v[low, :2])[:, ::-1].T, order=3, prefilter=False)
        v[~low, 2] = .05
        return v
    # a hair wider than the cut, so that its walls run up through the face: starting on the face they would leave slivers
    return flat.offset(.015, m3d.JoinType.Round).extrude(.05).refine_to_length(FINE).warp_batch(sink).simplify(SMOOTH)


def plate_outline() -> shapely.Polygon:
    p = to_mm(writing.loop(writing.OUTER))
    return shapely.Polygon(p).buffer(MARGIN, quad_segs=64).simplify(.004)


def plate(thick: float) -> m3d.Manifold:
    """The disc, its edges eased; face at 0."""
    rim, layers = plate_outline(), []
    for t in np.linspace(0, np.pi / 2, 25):
        layers.append((EDGE * (1 - np.cos(t)), EDGE * (1 - np.sin(t))))      # in from the rim, down from the face
    out = []
    for drop, inset in layers:
        ring = np.asarray(rim.buffer(-inset, quad_segs=64).exterior.coords)[:-1]
        out += [np.c_[ring, np.full(len(ring), -drop)], np.c_[ring, np.full(len(ring), drop - thick)]]
    body = m3d.Manifold.hull_points(np.vstack(out))                          # the rim is round enough to be its own hull
    wave = m3d.CrossSection([np.asarray(rim.exterior.coords)[:-1]], m3d.FillRule.EvenOdd).extrude(thick).translate((0, 0, -thick))
    return body ^ wave


def stem(thick: float, plate_mm: float) -> m3d.Manifold:
    """A flat bar as wide as a finger's breadth that sweeps in to the neck, its long edges eased, a small fillet at the plate."""
    d = np.r_[np.linspace(plate_mm - .3, plate_mm + .5, 9), np.linspace(plate_mm + .6, 8.0, 12), np.linspace(8.05, 23.5, 200)]
    x, y = np.array(WIDE).T
    x = x.copy()
    wide, a = PchipInterpolator(x, y)(d), np.radians(HOLE_TURN)
    deep = PchipInterpolator([0, 8.5, 20, 24], [thick, thick, NECK, NECK])(d)
    foot = np.clip(plate_mm + .5 - d, 0, .5)
    flare = .5 - np.sqrt(np.maximum(.25 - foot ** 2, 0))
    neck = np.clip(d - 20.2, 0, None) * .16                                   # it opens a little where it runs into the ball
    along, over = np.array([np.sin(-a), np.cos(a)]), np.array([np.cos(a), np.sin(a)])
    turn = np.linspace(0, np.pi / 2, 25)
    sections = []
    for z, w, t, f in zip(d, wide, deep, flare + neck):
        w, t, r = w + f, t + f, .22
        q = np.concatenate([np.c_[sx * (w - r) + r * np.cos(turn + k), sy * (t - r) + r * np.sin(turn + k)]
                            for k, (sx, sy) in zip(np.arange(4) * np.pi / 2, ((1, 1), (-1, 1), (-1, -1), (1, -1)))])
        sections.append(np.c_[q[:, :1] * along + q[:, 1:] * over, np.full(len(q), -z)])
    return m3d.Manifold.batch_boolean([m3d.Manifold.hull_points(np.vstack(p)) for p in zip(sections, sections[1:])], m3d.OpType.Add)


def pocket() -> m3d.Manifold:
    """The light one's: gold taken out of the stem from its back flat (-Z, the side the photos do not show), open there,
    WALL of gold left on every other side and round the rim, all its corners rounded."""
    first, last, r, a = PLATE + .35, 14.5, .5, np.radians(HOLE_TURN)
    turn = np.linspace(0, np.pi / 2, 19)
    d = np.r_[first + r * (1 - np.cos(turn)), np.linspace(first + r, last - r, 90)[1:-1], last - r + r * np.sin(turn)]
    ease = r * np.r_[1 - np.sin(turn), np.zeros(88), 1 - np.cos(turn)]       # both ends are round, not square
    wide = PchipInterpolator(*np.array(WIDE).T)(d) - WALL - ease
    deep = PchipInterpolator([0, 8.5, 20, 24], [THICK, THICK, NECK, NECK])(d) - WALL - ease
    along, over = np.array([np.sin(-a), np.cos(a)]), BACK * np.array([np.cos(a), np.sin(a)])
    sections = []
    for z, w, t in zip(d, wide, deep):
        arc = np.c_[w - r + r * np.sin(turn), -t + r - r * np.cos(turn)]
        lean = np.array([[w + .12, THICK + .3]])                               # it opens a little outwards: the mould lets go
        half = np.r_[arc, lean]
        q = np.r_[half, half * (-1, 1)]
        sections.append(np.c_[q[:, :1] * along + q[:, 1:] * over, np.full(len(q), -z)])
    return m3d.Manifold.batch_boolean([m3d.Manifold.hull_points(np.vstack(p)) for p in zip(sections, sections[1:])], m3d.OpType.Add)


def ball() -> tuple[m3d.Manifold, m3d.Manifold]:
    """The ball at the stem's end and the hole through it, its mouths eased for the cord."""
    at, r = (0, 0, -BALL_AT), HOLE / 2
    half = np.sqrt((BALL / 2) ** 2 - r ** 2)
    turn = np.linspace(0, np.pi / 2, 25)
    lip = [(r + .4 * (1 - np.cos(t)), half - .4 + .4 * np.sin(t)) for t in turn]
    side = [(0, -6), (r + .4, -6), *[(x, -z) for x, z in lip[::-1]], *lip, (r + .4, 6), (0, 6)]
    hole = m3d.CrossSection([side]).revolve(160)
    return (m3d.Manifold.sphere(BALL / 2, 160).translate(at),
            hole.rotate((0, 90, 0)).rotate((0, 0, HOLE_TURN)).translate(at))


def blackened(photo) -> trimesh.Trimesh:
    """The skin of the cuts, for the pictures and the workshop's line: black stays in them, the face is rubbed bright."""
    under = outlines(photo).offset(-.012, m3d.JoinType.Round).extrude(DEEP + .1 - .003).translate((0, 0, -DEEP - .1))
    return seats.manifold_to_trimesh(under)


def brushed(photo) -> trimesh.Trimesh:
    """The face between the cuts: brushed, as the museum's is, so that the writing is read and not the room it mirrors."""
    rim = np.asarray(plate_outline().buffer(-EDGE).exterior.coords)[:-1]
    skin = m3d.CrossSection([rim], m3d.FillRule.EvenOdd) - outlines(photo).offset(.004, m3d.JoinType.Round)
    return seats.manifold_to_trimesh(skin.extrude(.06).translate((0, 0, -.03)))


def fine_share(photo) -> tuple[float, float]:
    """(share of the lines' length narrower than RECUT, the thinnest mm)."""
    m = marks(photo)[0]
    w = 2 * nd.distance_transform_edt(m)[skeletonize(m)] / K
    return float((w < RECUT).mean()), float(np.percentile(w, 2))


def solid(photo, light: bool) -> m3d.Manifold:
    knob, hole = ball()
    whole = plate(PLATE) + stem(THICK, PLATE) + knob - hole - cuts(photo)
    return whole - pocket() if light else whole


def check_writing(photo, man: m3d.Manifold) -> list:
    """The finished face against the photo; the border line's outer side has no ground of its own to compare."""
    seen = traced.clean(marks(photo)[0], K)
    built = traced.cut(man, 0, to_px, seen.shape, below=.01) & writing.area()
    return traced.compare(seen, built, K)


def remarks(photo) -> tuple:
    share, thin = fine_share(photo)
    told = marks(photo)[1]
    return (
        'COPY FOR STUDY, not for sale, not to be worn, not for advertising: the face carries sacred names. It is handled and '
        'stored as such',
        'a person who reads Arabic has NOT yet approved the writing: do not cast before that',
        'the museum\'s original is silver; this copy is ordered in 22k yellow gold',
        'a working seal: the face is cut mirrored, as the original is; its print reads right. Never turn it',
        f'cast the whole face, then a hand engraver recuts every line under {RECUT:g} mm wide ({share:.0%} of the lines\' length, '
        f'the thinnest {thin:.2f} mm): the small names in the middle, the dots\' points and the strokes\' thin ends. The wide '
        f'lines and the border are cast, {DEEP:g} mm deep, and only cleaned',
        'the graver follows the cast line and adds nothing: every dot and every gap is on the picture',
        'cord or ring, not on the photo and not in the weight: up to 2.5 mm passes the hole',
        f'places on the photo hidden by wax, powder or shadow, followed by eye: {len(told)}; {sum("NOT SURE" in t or "look at" in t for t in told)} '
        'of them are for the reader to look at (NOTES.md lists them)')


POCKET = (f'the light one: an open pocket in the stem\'s back flat, {WALL:g} mm of gold left round it; the face, the outline and the other '
          'flat are the standard one\'s')


def build(photo, light: bool = False) -> Piece:
    own_photo(photo, PHOTO_MARK)
    man = solid(photo, light)
    if faults := check_writing(photo, man):
        raise ValueError(f'the writing is not the photo\'s, {len(faults)} places: ' + '; '.join(map(str, faults[:12])))
    pose = np.eye(4)
    pose[:3, :3] = turned()
    metal, black, face = seats.manifold_to_trimesh(man), blackened(photo), brushed(photo)
    for mesh in (metal, black, face):
        mesh.apply_transform(pose)
    order = Order('pendant', '22k', 'yellow', design='met453205', seal=True, bail=Bail((0, BALL_AT, 0), 'Z', CHAIN),
                  length_mm=round(float(np.ptp(metal.bounds[:, 1])), 1))
    cam = camera()
    cam = replace(cam, overlap=look.outline(photo, cam, metal)['overlap'])
    return Piece(metal, [], order, cam, [], plated=(('oxidised', black), ('satin_yellow', face)), remarks=remarks(photo) + ((POCKET,) if light else ()),
                 built=(('seal plate', 1), ('stem', 1), ('drilled ball', 1)))


def cut_out(original, to) -> None:
    """The museum's picture cut down to the seal: the grey room and the shadow under it taken away."""
    rgb = writing.window(original)
    body = np.zeros(rgb.shape[:2], bool)
    cam, rim = face_camera(), np.asarray(plate_outline().exterior.coords)
    for z in np.linspace(0, -PLATE, 8):
        px = cam.project(np.c_[rim, np.full(len(rim), z)])[0]
        body |= traced.filled([px], body.shape)
    Image.fromarray(np.dstack([rgb, body.astype(np.uint8) * 255])).save(to)


if __name__ == '__main__':
    if sys.argv[1] == 'cut':
        cut_out(sys.argv[2], sys.argv[3])
        sys.exit()
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    piece = build(sys.argv[1], light='light' in sys.argv[3:])
    print(piece.metal.is_watertight, piece.metal.body_count, piece.metal.extents, len(piece.metal.faces), piece.metal.volume * .0178, piece.camera.overlap)
    piece.metal.export(out / 'm.stl')
    look.beside_photo(sys.argv[1], piece, out / 'views', views=('photo',), size=1600)[0].save(out / 'sheet.png')
