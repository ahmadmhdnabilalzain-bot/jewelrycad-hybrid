"""Fine detail read off the photo: a part of the piece pulled flat and enlarged, its lines and motifs traced in mm.

    crop = detail.crop(photo, s=(-4, 4), v=(-3, 3), cam=cam, chart=Flat(9.8), metal='flat')   # or face=rectify..
    crop.ruled(1.0).save('face.png')                                               # LOOK at it first
    reading = detail.read_lines(crop)                    # engraved lines, letters, hatching; dark=False: bright ridges
    motifs = detail.read_shapes(crop)                    # solid letters and small motifs as outlines
    row = detail.read_beads(crop, [(-3, 2), (3, 2)])     # milgrain or a bead row along a line you give
    reading.overlay(crop).save('read.png'); print(reading.report())                # LOOK: drop what is not a line
    reading = reading.keep('l2', 'l3')                   # or drop('l7'): a shadow is not a cut
    reading.save('face.json')                            # build.py: reading = detail.load('face.json')

    relief.laid(metal, chart, relief.Motif(strokes=tuple(reading.strokes(0.25))))  # or levels(), or chase.on_clay
    Piece(..., remarks=reading.remarks())                # what goes to the spec sheet as hand engraving

metal: what the photo shows there: 'flat' (lines cut in a plain face), 'relief', 'pierced' or 'unclear' (the default).
Only on 'flat' are the traces ready to cut. Elsewhere most are form edges and shadow, so they come back as 'check':
strokes(), levels() and photo_paths() refuse them until you name the real ones: reading.checked('l2', 'l5').

s, v are mm on the chart, as everywhere in the bench. Nothing is invented: a mark thinner than the photo resolves is
counted and not drawn, and a line under the casting floor goes to the spec sheet, not into the metal. A reading is a
proposal: the tracer sees dark, not engraving, so shadows beside relief and the edges of openings come out as lines too.
Build only what you have seen on the overlay.
"""
from __future__ import annotations

import itertools
import json
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
from shapely.geometry import MultiLineString

from . import relief, trace
from .chase import LUMA, paths_of

SIDE = 2400                  # px, the longest side of an enlarged crop
CROP_PER_PHOTO = 3.0         # enlargement over the photo's own pixels
CROP_LEAST = 60.0            # px/mm: a 0.3 mm stroke is 18 px wide at least
RESOLVE_PX = 2.5             # photo px: a mark thinner than this has no width that can be read
GROUND_MM = 0.8          # the metal's own brightness is taken from this far round a filled mark
SPECK_MM = 0.15          # a smaller mark, or opening in a mark, is grain
WIDEST_MM = 0.8              # a wider dark band is a form or a shadow, not a line
CONTRAST = 25.0              # of 255: a fainter mark is not told from the metal's own shading
NOISE_TIMES = 5.0            # a line stands this far over the crop's grain
SOFT, SHARP = 0.2, 0.45      # a line's steepest edge, of its depth per photo px: a blotch of light, a cut line
SURE = 0.35                  # confidence under this: shown for a look, never built and never put on the sheet
RIM_MM = 0.12                # left out along the edge of what is seen: an outline is not an engraved line
SHORT_MM = 0.3               # a shorter run is a speck or the spur of a skeleton
SPUR_MM = 0.12               # a skeleton's piece shorter than this is the knot of a crossing
JOIN_MM, JOIN_DEG = 0.45, 30.0       # two ends this near that run on in one direction are one line, cut by a crossing
SIDE_MM = 0.15               # the two halves of a slanted crossing leave it this far side by side
FIT_MM = 0.015               # how far a simplified line may leave the traced one
OVERLAP_MM = 0.05            # a milgrain bead over the next (techniques.yaml: pitch = bead, overlap 0.05)
BEAD_ACROSS_MM = 0.2        # half the band across a row whose light is averaged
BEAD_MATCH = 0.4             # the profile along a row repeats at least this well (autocorrelation)
BUILD, HAND, UNRESOLVED, DOUBTFUL, CHECK = 'build', 'hand', 'unresolved', 'doubtful', 'check'
METALS = ('flat', 'relief', 'pierced', 'unclear')
_WAITING: dict = {}                     # per reading of this build: the sheet's line while marks wait for a check
_ORIGINS = itertools.count()
GOOD_FOR = {'flat': 'flat cut work: the traces are usable; look at the overlay'}
NOT_FLAT = ('metal: most traces here are form edges or shadow (by eye, 0 right of 41 on a pierced table and 0 of 37 on '
            'a scroll band). They are to check on the overlay; none is ready to cut')
