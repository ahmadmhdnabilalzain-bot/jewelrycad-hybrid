"""The first hour's opening step: from order.json and photo.png to a build.py that already lies on the photo's outline.

    python -m bench.start <job folder>        # from engine/; then fill <job>/elements.yaml and run it again

No model is asked: the agent reads the photo and writes elements.yaml (page: agent/skills/start.md). Each element
becomes a named part, the simplest solid on its own outline, for the live bench and for `build(photo)`. Every outline is
cast through the photo's camera (marked in elements.yaml; face-on without marks) onto a plane of the piece: a ring's or a
bangle's stand round the finger. Depth and thickness are starting values that no photo shows.
"""
from __future__ import annotations

import itertools
import hashlib
import json
import sys
import time
from dataclasses import fields
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
import yaml
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage.measure import approximate_polygon, find_contours

import preprocess
from cad import pendants
from cad.bracelets import bangle_curves

from . import camera, cutout, finished, fit_photo, flat_camera, stones_on_photo, trace, twin_form
from .checklist import Order
from .flat_plate import FLOOR_MM
from .piece import photo_mark

SHAPES = ('plate', 'dome', 'wire', 'stones', 'hoop', 'oval', 'head')
BEAD_MAX_MM = 1.4        # the library's shared beads hold up to here; a larger stone takes claws
BEAD_STONE_MIN_MM = 0.6   # under it the library's bead seat fails its own stone check: beads are too big for the stone
HAND_SET_MIN_MM = 0.8     # under it nobody sets beads by hand: the reading is doubted, not the bench
CROWD_MOVE_MM = 0.1       # the most a crowded stone moves from where it was read
BEADS_ROUND = 3
BEAD_ROUND_D = 0.85       # a stone's own beads stand within this many of its widths from its middle
HEAD_SINK_MM = 0.3       # a claw head's basket foot this far into the body
FOOT_MM = 0.3            # the lowest part of a claw head that counts as its foot
OVAL_RATIO = .85               # inner minor over major of a bangle where the order does not say: a common oval
SHELL_MM = .8                  # the wall of a dome with windows
BANGLE_MM = 58.0               # inner major axis, likewise
ROUND_THE_FINGER = ('ring', 'bracelet')
PAIRS = ('earrings', 'cufflinks')       # two pieces that are never welded into one
ASSUMED_MM = dict(ring=24.0, pendant=35.0, earrings=20.0, bracelet=70.0, necklace=160.0, brooch=45.0,
                  # one face of a cufflink, and a tie bar (design_craft cufflink_construction, tie_bar_construction)
                  cufflinks=17.0, tie_bar=45.0,   # longest side
                  head_ornament=100.0)                   # no source: a head piece is ordered with its size
# pieces whose ordered length is the size of the casting itself, so that it gives the scale until a mark does better
SIZED_BY_ORDER = ('brooch', 'cufflinks', 'tie_bar', 'head_ornament')
STAGGER_MM = 2e-3            # parts are moved apart by this much each before they are joined
SPECK_MM3 = 1e-3             # a body smaller than this is a leaf the union left, not metal to weld to
OPENING_PX = 100             # a patch of ground inside an outline below this is a glint of the cut, not an opening
LEVELS = 10                    # steps of a starting dome
THICK_MM = 1.2                 # a plate's and a dome's starting depth, until a stated size or a second view says
MARK = '# written by bench.start: '
TEMPLATE = """# What the photo shows. Fill this in from the photo, then run `python -m bench.start <job>` again.
# Points are photo pixels. One element per thing a jeweller would make separately.
#   - {name: band, shape: wire, points: [[x, y], ..], width_px: 60}           # along its middle
# A plate's or a dome's outline is what the photo shows of it, its walls included: the solid stays inside it.
# Ground seen inside a plate's outline becomes its openings by itself: draw round the openwork, not each window.
#   - {name: face, shape: plate, points: [[x, y], ..], thick_mm: 1.2, z_mm: 0}   # its outline; holes: [[..], ..] its openings
#   - {name: boss, shape: dome, points: [[x, y], ..], height_mm: 2.0, z_mm: 1.2} # its outline
#   - {name: melee, shape: stones, points: [[x, y], ..]}                      # the outline of one field of stones
# scale: {from: [x, y], to: [x, y], mm: 17.3}        # any one dimension, if the order states one
# A ring or a bangle: mark where the head leaves the band and where it ends, and box everything that is not plain band.
#   camera: {ring: {head_foot: [x, y], head_top: [x, y], ignore: [[x0, y0, x1, y1]]}}      # + {shape: hoop} is its band
#   shoulders swelling by the head: box them too, and on the hoop give
#     shoulders: {outside: [[x, y], ..], across: [[x, y], [x, y]]}   # the outline of both shoulders; two points across one
# A turned flat piece: a round stone of known size, or a known length with the outline of anything round in the face.
#   camera: {stone: {outline: [[x, y], ..], mm: 6.5, nearer: [x, y]}}
#   camera: {length: {ends: [[x, y], [x, y]], mm: 18}, round: [[x, y], ..], nearer: [x, y]}
# vocabulary: [pave.bead_set]                          # agent design vocabulary ids, for the nearest finished pieces
elements:
"""


def karat_of(order: dict) -> int:
    """The order's karat as a number. Asked here, once: a soft gold built as 18k comes out too thin."""
    said = order.get('metal', order.get('karat'))
    if said is None:
        raise ValueError('order.json: give "karat" ("18k", "21k" or "22k")')
    return int(str(said).lower().rstrip('k'))


def read_order(folder: Path) -> dict:
    path = folder / 'order.json'
    if not path.is_file():
        raise ValueError(f'{path}: no order. Write at least {{"kind": "ring", "karat": "18k"}}')
    order = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(order, dict) or not order.get('kind'):
        raise ValueError(f'{path}: give "kind" (one of {", ".join(sorted(ASSUMED_MM))})')
    karat_of(order)
    return order


def cut_out(folder: Path) -> Image.Image:
    """The photo with the piece's mask as its alpha; written to cutout.png."""
    photo = preprocess.open_photo(folder / 'photo.png')
    if 'A' not in photo.getbands() or np.asarray(photo.getchannel('A')).min() > 128:
        try:
            photo = cutout.cut(photo).image
        except cutout.NotPlain as e:
            raise ValueError(f'photo.png cannot be cut out here ({e}). From engine/: keep the original, then '
                             'python preprocess.py <original> <job>/photo.png') from e
    photo.convert('RGBA').save(folder / 'cutout.png')
    return photo.convert('RGBA')


def scale_of(order: dict, spec: dict, mask: np.ndarray) -> tuple[float, str, str | None]:
    """(mm per pixel, where it comes from, the question to ask first or None)."""
    if given := spec.get('scale'):
        px = float(np.hypot(*np.subtract(given['to'], given['from'])))
        if not (px > 0 and given['mm'] > 0):
            raise ValueError(f'elements.yaml scale needs two different points and mm above 0, got {given}')
        return given['mm'] / px, 'elements.yaml scale', None
    holes, n = ndi.label(ndi.binary_fill_holes(mask) & ~mask)
    if order['kind'] == 'ring' and order.get('inner_diameter_mm') and n:
        big = 1 + int(np.argmax(ndi.sum_labels(np.ones_like(holes), holes, np.arange(1, n + 1))))
        y, x = np.nonzero(holes == big)
        if len(x) > .08 * mask.sum():
            d = np.stack([x - x.mean(), y - y.mean()])
            long_px = 4 * np.sqrt(np.linalg.eigvalsh(np.cov(d))[-1])             # a filled ellipse's long axis
            return order['inner_diameter_mm'] / long_px, 'the finger hole seen in the photo', None
    ys, xs = np.nonzero(mask)
    longest = max(np.ptp(xs), np.ptp(ys))
    if order['kind'] in SIZED_BY_ORDER and order.get('length_mm'):
        if order['kind'] == 'cufflinks':                     # the order's size is one face, not the pair
            longest = max(max(np.ptp(x) for x in np.nonzero(m)) for m in _faces(mask))
        return order['length_mm'] / longest, 'the ordered size', None
    assumed = ASSUMED_MM.get(order['kind'])
    if assumed is None:
        raise ValueError(f'unknown kind {order["kind"]!r}: one of {sorted(ASSUMED_MM)}')
    return assumed / longest, f'ASSUMED: longest side {assumed} mm', (
        'one real dimension of the piece (add `scale:` to elements.yaml). Every size below is assumed until then')


def _faces(mask: np.ndarray) -> list[np.ndarray]:
    """The one or two faces of a pair of cufflinks in the cut-out, left first."""
    from . import pair                                                     # it builds on this module
    return pair.patches(mask)


def _flat_faces(mask: np.ndarray) -> list[dict]:
    """One flat body a face; a photo of one face gets its twin beside it."""
    out = []
    for i, face in enumerate(_faces(mask)):
        outer, openings = traced(face)
        out.append(dict(name=f'face_{i + 1}', shape='plate', points=outer, holes=openings))
    if len(out) == 1:
        step = np.ptp(out[0]['points'], axis=0)[0] * 1.3
        twin = lambda q: [[x + float(step), y] for x, y in q]
        out.append(dict(out[0], name='face_2', points=twin(out[0]['points']), holes=[twin(h) for h in out[0]['holes']]))
    return out


def lean_from_loop(outer, inner) -> float:
    """Degrees a round loop of wire (bail, jump ring, hoop) is seen from off its face: from the two ellipses of its rims.
    The wire's own thickness cancels: (outer + inner minor axes) / (outer + inner major axes) is the cosine."""
    a, b = (flat_camera.fit_outline(rim)[0] for rim in (outer, inner))
    return float(np.degrees(np.arccos(min(1.0, (a.minor_px + b.minor_px) / (a.major_px + b.major_px)))))


