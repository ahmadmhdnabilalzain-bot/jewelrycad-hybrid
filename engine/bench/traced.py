"""Writing copied from a photo, checked against that photo: every stroke found, none extra, dots and joins counted.

    seen = read(photo, area)                       # the strokes as the photo shows them: a mask on the photo's pixels
    seen, told = mended(seen, mends)               # places the photo hides (wax, a chip, a shadow): each with its reason
    built = cut(metal, z, to_px, seen.shape)       # the strokes of the finished metal, on the same pixels
    faults = compare(seen, built, px_per_mm) # [] when they are the same writing; else what, and where in px and mm
    picture(photo, seen, built, faults).save(..)   # both outlines on the photo, each fault ringed

For writing whose text nobody typed (a seal, a tughra, an old inscription); a typed word is `bench.words`. It reads no
letters and knows no script: it says that the metal holds the marks of the photo, never that they are right or sacred words
are whole. A person who reads the script still approves the piece.
Never give `compare` the mask the metal was drawn from without looking at `picture`: what `read` missed is missing in both.
Four things are counted, on strokes and on the ground between them alike: a mark with no partner is lost or extra, two that
became one are joined, one that became two is parted. A gap that closes between strokes already joined elsewhere, or an eye
that fills, changes no stroke's count: it shows as ground parted or lost.
"""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from skimage import measure, morphology
from skimage.filters import rank

import preprocess
import seats

LUMA = (.299, .587, .114)
SURE, FAINT = .62, .78      # share of the light of the bare metal round it: darker is a cut; as faint as this only beside one
SPECK_MM2 = .012            # smaller marks are dust, a scratch or a glint: a dot of 0.12 mm across is larger than this
OFF_MM = .12                # a built edge may stand this far from the photo's (the width a casting needs is added there)
FINER = 4                   # a mask is drawn this much finer than the photo, then read at the pixels' middles
SAME = .3                   # this share of the smaller mark lies on the other: they are the same mark


@dataclass(frozen=True)
class Fault:
    what: str                       # 'lost' | 'extra' | 'joined' | 'parted' | 'short' | 'over'
    of: str                         # 'stroke' | 'ground'
    px: tuple[float, float]         # x, y on the photo
    mm2: float

    def __str__(self):
        say = {('lost', 'stroke'): 'a stroke or dot of the photo is not in the metal',
               ('extra', 'stroke'): 'the metal has a stroke or dot the photo does not show',
               ('joined', 'stroke'): 'two strokes of the photo run together in the metal',
               ('parted', 'stroke'): 'one stroke of the photo is broken in the metal',
               ('lost', 'ground'): 'an eye or gap of the photo is filled in the metal',
               ('extra', 'ground'): 'the metal has an eye or gap the photo does not show',
               ('joined', 'ground'): 'a line of the photo is open in the metal, the ground runs through it',
               ('parted', 'ground'): 'a gap of the photo is closed in the metal',
               ('short', 'stroke'): 'part of a stroke of the photo is missing in the metal',
               ('over', 'stroke'): 'a stroke of the metal runs past the one in the photo'}[self.what, self.of]
        return f'{say}, at x {self.px[0]:.0f}, y {self.px[1]:.0f} px ({self.mm2:.3f} mm2)'


@dataclass(frozen=True)
class Mend:
    """A place where the photo does not show the cut as it is. add: a stroke hidden there; else a mark that is no cut."""
    outline: tuple                  # px on the photo, a closed polygon
    add: bool
    why: str                        # what the eye sees there: 'yellow wax fills the ring'
    sure: bool = True               # False: a person must look at this place on the piece or a better photo


def read(photo, area: np.ndarray, px_per_mm: float, sure: float = SURE, faint: float = FAINT) -> np.ndarray:
    """Dark cuts in lighter metal as a mask. area: mask of the written face alone, without its bevel, edge and shadow."""
    im = photo if isinstance(photo, np.ndarray) else np.asarray(preprocess.open_photo(photo).convert('RGB'))
    light = nd.gaussian_filter((im[..., :3] @ np.array(LUMA)).astype(float), max(.02 * px_per_mm, .5))
    area = np.asarray(area, bool)
    if area.shape != light.shape or not area.any():
        raise ValueError('area must be a mask of the photo with the written face in it')
    step = max(int(round(.07 * px_per_mm)), 1)                # the bare metal's own light, judged inside the face only
    window = morphology.disk(max(int(round(1.2 * px_per_mm / step)), 2))
    bare = rank.percentile(light[::step, ::step].clip(0, 255).astype(np.uint8), window, mask=area[::step, ::step], p0=.7)
    bare = nd.map_coordinates(bare.astype(float), np.indices(light.shape) / step, order=1, mode='nearest')
    share = light / np.maximum(bare, 1)
    out = morphology.reconstruction((share < sure) & area, (share < faint) & area) > 0
    return clean(out, px_per_mm)


