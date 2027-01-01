"""Plumage on a sculpted skin: long pointed leaves that lap like shingles, each with an enamel cell inside a gold rim.

    flow = feathering.flow_along([[(700, 1100), (640, 1250)], ...])                # strokes drawn root to tip on the photo
    leaves = feathering.rows(region, size_px=(26, 60), pitch_px=(23, 27), flow=flow)
    metal, fills = feathering.chase(metal, cam, [('enamel_green', q) for q in leaves], lift=.28, rim_mm=.18, back=others)

Leaves at least twice the row pitch long and as wide as the column pitch cover the ground: only then does it read as
feathers. Shorter ones with gold all round read as polka dots. The leaves are drawn on the photo and carried along the
camera's rays; a cell's walls stand square to the skin, so on a flank they are as steep as in front. The skin that
faces away takes `back`, or the same leaves mirrored. A leaf rises from its root to `lift` mm
at its tip and drops there onto the next one; its rim stands proud of the enamel. A cell is `depth` mm deep and no wall
between two cells is under `rim_mm`. A leaf of material None is chased gold. Skin seen edge-on and metal too thin for a
cell take the leaf but no cell. `engraved`: fine lines cut that deep in the cells' floors, root to tip, as under clear enamel. Fish scales, petals on a calyx and fur locks are the same job with another outline.
"""
from __future__ import annotations

from collections.abc import Callable

import manifold3d as m3d
import numpy as np
import repair
import trimesh
from matplotlib.path import Path as Outline
from PIL import Image, ImageDraw
from scipy import ndimage

from . import clay as clays
from .camera import Camera
from .photo_cells import prisms

GRID_MM = 0.06
KEEP_MM = 0.5           # metal under a cell's floor: thinner places get the raised leaf but no cell
ROUND_HEAD = 0.5        # the rounding of such a cell's head, as a share of its mean width
POINT_LONG = 3.0        # a sharp cell's point reaches at most so many times the rounding beyond it
LEAST_FILL_MM3 = 0.03   # no smaller cell is cut: a pit of that size neither casts nor takes enamel
SOFT_MM = 0.05          # the chisel's own rounding of every step of the relief
STEP_CLEAR_MM = 0.03    # a cell stays that far off the leaf above it, whose step is rounded by SOFT_MM
GROUND_MM = -0.08       # the relief dives under the old skin where no leaf lies, so the two never share a surface
ROOT_SHARE, RIM_PROUD, KEEL = 0.10, 0.20, 0.15      # shares of the lift: height at the root, rim over enamel, middle ridge
RIM_CHASED = 0.15                                   # where the graver runs over the rims: how deep, against the bare gold
BARB_MM, BARB_SHARE = 0.32, 0.22                    # a gold leaf's chiselled lines: apart, and deep as a share of the lift
FLOOR_BARB_MM, FLOOR_CLOSE = 0.24, 0.1              # lines under clear enamel: apart at the root, and how much closer they lie at the tip
FULL_FACING = 0.45      # cosine between skin and camera: from here to edge-on the relief fades out
FLANK_FACING, FLANK_FADE = 0.70, 0.25      # from here to edge-on a flank's own leaves come up, over this much
BARE_FACING = 0.20       # steeper than this the camera's pattern runs into ladders
FLANK_LIFT, FLANK_BARB = 0.8, 0.0         # a flank is calm: lower, smooth leaves; fine lines broke into ladders on the steep skin
LEAST_FACING = 0.35     # flatter than this a leaf is drawn out nearly three times: it takes no cell
# a pointed leaf in its own box (x, y in -0.5..0.5; +y is the way it points); the first point is its root
LEAF = ((0, -.5), (.28, -.28), (.47, -.06), (.50, .06), (.44, .20), (.25, .37), (0, .5), (-.25, .37), (-.44, .20),
        (-.50, .06), (-.47, -.06), (-.28, -.28))
Flow = Callable[[np.ndarray], np.ndarray]           # (n, 2) photo pixels -> (n, 2) unit vectors, root to tip


def leaf(centre, size, turn_deg: float = 0.0) -> np.ndarray:
    """One leaf outline in photo pixels, pointing down the picture, turned clockwise by `turn_deg`."""
    a = np.radians(turn_deg)
    turn = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    return np.asarray(centre, float) + (np.array(LEAF) * size) @ turn.T