def camera_of_marks(order: dict, marks: dict, mask: np.ndarray) -> tuple[camera.Camera, str]:
    """The camera that the marks in elements.yaml allow, and what to say about it."""
    size = mask.shape[::-1]
    if ring := marks.get('ring'):
        if not order.get('inner_diameter_mm'):
            raise ValueError('camera: ring needs "inner_diameter_mm" in order.json: it is the only size in the fit')
        more = {k: ring[k] for k in ('ignore', 'inner_px', 'outer_px', 'thickness_mm') if k in ring}
        cam = camera.fit_ring(mask, order['inner_diameter_mm'], ring['head_foot'], ring['head_top'], accept_low=True, **more)[0]      # judged by the caller, shown in camera.png
        note = (f"fit_ring: outline overlap {cam.overlap}" + (' BELOW ' + str(camera.MIN_OVERLAP) + ', check the marks'
                if cam.overlap < camera.MIN_OVERLAP else '') + f", head lean {cam.band['head_lean_deg']} deg, band "
                f"{cam.band['width_mm']} x {cam.band['thickness_mm']} mm; LOOK at camera.png (green and red on the band's edges)")
        return cam, note
    if stone := marks.get('stone'):
        cam = flat_camera.camera_from_stone(size, stone['outline'], stone['mm'], nearer_px=stone.get('nearer'), focal_px=marks.get('focal_px'))[0]
    elif length := marks.get('length'):
        tilt = (flat_camera.tilts_from_round(size, marks['round'], nearer_px=marks.get('nearer'))[0]
                if 'round' in marks else None)
        if loop := marks.get('loop'):
            if loop.get('seen_from') not in ('above', 'below'):
                raise ValueError('camera: loop needs `seen_from: above` or `below`: a loop looks the same both ways')
            lean = lean_from_loop(loop['outer'], loop['inner'])
            tilt = (lean if loop['seen_from'] == 'above' else -lean, 0.0)
        cam = flat_camera.camera_from_length(size, length['ends'], length['mm'], tilt_deg=tilt, focal_px=marks.get('focal_px'))
    else:
        raise ValueError(f'camera: give ring, stone or length (with round or loop for the lean), got {sorted(marks)}')
    return cam, f"flat_camera: tilted {cam.band['tilt_deg']} deg, lengths to {cam.band['scale_error_pct']} %"


def _under_its_limit(cam: camera.Camera, note: str) -> None:
    """A pixel read through a camera under its limit lands in the wrong place: nothing is built on it."""
    if cam.overlap < camera.MIN_OVERLAP:
        raise ValueError(f'nothing is built: the camera marks do not fit ({note}). Do next, running again after each: '
                         '(1) `ignore:` boxes round everything that is not plain round band (head, shoulders, twists, stones); '
                         '(2) `head_foot:` and `head_top:` on the head\'s middle line; (3) click 6 or more `inner_px:` on the '
                         'finger hole\'s nearer rim and `outer_px:` on the band\'s outside. A band that is not round, or hidden '
                         'for most of the way, cannot fit: ask for another photo')


def traced(mask: np.ndarray) -> tuple[list, list]:
    """The mask's largest outline and the openings inside it, as polygons."""
    def lines(m):
        return [np.round(approximate_polygon(q - 1, 2.0)[:, ::-1], 1).tolist() for q in find_contours(np.pad(m, 1).astype(float), .5)]
    filled = ndi.binary_fill_holes(mask)
    holes, n = ndi.label(filled & ~mask)
    big = [i for i in range(1, n + 1) if (holes == i).sum() >= .002 * mask.sum()]
    outer = max(lines(filled), key=lambda q: np.prod(np.ptp(q, axis=0)))
    return outer, [line for i in big for line in lines(holes == i)]


def _ball(at, r: float) -> m3d.Manifold:
    return m3d.Manifold.sphere(r, 24).translate(tuple(map(float, at)))


def _cast(cam: camera.Camera, pixels, side: bool, at: float) -> np.ndarray:
    """Photo pixels -> the plane's own (u, v) mm: (x, y) on the plane z = at; side: (x, z) on the plane y = at."""
    p = np.atleast_2d(np.asarray(pixels, float))
    o, d = cam.rays(p)
    if not side:
        return trace.Flat(at).hit(o, d)[:, :2]
    return (o + d * ((at - o[..., 1]) / d[:, 1])[:, None])[:, [0, 2]]


def _domed(face, span: float, height_mm: float) -> m3d.Manifold:
    """A dome on `face` from z = 0: LEVELS steps, each the outline drawn in by what a half ellipse of this height takes off."""
    low, high = 0.0, span
    for _ in range(20):
        mid = (low + high) / 2
        low, high = (mid, high) if face.offset(-mid, m3d.JoinType.Round).area() > 0 else (low, mid)
    steps = [face.offset(-low * (1 - np.sqrt(1 - (i / LEVELS) ** 2)), m3d.JoinType.Round).extrude(.3 + height_mm * (i + 1) / LEVELS)
             for i in range(LEVELS)]
    return m3d.Manifold.batch_boolean(steps, m3d.OpType.Add)


def _inwards(body: m3d.Manifold, wall: float) -> m3d.Manifold:
    """The part of a dome at least `wall` under its top and sides, down to its flat back: what is common to its copies
    shifted by `wall` every way but upwards. (A smaller stepped dome leaves half the wall where the steps cross.)"""
    ball = np.asarray(m3d.Manifold.sphere(wall * 1.15, 24).to_mesh().vert_properties)[:, :3]     # 15 %: the steps' corners
    return m3d.Manifold.batch_boolean([body.translate([float(v) for v in d]) for d in ball if d[2] <= 1e-6],     # a copy shifted down bounds what lies above
                                      m3d.OpType.Intersect)


def solid(shape: str, points, cam: camera.Camera, plane=('top', 0.0), *, thick_mm: float = THICK_MM, height_mm: float = 2.0,
          width_px: float = 0.0, z_mm: float = 0.0, stones=(), holes=(), back: str = 'solid') -> trimesh.Trimesh:
    """One element's starting solid in piece mm, on the outline that `cam` sees. plane: ('top', z0), the face of a flat
    piece or the top of a ring's band, built up from z0 + z_mm; ('side', 0), the plane through a ring's finger hole across
    the finger, its profile built both ways along the finger and moved z_mm towards the lens."""
    side = plane[0] == 'side'
    lens = 1.0 if cam.towards_viewer[1] >= 0 else -1.0
    at = lens * z_mm if side else plane[1] + z_mm
    p = np.atleast_2d(np.asarray(points, float))
    xy = _cast(cam, p, side, at)
    mm_px = 1 / cam.px_per_mm
    if shape == 'wire':
        r = width_px * mm_px / 2
        if not r > 0 or len(p) < 2:
            raise ValueError('a wire needs width_px above 0 and two points or more')
        ends = [_ball((x, y, 0), r) for x, y in xy]
        made = m3d.Manifold.batch_boolean([m3d.Manifold.batch_hull([a, b]) for a, b in zip(ends, ends[1:])], m3d.OpType.Add)
    elif shape == 'stones':
        if not len(stones):
            raise ValueError('no stones were read in this field: give their places as shape: dome elements')
        places = _cast(cam, [q[:2] for q in stones], side, at)
        made = m3d.Manifold.batch_boolean([_ball((u, v, 0), d * mm_px / 2) for (u, v), (_, _, d) in zip(places, stones)],
                                          m3d.OpType.Add)
    else:
        if len(p) < 3:
            raise ValueError(f'a {shape} needs an outline of 3 points or more')
        # the traced outline shows the walls too: keep what lies inside it on both faces, or a slanted view draws the depth twice
        deep = thick_mm if shape == 'plate' else .3 + height_mm
        ends = (at - deep / 2, at + deep / 2) if side else (at, at + deep)
        cut = () if shape == 'dome' else holes                              # a dome's windows are cut through it below
        face = m3d.CrossSection.batch_boolean(
            [m3d.CrossSection([_cast(cam, q, side, e) for q in (p, *cut)], m3d.FillRule.EvenOdd) for e in ends],
            m3d.OpType.Intersect)
        if face.area() <= 0:
            raise ValueError(f'this {shape} is narrower on the photo than its own depth of {deep} mm seen at this slant: '
                             'give a smaller thick_mm or height_mm, or a wire')
        if shape == 'plate':
            made = face.extrude(thick_mm)
        else:
            made = _domed(face, float(np.ptp(xy, axis=0).max()), height_mm)
            if back not in ('solid', 'hollow'):
                raise ValueError(f'a dome\'s back is solid or hollow, not {back!r}')
            if back == 'hollow' and height_mm <= SHELL_MM:
                raise ValueError(f'a dome {height_mm} mm high cannot be hollowed: its wall is {SHELL_MM} mm')
            if holes or back == 'hollow':                                # openwork, or a hollowed back: a shell, open behind
                inside = _inwards(made, SHELL_MM)
                if height_mm > SHELL_MM and inside.volume() > 0:
                    made -= inside.translate((0, 0, -.01))
            if holes:
                windows = m3d.CrossSection([_cast(cam, q, side, at + deep / 2) for q in holes], m3d.FillRule.Positive
                                           ) + m3d.CrossSection([_cast(cam, q, side, at + deep / 2)[::-1] for q in holes],
                                                                m3d.FillRule.Positive)
                made -= windows.extrude(deep + 2).translate((0, 0, -1))
        if side and shape == 'dome':                        # both ways from its plane: its widest section on the drawing
            made += made.mirror((0.0, 0.0, 1.0))
        elif side and shape != 'wire':                      # a wire's balls sit on the plane as they are
            made = made.translate((0.0, 0.0, -made.bounding_box()[5] / 2))
    if side:                                                                      # (u, v, w) -> (x, y, z) = (u, -w, v)
        made = made.transform([[1, 0, 0, 0], [0, 0, -1, at], [0, 1, 0, 0]])
    else:
        made = made.translate((0.0, 0.0, float(at)))
    return _mesh(made, shape)


