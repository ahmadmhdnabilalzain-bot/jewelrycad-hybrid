"""One field of small stones on the photo beside the same field of our build, in numbers with a pass band each.

    halves = [(find_stones(rgba, o), o) for o in (UPPER, LOWER)]    # bench.stones_on_photo; LOOK at over_photo first
    leaf = compare('left leaf', halves, metal, stones, cam)         # stones: export.Stone in place, Laid.stones
    print(leaf.line())                                              # every number, photo > build, and PASS or FAIL
    beside(rgba, views['photo'], leaf).save('leaf.png')             # views: look.render of the same build and camera

Compare what a reader of agent/JUDGE.md would name as one element (the pave of all petals, one whole leaf), traced in as many
outlines as it has parts. One petal of 5 stones is too few to judge: a single stone is 20 % of it.

Our side is never searched for in a picture: on a render of white metal the finder took beads for stones. Every built
stone's girdle is projected through the photo's camera and counts where its middle lies in the outline and the metal leaves
half of it in sight, so our numbers are exact and the finder's error is in the photo's alone. The photo's discs lie on the skin we built: each takes the tilt of our stone nearest to it.

The outline is one trace on the photo, the same for both sides, round the stones and not round the bright metal beside them.
Stones per mm2 are per mm2 of the picture at the field's depth. A photo whose stones cannot be found raises: click them, and
give a `Found` with those.
"""
from __future__ import annotations

from dataclasses import dataclass

import numba as nb
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree
from shapely import contains_xy
from shapely.geometry import Polygon

from .camera import Camera
from .look import on_white
from .stones_on_photo import Found

IN_SIGHT = 0.5               # least share of a girdle that no metal hides: beads bite a stone's edge, a petal covers it
CLEARANCE_MM = 0.02          # metal nearer to the lens than the girdle by more than this hides it
LEAST_STONES = 3
ROW_STONES = 12              # with fewer in one outline any scatter lines up
BY_CHANCE = (1.95, -.31)     # a x stones ** b: scattered stones of equal size line up less clearly than this 19 times in 20
# Of the pitch, between two rows: honeycomb .87, square 1, both less where the skin turns away. Every second middle of a
# honeycomb lines up at .5 too, which no eye sees.
ROW_APART = (.56, 1.1)
ROW_STEP_DEG = 2
ROW_SETS_DEG = 20            # least angle between two sets of rows
HEAD_PX = 100

# The bands. Low and high ends hold every photo field set again stone for stone as a person marked it (9 elements, 2 pieces:
# the finder's own error) and the petals that three readers graded WEAK in two rounds. No field graded WRONG by a majority
# exists, so that a band fails what is wrong rests on fields damaged on purpose, not on readers: agent/skills/stones.md.
BANDS = {'count': (.75, 1.4),            # build over photo
         'cover': (.65, 1.3),            # the finder draws a stone 4 to 29 % wider than a person marks it
         'size': (.75, 1.25),
         'size_spread': (-.15, .2),      # build less photo
         'pitch_spread': (-.2, .1),
         'rows': (-.2, .2),              # of clearness, where one side alone has rows
         'turned': (0, 10),              # degrees
         'bare': (0, 1.7)}               # build over photo


@dataclass(frozen=True)
class Stones:
    """The stones of one side as the picture shows them. short: short over long axis. turn: of the long axis, radians."""
    at: np.ndarray           # (n, 2) px
    long_px: np.ndarray
    short: np.ndarray
    turn: np.ndarray

    def __len__(self) -> int:
        return len(self.at)

    def take(self, which) -> Stones:
        return Stones(self.at[which], self.long_px[which], self.short[which], self.turn[which])


@dataclass(frozen=True)
class Rows:
    """How the middles of one outline line up. clear: 1 when every one lies on evenly spaced straight lines. deg: the
    directions of those lines in the picture, the clearest first, 0 to the right, 90 up; none when chance does as well."""
    clear: float
    deg: tuple[float, ...]