COLOURS = {BUILD: (0, 200, 60), HAND: (255, 140, 0), UNRESOLVED: (230, 0, 0), DOUBTFUL: (200, 0, 200), CHECK: (0, 90, 255)}


@dataclass(frozen=True)
class Crop:
    """A part of the photo seen square on, +v up. photo_px: where each of its pixels lies in the photo.
    photo_px_per_mm: the photo's own detail where it has least; the enlargement adds none."""
    image: Image.Image
    s: tuple[float, float]
    v: tuple[float, float]
    px_per_mm: float
    photo_px_per_mm: float
    seen: np.ndarray
    photo_px: np.ndarray
    metal: str = 'unclear'

    def mm(self, px) -> np.ndarray:
        p = np.asarray(px, float)
        return np.stack([self.s[0] + p[..., 0] / self.px_per_mm, self.v[1] - p[..., 1] / self.px_per_mm], -1)

    def px(self, mm) -> np.ndarray:
        p = np.asarray(mm, float)
        return np.stack([p[..., 0] - self.s[0], self.v[1] - p[..., 1]], -1) * self.px_per_mm

    def ruled(self, grid_mm: float = 1.0) -> Image.Image:
        return trace.mm_grid(self.image.copy(), self.s, self.v, self.px_per_mm, grid_mm)


def crop(photo, s, v, cam=None, chart=None, face=None, field=None, metal: str = 'unclear') -> Crop:
    """The part s × v mm of a surface, flattened: by a camera and its chart, or by a `rectify.Face` (four corners clicked
    on a flat face). A photo taken square on: `camera.facing` and `Flat()`.

    field: (s, v) mm ring or shapely area that the detail lies in: nothing outside it is read. Draw it just inside the
    form's own rim and leave the openings out as holes, so that neither is taken for a line.
    metal: one of METALS (module docstring)."""
    if metal not in METALS:
        raise ValueError(f'metal {metal!r} is one of {METALS}')
    if (face is None) == (cam is None or chart is None):
        raise ValueError('give either cam and chart, or face')
    if s[1] <= s[0] or v[1] <= v[0]:
        raise ValueError(f's {tuple(s)} and v {tuple(v)}: give (low, high) in mm')
    image = photo if isinstance(photo, Image.Image) else Image.open(photo)

    def to_photo(ss, vv):
        if face is not None:
            return face.photo_px(np.stack([ss, vv], -1))
        return cam.project(chart.place(ss, vv))[0]

    resolution = _resolution(to_photo, s, v)
    scale = min(max(CROP_PER_PHOTO * resolution, CROP_LEAST), SIDE / max(s[1] - s[0], v[1] - v[0]))
    ss, vv = np.meshgrid(np.arange(s[0], s[1], 1 / scale), np.arange(v[1], v[0], -1 / scale))
    at = to_photo(ss, vv)
    inside = ((at >= 0) & (at <= np.array(image.size) - 1)).all(-1)
    if 'A' in image.getbands():
        alpha = np.asarray(image.getchannel('A'), float)
        inside &= map_coordinates(alpha, [at[..., 1], at[..., 0]], order=1) > 128
    if face is None:
        lens, _ = cam.rays(np.zeros(2))
        inside &= ((lens - chart.place(ss, vv)) * chart.normal(ss, vv)).sum(-1) > 0
    if field is not None:
        area = field if isinstance(field, shapely.Geometry) else shapely.Polygon(field)
        inside &= shapely.contains_xy(area, ss, vv)
    if not inside.any():
        raise ValueError(f'nothing of s {tuple(s)}, v {tuple(v)} is seen in the photo: check the camera, the chart and the field')
    return Crop(Image.fromarray(trace.sampled(image, at, order=3)), tuple(s), tuple(v), float(scale), resolution,
                inside, at, metal)