def clean(mask: np.ndarray, px_per_mm: float) -> np.ndarray:
    """Without specks: glints inside a cut and dust on the ground."""
    least = SPECK_MM2 * px_per_mm ** 2
    for value in (False, True):
        lab, n = nd.label(mask == value, np.ones((3, 3)) if value else None)
        small = np.bincount(lab.ravel(), minlength=n + 1) < least
        small[0] = False
        mask = mask ^ small[lab]
    return mask


def mended(mask: np.ndarray, mends) -> tuple[np.ndarray, list[str]]:
    """The mask with each mend laid in, and the lines the spec sheet and the reader are told."""
    out, told = np.array(mask, bool), []
    for m in mends:
        if not m.why.strip():
            raise ValueError('a mend says why the photo is not believed there')
        out[filled([m.outline], out.shape)] = m.add
        x, y = np.mean(m.outline, 0)
        told.append(f'{"stroke added" if m.add else "mark left out"} at x {x:.0f}, y {y:.0f} px: {m.why}'
                    + ('' if m.sure else ' (NOT SURE: a person must look)'))
    return out, told


def cut(metal, z: float, to_px, shape, below: float = .05, raised: bool = False) -> np.ndarray:
    """The strokes of a finished flat face at height z, on the photo's pixels: what is open `below` mm under the face, or
    with `raised` what stands that far above it. to_px: (n, 2) mm on the face -> (n, 2) px, the camera of the pictures:
    `lambda p: cam.project(np.c_[p, np.full(len(p), z)])[0]`."""
    man = metal if isinstance(metal, m3d.Manifold) else seats.trimesh_to_manifold(metal)
    level = man.slice(z + below if raised else z - below)
    loops = level.to_polygons()
    if not loops:
        raise ValueError(f'no metal at {z + below if raised else z - below:g} mm: is z the written face?')
    odd = filled([to_px(np.asarray(p, float)) for p in loops], shape)
    if raised:
        return odd
    whole = nd.binary_fill_holes(odd)
    return whole & ~odd