@dataclass(frozen=True)
class Measure:
    count: int
    per_mm2: float
    cover: float             # share of the outline that stones cover
    size_mm: float           # the median stone's diameter
    size_spread: float       # of log diameter
    pitch_spread: float        # of the pitch from stone to stone, over its median
    rows: Rows               # of the outline with the most stones
    bare_mm: float           # widest circle inside the outline that touches no stone
    bare_px: np.ndarray      # its middle, on the photo
    bare_at: str             # the same in words


@dataclass(frozen=True)
class Part:
    """One outline with the stones of both sides in it."""
    outline: np.ndarray
    photo: Stones
    build: Stones
    px_per_mm: float


@dataclass(frozen=True)
class Check:
    """One number of the photo and of the build, how they relate, and the band that relation must keep."""
    name: str
    photo: str
    build: str
    value: float             # build over photo, or build less photo
    band: tuple[float, float]

    @property
    def ok(self) -> bool:
        return self.band[0] <= self.value <= self.band[1]


@dataclass(frozen=True)
class Comparison:
    name: str
    parts: tuple[Part, ...]
    photo: Measure
    build: Measure
    checks: tuple[Check, ...]

    @property
    def problems(self) -> list[str]:
        return [c.name for c in self.checks if not c.ok]

    def line(self) -> str:
        told = [f'{c.name} {c.photo} > {c.build} ({c.value:.2f} in {c.band[0]:g}..{c.band[1]:g}{"" if c.ok else " FAILS"})'
                for c in self.checks]
        return ' | '.join([f'{self.name}: {"FAIL" if self.problems else "PASS"}', *told])


# ---------------------------------------------------------------- what the camera sees of the build

@nb.njit(cache=True)
def _nearest(uvz, faces, x0, y0, w, h):
    """Depth of the metal nearest to the lens at every pixel's middle of a window, -inf where there is none."""
    out = np.full((h, w), -np.inf)
    for f in faces:
        a, b, c = uvz[f[0]], uvz[f[1]], uvz[f[2]]
        i0 = max(int(np.ceil(min(a[0], b[0], c[0]) - x0 - .5)), 0)
        i1 = min(int(np.floor(max(a[0], b[0], c[0]) - x0 - .5)), w - 1)
        j0 = max(int(np.ceil(min(a[1], b[1], c[1]) - y0 - .5)), 0)
        j1 = min(int(np.floor(max(a[1], b[1], c[1]) - y0 - .5)), h - 1)
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if i0 > i1 or j0 > j1 or area == 0:
            continue
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                x, y = i + x0 + .5, j + y0 + .5
                p = ((b[0] - x) * (c[1] - y) - (b[1] - y) * (c[0] - x)) / area
                q = ((c[0] - x) * (a[1] - y) - (c[1] - y) * (a[0] - x)) / area
                if p >= 0 and q >= 0 and p + q <= 1:
                    out[j, i] = max(out[j, i], p * a[2] + q * b[2] + (1 - p - q) * c[2])
    return out


def _girdles(stones, cam: Camera) -> tuple[Stones, np.ndarray]:
    """Every built stone's girdle in the picture, and (n, 3): the depth of its middle and the depth's slope per px."""
    p, n = (np.array([getattr(s, k) for s in stones], float) for k in ('position', 'direction'))
    long, short = np.array([s.dims for s in stones], float).T
    if not np.allclose(long, short, rtol=.05):
        raise ValueError(f'stones_compare: a stone of {long.max():.2f} mm is not round, small stones in a field are')
    at, depth = cam.project(p)
    m = n / np.linalg.norm(n, axis=1, keepdims=True) @ cam.rot.T                  # right, up, towards the viewer
    px = cam.focal / (cam.dist - depth)
    out = Stones(at, long * px, np.abs(m[:, 2]), np.arctan2(m[:, 0], m[:, 1]))     # y runs down the picture
    towards = np.where(np.abs(m[:, 2]) > .05, m[:, 2], .05)
    return out, np.stack([depth, -m[:, 0] / towards / px, m[:, 1] / towards / px], 1)