def flow_along(strokes) -> Flow:
    """The way the feathers lie, from strokes drawn on the photo from root to tip: near a stroke its own direction,
    between strokes a blend (weights 1 / distance squared)."""
    if not len(strokes) or any(len(s) < 2 for s in strokes):
        raise ValueError('feathering.flow_along: at least one stroke, each of 2 points or more')
    a = np.vstack([np.asarray(s, float)[:-1] for s in strokes])
    b = np.vstack([np.asarray(s, float)[1:] for s in strokes])
    long = np.linalg.norm(b - a, axis=1)
    if not long.all():
        raise ValueError('feathering.flow_along: a stroke has the same point twice in a row')
    way = (b - a) / long[:, None]

    def flow(points: np.ndarray) -> np.ndarray:
        rel = np.asarray(points, float)[:, None] - a[None]
        on = np.clip((rel * way).sum(-1), 0, long)
        off = np.linalg.norm(rel - on[..., None] * way, axis=-1)
        mean = ((1 / (off ** 2 + 1.0))[..., None] * way).sum(1)
        return mean / np.linalg.norm(mean, axis=1, keepdims=True)

    return flow


def _next_row(row: np.ndarray, pitch_px, flow: Flow) -> np.ndarray:
    """The roots of the next row: moved along the flow, half a leaf aside, a leaf put in or left out where the rows
    spread or close up."""
    moved = row + pitch_px[1] * flow(row)
    ends = np.vstack([2 * moved[0] - moved[1], moved, 2 * moved[-1] - moved[-2]])
    between = (ends[1:] + ends[:-1]) / 2
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(between, axis=0), axis=1))]
    out, at = [], 0
    while at < len(between):
        gap = along[at + 1] - along[at] if at + 1 < len(between) else pitch_px[0]
        out.append(between[at])
        if gap > 1.45 * pitch_px[0]:
            out.append((between[at] + between[at + 1]) / 2)
        at += 2 if gap < 0.62 * pitch_px[0] and at + 2 < len(between) else 1
    return np.array(out)


def rows(region, size_px, pitch_px, holes=(), flow: Flow | None = None) -> list[np.ndarray]:
    """Leaves in brick-laid rows whose middles lie in `region` (a polygon) and in none of `holes`, upper rows first.
    flow: which way they point (`flow_along`); rows bend to stay square to it. None: straight down the picture."""
    region = np.asarray(region, float)
    if len(region) < 3 or min(*size_px, *pitch_px) <= 0:
        raise ValueError(f'feathering.rows: a region of 3 points or more and sizes over 0, got {len(region)} points, '
                         f'size {size_px}, pitch {pitch_px}')
    flow = flow or (lambda p: np.tile([0.0, 1.0], (len(p), 1)))
    inside, outside = Outline(region), [Outline(np.asarray(h, float)) for h in holes]
    lo, hi = region.min(0), region.max(0)
    wide = np.arange(lo[0] - pitch_px[0], hi[0] + pitch_px[0], pitch_px[0])
    row = np.stack([wide, np.full(len(wide), lo[1])], 1)
    out = []
    for _ in range(int(4 * np.ptp(region, 0).max() / pitch_px[1]) + 1):
        if row[:, 1].min() > hi[1]:
            break
        way = flow(row)
        gaps = np.linalg.norm(np.diff(row, axis=0), axis=1)
        gaps = (np.r_[gaps[0], gaps] + np.r_[gaps, gaps[-1]]) / 2
        for at, (dx, dy), gap in zip(row, way, gaps):
            if inside.contains_point(at) and not any(h.contains_point(at) for h in outside):
                wider = np.clip(gap / pitch_px[0], 0.8, 1.3)
                out.append(leaf(at, (size_px[0] * wider, size_px[1]), np.degrees(np.arctan2(-dx, dy))))
        row = _next_row(row, pitch_px, flow)
    return out


def _shape(outline: np.ndarray) -> m3d.CrossSection:
    return m3d.CrossSection([np.asarray(outline, float).tolist()], m3d.FillRule.NonZero)


def _grown(shape: m3d.CrossSection, by: float) -> m3d.CrossSection:
    return shape.offset(by, m3d.JoinType.Round, circular_segments=48)


