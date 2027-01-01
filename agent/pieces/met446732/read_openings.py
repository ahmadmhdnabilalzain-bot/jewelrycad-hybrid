"""Where view 1 shows each opening of the met446732 kada: writes openings.json for build.py (all_openings).

    python agent/pieces/met446732/read_openings.py view1.jpg      # from the repository's root; under a minute

The even order (nine round, the rows' slow drift) lays every opening within about half a millimetre of the photo's. Here each one
that faces the lens is shifted by at most REACH onto the dark place that fits its outline best: dark inside, bright on the bars round
it. Then every pair of neighbours is held apart by the narrowest bar that casts.

The far side of the tube is read too, through the near openings: where the photo shows the ground there, a far opening stands behind
the near one; where it shows the inside of the gold, a far bar does."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, find_objects, gaussian_filter, label, map_coordinates, median_filter
from shapely import STRtree, contains_xy
from shapely.affinity import scale, translate

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / 'engine'), str(HERE)]

import build as kada
from bench import break_through, cutout, look

STUB = 1.2                     # mm2: an opening that a border made smaller than this may go where the photo shows gold
SIZES = (1.0, .94, .88)            # of an opening on the far side: smaller only where the photo clearly shows gold (view 2: as large as in front)
REACH = .62                     # mm along the hoop and round it
STEP = .07
FACING = .42                    # cosine to the lens from which an opening is read; nearer the edge it is squeezed too flat
BAR = kada.BAR
PULL = .10                      # what a shift of REACH has to gain, in the units of the score: against a flat or blurred place


ROUND = 2 * np.pi * kada.TUBE_R                      # the drawing's lower edge meets its upper one, on the far side of the tube


def apart(a, b) -> float:
    """Between two openings on the tube, across the drawing's seam too."""
    return min(a.distance(translate(b, 0, k * ROUND)) for k in (-1, 0, 1))


def neighbours(forms: list) -> set[tuple[int, int]]:
    """The pairs that stand within 2 mm, by their places in the list."""
    tree = STRtree(forms)
    return {tuple(sorted(map(int, p))) for k in (-1, 0, 1)
            for p in tree.query([translate(f, 0, k * ROUND) for f in forms], predicate='dwithin', distance=2.0).T if p[0] != p[1]}


def darkness(photo) -> np.ndarray:
    """How dark each pixel is against its surroundings of about a millimetre, without the glints' weight; its spread is 1."""
    light = np.log(np.asarray(look.on_white(photo).convert('L'), float) + 12)
    fine, wide = gaussian_filter(light, .05 * kada.PX_PER_MM), gaussian_filter(light, 1.1 * kada.PX_PER_MM)
    d = np.clip(wide - fine, -.5, .8)
    return d / d.std()


def read(photo) -> dict[str, list[float]]:
    dark, cam, even = darkness(photo), kada.view_1(), kada.all_openings({})
    shifts = [(a, b) for a in np.arange(-REACH, REACH + 1e-6, STEP) for b in np.arange(-REACH, REACH + 1e-6, STEP) if np.hypot(a, b) <= REACH]
    grid = np.stack(np.meshgrid(np.arange(-1.9, 1.91, .08), np.arange(-1.2, 1.21, .08)), -1).reshape(-1, 2)
    out = {}
    for name, form in even:
        c = np.array(form.centroid.coords[0])
        if form.area < 1.2 or np.sin(c[1] / kada.TUBE_R) < FACING:
            continue
        at = c + grid
        inside, near = contains_xy(form.buffer(-.04), *at.T), contains_xy(form.buffer(.36), *at.T) & ~contains_xy(form.buffer(.05), *at.T)
        best = []
        for d in shifts:
            q = at + d
            px = cam.project(kada.hoop_place(q[:, 0], q[:, 1] / kada.TUBE_R, kada.TUBE_R))[0]
            v = map_coordinates(dark, px[:, ::-1].T, order=1, mode='nearest')
            best.append(v[inside].mean() - v[near].mean() - PULL * (np.hypot(*d) / REACH) ** 2)
        k = int(np.argmax(best))
        out[name] = [*shifts[k], best[k] - best[int(np.argmin([np.hypot(*d) for d in shifts]))]]
    return {name: [*v[:2], 1.0] for name, v in out.items()}