def _discs(shape, corner, s: Stones) -> list[tuple[tuple, np.ndarray]]:
    """The pixels of each ellipse inside a window: (the slices it lies in, its mask there)."""
    out = []
    for (x, y), long, short, turn in zip(s.at - corner, s.long_px, s.short, s.turn):
        r = long / 2
        box = tuple(slice(max(int(q - r), 0), max(int(q + r) + 2, 0)) for q in (y, x))
        j, i = np.ogrid[tuple(slice(b.start, min(b.stop, n)) for b, n in zip(box, shape))]
        dx, dy = i + .5 - x, j + .5 - y
        u, v = dx * np.cos(turn) + dy * np.sin(turn), dy * np.cos(turn) - dx * np.sin(turn)
        out.append((box, np.hypot(u, v / max(short, .05)) < r))
    return out


def built(outline_px, metal: trimesh.Trimesh, stones, cam: Camera) -> tuple[Stones, float]:
    """The built stones that the photo's camera sees inside the outline, and the px per mm at their depth."""
    every, plane = _girdles(stones, cam)
    inside = contains_xy(Polygon(outline_px), *every.at.T)
    s, plane = every.take(inside), plane[inside]
    if not len(s):
        raise ValueError(f'stones_compare: 0 of the {len(stones)} built stones lie in the outline: wrong camera or outline')
    corner = np.floor((s.at - s.long_px[:, None]).min(0))
    w, h = np.ceil((s.at + s.long_px[:, None]).max(0) - corner).astype(int)
    uv, z = cam.project(metal.vertices)
    skin = _nearest(np.column_stack([uv, z]), np.asarray(metal.faces), *corner, w, h)
    sight = np.empty(len(s))
    for k, ((rows, cols), disc) in enumerate(_discs(skin.shape, corner, s)):
        j, i = np.mgrid[rows, cols][:, :disc.shape[0], :disc.shape[1]]
        dx, dy = i + .5 + corner[0] - s.at[k, 0], j + .5 + corner[1] - s.at[k, 1]
        girdle = plane[k, 0] + plane[k, 1] * dx + plane[k, 2] * dy
        sight[k] = (skin[rows, cols] < girdle + CLEARANCE_MM)[disc].mean()
    seen = sight >= IN_SIGHT
    if not seen.any():
        raise ValueError(f'stones_compare: metal hides all {len(s)} built stones in the outline, the clearest shows '
                         f'{sight.max():.0%} of its girdle')
    return s.take(seen), cam.focal / (cam.dist - float(np.median(plane[seen, 0])))


# ---------------------------------------------------------------- the measure of one side

def rows(at: np.ndarray) -> Rows:
    """The parallel lines through these middles: for every direction and row distance, how much the middles keep in step
    across it."""
    pitch = float(np.median(cKDTree(at).query(at, k=2)[0][:, 1]))
    turn = np.radians(np.arange(0, 180, ROW_STEP_DEG))
    across = at @ np.stack([np.sin(turn), np.cos(turn)])                          # y runs down the picture
    apart = pitch * np.linspace(*ROW_APART, 28)
    step = np.abs(np.exp(2j * np.pi * across[:, :, None] / apart).mean(0)).max(1)
    peak = (step == ndimage.maximum_filter1d(step, 2 * int(ROW_SETS_DEG / ROW_STEP_DEG) + 1, mode='wrap'))
    peak &= (step > BY_CHANCE[0] * len(at) ** BY_CHANCE[1]) & (len(at) >= ROW_STONES)
    found = np.flatnonzero(peak)
    return Rows(float(step.max()), tuple(float(np.degrees(turn[k])) for k in found[np.argsort(-step[found])]))


