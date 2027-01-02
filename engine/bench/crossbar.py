"""A bar cast across a hollow's mouth for a cord to go round, measured on the metal: what an 'ornament' hangs by, and how.

    bar = Crossbar(one_end, other_end, cord_mm=2.0, up=(-1, 0, 0), front=(0, 1, 0), front_is='the crown of the head')
    order = checklist.Order('ornament', length_mm=26.0, crossbar=bar)

The cord runs square to the bar, under it, and leaves upwards on both sides of it. So the piece nods about the bar's
middle, and swings to the side about the cord, which lies on the bar's under side. Along the bar the cord comes to rest
where the centre of gravity hangs lowest below it, so only there where its neighbours on both sides hang it higher: a
straight bar has no such place but its two ends. Statics without friction: a cord that only friction holds is not held.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import shapely
import trimesh
from shapely.geometry import Point
from shapely.ops import polylabel, unary_union

from cad.pendant_hang import MAX_TILT_DEG
from cad.pendants import BAIL_WIRE_MIN

STATIONS = 9          # cuts square to the bar, over the middle 80 % of the line given
STEP_MM = 0.05        # the cord is measured in these steps, and its places along the bar
FIRM_DEG = 3.0        # own choice: a place the cord leaves at a lighter slant than this is the grain of the file, no rest
UNMEASURED = ('ornament: NOT measured: a body under it, the strength and stiffness of the cord, its knot, wear. It is signed '
              'off as an object on a cord, not as a pendant, brooch or hair piece: ask how it will be worn before it is')


@dataclass(frozen=True)
class Crossbar:
    """The bar's middle line from one wall to the other, mm as delivered, the cord that is to go round it, and how the
    piece is meant to hang: which way is up, which way its front looks, and what that front is, in plain words."""
    start: tuple[float, float, float]
    end: tuple[float, float, float]
    cord_mm: float
    up: tuple[float, float, float]
    front: tuple[float, float, float]
    front_is: str

    def __post_init__(self):
        up, front, bar = (np.asarray(v, float) for v in (self.up, self.front, np.subtract(self.end, self.start)))
        up, front, bar = (v / np.linalg.norm(v) for v in (up, front, bar))
        if abs(up @ front) > 1e-3:
            raise ValueError('crossbar: front is not square to up')
        if abs(up @ bar) > 0.5:
            raise ValueError('crossbar: the bar runs up and down; a cord slides off it')
        if not self.front_is.strip():
            raise ValueError('crossbar: say what the front is (front_is)')


@dataclass(frozen=True)
class Rest:
    """Where the cord settles by itself and how the piece then hangs, against the up it is ordered with."""
    at_mm: float          # along the bar from the middle of the line given, towards its end
    side_deg: float       # + : towards the bar's end
    nod_deg: float        # + : the front looks down
    tilt_deg: float       # both together
    from_mm: float        # the cord comes back from anywhere between these two places
    to_mm: float
    holds_deg: float      # ... and does not leave at a slant smaller than this


@dataclass(frozen=True)
class Found:
    thick_mm: float       # the widest circle inside the bar, at its thinnest cut
    cord_mm: float        # the thickest cord that comes in from outside and goes right round it, 0 when none does
    rest: Rest | None = None     # None: the cord settles nowhere on the bar


def _round(bar: shapely.Polygon, others: list, cord: float) -> bool:
    """A cord this thick, its middle kept half its width off the metal, reaches the bar from outside and closes round it and nothing else."""
    metal = unary_union([bar, *others])
    room = metal.envelope.buffer(3 * cord + 1).difference(metal.buffer(cord / 2))
    outside = max(getattr(room, 'geoms', [room]), key=lambda p: p.envelope.area)
    loops = [shapely.Polygon(hole) for hole in outside.interiors]
    return any(loop.contains(bar) and not any(loop.intersects(o) for o in others) for loop in loops)


def measure(metal: trimesh.Trimesh, bar: Crossbar) -> Found | None:
    """None when no free bar lies on the line given."""
    a, b = np.asarray(bar.start, float), np.asarray(bar.end, float)
    along, thick, cord, line = (b - a) / np.linalg.norm(b - a), [], 0.0, []
    for t in np.linspace(0.1, 0.9, STATIONS):
        at = a + t * (b - a)
        cut = metal.section(plane_origin=at, plane_normal=along)
        if cut is None:
            return None
        flat, to_3d = cut.to_2D()
        here = Point((np.linalg.inv(to_3d) @ [*at, 1])[:2])
        solid = unary_union(flat.polygons_full)
        parts = list(getattr(solid, 'geoms', [solid]))
        own = [p for p in parts if p.contains(here)]
        if not own:
            return None                                 # a gap: the bar is broken, or is not where it is said to be
        if len(parts) == 1:
            continue                                    # here it has grown into the wall
        middle = polylabel(own[0], 0.005)
        size = 2 * own[0].exterior.distance(middle)
        if 2 * own[0].envelope.length / 4 > 8 * size:   # not a bar: the wall itself
            continue
        thick.append(size)
        line.append((to_3d @ [middle.x, middle.y, 0, 1])[:3])
        others = [p for p in parts if p is not own[0]]
        while _round(own[0], others, cord + STEP_MM):
            cord += STEP_MM
    if not thick:
        return None
    rest, thin = _rest(metal, bar, np.array(line)) if len(line) > 3 else (None, np.inf)
    return Found(round(min(*thick, thin), 2), round(cord, 2), rest)


def _rest(metal: trimesh.Trimesh, bar: Crossbar, line: np.ndarray) -> tuple[Rest | None, float]:
    """The cord's resting place on the bar (line: middles of its cuts), None when it has none (the firmest, if several), and the bar's thinnest."""
    up = np.asarray(bar.up, float) / np.linalg.norm(bar.up)
    straight = np.subtract(bar.end, bar.start)
    across = straight - up * (straight @ up)
    across /= np.linalg.norm(across)
    face = np.cross(across, up)                             # square to both: the way the piece nods
    face *= np.sign(face @ np.asarray(bar.front, float)) or 1.0
    s = (line - np.add(bar.start, bar.end) / 2) @ across
    at = np.arange(s.min(), s.max(), STEP_MM)
    p = np.stack([np.interp(at, s, c) for c in line.T], 1)

    def reach(way):
        out = np.full(len(p), np.nan)
        hit, ray, _ = metal.ray.intersects_location(p, np.broadcast_to(way, p.shape), multiple_hits=False)
        out[ray] = np.linalg.norm(hit - p[ray], axis=1)
        return out

    under, over, fore, aft = (reach(w) for w in (-up, up, face, -face))
    foot = p @ up - under                                   # the bar's under side, one height for all its places
    r = bar.cord_mm / 2
    low = np.full(len(at), np.nan)                          # a round cord cannot follow a dip narrower than itself
    for i, t in enumerate(at):
        near = np.abs(at - t) < r
        low[i] = np.min(foot[near] - np.sqrt(r * r - (at[near] - t) ** 2))
    middle = p + face * ((fore - aft) / 2)[:, None] - metal.center_mass
    x, y = at - (metal.center_mass - np.add(bar.start, bar.end) / 2) @ across, low - metal.center_mass @ up
    thin = float(np.nanmin(np.r_[under + over, fore + aft]))      # between the cuts too: a dip lies where no cut is
    if not np.isfinite(y).all() or (y <= 0).any():          # the bar is open somewhere, or lies under the centre of gravity
        return None, thin
    far = np.hypot(x, y)
    best = None
    for i in range(1, len(far) - 1):
        if not far[i - 1] < far[i] >= far[i + 1]:
            continue
        lo = hi = i
        while lo > 0 and far[lo - 1] <= far[lo]:
            lo -= 1
        while hi < len(far) - 1 and far[hi + 1] <= far[hi]:
            hi += 1
        slope = np.degrees(np.gradient(far[lo:hi + 1], STEP_MM))
        holds = float(min(slope.max(), -slope.min()))
        side, nod = np.arctan2(x[i], y[i]), -np.arctan2(middle[i] @ face, middle[i] @ up)
        rest = Rest(*(round(float(v), 2) for v in (at[i], np.degrees(side), np.degrees(nod),
                                                   np.degrees(np.arccos(np.cos(side) * np.cos(nod))), at[lo], at[hi], holds)))
        if holds > FIRM_DEG and (best is None or holds > best.holds_deg):
            best = rest
    return best, thin


def problems(found: Found | None, bar: Crossbar) -> list[str]:
    """A cord pulls on the bar as a chain does on a cast bail, so the bar is held to the bail's own least wire."""
    if found is None:
        return ['ornament.bar: no free bar was found on the line the order gives (Order.crossbar)']
    bad = []
    if found.thick_mm < BAIL_WIRE_MIN:
        bad.append(f'ornament.bar: {found.thick_mm:.2f} mm thick, under the {BAIL_WIRE_MIN} mm of a cast bail')
    if found.cord_mm < bar.cord_mm:
        bad.append(f'ornament.cord: a {bar.cord_mm} mm cord does not go round the bar, {found.cord_mm:.2f} mm does')
    if found.rest is None:
        bad.append('ornament.rest: the cord settles nowhere on the bar: it slides to one end and the piece hangs askew')
    elif found.rest.tilt_deg > MAX_TILT_DEG:
        bad.append(f'ornament.tilt: hangs {found.rest.tilt_deg:.1f} deg off ({abs(found.rest.side_deg):.1f} to the side, '
                   f'{abs(found.rest.nod_deg):.1f} nodding), limit {MAX_TILT_DEG}')
    return bad


