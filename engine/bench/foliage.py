"""Leaves, feathers and scrolls from edges traced on the photo, in layers that stand over one another.

    leaf = Blade(left=[...], right=[...], middle=[...])                 # photo pixels, root first, along each edge
    stem = Blade(*rails(line, widths_px), roll_mm=(.4, 0), layer=1)     # a C or S scroll: its middle line and widths
    metal = build([leaf, stem], px_per_mm, origin_px, Style(flutes=1), plate=outline_px)
    drawn(photo, [leaf, stem]).save('traced.png')                       # first: do the edges sit on the leaves' edges?
    outline_miss(metal, traced_points_px, px_per_mm, origin_px)         # {'mean': .., 'p95': .., 'max': ..} mm

The result lies in the photo's plane in mm (x right, y up, z towards the viewer): z = 0 is the ground, the solid back reaches
back_mm below it. Bend or wrap it afterwards (bench.blender) if the piece is not flat.

Each blade is one cross-section carried from root to tip: a face with a midrib ridge and flutes, an edge that can roll, a free
lip `lip_mm` deep and `wall_mm` thick, and solid metal from there to the back. So air shows under every edge, and the only
undercut is that lip. A higher `layer` stands layer_mm higher; `tilt_mm` raises tips over the roots of the next row.

Heights are choices, never read from the photo's brightness: look at the side view and set the Style.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy.interpolate import CubicSpline

ALONG = 0.05                # mm between stations from root to tip
ACROSS = 0.1                # mm between points across the face
DEEPEST = 0.14               # midrib and hollow, as a share of the blade's width: deeper fails the facet-turn bar
ARC = 24                    # steps round an edge: its last step meets the side wall, which the printer grades
MIN_EDGE_ROLL = 0.06        # mm: an edge with no roll is eased by this much
BACKWARDS = 0.2             # share of the midrib's own step an edge may step back before the blade counts as folded
OVERLAP = 1.05              # a blade whose pieces cover this much more than its silhouette lies over itself


class FoliageError(ValueError):
    pass


@dataclass(frozen=True)
class Blade:
    left: object                       # points (n x 2, photo px) along one edge, root first
    right: object                      # ... along the other
    middle: object = None              # the midrib; None: half way between the edges
    layer: int = 0                     # 0 lies lowest
    roll_mm: tuple = (0.0, 0.0)        # radius of a rolled edge (left, right)


@dataclass(frozen=True)
class Style:
    rise_mm: float = 1.6               # the face above the ground
    layer_mm: float = 1.0              # each layer above the one under it
    tilt_mm: tuple = (0.0, 0.4)        # added at root and tip
    arch_mm: float = 0.2               # added at the middle of the length
    cup_mm: float = 0.2                # edges above the midrib; below 0 the thickness falls to the edge
    hollow_mm: float = 0.0             # the face dished between the midrib and the edge
    fade: float = 0.0                  # share of the length, from the tip, over which the midrib dies out
    point_mm: float = 0.0              # length before the tip over which the blade narrows to it and comes down
    ridge_mm: float = 0.25             # the midrib's sharp ridge, and half its foot
    ridge_half_mm: float = 0.3
    flutes: int = 0                    # V grooves each side of the midrib
    flute_mm: float = 0.2
    flute_half_mm: float = 0.3
    wall_mm: float = 0.7               # thickness of the free lip
    lip_mm: float = 0.4                # how far the metal under an edge is set back
    back_mm: float = 0.8               # solid under the ground
    tip_mm: float = 0.7                # narrowest a blade gets


def _to_mm(points, px_per_mm: float, origin_px) -> np.ndarray:
    p = (np.asarray(points, float) - np.asarray(origin_px, float)) / px_per_mm
    return p * (1.0, -1.0)


def _curve(points: np.ndarray, at: np.ndarray) -> np.ndarray:
    """The traced line at these shares of its length: through every point, its curvature unbroken (a fit that holds
    each coordinate monotone squares a spiral off at its four extremes)."""
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    keep = np.r_[True, np.diff(run) > 1e-9]
    return CubicSpline(run[keep] / run[-1], points[keep], bc_type='natural')(at)


def _left_of(line: np.ndarray) -> np.ndarray:
    """Unit normals to the left of the way the line goes."""
    way = np.gradient(line, axis=0)
    way /= np.linalg.norm(way, axis=1)[:, None]
    return np.stack([-way[:, 1], way[:, 0]], 1)


def rails(line, widths) -> tuple[list, list]:
    """The two edges of a scroll from its middle line (px, root first) and its whole width (px) at each point."""
    line, half = np.asarray(line, float), np.asarray(widths, float)[:, None] / 2
    side = _left_of(line) * half
    return (line + side).tolist(), (line - side).tolist()


def _rows(blade: Blade, px_per_mm: float, origin_px, style: Style, number: int):
    """(middle, left, right) at every station, mm."""
    traced = [t for t in (blade.left, blade.right, blade.middle) if t is not None]
    if any(len(t) < 2 for t in traced):
        raise FoliageError(f'blade {number}: every traced line needs at least 2 points')
    lines = [_to_mm(t, px_per_mm, origin_px) for t in traced]
    length = max(np.linalg.norm(np.diff(x, axis=0), axis=1).sum() for x in lines)
    at = np.linspace(0, 1, int(np.ceil(length / ALONG)) + 1)
    left, right = _curve(lines[0], at), _curve(lines[1], at)
    middle = _curve(lines[2], at) if blade.middle is not None else (left + right) / 2
    normal = _left_of(middle)
    side = np.sign(np.sum((left - middle) * normal)) or 1.0
    normal = normal * side
    edges = []
    for edge, way in ((left, normal), (right, -normal)):
        # pushed out sideways only, so that an edge never jumps back along the blade where it is narrow
        short = np.clip(style.tip_mm / 2 - np.sum((edge - middle) * way, 1), 0, None)
        edge = edge + short[:, None] * way
        reach = np.linalg.norm(edge - middle, axis=1)
        least = np.minimum(style.tip_mm / 2 / np.maximum(reach, 1e-9), 1.0)      # the share that is still castable
        keep = least + (1 - least) * _point(middle, style)                       # no corner where the taper ends
        edges.append(middle + (edge - middle) * keep[:, None])
    return middle, edges[0], edges[1]


def _point(middle: np.ndarray, style: Style) -> np.ndarray:
    """1 along the blade, falling to 0 at its tip over the last point_mm."""
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(middle, axis=0), axis=1))]
    if style.point_mm <= 0:
        return np.ones(len(run))
    return np.sin(np.pi / 2 * np.clip((run[-1] - run) / style.point_mm, 0, 1))


def _flat_check(middle, left, right, number: int, px_per_mm: float, origin_px) -> None:
    """Refuse a blade that folds back or lies over itself in the photo's plane: it has no single cross-section there."""
    pieces, total = [], 0.0
    for edge in (left, right):
        quad = np.stack([middle[:-1], middle[1:], edge[1:], edge[:-1]], 1)
        x, y = quad[..., 0], quad[..., 1]
        area = 0.5 * np.sum(x * np.roll(y, -1, 1) - np.roll(x, -1, 1) * y, 1)
        sign = np.sign(area.sum())
        way = np.diff(middle, axis=0)
        back = np.sum(np.diff(edge, axis=0) * way, 1) < -BACKWARDS * np.sum(way * way, 1)
        bad = np.flatnonzero(back | (area * sign < -1e-4))
        if len(bad):
            where = middle[bad[0]] * (1.0, -1.0) * px_per_mm + origin_px
            raise FoliageError(f'blade {number} folds near px ({where[0]:.0f}, {where[1]:.0f}): it is wider there than '
                               'its curl; narrow it or split it')
        total += np.abs(area).sum()
        pieces += [q if s > 0 else q[::-1] for q, s in zip(quad, area) if abs(s) > 1e-9]
    covered = m3d.CrossSection(pieces, m3d.FillRule.Positive).area()
    if total > OVERLAP * covered:
        raise FoliageError(f'blade {number} lies over itself ({total - covered:.1f} mm2 twice): split it at the crossing '
                           'and give the upper part a higher layer')