def _ground(s: Stones, outline_px) -> tuple[int, int, float, np.ndarray]:
    """(px in the outline, px of them under stones, radius of the widest circle that touches none, its middle), in px."""
    poly = Polygon(outline_px)
    x0, y0, x1, y1 = poly.bounds
    corner = np.floor([x0, y0]) - 1
    w, h = np.ceil(np.array([x1, y1]) - corner).astype(int) + 1
    x, y = np.meshgrid(np.arange(w) + corner[0] + .5, np.arange(h) + corner[1] + .5)
    inside = contains_xy(poly, x, y)
    laid = np.zeros((h, w), bool)
    for box, disc in _discs(laid.shape, corner, s):
        laid[box] |= disc
    free = ndimage.distance_transform_edt(inside & ~laid)
    j, i = np.unravel_index(free.argmax(), free.shape)
    return int(inside.sum()), int((laid & inside).sum()), float(free.max()), np.array([i, j]) + corner + .5


def _in_words(px: np.ndarray, outline_px, part: int, parts: int) -> str:
    lo, hi = np.min(outline_px, 0), np.max(outline_px, 0)
    across, down = np.clip((px - lo) / (hi - lo) * 3, 0, 2.99).astype(int)
    words = ' '.join(w for w in (('upper', '', 'lower')[down], ('left', '', 'right')[across]) if w) or 'middle'
    return words + (f' of outline {part + 1}' if parts > 1 else '')


def measure(sides: list[Stones], outlines: list, px_per_mm: list[float]) -> Measure:
    """What one side shows in all outlines of an element together; photo and build by the same rule."""
    few = min(len(s) for s in sides)
    if few < LEAST_STONES:
        raise ValueError(f'stones_compare: {few} stones in one outline, a field has {LEAST_STONES} or more')
    ground = [_ground(s, o) for s, o in zip(sides, outlines)]
    mm2 = sum(g[0] / k ** 2 for g, k in zip(ground, px_per_mm))
    size = np.log(np.concatenate([s.long_px / k for s, k in zip(sides, px_per_mm)]))
    pitch = [cKDTree(s.at).query(s.at, k=3)[0][:, 1:].mean(1) for s in sides]
    wide = [2 * g[2] / k for g, k in zip(ground, px_per_mm)]
    at = int(np.argmax(wide))
    return Measure(len(size), len(size) / mm2, sum(g[1] / k ** 2 for g, k in zip(ground, px_per_mm)) / mm2,
                   float(np.exp(np.median(size))), float(size.std()),
                   float(np.concatenate([p / np.median(p) for p in pitch]).std()), rows(max(sides, key=len).at),
                   wide[at], ground[at][3], _in_words(ground[at][3], outlines[at], at, len(outlines)))


# ---------------------------------------------------------------- photo against build

def on_our_skin(found: Found, ours: Stones) -> Stones:
    """The photo's discs with the tilt of our skin under them."""
    if not len(found.pixels):
        raise ValueError(f'stones_compare: 0 stones on the photo, {found.why}')
    i = cKDTree(ours.at).query(found.pixels)[1]
    return Stones(found.pixels, found.seen_px, ours.short[i], ours.turn[i])


def _rows_check(photo: Rows, build: Rows) -> list[Check]:
    """Nothing where neither side has rows. Rows on one side alone fail when they are clearly more than the other's."""
    if photo.deg and build.deg:
        turned = min(abs((a - build.deg[0] + 90) % 180 - 90) for a in photo.deg)
        return [Check('rows turned, deg', f'{photo.deg[0]:.0f}', f'{build.deg[0]:.0f}', turned, BANDS['turned'])]
    if photo.deg or build.deg:
        return [Check('rows', *(f'{r.clear:.2f}' for r in (photo, build)), build.clear - photo.clear, BANDS['rows'])]
    return []


def _checks(p: Measure, b: Measure) -> tuple[Check, ...]:
    def over(name, key, field, told):
        photo, build = getattr(p, field), getattr(b, field)
        return Check(name, told(p), told(b), build / photo, BANDS[key])

    def less(name, key):
        photo, build = getattr(p, key), getattr(b, key)
        return Check(name, f'{photo:.2f}', f'{build:.2f}', build - photo, BANDS[key])
    return (over('stones', 'count', 'count', lambda m: f'{m.count} ({m.per_mm2:.2f}/mm2)'),     # one outline: one ratio
            over('cover', 'cover', 'cover', lambda m: f'{m.cover:.0%}'),
            over('size mm', 'size', 'size_mm', lambda m: f'{m.size_mm:.2f}'),
            less('size spread', 'size_spread'), less('pitch spread', 'pitch_spread'), *_rows_check(p.rows, b.rows),
            over('widest bare mm', 'bare', 'bare_mm', lambda m: f'{m.bare_mm:.2f} {m.bare_at}'))


