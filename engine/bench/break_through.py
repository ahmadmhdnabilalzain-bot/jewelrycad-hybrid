"""A hole that breaks through the outside of the metal: the build sees through where the photo shows closed metal.

    found = check(piece, photo)            # photo: cut out (its alpha), or on a plain ground, which is then cut out here
                                           # (any other fails the piece: engine/preprocess.py cuts it out)
    found['problems']                      # ['hole of 0.62 mm at (312, 375) px, 0.4 mm from stone 3 (round 1.20 mm): ..', ..]
    checklist.sign_off(.., holes=found)    # problems fail the sign-off, notes say what was not settled

The openings of the photo (from 0.2 % of the piece's pixels and 200 px) must be in the build at 0.75 to
1.33 of their area, from the same camera (bench.openings): a missing or half-shut window is a problem. This also
finds every see-through hole of the metal down to `smallest_mm`, stones and bought parts in place, and asks the photo:

- the cut-out is clear there: the hole belongs to the piece, whatever its size (that is bench.openings' question);
- it is closed, and no colour there could be the ground seen through a hole: a problem;
- it is closed, but something there has the ground's colour, is grey or dark: a hole or a reflection. Cut-outs do close
  real openings (preprocess.FILL_HOLE fills all under 0.2 % of the piece's box, 1 mm on a ring; a dark one is taken for
  metal), so the place is named in a note: look at it. A drill in quiet yellow or rose metal fails, one in white metal or
  among reflections is nearly always such a note.

A camera that cannot be true (no finite scale, another picture size, the piece not where the photo has it) is a problem.

NOT measured, because one photo cannot show it: a side the photo does not show; a hole behind a stone or behind other
metal; a drill that opens the outside into a hollow or a seat with metal behind it (dark, but not see-through); a notch in
the outline; a hole so slanted to the sight line that nothing shines through. A hole that
the build covers with a bought part or an inlay counts as covered: the judge sees those parts in the picture.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage
import castability
import preprocess

from . import chain_mend, corrections as declared, cutout, look, openings, patches
from .camera import photo_mask
from .piece import Piece, as_photographed

FILLS_MM = 0.2      # a narrower gap closes in the casting (settings_pave_channel.csv AL001), so it is no hole
PHOTO_PX = 4        # a hole must be this wide in the photo before its colour can be read apart from its blurred rim
FINE_PX = 10        # the smallest hole is drawn at least this wide, or the outline of the drawing eats it
NEAR_MM = 0.2       # how far the fitted camera may put a hole beside the photo's; two holes cannot stand closer (AL001)
WINDOW_SHARE = 0.002   # of the piece's pixels: a photo's opening from this size must be in the build (measured: rg230's
WINDOW_PX = 200        # two shut windows are 0.23 and 0.53 %; rg154, passed, gives 1.00 to 1.02 on five) and this many px
MAKER_MM = 0.1      # over the floor by no more than a wax printer's accuracy (printer.3ds_mjpwax.accuracy, 0.1016)
OPEN_SHARE = 0.25   # of the hole's area: this much ground in the photo may be an opening, less is a speck
SPOT = 0.15         # colour distance (RGB 0..1) under which two colours are the same tone
# of build and photo together, times the share of the metal inside the picture. Fitted cameras of 13 finished pieces give
# 0.53 (thin chains) to 0.98: under this the camera looks elsewhere or from another distance, and would find no hole
MIN_OVERLAP = 0.3
PARTS = 20          # the smallest hole judged is at most this part of the piece, or nothing was looked at
OPAQUE = ('banded_agate',)      # stones no ground shows through, whatever colour their bands have
# Painted black against a black reflection, by the median brightness of the first ring of pixels round the patch. Of the 33
# photos of the known set: 36 painted openings 0.75 to 0.95, 8 reflections (ring008, scrollband, rg112) 0.00 to 0.14
PAINTED_RIM = 0.45
ASK_MM = 1.0        # a black patch this long that is metal in the build is asked about: paint that ends on gold in deep shade
#                     has the same dark rim as a mirror, and only who knows the piece can tell
DARK = 0.15         # brightness under which a colour has no hue left


@dataclass(frozen=True)
class Photo:
    rgb: np.ndarray          # 0..1
    clear: np.ndarray        # bool: the ground, round the piece and in its openings
    ground: np.ndarray       # its colour round the piece
    mirrored: tuple = ()     # (x, y, longest side in px) of the large pure black patches taken for reflections, so for metal


def read(photo) -> Photo:
    """Raises cutout.NotPlain when the piece cannot be told from its ground."""
    im = preprocess.open_photo(photo)
    if 'A' not in im.getbands():
        im = cutout.cut(im).image
    rgb, piece = np.asarray(im.convert('RGB')), photo_mask(im)
    if piece.all() or not piece.any():
        raise ValueError(f'break_through: {_name(photo)}: the cut-out holds no {"ground" if piece.any() else "piece"}')
    black, mirrored = _painted(rgb, piece)       # some shop cut-outs paint the ground behind openings pure black
    return Photo(rgb / 255, ~piece | black, np.median(rgb[~piece], 0) / 255, mirrored)


def _painted(rgb: np.ndarray, piece: np.ndarray) -> tuple[np.ndarray, tuple]:
    """(the pure black that is painted ground, the middles of the large black patches that are not). Paint ends sharply on
    bright metal; the black of a mirror polish fades into it through dark tones."""
    black = (rgb == 0).all(-1) & piece
    patch, n = ndimage.label(black)
    out, mirrored = np.zeros_like(black), []
    for i, at in enumerate(ndimage.find_objects(patch), 1):
        at = tuple(slice(max(0, a.start - 1), a.stop + 1) for a in at)
        here = patch[at] == i
        rim = ndimage.binary_dilation(here) & ~black[at] & piece[at]
        if not rim.any() or np.median(rgb[at][rim].max(-1)) / 255 >= PAINTED_RIM:
            out[at] |= here
        elif here.sum() >= max(WINDOW_SHARE * piece.sum(), WINDOW_PX):
            own = np.argwhere(here)
            y, x = own[np.argmin(((own - own.mean(0)) ** 2).sum(1))]        # its own pixel nearest its middle
            mirrored.append((int(x + at[1].start), int(y + at[0].start), int(np.ptp(own, 0).max()) + 1))
    return out, tuple(mirrored)


def smallest_mm(px_per_mm: float) -> float:
    """The narrowest hole that is judged on a photo of this scale."""
    return max(FILLS_MM, PHOTO_PX / px_per_mm)


def check(piece: Piece, photo, widened: bool = False, corrections: tuple = ()) -> dict:
    """{'problems': [..], 'notes': [..]}: see the top of the file. What is wrong with the camera is a problem, because the
    build brings it; only what is wrong with the photo leaves the piece unchecked. widened: the reading declares openings
    under the casting floor widened; 'remarks' then holds the line that tells the customer. corrections: the reading's
    (bench.corrections): an opening or hole wholly at a declared place is not asked about, nor one between the links of an
    agreed chain whose delivered links are right."""
    im = preprocess.open_photo(photo)
    if wrong := _camera_problems(piece, im.size, _name(photo)):
        return {'problems': wrong, 'notes': []}
    laid, wide = as_photographed(piece.shown()), im.width
    scale = _px_per_mm(piece, laid, wide)
    if wrong := _aim_problems(piece, laid, scale, _name(photo)):
        return {'problems': wrong, 'notes': []}
    try:
        seen = read(photo)
    except cutout.NotPlain as e:
        return _not_checked(f'{_name(photo)}: {e}')
    fine = int(np.ceil(max(1, FINE_PX / (smallest_mm(scale) * scale))))
    metal, cover = _drawn(laid, wide * fine)
    alike = _overlap((metal | cover)[::fine, ::fine], ~seen.clear) * _in_frame(laid)
    if not alike >= MIN_OVERLAP:                        # so written that nan is no pass
        return {'problems': [_elsewhere(piece, _name(photo), alike)], 'notes': []}
    wider, unsettled, on_stone = [], [], []
    solid = _opaque(laid, wide)
    chains, wrong_links = [], []
    for c in corrections:
        if c.chain and c.agreed_mm:
            found = declared.links_wrong((c,), piece.metal)
            wrong_links += found
            if not found:
                at = laid.camera.project(chain_mend.centres(laid.metal))[0] * (wide / laid.camera.width)
                chains.append((c, at))
    def told(ys, xs, change) -> bool:
        return (declared.listed(corrections, seen.clear.shape, im.size, ys, xs, change)
                or declared.chain_see_through(chains, seen.clear.shape, im.size, ys, xs, scale))
    def asked(where, change) -> bool:
        if change == 'closes' and not (where & ~solid[:len(where)]).any():      # all of it on the stone, not a pixel beside
            on_stone.append('({:.0f}, {:.0f}) px'.format(*np.argwhere(where).mean(0)[::-1]))
            return True
        return told(*np.nonzero(where), change)
    drawn = (metal[::fine, ::fine] | cover[::fine, ::fine]) if fine > 1 else metal | cover
    wrong_links += declared.chain_apart(chains, ~seen.clear, drawn, im.size, scale)
    problems = wrong_links + _windows(seen, metal, cover, fine, scale, widened, wider, asked)
    high = min(len(seen.clear), len(drawn))
    want, have = ~seen.clear[:high], drawn[:high].copy()
    declared_ = declared.excused(corrections, want.shape, im.size)     # a mend is meant to differ there
    for c, _ in chains:                                               # and longer links: chain_apart judges their box
        box = declared.excused((replace(c, excuses=True),), want.shape, im.size)
        declared_ = box if declared_ is None else declared_ | box
    if declared_ is not None:
        have[declared_] = want[declared_]
    for window in openings.openings(want, max(WINDOW_SHARE * want.sum(), WINDOW_PX)):     # _windows compares each
        have[window['where']] = False
    differing = patches.lines(want, have, scale)
    for hole in _holes(metal, cover, fine, scale):
        if told(hole.ys, hole.xs, 'opens'):
            continue
        said = _photo_says(seen, hole, scale)
        if said == 'closed':
            problems.append(f'{_where(hole, laid, wide, scale)}: the build sees through, the photo shows closed metal')
        elif said == 'a spot':
            unsettled.append(_where(hole, laid, wide, scale))
    notes = [f'holes through the outside: checked from {smallest_mm(scale):.2f} mm where the photo looks through them, nowhere else']
    if said_of := sum(len(c.openings) for c in corrections if c.excuses):
        notes.append(f'holes: {said_of} opening(s) declared as changed for the customer were not compared')
    if on_stone:
        notes.append("look at the photo: the ground's colour lies wholly on an opaque stone, taken for its band and not for "
                     'an opening, at: ' + '; '.join(on_stone))
    notes += differing
    if seen.mirrored:
        notes.append('look at the photo: pure black that fades into the metal round it is taken for a reflection, not an '
                     'opening: ' + ', '.join(f'({x}, {y}) px' for x, y, _ in seen.mirrored))
    ask = [f'({x}, {y}) px, {side / scale:.1f} mm long' for x, y, side in seen.mirrored
           if side > ASK_MM * scale and y < len(drawn) and drawn[y, x]]
    if ask:
        notes.append('ask the customer: closed metal or an opening? The photo is pure black there and the build has metal: '
                     + '; '.join(ask))
    if unsettled:
        notes.append('look at the photo: hole or reflection? The build sees through at: ' + '; '.join(unsettled))
    told = [f'Openings the photo shows narrower than {castability.MIN_OPENING_MM} mm, which casting cannot keep open, are '
            f'widened to {castability.MIN_OPENING_MM} mm ({len(wider)} of them).'] if wider else []
    return {'problems': problems, 'notes': notes, 'remarks': told}


def _windows(photo: Photo, metal: np.ndarray, cover: np.ndarray, fine: int, scale: float, widened: bool,
             wider: list, told=lambda where, change: False) -> list[str]:
    """The photo's large openings that the build lacks or shows at another size (bench.openings' shares). What the build
    sees through and the photo does not is this module's own question, hole by hole."""
    built = (metal[::fine, ::fine] | cover[::fine, ::fine]) if fine > 1 else metal | cover
    seen = ~photo.clear
    high = min(len(seen), len(built))                  # the drawing's height is rounded
    least = max(WINDOW_SHARE * seen[:high].sum(), WINDOW_PX)

    through = openings.enclosed(built[:high])[0]

    def floor(where, ratio) -> str | None:
        """A photo's opening that casting cannot keep open at its own size: said, so nobody hunts for a modelling fault;
        None when the reading declares it widened and the build's is at the floor, no wider and no longer."""
        wide = 2 * ndimage.distance_transform_edt(np.pad(where, 1)).max() / scale
        if wide >= castability.MIN_OPENING_MM or openings.ALIKE[0] <= ratio <= openings.ALIKE[1]:
            return ''
        ids = np.unique(through[where])
        if widened and (there := np.isin(through, ids[ids > 0])).any():
            made = 2 * ndimage.distance_transform_edt(np.pad(there, 1)).max() / scale
            most = castability.MIN_OPENING_MM + MAKER_MM
            if (castability.MIN_OPENING_MM - .5 / scale <= made <= most + 1 / scale          # a pixel of the drawing
                    and there.sum() <= where.sum() * most / wide * openings.ALIKE[1]):
                wider.append(made)
                return None
        return (f". The photo's opening is {wide:.2f} mm wide, under the {castability.MIN_OPENING_MM} mm a casting keeps "
                'open (cast.hole.min_stuller): no build can show it at that size')
    found = openings.compare_masks(seen[:high], built[:high], least, floor, told)['problems']
    return [said for said in found if not said.endswith('the photo does not')]