def _resolution(to_photo, s, v, d: float = 1e-3) -> float:
    """Photo px per mm of the surface, in the direction that has least, at the place that has least."""
    ss, vv = np.meshgrid(np.linspace(*s, 9), np.linspace(*v, 9))
    columns = [(to_photo(ss + ds, vv + dv) - to_photo(ss, vv)) / d for ds, dv in ((d, 0), (0, d))]
    return float(np.linalg.svd(np.stack(columns, -1), compute_uv=False).min())


@dataclass(frozen=True)
class Trace:
    """One traced line. points: its middle, (s, v) mm. photo: the same places in photo pixels."""
    name: str
    points: np.ndarray
    width: float
    confidence: float
    state: str
    photo: np.ndarray

    @property
    def length(self) -> float:
        return float(np.linalg.norm(np.diff(self.points, axis=0), axis=1).sum())


@dataclass(frozen=True)
class Shape:
    """One filled mark. outline and openings: closed rings, (s, v) mm. widest: of the largest circle inside it."""
    name: str
    outline: np.ndarray
    openings: tuple
    widest: float
    confidence: float
    state: str


@dataclass(frozen=True)
class Reading:
    photo_px_per_mm: float
    lines: tuple = ()
    shapes: tuple = ()
    metal: str = 'unclear'
    origin: int = field(default=None, compare=False)      # carried by checked, drop and keep

    def __post_init__(self):
        if self.origin is None:
            object.__setattr__(self, 'origin', next(_ORIGINS))
        said = [r for r in self.remarks() if r.startswith('NOT CHECKED')]
        if said:
            _WAITING[self.origin] = said[0]
        else:
            _WAITING.pop(self.origin, None)

    @property
    def good_for(self) -> str:
        return GOOD_FOR.get(self.metal, f'{self.metal} {NOT_FLAT}')

    def checked(self, *names: str) -> Reading:
        """The marks of a 'check' reading that you have seen to be real cuts on the overlay: they become ready to cut
        (or hand work, under the casting floor); every other unchecked mark is dropped."""
        unchecked = {q.name for q in self.lines + self.shapes if q.state == CHECK}
        if set(names) - unchecked:
            raise ValueError(f'not marks waiting for a check: {sorted(set(names) - unchecked)}')

        def passed(items, wide):
            return tuple(replace(q, state=BUILD if wide(q) >= relief.STROKE_MIN - 0.02 else HAND) if q.name in names
                         else q for q in items if q.name in names or q.state != CHECK)
        return replace(self, lines=passed(self.lines, lambda q: q.width), shapes=passed(self.shapes, lambda q: q.widest))

    def _refuse_unchecked(self, items) -> None:
        waiting = [q.name for q in items if q.state == CHECK]
        if waiting:
            raise ValueError(f'{len(waiting)} traces are not checked, so nothing is cut from them. {self.good_for}. '
                             'Lay reading.overlay(crop) beside the photo and name the real cuts: reading.checked(..)')

    @property
    def resolved_mm(self) -> float:
        return RESOLVE_PX / self.photo_px_per_mm

    def _are(self, items, state) -> tuple:
        return tuple(q for q in items if q.state == state)

    @property
    def lines_to_build(self) -> tuple:
        return self._are(self.lines, BUILD)

    @property
    def lines_by_hand(self) -> tuple:
        return self._are(self.lines, HAND)

    @property
    def shapes_to_build(self) -> tuple:
        return self._are(self.shapes, BUILD)

    def strokes(self, depth: float, section: str = 'round', raised: bool = False) -> list:
        """relief.Stroke per line that casts: grooves `depth` deep, or wires that high when raised. The photo gives no
        depth: it is a decision."""
        self._refuse_unchecked(self.lines)
        return [relief.Stroke(t.name, t.points, t.width, depth if raised else -depth, section)
                for t in self.lines_to_build]

    def levels(self, height: float, ground: float = 0.0) -> list:
        """relief.Level per filled mark that casts, its openings at `ground`."""
        self._refuse_unchecked(self.shapes)
        out = []
        for q in self.shapes_to_build:
            out.append(relief.Level(q.name, q.outline, height))
            out += [relief.Level(f'{q.name}.{i}', ring, ground) for i, ring in enumerate(q.openings, 1)]
        return out

    def photo_paths(self) -> list:
        """The read lines in photo pixels, for `chase.on_clay` on a sculpted form."""
        self._refuse_unchecked(self.lines)
        return [t.photo for t in self.lines_to_build + self.lines_by_hand]

    def drop(self, *names: str) -> Reading:
        return self._only(names, False)

    def keep(self, *names: str) -> Reading:
        return self._only(names, True)

    def _only(self, names, kept: bool) -> Reading:
        missing = set(names) - {q.name for q in self.lines + self.shapes}
        if missing:
            raise ValueError(f'no such mark in this reading: {sorted(missing)}')
        return replace(self, lines=tuple(t for t in self.lines if (t.name in names) == kept),
                       shapes=tuple(q for q in self.shapes if (q.name in names) == kept))

    def remarks(self) -> tuple:
        """Lines for the spec sheet (Piece.remarks)."""
        out, photo = [], f'photo {self.photo_px_per_mm:.0f} px/mm'
        waiting = [q for q in self.lines + self.shapes if q.state == CHECK]
        if waiting:
            out.append(f'NOT CHECKED: {len(waiting)} marks traced on {self.metal} metal ({photo}) are not in the file; '
                       'compare the piece with the customer\'s photo before it is cast')
        hand = self.lines_by_hand
        if hand:
            widths = [t.width for t in hand]
            out.append(f'hand engraving after casting, not in the file: {len(hand)} lines, '
                       f'{sum(t.length for t in hand):.0f} mm in all, {min(widths):.2f} to {max(widths):.2f} mm wide, '
                       f'under the {relief.STROKE_MIN} mm casting floor ({photo}); follow the customer\'s photo')
        small = self._are(self.shapes, HAND)
        if small:
            out.append(f'hand engraving after casting, not in the file: {len(small)} marks under the '
                       f'{relief.STROKE_MIN} mm casting floor ({photo}); follow the customer\'s photo')
        faint = self._are(self.lines + self.shapes, UNRESOLVED)
        if faint:
            out.append(f'{len(faint)} marks finer than {self.resolved_mm:.2f} mm show in the photo ({photo}) and '
                       'cannot be read: nothing is modelled for them; a hand engraver decides them from the piece')
        return tuple(out)

    def report(self) -> str:
        rows = [f'photo {self.photo_px_per_mm:.1f} px/mm here: marks under {self.resolved_mm:.2f} mm are not resolved; '
                f'the casting floor is {relief.STROKE_MIN} mm', f'good for: {self.good_for}']
        if not self.lines and not self.shapes:
            rows.append('nothing read: check the corners or camera, the field and dark=')
        rows.append('mark   state        confidence   width mm   length mm')
        rows += [f'{t.name:<6} {t.state:<12} {t.confidence:>10.2f} {t.width:>10.2f} {t.length:>11.1f}' for t in self.lines]
        rows += [f'{q.name:<6} {q.state:<12} {q.confidence:>10.2f} {q.widest:>10.2f}           -' for q in self.shapes]
        return '\n'.join(rows)

    def overlay(self, crop: Crop) -> Image.Image:
        """The crop with every mark in its state's colour and its name: green built, orange by hand, red not resolved,
        magenta doubtful, blue to check."""
        out = crop.image.copy()
        d = ImageDraw.Draw(out)
        marks = [(t, [t.points]) for t in self.lines] + [(q, [q.outline, *q.openings]) for q in self.shapes]
        for q, rings in marks:
            for ring in rings:
                d.line([tuple(p) for p in crop.px(ring)], fill=COLOURS[q.state], width=2)
            d.text(tuple(crop.px(rings[0][0])), q.name, fill=COLOURS[q.state], font_size=16)
        return out

    def save(self, path) -> None:
        data = asdict(self)
        Path(path).write_text(json.dumps(data, default=lambda a: np.round(a, 4).tolist()), encoding='utf-8')