def compare(name: str, fields, metal: trimesh.Trimesh, stones, cam: Camera) -> Comparison:
    """fields: (found, outline_px) for every part of one element. metal and stones: the build, in place."""
    parts = []
    for found, outline in fields:
        ours, scale = built(outline, metal, stones, cam)
        parts.append(Part(np.asarray(outline, float), on_our_skin(found, ours), ours, scale))
    outlines, scales = [p.outline for p in parts], [p.px_per_mm for p in parts]
    photo, build = (measure([getattr(p, side) for p in parts], outlines, scales) for side in ('photo', 'build'))
    return Comparison(name, tuple(parts), photo, build, _checks(photo, build))


def beside(rgba: np.ndarray, render, c: Comparison, wide: int = 620) -> Image.Image:
    """Photo at the left, build at the right, a row per outline: each side clean, then with its stones in red, the outline
    in blue and its widest bare circle in yellow. render: `look.render` of this build through this camera, any size."""
    photo = on_white(Image.fromarray(rgba))
    drawn = on_white(render).resize(photo.size, Image.BICUBIC)
    strips = [_strip(photo, drawn, part, wide) for part in c.parts]
    out = Image.new('RGB', (4 * wide, HEAD_PX + sum(s.height for s in strips)), 'white')
    words = ImageDraw.Draw(out)
    for k, title in enumerate(('the photo', 'its stones as found', 'the build', 'its stones as built')):
        words.text((k * wide + 8, 6), title, fill=(30, 30, 30), font_size=24)
    for k, text in enumerate(c.line().split(' | ')):
        ink = (190, 0, 0) if 'FAIL' in text else (30, 30, 30)
        words.text((8 + k % 4 * wide, 40 + k // 4 * 26), text, fill=ink, font_size=17)
    y = HEAD_PX
    for strip in strips:
        out.paste(strip, (0, y))
        y += strip.height
    return out


def _strip(photo: Image.Image, drawn: Image.Image, part: Part, wide: int) -> Image.Image:
    lo, hi = np.floor(part.outline.min(0)) - 10, np.ceil(part.outline.max(0)) + 10
    zoom = (wide - 8) / max(hi - lo)
    size = tuple(int(q) for q in (hi - lo) * zoom)
    out = Image.new('RGB', (4 * wide, size[1] + 8), 'white')
    for k, (im, stones) in enumerate(((photo, part.photo), (drawn, part.build))):
        clean = im.crop((*lo.astype(int), *hi.astype(int))).resize(size, Image.BICUBIC)
        marked = clean.copy()
        draw = ImageDraw.Draw(marked)
        draw.polygon([tuple(q) for q in (part.outline - lo) * zoom], outline=(40, 120, 255))
        a = np.linspace(0, 2 * np.pi, 49)[:, None]
        for at, long, short, turn in zip(stones.at, stones.long_px, stones.short, stones.turn):
            along, over = np.array([np.cos(turn), np.sin(turn)]), np.array([-np.sin(turn), np.cos(turn)])
            rim = at + long / 2 * (np.cos(a) * along + short * np.sin(a) * over)
            draw.line([tuple(q) for q in (rim - lo) * zoom], fill=(230, 20, 20), width=2)
        *_, r, middle = _ground(stones, part.outline)
        (x, y), r = (middle - lo) * zoom, r * zoom
        draw.ellipse([x - r, y - r, x + r, y + r], outline=(255, 200, 0), width=3)
        out.paste(clean, (2 * k * wide, 0))
        out.paste(marked, ((2 * k + 1) * wide, 0))
    return out