def _camera_problems(piece: Piece, size: tuple[int, int], name: str) -> list[str]:
    cam, (wide, high) = piece.camera, size
    if wrong := cam.faults():
        return wrong
    if abs(cam.height * wide / cam.width - high) > 1:
        return [f'{name} is {wide} x {high} px, the camera of {piece.order.design} was fitted on {cam.width} x {cam.height}']
    return []


def _aim_problems(piece: Piece, laid: Piece, scale: float, name: str) -> list[str]:
    """A camera of possible numbers that still cannot have seen this piece. Told from the build and the picture's size alone."""
    cam = laid.camera
    nearest = cam.project(_corners(laid.metal))[1].max()
    if not nearest < cam.dist:
        return [f'the camera of {piece.order.design} stands {cam.dist:.1f} mm off, inside the piece ({nearest:.1f} mm)']
    if not (frame := _in_frame(laid)) >= MIN_OVERLAP:
        return [_elsewhere(piece, name, frame)]
    size = float(np.ptp(_corners(piece.metal), 0).max())
    if not PHOTO_PX / scale <= size / PARTS:
        said = (f'the camera of {piece.order.design} gives {name} {scale:.2f} px per mm: only holes over {PHOTO_PX / scale:.2f} '
                f'mm could be judged on a piece of {size:.1f} mm')
        return [said]
    return []