def _shoulder_marks(shape, r_in: float, cam: camera.Camera, outside, across) -> tuple:
    """(angle from the head, thickness) at each marked point of the outline, and the width where `across` was marked
    (None without). The outline is made by whichever side edge of the band reaches further out, so of the two edges
    that could explain a point the one needing less thickness is it."""
    d = np.linspace(-np.pi, np.pi, 1441)[:-1][:, None]
    t = np.linspace(.4, 8, 381)[None]
    w, base = float(shape[0]), float(shape[3])
    wide, slope = None, 0.0                                         # slope: mm of width for each mm of thickness
    for _ in range(8):                                              # the width moves the edges, the edges the thickness
        half = 0 * d * t + np.maximum(w + slope * (t - base), FLOOR_MM) / 2
        sheets = [cam.project(np.stack([(r_in + t) * np.sin(d) + 0 * half, y, (r_in + t) * np.cos(d) + 0 * half],
                                       -1).reshape(-1, 3))[0] for y in (-half, half)]
        read = []
        for q in np.atleast_2d(np.asarray(outside, float)):
            fits = []
            for px in sheets:
                miss = np.linalg.norm(px - q, axis=1)
                i, j = np.unravel_index(int(np.argmin(miss)), (d.shape[0], t.shape[1]))
                fits.append((miss.min() > 4, float(t[0, j]), float(d[i, 0])))
            far, thick, angle = min(fits)
            if far:
                raise ValueError(f'shoulders: outside point {q.round().tolist()} is not on the band\'s outline')
            read.append((angle, thick))
        read = np.array(sorted(read))
        if across is None:
            return read, None, None
        ys, angles = [], []
        for q in np.asarray(across, float):
            origin, ray = (np.atleast_2d(a)[0] for a in cam.rays([q]))
            thick = float(np.interp(0 if not ys else angles[0], read[:, 0], read[:, 1], left=base, right=base))
            for _ in range(3):                                      # where the ray meets the outside of the band there
                a, b = ray[[0, 2]] @ ray[[0, 2]], 2 * origin[[0, 2]] @ ray[[0, 2]]
                c = origin[[0, 2]] @ origin[[0, 2]] - (r_in + thick) ** 2
                if b * b < 4 * a * c:
                    raise ValueError(f'shoulders: across point {q.round().tolist()} is not on the band')
                hits = [origin + ray * (-b + s * np.sqrt(b * b - 4 * a * c)) / (2 * a) for s in (-1, 1)]
                angle, hit = min(((float(np.arctan2(h[0], h[2])), h) for h in hits), key=lambda q: abs(q[0]))     # the head's side
                thick = float(np.interp(angle, read[:, 0], read[:, 1], left=base, right=base))
            ys.append(hit[1])
            angles.append(angle)
        wide, where = float(abs(ys[1] - ys[0])), float(np.mean(angles))
        there = float(np.interp(where, read[:, 0], read[:, 1], left=base, right=base)) - base
        if there < .15:
            raise ValueError('shoulders: mark `across` where the band has thickened, near the head')
        slope = .5 * slope + .5 * float(np.clip((wide - w) / there, 0, 8))
    return read, wide, where


def _shouldered(v: np.ndarray, shape, r_in: float, cam: camera.Camera, marks: dict) -> np.ndarray:
    """The band's vertices with the marked shoulders: thickness from the outline, easing back to the fitted band 30
    degrees beyond the outermost marks; width grows with the thickness, by what `across` shows at its place."""
    read, wide, where = _shoulder_marks(shape, r_in, cam, marks['outside'], marks.get('across'))
    if marks.get('symmetric', True):              # one profile for both shoulders: a mark's error on one side is halved
        far = np.linspace(0, np.abs(read[:, 0]).max(), 40)
        sides = [read[read[:, 0] * s >= 0] * (s, 1) for s in (1, -1)]
        both = [np.interp(far, side[:, 0][np.argsort(side[:, 0])], side[:, 1][np.argsort(side[:, 0])]) for side in sides if len(side)]
        read = np.array(sorted([*zip(far, np.mean(both, 0)), *zip(-far[1:], np.mean(both, 0)[1:])]))
        where = None if where is None else abs(where)
    angle = np.arctan2(v[:, 0], v[:, 2])
    r = np.linalg.norm(v[:, [0, 2]], axis=1)
    band_t = shape[3] + shape[4] * np.cos(np.arctan2(v[:, 2], v[:, 0])) + shape[5] * np.sin(np.arctan2(v[:, 2], v[:, 0]))
    band_w = shape[0] + shape[1] * np.cos(np.arctan2(v[:, 2], v[:, 0])) + shape[2] * np.sin(np.arctan2(v[:, 2], v[:, 0]))
    ease = np.radians(30)
    at = np.r_[read[0, 0] - ease, read[:, 0], read[-1, 0] + ease]
    extra = np.interp(angle, at, np.r_[0.0, read[:, 1] - shape[3], 0.0], left=0.0, right=0.0)
    thick = np.maximum(band_t + extra, FLOOR_MM)
    out = v.copy()
    out[:, [0, 2]] *= ((r_in + (r - r_in) * thick / band_t) / r)[:, None]
    if wide is not None:
        there = float(np.interp(where, at, np.r_[0.0, read[:, 1] - shape[3], 0.0]))
        out[:, 1] *= 1 + np.clip(extra * (wide - shape[0]) / there, 0, None) / band_w
    return out


def hoop(shape, r_in: float, cam: camera.Camera | None = None, heads=(), shoulders: dict | None = None) -> trimesh.Trimesh:
    """The band that `camera.fit_ring` found on the photo (`cam.band['shape']`), round the finger hole of radius r_in.
    heads: (outline on the photo, mm towards the lens, mm along the finger) of each head across the finger: the band is
    cut away from its underside up, kept FLOOR_MM inside it so that the two weld."""
    loops = camera._band_loops([0] * 6 + list(shape), r_in)
    n = camera.SEGMENTS
    v = np.concatenate([loop[:n] for loop in loops])
    i, j = np.meshgrid(np.arange(len(loops)), np.arange(n), indexing='ij')
    a, b = (i * n + j).ravel(), ((i + 1) % len(loops) * n + j).ravel()
    c, d = ((i + 1) % len(loops) * n + (j + 1) % n).ravel(), (i * n + (j + 1) % n).ravel()
    if shoulders:
        v = _shouldered(v, shape, r_in, cam, shoulders)
    m = trimesh.Trimesh(v, np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]))
    if m.volume < 0:
        m.invert()
    if not heads:
        return m
    band = m3d.Manifold(m3d.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))
    far = 4 * float(np.abs(v).max())
    for outline, towards, thick in heads:
        at = (1.0 if cam.towards_viewer[1] >= 0 else -1.0) * towards
        p = _cast(cam, outline, True, at)
        head = m3d.CrossSection([p], m3d.FillRule.EvenOdd)
        above = [m3d.CrossSection.batch_hull([m3d.CrossSection([np.array([a, b, b + [0, far], a + [0, far]])], m3d.FillRule.Positive)])
                 for a, b in zip(p, np.roll(p, -1, axis=0))]
        taken = m3d.CrossSection.batch_boolean([head, *above], m3d.OpType.Add).offset(-FLOOR_MM, m3d.JoinType.Round)
        if taken.area() <= 0:
            continue
        cutter = taken.extrude(thick).translate((0.0, 0.0, -thick / 2))
        band -= cutter.transform([[1, 0, 0, 0], [0, 0, -1, at], [0, 1, 0, 0]])
    return _mesh(band, 'band under a head')


def bail(anchor, inner_d: float, wire: float) -> trimesh.Trimesh:
    """The library's fixed loop (cad.pendants.loop_bail) in the pendant's face plane, above `anchor`."""
    return _mesh(pendants.loop_bail(anchor, inner_d, wire)[0], 'bail')


def _loop_size(loop: dict, cam: camera.Camera) -> tuple[float, float]:
    """(inner Ø, wire) in mm of the loop whose two rims are marked: a ring's long axis is not foreshortened."""
    outer, inner = (flat_camera.fit_outline(loop[side])[0].major_px * cam.dist / cam.focal for side in ('outer', 'inner'))
    return inner, (outer - inner) / 2


def _hung(solids, chain_mm: float | None, seen: tuple | None = None) -> dict:
    """Where the loop goes: the top of the body over its middle of weight, so that it hangs level."""
    body = join(solids)
    made = m3d.Manifold(m3d.Mesh(np.asarray(body.vertices, np.float32), np.asarray(body.faces, np.uint32)))
    anchor = pendants.top_on_line(made, float(body.center_mass[0]))
    inner_d, wire = pendants.bail_size(chain_mm, *(seen or ()))
    loop = dict(anchor=anchor.round(3).tolist(), inner_d=inner_d, wire=wire)
    centre = pendants.loop_bail(**loop)[1]['centre']
    return dict(loop=loop, centre=tuple(centre), chain=chain_mm or round(inner_d - pendants.CHAIN_PASS_MM, 2))


def oval(inner, tube_mm: float) -> trimesh.Trimesh:
    """A round tube on an oval (cad.bracelets.bangle_curves): inner axes along X and Z, the arm through +Y."""
    curve = bangle_curves.oval_curve(tuple(inner), tube_mm / 2)
    us = bangle_curves.stations(0.0, curve.length, 1.0, closed=True)
    a = np.linspace(0, 2 * np.pi, 96, endpoint=False)       # facets turn 3.75 degrees, under the quality bar of 5
    section = np.stack([tube_mm / 2 * np.cos(a), tube_mm / 2 * (1 + np.sin(a))], 1)
    return _mesh(bangle_curves.sweep(curve, us, np.tile(section, (len(us), 1, 1)), closed=True), 'oval band')