def quarter_turn(bar: Crossbar) -> bool:
    """Whether a plain loop would turn the front to the side. The cord runs across the wearer and lies square to the bar,
    so the bar then points from the wearer's chest outwards: right only for a front that looks along the bar."""
    along, front = np.subtract(bar.end, bar.start), np.asarray(bar.front, float)
    return bool(abs(along @ front) < 0.7 * np.linalg.norm(along) * np.linalg.norm(front))


def threading(bar: Crossbar) -> str:
    """How to put it on its cord so that the front looks front."""
    way = (f'lay a cord of {bar.cord_mm:g} mm under the bar, in the dip if it has one, and bring both ends up out of the '
           'opening, one on each side of the bar')
    if quarter_turn(bar):
        return (f'{way}; tie them together, or put both through a ring, close above the opening, and only from there lead '
                f'them round the neck: then {bar.front_is} looks front. Without the knot or ring it turns by a quarter and '
                'shows its side')
    return f'{way} and lead them round the neck, no knot: then {bar.front_is} looks front'


def sheet(found: Found | None, bar: Crossbar | None = None) -> list[str]:
    """What the piece has to hang by and how it hangs, for the spec sheet, and what nobody measured."""
    if found is None:
        return [UNMEASURED]
    out = [UNMEASURED, f'ornament: it has a cast bar across its open back, {found.thick_mm:.2f} mm thick at its thinnest '
                       f'(a cast bail needs {BAIL_WIRE_MIN}); a cord up to {found.cord_mm:.2f} mm goes round it. The cord pulls '
                       'there: look at both its roots on the casting']
    if (r := found.rest) is not None:
        out.append(f'ornament: on a cord of {bar.cord_mm:g} mm it hangs {r.tilt_deg:.1f} deg off straight '
                   f'({abs(r.side_deg):.1f} to the side, its front looks {abs(r.nod_deg):.1f} {"down" if r.nod_deg > 0 else "up"}), limit '
                   f'{MAX_TILT_DEG:g}; the cord settles there by itself from {r.to_mm - r.from_mm:.1f} mm of the bar')
        out.append(f'ornament: to thread it: {threading(bar)}')
    return out