def load(path) -> Reading:
    d = json.loads(Path(path).read_text(encoding='utf-8'))
    lines = tuple(Trace(**{**t, 'points': np.array(t['points']), 'photo': np.array(t['photo'])}) for t in d['lines'])
    shapes = tuple(Shape(**{**q, 'outline': np.array(q['outline']),
                            'openings': tuple(np.array(r) for r in q['openings'])}) for q in d['shapes'])
    return Reading(d['photo_px_per_mm'], lines, shapes, d.get('metal', 'unclear'))


# ---------------------------------------------------------------- reading

def _light(crop: Crop) -> np.ndarray:
    """The crop's brightness, its grain below the photo's pixel taken out."""
    return nd.gaussian_filter(np.asarray(crop.image, float) @ LUMA, 0.5 * crop.px_per_mm / crop.photo_px_per_mm)


def _inside(crop: Crop) -> np.ndarray:
    return nd.binary_erosion(crop.seen, iterations=max(1, int(RIM_MM * crop.px_per_mm)), border_value=1)


def _noise(light: np.ndarray, inside: np.ndarray, crop: Crop) -> float:
    step = max(1, round(crop.px_per_mm / crop.photo_px_per_mm))          # one photo pixel apart
    diff = np.abs(light[:, step:] - light[:, :-step])[inside[:, step:] & inside[:, :-step]]
    return float(np.median(diff)) if diff.size else 0.0