def on_band(points, cam: camera.Camera, band: dict, thick_mm: float = THICK_MM) -> trimesh.Trimesh:
    """An element read on the photo, seated on the band: flat, on the plane that touches the band where the camera sees
    the middle of its outline, standing thick_mm out of it and sunk to the band's middle to weld. band: {'inner': [a, b],
    'tube_mm': d} for an oval, {'r_mm': outer radius, 'width_mm': w, 'deep_mm': t} for a ring (finger axis +Y)."""
    t = np.linspace(0, 2 * np.pi, 1440, endpoint=False)[:, None]
    across = np.linspace(-.5, .5, 15)[None]
    if 'inner' in band:
        a, b = (v / 2 + band['tube_mm'] / 2 for v in band['inner'])
        n = np.stack([np.cos(t) / a, 0 * t, np.sin(t) / b], -1)
        n = n / np.linalg.norm(n, axis=-1, keepdims=True)
        deep = band['tube_mm']
        on = np.stack([a * np.cos(t), 0 * t, b * np.sin(t)], -1) + n * deep / 2
        width = deep
    else:
        n = np.stack([np.sin(t), 0 * t, np.cos(t)], -1)
        on, deep, width = n * band['r_mm'], band['deep_mm'], band['width_mm']
    on = on + np.array([0.0, 1.0, 0.0]) * (across * width)[..., None]
    normals = np.broadcast_to(n, on.shape)
    px, _ = cam.project(on.reshape(-1, 3))
    lens = cam.rot[2] * cam.dist
    facing = ((lens - on) * normals).sum(-1) / np.linalg.norm(lens - on, axis=-1) > .2
    want = np.asarray(points, float)
    want = (want.min(0) + want.max(0)) / 2
    miss = np.where(facing.ravel(), np.linalg.norm(px - want, axis=1), np.inf)
    k = int(np.argmin(miss))
    spot, up = on.reshape(-1, 3)[k], normals.reshape(-1, 3)[k]
    along = np.cross((0.0, 1.0, 0.0), up)
    along = along / np.linalg.norm(along)
    frame = np.stack([along, np.cross(up, along), up], 1)                       # element (u, v, w) -> piece
    origin, d = cam.rays(points)
    hit = origin + d * (((spot - origin) @ up) / (d @ up))[..., None]
    face = m3d.CrossSection([((hit - spot) @ frame)[:, :2]], m3d.FillRule.EvenOdd)
    if face.area() <= 0:
        raise ValueError('this outline on the band encloses nothing: it crosses itself or lies edge-on to the camera')
    made = face.extrude(thick_mm + deep / 2).translate((0.0, 0.0, -deep / 2))
    return _mesh(made.transform(np.column_stack([frame, spot]).tolist()), 'element on the band')


def _table(stone) -> tuple[float, float, float]:
    """(diameter, the table's height over the stone's girdle along its axis, the reach of its claws or beads) in mm."""
    from cad import heads as H
    size = float(np.atleast_1d(stone.size_mm)[0])
    return size, float(H.gem_solid('round', size, size).bounding_box()[5]), size / 2 + .4


def proud(metal: trimesh.Trimesh, stones: list) -> list[float]:
    """For each stone, how far the metal over and beside it stands above its table (mm; 0 or less: none does)."""
    pts = np.concatenate([metal.vertices, trimesh.sample.sample_surface(metal, 100_000, seed=0)[0]])
    out = []
    for stone in stones:
        _, table, reach = _table(stone)
        axis = np.asarray(stone.direction, float)
        rel = pts - np.asarray(stone.position, float)
        h = rel @ axis
        over = h[np.linalg.norm(rel - h[:, None] * axis, axis=1) < reach - .02]      # inside the dressing
        out.append(round(float(over.max(initial=table)) - table, 3))
    return out


def _cups(metal: trimesh.Trimesh, cam: camera.Camera, px: np.ndarray, origin, d) -> trimesh.Trimesh:
    """A stone seen within one of its own widths of the body, but off it, stands in a cup the outline did not draw: the
    cup rises to the stone, level with the body's metal nearest to it in the photo. Farther off, it stays a miss."""
    off = np.flatnonzero(~metal.ray.intersects_any(origin, d))
    if not len(off):
        return metal
    skin = trimesh.sample.sample_surface(metal, 40000, seed=0)[0]
    at_px, depth = cam.project(skin)
    cups = []
    for i in off:
        gap = np.linalg.norm(at_px - px[i, :2], axis=1)
        k = int(np.argmin(gap))
        if gap[k] > px[i, 2]:
            continue
        size = px[i, 2] * (cam.dist - depth[k]) / cam.focal
        top = origin[i] + d[i] * ((skin[k] - origin[i]) @ d[i])                  # on its ray, at that depth
        face = trimesh.creation.cylinder(radius=size * .75, height=size * .9, sections=32)
        face.apply_transform(trimesh.geometry.align_vectors((0, 0, 1), -d[i]))
        face.apply_translation(top + d[i] * size * .45)                                   # its front face at the stone
        foot = trimesh.creation.icosphere(2, .5)
        foot.apply_translation(skin[k] + d[i] * .3)
        cups.append(trimesh.util.concatenate([face, foot]).convex_hull)
    return join([metal, *cups]) if cups else metal


def _give_way(specs: list) -> None:
    """Stones read closer than their widths move apart along the line between them, each at most CROWD_MOVE_MM from
    where it was read. One that still crowds stays: the stone check lists it."""
    read = [np.array(s['position'], float) for s in specs]
    now = [p.copy() for p in read]
    for _ in range(20):
        for i, j in itertools.combinations(range(len(specs)), 2):
            apart = now[j] - now[i]
            far = np.linalg.norm(apart)
            short = (specs[i]['size_mm'][0] + specs[j]['size_mm'][0]) / 2 - far
            if short > 0 and far > 1e-6:
                for k, way in ((i, -1), (j, 1)):
                    moved = now[k] + way * apart / far * short / 2 - read[k]
                    now[k] = read[k] + moved * min(1.0, CROWD_MOVE_MM / max(np.linalg.norm(moved), 1e-9))
    for spec, p in zip(specs, now):
        spec['position'] = p.tolist()


def beads_of(stones: list, beads: list) -> str:
    """The two marked lists held against each other: in a bead setting every stone has BEADS_ROUND beads or more round
    it, one bead often shared. -> the line for start.md."""
    said = f'{len(stones)} stones and {len(beads)} beads marked'
    at = np.asarray(beads, float)
    bare = [[round(x), round(y)] for x, y, d in stones if (np.linalg.norm(at - (x, y), axis=1) < BEAD_ROUND_D * d).sum() < BEADS_ROUND]
    if not bare:
        return f'{said}, {BEADS_ROUND} or more beads round each'
    return f'{said}; fewer than {BEADS_ROUND} beads round the stone at {", ".join(map(str, bare))}: a bead taken for a stone, or a bead not marked'


def doubt_the_finder(parts: list, px_per_mm: float) -> None:
    """Stones the finder read smaller than anyone sets by hand are not placed: it has cut stones that stand half behind
    beads into pieces, or read beads or glints. Stones marked in elements.yaml stand as marked. Only a part flagged `found`
    is doubted: the draft no longer calls the finder, so none is today (a mark on the photo is a person's, not the finder's)."""
    for p in parts:
        seen = p['args'].get('stones') if p.get('found') else None
        if seen and (mm := float(np.median([d for _, _, d in seen])) / px_per_mm) < HAND_SET_MIN_MM:
            p['args']['stones'] = []
            p['read'] = (f'doubtful, mark by hand: {len(seen)} read at about {mm:.1f} mm, under the {HAND_SET_MIN_MM} mm anyone '
                         'sets. Stones cut apart by beads in front of them read like this. Mark `stones: [[x, y, width]]` '
                         'and `beads: [[x, y]]` on the element')


def seated(metal: trimesh.Trimesh, cam: camera.Camera, seen: list, karat: int) -> tuple[trimesh.Trimesh, list, list, list]:
    """Read stones ([x, y, diameter] in photo px) as round stones on the front of the drafted body: up to BEAD_MAX_MM in
    pave seats with shared beads (cad.earring_item.seated), larger ones in the library's claw head (cad.heads.claw_head),
    its basket sunk HEAD_SINK_MM into the body. -> (metal, stones, places [x, y] that miss the body, places of the
    stones the library's stone check does not find held)."""
    from cad import earring_item, heads as H, plan, quality
    from cad.types import Assembly, Part
    import seats                                          # its conversion keeps the union's vertices; ours would re-merge them
    if not len(seen):
        return metal, [], [], []
    px = np.asarray(seen, float)
    origin, d = cam.rays(px[:, :2])
    origin = np.broadcast_to(origin, d.shape)
    metal = _cups(metal, cam, px, origin, d)
    hits, ray, face = metal.ray.intersects_location(origin, d, multiple_hits=False)
    melee, big = [], []
    for at, i, f in sorted(zip(hits.tolist(), ray.tolist(), face.tolist()), key=lambda q: q[1]):
        at = np.array(at)
        size = max(BEAD_STONE_MIN_MM, round(float(px[i, 2] * (cam.dist - cam.project(at[None])[1][0]) / cam.focal), 2))
        near = np.linalg.norm(metal.triangles_center - at, axis=1) < size / 2
        near &= metal.face_normals @ metal.face_normals[f] > .5                   # this face of the body, not its wall
        normal = (metal.face_normals[near] * metal.area_faces[near, None]).sum(0) if near.any() else metal.face_normals[f]
        normal = normal / np.linalg.norm(normal)
        if size <= BEAD_MAX_MM:
            melee.append((i, dict(shape='round', size_mm=[size], position=at.tolist(), direction=normal.tolist())))
            continue
        head = H.claw_head('round', size, size, karat=karat, name=f'claw{i}')
        up = -head.meta['basket_z'] - HEAD_SINK_MM
        stand = up + head.stones[0].position[2]                                    # the girdle over the surface
        at = origin[i] + d[i] * (((at + normal * stand - origin[i]) @ normal) / (d[i] @ normal))      # still seen there
        big.append((i, H.place(head, plan.stone_frame(at - normal * head.stones[0].position[2], normal))))
    whole = m3d.Manifold(m3d.Mesh(np.asarray(metal.vertices, np.float32), np.asarray(metal.faces, np.uint32)))
    stones, order = [], []
    if big:
        item = earring_item.solidify([Part('body', 'ornament', whole), *(part for _, part in big)], 'body')
        whole, stones = item.solid, [placed.to_export() for placed, _ in item.stones]
        order = [i for i, _ in big]
    if melee:
        _give_way([spec for _, spec in melee])
        item = earring_item.seated(whole, [s for _, s in melee], 'body', karat, None)
        whole = item.solid
        stones += [placed.to_export() for placed, _ in item.stones]
        order += [i for i, _ in melee]
    for stone in stones:                                  # no claw or bead tip above a table: dressed down to it
        size, table, reach = _table(stone)
        cut = m3d.Manifold.cylinder(size, reach, reach, 48).translate((0, 0, table))
        frame = trimesh.geometry.align_vectors((0, 0, 1), stone.direction)
        frame[:3, 3] = stone.position
        whole -= cut.transform(frame[:3].tolist())
    loose = [order[k] for k, row in enumerate(quality.stone_checks(whole, stones)['rows']) if row['problems']] if stones else []
    place = lambda rows: [[round(float(v), 1) for v in px[i, :2]] for i in sorted(rows)]        # noqa: E731
    stones = [st for _, st in sorted(zip(order, stones), key=lambda q: q[0])]
    return seats.manifold_to_trimesh(whole), stones, place(set(range(len(px))) - set(order)), place(loose)