def through(photo) -> np.ndarray:
    """What the photo shows at each pixel, as a hole through the whole tube would look there: 1 the ground, below 0 gold, 0 too dark or
    grey to say. By the rules of the sign-off's own check."""
    seen = break_through.read(photo)
    tone = np.stack([median_filter(seen.rgb[::4, ::4, k], 15) for k in range(3)], -1).repeat(4, 0).repeat(4, 1)[:seen.rgb.shape[0], :seen.rgb.shape[1]]
    light = seen.rgb.mean(-1)
    hue = np.linalg.norm(seen.rgb / (light[..., None] + 1e-4) - 1, axis=-1)
    grey = hue < np.where(light < .7, cutout.TINT_SHADOW, cutout.TINT_LIT)
    maybe = (np.linalg.norm(seen.rgb - seen.ground, axis=-1) < break_through.SPOT) | (light < break_through.DARK) \
        | (grey & (np.linalg.norm(seen.rgb - tone, axis=-1) >= break_through.SPOT))
    beside = distance_transform_edt(~(maybe | seen.clear)) <= break_through.NEAR_MM * kada.PX_PER_MM         # a dark spot's edge: less sure
    return np.where(seen.clear, 1.0, np.where(maybe, 0.0, np.where(beside, -1.0, -2.5)))