def _confidence(contrast: float, noise: float, wide_px: float, edge: float = SHARP) -> float:
    """From how far the mark stands over the grain, how many photo pixels it has across and how sharp its edge is."""
    over = (contrast / max(noise, 1.0) - 3) / 7
    across = (wide_px - 1) / 2
    return float(np.clip(min(over, across, (edge - SOFT) / (SHARP - SOFT)), 0, 1))


def _state(width: float, confidence: float, resolved: float, metal: str) -> str:
    if width < resolved:
        return UNRESOLVED
    if confidence < SURE:
        return DOUBTFUL
    if metal != 'flat':
        return CHECK
    return BUILD if width >= relief.STROKE_MIN - 0.02 else HAND


def read_lines(crop: Crop, dark: bool = True) -> Reading:
    """The lines of the crop: dark grooves, or bright ridges with dark=False."""
    from skimage.morphology import remove_small_objects, skeletonize
    light, inside = _light(crop), _inside(crop)
    scale = crop.px_per_mm
    size = int(WIDEST_MM * scale) | 1
    other = nd.grey_closing(light, size=size) if dark else nd.grey_opening(light, size=size)
    other = nd.gaussian_filter(other, size / 6)                  # the square window leaves steps in it
    depth = np.where(inside, np.abs(other - light), 0.0)          # how far each place is darker (lighter) than round it
    noise = _noise(light, inside, crop)
    least = max(CONTRAST, NOISE_TIMES * noise)
    core = (depth > least) & (depth > 0.5 * nd.maximum_filter(depth, size=int(0.4 * scale) | 1))
    core = remove_small_objects(core, max_size=int((SHORT_MM * scale) ** 2 * 0.2))
    paths = paths_of(skeletonize(core), int(SPUR_MM * scale))
    paths = [p for p in _joined(paths, scale) if len(p) >= SHORT_MM * scale]
    traces = []
    for path in paths:
        middle, width, contrast, edge = _across(depth, path, scale)
        points = shapely.get_coordinates(shapely.LineString(crop.mm(middle)).simplify(FIT_MM))
        confidence = _confidence(contrast, noise, width * crop.photo_px_per_mm,
                                 edge * scale / crop.photo_px_per_mm)
        if width >= WIDEST_MM - 0.02:
            confidence = 0.0                                     # a form or its shadow, not a line
        at = crop.px(points)
        photo = np.stack([map_coordinates(crop.photo_px[..., k], [at[:, 1], at[:, 0]], order=1, mode='nearest')
                          for k in (0, 1)], 1)
        traces.append((points, width, confidence, photo))
    traces.sort(key=lambda t: -np.linalg.norm(np.diff(t[0], axis=0), axis=1).sum())
    reading = Reading(crop.photo_px_per_mm, metal=crop.metal)
    return replace(reading, lines=tuple(
        Trace(f'l{i}', points, round(width, 3), round(confidence, 2), _state(width, confidence, reading.resolved_mm, crop.metal), photo)
        for i, (points, width, confidence, photo) in enumerate(traces, 1)))