def _on_ring(element: dict, cam: camera.Camera, r_top: float, karat: int):
    """The library's claw head for the round stone whose girdle is traced on a ring's photo (`shape: head`): it stands
    on the finger's middle plane (y = 0), along the radius that the girdle's middle is seen on, its basket foot sunk
    HEAD_SINK_MM into the band where it meets it. r_top: that top's radius. -> the placed part."""
    from cad import heads as H, plan
    girdle = np.asarray(element['points'], float)
    centre = (girdle.min(0) + girdle.max(0)) / 2
    origin, d = (np.atleast_2d(v)[0] for v in cam.rays([centre]))
    if abs(d[1]) < .1:
        raise ValueError(f"element {element['name']!r}: this camera looks along the finger's middle plane, so the head's "
                         'place is not read; build it in build.py (engine/cad/heads.py)')
    at = origin - d * origin[1] / d[1]
    rho = float(np.hypot(at[0], at[2]))
    out = np.array([at[0], 0.0, at[2]]) / rho
    depth = cam.project(at[None])[1][0]
    width = round(float(np.linalg.norm(girdle[:, None] - girdle[None], axis=-1).max() * (cam.dist - depth) / cam.focal), 2)
    setting = element.get('setting', 'claws')
    if setting not in ('claws', 'bezel'):
        raise ValueError(f"element {element['name']!r}: setting is `claws` or `bezel`, got {setting!r}")
    if setting == 'bezel':
        head = H.bezel_head('round', width, width, name=element['name'], karat=karat)
        gz = float(head.stones[0].position[2])
        if (short := head.meta['bottom'] - (r_top - HEAD_SINK_MM - rho + gz)) > 0:          # its collet down to the band
            head = H.bezel_head('round', width, width, height=head.meta['height'] + short, name=element['name'], karat=karat)
        return H.place(head, plan.stone_frame(at - out * gz, out))
    tips = element.get('claw_tips')
    made = dict(shape='round', L=width, W=width, n_claws=len(tips) if tips else element.get('claws'),
                claw_d=round(float(element['claw_px'] * (cam.dist - depth) / cam.focal), 2) if element.get('claw_px') else None,
                name=element['name'], karat=karat)
    bare = H.claw_head(**made)
    gz = float(bare.stones[0].position[2])
    v = np.asarray(bare.shape.to_mesh().vert_properties)[:, :3]
    foot = min(float(np.hypot(*v[v[:, 2] < v[:, 2].min() + FOOT_MM].T[:2]).max()), .9 * r_top)
    # out where a wide foot meets the band the band has already fallen away round the finger; never down to the finger
    sink = min(HEAD_SINK_MM + r_top - np.sqrt(r_top ** 2 - foot ** 2), max(HEAD_SINK_MM, .8 * float(cam.band.get('thickness_mm', 0))))
    head = H.claw_head(**made, base_mm=round(max(rho - gz - r_top + sink, .6), 2))
    frame = plan.stone_frame(at - out * gz, out)
    if tips:
        from . import pair
        top = float(head.shape.bounding_box()[5])
        plane = at + out * (top - gz)
        o, rays = cam.rays(tips)
        o = np.broadcast_to(o, rays.shape)
        seen = o + rays * (((plane - o) @ out) / (rays @ out))[:, None]
        turn = pair._claw_turn(head.shape, (seen - frame[:3, 3]) @ frame[:3, :3][:, :2])
        a = np.radians(turn)
        spin = np.eye(4)
        spin[:2, :2] = [[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]
        frame = frame @ spin
    return H.place(head, frame)


def headed(metal: trimesh.Trimesh | None, cam: camera.Camera, heads: list, r_top: float, karat: int) -> tuple[trimesh.Trimesh, list]:
    """(metal, stones): a ring's claw heads (`shape: head`) joined to its body, their seats cut through both."""
    from cad import earring_item
    from cad.types import Part
    import seats
    parts = [_on_ring(element, cam, r_top, karat) for element in heads]
    if metal is not None:
        whole = m3d.Manifold(m3d.Mesh(np.asarray(metal.vertices, np.float32), np.asarray(metal.faces, np.uint32)))
        parts = [Part('body', 'ornament', whole), *parts]
    item = earring_item.solidify(parts, parts[0].name)
    return seats.manifold_to_trimesh(item.solid), [placed.to_export() for placed, _ in item.stones]


def ring_head(element: dict, cam: camera.Camera, r_top: float, karat: int) -> tuple[trimesh.Trimesh, list]:
    """(metal, stones) of one ring head alone."""
    return headed(None, cam, [element], r_top, karat)


def _oval_camera(order: dict, element: dict, size) -> tuple[camera.Camera, dict, str, str | None]:
    """(camera, the band's inner axes and tube, what was assumed, the question). The tube's middle line, marked on the
    photo, is an ellipse: its long axis gives the scale, how open it is gives the lean over the band."""
    seen = flat_camera.fit_outline(element['points'])[0]
    # a round outline has no long axis: its angle is noise
    if seen.minor_px < 0.98 * seen.major_px and abs((seen.angle_deg + 90) % 180 - 90) > 8:
        raise ValueError(f'oval: the band lies {seen.angle_deg:.0f} degrees off level: straighten the photo first')
    given = element.get('inner_mm')
    major = float(given[0] if given else order.get('inner_diameter_mm') or BANGLE_MM)
    ratio = float(given[1] / given[0]) if given else OVAL_RATIO
    mm_px = major / (seen.major_px - element['width_px'])
    tube = element['width_px'] * mm_px
    inner = [major, major * ratio]
    lean = np.degrees(np.arcsin(min(1.0, seen.minor_px / seen.major_px * (major + tube) / (major * ratio + tube))))
    assumed = ('' if given else f'; ASSUMED: inner oval {major} x {round(major * ratio, 1)} mm (give `inner_mm:`)')
    question = None if given else 'the bangle\'s two inner axes: its lean is read from them'
    cam = camera.facing(size, mm_px, seen.centre_px, (float(lean), 0.0))
    return cam, dict(inner=[round(v, 3) for v in inner], tube_mm=round(float(tube), 3)), f'the band\'s middle line, lean {lean:.0f} degrees{assumed}', question


def _mesh(made: m3d.Manifold, what: str) -> trimesh.Trimesh:
    if made.status() != m3d.Error.NoError or made.is_empty():
        raise ValueError(f'no solid came of this {what} ({made.status()}): its outline crosses itself or encloses nothing')
    v = made.to_mesh()
    return trimesh.Trimesh(v.vert_properties[:, :3], v.tri_verts)


def join(solids, welds: list | None = None, weld: bool = True) -> trimesh.Trimesh:
    """The parts as one body. Where two do not touch, a wire of twice FLOOR_MM crosses the shortest gap and its length
    goes into `welds`; weld=False (a pair of earrings) leaves them apart."""
    made = [m3d.Manifold(m3d.Mesh(np.asarray(s.vertices, np.float32), np.asarray(s.faces, np.uint32))) for s in solids]
    for one in made:
        _mesh(one, 'part')                                                        # an open part would vanish from the sum
    # flat bases that share one plane leave doubled points in the union, which any vertex merge then tears open
    made = [one.translate((i * STAGGER_MM, i * STAGGER_MM, i * STAGGER_MM)) for i, one in enumerate(made)]
    whole = m3d.Manifold.batch_boolean(made, m3d.OpType.Add)
    while weld:
        bodies = sorted((b for b in whole.decompose() if b.volume() > SPECK_MM3), key=lambda b: -b.volume())
        if len(bodies) < 2:
            break
        points = [b.to_mesh().vert_properties[:, :3] for b in bodies]
        rest = cKDTree(np.concatenate(points[1:]))
        d, i = rest.query(points[0])
        near = int(np.argmin(d))
        ends = points[0][near], rest.data[i[near]]
        # ends exactly on a vertex would tear the union as coplanar bases do: off it by microns, as the parts are
        whole += m3d.Manifold.batch_hull([_ball(q + np.array([.3, .7, 1.1]) * STAGGER_MM, FLOOR_MM) for q in ends])
        if welds is not None:
            welds.append(round(float(d[near]), 2))
    return _mesh(whole, 'build')


def _openings(mask: np.ndarray, outline, drawn=()) -> list:
    """The ground that the photo shows inside a plate's outline, past what is `drawn` as holes already: no metal there."""
    im = Image.new('1', mask.shape[::-1])
    pen = ImageDraw.Draw(im)
    pen.polygon([tuple(q) for q in outline], fill=1)
    taken = Image.new('1', mask.shape[::-1])
    for hole in drawn:
        ImageDraw.Draw(taken).polygon([tuple(q) for q in hole], fill=1, outline=1)
    inside = ndi.binary_erosion(np.asarray(im), iterations=2) & ~mask & ~ndi.binary_dilation(np.asarray(taken), iterations=4)
    patches, n = ndi.label(inside)
    big = np.isin(patches, 1 + np.flatnonzero(ndi.sum_labels(inside, patches, np.arange(1, n + 1)) >= OPENING_PX))
    return [np.round(approximate_polygon(q - 1, 1.5)[:, ::-1], 1).tolist()
            for q in find_contours(np.pad(big, 1).astype(float), .5)]


def _stroke_px(mask: np.ndarray, outline) -> float:
    """How wide the metal inside `outline` is, taken as long strokes: twice its area over the length of its edge."""
    im = Image.new('1', mask.shape[::-1])
    ImageDraw.Draw(im).polygon([tuple(q) for q in outline], fill=1)
    metal = mask & np.asarray(im)
    edge = metal & ~ndi.binary_erosion(metal)
    return 2 * float(metal.sum()) / max(int(edge.sum()), 1)


def _parts_of(spec: dict, cut: Image.Image, px_per_mm: float, on_plane) -> list[dict]:
    out, names = [], set()
    for e in spec['elements']:
        name, shape = str(e.get('name', '')), e.get('shape')
        if not name.isidentifier() or name in names:
            raise ValueError(f'element name {name!r}: give each element its own plain name')
        names.add(name)
        if shape not in SHAPES:
            raise ValueError(f'element {name!r}: no draft for this shape: {shape}. Shapes: {SHAPES}, or a ring of `curve`s')
        if not e.get('points') and shape != 'hoop':
            raise ValueError(f'element {name!r} has no points')
        made = {k: e[k] for k in ('thick_mm', 'height_mm', 'width_px', 'z_mm', 'holes', 'back', 'shoulders') if k in e}
        part = dict(name=name, shape=shape, points=e.get('points', []), args=made)
        if shape == 'head':
            part['setting'] = e.get('setting', 'claws')
        if on := e.get('on'):
            if on != 'band' or shape != 'plate':
                raise ValueError(f'element {name!r}: `on: band` seats a plate on the band; got on {on!r}, shape {shape!r}')
            part['on'] = on
        if shape == 'stones' and e.get('stones'):                       # marked by the agent: taken as they are
            made['stones'] = [[float(v) for v in row] for row in e['stones']]
            part['read'] = beads_of(made['stones'], e['beads']) if e.get('beads') else f"{len(made['stones'])} stones marked"
        elif shape == 'stones' and e.get('beads') is True:       # the answer to "polished beads or stones?"
            made['stones'] = []
            part['read'] = 'decided: polished beads, no stones'
        elif shape == 'stones':
            got = (stones_on_photo.marked(np.asarray(cut), e['points'], e['marked'], px_per_mm, e.get('table'), e.get('claws'),
                                          on_plane(np.asarray(e['marked'], float).mean(1)), e.get('setting')) if 'marked' in e
                   else stones_on_photo.Found(np.zeros((0, 2)), np.zeros(0), np.zeros(0), 'not marked yet: mark them by hand',
                                              ask='polished beads or stones?'))   # by eye only: the finder is not trusted
            made['stones'] = [[round(float(x), 1), round(float(y), 1), round(float(d), 1)]
                              for (x, y), d in zip(got.pixels, got.seen_px)]
            part['read'] = f'{len(got.pixels)} stones: {got.why}' if len(got.pixels) else got.why
            if got.doubt:
                part['doubt'], part['buy'] = got.doubt, got.buy
            if got.ask:
                part['ask'] = got.ask
        if shape == 'plate':
            if found := _openings(np.asarray(cut.getchannel('A')) > 128, e['points'], e.get('holes', ())):
                made['holes'] = [*e.get('holes', ()), *found]
                part['read'] = f'{len(found)} openings seen on the photo'
        p = np.asarray(part['points'], float)
        part['box_px'] = [*p.min(0).round().tolist(), *p.max(0).round().tolist()] if len(p) else 'the whole band'
        out.append(part)
    return out


def _script(order: dict, parts: list, cam: camera.Camera, bore: float | None, heads: list, hung: dict | None = None,
            ring_heads: list = (), r_top: float = 0.0) -> str:
    kept = {f.name: order[f.name] for f in fields(Order) if f.name in order and f.name != 'bail'}
    kept.setdefault('design', 'design')
    kept['karat'] = f'{karat_of(order)}k'
    drawn = [p for p in parts if p['shape'] != 'stones' or p['args'].get('stones')]
    remarks = tuple(f"{p['name']}: {p['buy']}" for p in parts if 'buy' in p)
    told = f', remarks={remarks!r}' if remarks else ''                       # printed on the spec sheet
    body = ['"""A starting shape from bench.start: every solid is the simplest one on its outline. Make each part right."""',
            'import numpy as np', '', 'from bench import camera, start', 'from bench.piece import Piece',
            'from bench.checklist import Order', '',
            f'CAMERA = {cam.to_dict()!r}', '', '',
            'def camera_of(photo):', "    return camera.Camera(**{**CAMERA, 'rot': np.array(CAMERA['rot'])})", '', '']
    for p in drawn:
        args = ''.join(f', {k}={v!r}' for k, v in p['args'].items())
        made = (f"start.hoop(CAMERA['band']['shape'], {bore / 2!r}, camera_of(photo), {heads!r}, {p['args'].get('shoulders')!r})"
                if p['shape'] == 'hoop' else
                f"start.ring_head({next(e for e in ring_heads if e['name'] == p['name'])!r}, camera_of(photo), {round(r_top, 3)!r}, {karat_of(kept)!r})[0]"
                if p['shape'] == 'head' else
                f"start.bail(**{p['args']!r})" if p['shape'] == 'bail' else
                f"start.oval(**{p['args']!r})" if p['shape'] == 'oval' else
                f"start.on_band({p['points']}, camera_of(photo), **{p['args']!r})" if p.get('on') else
                f"start.solid({p['shape']!r}, {p['points']}, camera_of(photo), {p['plane']!r}{args})")
        body += [f"def part_{p['name']}(photo):", f'    return {made}', '', '']
    listed = ', '.join(f"Part('{p['name']}', part_{p['name']}, photo" + (", material='white')" if p['shape'] == 'stones' else ')')
                       for p in drawn)
    metal = ', '.join(f"part_{p['name']}(photo)" for p in drawn if p['shape'] not in ('stones', 'head'))
    seen = [q for p in drawn if p['shape'] == 'stones' for q in p['args']['stones']]
    apart = ', weld=False' if order['kind'] in PAIRS else ''
    if order['kind'] == 'cufflinks':
        kept['bodies'] = 2
    hangs = ''
    if hung:
        hangs = f", bail=Bail({hung['centre']!r}, 'Z', {hung['chain']!r})"
        body.insert(body.index('from bench.piece import Piece'), 'from bench.bail import Bail')
    built = f'start.join([{metal}]{apart})'
    lines = [f'    metal, stones = {built}, []']
    if ring_heads:
        lines = [f'    metal, stones = start.headed({built}, camera_of(photo), {list(ring_heads)!r}, {round(r_top, 3)!r}, {karat_of(kept)!r})']
    if seen and metal:                 # a field alone has no body to seat its stones in
        under, more = ('metal', 'its') if ring_heads else (built, 'stones')
        lines = [*(lines if ring_heads else []), f'    metal, {more}, _, _ = start.seated({under}, camera_of(photo), {seen!r}, {karat_of(kept)!r})',
                 *(['    stones += its'] if ring_heads else [])]
    body += ['def parts(photo):', '    from bench.live import Part', f'    return [{listed}]', '', '',
             'def build(photo):', *lines, f'    return Piece(metal, stones, Order(**{kept!r}{hangs}), camera_of(photo), None{told})', '']
    return '\n'.join(body)


def _write_build(folder: Path, text: str) -> str:
    """build.py, unless someone has worked on it: then build.new.py. Its build() takes only this job's photo."""
    head = 'def build(photo):\n'
    text = text.replace(head, f'{head}    from bench.piece import own_photo\n'
                              f'    own_photo(photo, {photo_mark(folder / "photo.png")!r})\n', 1)
    path = folder / 'build.py'
    if path.is_file():
        first, _, rest = path.read_text(encoding='utf-8').partition('\n')
        if first != MARK + hashlib.sha256(rest.encode()).hexdigest()[:16]:
            path = folder / 'build.new.py'
    path.write_text(f'{MARK}{hashlib.sha256(text.encode()).hexdigest()[:16]}\n{text}', encoding='utf-8')
    return path.name


def nearest(order: dict, spec: dict) -> list[str]:
    ids = set(spec.get('vocabulary') or [])
    if not ids:
        return ['none looked up: add `vocabulary: [ids]` to elements.yaml']
    if order['kind'] not in finished.FAMILY_WORDS:
        return [f'none looked up: {order["kind"]!r} is no family of the finished pieces {list(finished.FAMILY_WORDS)}']
    if not any(finished.PIECES.glob('*/build.py')):                               # the jeweller's sandbox empties it
        return ['none looked up: the finished pieces cannot be seen from here']
    return [f'{p.id}: shares {", ".join(shared)} (agent/pieces/{p.id}/)' for p, shared in finished.most_like(order['kind'], ids)] or [
        'no finished piece shares an element']


def length_check(cam: camera.Camera, r_top: float, given: dict) -> str:
    """A ring's camera takes its scale from the finger size; a second known length, read at the head, proves it."""
    px = float(np.hypot(*np.subtract(given['to'], given['from'])))
    if not (px > 0 and given['mm'] > 0):
        raise ValueError(f'elements.yaml scale needs two different points and mm above 0, got {given}')
    depth = cam.project(np.array([[0.0, 0.0, r_top]]))[1][0]
    read = px * (cam.dist - depth) / cam.focal
    off = 100 * (read / given['mm'] - 1)
    return (f"- given length {given['mm']} mm (`scale:`) reads {read:.2f} mm on this camera, {off:+.1f} %" +
            (': **do not trust the sizes** until one of the two is explained' if abs(off) > 2 else ''))


# Fitted over true, (width lo, hi), (thickness lo, hi), on drawn rings, by the degrees between the finger and the line of
# sight (up to the first number). 6 rings under 38, 80 up to 64; past that one ring of three read 83 % too thick.
BAND_ERROR = ((38, (.74, 1.0), (.93, 1.02)), (64, (.90, 1.10), (.79, 1.23)))
SHANK_MM, SHANK_FAIL_MM = 1.0, 0.8                  # castability: a solid shank under the first warns, under the second fails


def band_decisions(width: float, thick: float, angle: float, given: bool) -> list[str]:
    """The start.md lines for a band's two sizes: the builder decides them inside what the view allows. Never a
    question to the customer: nobody knows a ring's thickness from a photo."""
    row = next((r for r in BAND_ERROR if angle <= r[0]), None)
    seen = f'the finger is {angle:.0f} degrees off the line of sight'
    span = lambda read, lo_hi, floor: (f'between {max(floor, read / lo_hi[1]):.2f} to {max(floor, read / lo_hi[0]):.2f} mm'   # noqa: E731
                                       if row else 'not to be trusted at this view: take a lower one, or judge by the overlay')
    lines = [f"- band thickness {thick:.2f} mm was given (`thickness_mm:`): if you chose it and did not read it, the sheet says "
             "'thickness chosen, not read'" if given else
             f"- **DECIDE** the band's thickness (not a question to the customer): read {thick:.2f} mm, {seen}, so it is "
             f"{span(thick, row and row[2], SHANK_MM)}; never under {SHANK_MM} mm ({SHANK_FAIL_MM} fails). A light order takes "
             'the lower end, a standard one the reading. Give it as `thickness_mm:` under `camera: ring:`, draft again, and '
             "the outline on the photo must still agree. The sheet says 'thickness chosen, not read'. A second angle narrows it"]
    lines.append(f"- **DECIDE** the band's width: read {width:.2f} mm, so it is {span(width, row and row[1], 0.0)}. Set "
                 "CAMERA['band']['shape'][0] in build.py and keep what lies on the photo; a second angle narrows it. "
                 "The sheet says 'width chosen, not read'")
    return lines


def unfinished(parts, scale_from: str, setting: tuple | None = None, band: dict | None = None) -> list[str]:
    """The start.md lines that keep a draft from being taken for the piece."""
    seen = sum(len(p['args'].get('stones', ())) for p in parts if p['shape'] == 'stones')
    heads = sum(2 if p.get('copied') else 1 for p in parts if p['shape'] == 'head')
    lines = ['', '## Not finished: a draft, not the piece', '',
             '- stones: ' + ((f'{heads} stones set in library heads (round; check the cut; bezels and claws as marked)' if any(p.get('setting') == 'bezel' for p in parts) else
                              f'{heads} stones set in library claw heads (round; check the cut and the claw count)') if heads else
                             (f'{seen} stones seen, {len(setting[0])} set in the body (beads up to {BEAD_MAX_MM} mm, claws above; a smaller stone than {BEAD_STONE_MIN_MM} mm is set at that size); '
                              f'miss the body at photo px {setting[1] or "none"}; not held, size or place to be decided, at '
                              f'{setting[2] or "none"}') if setting else
                             f'{seen} stones seen, none set' if seen else 'none read (name each field as shape: stones)') +
             '; other seats, prongs and bezels are yours (engine/seats.py, engine/cad/heads.py)',
             *([f'- **doubt the reading of the stones**: {tiny} of them are under {HAND_SET_MIN_MM} mm, which nobody sets by hand. '
                'Likely beads or glints were read as stones: count them on the photo and name the fields yourself']
               if (tiny := sum(st.size_mm[0] < HAND_SET_MIN_MM for st in (setting[0] if setting else ()))) else []),
             *(f"- {p['name']}: seen in the photo, not placed: {p.get('read')}. Give each stone as `shape: head` or set it in build.py"
               for p in parts if p['shape'] == 'stones' and not p['args'].get('stones')),
             *(f"- {p['name']}: basket depth read {p['basket_mm']} mm (the foot's radius is the library's)" if p.get('basket_mm')
               else f"- {p['name']}: basket depth not seen: the deep basket, the one whose width fits the photo (`basket: open` if the culet shows below it)"
               if p.get('basket') == 'deep' else
               f"- {p['name']}: basket depth not seen, ASSUMED: an open basket round the pavilion, the post on a cross bar under the culet (`basket: deep` for rails under it). Ask the customer, or give it in the spec "
                    '(`basket_low:` on a view that shows the side, lean 40 degrees or more)' for p in parts if p['shape'] == 'head' and 'side' in p and p.get('setting') != 'bezel'),
             *(f"- {p['name']}: a ring head: the library's {'bezel' if p.get('setting') == 'bezel' else 'claws and basket'} down to the band; its own form was not read"
               for p in parts if p['shape'] == 'head' and 'side' not in p),
             '- the stones on the photo are not counted: write `Piece.photo_stones` (`[]` for none), or hand-over refuses',
             *(band_decisions(**band) if band and any(p['shape'] == 'hoop' for p in parts) else []),
             '- the back, hinges, clasps and links are not built']
    lines += [f"- {p['name']}: a solid dome. If the photo shows windows through it, trace them as its `holes:`; "
              'if its back is open (ask, or a photo of the back), `back: hollow`'
              for p in parts if p['shape'] == 'dome' and not p['args'].get('holes') and p['args'].get('back') != 'hollow']
    lines += [f"- {p['name']}: back hollowed to {SHELL_MM} mm wall" for p in parts if p['args'].get('back') == 'hollow']
    for p in parts:
        if p['shape'] == 'hoop' and p['args'].get('shoulders'):
            if not p['args']['shoulders'].get('across'):
                lines.append(f"- {p['name']}: shoulder width not seen (mark `across:`, or ask): the plain band's width is kept")
        elif p['shape'] == 'hoop':
            lines.append(f"- {p['name']}: if the band swells into shoulders by the head, mark them (`shoulders:`)")
    if scale_from.startswith('ASSUMED'):
        lines += [f'- every size is {scale_from}: give one real dimension as `scale:` in elements.yaml']
    return lines


def picture(folder: Path, cut: Image.Image, mask: np.ndarray, have: np.ndarray, parts) -> None:
    """start.png: the photo, red where the shape and the photo differ, a box round each element."""
    shot = Image.alpha_composite(Image.new('RGBA', cut.size, 'white'), cut).convert('RGB')
    red = np.asarray(Image.fromarray(have).resize(cut.size))
    shot = Image.fromarray(np.where((red ^ mask)[..., None], (np.asarray(shot) * .4 + np.array([255, 0, 0]) * .6),
                                    np.asarray(shot)).astype(np.uint8))
    draw = ImageDraw.Draw(shot)
    for p in (q for q in parts if q['points']):
        draw.rectangle(p['box_px'], outline=(0, 90, 255), width=2)
        draw.text((p['box_px'][0] + 3, p['box_px'][1] + 2), p['name'], fill=(0, 90, 255))
    shot.save(folder / 'start.png')


def start(folder) -> dict:
    t0 = time.monotonic()
    folder = Path(folder)
    order, cut = read_order(folder), cut_out(folder)
    mask = np.asarray(cut.getchannel('A')) > 128
    if not mask.any():
        raise ValueError('the cut-out is empty: photo.png shows no piece')
    if order['kind'] == 'earrings':
        from . import pair                                                     # it builds on this module
        return pair.run(folder, order, cut)
    spec_path = folder / 'elements.yaml'
    spec = (yaml.safe_load(spec_path.read_text(encoding='utf-8')) or {}) if spec_path.is_file() else {}
    flat = not spec.get('elements')
    if flat:
        if order['kind'] == 'cufflinks':
            bodies = _flat_faces(mask)
        else:
            outer, openings = traced(mask)
            bodies = [dict(name='body', shape='plate', points=outer, holes=openings)]
        if not spec_path.is_file():
            spec_path.write_text(TEMPLATE + ''.join('  - ' + json.dumps(b) + '\n' for b in bodies), encoding='utf-8')
        spec = dict(spec, elements=bodies)
    if 'top' in (spec.get('camera') or {}) or any(e.get('shape') == 'curve' for e in spec['elements']):
        from . import ring_curves                                              # it builds on this module
        return ring_curves.run(folder, order, cut, spec)
    marks = spec.get('camera')
    band = next((e for e in spec['elements'] if e.get('shape') == 'oval'), None)
    if band and marks:
        raise ValueError('an oval band sets the camera itself: take `camera:` out of elements.yaml')
    if marks:
        cam, camera_note = camera_of_marks(order, marks, mask)
        question, scale_from = None, 'the camera marks'
        if 'ring' in marks:
            camera.band_over(folder / 'cutout.png', cam, order['inner_diameter_mm']).save(folder / 'camera.png')
            _under_its_limit(cam, camera_note)
    if band:
        cam, made_oval, camera_note, question = _oval_camera(order, band, cut.size)
        scale_from = 'the band\'s middle line'
    elif not marks:
        mm_px, scale_from, question = scale_of(order, spec, mask)
        ys, xs = np.nonzero(mask)
        cam = camera.facing(cut.size, float(mm_px), ((xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2))
        camera_note = 'NOT READ: taken as face-on'
        if order['kind'] in ROUND_THE_FINGER:
            turned = 'mark the camera (`camera: ring:` in elements.yaml). Until then this is a flat draft in the photo\'s plane'
            question = f'{question}; and {turned}' if question else turned
    ringed = bool(marks) and 'ring' in marks
    r_in = order['inner_diameter_mm'] / 2 if ringed else None
    top = r_in + cam.band['shape'][3] if ringed else 0.0
    view = np.abs(cam.towards_viewer)                    # round the finger, an outline lies on the plane that the camera sees best
    plane = ('side', 0.0) if ringed and view[1] > view[2] else ('top', round(float(top), 3))
    parts = _parts_of(spec, cut, cam.px_per_mm, lambda px: _cast(cam, px, plane[0] == 'side', plane[1]))
    depth_lines = []
    if spec.get('depth'):
        if not marks or 'ring' in marks or not marks.get('focal_px'):
            raise ValueError('depth: needs `camera: stone:` or `length:` with the real lens, `focal_px:` (flat_camera.lens_from_photo), '
                             'and a flat piece')
        depth_lines = twin_form.apply(cam, spec, parts)
    ring_heads = [{k: e[k] for k in ('name', 'points', 'claws', 'claw_tips', 'claw_px', 'setting') if k in e}
                  for e in spec['elements'] if e.get('shape') == 'head']
    if ring_heads and not (ringed and any(p['shape'] == 'hoop' for p in parts)):
        raise ValueError('shape: head needs an earring, or a ring with `camera: ring:` and its {shape: hoop} band; '
                         'elsewhere use engine/cad/heads.py in build.py')
    for p in (q for q in parts if q['shape'] == 'oval'):
        p['args'] = dict(made_oval)
    if any(p['shape'] == 'hoop' for p in parts) and not ringed:
        raise ValueError('a hoop is the band that `camera: ring:` finds: mark the camera first')
    for p in parts:
        p['plane'] = plane
        if p['shape'] == 'plate' and (p['args'].get('holes') or p['plane'][0] == 'top') and 'thick_mm' not in p['args']:
            wide = _stroke_px(mask, p['points']) / cam.px_per_mm
            p['args']['thick_mm'] = round(float(np.clip(wide, FLOOR_MM, THICK_MM)), 2)          # a thin part is as deep as wide
    if on_parts := [p for p in parts if p.get('on')]:
        if any(p['shape'] == 'oval' for p in parts):
            under = dict(made_oval)
        elif ringed:
            width, thick = float(cam.band['shape'][0]), float(cam.band['shape'][3])         # camera._band_loops
            under = dict(r_mm=round(float(top), 3), width_mm=round(width, 3), deep_mm=round(thick, 3))
        else:
            raise ValueError('`on: band` needs a band under it: a shape: oval element, or a ring\'s camera')
        for p in on_parts:
            p['args'] = dict(band=under, thick_mm=p['args'].get('thick_mm', THICK_MM))
            p['plane'] = ('on the band', 0.0)
    doubt_the_finder(parts, cam.px_per_mm)
    drawn = [p for p in parts if p['shape'] != 'stones' or p['args'].get('stones')]
    heads = []
    for p in drawn if ringed else ():                    # a head stands over the finger's middle line: it takes the band there
        if p.get('on') or p['shape'] not in ('plate', 'dome'):
            continue
        if p['plane'][0] == 'top':
            p['plane'] = ('top', round(float(top) - FLOOR_MM, 3))           # sunk into the band, to weld
            continue
        p['args'].setdefault('thick_mm', round(float(cam.band['shape'][0]), 2))        # as thick as the band, not a leaf
        xz = _cast(cam, p['points'], True, 0.0)
        if xz[:, 0].min() < 0 < xz[:, 0].max() and xz[:, 1].max() > r_in:
            thick = p['args']['thick_mm'] if p['shape'] == 'plate' else 2 * p['args'].get('height_mm', 2.0)
            heads.append((p['points'], p['args'].get('z_mm', 0.0), thick))
    if not drawn:
        raise ValueError('nothing to build: ' + '; '.join(f"{p['name']}: {p.get('read')}" for p in parts))
    solids = {p['name']: hoop(cam.band['shape'], r_in, cam, heads, p['args'].get('shoulders')) if p['shape'] == 'hoop'
              else on_band(p['points'], cam, **p['args']) if p.get('on')
              else oval(**p['args']) if p['shape'] == 'oval'
              else ring_head(next(e for e in ring_heads if e['name'] == p['name']), cam, float(top), karat_of(order))[0] if p['shape'] == 'head'
              else solid(p['shape'], p['points'], cam, p['plane'], **p['args']) for p in drawn}
    hung = None
    if order['kind'] == 'pendant' and not flat and spec.get('bail') != 'none':
        loop = (spec.get('camera') or {}).get('loop')
        hung = _hung([solids[p['name']] for p in drawn if p['shape'] != 'stones'], order.get('chain_width_mm'),
                     _loop_size(loop, cam) if loop else None)
        part = dict(name='bail', shape='bail', points=[], args=hung['loop'], plane=('top', 0.0), read='library loop, sized from the marked rims' if loop else 'library loop, no photo')
        solids['bail'] = bail(**hung['loop'])
        box = cam.project(solids['bail'].vertices)[0]
        part['box_px'] = [*box.min(0).round().tolist(), *box.max(0).round().tolist()]
        parts, drawn = parts + [part], drawn + [part]
    welds: list = []
    joined = None
    if body := [solids[p['name']] for p in drawn if p['shape'] not in ('stones', 'head')]:     # a field alone has nothing to weld
        joined = join(body, welds, weld=order['kind'] not in PAIRS)
    if ring_heads:
        joined = headed(joined, cam, ring_heads, float(top), karat_of(order))[0]
    read = [q for p in drawn if p['shape'] == 'stones' for q in p['args']['stones']]
    setting = seated(joined, cam, read, karat_of(order))[1:] if read and joined is not None else None
    width = min(cut.width, fit_photo.WIDTH)
    have = np.logical_or.reduce([fit_photo.shadow(cam, s, width) for s in solids.values()])
    regions = fit_photo.regions(fit_photo._shrunk(mask, width), have, cut.width / width / cam.px_per_mm)
    build = _write_build(folder, _script(order, parts, cam, None if r_in is None else 2 * r_in, heads, hung, ring_heads, float(top)))

    picture(folder, cut, mask, have, parts)

    seconds = round(time.monotonic() - t0, 1)
    lines = [f'# Start of {folder.name}', '']
    patches, n = ndi.label(mask)
    loose = sum((patches == i).sum() > .001 * mask.sum() for i in range(1, n + 1)) - 1
    if question:
        lines += [f'**Ask first: {question}.**', '']
    for p in (q for q in parts if 'doubt' in q):
        lines += [f"**Ask the customer: {p['name']}: {p['doubt']}** {p['buy']}.", '']
    for p in (q for q in parts if 'ask' in q):
        lines += [(f"**Decide and write down: {p['name']}: {p['ask']}** Look at `stones_on_photo.enlarged`. In elements.yaml give "
                   'it `beads: true` (and draw the beads as a plate or dome), or `marked:` with every stone.'), '']
    lines += [f'- scale: {1 / cam.px_per_mm:.4f} mm per px, from {scale_from}',
              f'- camera: {camera_note}',
              f'- cut-out: cutout.png, {int(mask.sum())} px of piece; picture: start.png (red: where the shape and the photo differ)',
              f'- written: {build} in {seconds} s']
    if welds:
        lines += [f'- **{len(welds)} weld(s) added**, a {2 * FLOOR_MM} mm wire across {welds} mm: parts did not touch, and this '
                  'metal was not read on the photo. Move the parts until they meet']
    if loose > 0:
        lines += [f'- **{loose} separate patch(es) in the cut-out.** If they are shadow, not metal, cut the photo again before '
                  'trusting the table below']
    lines += ['', '## Parts', '', '| part | shape | plane | box on the photo (px) | read |', '|---|---|---|---|---|']
    lines += [f"| {p['name']} | {p['shape']} | {p['plane'][0]} | {p['box_px']} | {p.get('read', '')} |" for p in parts]
    if flat:
        lines += ['', '## Outline: flat draft, no depth', '', 'The outline was extruded as it lies: read the elements and their depth.']
    else:
        lines += ['', f"## Outline against the photo: overlap {regions['overlap']}, worst {regions['worst_mm']} mm at the {regions['worst']}",
                  '', '| region | wider mm | narrower mm |', '|---|---|---|']
        lines += [f"| {n} | {r['wider_mm']} | {r['narrower_mm']} |" for n, r in regions['regions'].items()]
    if ringed and spec.get('scale'):
        lines.append(length_check(cam, float(top), spec['scale']))
    lines += unfinished(parts, scale_from, setting, dict(
        width=float(cam.band['shape'][0]), thick=float(cam.band['shape'][3]), given='thickness_mm' in marks['ring'],
        angle=float(np.degrees(np.arccos(min(1.0, abs(cam.towards_viewer[1])))))) if ringed else None)
    lines += ['', '## Nearest finished pieces', ''] + [f'- {s}' for s in nearest(order, spec)]
    lines += depth_lines
    library = Path(__file__).resolve().parents[2] / 'agent' / 'LIBRARY.md'
    lines += ['', '## Library parts (agent/LIBRARY.md)', '']
    lines += [f'- {h[3:]}' for h in library.read_text(encoding='utf-8').splitlines() if h.startswith('## ')]
    (folder / 'start.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return dict(mm_per_px=1 / cam.px_per_mm, question=question, parts=parts, regions=regions, build=build, seconds=seconds, flat=flat)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('python -m bench.start <job folder with order.json and photo.png>')
    done = start(sys.argv[1])
    if done['question']:
        print('ASK FIRST:', done['question'])
    score = 'flat draft, no depth' if done['flat'] else (f"overlap {done['regions']['overlap']}, worst "
            f"{done['regions']['worst_mm']} mm at the {done['regions']['worst']}")
    print(f"{done['build']} and start.md written in {done['seconds']} s; {score}")
