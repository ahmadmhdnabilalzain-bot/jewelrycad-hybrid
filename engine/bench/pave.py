"""Pave laid over sculpted clay the way the photo shows it: a coat, a cheek, a snout, a petal, a dome.

    coat = Field('coat', (C.patch(clay, cam, OUTLINE),), (1.2, 1.1, 1.0), lay='centres',
                 at=C.pick(clay, cam, clicks), seen_mm=diameters)
    clay = iron(clay, [coat], free=(eye_plate, nose), mirror=plane)      # melted stones off, polished places spared
    laid = pave(clay, [coat], order, free=(eye_plate, nose), mirror=plane)
    laid.report['problems']                                              # empty: every rule holds on the finished metal
    laid.metal, laid.stones                                              # for bench.piece.Piece

A field is a region (parts of `bench.clay`: Patch, Ball, Box), its stone sizes and its lay. Stones of all fields are laid,
then settled together on the skin until every girdle has GAP_MM to the next, then the open places are filled with the
smaller sizes. Last the finished stones are measured as the sign-off does and nudged until none is under its least gap. Seats, beads and gems are `seats`'; packing and seat normals are `surface_pave`'s. A step that cannot be
done right raises and names the field and the place in mm. Page: agent/skills/stones.md, "Pave on sculpted skin".
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from dataclasses import fields as dataclass_fields

import bead_choice
import export
import gem_weight
import manifold3d as m3d
import numpy as np
import repair
import seats
import surface_pave
import symmetry
import trimesh
from cad import quality
from scipy import ndimage
from scipy.spatial import cKDTree

from . import clay as C
from . import crevices, stone_gap
from .checklist import Order

LAYS = ('honeycomb', 'rows', 'centres')
GAP_MM = 0.10                # girdle to girdle: tools.yaml "gem on curve", engine uses max(0.05, 0.10)
GAP_RANGE_MM = (stone_gap.FLOOR_MM, 0.15)  # the sign-off's own least gap, and the most designers leave (rule VS-20)
GAP_LOST_MM = 0.03           # of the gap, what settling on a tight curve may take, down to the least
SETTLED_MM = 0.01            # settling reads the girdles on the skin: this far under the least gap `_open_gaps` still opens
OPEN_ROUNDS = 60             # of `_open_gaps`, before a stone without room is made smaller
OPEN_OVER_MM = 0.003         # it opens a pair this much past the least gap, so that the next round does not find it again
EDGE_MM = 0.20               # girdle to the region's outline
IRON_MM = 0.38               # takes melted stones of 0.8 to 1.5 mm off (agent/skills/sculpting.md, 7)
SEAT_UNDER_MM = seats.PAVE_UNDER_MM  # the girdle's middle lies this far under the skin
RIM = 12                     # places looked at round a seat's rim
BEHIND_MM = 0.35             # least metal behind and beside a seat
HOLE_WALL_MM = 0.35          # least metal between two holes, or a hole and any other skin
HOLE_MAX_MM = 4.0            # deeper than this a hole stays blind (surface_pave.SURFACE_RULES['back_max'])
CULET_ROOM_MM = 0.10         # under the culet in a blind hole (engine_defaults.yaml culet_clearance)
CREVICE_MM = 0.13            # twice the 65 um pixel
LOOK_OUT_MM = 9.0            # skin that meets metal nearer than this in front of it cannot be reached by a setter
WALL_MM = 1.0                # `thicken`: seat 0.17, 0.35 behind it, and room for the culet of a 1.2 mm stone
BEADS = 3                    # held beads each stone needs
THIN_MM = 0.05               # places this near each other are one choice to the exact chooser
MOST_PLACES = 4000           # the exact chooser takes a whole field only up to this many places
NUDGE_SHARE = 0.05           # of the pitch: how far a stone may give way to find its beads
SHIFT_WAYS = 16              # directions tried, at three distances, before it is given up
PLANS = 6                    # bead plans tried before a stone is given up
BEAD_SIZES = (0.35, 0.40, 0.45)        # figurative pave beads (engine_defaults.yaml pave.beads.figurative)
HOLD_MM = (0.075, 0.12)      # how far a bead reaches over a girdle: least to hold it, most it may cover
HOLD_SHARE = 0.12            # and at most this share of the stone: 0.12 mm of four beads buries 10 % of a 0.8 mm stone
OVER_GIRDLE_MM = 0.06        # above the girdle's middle a bead must still be there to hold the stone
BEAD_TURN = math.radians(50)           # two beads nearer than this round a stone count as one
FUSED = 0.8                  # beads nearer than this x their diameter are one lump, else they stand clear of CREVICE_MM
GRAIN_SIZES = (0.40, 0.35, 0.30, 0.25)  # raised grains that hold nothing: the largest that fits
GRAIN_OVER_MM = 0.25         # a grain's top over the skin where `bead_over_mm` does not say
GRAIN_BESIDE_MM = 0.35       # a grain's middle to the nearest girdle: further off it is a loose ball without a stone
GRAIN_REACH_MM = 0.60        # bare ground lies between stones where three girdles are nearer than this
ROUND_SIZES = (0.30, 0.25)   # grains='round': a ring of small ones that nibble each stone's edge
ROUND_OVER_MM = 0.09         # how far such a grain reaches over a girdle: under HOLD_MM's most, so it moves like a bead
ROUND_OVER_SHARE = 0.08      # and at most this share of the stone: five grains on a 0.8 mm stone else bury 8 % of it
SETTLE_ROUNDS = 160
SETTLE_REACH_MM = 3.0        # stones further than this from a new filler stay put
SQUEEZE_MM = 0.30            # a filler may start this much too large for its place: its neighbours move over
SEEN_YIELDS = 0.15           # a stone read off the photo takes this share of the way, the filler beside it the rest


# ---------------------------------------------------------------- what is asked for

@dataclass(frozen=True)
class Field:
    """One field as the photo shows it. region: parts of the clay (Patch, Ball, Box), on the half that is seen when there
    is a mirror. sizes: the photo's stone size first, then the fillers (`fillers` gives them), mm.
    lay: 'honeycomb' (along: direction in mm space of its rows, or None), 'rows' (lines: one clay.Line per row of stones)
    or 'centres' (at: the stones clicked on the photo, from clay.pick; seen_mm: the diameter of each).
    material: what its stones are (render/library.py's names), fillers included. click_materials: one per clicked stone,
    None where it is `material`: the sapphire eye that shares its beads with the coat.
    gives_mm: how far a clicked stone, or one in a row, may move to let fillers in: 0.05 for an eye, 0.3 for a coat clicked
    by hand (more fillers fit: cover 0.54 against 0.45 on a snout).
    clear_mm: skin with metal nearer than this in front of it carries no stone; less than 9 only where the photo shows
    stones that face another part."""
    name: str
    region: tuple
    sizes: tuple
    lay: str = 'honeycomb'
    along: object = None
    lines: tuple = ()
    at: object = None
    seen_mm: object = None
    clear_mm: float = LOOK_OUT_MM
    gives_mm: float = 0.15
    material: str = 'diamond'
    click_materials: tuple = ()

    def __post_init__(self):
        wrong = [s for s in self.sizes if s not in seats.MELEE_MM]
        if wrong or not self.sizes:
            raise ValueError(f'field {self.name}: stone sizes {wrong or "missing"}, take them from seats.MELEE_MM '
                             f'(nearest: {[seats.snap_stone(s) for s in wrong]})')
        if self.lay not in LAYS:
            raise ValueError(f'field {self.name}: lay {self.lay!r}, give one of {LAYS}')
        if self.lay == 'rows' and not self.lines:
            raise ValueError(f'field {self.name}: rows need `lines`, one clay.trace_line per row of stones')
        if self.lay == 'centres' and (self.at is None or self.seen_mm is None or len(self.at) != len(self.seen_mm)):
            raise ValueError(f'field {self.name}: centres need `at` (clay.pick) and `seen_mm`, one diameter per place')
        if self.lay == 'centres':
            table, seen = seats.MELEE_MM, np.asarray(self.seen_mm, float)
            low, high = table[max(table.index(min(self.sizes)) - 1, 0)], table[min(table.index(max(self.sizes)) + 1, len(table) - 1)]
            far = sorted(set(seen[(seen < low - .005) | (seen > high + .005)].round(2).tolist()))
            if far:
                raise ValueError(f'field {self.name}: stones seen {far} mm are more than a size outside the sizes '
                                 f'{sorted(self.sizes)}: list their sizes too, they would be set as the nearest one')
        if len(self.click_materials) and (self.lay != 'centres' or len(self.click_materials) != len(self.at)):
            raise ValueError(f'field {self.name}: {len(self.click_materials)} click_materials: give one for each stone of `at` '
                             "(None: the field's own), with lay='centres'")
        for name in {self.material, *self.click_materials} - {None}:
            gem_weight.density(name)                    # raises for a stone nobody can weigh

    @property
    def laid_materials(self) -> list | None:
        """One per clicked stone; None where all are the field's own."""
        return [m or self.material for m in self.click_materials] or None


@dataclass(frozen=True)
class Laid:
    metal: trimesh.Trimesh
    stones: list
    beads: np.ndarray        # places of the beads that hold
    grains: np.ndarray       # places of the grains that hold nothing
    report: dict


def fillers(stone_mm: float) -> tuple:
    """The photo's stone size and the two calibrated sizes under it."""
    size = seats.snap_stone(stone_mm)
    i = seats.MELEE_MM.index(size)
    return tuple(seats.MELEE_MM[max(i - 2, 0):i + 1])[::-1]


def _weight(parts, points, mirror) -> np.ndarray:
    """1 inside any of the parts, or inside its mirror image."""
    sides = [points] if mirror is None else [points, symmetry.reflect(points, mirror.normal, mirror.offset)]
    return np.max([np.zeros(len(points))] + [part.weight(p) for part in parts for p in sides], axis=0)


def _covered(parts, p, n, mirror) -> np.ndarray:
    """Which places of a skin lie in any of the parts or its mirror image. A Patch means the skin the camera sees: not the
    back of a thin wall behind it."""
    out = np.zeros(len(p), bool)
    sides = [(p, n)]
    if mirror is not None:
        sides.append((symmetry.reflect(p, mirror.normal, mirror.offset), symmetry.reflect(n, mirror.normal, 0)))
    for part in parts:
        for q, m in sides:
            here = part.weight(q) > .5
            out |= here & (m @ part.cam.towards_viewer > 0) if isinstance(part, C.Patch) else here
    return out


def iron(clay: C.Clay, fields, free=(), mirror=None, radius_mm: float = IRON_MM) -> C.Clay:
    """The melted stones off every field, the free places untouched. Before any line is carved: it rounds edges too."""
    spare = [_Mirrored(part, mirror) for part in free]
    for part in {id(part): part for f in fields for part in f.region}.values():         # fields may share an outline
        for one in _both(part, mirror):
            clay = C.smooth(clay, one, radius_mm, spare)
    return clay


def thicken(clay: C.Clay, fields, free=(), mirror=None, wall_mm: float = WALL_MM) -> C.Clay:
    """At least `wall_mm` of metal behind every field, added on the hidden side: generated figures are hollow with a wall too
    thin for seats. The skin that is seen stays. A finger hole that it runs into is cut again by clay.finish."""
    skin = _Skin(clay, fields, free, mirror)
    q, n = skin.all.rpts, skin.all.rnrm
    win = C._window(clay, np.stack([q.min(0), q.max(0)]) + wall_mm * np.array([[-1], [1]]))
    old = clay.field[win]
    air = np.nonzero((old > 0) & (old < wall_mm))
    p = C._places(clay, win)[air]
    far, i = skin.all.tree.query(p, distance_upper_bound=wall_mm + clay.step)
    near = np.isfinite(far)
    p, far, i, air = p[near], far[near], i[near], tuple(a[near] for a in air)
    behind = -np.einsum('ij,ij->i', p - q[i], n[i])
    beside = np.sqrt(np.maximum(far ** 2 - behind ** 2, 0)) - 4 * clay.step      # nothing grows past the field's outline
    new = old.copy()
    new[air] = np.minimum(old[air], np.maximum.reduce([far - wall_mm, -behind, beside]))
    field = clay.field.copy()
    field[win] = new
    return replace(clay, field=field)


@dataclass(frozen=True, eq=False)
class _Mirrored:
    """A part and its mirror image as one; `image` alone when only=True."""
    part: object
    mirror: object
    only: bool = False

    @property
    def bounds(self) -> np.ndarray:
        corners = np.stack(np.meshgrid(*self.part.bounds.T), -1).reshape(-1, 3)
        q = symmetry.reflect(corners, self.mirror.normal, self.mirror.offset)
        return np.stack([q.min(0), q.max(0)])

    def weight(self, points) -> np.ndarray:
        flat = np.asarray(points, float).reshape(-1, 3)
        if self.only:
            w = self.part.weight(symmetry.reflect(flat, self.mirror.normal, self.mirror.offset))
        else:
            w = _weight([self.part], flat, self.mirror)
        return w.reshape(np.shape(points)[:-1])


def _both(part, mirror) -> list:
    return [part] if mirror is None else [part, _Mirrored(part, mirror, only=True)]


# ---------------------------------------------------------------- the skin the stones lie on

class _Skin:
    """The clay's skin with the paved part marked: what may carry a stone, and how far it is to its outline."""

    def __init__(self, clay: C.Clay, fields, free, mirror, gap_mm: float = GAP_MM):
        self.clay, self.mirror, self.gap = clay, mirror, gap_mm
        self.least_gap = max(gap_mm - GAP_LOST_MM, stone_gap.FLOOR_MM - SETTLED_MM)      # while settling only
        mesh = clay.mesh()
        mid, facing = np.asarray(mesh.triangles_center), np.asarray(mesh.face_normals)
        kept_free = np.zeros(len(mid), bool)
        for part in free:
            here = _covered([part], mid, facing, mirror)
            if not here.any():
                raise ValueError(f'free part {part}: it covers no skin. Pick its place on this clay, and make it at least '
                                 f'{1.5 * clay.step:.2f} mm wide')
            kept_free |= here
        self.masks = []
        for f in fields:
            mask = _covered(f.region, mid, facing, mirror) & ~kept_free
            mask[mask] = self.looks_out(mid[mask], f.clear_mm)
            if not mask.any():
                raise ValueError(f'field {f.name}: no skin that a setter can reach lies in it; look at it with clay.picture')
            self.masks.append(mask)
        samples = surface_pave.sample_host(mesh, .08)
        self.fields = [surface_pave.SurfaceRegion(mesh, m, samples=samples) for m in self.masks]
        mask = np.any(self.masks, axis=0)
        self.all = surface_pave.SurfaceRegion(mesh, mask, samples=samples)
        near = cKDTree(self.all.rpts).query(mid, distance_upper_bound=2.0)[0] < 2.0
        self.around = surface_pave.SurfaceRegion(mesh, near, samples=samples)     # normals are fitted past the outline
        self.area = float(mesh.area_faces[mask].sum())
        off = ~self.all.lab
        # a small free part can lie between the samples: its own faces count too
        self.off = np.vstack([self.all.pts[off], mid[kept_free]])
        self.off_n = np.vstack([self.all.nrm[off], facing[kept_free]])
        self.off_tree = cKDTree(self.off)
        self.mesh, self.mask = mesh, mask

    def looks_out(self, p, clear_mm: float) -> np.ndarray:
        n = self.clay.normal(p)
        start = p + .15 * n
        t = C._march(self.clay.field, np.asarray(self.clay.lo, float), float(self.clay.step), np.ascontiguousarray(start),
                     np.ascontiguousarray(n))
        return ~(t < clear_mm)

    def normal(self, p) -> np.ndarray:
        """clay.normal in one reading of the field: settling asks it thousands of times."""
        e = np.vstack([np.eye(3), -np.eye(3)])[:, None] * self.clay.step
        d = self.clay.distance(p + e)
        return C._unit((d[:3] - d[3:]).T)

    def deep(self, p) -> np.ndarray:
        """mm to the nearest skin. The clay's own numbers fall short of it, by a third after ironing."""
        return self.all.all_tree.query(p)[0]

    def drop(self, p, steps: int = 3) -> np.ndarray:
        """The nearest places on the skin."""
        for _ in range(steps):
            p = p - self.clay.distance(p)[:, None] * self.normal(p)
        return p

    def edge(self, p, reach: float = 1.5) -> tuple[np.ndarray, np.ndarray]:
        """(mm to the outline, negative outside it; the direction away from it) at places on the skin."""
        d, i = self._outside(p, 6, reach)
        hidden = np.isinf(d).all(1)                 # nothing, or only the far side of a thin wall: look past that
        if hidden.any():
            far, at = self._outside(p[hidden], 400, reach)
            best = far.argsort(1)[:, :6]
            d[hidden], i[hidden] = np.take_along_axis(far, best, 1), np.take_along_axis(at, best, 1)
        k = d.argmin(1)
        row = np.arange(len(p))
        d = np.minimum(d[row, k], reach)
        inside, back = d > .06, self.all.tree.query(p)
        d = np.where(inside, d, -back[0])
        away = np.where(inside[:, None], p - self.off[i[row, k]], self.all.rpts[back[1]] - p)
        return d, C._unit(away)

    def _outside(self, p, count: int, reach: float) -> tuple[np.ndarray, np.ndarray]:
        """(mm, which) of the nearest `count` places outside the outline; inf where that one faces away."""
        d, i = self.off_tree.query(p, k=count, distance_upper_bound=reach)
        i = np.minimum(i, len(self.off) - 1)
        return np.where(np.einsum('ijk,ik->ij', self.off_n[i], self.normal(p)) > 0, d, np.inf), i

    def side(self, p) -> np.ndarray:
        """mm from the mirror plane, negative on the half that is worked on."""
        return p @ np.asarray(self.mirror.normal) - self.mirror.offset


# ---------------------------------------------------------------- laying and settling

@dataclass
class _Bed:
    """The stones of the half that is worked on (all of them without a mirror)."""
    p: np.ndarray
    d: np.ndarray
    field: np.ndarray        # which field each belongs to
    mid: np.ndarray          # sits on the mirror plane
    home: np.ndarray
    gives: np.ndarray        # mm that a stone read off the photo (clicked, or in a row) yields to fillers; inf: a filler
    material: np.ndarray

    @property
    def seen(self) -> np.ndarray:
        return np.isfinite(self.gives)

    def __len__(self) -> int:
        return len(self.d)

    def keep(self, mask) -> _Bed:
        return _Bed(*(getattr(self, f.name)[mask] for f in dataclass_fields(self)))

    def add(self, more: _Bed) -> _Bed:
        return _Bed(*(np.concatenate([getattr(self, f.name), getattr(more, f.name)]) for f in dataclass_fields(self)))


def _stones(p, d, field: int, mid, gives: float, material) -> _Bed:
    """New stones of one field. material: one name, or one per stone."""
    k = len(p)
    return _Bed(np.array(p, float), np.array(d, float), np.full(k, field), np.array(mid, bool), np.array(p, float),
                np.full(k, float(gives)), np.array(np.broadcast_to(np.array(material, object), k)))


def _whole(skin: _Skin, p, d, mid) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Both halves: places, sizes, and which stone of the half each one is."""
    own = np.arange(len(d))
    if skin.mirror is None:
        return p, d, own
    pair = ~mid
    image = symmetry.reflect(p[pair], skin.mirror.normal, skin.mirror.offset)
    return np.vstack([p, image]), np.append(d, d[pair]), np.append(own, own[pair])


def _march_line(line: C.Line, pitch: float) -> np.ndarray:
    """Places `pitch` apart along a line, centred on it."""
    s = line.at_mm
    n = int(s[-1] / pitch)
    at = (s[-1] - n * pitch) / 2 + pitch * np.arange(n + (0 if line.closed else 1))
    return np.stack([np.interp(at, s, line.points[:, k]) for k in range(3)], 1)


def _row_size(field: Field, gap_mm: float) -> float:
    """One size for all rows: the largest that leaves the gap between two lines too. Larger stones would push the rows out
    of line."""
    apart = [cKDTree(b.points).query(a.points)[0].min() for a in field.lines for b in field.lines if a is not b]
    fit = [s for s in field.sizes if s + gap_mm <= min(apart, default=np.inf) + .01]
    return max(fit) if fit else min(field.sizes)


def _lay(field: Field, region: surface_pave.SurfaceRegion, gap_mm: float) -> tuple[np.ndarray, np.ndarray]:
    """Places and sizes as the photo shows them, before settling."""
    size = max(field.sizes) if field.lay == 'centres' else field.sizes[0]
    if field.lay == 'centres':
        seen = np.asarray(field.seen_mm, float)
        table = np.array(sorted(field.sizes))
        return np.asarray(field.at, float), table[np.abs(seen[:, None] - table).argmin(1)]
    if field.lay == 'rows':
        size = _row_size(field, gap_mm)
        p = np.vstack([_march_line(line, size + gap_mm) for line in field.lines])
        return p, np.full(len(p), size)
    p = surface_pave.hex_pack(region, size + gap_mm, size / 2 + EDGE_MM, seed_dir=field.along)[0]
    return p, np.full(len(p), size)


def _on_half(skin: _Skin, p, d) -> tuple[np.ndarray, np.ndarray]:
    """Places brought to the half that is worked on, those near the plane on to it: (places, on the plane)."""
    if skin.mirror is None:
        return p, np.zeros(len(p), bool)
    n = np.asarray(skin.mirror.normal)
    s = skin.side(p)
    p = p - np.where(s > 0, 2 * s, 0)[:, None] * n
    s = -np.abs(s)
    mid = s > -.3 * d
    return p - np.where(mid, s, 0)[:, None] * n, mid


def _bed(skin: _Skin, fields) -> _Bed:
    bed = _stones(np.zeros((0, 3)), [], 0, [], np.inf, 'diamond')
    for k, field in enumerate(fields):
        p, d = _lay(field, skin.fields[k], skin.gap)
        if not len(p):
            raise ValueError(f'field {field.name}: no {field.sizes[0]} mm stone fits inside its outline with {EDGE_MM} mm to '
                             'the edge: take a smaller size or a wider outline')
        off = np.abs(skin.clay.distance(p)) > .5
        if off.any():
            raise ValueError(f'field {field.name}: stones off the skin at {p[off][:5].round(2).tolist()}: pick them on this clay')
        p, mid = _on_half(skin, skin.drop(p), d)
        first = np.ones(len(p), bool)              # a honeycomb laid over both halves comes back twice
        if skin.mirror is not None and field.lay == 'honeycomb':
            for i, j in sorted(cKDTree(p).query_pairs(.6 * field.sizes[0])):
                first[j] &= not first[i]
        material = np.broadcast_to(np.array(field.laid_materials or field.material, object), len(p))
        gives = np.inf if field.lay == 'honeycomb' else field.gives_mm
        bed = bed.add(_stones(p[first], d[first], k, mid[first], gives, material[first]))
    i, j, gap, _ = _neighbours(skin, bed, 0)
    under = np.zeros(len(bed), bool)                    # a honeycomb stone laid on one that was clicked
    under[i[~bed.seen[i] & bed.seen[j] & (gap < -SQUEEZE_MM)]] = True
    return bed.keep(~under)


def _over_outline(skin: _Skin, bed: _Bed) -> list[dict]:
    """Clicked stones that do not keep EDGE_MM to the outline where they were clicked. They are pushed inwards, and the stones
    behind them may lose their place for it: [{at, size, over_mm}]."""
    over = bed.d / 2 + EDGE_MM - skin.edge(bed.p)[0]
    return [{'at': bed.p[k].round(2).tolist(), 'size': float(bed.d[k]), 'over_mm': round(float(over[k]), 2)}
            for k in np.flatnonzero(bed.seen & (over > .05))]


def _gaps(p, n, d, i, j) -> tuple[np.ndarray, np.ndarray]:
    """Girdle to girdle along the line between two stones, each tilted with the skin: (mm, unit vector from i to j)."""
    c = p[j] - p[i]
    long = np.linalg.norm(c, axis=1)
    u = c / np.maximum(long, 1e-9)[:, None]
    half = [d[k] / 2 * np.sqrt(np.clip(1 - np.einsum('ij,ij->i', u, n[k]) ** 2, 0, 1)) for k in (i, j)]
    return long - half[0] - half[1], u


def _neighbours(skin: _Skin, bed: _Bed, within: float):
    """Pairs (stone of the half, any stone) nearer than `within`: owners, gaps and directions."""
    p, d, own = _whole(skin, bed.p, bed.d, bed.mid)
    n = skin.normal(p)
    pairs = cKDTree(p).query_pairs(float(d.max()) + within, output_type='ndarray') if len(p) > 1 else np.zeros((0, 2), int)
    i, j = np.vstack([pairs, pairs[:, ::-1]]).T
    use = (i < len(bed)) & (np.einsum('ij,ij->i', n[i], n[j]) > 0)
    i, j = i[use], j[use]
    gap, u = _gaps(p, n, d, i, j)
    near = gap < within
    return i[near], own[j[near]], gap[near], u[near]


def _share(bed: _Bed, p, i, j) -> np.ndarray:
    """Of the way two stones move apart, what i takes: a stone read off the photo yields little to one that was not."""
    yields = np.where(np.linalg.norm(p - bed.home, axis=1) < bed.gives, SEEN_YIELDS, 0.0)
    return np.where(bed.seen[i] == bed.seen[j], .5, np.where(bed.seen[i], yields[i], 1 - yields[j]))


def _settle(skin: _Skin, bed: _Bed, moves=None) -> _Bed:
    """Every stone pushed off its neighbours and off the outline until all have room, and else left where it was seen.
    moves: which stones may move (None: all)."""
    p = bed.p.copy()
    n = None if skin.mirror is None else np.asarray(skin.mirror.normal)
    for _ in range(SETTLE_ROUNDS if moves is None else SETTLE_ROUNDS // 3):
        i, j, gap, u = _neighbours(skin, replace(bed, p=p), skin.gap + .02)
        push = np.zeros_like(p)
        share = _share(bed, p, i, j)
        np.add.at(push, i, -.9 * share[:, None] * np.maximum(skin.gap + .003 - gap, 0)[:, None] * u)
        room, away = skin.edge(p)
        push += np.maximum(bed.d / 2 + EDGE_MM - room, 0)[:, None] * .6 * away
        if moves is not None:
            push[~moves] = 0
        if np.abs(push).max(initial=0) < 3e-3:
            break
        if n is not None:
            push[bed.mid] -= (push[bed.mid] @ n)[:, None] * n
        p = skin.drop(p + push, 1)
        if n is not None:
            p[bed.mid] -= skin.side(p[bed.mid])[:, None] * n
    return replace(bed, p=p)


def _first_exit(clay: C.Clay, start, ways) -> tuple[np.ndarray, np.ndarray]:
    """From places in the metal along directions: (mm to the first air, looked for up to twice BEHIND_MM, and where)."""
    t = np.arange(.03, 2 * BEHIND_MM, .02)
    air = clay.distance(start[..., None, :] + t[:, None] * ways[..., None, :]) > 0
    mm = np.where(air.any(-1), t[air.argmax(-1)], t[-1])
    return mm, start + mm[..., None] * ways


def _overhang(skin: _Skin, bed: _Bed) -> np.ndarray:
    """mm of metal that a seat lacks beside it, 45 degrees down and outwards: over an edge, a lip or a crease of the form.
    A way that comes out at the back is not beside (`_keep_off_thin`)."""
    n = skin.normal(bed.p)
    u = C._unit(np.cross(n, np.where(np.abs(n[:, :1]) < .9, [[1., 0, 0]], [[0, 1., 0]])))
    a = np.linspace(0, 2 * np.pi, RIM, endpoint=False)[:, None]
    out = np.cos(a) * u[:, None] + np.sin(a) * np.cross(n, u)[:, None]
    under = np.array([seats.girdle_level('round', float(d)) for d in bed.d]) + SEAT_UNDER_MM
    rim = (bed.p - under[:, None] * n)[:, None] + bed.d[:, None, None] / 2 * out
    mm, where = _first_exit(skin.clay, rim, C._unit(out - n[:, None]))
    back = np.einsum('ijk,ik->ij', skin.normal(where.reshape(-1, 3)).reshape(where.shape), n) < -.5
    back &= mm > .05                                    # a rim that is in the air already hangs over
    return np.maximum(BEHIND_MM - np.where(back, BEHIND_MM, mm), 0).max(1)


def _crowding(skin: _Skin, bed: _Bed) -> np.ndarray:
    """Per stone: mm that it lacks to its nearest neighbour, to the outline or in the metal beside it (0: it has room).
    Between a stone read off the photo and another, the other lacks it."""
    lack = np.maximum(np.maximum(bed.d / 2 + EDGE_MM - .05 - skin.edge(bed.p)[0], 0), _overhang(skin, bed))
    i, j, gap, _ = _neighbours(skin, bed, skin.gap)
    np.maximum.at(lack, i, np.where(bed.seen[i] & ~bed.seen[j], 0, skin.least_gap - gap))
    return np.where(lack > 1e-3, lack, 0)


def _thin_out(skin: _Skin, bed: _Bed, fields) -> _Bed:
    """Settled, and where stones still crowd each other the worst one takes the next smaller size of its field, or goes. A
    stone that may move less than the neighbour it lacks room beside (an eye among its coat) stays: the neighbour pays."""
    for _ in range(3 * len(bed) + 1):
        bed = _settle(skin, bed)
        lack = _crowding(skin, bed)
        if not lack.any():
            return bed
        # the worst of each cluster at once: stones further apart than 3 mm do not feel each other
        order, chosen = np.argsort(-lack), []
        for k in order[:np.count_nonzero(lack)]:
            if all(np.linalg.norm(bed.p[k] - bed.p[c]) > 3 for c in chosen):
                chosen.append(k)
        keep = np.ones(len(bed), bool)
        i, j, _, _ = _neighbours(skin, bed, skin.least_gap)
        for k in chosen:
            by = [m for m in j[i == k] if bed.gives[m] > bed.gives[k]]
            if by:
                k = max(by, key=lambda m: (bed.gives[m], bed.d[m]))
            smaller = [s for s in fields[bed.field[k]].sizes if s < bed.d[k]]
            if not smaller:
                keep[k] = False
            else:
                bed.d[k] = max(smaller)
        bed = bed.keep(keep)
    raise RuntimeError('stones did not settle')


def _lay_as_clicked(skin: _Skin, first: _Bed, fields) -> _Bed:
    """`_thin_out`, but clicked stones read wider than their places allow take the next size down before any of them is
    pushed further than it gives, or dropped. Of two that crowd each other the one that gives less keeps its size."""
    clicked = np.array([fields[k].lay == 'centres' for k in first.field], bool)
    d = first.d.copy()
    while True:
        bed = _thin_out(skin, replace(first, d=d.copy()), fields)
        kept = cKDTree(bed.home).query(first.home)[0] < 1e-6 if len(bed) else np.zeros(len(first), bool)
        drift = np.linalg.norm(bed.p - bed.home, axis=1) > bed.gives
        bad = set(first.field[clicked & ~kept]) | {bed.field[k] for k in np.flatnonzero(drift) if fields[bed.field[k]].lay == 'centres'}
        if not bad:
            return bed
        seen = replace(first, d=d)
        i, j, _, _ = _neighbours(skin, seen, skin.least_gap)
        tight = set(i[seen.gives[i] >= seen.gives[j]]) | set(np.flatnonzero(seen.d / 2 + EDGE_MM - skin.edge(seen.p)[0] > .05))
        smaller = d.copy()
        for k in tight:
            if clicked[k] and first.field[k] in bad:
                smaller[k] = max((s for s in fields[first.field[k]].sizes if s < d[k]), default=d[k])
        if (smaller == d).all():
            return bed
        d = smaller


def _against_clicks(fields, first: _Bed, bed: _Bed, laid: _Seats) -> tuple[list[str], list[dict]]:
    """Each clicked stone against what was set: (problems: not set, or further from its click than its field gives;
    stones set smaller than seen: [{at, field, size, now}])."""
    still = cKDTree(laid.p).query(bed.p)[0] < 1e-6
    problems, resized = [], []
    for home, size, k in zip(first.home, first.d, first.field):
        field = fields[k]
        if field.lay != 'centres':
            continue
        here = f'field {field.name}: the clicked {size} mm stone at {home.round(2).tolist()}'
        match = np.flatnonzero(still & (bed.field == k) & (np.linalg.norm(bed.home - home, axis=1) < 1e-6))
        if not len(match):
            problems.append(f'{here} is not set (see left_out_* in the report): trace the outline round the stones\' girdles, '
                            'thicken the metal or give smaller sizes')
            continue
        m = match[0]
        moved = float(np.linalg.norm(bed.p[m] - home))
        if moved > field.gives_mm + .005:
            problems.append(f'{here} is {moved:.2f} mm from its click, {field.gives_mm} allowed: give smaller sizes')
        if bed.d[m] < size:
            resized.append({'at': home.round(2).tolist(), 'field': field.name, 'size': float(size), 'now': float(bed.d[m])})
    return problems, resized


def _added(skin: _Skin, fields, first: _Bed, bed: _Bed, laid: _Seats) -> list[dict]:
    """Every stone set that was not clicked on the photo: [{at, size, field, why}]."""
    whole, _, own = _whole(skin, bed.p, bed.d, bed.mid)
    lay = {'rows': 'placed along a traced row', 'honeycomb': 'laid by the honeycomb'}
    out = []
    for p, d, i in zip(laid.p, laid.d, cKDTree(whole).query(laid.p)[1]):
        k = own[i]
        field = fields[bed.field[k]]
        if cKDTree(first.home).query(bed.home[k])[0] > 1e-6:
            why = 'filler in an open place'
        elif i >= len(bed):
            why = 'mirror of a stone on the seen half'
        elif field.lay in lay:
            why = lay[field.lay]
        else:
            continue
        out.append({'at': p.round(2).tolist(), 'size': float(d), 'field': field.name, 'why': why})
    return out


def _open_places(skin: _Skin, field: Field, region, size: float) -> tuple[np.ndarray, np.ndarray]:
    """Places of a field where a stone of this size keeps off the outline: (places, on the mirror plane)."""
    q = region.rpts[::max(1, len(region.rpts) // 30_000)]
    q, mid = _on_half(skin, skin.drop(q), np.full(len(q), size))
    ok = skin.edge(q)[0] >= size / 2 + EDGE_MM - SQUEEZE_MM / 2
    if skin.mirror is not None:
        ok &= mid | (-2 * skin.side(q) >= size + skin.gap - SQUEEZE_MM)
    return q[ok], mid[ok]


def _squeeze_in(skin: _Skin, bed: _Bed, one: _Bed) -> _Bed:
    """The bed with one stone more, its neighbours moved over; the bed as it was where they cannot make room."""
    more = bed.add(one)
    far = np.linalg.norm(more.p - one.p, axis=1)
    near = far < SETTLE_REACH_MM + 2 * more.d.max()
    trial = _settle(skin, more.keep(near), far[near] < SETTLE_REACH_MM)
    before, after = (np.linalg.norm(x - trial.home, axis=1) for x in (more.p[near], trial.p))
    pushed_off = trial.seen & (after > np.maximum(before, trial.gives) + .01)
    if _crowding(skin, trial).any() or pushed_off.any():
        return bed
    more.p[near] = trial.p
    return more


def _fill(skin: _Skin, bed: _Bed, fields) -> _Bed:
    """Fillers in the open places, largest size and widest place first. The neighbours move over for one; where they cannot,
    it stays out."""
    for size in sorted({s for f in fields for s in f.sizes}, reverse=True):
        for k, field in enumerate(fields):
            q, mid = _open_places(skin, field, skin.fields[k], size) if size in field.sizes else (np.zeros((0, 3)), None)
            while len(q):
                p, d, _ = _whole(skin, bed.p, bed.d, bed.mid)
                far, at = cKDTree(p).query(q, k=min(4, len(p)))
                slack = (far.reshape(len(q), -1) - d[at].reshape(len(q), -1) / 2).min(1) - skin.gap - size / 2
                fits = slack >= -SQUEEZE_MM
                q, mid, slack = q[fits], mid[fits], slack[fits]
                if not len(q):
                    break
                best = int(slack.argmax())
                bed = _squeeze_in(skin, bed, _stones(q[best:best + 1], [size], k, mid[best:best + 1], np.inf, field.material))
                away = np.linalg.norm(q - q[best], axis=1) > .3
                q, mid = q[away], mid[away]
    return bed


# ---------------------------------------------------------------- seats

@dataclass(frozen=True)
class _Seats:
    p: np.ndarray            # on the skin, over the middle of each stone
    n: np.ndarray
    d: np.ndarray
    field: np.ndarray
    material: np.ndarray

    @property
    def under(self) -> np.ndarray:
        return np.array([seats.girdle_level('round', float(d)) + SEAT_UNDER_MM for d in self.d])

    @property
    def frames(self) -> list:
        return [seats.frame_at(q, n) for q, n in zip(self.p - self.under[:, None] * self.n, self.n)]

    def keep(self, mask) -> _Seats:
        return _Seats(self.p[mask], self.n[mask], self.d[mask], self.field[mask], self.material[mask])


def _seats(skin: _Skin, bed: _Bed, normal_mm: float | None = None) -> _Seats:
    """Both halves, each seat square to the skin over about one stone's width, the outline's far side included."""
    n = np.array([skin.around.normal_at(p, normal_mm or max(1.0, d), h) for p, d, h in zip(bed.p, bed.d, skin.clay.normal(bed.p))])
    if skin.mirror is not None:
        m = np.asarray(skin.mirror.normal)
        n[bed.mid] = C._unit(n[bed.mid] - (n[bed.mid] @ m)[:, None] * m)
    p, d, own = _whole(skin, bed.p, bed.d, bed.mid)
    n = n[own]
    if skin.mirror is not None:
        n[len(bed):] = symmetry.reflect(n[len(bed):], m, 0)
    return _Seats(p, n, d, bed.field[own], bed.material[own])


def _set_stones(laid: _Seats) -> list[export.Stone]:
    """The stones as they are delivered."""
    return [export.Stone('round', (float(d),), tuple(p - SEAT_UNDER_MM * n), tuple(n), 'pave', material=str(m))
            for p, n, d, m in zip(laid.p, laid.n, laid.d, laid.material)]


def _opened(skin: _Skin, bed: _Bed, normal_mm: float | None) -> tuple[_Bed, list[tuple[int, int]]]:
    """Stones nudged apart until the finished ones, sunk and square to their seats, all keep stone_gap.FLOOR_MM: (bed, pairs
    of the half that still do not)."""
    m = None if skin.mirror is None else np.asarray(skin.mirror.normal)
    for turn in range(OPEN_ROUNDS + 1):
        laid = _seats(skin, bed, normal_mm)
        own = _whole(skin, bed.p, bed.d, bed.mid)[2]
        close = stone_gap.close_pairs(_set_stones(laid), stone_gap.FLOOR_MM + stone_gap.SLACK_MM)
        close = [c for c in close if min(c.i, c.j) < len(bed)]              # both on the far half: the image of another pair
        if not close or turn == OPEN_ROUNDS:
            return bed, [(int(own[c.i]), int(own[c.j])) for c in close]
        i, j = np.array([(a, b) for c in close for a, b in ((c.i, c.j), (c.j, c.i)) if a < len(bed)]).T
        lack = np.array([stone_gap.FLOOR_MM + OPEN_OVER_MM - c.gap for c in close for a in (c.i, c.j) if a < len(bed)])
        push = np.zeros_like(bed.p)
        np.add.at(push, i, (_share(bed, bed.p, i, own[j]) * lack)[:, None] * C._unit(laid.p[i] - laid.p[j]))
        room, away = skin.edge(bed.p)
        push += np.maximum(bed.d / 2 + EDGE_MM - .05 - room, 0)[:, None] * .6 * away
        if m is not None:
            push[bed.mid] -= (push[bed.mid] @ m)[:, None] * m
        p = skin.drop(bed.p + push, 1)
        if m is not None:
            p[bed.mid] -= skin.side(p[bed.mid])[:, None] * m
        bed = replace(bed, p=p)


def _open_gaps(skin: _Skin, bed: _Bed, fields, normal_mm: float | None = None) -> tuple[_Bed, list[dict]]:
    """`_settle` reads flat girdles on the skin; seats are squared to a wider piece of it and sunk, which takes up to 0.02 mm
    of a gap on a tight curve. Here the finished stones are measured as the sign-off does. Where nudging does not
    open a pair, the one not read off the photo, else the larger, takes the next size of its field, or goes: (bed, [{at, field,
    size, now}]; now 0: left out)."""
    changed = {}
    while True:
        bed, close = _opened(skin, bed, normal_mm)
        if not close:
            return bed, list(changed.values())
        k = max(close[0], key=lambda s: (bed.gives[s], bed.d[s]))
        name, sizes = fields[bed.field[k]].name, fields[bed.field[k]].sizes
        note = changed.setdefault(tuple(bed.home[k]), {'at': bed.p[k].round(2).tolist(), 'field': name, 'size': float(bed.d[k])})
        bed.d[k] = note['now'] = float(max((s for s in sizes if s < bed.d[k]), default=0))
        bed = bed.keep(bed.d > 0)


def _ring(frame, radius: float, count: int) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, count, endpoint=False)
    return frame[:3, 3] + radius * (np.cos(a)[:, None] * frame[:3, 0] + np.sin(a)[:, None] * frame[:3, 1])


def _behind(clay: C.Clay, laid: _Seats) -> np.ndarray:
    """mm of metal straight down from each seat's rim, where it is least. A rim that stands in the air has none."""
    rims = np.array([_ring(f, d / 2, RIM) for f, d in zip(laid.frames, laid.d)])
    mm = _first_exit(clay, rims, np.broadcast_to(-laid.n[:, None], rims.shape))[0]
    return np.where(clay.distance(rims.reshape(-1, 3)).reshape(mm.shape) > 0, 0, mm).min(1)


def _keep_off_thin(skin: _Skin, bed: _Bed, fields, normal_mm: float | None = None) -> tuple[_Bed, list[dict]]:
    """Stones with too little metal behind them take a smaller size of their field, or go: (bed, [{at, field, behind_mm,
    size, now}]; now 0: left out). Where that takes a whole field its metal is too thin: ValueError."""
    changed = {}
    while len(bed):
        own = _whole(skin, bed.p, bed.d, bed.mid)[2]
        behind = np.full(len(bed), np.inf)
        np.minimum.at(behind, own, _behind(skin.clay, _seats(skin, bed, normal_mm)))
        thin = np.flatnonzero(behind < BEHIND_MM)
        if not len(thin):
            break
        for k in thin:
            smaller = [s for s in fields[bed.field[k]].sizes if s < bed.d[k]]
            note = changed.setdefault(tuple(bed.home[k]), {'at': bed.p[k].round(2).tolist(), 'field': fields[bed.field[k]].name,
                                                          'behind_mm': round(float(behind[k]), 2), 'size': float(bed.d[k])})
            note['now'] = float(max(smaller, default=0))
            bed.d[k] = note['now']
        bed = bed.keep(bed.d > 0)
    notes = list(changed.values())
    for k, field in enumerate(fields):
        gone = [c for c in notes if c['field'] == field.name and not c['now']]
        if gone and not (bed.field == k).any():
            where = '; '.join(f'{c["behind_mm"]:.2f} mm at {c["at"]}' for c in gone[:12])
            raise ValueError(f'field {field.name}: every seat leaves under {BEHIND_MM} mm of metal behind it ({where}). Make the '
                             'metal thicker there (pave.thicken, before the lines are carved) or take smaller stones')
    return bed, notes


def _hole_depths(skin: _Skin, laid: _Seats) -> tuple[np.ndarray, np.ndarray]:
    """How deep each hole goes under its seat, and whether it comes out at the back. Open where the way out keeps
    HOLE_WALL_MM to every other hole and skin; else blind, with room for the culet."""
    clay, frames = skin.clay, laid.frames
    r = seats.RULES['hole_ratio'] * laid.d / 2
    rim = seats.RULES['cone_rim_ratio'] * laid.d / 2
    blind = rim * math.tan(math.radians(seats.GEM['pavilion_deg'])) + CULET_ROOM_MM
    t = np.arange(0, HOLE_MAX_MM + .3, .05)
    axis = [f[:3, 3] - t[:, None] * f[:3, 2] for f in frames]
    depth, through = blind.copy(), np.zeros(len(r), bool)
    middle = np.array([f[:3, 3] for f in frames])
    near = cKDTree(middle).query_ball_point(middle, 2 * HOLE_MAX_MM)

    def leaves(k) -> float | None:
        far = clay.distance(axis[k])
        out = np.flatnonzero(far[4:] > 0)
        if not len(out):
            return None
        end = int(out[0]) + 4
        way = axis[k][end]
        square = float(clay.normal(way[None])[0] @ -frames[k][:3, 2])
        before = t[end] - t[:end] > (r[k] + HOLE_WALL_MM) / .7
        inside = (t[:end] > r[k] + HOLE_WALL_MM) & before
        seen = skin.edge(way[None])[0][0] > -.3
        if square < .7 or seen or t[end] > HOLE_MAX_MM or (skin.deep(axis[k][:end][inside]) < r[k] + HOLE_WALL_MM).any():
            return None
        return float(t[end]) + .5 * r[k] + .1

    ends = [leaves(k) for k in range(len(r))]
    for k in sorted((k for k in range(len(r)) if ends[k] is not None), key=lambda k: ends[k]):
        mine = axis[k][t <= ends[k]]
        clear = all(cKDTree(axis[j][t <= depth[j]]).query(mine)[0].min() >= r[k] + r[j] + HOLE_WALL_MM - .01
                    for j in near[k] if j != k)
        if clear:
            depth[k], through[k] = ends[k], True
    return np.ceil(depth * 20) / 20, through


def _cutters(laid: _Seats, depth, clearance: float = 1.0) -> list:
    """clearance: mm cut free over the seat's floor; 0 cuts only the cone and the hole."""
    cuts = [seats._cached('seat_cutter', float(d), round(float(h), 2), seats.RULES['hole_ratio'], clearance,
                          seats.RULES['cone_half_angle_deg'], tess=seats.MELEE_TESS) for d, h in zip(laid.d, depth)]
    # these stones sit under the plane, unlike a seat_only seat's: the record says so (bench.gem_fit)
    return [seats.place(seats.tag_seat(c, 'pave', 'round', float(d), float(d)), f)
            for c, d, f in zip(cuts, laid.d, laid.frames)]


# ---------------------------------------------------------------- beads

@dataclass(frozen=True)
class _Beads:
    p: np.ndarray            # on the skin
    n: np.ndarray
    size: np.ndarray
    stone: np.ndarray        # the size of the stones each holds: sets its height


def _most_hold(stone_mm):
    """mm that a bead may reach over the girdle of a stone of this size."""
    return np.minimum(HOLD_MM[1], HOLD_SHARE * np.asarray(stone_mm))


def _bead_places(skin: _Skin, laid: _Seats) -> tuple[np.ndarray, np.ndarray]:
    """Where a bead could stand: (places, diameters). Round every stone at holding distance, and between every three."""
    tree = cKDTree(laid.p)
    spots, sizes = [], []
    for bead in BEAD_SIZES:
        for f, d, p in zip(laid.frames, laid.d, laid.p):
            for hold in (HOLD_MM[0], _most_hold(d)):
                r = d / 2 + bead / 2 - hold - (.003 if hold == HOLD_MM[0] else -.003)
                spots.append(_ring(f, r, 40) + p - f[:3, 3])
        near = [set(x) for x in tree.query_ball_point(laid.p, 2.0)]
        three = [(i, j, k) for i in range(len(near)) for j in near[i] if j > i for k in near[i] & near[j] if k > j]
        if three:
            w = 1 / laid.d[np.array(three)]
            spots.append((laid.p[np.array(three)] * w[..., None]).sum(1) / w.sum(1)[:, None])
        sizes.append(np.full(sum(map(len, spots)) - sum(map(len, sizes)), bead))
    p, size = np.vstack(spots), np.concatenate(sizes)
    ok = np.abs(skin.clay.distance(p)) < .3
    p, size = skin.drop(p[ok]), size[ok]
    ok = skin.edge(p)[0] > .1
    return p[ok], size[ok]


def _reach(laid: _Seats, p, n, size) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per place and near stone: the stone, mm the bead reaches over its girdle, and its direction round the stone."""
    m = min(10, len(laid.p))
    _, at = cKDTree(laid.p).query(p, k=m)
    at = at.reshape(len(p), m)
    N = laid.n[at]
    rel = p[:, None] - laid.p[at]
    lean = np.maximum(np.einsum('ijk,ik->ij', N, n), .5)
    rel = rel - (np.einsum('ijk,ijk->ij', rel, N) / lean)[..., None] * n[:, None]      # the bead's axis at girdle height
    aside = rel - np.einsum('ijk,ijk->ij', rel, N)[..., None] * N
    frames = np.array(laid.frames)[at]
    turn = np.arctan2(np.einsum('ijk,ijk->ij', aside, frames[..., :3, 1]), np.einsum('ijk,ijk->ij', aside, frames[..., :3, 0]))
    return at, laid.d[at] / 2 + size[:, None] / 2 - np.linalg.norm(aside, axis=2), turn


def _pin(stone_mm: float, over_mm: float | None) -> tuple[float, float]:
    """A bead beside a stone of this size: (mm its foot's plane lies under the skin, its height over that plane). A low bead
    on a small stone is no shorter than the shortest pin: its foot goes deeper, so its top stands where it was asked to."""
    under = seats.girdle_level('round', float(stone_mm)) + SEAT_UNDER_MM
    if over_mm is None:
        return under, round(seats.pave_bead_height(float(stone_mm)), 2)
    high = round(max(under + over_mm, seats.RULES['bead_height_min']), 2)
    return high - over_mm, high


def _covers(laid: _Seats, p, n, size, stone, at, over_mm: float | None) -> np.ndarray:
    """Per bead and near stone (`at`, of _reach): does the pin itself stand over the girdle? A low bead beside a stone that
    leans away from it ends under that girdle, and one on the far side of a thin wall is nowhere near."""
    under, high = np.array([_pin(d, over_mm) for d in stone]).T
    N, d = laid.n[at], laid.d[at]
    to = p[:, None] - laid.p[at]
    aside = C._unit((to - np.einsum('ijk,ijk->ij', to, N)[..., None] * N).reshape(-1, 3)).reshape(to.shape)
    place = laid.p[at] + (OVER_GIRDLE_MM - SEAT_UNDER_MM) * N + (d / 2 - .03)[..., None] * aside
    rel = place - p[:, None]
    up = np.einsum('ijk,ik->ij', rel, n)
    wide = np.linalg.norm(rel - up[..., None] * n[:, None], axis=2)
    r = size[:, None] / 2
    into_dome = np.maximum(up + under[:, None] - (high[:, None] - r), 0)
    return (np.hypot(wide, into_dome) < r - .005) & (up > -under[:, None] - seats.RULES['bead_embed'])


def _bead_options(skin: _Skin, laid: _Seats, over_mm: float | None) -> tuple:
    """Places where a bead may stand: (p, normal, size, stone it is sized for, near stones, its direction round them,
    which of them it holds)."""
    p, size = _bead_places(skin, laid)
    n = skin.clay.normal(p)
    at, over, turn = _reach(laid, p, n, size)
    fit = (over <= _most_hold(laid.d[at])).all(1)
    p, n, size, at, over, turn = p[fit], n[fit], size[fit], at[fit], over[fit], turn[fit]
    holds = over >= HOLD_MM[0]
    big = np.where(holds, laid.d[at], laid.d[at[:, :1]]).max(1)
    holds &= _covers(laid, p, n, size, big, at, over_mm)
    return p, n, size, big, at, turn, holds


def _bead_plan(skin: _Skin, laid: _Seats, small: bool = False, over_mm: float | None = None,
               first=None, options=None) -> tuple[_Beads, np.ndarray, np.ndarray]:
    """Shared beads, those first that hold the most stones: (beads, held beads per stone, well apart round it, the places
    taken). small: the smallest size wherever it holds as many. first: per stone, how much a bead that holds it is worth
    (1 each)."""
    first = np.ones(len(laid.d)) if first is None else first
    p, n, size, big, at, turn, holds = options or _bead_options(skin, laid, over_mm)
    held = [[] for _ in laid.d]
    free, chosen = np.ones(len(p), bool), []
    use = np.where(holds, first[at], 0.0)               # what a bead adds: `first` for each stone that still needs it there
    for _ in range(BEADS * len(laid.d)):
        # between equals the bead that sits deepest between its stones, so the next ones keep room
        worth = np.where(free, use.sum(1) + .02 * holds.sum(1) - (2 if small else .1) * size, -1)
        best = int(worth.argmax()) if len(worth) else -1
        if best < 0 or worth[best] <= -1 or use[best].sum() < .5:
            break
        chosen.append(best)
        apart = np.linalg.norm(p - p[best], axis=1)
        mean = (size + size[best]) / 2
        free &= _beside(apart, mean)
        for s in at[best][holds[best]]:
            held[s].append(turn[best][at[best] == s][0])
            mine = at == s
            past = np.abs(np.angle(np.exp(1j * (turn[mine][:, None] - np.array(held[s])[None])))).min(1)
            enough = _apart(held[s]) >= BEADS and not _one_sided(held[s])
            use[mine] = np.where(holds[mine] & (past > BEAD_TURN) & (not enough), first[s] * np.minimum(past / (2 * np.pi / 3), 1), 0)
    c = np.array(chosen, int)
    # a stone open over more than the gate's share of its round is short, however many beads stand on the other side
    count = [min(_apart(h), BEADS - 1) if _one_sided(h) else _apart(h) for h in held]
    return _Beads(p[c], n[c], size[c], big[c]), np.array(count), c


def _beside(apart, mean):
    """Can two beads of mean diameter `mean` stand this far apart: run into one grain, or keep a crevice."""
    return ((apart <= FUSED * mean) & (apart > .4 * mean)) | (apart >= mean + CREVICE_MM + .02)


def _assigned(options: tuple, laid: _Seats, taken: np.ndarray, short: np.ndarray) -> tuple[_Beads | None, np.ndarray]:
    """The beads round the short stones chosen again, exactly (bead_choice); every other bead stands. None: some stone
    there still cannot be held, with the second result saying which."""
    p, n, size, big, at, turn, holds = options
    wanted = stuck = short
    for widen in range(3):  # the short stones' own beads first, then their neighbours' too, then the whole field
        freed = taken[(holds[taken] & wanted[at[taken]]).any(1)]
        fixed = np.setdiff1d(taken, freed)
        mine = wanted.copy()
        mine[at[freed][holds[freed]]] = True
        open_ = (holds & mine[at]).any(1)
        for k in fixed:
            open_ &= _beside(np.linalg.norm(p - p[k], axis=1), (size + size[k]) / 2)
        cand = np.flatnonzero(open_)
        if len(cand) > MOST_PLACES:  # a large piece: places a hair apart count as one, then give up widening
            cand = cand[np.unique(np.c_[np.round(p[cand] / THIN_MM), size[cand]], axis=0, return_index=True)[1]]
            if len(cand) > MOST_PLACES:
                break
        pairs = cKDTree(p[cand]).query_pairs(float(size.max()) + CREVICE_MM + .02, output_type='ndarray')
        a, b = cand[pairs[:, 0]], cand[pairs[:, 1]]
        apart = np.linalg.norm(p[a] - p[b], axis=1)
        clash = pairs[~_beside(apart, (size[a] + size[b]) / 2)].tolist()
        stones = np.flatnonzero(mine)
        chosen, dropped = bead_choice.choose(
            [[(i, turn[c][at[c] == s][0]) for i, c in enumerate(cand) if (holds[c] & (at[c] == s)).any()] for s in stones],
            clash, len(cand), [[turn[k][at[k] == s][0] for k in fixed if (holds[k] & (at[k] == s)).any()] for s in stones])
        if not dropped.any():
            c = np.r_[fixed, cand[sorted(chosen)]].astype(int)
            return _Beads(p[c], n[c], size[c], big[c]), dropped
        stuck = np.zeros(len(laid.d), bool)
        stuck[stones[dropped]] = True
        near = cKDTree(laid.p).query_ball_point(laid.p[wanted], 2.0 * float(laid.d.max()))
        wanted = wanted.copy()
        wanted[np.concatenate(near).astype(int)] = True
        if widen == 1:
            wanted[:] = True
    return None, stuck


def _shifted(skin: _Skin, laid: _Seats, stuck: np.ndarray, small: bool, over_mm: float | None) -> tuple | None:
    """What a setter does before giving a stone up: the stuck stones alone move a little, up to NUDGE_SHARE of the pitch,
    every girdle gap kept: (seats, beads) where every stone is then held. Not with a mirror: its image would have to move."""
    if skin.mirror is not None:
        return None
    frames = np.array(laid.frames)
    for share, k in ((s, k) for s in (0.4, 0.7, 1.0) for k in range(SHIFT_WAYS)):  # round each stone, small moves first
        turn = 2 * math.pi * k / SHIFT_WAYS
        way = math.cos(turn) * frames[:, :3, 0] + math.sin(turn) * frames[:, :3, 1]
        far = share * NUDGE_SHARE * (laid.d + GAP_MM) * stuck
        p = np.where(stuck[:, None], skin.drop(laid.p + far[:, None] * way, 1), laid.p)
        new = _Seats(p, laid.n, laid.d, laid.field, laid.material)
        if stone_gap.close_pairs(_set_stones(new), stone_gap.FLOOR_MM):
            continue
        options = _bead_options(skin, new, over_mm)
        beads, count, taken = _bead_plan(skin, new, small, over_mm, None, options)
        if (count < BEADS).any():
            beads = _assigned(options, new, taken, count < BEADS)[0]
        if beads is not None:
            return new, beads
    return None


def _one_sided(turns) -> bool:
    return not turns or quality.max_angular_gap(np.array(turns)) > quality.STONE['hold_gap_deg']


def _apart(turns) -> int:
    """How many of these directions stand BEAD_TURN or more from each other."""
    kept = []
    for t in turns:
        if all(abs(np.angle(np.exp(1j * (t - k)))) >= BEAD_TURN - 1e-6 for k in kept):
            kept.append(t)
    return len(kept)


def _hold_all(skin: _Skin, laid: _Seats, small: bool = False, over_mm: float | None = None) -> tuple[_Seats, _Beads, list]:
    """Beads for every stone. Neighbours that chose first can take the places round a stone, so one that falls short chooses
    earlier in the next plan. A stone that three beads still cannot reach is left out, with its mirror image: (seats, beads,
    places left out)."""
    left_out, first = [], np.ones(len(laid.d))
    while True:
        if not len(laid.d):
            raise ValueError('no stone of these fields can be held by three beads: the outlines are too narrow for these sizes')
        plans, options = [], _bead_options(skin, laid, over_mm)
        for _ in range(PLANS):
            beads, count, taken = _bead_plan(skin, laid, small, over_mm, first, options)
            short = count < BEADS
            if not short.any():
                return laid, beads, left_out
            plans.append((short, taken))
            first = np.where(short, 2 * first, first)
        short, taken = min(plans, key=lambda plan: np.count_nonzero(plan[0]))
        beads, stuck = _assigned(options, laid, taken, short)
        if beads is not None:
            return laid, beads, left_out
        moved = _shifted(skin, laid, stuck, small, over_mm)
        if moved is not None:
            return moved[0], moved[1], left_out
        if skin.mirror is not None:
            image = symmetry.reflect(laid.p[short], skin.mirror.normal, skin.mirror.offset)
            short |= cKDTree(image).query(laid.p)[0] < .05
        left_out += laid.p[short].round(2).tolist()
        laid, first = laid.keep(~short), first[~short]


def _bead_solids(beads: _Beads, over_mm: float | None) -> m3d.Manifold:
    """over_mm: how far the beads stand over the skin; None: seats.pave_bead_height."""
    pins = []
    for p, n, size, d in zip(beads.p, beads.n, beads.size, beads.stone):
        under, high = _pin(d, over_mm)
        pin = seats._cached('bead', float(size), high, seats.RULES['bead_embed'],
                            tess=seats.bead_tess(float(size)))
        pins.append(seats.place(pin, seats.frame_at(p - under * n, n)))
    return m3d.Manifold.batch_boolean(pins, m3d.OpType.Add)


def _grains(skin: _Skin, laid: _Seats, beads: _Beads, edge_mm: float, round_stones: bool = False,
            ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Raised grains for the ground left bare: (places, normals, diameters). Each keeps off the outline by `edge_mm` and
    CREVICE_MM clear of every bead and grain. Between the stones the widest place comes first, clear of every girdle;
    round_stones: the places nearest a girdle come first, ROUND_OVER_MM over it."""
    q = skin.drop(skin.all.rpts[::max(1, len(skin.all.rpts) // 60_000)])
    n = skin.normal(q)
    near, reach, _ = _reach(laid, q, n, np.zeros(len(q)))
    stone = laid.d[np.take_along_axis(near, reach.argmax(1)[:, None], 1)[:, 0]]
    girdle = np.sort(-reach, axis=1)                                         # mm to the girdles, nearest first
    clear = CREVICE_MM + .02
    over = np.minimum(ROUND_OVER_MM, ROUND_OVER_SHARE * stone) if round_stones else 0
    room = np.minimum(girdle[:, 0] + over, skin.edge(q)[0] - edge_mm)
    if not round_stones:
        # the field's outline closes a bare spot in as a girdle does: else the strip along a polished part stays bare
        around = np.sort(np.c_[girdle, skin.edge(q)[0]], axis=1)
        room[(around[:, min(2, around.shape[1] - 1)] > GRAIN_REACH_MM) | (girdle[:, 0] > GRAIN_BESIDE_MM)] = 0
    raised = [(p, s) for p, s in zip(beads.p, beads.size)]
    first = len(raised)
    wide = np.min([room] + [np.linalg.norm(q - p, axis=1) - s / 2 - clear for p, s in raised], axis=0)
    for size in ROUND_SIZES if round_stones else GRAIN_SIZES:
        free = 2 * room >= size
        for p, s in raised:
            free &= _stands_by(np.linalg.norm(q - p, axis=1), (size + s) / 2, round_stones)
        while free.any():
            # round the stones: as near to a girdle as it may; else the widest place first
            best = int(np.where(free, girdle[:, 0] if round_stones else -wide, np.inf).argmin())
            raised.append((q[best], size))
            apart = np.linalg.norm(q - q[best], axis=1)
            wide = np.minimum(wide, apart - size / 2 - clear)
            free &= _stands_by(apart, size, round_stones)
    at = np.array([p for p, _ in raised[first:]]).reshape(-1, 3)
    return at, skin.normal(at) if len(at) else at, np.array([s for _, s in raised[first:]])


def _stands_by(apart, mean, may_touch: bool) -> np.ndarray:
    """Whether a grain may stand this far from another: clear of it for the investment, or grown together with it."""
    ok = apart >= mean + CREVICE_MM + .02
    return ok | ((apart <= FUSED * mean) & (apart >= .55 * mean)) if may_touch else ok


def _grain_solids(p, n, sizes, over_mm: float) -> list:
    """Rooted like a bead: the pin's foot goes RULES['bead_embed'] and more under the skin."""
    high = seats.RULES['bead_height_min']
    return [seats.place(seats._cached('bead', float(g), high, seats.RULES['bead_embed'], tess=seats.bead_tess(float(g))),
                        seats.frame_at(q - (high - over_mm) * m, m)) for q, m, g in zip(p, n, sizes)]


def _lost(man: m3d.Manifold, p, n, over_mm: float) -> list:
    """Grains that are not on the finished metal: nothing stands at half their height."""
    probe = m3d.Manifold.sphere(.04, 12)
    return [q.round(2).tolist() for q, m in zip(p, n)
            if (man ^ probe.translate((q + over_mm / 2 * m).tolist())).volume() < .5 * probe.volume()]


# ---------------------------------------------------------------- bright-cut edge

def _outlines(skin: _Skin) -> list[C.Line]:
    """The fields' outline as smooth lines on the skin."""
    out = []
    faces = skin.mesh.faces[skin.mask]
    for loop in surface_pave._border_loops(faces):
        p = skin.mesh.vertices[loop]
        long = np.linalg.norm(np.diff(p, axis=0, append=p[:1]), axis=1).sum()
        if long < 3:                                    # a pinhole of the mask, not an outline
            continue
        p = skin.drop(ndimage.gaussian_filter1d(p, 6, axis=0, mode='wrap'))
        out.append(C.Line(np.vstack([p, p[:1]]), skin.clay.normal(np.vstack([p, p[:1]])), True))
    return out


def _bright_cut(metal: trimesh.Trimesh, skin: _Skin, width: float) -> trimesh.Trimesh:
    """A V cut just inside the outline: the bright line that parts the pave from the polished metal. Each outline is cut
    twice from opposite places, because a graver's line runs out at its ends."""
    lines = []
    for line in _outlines(skin):
        half = len(line.points) // 2
        turned = [np.vstack([x[half:-1], x[:half + 1]]) for x in (line.points, line.normals)]
        lines += [line, C.Line(*turned, True)]
    return C.engrave(metal, lines, width, width / 2)


# ---------------------------------------------------------------- crevices

def _mend(man: m3d.Manifold, cutters, skin: _Skin, order: Order) -> tuple[m3d.Manifold, list, list]:
    """Crevices of the paved part closed, the seats kept free: (metal, crevices left there, crevices elsewhere)."""
    def in_field(at) -> bool:
        return skin.all.tree.query(at)[0] < 1.2

    man = man.simplify(C.SIMPLIFY_MM)                   # one name: the unsimplified metal need not stay in memory beside it
    man, _, left = crevices.close_solid(man, cutters, order, CREVICE_MM, in_field, C.SIMPLIFY_MM)
    return man, [g for g in left if in_field(g['at'])], [g for g in left if not in_field(g['at'])]


def _largest(man: m3d.Manifold) -> m3d.Manifold:
    return max(man.decompose(), key=lambda b: b.volume())


# ---------------------------------------------------------------- the whole field, and its check

def pave(clay: C.Clay, fields, order: Order, free=(), mirror=None, metal: trimesh.Trimesh | None = None,
         bright_cut_mm: float | None = None, bead_over_mm: float | None = None,
         grains: bool | str = False, gap_mm: float = GAP_MM, normal_mm: float | None = None,
         leave_out: bool = False, fill: bool = True) -> Laid:
    """Stones, seats and beads over the fields. clay: ironed (`iron`) and carved. metal: the solid to cut, where something
    was cut into it since clay.finish (inlays, the finger hole); None finishes the clay here. free: parts that stay
    polished. mirror: clay.find_mirror's plane; the fields are then given on the half that is seen.
    bright_cut_mm: width of a bright line along the fields' outline (0.3), when the photo shows one.
    bead_over_mm: height of the bead tops over the skin; None: seats.pave_bead_height (0.3 to 0.45), and 0.25 where the
    photo's beads lie flush.
    grains: True sets a raised grain on every bare spot left between the stones, clear of them, where the photo shows the
    ground all beaded; 'round' packs small ones round every stone, biting its edge, and on over the whole field, where the
    photo shows no bare gold at all and stones with nibbled outlines.
    gap_mm: girdle to girdle; 0.07 where the photo's stones nearly touch and little gold shows between them.
    normal_mm: radius of the skin a seat is squared to; None: about one stone, which bridges a sculpted clay's noise. On
    exact faces inside raised frames give 0.45, so that the frame's step does not tilt the stones.
    leave_out: a stone that fewer than BEADS hold on the finished metal (a wall of the form took a bead's place) is not
    set, and the report counts it in `left_out_unheld`; False reports it as a problem.
    fill: False sets only the stones given, none in the places left open: rows that stay even, one size.
    report['added'] names every stone set that was not clicked (place, size, field, why); `added_count` counts them."""
    if not GAP_RANGE_MM[0] <= gap_mm <= GAP_RANGE_MM[1]:
        raise ValueError(f'gap_mm={gap_mm}: stones on a sculpted skin stand {GAP_RANGE_MM[0]} to {GAP_RANGE_MM[1]} mm apart')
    if grains not in (False, True, 'round'):
        raise ValueError(f"grains={grains!r}: False, True or 'round'")
    fields = list(fields)
    skin = _Skin(clay, fields, free, mirror, gap_mm)
    first = _bed(skin, fields)
    hanging = _over_outline(skin, first)
    bed = _lay_as_clicked(skin, first, fields)
    no_room = first.home[cKDTree(bed.home).query(first.home)[0] > 1e-6] if len(bed) else first.home
    bed, thin = _keep_off_thin(skin, bed, fields, normal_mm)
    laid_first = len(_whole(skin, bed.p, bed.d, bed.mid)[0])
    bed, crowded = _open_gaps(skin, _fill(skin, bed, fields) if fill else bed, fields, normal_mm)
    bed, thin_fillers = _keep_off_thin(skin, bed, fields, normal_mm)      # takes stones off or makes them smaller: gaps only grow
    laid = _seats(skin, bed, normal_mm)
    as_laid = laid.p
    laid, beads, left_out = _hold_all(skin, laid, grains == 'round', bead_over_mm)
    if metal is None:
        metal = C.finish(clay)[0]
    if bright_cut_mm:
        metal = _bright_cut(metal, skin, bright_cut_mm)
    solid = repair.to_manifold(metal)
    if not repair._ok(solid):
        raise ValueError('`metal` is not one closed solid: give the result of clay.finish')
    while True:
        depth, through = _hole_depths(skin, laid)
        cutters = _cutters(laid, depth)
        man = m3d.Manifold.batch_boolean([solid] + cutters, m3d.OpType.Subtract)
        if not leave_out:
            break
        tried = _set_stones(laid)
        pins = _bead_solids(beads, bead_over_mm) - m3d.Manifold.batch_boolean(_cutters(laid, depth, 0.0), m3d.OpType.Add)
        held = held_beads(_largest(man + pins), tried) >= BEADS
        if held.all():
            break
        left_out += laid.p[~held].round(2).tolist()
        laid, beads, more = _hold_all(skin, laid.keep(held), grains == 'round', bead_over_mm)
        left_out += more
    over = GRAIN_OVER_MM if bead_over_mm is None else bead_over_mm
    if grains and not 0 < over < seats.RULES['bead_height_min']:
        raise ValueError(f'bead_over_mm={over}: grains stand more than 0 and less than {seats.RULES["bead_height_min"]} mm over '
                         'the skin; 0.25 looks flush')
    at, way, size = _grains(skin, laid, beads, bright_cut_mm or 0, grains == 'round') if grains else (np.zeros((0, 3)), np.zeros((0, 3)), [])
    raised = m3d.Manifold.batch_boolean([_bead_solids(beads, bead_over_mm)] + _grain_solids(at, way, size, over), m3d.OpType.Add)
    pins = m3d.Manifold.batch_boolean([raised] + _cutters(laid, depth, 0.0), m3d.OpType.Subtract)
    parts = [pins, man]
    del metal, solid, raised, pins, man                 # up to 2 M faces each: none stays in memory beside `_mend`'s own
    man, ours, elsewhere = _mend(seats.one_casting(parts.pop() + parts.pop(), 'pave: the two halves'), cutters, skin, order)
    stones = _set_stones(laid)
    lost, resized = _against_clicks(fields, first, bed, laid)
    if lost:                                            # on the stones themselves, so that the sign-off fails the piece
        stones = [replace(s, extra={**s.extra, 'photo_problems': tuple(lost)}) for s in stones]
    gaps = _girdle_gaps(laid)
    added = _added(skin, fields, first, bed, laid)
    report = {'moved_for_beads_mm': round(float(cKDTree(as_laid).query(laid.p)[0].max()), 3),
              'stones': len(stones), 'laid_as_seen': laid_first, 'left_out_no_room': no_room.round(2).tolist(),
              'clicked_over_the_outline': hanging,
              'added': added, 'added_count': len(added),
              'left_out_unheld': left_out, 'left_out_thin': [c for c in thin if not c['now']],
              'changed_for_gap': crowded, 'resized': resized,
              'smaller_for_metal': [c for c in thin + thin_fillers if c['now']],
              'sizes': {float(k): int(v) for k, v in zip(*np.unique(laid.d, return_counts=True))},
              'beads': len(beads.p), 'grains': len(at), 'open_holes': int(through.sum()), 'blind_holes': int((~through).sum()),
              'cover': round(float((np.pi / 4 * laid.d ** 2).sum()) / skin.area, 3), 'region_mm2': round(skin.area, 1),
              'girdle_gap_mm': dict(zip(('least', 'median', 'p90'), np.percentile(gaps, (0, 50, 90)).round(3).tolist())),
              'crevices_elsewhere': elsewhere}
    report['problems'] = lost + check(man, stones) + [f'crevice {g["mm"]} mm at {g["at"]}' for g in ours]
    report['problems'] += [f'crevice {g["mm"]} mm at {g["at"]}, outside the fields: widen it, or crevices.close fills it'
                           for g in elsewhere]
    report['problems'] += [f'grain lost at {q}' for q in _lost(man, at, way, over)]
    return Laid(seats.manifold_to_trimesh(man), stones, beads.p, at, report)


def _girdle_gaps(laid: _Seats) -> np.ndarray:
    """Every stone's gap to its two nearest neighbours, between the girdles as they are tilted."""
    if len(laid.d) < 3:
        return np.array([GAP_MM])
    rings = np.array([_ring(f, d / 2, 72) + p - f[:3, 3] for f, d, p in zip(laid.frames, laid.d, laid.p)])
    out = []
    for i, near in enumerate(cKDTree(laid.p).query(laid.p, k=min(7, len(laid.p)))[1]):
        out += sorted(cKDTree(rings[j]).query(rings[i])[0].min() for j in near if j != i)[:2]
    return np.array(out)


def held_beads(man: m3d.Manifold, stones) -> np.ndarray:
    """Per stone, on the finished metal: how many separate places reach over its girdle."""
    rings = []
    for s in stones:
        d = s.dims[0]
        ring = m3d.Manifold.cylinder(.08, d / 2 - .005, d / 2 - .005, 96) - m3d.Manifold.cylinder(.3, d / 2 - .05, d / 2 - .05, 96)
        rings.append(seats.place(ring.translate([0, 0, .03]), seats.frame_at(s.position, s.direction)))
    count = np.zeros(len(stones), int)
    tree = cKDTree([s.position for s in stones])
    for bit in (m3d.Manifold.compose(rings) ^ man).decompose():
        if bit.volume() > 1e-6:
            v = np.asarray(bit.to_mesh().vert_properties)[:, :3]
            near = tree.query_ball_point(v.mean(0), 2)
            miss = [abs(np.linalg.norm(v.mean(0) - stones[i].position) - stones[i].dims[0] / 2) for i in near]
            count[near[int(np.argmin(miss))]] += 1
    return count


def check(man: m3d.Manifold, stones) -> list[str]:
    """The rules once more, on the finished metal. Crevices are `machines.too_fine`'s."""
    out = [] if len(man.decompose()) == 1 else ['the metal is in more than one body']
    out += quality.stone_checks(man, stones)['problems']
    count = held_beads(man, stones)
    out += [f'stone {i} ({stones[i].dims[0]} mm) at {np.round(stones[i].position, 2).tolist()}: {count[i]} beads hold it, '
            f'{BEADS} are needed' for i in np.flatnonzero(count < BEADS)]
    return out + stone_gap.problems(stones)[0]