def _half(w: float, roll: float, style: Style):
    """(whole half width, edge roll, width of the face, where the face has a crease) of one side."""
    r = min(max(roll, MIN_EDGE_ROLL), w / 3)
    marks = [style.ridge_half_mm]
    for k in range(style.flutes):
        c = (k + 1) / (style.flutes + 1) * w
        marks += [c - style.flute_half_mm, c, c + style.flute_half_mm]
    return w, r, w - 2 * r, marks


def _profile(top: float, side, counts: int, style: Style, ridge: float) -> np.ndarray:
    """One half, from the midrib out to the foot: (distance, height)."""
    w, r, face, marks = side
    d = np.sort(np.r_[np.linspace(0, face, counts), np.clip(marks, 0, face)])
    z = top + style.cup_mm * (d / w) ** 2 + ridge * np.clip(1 - d / style.ridge_half_mm, 0, None) \
        - style.hollow_mm * np.sin(np.pi * d / face)
    for k in range(style.flutes):
        c = (k + 1) / (style.flutes + 1) * w
        z -= style.flute_mm * np.clip(1 - np.abs(d - c) / style.flute_half_mm, 0, None)
    edge = z[-1]
    turn = np.linspace(np.pi, 0, ARC + 1)[1:]
    out = [np.stack([d, z], 1), np.stack([w - r + r * np.cos(turn), edge + r * np.sin(turn)], 1)]
    if style.lip_mm > 0:
        under = max(edge - style.wall_mm, 0.0)
        set_back = min(style.lip_mm, w / 2)
        out.append(np.array([(w, under), (w - set_back, under), (w - set_back, -style.back_mm)]))
    else:
        out.append(np.array([(w, -style.back_mm)]))
    return np.concatenate(out)