def read_far(photo, near: dict) -> dict:
    """The shifts of the openings on the far side, `near` known."""
    cam, all_now = kada.view_1(), dict(kada.all_openings(near))

    def px(q, r=kada.TUBE_R - kada.WALL / 2):
        return cam.project(kada.hoop_place(q[:, 0], q[:, 1] / kada.TUBE_R, r))[0]
    facing = {n: np.sin(f.centroid.y / kada.TUBE_R) for n, f in all_now.items()}
    says = through(photo)
    masks = []
    for r in (kada.TUBE_R, kada.TUBE_R - kada.WALL):                                # through the wall's outside and its inside
        open_near = Image.new('1', says.shape[::-1])
        for n, f in all_now.items():
            if facing[n] > .15:
                ImageDraw.Draw(open_near).polygon([tuple(v) for v in px(np.array(f.exterior.coords), r)], fill=1)
        masks.append(np.asarray(open_near))
    open_near = masks[0] & masks[1]
    says = gaussian_filter(says * open_near, .04 * kada.PX_PER_MM)
    shifts = np.array([(a, b) for a in np.arange(-REACH, REACH + 1e-6, STEP) for b in np.arange(-REACH, REACH + 1e-6, STEP) if np.hypot(a, b) <= REACH])
    grid = np.stack(np.meshgrid(np.arange(-1.9, 1.91, .08), np.arange(-1.2, 1.21, .08)), -1).reshape(-1, 2)
    far = [n for n, f in all_now.items() if facing[n] < -.3]
    even = {n: all_now[n] for n in far}
    names = list(all_now)
    beside = {n: [] for n in names}
    for i, j in neighbours([all_now[n] for n in names]):
        beside[names[i]].append(names[j])
        beside[names[j]].append(names[i])
    room = {(n, m): min(BAR, apart(even[n], all_now[m])) for n in far for m in beside[n]}
    states = [(a, b, z) for z in SIZES for a, b in shifts]
    away, plain = np.hypot(*shifts.T) / REACH, int(np.argmin(np.hypot(*shifts.T)))
    gain, forms = {}, {n: [scale(even[n], z, z, origin='centroid') for z in SIZES] for n in far}
    for n in far:
        c, gain[n] = np.array(even[n].centroid.coords[0]), []
        for z, form in zip(SIZES, forms[n]):
            at = c + grid
            at = at[contains_xy(form.buffer(-.05), *at.T)]
            q = px((at[None] + shifts[:, None]).reshape(-1, 2))
            seen = map_coordinates(says, q[:, ::-1].T, order=1, mode='nearest').reshape(len(shifts), -1).sum(1) * .08 ** 2
            gain[n].append(seen - .06 * away ** 2 - 3.0 * (1 - z))                  # mm2 of the picture put right
        gain[n] = np.concatenate(gain[n])

    def laid(n, k):
        return translate(forms[n][k // len(shifts)], *states[k][:2])

    def fits(n, moved):
        return all(apart(moved, all_now[m]) >= room[n, m] - 1e-6 for m in beside[n])

    rng, at_now = np.random.default_rng(446732), dict.fromkeys(far, plain)
    for heat in np.geomspace(.15, .002, 60):            # all together: an opening gives way for its neighbours' sake, less and less
        for n in rng.permutation(far):
            for k in rng.integers(len(states), size=20):
                if gain[n][k] - gain[n][at_now[n]] > heat * np.log(rng.random() + 1e-12) and fits(n, moved := laid(n, k)):
                    all_now[n], at_now[n] = moved, int(k)
    for _ in range(3):                                                              # and then each to the best place left to it
        for n in far:
            for k in np.argsort(-gain[n]):
                if k == at_now[n] or fits(n, moved := laid(n, k)):
                    all_now[n], at_now[n] = laid(n, k), int(k)
                    break
    print(f'far side: {sum(gain[n][at_now[n]] for n in far):.1f} mm2 of the picture right, {sum(g[plain] for g in gain.values()):.1f} in the even order')
    out = {n: states[k] for n, k in at_now.items()}
    print('sizes on the far side:', {z: sum(v[2] == z for v in out.values()) for z in SIZES})
    return {n: v for n, v in out.items() if np.any(v)}


def held_apart(off: dict) -> dict:
    """The shifts, drawn back step by step wherever two openings would leave less than BAR between them."""
    even, off = kada.all_openings({}), {k: np.array(v) for k, v in off.items()}
    names, forms = [n for n, _ in even], [f for _, f in even]
    pairs = neighbours(forms)
    for turn in range(40):
        moved, tight = [translate(f, *off.get(n, (0, 0))[:2]) for n, f in zip(names, forms)], set()
        for i, j in pairs:
            if apart(moved[i], moved[j]) < min(BAR, apart(forms[i], forms[j])) - 1e-6:
                tight |= {names[i], names[j]}
        if not tight & set(off):
            return off
        for n in tight & set(off):
            off[n][:2] *= .85 if turn < 25 else 0                                 # in the end where the even order has it
    raise RuntimeError(f'{len(tight)} openings still stand too close')


FINE = 2                        # the see-through picture is drawn at so many times the photo's pixels
WALLS = kada.WALL, kada.WALL - .1                 # mm; a little thinner too, so that no hole at the limit of the check opens
break_through.OPEN_SHARE *= 1.5  # here only, in this program's own reading: what it calls open must hold on the finished metal in the sign-off too
ASIDE = .35                     # mm an opening may still go: glare and dirt hide the edge of some


class Through:
    """The openings as the lens sees through both walls, and where the photo shows gold instead of them."""

    def __init__(self, photo, found: dict):
        self.seen, self.cam, self.found = break_through.read(photo), kada.view_1(), found
        self.forms = dict(kada.all_openings(found))
        self.names = list(self.forms)
        self.beside = {n: [] for n in self.names}
        even = dict(kada.all_openings({}))
        self.room = {}
        for i, j in neighbours([self.forms[n] for n in self.names]):
            a, b = self.names[i], self.names[j]
            self.beside[a].append(b)
            self.beside[b].append(a)
            self.room[a, b] = self.room[b, a] = min(BAR, apart(even[a], even[b])) if a in even and b in even else BAR
        self.rings = {n: self.drawn(f) for n, f in self.forms.items()}

    def drawn(self, form) -> list[np.ndarray]:
        q = np.array(form.exterior.coords)
        return [self.cam.project(kada.hoop_place(q[:, 0], q[:, 1] / kada.TUBE_R, r))[0] for r in (kada.TUBE_R - kada.WORN, *(kada.TUBE_R - wall for wall in WALLS))]          # the skin's edge is broken

    def closed(self, box: tuple[int, int, int, int], names=None) -> list[tuple[float, float, float]]:
        """(width mm, x, y) of each see-through hole in the photo's box (x0, y0, x1, y1) where the photo shows gold, through
        either wall: a thinner one lets more through."""
        return [hole for k in range(len(WALLS)) for hole in self.closed_in(k, box, names)]

    def closed_in(self, which: int, box, names) -> list[tuple[float, float, float]]:
        x0, y0, x1, y1 = box
        layers = [[Image.new('1', ((x1 - x0) * FINE, (y1 - y0) * FINE)) for _ in range(2)] for _ in range(2)]
        for n in names or self.names:
            rings = self.rings[n]
            if (rings[0].max(0) < (x0, y0)).any() or (rings[0].min(0) > (x1, y1)).any():
                continue
            for r, ring in enumerate((rings[0], rings[1 + which])):
                side = int(np.sin(self.forms[n].centroid.y / kada.TUBE_R) > 0)
                ImageDraw.Draw(layers[side][r]).polygon([tuple(v) for v in (ring - (x0, y0)) * FINE], fill=1)
        parts, _ = label(np.logical_and.reduce([np.asarray(im) for side in layers for im in side]))
        out = []
        for k, at in enumerate(find_objects(parts), 1):
            inside = parts[at] == k
            width = 2 * distance_transform_edt(np.pad(inside, 1)).max() / (FINE * kada.PX_PER_MM)
            if width >= .9 * break_through.smallest_mm(kada.PX_PER_MM):
                ys, xs = np.nonzero(inside)
                ys, xs = ys + at[0].start, xs + at[1].start
                hole = break_through.Hole(ys // FINE + y0, xs // FINE + x0, len(ys) / FINE ** 2, width)
                if break_through._photo_says(self.seen, hole, kada.PX_PER_MM) == 'closed':
                    out.append((width, xs.mean() / FINE + x0, ys.mean() / FINE + y0))
        return out

    def settle(self) -> int:
        """Moves an opening the least that makes such a hole agree with the photo and opens no other; how many are left."""
        step = np.arange(-ASIDE, ASIDE + 1e-6, .07)
        moves = sorted(((a, b) for a in step for b in step if 0 < np.hypot(a, b) <= ASIDE), key=lambda v: np.hypot(*v))
        whole = (100, 100, kada.SIZE_1[0] - 100, kada.SIZE_1[1] - 100)
        for _ in range(4):
            wrong = self.closed(whole)
            print(len(wrong), 'places where the photo shows gold and the build none', flush=True)
            if not wrong:
                return 0
            for _, x, y in sorted(wrong, reverse=True):
                box = (int(x) - 110, int(y) - 110, int(x) + 110, int(y) + 110)
                far_off = {n: np.hypot(*(self.rings[n][0].mean(0) - (x, y))) for n in self.names}
                here = [n for n in self.names if far_off[n] < 230]
                before = len(self.closed(box, here))
                near = [n for n in self.names if far_off[n] < 50]
                if before:
                    self.move_one(near, moves, box, before, here)
        return len(self.closed(whole))

    def move_one(self, near, moves, box, before, here) -> None:
        for z, d, n in ((z, d, n) for z in (*SIZES, 0.0) for d in [*moves, (0.0, 0.0)] for n in near):     # smaller only where no move does
            old, ring = self.forms[n], self.rings[n]
            if z == 0 and (old.area > STUB or d != (0.0, 0.0)) or old.area == 0:                # none at all: only a border's remnant
                continue
            new = translate(scale(old, z, z, origin='centroid'), *d)
            if any(apart(new, self.forms[m]) < self.room[n, m] - 1e-6 for m in self.beside[n]):
                continue
            self.forms[n], self.rings[n] = new, self.drawn(new)
            if len(self.closed(box, here)) < before:
                was = self.found.get(n + kada.LAST, (0.0, 0.0, 1.0))
                self.found[n + kada.LAST] = [was[0] + d[0], was[1] + d[1], was[2] * z]
                print(f'{n} goes {d[0]:.2f}, {d[1]:.2f} mm, size {z}', flush=True)
                return
            self.forms[n], self.rings[n] = old, ring


if __name__ == '__main__':
    found = held_apart(read(sys.argv[1]))
    found |= read_far(sys.argv[1], found)
    for _ in range(4):                                                          # what counts is what the build makes of the written places
        found = {k: [round(float(x), 2) for x in v] for k, v in found.items()}
        left = Through(sys.argv[1], found)
        now = left.settle()
        print('left:', now, flush=True)
        again = {k: [round(float(x), 2) for x in v] for k, v in found.items()}
        if not Through(sys.argv[1], again).closed((100, 100, kada.SIZE_1[0] - 100, kada.SIZE_1[1] - 100)):
            break
    forms = [f for _, f in kada.all_openings(found)]
    print(f'the narrowest bar between two openings: {min(apart(forms[i], forms[j]) for i, j in neighbours(forms)):.2f} mm, '
          f'{min(apart(a, b) for f in [[g for _, g in kada.all_openings({})]] for a, b in ((f[i], f[j]) for i, j in neighbours(f))):.2f} in the even order')
    size = np.array([np.hypot(*v[:2]) for v in found.values()])
    print(f'{len(found)} openings read; off the even order by {np.median(size):.2f} mm in the middle, {size.max():.2f} at most')
    kada.PLACES_READ.write_text(json.dumps({k: [round(float(x), 2) for x in v] for k, v in found.items()}, indent=0) + '\n', encoding='utf-8')