def _heading(path: np.ndarray, end: int, clear: int, reach: int) -> np.ndarray:
    """The direction in which a path leaves at its first (end 0) or last (end -1) point. clear: pixels at the end left
    out, where a skeleton bends into a crossing."""
    p = path if end == 0 else path[::-1]
    near = min(clear, (len(p) - 1) // 3)
    way = p[near] - p[min(near + reach, len(p) - 1)]
    return way / max(np.linalg.norm(way), 1e-9)


def _joined(paths: list, scale: float) -> list:
    """Paths whose ends meet and run on in one direction made one: a crossing or a fork had cut them. The straightest
    pairs first, each end used once."""
    paths = [p for p in paths if len(p) > 1]
    if not paths:
        return paths
    ends = np.array([p[e] for p in paths for e in (0, -1)], float)           # 2i: path i's first end, 2i + 1: its last
    ways = np.array([_heading(p, e, int(0.06 * scale), int(0.25 * scale)) for p in paths for e in (0, -1)])
    pairs = cKDTree(ends).query_pairs(JOIN_MM * scale, output_type='ndarray')
    pairs = pairs[pairs[:, 0] // 2 != pairs[:, 1] // 2]
    i, j = pairs.T
    gap = ends[j] - ends[i]
    far = np.linalg.norm(gap, axis=1)
    on = -(ways[i] * ways[j]).sum(1)
    run = ways[i] - ways[j]                                   # the line the two ends share, leaving path i
    run /= np.maximum(np.linalg.norm(run, axis=1, keepdims=True), 1e-9)
    ahead = (run * gap).sum(1)
    side = np.abs(run[:, 0] * gap[:, 1] - run[:, 1] * gap[:, 0])
    good = (on >= np.cos(np.radians(JOIN_DEG))) & (side <= SIDE_MM * scale) & (ahead >= -SIDE_MM * scale)
    mate, group = {}, list(range(len(paths)))

    def root(k):
        while group[k] != k:
            group[k] = k = group[group[k]]
        return k
    for k in np.lexsort((far, side, -on)):
        a, b = int(i[k]), int(j[k])
        if good[k] and a not in mate and b not in mate and root(a // 2) != root(b // 2):
            mate[a], mate[b] = b, a
            group[root(a // 2)] = root(b // 2)
    out, done = [], set()
    for start in range(2 * len(paths)):
        if start in mate or start // 2 in done:
            continue
        chain, at = [], start
        while at is not None:
            done.add(at // 2)
            chain.append(paths[at // 2] if at % 2 == 0 else paths[at // 2][::-1])
            at = mate.get(at ^ 1)
        out.append(np.concatenate(chain))
    return out


def _across(depth: np.ndarray, path: np.ndarray, scale: float) -> tuple[np.ndarray, float, float, float]:
    """(the line's middle in crop px, its width mm, its contrast, its softer edge as share of the contrast per crop
    px), measured across it."""
    smooth = nd.gaussian_filter1d(path.astype(float), 3, axis=0, mode='nearest')
    way = np.gradient(smooth, axis=0)
    way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
    normal = np.stack([-way[:, 1], way[:, 0]], 1)
    t = np.arange(-WIDEST_MM * scale, WIDEST_MM * scale + .5, .5)
    at = smooth[:, None] + normal[:, None] * t[None, :, None]
    cut = map_coordinates(depth, [at[..., 1], at[..., 0]], order=1)
    zero = len(t) // 2
    near = slice(zero - 4, zero + 5)
    peak = cut[:, near].max(1)
    top = zero - 4 + cut[:, near].argmax(1)
    under = cut < 0.5 * peak[:, None]
    under[:, [0, -1]] = True
    k = np.arange(len(t))
    low = np.where(under & (k < top[:, None]), k, 0).max(1)
    high = np.where(under & (k > top[:, None]), k, len(t) - 1).min(1)
    wide = t[high] - t[low] - .5
    width, contrast = float(np.median(wide)), float(np.median(peak))
    closed = (low > 0) & (high < len(t) - 1)                 # both edges found: its middle can be trusted
    shift = np.where(closed, (t[low] + t[high]) / 2, 0.0)
    shift = nd.median_filter(shift, size=int(0.15 * scale) | 1, mode='nearest')
    shift = nd.gaussian_filter1d(np.clip(shift, -width / 3, width / 3), 3, mode='nearest')
    step, out = np.abs(np.diff(cut, axis=1)), t[1:] - .25 - t[top][:, None]   # how far each step lies from the top
    near = np.abs(out) <= max(width, 2.0)
    # the softer of the two walls, per px (t steps .5): a shadow has one soft side, an engraved line has two walls
    edge = float(min(np.median(np.where(near & side, step, 0).max(1)) for side in (out < 0, out > 0))) * 2
    return smooth + normal * shift[:, None], width / scale, contrast, edge / max(contrast, 1e-9)


def _ground(light: np.ndarray, inside: np.ndarray, crop: Crop, dark: bool, least: float) -> np.ndarray:
    """The bare metal's brightness at every place, the marks left out of it: one side of a face is lit more than the
    other."""
    sigma = GROUND_MM * crop.px_per_mm
    bare = inside
    for _ in range(3):                                   # each round leaves out more of the marks and finds them better
        weight = nd.gaussian_filter(bare.astype(float), sigma)
        ground = nd.gaussian_filter(np.where(bare, light, 0.0), sigma) / np.maximum(weight, 1e-6)
        bare = inside & (((ground - light) if dark else (light - ground)) <= least)
    return ground


def read_shapes(crop: Crop, dark: bool = True) -> Reading:
    """The filled marks of the crop that are darker (lighter) than the metal round them: solid letters, small motifs.
    A mark that runs out of the crop or of what is seen has no outline and is left out."""
    from skimage import filters, measure, morphology
    light, inside = _light(crop), _inside(crop)
    noise = _noise(light, inside, crop)
    reading = Reading(crop.photo_px_per_mm, metal=crop.metal)
    light = light - _ground(light, inside, crop, dark, max(CONTRAST, NOISE_TIMES * noise))
    cut = filters.threshold_otsu(light[inside])
    mark = inside & ((light < cut) if dark else (light >= cut))
    if not mark.any() or (mark == inside).all():
        return reading
    contrast = abs(float(np.median(light[mark]) - np.median(light[inside & ~mark])))
    if contrast < max(CONTRAST, NOISE_TIMES * noise):
        return reading                                   # one even metal: Otsu splits its grain too
    mark = morphology.remove_small_objects(mark, max_size=int((SPECK_MM * crop.px_per_mm) ** 2))
    lab = measure.label(mark)
    steep = np.hypot(*np.gradient(light)) / contrast * crop.px_per_mm / crop.photo_px_per_mm
    open_sides = nd.binary_dilation(~inside) | _frame(inside.shape)
    shapes = []
    for k, at in enumerate(nd.find_objects(lab), 1):
        piece = np.pad(lab[at] == k, 2)
        if (open_sides[at] & piece[2:-2, 2:-2]).any():
            continue
        origin = np.array([at[1].start, at[0].start]) - 2
        rings = measure.find_contours(piece.astype(float), 0.5)
        rim = np.concatenate(rings) + origin[::-1]
        edge = float(np.median(map_coordinates(steep, rim.T, order=1, mode='nearest')))
        area = shapely.build_area(MultiLineString([crop.mm(ring[:, ::-1] + origin) for ring in rings])).simplify(0.02)
        for part in shapely.get_parts(area):
            widest = float(2 * nd.distance_transform_edt(piece).max() / crop.px_per_mm)
            confidence = _confidence(contrast, noise, widest * crop.photo_px_per_mm, edge)
            shapes.append((part, widest, confidence))
    shapes.sort(key=lambda q: -q[0].area)
    return replace(reading, shapes=tuple(
        Shape(f's{i}', np.array(part.exterior.coords), tuple(np.array(r.coords) for r in part.interiors
                                                       if shapely.Polygon(r).area >= SPECK_MM ** 2),
              round(widest, 3), round(confidence, 2), _state(widest, confidence, reading.resolved_mm, crop.metal))
        for i, (part, widest, confidence) in enumerate(shapes, 1)))


def _frame(shape) -> np.ndarray:
    out = np.zeros(shape, bool)
    out[[0, -1]], out[:, [0, -1]] = True, True
    return out


@dataclass(frozen=True)
class BeadRow:
    """A row of beads. path: the line given, (s, v) mm. diameter: the trade's, from the pitch; the photo's light does
    not show a bead's own edge. Build with cad.ornaments.milgrain(chart.place(*path.T), diameter, closed=False,
    pitch=pitch): under 0.4 mm it models nothing and gives the spec sheet's note."""
    path: np.ndarray
    pitch: float
    diameter: float
    count: int
    confidence: float


def read_beads(crop: Crop, line) -> BeadRow:
    """Pitch and count of the beads along `line`, (s, v) mm from the first bead's middle to the last's."""
    from scipy.signal import find_peaks
    path = np.asarray(line, float)
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    step, pad = 1 / crop.px_per_mm, 0.3
    length = float(along[-1])
    t = np.arange(-pad, length + pad, step)
    ends = [(path[0] - path[1]), (path[-1] - path[-2])]
    ends = [e / np.linalg.norm(e) * pad for e in ends]
    walk = np.r_[[path[0] + ends[0]], path, [path[-1] + ends[1]]]
    along = np.r_[-pad, along, length + pad]
    at = crop.px(np.stack([np.interp(t, along, walk[:, k]) for k in (0, 1)], 1))
    way = np.gradient(at, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    across = np.linspace(-BEAD_ACROSS_MM, BEAD_ACROSS_MM, 9) * crop.px_per_mm
    band = at[None] + np.stack([-way[:, 1], way[:, 0]], 1)[None] * across[:, None, None]
    light = _light(crop)                                    # averaged across: touching beads barely dip in the middle
    profile = map_coordinates(light, [band[..., 1], band[..., 0]], order=1, mode='nearest').mean(0)
    wave = profile - nd.uniform_filter1d(profile, int(1.0 / step), mode='nearest')
    seen = np.correlate(wave, wave, 'full')[len(wave) - 1:]
    seen = seen / np.maximum(len(wave) - np.arange(len(wave)), 1) / max(wave.var(), 1e-9)
    least = max(2, int(RESOLVE_PX / crop.photo_px_per_mm / step))
    most = int(length / 2 / step) + 1
    peaks, _ = find_peaks(seen[:most])
    peaks = peaks[(peaks >= least) & (seen[peaks] > BEAD_MATCH)]
    noise = _noise(light, _inside(crop), crop)
    if not len(peaks) or np.percentile(wave, 90) - np.percentile(wave, 10) < max(CONTRAST, NOISE_TIMES * noise):
        raise ValueError(f'no row of beads along this line: nothing repeats in the photo at {RESOLVE_PX} photo px '
                         'or more; look at the crop, and write what is there as hand work')
    k = int(peaks[0])
    a, b, c = seen[k - 1:k + 2]
    pitch = (k + 0.5 * (a - c) / (a - 2 * b + c)) * step
    return BeadRow(path, float(round(pitch, 3)), float(round(pitch + OVERLAP_MM, 3)),
                   int(round(length / pitch)) + 1, float(round(min(1.0, seen[k]), 2)))


def unchecked() -> tuple:
    """The spec sheet's lines for every reading of this build that was never settled with `checked`. `sign_off` prints them
    whether or not the piece passes any remarks."""
    return tuple(dict.fromkeys(_WAITING.values()))
