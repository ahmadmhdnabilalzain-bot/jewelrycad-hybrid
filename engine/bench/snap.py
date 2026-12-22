"""A hand trace snapped to the wire's edges in the photo, and the wire's width in mm along it.

    res = snap_all(photo, cam, Finger(9.66), {'A': [(1236, 248), ...], 'B': ...})  # traced pixels, or wires.Wire
    print(*(r.summary() for r in res), sep='\n')
    picture(photo, res).save('snap.png')                         # LOOK: red edge marks must sit on the wire's edges

Trace every wire that runs beside another and pass them all: a reading that has another traced wire between its edges
is dropped, which one line alone cannot know.

The edges read are the outline of the metal in a cut-out photo: its alpha, and the holes of openwork that a cut-out
painted pure black instead of cutting them. Highlights and shading inside a wire do not count. Where an edge of the wire meets other metal (a joint, a crossing, a wire on the band) there is no outline:
that point is not read, and its reason says why. Nothing is filled in.

The width is what the lens sees across the wire, turned into mm for a section `height_ratio` times as high as wide
(1 = round wire): seen obliquely a wire shows part of its height as well as its width.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import (
    binary_dilation,
    gaussian_filter,
    gaussian_filter1d,
    label,
    map_coordinates,
)

from .camera import photo_mask
from .trace import _photo, to_chart
from .wires import Wire

SAMPLE_PX = 0.5              # steps along the line across the wire
SIDE_DEG = 30.0              # an edge turned further than this from the trace is not this wire's side
NEAR_MM = 0.6                # neighbours within this length along the wire judge a reading
WIDTH_JUMP = 0.20            # of the neighbours' width: more is another part of the metal
MIDDLE_JUMP = 0.25           # the same for the middle
WIDEST = 1.4                 # of the wire's median width: more has other metal beside it
MIN_RUN = 3                  # readings in a row: fewer are chance
PAINTED = 2                  # a pixel no brighter than this is paint: rendered or photographed metal is never that black
PAINTED_PX = 40              # painted pixels in one patch: fewer are not a hole
RIM_PX = 2                   # the blurred rim of a painted hole
HALF_METAL = 90              # brightness half way from paint to metal: where a rim pixel counts as half metal

MERGED = 'an edge runs into other metal (joint, crossing, band)'
OFF = 'no metal near the trace: trace closer to the wire'
TWO = 'two wires equally near the trace: trace closer to the one meant'
TURNED = 'the edge does not run along the trace (joint, tip or crossing)'
JUMP = 'width or middle jumps against its neighbours'
FEW = 'fewer than 3 readings in a row'
WIDE = 'much wider than the rest of this wire: other metal beside it'
SHARED = 'another traced wire lies between these edges'
OUTSIDE = 'the line across the wire leaves the photo'


@dataclass(frozen=True)
class Snapped:
    """One row per station along the trace. Where `reason` is not '', the point was not read: its values are NaN."""
    name: str
    at_mm: np.ndarray            # length along the trace
    points: np.ndarray           # (n, 2) the wire's middle, chart (s, v) mm
    width_mm: np.ndarray
    width_px: np.ndarray         # as seen in the photo, across the wire
    reason: tuple[str, ...]
    trace_px: np.ndarray         # (n, 2)
    edges_px: np.ndarray         # (n, 2 edges, xy)

    @property
    def read(self) -> np.ndarray:
        return np.array([not r for r in self.reason])

    def summary(self) -> str:
        ok = self.read
        lines = [f'{self.name}: read {ok.sum()} of {len(ok)} points over {self.at_mm[-1]:.1f} mm']
        if ok.any():
            w = self.width_mm[ok]
            lines[0] += (f'; width median {np.median(w):.2f} mm (10-90 %: {np.percentile(w, 10):.2f}-'
                         f'{np.percentile(w, 90):.2f})')
        else:
            lines[0] += ('. Trace within search_mm of the wire and pick a stretch with background on both sides; a wire '
                         'wider than max_width_mm needs it raised')
        for why, n in Counter(r for r in self.reason if r).most_common():
            lines.append(f'  not read, {n}: {why}')
        return '\n'.join(lines)


@dataclass(frozen=True)
class _Stations:
    """The traced line cut into stations: chart (s, v), height above the chart, and place in the photo."""
    cam: object
    chart: object
    sv: np.ndarray
    lift: np.ndarray
    at_mm: np.ndarray

    def pixels(self, sv, h_extra=0.0) -> np.ndarray:
        return self.cam.project(self.chart.place(sv[:, 0], sv[:, 1], self.lift + h_extra))[0]

    def to_sv(self, target_px: np.ndarray) -> np.ndarray:
        """The chart points that show at `target_px` (Newton's method from the trace)."""
        sv, eps = self.sv.copy(), 1e-3
        for _ in range(3):
            at = self.pixels(sv)
            jac = np.stack([(self.pixels(sv + d) - at) / eps for d in (np.array([eps, 0]), np.array([0, eps]))], -1)
            sv = sv + np.linalg.solve(jac, (target_px - at)[..., None])[..., 0]
        return sv

    def mm_per_px(self, normal_px: np.ndarray, height_ratio: float) -> np.ndarray:
        """mm of wire width per px of width seen along `normal_px`."""
        p = self.chart.place(self.sv[:, 0], self.sv[:, 1], self.lift)
        up = self.chart.normal(self.sv[:, 0], self.sv[:, 1])
        side = np.cross(up, np.gradient(p, axis=0))
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        at, eps = self.cam.project(p)[0], 1e-3
        a, b = (((self.cam.project(p + eps * e)[0] - at) / eps * normal_px).sum(1) for e in (side, up))
        return 1 / np.hypot(a, height_ratio * b)


def _stations(cam, chart, wire: Wire, step_mm: float) -> _Stations:
    c = wire.curve()
    p = chart.place(c[:, 0], c[:, 1], c[:, 4])
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    at = np.linspace(0, along[-1], max(round(along[-1] / step_mm) + 1, MIN_RUN))
    s, v, lift = (np.interp(at, along, c[:, k]) for k in (0, 1, 4))
    return _Stations(cam, chart, np.stack([s, v], 1), lift, at)


def _metal(im: Image.Image) -> np.ndarray:
    """How much of each pixel is metal, 0..1."""
    photo_mask(im)                                       # raises on a photo that is not cut out
    rgba = np.asarray(im, np.float32)
    alpha, bright = rgba[..., 3] / 255, rgba[..., :3].max(-1)
    patches, _ = label((bright <= PAINTED) & (alpha >= 0.5))
    size = np.bincount(patches.ravel())
    size[0] = 0
    holes = size[patches] >= PAINTED_PX
    rim = binary_dilation(holes, iterations=RIM_PX)
    return np.where(rim, np.minimum(alpha, np.clip(bright / (2 * HALF_METAL), 0, 1)), alpha)


def _normals(px: np.ndarray) -> np.ndarray:
    t = np.gradient(px, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
    return np.stack([-t[:, 1], t[:, 0]], 1)


def _runs(a: np.ndarray, t: np.ndarray) -> list[tuple[float | None, float | None]]:
    """The stretches of metal along one line across the wire: (start, end) offsets; None: it goes on past the line."""
    inside = a >= 0.5
    flips = np.nonzero(inside[1:] != inside[:-1])[0]
    cross = t[flips] + (0.5 - a[flips]) / (a[flips + 1] - a[flips]) * SAMPLE_PX
    ends = ([None] if inside[0] else []) + list(cross) + ([None] if inside[-1] else [])
    return list(zip(ends[::2], ends[1::2], strict=True))


def _gap(run, t: np.ndarray) -> float:
    lo, hi = (t[0] if run[0] is None else run[0]), (t[-1] if run[1] is None else run[1])
    return max(lo, -hi, 0.0)


def _across(a: np.ndarray, t: np.ndarray, search_px: float, max_px: float) -> tuple[float, float, str]:
    """(low edge, high edge, why not) on one line across the wire."""
    runs = sorted(_runs(a, t), key=lambda r: _gap(r, t))
    if not runs or _gap(runs[0], t) > search_px:
        return np.nan, np.nan, OFF
    if len(runs) > 1 and _gap(runs[0], t) > 0 and _gap(runs[1], t) - _gap(runs[0], t) < 2:
        return np.nan, np.nan, TWO
    lo, hi = runs[0]
    if lo is None or hi is None or hi - lo > max_px:
        return np.nan, np.nan, MERGED
    return lo, hi, ''


def _measure(alpha, slope, px, normal, search_px, max_px) -> tuple[np.ndarray, list[str]]:
    """(n, 2) edge offsets along each station's normal, and why a station has none."""
    edges, why = np.full((len(px), 2), np.nan), []
    for i, (p, m) in enumerate(zip(px, normal)):
        reach = max_px[i] + search_px[i]
        t = np.arange(-reach, reach + SAMPLE_PX, SAMPLE_PX)
        line = p + t[:, None] * m
        if (line < 0).any() or (line > np.array(alpha.shape[::-1]) - 1).any():
            why.append(OUTSIDE)
            continue
        lo, hi, reason = _across(map_coordinates(alpha, line.T[::-1], order=1), t, search_px[i], max_px[i])
        if not reason:
            at = (p + np.array([lo, hi])[:, None] * m).T[::-1]
            g = np.stack([map_coordinates(s, at, order=1) for s in slope], 1)
            cos = np.abs(g @ m) / (np.linalg.norm(g, axis=1) + 1e-12)
            if cos.min() < np.cos(np.radians(SIDE_DEG)):
                reason = TURNED
        why.append(reason)
        if not reason:
            edges[i] = lo, hi
    return edges, why


def _judge(edges: np.ndarray, why: list[str], at_mm: np.ndarray) -> None:
    """Drop, in place, readings that disagree with their neighbours along the wire, and lone ones."""
    ok = np.array([not r for r in why])
    mid, width = edges.mean(1), edges[:, 1] - edges[:, 0]
    bad = []
    for i in np.nonzero(ok)[0]:
        near = ok & (np.abs(at_mm - at_mm[i]) <= NEAR_MM)
        w = np.median(width[near])
        if abs(width[i] - w) > WIDTH_JUMP * w or abs(mid[i] - np.median(mid[near])) > MIDDLE_JUMP * w:
            bad.append(i)
    for i in bad:
        why[i], edges[i] = JUMP, np.nan
    ok = np.array([not r for r in why])
    if ok.any():
        for i in np.nonzero(ok & (width > WIDEST * np.median(width[ok])))[0]:
            why[i], edges[i] = WIDE, np.nan
    run = []
    for i in range(len(why) + 1):
        if i < len(why) and not why[i]:
            run.append(i)
            continue
        if len(run) < MIN_RUN:
            for k in run:
                why[k], edges[k] = FEW, np.nan
        run = []


def snap(photo, cam, chart, line, *, name: str | None = None, height_ratio: float | None = None,
         max_width_mm: float = 1.6, search_mm: float = 0.6, step_mm: float = 0.1) -> Snapped:
    """line: photo pixels (k, 2) along the wire's middle, or a wires.Wire on `chart` (its height/width then gives
    height_ratio; for pixels it is 1, a round wire). max_width_mm: more metal than this across is not one wire.
    search_mm: how far beside the wire the trace may run. A line of which nothing can be read comes back with every
    point's reason."""
    im = photo if isinstance(photo, Image.Image) else Image.open(photo)
    if im.size != (cam.width, cam.height):
        raise ValueError(f'snap: the photo is {im.size} px, its camera {(cam.width, cam.height)}: use the photo that '
                         'the camera was fitted on')
    if isinstance(line, Wire):
        wire, ratio = line, float(np.mean(line.height) / np.mean(line.width))
    else:
        px = np.asarray(line, float)
        if px.ndim != 2 or px.shape[1] != 2 or len(px) < 2:
            raise ValueError(f'snap {name or "trace"}: give at least two (x, y) photo pixels along the wire')
        wire, ratio = Wire(name or 'trace', to_chart(cam, chart, px)), 1.0
    name, ratio = name or wire.name, ratio if height_ratio is None else height_ratio
    st = _stations(cam, chart, wire, step_mm)

    alpha = _metal(im)
    smooth = gaussian_filter(alpha, 1.5)
    slope = np.gradient(smooth)[::-1]                    # d/dx, d/dy
    trace_px = st.pixels(st.sv)
    scale = np.linalg.norm(st.pixels(st.sv, 1.0) - trace_px, axis=1)
    scale = np.maximum(scale, cam.px_per_mm)             # px per mm; a height seen end-on would give none
    search, most = search_mm * scale, max_width_mm * scale

    px, normal = trace_px, _normals(trace_px)
    for last in (False, True):                           # the second pass stands square to the wire, not the trace
        edges, why = _measure(alpha, slope, px, normal, search, most)
        _judge(edges, why, st.at_mm)
        ok = np.array([not r for r in why])
        if not last and ok.any():
            shift = np.interp(st.at_mm, st.at_mm[ok], edges.mean(1)[ok])
            px = px + gaussian_filter1d(shift, 2)[:, None] * normal
            normal = _normals(px)

    edges_px = px[:, None] + edges[:, :, None] * normal[:, None]
    points = np.full_like(st.sv, np.nan)
    points[ok] = st.to_sv(np.where(ok[:, None], edges_px.mean(1), trace_px))[ok]
    width_px = edges[:, 1] - edges[:, 0]
    return Snapped(name, st.at_mm, points, width_px * st.mm_per_px(normal, ratio), width_px, tuple(why), trace_px,
                   edges_px)


def _crosses(a, b, line: np.ndarray) -> bool:
    """Does the polyline `line` cross the segment a-b?"""
    def side(p, q, r):
        return (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
    p, q = line[:-1], line[1:]
    return bool(((side(a, b, p) * side(a, b, q) <= 0) & (side(p, q, a) * side(p, q, b) < 0)).any())


def _drop(s: Snapped, lost: np.ndarray, why: str) -> Snapped:
    return replace(s, points=np.where(lost[:, None], np.nan, s.points), width_mm=np.where(lost, np.nan, s.width_mm),
                   width_px=np.where(lost, np.nan, s.width_px), edges_px=np.where(lost[:, None, None], np.nan, s.edges_px),
                   reason=tuple(why if x else r for x, r in zip(lost, s.reason)))


def snap_all(photo, cam, chart, lines: dict, **how) -> list[Snapped]:
    """snap() for every line, by name; then no reading may hold another of these wires between its edges."""
    got = [snap(photo, cam, chart, line, name=name, **how) for name, line in lines.items()]
    out = []
    for s in got:
        lost = np.array([ok and any(_crosses(*e, o.trace_px) for o in got if o is not s)
                         for ok, e in zip(s.read, s.edges_px)])
        out.append(_drop(s, lost, SHARED))
    return out


def picture(photo, snaps: list[Snapped], margin_px: int = 40, scale: int = 2) -> Image.Image:
    """The traced part of the photo enlarged: thin black = the trace, green = the snapped middle, red = the edges read,
    magenta = points not read. The number is the median width in mm."""
    base = _photo(photo)
    pts = np.concatenate([s.trace_px for s in snaps])
    x0, y0 = np.maximum(pts.min(0) - margin_px, 0).astype(int)
    x1, y1 = np.minimum(pts.max(0) + margin_px, base.size).astype(int)
    im = base.crop((x0, y0, x1, y1)).resize(((x1 - x0) * scale, (y1 - y0) * scale), Image.BICUBIC)
    d = ImageDraw.Draw(im)

    def at(q):
        return tuple((np.asarray(q) - (x0, y0)) * scale)

    def dot(q, r, colour):
        x, y = at(q)
        d.ellipse([x - r, y - r, x + r, y + r], fill=colour)
    for s in snaps:
        d.line([at(q) for q in s.trace_px], fill=(0, 0, 0), width=1)
        ok = s.read
        for i in np.nonzero(~ok)[0]:
            dot(s.trace_px[i], 1.5 * scale, (255, 0, 255))
        for i in np.nonzero(ok)[0]:
            for q in s.edges_px[i]:
                dot(q, scale, (230, 0, 0))
            dot(s.edges_px[i].mean(0), scale, (0, 150, 0))
        label = f'{s.name} {np.median(s.width_mm[ok]):.2f}' if ok.any() else f'{s.name} not read'
        d.text(at(s.trace_px[len(ok) // 2] + 6), label, fill=(0, 0, 160),
               font_size=11 * scale)
    return im