def filled(loops, shape) -> np.ndarray:
    """Mask of the pixels whose middle lies in the loops ((n, 2) px, x and y); a loop inside another is a hole in it."""
    big = Image.new('L', (shape[1] * FINER, shape[0] * FINER))
    draw = ImageDraw.Draw(big)
    loops = sorted((np.asarray(p, float) for p in loops), key=lambda p: -_area(p))
    outlines = [shapely.Polygon(p) for p in loops]
    tree = shapely.STRtree([shapely.Point(p[0]) for p in loops])
    depth = np.zeros(len(loops), int)
    for i, outline in enumerate(outlines):                    # how many larger loops hold it: odd, it is a hole
        depth[[j for j in tree.query(outline, 'contains') if j > i]] += 1
    for p, d in zip(loops, depth):
        draw.polygon([tuple(q) for q in p * FINER + FINER // 2], fill=0 if d % 2 else 1)
    return np.asarray(big)[FINER // 2::FINER, FINER // 2::FINER] > 0


def _area(p: np.ndarray) -> float:
    return abs(np.dot(p[:, 0], np.roll(p[:, 1], 1)) - np.dot(p[:, 1], np.roll(p[:, 0], 1))) / 2


def _labels(mask: np.ndarray, ground: bool) -> tuple[np.ndarray, np.ndarray]:
    """Strokes touch at corners too, the ground does not: else a thin slanting line would hold on neither side."""
    lab, n = nd.label(mask, None if ground else np.ones((3, 3)))
    return lab, np.bincount(lab.ravel(), minlength=n + 1).astype(float)


def _between(room: np.ndarray, a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """Where two marks join or part: the middle of the piece of `room` that touches both, else the pixel nearest to both."""
    eight = np.ones((3, 3))
    lab, _ = nd.label(room, eight)
    touch = [np.unique(lab[nd.binary_dilation(m, eight)]) for m in (a, b)]
    bridge = [i for i in np.intersect1d(*touch) if i]
    if bridge:
        size = np.bincount(lab.ravel())
        r, c = nd.center_of_mass(lab == max(bridge, key=lambda i: size[i]))
    else:
        far = nd.distance_transform_edt(~a) + nd.distance_transform_edt(~b)
        r, c = np.unravel_index(np.argmin(np.where(room, far, np.inf) if room.any() else far), far.shape)
    return float(c), float(r)


def _counted(seen: np.ndarray, built: np.ndarray, of: str, px2: float) -> list[Fault]:
    ground = of == 'ground'
    (sl, sa), (bl, ba) = _labels(seen, ground), _labels(built, ground)
    n, m = len(sa), len(ba)
    both = np.bincount((sl.astype(np.int64) * m + bl).ravel(), minlength=n * m).reshape(n, m)[1:, 1:].astype(float)
    sa, ba, out = sa[1:], ba[1:], []
    for what, lab, own, on in (('lost', sl, sa, both.sum(1)), ('extra', bl, ba, both.sum(0))):
        off = np.flatnonzero(on < SAME * own)
        for i, (r, c) in zip(off, nd.center_of_mass(lab > 0, lab, off + 1) if len(off) else ()):
            out.append(Fault(what, of, (c, r), own[i] / px2))
    in_built, in_seen = both >= SAME * sa[:, None], both >= SAME * ba[None, :]
    for what, links, own, lab, whole in (('joined', in_built.T, sa, sl, bl), ('parted', in_seen, ba, bl, sl)):
        for i, row in enumerate(links):
            parts = np.flatnonzero(row)
            parts = parts[np.argsort(-own[parts])]
            for p in parts[1:]:                               # each smaller one against the rest of its row
                a, b = lab == p + 1, np.isin(lab, parts[parts != p] + 1)
                out.append(Fault(what, of, _between((whole == i + 1) & (lab == 0), a, b), own[p] / px2))
    return out


def compare(seen: np.ndarray, built: np.ndarray, px_per_mm: float, off_mm: float = OFF_MM) -> list[Fault]:
    """What differs, nothing left out. seen: from `read`, mended; built: from `cut`. A place is told once per kind."""
    seen, built = np.asarray(seen, bool), np.asarray(built, bool)
    if seen.shape != built.shape:
        raise ValueError(f'the photo\'s mask is {seen.shape}, the metal\'s {built.shape}: draw both on the same pixels')
    if not seen.any():
        raise ValueError('no stroke was read on the photo: nothing to check the metal against')
    px2 = px_per_mm ** 2
    built = clean(built, px_per_mm)
    out = _counted(seen, built, 'stroke', px2) + _counted(~seen, ~built, 'ground', px2)
    told = tuple(out)                                         # the same place is not told again as a length
    for what, a, b in (('short', seen, built), ('over', built, seen)):
        far = a & (nd.distance_transform_edt(~b) > off_mm * px_per_mm if b.any() else True)
        lab, n = nd.label(far, np.ones((3, 3)))
        size = np.bincount(lab.ravel(), minlength=n + 1) / px2
        big = [i for i in range(1, n + 1) if size[i] >= SPECK_MM2]
        for i, (r, c) in zip(big, nd.center_of_mass(far, lab, big) if big else ()):
            if not any(np.hypot(f.px[0] - c, f.px[1] - r) < off_mm * px_per_mm * 3 for f in told):
                out.append(Fault(what, 'stroke', (c, r), size[i]))
    return out


def tally(mask: np.ndarray, px_per_mm: float, dot_mm: float = 1.0) -> dict:
    """What to count by eye on the photo: separate marks, those no larger than a dot, and closed eyes and fields."""
    lab, area = _labels(mask, False)
    dots = [r for r in measure.regionprops(lab) if max(r.bbox[2] - r.bbox[0], r.bbox[3] - r.bbox[1]) <= dot_mm * px_per_mm]
    return {'marks': len(area) - 1, 'dots': len(dots), 'eyes_and_fields': len(_labels(~mask, True)[1]) - 2}


def picture(photo, seen: np.ndarray, built: np.ndarray, faults=(), mends=()) -> Image.Image:
    """The photo with the strokes read on it (blue), the metal's (yellow), each fault (red) and mend (green) ringed."""
    im = photo if isinstance(photo, np.ndarray) else np.asarray(preprocess.open_photo(photo).convert('RGB'))
    im = im[..., :3].copy()
    for mask, colour in ((seen, (40, 150, 255)), (built, (255, 210, 0))):
        im[mask ^ nd.binary_erosion(mask)] = colour
    out = Image.fromarray(im.astype(np.uint8))
    d, r = ImageDraw.Draw(out), max(im.shape[:2]) // 60
    rings = [(f.px, (255, 0, 0)) for f in faults] + [(np.mean(m.outline, 0), (0, 200, 60)) for m in mends]
    for (x, y), colour in rings:
        d.ellipse((x - r, y - r, x + r, y + r), outline=colour, width=max(r // 6, 2))
    return out