def _bed_of(outline: np.ndarray, tip_share: float) -> np.ndarray:
    """The part of a leaf that takes enamel: the same pointed form drawn in along the leaf, so that the last `tip_share`
    of its length stays bare gold."""
    outline = np.asarray(outline, float)
    root = outline[0]
    long = outline[np.linalg.norm(outline - root, axis=1).argmax()] - root
    axis = long / np.linalg.norm(long)
    return outline - tip_share * ((outline - root) @ axis)[:, None] * axis


def _lancets(shape: m3d.CrossSection, outline: np.ndarray) -> m3d.CrossSection:
    """Each piece of the cell with a round head, and its half towards the leaf's tip left as it is."""
    way = outline[np.linalg.norm(outline - outline[0], axis=1).argmax()] - outline[0]
    way = way / np.linalg.norm(way)
    aside, far, out = np.array([-way[1], way[0]]), 1e4, m3d.CrossSection()
    for piece in shape.decompose():
        if piece.is_empty():
            continue
        line = np.vstack(piece.to_polygons())
        long, mid = np.ptp(line @ way), ((line @ way).min() + (line @ way).max()) / 2 * way
        round_ = ROUND_HEAD * piece.area() / long
        low = piece ^ _shape(np.array([mid - aside * far, mid + aside * far, mid + (aside + way) * far, mid - (aside - way) * far]))
        out = out + _grown(piece.offset(-round_, m3d.JoinType.Miter), round_) + low
    return out


def layered(leaves, rim_px: float, clear_px: float = 0.0, tip_share: float = 0.0, pointed: int = 0) -> tuple[m3d.CrossSection, dict]:
    """(the ground all leaves cover, {material: its cells}). An earlier leaf lies over a later one: a cell is its own
    leaf less a rim all round, less what the leaves above it cover and `clear_px` more. Two cells are thus never
    nearer than the rim. Tails too narrow for enamel are rounded off. tip_share: how much of a leaf's length stays bare
    gold at its tip. pointed: 1, a cell keeps its point, where round would cut it short, and has a round head; 2, both ends stay sharp."""
    covered, cells = m3d.CrossSection(), {}
    least, small = (0.45 * rim_px, 1.3 * rim_px) if pointed == 2 else (0.6 * rim_px, 2 * rim_px)     # a slim leaf keeps its enamel
    for name, outline in leaves:
        whole = _shape(outline)
        if name is not None:
            cell = _shape(_bed_of(outline, tip_share)).offset(-rim_px, m3d.JoinType.Miter) - _grown(covered, clear_px)
            cell = cell.offset(-least, m3d.JoinType.Miter)
            sharp = cell.offset(least, m3d.JoinType.Miter, POINT_LONG)
            cell = sharp if pointed == 2 else _lancets(sharp, outline) if pointed else _grown(cell, least)
            cells[name] = cells.get(name, m3d.CrossSection()) + m3d.CrossSection.compose(
                [c for c in cell.decompose() if c.area() >= small ** 2])
        covered = covered + whole
    return covered, cells