def _solid(blade: Blade, px_per_mm: float, origin_px, style: Style, number: int) -> m3d.Manifold:
    if blade.layer < 0:
        raise FoliageError(f'blade {number}: layer {blade.layer}: layers count from 0')
    middle, left, right = _rows(blade, px_per_mm, origin_px, style, number)
    _flat_check(middle, left, right, number, px_per_mm, origin_px)
    half = [np.linalg.norm(e - middle, axis=1) for e in (left, right)]
    counts = [max(int(np.ceil(h.max() / ACROSS)), 4) for h in half]
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(middle, axis=0), axis=1))]
    rings, flat = [], []
    low = 0.35 + 0.65 * _point(middle, style)                      # the tip stands at a third of the blade's height
    for i, share in enumerate(run / run[-1]):
        top = style.rise_mm + blade.layer * style.layer_mm + np.interp(share, (0, 1), style.tilt_mm) \
            + style.arch_mm * np.sin(np.pi * share)
        top *= low[i]
        ridge = style.ridge_mm * (min((1 - share) / style.fade, 1.0) if style.fade > 0 else 1.0)
        width = half[0][i] + half[1][i]                            # a narrow blade takes a shallower midrib and hollow
        ridge = min(ridge, DEEPEST * width)
        cut = replace(style, hollow_mm=min(style.hollow_mm, DEEPEST * width))
        halves = [_profile(top, _half(h[i], roll, cut), n, cut, ridge) for h, roll, n in zip(half, blade.roll_mm, counts)]
        section = np.concatenate([halves[0][::-1] * (-1.0, 1.0), halves[1][1:]])
        d = section[:, 0]
        plan = np.where(d[:, None] < 0, middle[i] + (-d / half[0][i])[:, None] * (left[i] - middle[i]),
                        middle[i] + (d / half[1][i])[:, None] * (right[i] - middle[i]))
        rings.append(np.column_stack([plan, section[:, 1]]))
        flat.append(section)
    n, m = len(rings), len(rings[0])
    a = (np.arange(n - 1)[:, None] * m + np.arange(m)).ravel()
    b = (np.arange(n - 1)[:, None] * m + (np.arange(m) + 1) % m).ravel()
    faces = [np.stack([a, b, b + m], 1), np.stack([a, b + m, a + m], 1)]
    for i, flip in ((0, False), (n - 1, True)):                  # the caps: the section runs clockwise
        cap = np.asarray(m3d.triangulate([flat[i][::-1]]), np.int64)
        cap = (m - 1 - cap) + i * m
        faces.append(cap[:, ::-1] if flip else cap)
    mesh = trimesh.Trimesh(np.concatenate(rings), np.concatenate(faces), process=False)
    if mesh.volume < 0:
        mesh.invert()
    solid = m3d.Manifold(m3d.Mesh64(np.array(mesh.vertices, np.float64), np.array(mesh.faces, np.uint64)))
    if solid.status() != m3d.Error.NoError or solid.is_empty():
        raise FoliageError(f'blade {number}: no closed solid ({solid.status().name}): check its edges do not cross')
    return solid