def _elsewhere(piece: Piece, name: str, alike: float) -> str:
    return (f'the camera of {piece.order.design} does not show the piece where {name} does: overlap {alike:.2f}, '
            f'at least {MIN_OVERLAP} needed')


def _corners(mesh: trimesh.Trimesh) -> np.ndarray:
    """The corners of the faces: a vertex that no face uses is not metal, and could stand anywhere."""
    return np.asarray(mesh.triangles).reshape(-1, 3)


def _px_per_mm(piece: Piece, laid: Piece, wide: int) -> float:
    """Photo pixels per mm of the DELIVERED metal: at the depth of its skin, and undoing a pose that scales it in the
    picture."""
    cam = laid.camera
    depth = np.average(cam.project(laid.metal.triangles_center)[1], weights=laid.metal.area_faces)
    smallest_pose = min((np.cbrt(np.linalg.det(np.asarray(p, float)[:3, :3])) for p in piece.poses), default=1.0)
    return float(cam.focal / (cam.dist - depth) * wide / cam.width * smallest_pose)


def _overlap(a: np.ndarray, b: np.ndarray) -> float:
    high = min(len(a), len(b))                         # the drawing's height is rounded
    a, b = a[:high], b[:high]
    return float((a & b).sum() / max((a | b).sum(), 1))