class _Relief:
    """mm over the old skin for each photo pixel: `leaves` lapped like shingles, the first on top."""

    def __init__(self, leaves, lift: float, rim_px: float, px_per_mm: float, tip_share: float = 0.0, barb_share: float = BARB_SHARE,
                 chased: bool = False):
        every = np.vstack([q for _, q in leaves])
        pad = 1.0 * px_per_mm
        self.lo = np.floor(every.min(0) - pad)
        n = np.ceil(every.max(0) + pad - self.lo).astype(int) + 1
        height = np.full((n[1], n[0]), GROUND_MM)
        self.lines = np.zeros_like(height)                          # 0..1: how deep the barbs of the cells' floors are cut
        for name, outline in reversed(leaves):
            a = np.floor(outline.min(0) - self.lo).astype(int) - 1
            b = np.ceil(outline.max(0) - self.lo).astype(int) + 2
            v, u = np.mgrid[a[1]:b[1], a[0]:b[0]]
            at = np.stack([u, v], -1) + self.lo
            on = Outline(outline).contains_points(at.reshape(-1, 2)).reshape(u.shape)
            root = outline[0]
            tip = outline[np.linalg.norm(outline - root, axis=1).argmax()]
            axis = (tip - root) / np.linalg.norm(tip - root)
            rel = at - root
            along = np.clip(rel @ axis / np.linalg.norm(tip - root), 0, 1)
            aside = np.abs(rel @ np.array([-axis[1], axis[0]]))
            keel = 1 - np.clip(aside / max(aside[on].max(initial=1.0), 1.0), 0, 1)
            bed = on if name is None or not tip_share else Outline(_bed_of(outline, tip_share)).contains_points(
                at.reshape(-1, 2)).reshape(u.shape)
            edge = ndimage.distance_transform_edt(bed)
            barbs = barb_share * (0.5 - 0.5 * np.cos(2 * np.pi * aside / (BARB_MM * px_per_mm)))
            sunk = barbs if name is None else np.where(edge > rim_px, RIM_PROUD, barbs * RIM_CHASED * chased)        # chased: the graver runs over the rims too
            h = lift * (ROOT_SHARE + (1 - ROOT_SHARE - KEEL) * along + KEEL * keel - sunk)
            window = (slice(a[1], b[1]), slice(a[0], b[0]))
            height[window] = np.where(on, h, height[window])
            line = aside / (1 - FLOOR_CLOSE * along)                                # from the root to the point, closing up towards it
            self.lines[window] = np.where(on, 0.5 - 0.5 * np.cos(2 * np.pi * line / (FLOOR_BARB_MM * px_per_mm)), self.lines[window])
        self.height = ndimage.gaussian_filter(height, SOFT_MM * px_per_mm)

    def at(self, px: np.ndarray, sharp: np.ndarray) -> np.ndarray:
        """The height at photo pixels; sharp 0..1: how much of it shows (0 on skin seen edge-on, which stays bare)."""
        high = ndimage.map_coordinates(self.height, (px - self.lo)[:, ::-1].T, order=1, mode='constant', cval=GROUND_MM)
        return GROUND_MM + sharp * (high - GROUND_MM)

    def barbs(self, px: np.ndarray) -> np.ndarray:
        """0..1: how deep a floor's barbs are cut at photo pixels."""
        return ndimage.map_coordinates(self.lines, (px - self.lo)[:, ::-1].T, order=1, mode='constant')


def _clear_of(pockets: m3d.Manifold, spared: list) -> m3d.Manifold:
    """Only the pockets that keep out of every spared place. A pocket is kept or left whole: trimming one at a
    spared face would leave the skin as a thin roof over a buried cell."""
    touched = pockets ^ sum(spared, m3d.Manifold())
    if touched.is_empty():
        return pockets
    return m3d.Manifold.compose([p for p in pockets.decompose() if (p ^ touched).volume() < 1e-4])


def _laid_open(fills: list, metal: m3d.Manifold) -> list:
    """The fills whose cell is open in the casting. A cell the skin roofs over has no way in: the casting is taken
    without its void, so that leaf stays whole and takes no enamel."""
    return [(name, mesh) for name, mesh in fills
            if (repair.to_manifold(mesh) ^ metal).volume() < 0.02 * abs(mesh.volume)]


def _meets(mesh: trimesh.Trimesh, others: list) -> bool:
    """Does the mesh's box meet the box of one of the solids?"""
    lo, hi = mesh.bounds
    return any((lo < box[3:]).all() and (hi > box[:3]).all() for box in (np.array(o.bounding_box()) for o in others))


