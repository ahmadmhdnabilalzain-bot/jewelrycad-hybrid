"""One field of small stones on the photo beside the same field of our build, in numbers with a pass band each.

    halves = [(find_stones(rgba, o), o) for o in (UPPER, LOWER)]    # bench.stones_on_photo; LOOK at over_photo first
    leaf = compare('left leaf', halves, metal, stones, cam, rgba, beads_px)     # stones: export.Stone in place, Laid.stones
    print(leaf.line())                                  # every number, photo > build, PASS or FAIL, and what was not read
    beside(rgba, views['photo'], leaf).save('leaf.png')             # views: look.render of the same build and camera

Compare what a reader of agent/JUDGE.md would name as one element (the pave of all petals, one whole leaf), traced in as many
outlines as it has parts. One petal of 5 stones is too few to judge: a single stone is 20 % of it.

Our side is never searched for in a picture: on a render of white metal the finder took beads for stones. Every built
stone's girdle is projected through the photo's camera and counts where its middle lies in the outline and the metal leaves
half of it in sight, so our numbers are exact and the finder's error is in the photo's alone. The photo's discs lie on the skin we built: each takes the tilt of our stone nearest to it.

The outline is one trace on the photo, the same for both sides, round the stones and not round the bright metal beside them.
Beside the stones it measures the metal between them (`stones_ground`): the share that lies bare, and the size of the beads.
beads_px: the widths of 6 or more beads that a person measured on the photo, rim to rim. What the photo cannot tell is left
out and named in the line, never guessed. A FAIL says look here, a PASS speaks of the numbers in its line and of nothing else.

Stones per mm2 are per mm2 of the picture at the field's depth. A photo whose stones cannot be found raises: click them, and
give a `Found` with those.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree
from shapely.geometry import Polygon

from .camera import Camera
from .look import on_white
from .stones_ground import bare_on_photo, built_ground
from .stones_on_photo import Found
from .stones_seen import Stones, built, laid_over

LEAST_STONES = 3
LEAST_BEADS = 6              # measured by a person: one is 10 % off or more
ROW_STONES = 12              # with fewer in one outline any scatter lines up
BY_CHANCE = (1.95, -.31)     # a x stones ** b: scattered stones of equal size line up less clearly than this 19 times in 20
# Of the pitch, between two rows: honeycomb .87, square 1, both less where the skin turns away. Every second middle of a
# honeycomb lines up at .5 too, which no eye sees.
ROW_APART = (.56, 1.1)
ROW_STEP_DEG = 2
ROW_SETS_DEG = 20            # least angle between two sets of rows
HEAD_PX = 126

# The bands. Low and high ends hold every photo field set again stone for stone as a person marked it (9 elements, 2 pieces:
# the finder's own error) and the petals that three readers graded WEAK in two rounds. Fields that three of three readers
# graded WRONG fail on count, cover, size, spread, pitch or bare circle; some that readers passed fail too: agent/skills/stones.md.
BANDS = {'count': (.75, 1.4),            # build over photo
         'cover': (.65, 1.3),            # the finder draws a stone 4 to 29 % wider than a person marks it
         'size': (.75, 1.25),
         'size_spread': (-.15, .2),      # build less photo
         'pitch_spread': (-.2, .1),
         'rows': (-.2, .2),              # of clearness, where one side alone has rows
         'turned': (0, 10),              # degrees
         'bare': (0, 1.7),               # build over photo
         # Of the outline, build less photo. Halfway between the worst true copy (.15) and the least of the leaves that one
         # reader refused (.20); the petals graded WEAK reach .12. The low end mirrors it, no reader has seen such a field.
         'ground': (-.175, .175),
         'beads': (.7, 1.4)}             # build over photo: what measuring by eye can be off, no reader stands behind it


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
    unread: tuple[str, ...]  # what the photo could not tell, and why

    @property
    def problems(self) -> list[str]:
        return [c.name for c in self.checks if not c.ok]

    def line(self) -> str:
        told = [f'{c.name} {c.photo} > {c.build} ({c.value:.2f} in {c.band[0]:g}..{c.band[1]:g}{"" if c.ok else " FAILS"})'
                for c in self.checks]
        return ' | '.join([f'{self.name}: {"FAIL" if self.problems else "PASS"}', *told,
                           *(f'NOT READ: {what}' for what in self.unread)])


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
    corner, inside, laid = laid_over(outline_px, s)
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


def _ground_checks(parts: list[Part], metal: trimesh.Trimesh, stones, cam: Camera, rgba: np.ndarray, beads_px,
                   ) -> tuple[list[Check], list[str]]:
    """The metal between the stones: (the checks, what the photo could not tell)."""
    checks, unread = [], []
    ours = [built_ground(p.outline, metal, stones, cam) for p in parts]
    photo = [bare_on_photo(rgba, p.outline, p.photo, p.px_per_mm) for p in parts]
    blind = [f'outline {k + 1}: {b.why}' for k, b in enumerate(photo) if b.share is None]
    if blind:
        unread.append('bare metal, ' + '; '.join(blind))
    else:
        mm2 = [Polygon(p.outline).area / p.px_per_mm ** 2 for p in parts]
        a, b = (float(np.average(share, weights=mm2)) for share in ([q.share for q in photo], [q.bare for q in ours]))
        checks.append(Check('bare metal', f'{a:.0%}', f'{b:.0%}', b - a, BANDS['ground']))
    if len(beads_px) < LEAST_BEADS:
        unread.append(f'bead size, {len(beads_px)} beads measured on the photo, {LEAST_BEADS} are needed')
    else:
        a = float(np.median(beads_px) / np.mean([p.px_per_mm for p in parts]))
        widths = np.concatenate([q.beads_mm for q in ours])
        b = float(np.median(widths)) if len(widths) else 0.0
        checks.append(Check('bead mm', f'{a:.2f}', f'{b:.2f}', b / a, BANDS['beads']))
    return checks, unread


def compare(name: str, fields, metal: trimesh.Trimesh, stones, cam: Camera, rgba: np.ndarray, beads_px=()) -> Comparison:
    """fields: (found, outline_px) for every part of one element. metal and stones: the build, in place. rgba: the photo.
    beads_px: widths of its beads as a person measured them, none to leave the bead size out."""
    parts = []
    for found, outline in fields:
        ours, scale = built(outline, metal, stones, cam)
        parts.append(Part(np.asarray(outline, float), on_our_skin(found, ours), ours, scale))
    outlines, scales = [p.outline for p in parts], [p.px_per_mm for p in parts]
    photo, build = (measure([getattr(p, side) for p in parts], outlines, scales) for side in ('photo', 'build'))
    between, unread = _ground_checks(parts, metal, stones, cam, rgba, beads_px)
    return Comparison(name, tuple(parts), photo, build, (*_checks(photo, build), *between), tuple(unread))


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