def _not_checked(why: str) -> dict:
    """A photo that was given and cannot be read fails the piece: an unchecked opening is not a passed one."""
    return {'problems': [f'holes through the outside were not checked: {why}'], 'notes': [], 'unchecked': why}


def _name(photo) -> str:
    return Path(getattr(photo, 'filename', None) or 'the photo').name if isinstance(photo, Image.Image) else Path(photo).name


def _drawn(piece: Piece, width: int) -> tuple[np.ndarray, np.ndarray]:
    """(the metal, what covers its holes) as the camera sees them: a stone lies over its own drill, a chain runs through
    the bail."""
    metal = look.silhouette(piece.camera, piece.metal, width=width)
    covers = [*look.gems(piece.stones), *(m for _, m in (*piece.findings, *piece.fills))]
    if not covers:
        return metal, np.zeros_like(metal)
    return metal, look.silhouette(piece.camera, trimesh.util.concatenate(covers), width=width)


def _opaque(piece: Piece, width: int) -> np.ndarray:
    """Where the camera sees a stone that no ground shows through."""
    gems = look.gems([s for s in piece.stones if s.material in OPAQUE])
    if not gems:
        return np.zeros((round(width * piece.camera.height / piece.camera.width) + 1, width), bool)
    drawn = look.silhouette(piece.camera, trimesh.util.concatenate(gems), width=width)
    return np.pad(drawn, ((0, 1), (0, 0)))              # the drawing's height is rounded