class _Skin:
    """The old skin as a distance field over the leaves, with which way each place near it faces."""

    def __init__(self, metal: trimesh.Trimesh, cam: Camera, leaves, reach: float, grid: float = GRID_MM, fair: float = 1.0):
        every = np.vstack([q for _, q in leaves])
        pad = reach + 0.6
        lo, hi = metal.bounds[0] - pad, metal.bounds[1] + pad
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        along = (corners - cam.dist * cam.rot[2]) @ -cam.rot[2]
        self.near, self.far = float(along.min()) - 1.0, float(along.max()) + 1.0
        frame = m3d.CrossSection.square([1, 1]).to_polygons()[0]
        window = prisms([every.min(0) + frame * np.ptp(every, 0)], cam, self.near, self.far).bounding_box()
        box = np.array([np.maximum(lo, np.array(window[:3]) - pad), np.minimum(hi, np.array(window[3:]) + pad)])
        self.clay = clays._from_mesh(metal, grid, box)
        self.level = ndimage.gaussian_filter(self.clay.field, fair)
        self.close = np.nonzero(np.abs(self.level) < reach + 4 * grid)
        points = self.clay.lo + np.stack(self.close, 1) * self.clay.step
        self.points, self.px = points, cam.project(points)[0]
        slope = np.stack([ndimage.gaussian_filter(self.clay.field, 2.5, order=[int(k == axis) for k in range(3)])[self.close]
                          for axis in range(3)], 1)
        to_lens = clays._unit(cam.dist * cam.rot[2] - points)
        out = clays._unit(slope)
        self.facing = (out * to_lens).sum(1)                         # 1 square to the lens, 0 edge-on, -1 the far side
        self.foot_px = cam.project(points - out * self.level[self.close][:, None])[0]      # the skin straight under

    def solid(self, near_skin: np.ndarray, elsewhere) -> m3d.Manifold:
        """The solid under 0 of a field that holds `near_skin` close to the skin and `elsewhere` further off."""
        field = np.array(np.broadcast_to(elsewhere, self.level.shape), np.float32)
        field[self.close] = near_skin
        return self._solid(field)

    def raised(self, by: np.ndarray) -> m3d.Manifold:
        return self.solid(self.level[self.close] - by, self.level)

    def deep_enough(self, metal_mm: float, lift: float) -> m3d.Manifold:
        """Where at least `metal_mm` of metal lies under the skin."""
        half, step = metal_mm / 2, self.clay.step
        thick = ndimage.distance_transform_edt(self.clay.field >= -half) * step - half - lift - 3 * step
        return self._solid(thick.astype(np.float32))

    def _solid(self, field: np.ndarray) -> m3d.Manifold:
        """The solid under 0, closed where it runs into the walls of the box."""
        walls = np.pad(np.zeros([n - 2 for n in field.shape], bool), 1, constant_values=True)
        field[walls] = np.maximum(field[walls], self.clay.step)
        return repair.to_manifold(clays.Clay(field, self.clay.lo, self.clay.step).mesh())


def _outside_mm(cells: m3d.CrossSection, px: np.ndarray, px_per_mm: float) -> np.ndarray:
    """mm from each photo pixel of `px` to the nearest cell, negative inside one."""
    pad, fine = px_per_mm, 2                                         # drawn at twice the photo's pixels
    u0, v0, u1, v1 = cells.bounds()
    lo = np.array([u0, v0]) - pad
    picture = Image.new('1', tuple(np.ceil((np.array([u1, v1]) + pad - lo) * fine).astype(int).tolist()))
    draw = ImageDraw.Draw(picture)
    for line in sorted(cells.to_polygons(), key=lambda q: -np.ptp(q, 0).prod()):       # a hole after what it lies in
        x, y = np.asarray(line).T
        hole = (x * np.roll(y, -1) - y * np.roll(x, -1)).sum() < 0
        draw.polygon([tuple(q) for q in ((np.asarray(line) - lo) * fine - 0.5).tolist()], fill=int(not hole))
    on = np.asarray(picture)
    out = ndimage.distance_transform_edt(~on) - ndimage.distance_transform_edt(on)
    out = ndimage.gaussian_filter(out, 0.02 * px_per_mm * fine) / (fine * px_per_mm)
    return ndimage.map_coordinates(out, ((px - lo) * fine - 0.5)[:, ::-1].T, order=1, mode='constant', cval=1.0)


def _pockets(skin: _Skin, cam: Camera, leaves, side: int, band: m3d.Manifold, rim_mm: float, spare: list,
             tip_share: float = 0.0, pointed: int = 0) -> list:
    """(material, pockets) of the leaves on the skin that faces the camera (side 1) or away from it (-1)."""
    _, cells = layered(leaves, rim_mm * cam.px_per_mm, STEP_CLEAR_MM * cam.px_per_mm, tip_share, pointed)
    out = []
    for name, shape in sorted(cells.items()):
        if shape.is_empty():
            raise ValueError(f'feathering.chase: a rim of {rim_mm} mm leaves no cell in any {name} leaf')
        walls = np.maximum(_outside_mm(shape, skin.foot_px, cam.px_per_mm), LEAST_FACING - side * skin.facing)
        out.append((name, _clear_of(skin.solid(walls, 1.0) ^ band, spare)))
    return out


def flank_px(cam: Camera, points: np.ndarray) -> np.ndarray:
    """How far towards the camera each place lies, in photo pixels: the cross axis of the side view."""
    return points @ cam.rot[2] * cam.px_per_mm