def _manifold(mesh: trimesh.Trimesh) -> m3d.Manifold:
    return m3d.Manifold(m3d.Mesh64(np.array(mesh.vertices, np.float64), np.array(mesh.faces, np.uint64)))


def build(blades, px_per_mm: float, origin_px, style: Style = Style(), plate=None) -> trimesh.Trimesh:
    """One closed solid. blades: in any order, `layer` says what lies over what. plate: an outline (px) filled solid under
    the ground, to join blades that do not touch."""
    parts = [_solid(b, px_per_mm, origin_px, style, i) for i, b in enumerate(blades)]
    if plate is not None:
        outline = _to_mm(plate, px_per_mm, origin_px)
        parts.append(m3d.CrossSection([outline], m3d.FillRule.EvenOdd).extrude(style.back_mm)
                     .translate((0, 0, -style.back_mm)))
    whole = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add).simplify(1e-4)
    # a lip can seal a hollow where leaves meet (it comes apart as a body of negative volume): nothing cast stays empty
    bodies = [q for q in whole.decompose() if q.volume() > 0]
    if len(bodies) != 1:
        raise FoliageError(f'{len(bodies)} separate bodies: give a plate, or trace the blades so that they overlap')
    out = bodies[0].to_mesh64()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)


def drawn(photo: Image.Image, blades) -> Image.Image:
    """The traced edges over the photo they were read on. Look before building: each pair of lines must sit on the outer
    edges of its leaf, its dark rim included, not on the bright face inside them."""
    out = photo.convert('RGB')
    d = ImageDraw.Draw(out)
    at = np.linspace(0, 1, 400)
    for blade in blades:
        for edge in (blade.left, blade.right):
            d.line([tuple(p) for p in _curve(np.asarray(edge, float), at)], fill=(255, 0, 0), width=1)
    return out


def outline_miss(solid: trimesh.Trimesh, points, px_per_mm: float, origin_px) -> dict:
    """How far (mm) each traced point lies from the outline of the solid seen from the front. It measures the build against
    the trace, not the trace against the photo: judge that by looking."""
    loops = _manifold(solid).project().to_polygons()
    a = np.concatenate([np.asarray(q) for q in loops])
    b = np.concatenate([np.roll(np.asarray(q), -1, 0) for q in loops])
    p = _to_mm(points, px_per_mm, origin_px)
    ab = b - a
    t = np.clip(((p[:, None] - a) * ab).sum(-1) / np.maximum((ab ** 2).sum(-1), 1e-12), 0, 1)
    miss = np.linalg.norm(p[:, None] - (a + t[..., None] * ab), axis=-1).min(1)
    return {'mean': float(miss.mean()), 'p95': float(np.percentile(miss, 95)), 'max': float(miss.max())}