def _in_frame(laid: Piece) -> float:
    """Share of the metal's box that falls inside the picture: a camera too close fills the frame and overlaps by that."""
    cam = laid.camera
    at = cam.project(_corners(laid.metal))[0]
    whole = np.prod(np.ptp(at, 0))
    if not (np.isfinite(whole) and whole > 0):
        return 0.0
    return float(np.prod(np.ptp(np.clip(at, 0, (cam.width, cam.height)), 0)) / whole)


@dataclass(frozen=True)
class Hole:
    ys: np.ndarray           # its pixels in the photo
    xs: np.ndarray
    area_px: float           # in photo pixels
    width_mm: float          # of the largest circle that fits in

    @property
    def centre(self) -> np.ndarray:
        return np.array([self.xs.mean(), self.ys.mean()])


def _holes(metal: np.ndarray, cover: np.ndarray, fine: int, scale: float) -> list[Hole]:
    """The see-through holes of the drawing (`fine` times the photo's pixels) that are wide enough to judge, widest first."""
    parts, _ = ndimage.label((openings.enclosed(metal)[0] > 0) & ~cover)
    found = []
    for i, box in enumerate(ndimage.find_objects(parts), 1):
        inside = parts[box] == i
        width = 2 * ndimage.distance_transform_edt(np.pad(inside, 1)).max() / (fine * scale)
        if width >= smallest_mm(scale):
            ys, xs = np.nonzero(inside)
            found.append(Hole((ys + box[0].start) // fine, (xs + box[1].start) // fine, len(ys) / fine ** 2, float(width)))
    return sorted(found, key=lambda h: -h.width_mm)


def _photo_says(photo: Photo, hole: Hole, scale: float) -> str:
    """'open', 'closed' or 'a spot' (closed in the cut-out, but something there may be the ground)."""
    across = hole.width_mm * scale
    margin = int(np.ceil(max(NEAR_MM * scale, across))) + 1
    y0, x0 = max(hole.ys.min() - margin, 0), max(hole.xs.min() - margin, 0)
    window = np.s_[y0:hole.ys.max() + margin + 1, x0:hole.xs.max() + margin + 1]
    clear, rgb = photo.clear[window], photo.rgb[window]
    inside = np.zeros(clear.shape, bool)
    inside[np.minimum(hole.ys - y0, clear.shape[0] - 1), np.minimum(hole.xs - x0, clear.shape[1] - 1)] = True
    away = ndimage.distance_transform_edt(~inside)
    if (clear & (away <= NEAR_MM * scale)).sum() >= OPEN_SHARE * hole.area_px:
        return 'open'
    near, metal = away <= NEAR_MM * scale, ~clear
    round_it = metal & (away > 0) & (away <= max(NEAR_MM * scale, across))
    tone = np.median(rgb[round_it if round_it.any() else metal], 0)
    spot = _may_be_ground(rgb, photo.ground, tone) & near & metal
    return 'a spot' if spot.sum() >= OPEN_SHARE * hole.area_px else 'closed'


def _may_be_ground(rgb: np.ndarray, ground: np.ndarray, tone: np.ndarray) -> np.ndarray:
    """Pixels as a ground seen through a hole may look: its colour, too dark to say, or a grey that is not the metal's."""
    light = rgb.mean(-1)
    hue = np.linalg.norm(rgb / (light[..., None] + 1e-4) - 1, axis=-1)                # 0 = grey
    grey = hue < np.where(light < .7, cutout.TINT_SHADOW, cutout.TINT_LIT)            # in shadow it takes on the gold's
    return (_apart(rgb, ground) < SPOT) | (light < DARK) | (grey & (_apart(rgb, tone) >= SPOT))


def _apart(rgb: np.ndarray, colour: np.ndarray) -> np.ndarray:
    return np.linalg.norm(rgb - colour, axis=-1)


def _where(hole: Hole, piece: Piece, wide: int, scale: float) -> str:
    x, y = hole.centre
    said = f'hole of {hole.width_mm:.2f} mm at ({x:.0f}, {y:.0f}) px'
    if not len(piece.stones):
        return said
    at = piece.camera.project([s.position for s in piece.stones])[0] * wide / piece.camera.width
    gap = np.linalg.norm(at - hole.centre, axis=1) / scale
    i = int(np.argmin(gap))
    return f'{said}, {gap[i]:.1f} mm from stone {i + 1} ({piece.stones[i].name})'