def chase(metal: trimesh.Trimesh, cam: Camera, leaves, lift: float = 0.18, depth: float = 0.30, rim_mm: float = 0.18,
          spare=(), back=None, tip_share: float = 0.0, barb_share: float = BARB_SHARE, grid: float = GRID_MM,
          engraved: float = 0.0, pointed: int = 0, flank=(), fair: float = 1.0) -> tuple[trimesh.Trimesh, list]:
    """(metal with the raised leaves and their cells, [(enamel material, fill mesh)]).
    leaves: (material or None, outline in photo pixels, its root first), upper ones first: where two overlap, the earlier
    lies on top. back: the leaves of the skin that faces away from the camera, when they are not the same ones.
    spare: manifolds where the skin is not touched at all. tip_share: how much of each leaf stays bare gold at its tip.
    barb_share: depth of a gold leaf's chiselled lines, as a share of the lift. grid: mm; finer draws cleaner edges.
    pointed: cells keep their points (`layered`). engraved: mm; the lines cut in the cells' floors, below `depth`, which shine through clear enamel.
    flank: gold leaves for the skin that stands edge-on to the camera, where the others fade out: drawn in the side view,
    (`flank_px` of the depth, photo row); they slip under the front's and the back's.
    fair: smoothing of the skin the leaves follow, grid cells. 0.12 mm over the skin its field waves by 0.01 mm at 1, by 0.003 at 2;
    on a steep mirror-bright side the wave shows as a ladder."""
    if not len(leaves):
        raise ValueError('feathering.chase: no leaves to lay')
    back = list(leaves if back is None else back)
    skin = _Skin(metal, cam, [*leaves, *back], lift + depth + engraved, grid, fair)
    bare = BARE_FACING if len(flank) else 0.0           # a flank has its own leaves: the front's end before they break up on it
    sharp = np.clip((np.abs(skin.facing) - bare) / (FULL_FACING - bare), 0, 1)
    high, lines = np.full(len(skin.facing), GROUND_MM), np.zeros(len(skin.facing))
    for side, laid in ((1, leaves), (-1, back)):
        if len(laid):
            here = skin.facing * side > 0
            relief = _Relief(laid, lift, rim_mm * cam.px_per_mm, cam.px_per_mm, tip_share, barb_share, pointed == 2)
            high[here] = relief.at(skin.px[here], sharp[here])
            lines[here] = relief.barbs(skin.px[here])
    if len(flank):
        relief = _Relief([(None, q) for q in flank], lift * FLANK_LIFT, rim_mm * cam.px_per_mm, cam.px_per_mm, 0.0, FLANK_BARB)
        seen = np.clip((FLANK_FACING - np.abs(skin.facing)) / FLANK_FADE, 0, 1)
        high = np.maximum(high, relief.at(np.stack([flank_px(cam, skin.points), skin.px[:, 1]], 1), seen))
    raised = skin.raised(high)
    for s in spare:
        raised = raised - s
    full = repair.to_manifold(metal) + raised       # never (raised - body): its inner wall pinches on the old skin

    band = (skin.raised(high + 0.1) - skin.raised(high - depth - engraved * lines)) ^ skin.deep_enough(depth + engraved + KEEP_MM, lift)
    fills, cut = [], full
    for side, laid in ((1, leaves), (-1, back)):
        for name, pockets in _pockets(skin, cam, laid, side, band, rim_mm, list(spare), tip_share, pointed):
            kept = [p for p in (full ^ pockets).decompose() if p.volume() >= LEAST_FILL_MM3]
            fills += [(name, repair.from_manifold(b)) for b in kept]
            if kept:
                enamel = m3d.Manifold.compose(kept)
                cut = cut - m3d.Manifold.compose([p for p in pockets.decompose() if not (p ^ enamel).is_empty()])
    solids = sorted(cut.decompose(), key=lambda m: -m.volume())
    crumbs = sum(max(0.0, s.volume()) for s in solids[1:])      # a negative body is a roofed-over cell
    if crumbs > 0.05:
        raise ValueError(f'feathering.chase: the cells cut {crumbs:.3f} mm3 loose from the casting')
    shut = [s for s in solids[1:] if s.volume() < 0]
    doubtful = [fill for fill in fills if _meets(fill[1], shut)]                    # testing them all takes a minute
    clear = [fill for fill in fills if not _meets(fill[1], shut)]
    return repair.from_manifold(solids[0]), clear + _laid_open(doubtful, solids[0])