def drawing(metal: trimesh.Trimesh, bar: Crossbar, found: Found, path: Path) -> Path:
    """A small drawing of the threading: the piece's outline from the front and from its side, with bar, cord and knot."""
    from PIL import Image, ImageDraw, ImageFont
    from scipy import ndimage
    up, front = (np.asarray(v, float) / np.linalg.norm(v) for v in (bar.up, bar.front))
    right = np.cross(up, front)
    a, b = np.asarray(bar.start, float), np.asarray(bar.end, float)
    along = (b - a) / np.linalg.norm(b - a)
    at = (a + b) / 2 + along * (found.rest.at_mm if found.rest else 0.0)
    px, pad, head, size = 14, 40, 190, metal.extents.max()
    wide, high = int(size * px + 2 * pad), int(np.ptp(metal.vertices @ up) * px + head + 2 * pad)
    font, sheet_ = ImageFont.load_default(22), Image.new('RGB', (2 * wide, high + 76), 'white')
    points = metal.triangles_center if len(metal.faces) > 2e5 else trimesh.sample.sample_surface(metal, 200000, seed=0)[0]
    for k, (title, x) in enumerate((('from the front', right), ('from the side', front))):
        mid, top = (points @ x).min() / 2 + (points @ x).max() / 2, (points @ up).max()
        to = lambda p: (wide / 2 + (np.asarray(p) @ x - mid) * px, head + pad + (top - np.asarray(p) @ up) * px)      # noqa: E731, B023
        seen = np.zeros((high, wide), bool)
        u, v = to(points)
        seen[np.clip(v.astype(int), 0, high - 1), np.clip(u.astype(int), 0, wide - 1)] = True
        seen = ndimage.binary_fill_holes(ndimage.binary_closing(seen, iterations=4))
        rim = seen & ~ndimage.binary_erosion(seen, iterations=2)
        page = np.full((high, wide, 3), 255, np.uint8)
        page[seen], page[rim] = (244, 232, 196), (90, 70, 20)
        page = Image.fromarray(page)
        ink = ImageDraw.Draw(page)
        cord, thick = max(int(bar.cord_mm * px), 3), found.thick_mm * px
        ends = to(a), to(b)
        if np.hypot(*np.subtract(*ends)) > 2 * thick:       # the bar seen along its length: the cord passes behind and before it
            ink.line(ends, fill=(150, 120, 50), width=int(thick))
        cx, cy = to(at)
        ring = (found.thick_mm / 2 + bar.cord_mm / 2) * px
        knot = pad + head * 0.45
        if abs(along @ x) > 0.7:
            ink.line([(cx, cy + ring), (cx, knot)], fill=(170, 30, 30), width=cord)
        else:                                               # the bar seen on its end: the cord's loop round it
            ink.ellipse((cx - thick / 2, cy - thick / 2, cx + thick / 2, cy + thick / 2), fill=(150, 120, 50))
            ink.arc((cx - ring - cord / 2, cy - ring - cord / 2, cx + ring + cord / 2, cy + ring + cord / 2), 0, 180, fill=(170, 30, 30), width=cord)
            for turn in (-1, 1):
                ink.line([(cx + turn * ring, cy), (cx + turn * ring, cy - 3 * px), (cx + turn * cord / 2, knot)], fill=(170, 30, 30), width=cord, joint='curve')
        sideways = quarter_turn(bar) == (k == 0)            # the strands round the neck run across the wearer
        for turn in (-1, 1):
            ink.line([(cx, knot), (cx + turn * (wide * 0.4 if sideways else cord / 2), 0)], fill=(170, 30, 30), width=cord)
        if quarter_turn(bar):
            ink.ellipse((cx - cord, knot - cord, cx + cord, knot + cord), fill=(110, 15, 15))
            ink.text((cx + 1.4 * cord, knot + 4), 'knot or ring', fill='black', font=font)
        sheet_.paste(page, (k * wide, 40))
        ImageDraw.Draw(sheet_).text((k * wide + 12, 8), title, fill='black', font=font)
        ImageDraw.Draw(sheet_).text((k * wide + 12, high + 40), bar.front_is if k == 0 else 'its front is on the right', fill='black', font=font)
    sheet_.save(path)
    return path
