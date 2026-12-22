"""Scrolls, vines, openwork and bands as one closed solid with a fillet at every joint.

    curves = [Wire('A', points, width=.70, height=.92), ...]            # points: (s, v) mm on the chart
    metal = solid(Finger(9.66), curves, base=RingBand(17.35, width=1.1, thickness=1.0), fillet=.12, step=.04)

Everything is one distance field, so wires that meet flow into each other as cast metal does: no seams, no needles, no
edge that a caster has to clean. Exact parts (bore, seats, bails, posts) are cut or added afterwards by CAD.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh

SAMPLES = 400                # points along a wire
SHAPE = 2.2                  # section: 2 = ellipse, higher = squarer
BAND_CORNER = 0.38           # mm, corner radius of the band's outside edges
BORE_SPARE = 0.4             # mm of metal inside the finger hole, so that the exact cut leaves no skin
SLAB = 40                    # grid layers worked at once (memory)
MAX_CELLS = 120_000_000


@dataclass(frozen=True)
class Wire:
    """points: (s, v) of the wire's middle on the chart; width along the chart, height across it: one number, or one per
    point (a tapering tendril); lift: height of the middle above the chart, the same way (a wire crossing over another)."""
    name: str
    points: object
    width: object = 0.70
    height: object = 0.92
    lift: object = 0.0
    smooth: float = 0.004        # mm^2 that the curve may leave the traced points by, in all; 0 = exactly through them

    def curve(self) -> np.ndarray:
        """SAMPLES rows of s, v, half width, half height, lift."""
        from scipy.interpolate import splev, splprep
        p = np.asarray(self.points, float)
        if len(p) < 2 or p.shape[1] != 2:
            raise ValueError(f'wire {self.name}: at least two (s, v) points')
        tck, u = splprep(p.T, s=self.smooth, k=min(3, len(p) - 1))
        t = np.linspace(0, 1, SAMPLES)
        rest = [np.interp(t, u, np.broadcast_to(np.asarray(q, float), len(p))) for q in (self.width, self.height, self.lift)]
        return np.stack([*splev(t, tck), rest[0] / 2, rest[1] / 2, rest[2]], 1)


def layered(name: str, corners, width: float, height: float, over: float, crown: float, closed: bool = False,
            drop: float = 0.0) -> list[Wire]:
    """A rounded wire (width x height) with a narrower one, `over` wide, lying on it: its round top stands `crown` over the
    wire below, so a line of shadow runs along both sides. The highest point lies `drop` under the chart. Each side
    between two corners is a wire of its own: a lattice keeps its corners, one long wire would round them."""
    p = np.asarray(corners, float)
    ends = np.vstack([p, p[:1]]) if closed else p
    tall = 2 * crown + 0.1                       # the upper wire's middle lies just inside the lower one
    return [Wire(f'{name} {i} {part}', (a, b), w, h, lift - drop, 0.0)
            for i, (a, b) in enumerate(zip(ends[:-1], ends[1:]))
            for part, w, h, lift in (('under', width, height, -crown - height / 2), ('over', over, tall, -tall / 2))]


@dataclass(frozen=True)
class RingBand:
    """A plain band: width and thickness at the head and at the back (mm), rounded outside edges."""
    bore_mm: float
    width: float
    thickness: float
    back_width: float | None = None
    back_thickness: float | None = None

    @property
    def bounds(self) -> np.ndarray:
        r = self.bore_mm / 2 + max(self.thickness, self.back_thickness or 0) + 0.2
        w = max(self.width, self.back_width or 0) / 2 + 0.2
        return np.array([[-r, -w, -r], [r, w, r]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        rr, r_in = np.hypot(p[..., 0], p[..., 2]), self.bore_mm / 2
        f = (1 + p[..., 2] / np.maximum(rr, 1e-6)) / 2
        w = (self.back_width or self.width) * (1 - f) + self.width * f
        t = (self.back_thickness or self.thickness) * (1 - f) + self.thickness * f
        c = min(BAND_CORNER, 0.45 * min(self.width, self.back_width or self.width))
        half = (t + BORE_SPARE) / 2
        a, b = np.abs(p[..., 1]) - (w / 2 - c), np.abs(rr - (r_in - BORE_SPARE + half)) - (half - c)
        return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - c


def blend(a, b, k: float):
    """The union of two distances with a fillet of about `k` mm where they meet."""
    return np.minimum(a, b) - np.maximum(k - np.abs(a - b), 0) ** 2 / (4 * k)


def _wire_distance(q: np.ndarray, tree, c: np.ndarray, reach: float) -> tuple[np.ndarray, np.ndarray]:
    """First-order distance to a wire of superellipse section: (rows of q within reach, their distance)."""
    d, i = tree.query(q[:, :2], distance_upper_bound=reach)
    ok = np.isfinite(d)
    d, w, h, dh = d[ok], c[i[ok], 2], c[i[ok], 3], q[ok, 2] - c[i[ok], 4]
    g = ((d / w) ** SHAPE + (np.abs(dh) / h) ** SHAPE) ** (1 / SHAPE)
    k1 = np.sqrt((d / w) ** 2 + (dh / h) ** 2) + 1e-6
    k2 = np.sqrt((d / w ** 2) ** 2 + (dh / h ** 2) ** 2) + 1e-6
    return ok, ((g - 1) * k1 / k2).astype(np.float32)


def _bounds(chart, curves, base, pad: float) -> np.ndarray:
    pts = [chart.place(c[:, 0] + a * c[:, 2], c[:, 1] + b * c[:, 2], c[:, 4] + e * c[:, 3])
           for c in curves for a in (-1, 1) for b in (-1, 1) for e in (-1, 1)]
    box = [np.stack([np.min([p.min(0) for p in pts], 0), np.max([p.max(0) for p in pts], 0)])] if pts else []
    box += [base.bounds] if base is not None else []
    return np.stack([np.min([b[0] for b in box], 0) - pad, np.max([b[1] for b in box], 0) + pad])


def solid(chart, wires, base=None, fillet: float = 0.12, step: float = 0.05) -> trimesh.Trimesh:
    """One closed mesh of the wires and the base, facets about `step` mm. Raises when it is not one closed body: a wire
    that touches nothing falls off in the flask."""
    from scipy.spatial import cKDTree
    curves = [w.curve() for w in wires]
    lo, hi = _bounds(chart, curves, base, 3 * step + fillet)
    axes = [np.arange(a, b + step, step, dtype=np.float32) for a, b in zip(lo, hi)]
    shape = [len(a) for a in axes]
    if np.prod(shape) > MAX_CELLS:
        raise ValueError(f'{np.prod(shape):,} grid cells: use a larger step than {step} mm')
    trees = [cKDTree(c[:, :2]) for c in curves]
    reach = [c[:, 2].max() + 4 * fillet + 4 * step for c in curves]
    field = np.empty(shape, np.float32)
    top = max([(c[:, 4] + c[:, 3]).max() for c in curves], default=0) + max(reach, default=0)
    low = min([(c[:, 4] - c[:, 3]).min() for c in curves], default=0) - max(reach, default=0)
    for i in range(0, shape[0], SLAB):
        p = np.stack(np.meshgrid(axes[0][i:i + SLAB], *axes[1:], indexing='ij'), -1)
        d = base.distance(p).astype(np.float32) if base is not None else np.full(p.shape[:-1], 9.0, np.float32)
        q = chart.read(p)
        near = (q[..., 2] < top) & (q[..., 2] > low)
        qn, w = q[near], np.full(int(near.sum()), 9.0, np.float32)
        for c, tree, r in zip(curves, trees, reach):
            ok, dw = _wire_distance(qn, tree, c, r)
            w[ok] = blend(w[ok], dw, fillet)
        d[near] = blend(d[near], w, fillet) if base is not None else w
        field[i:i + SLAB] = d
    return surface(field, lo, step, [w.name for w in wires])


def surface(field: np.ndarray, lo, step: float, names=()) -> trimesh.Trimesh:
    """The closed skin where a distance field is zero; `lo` is the place of its first grid point."""
    from skimage.measure import marching_cubes
    tiny = 1e-3 * step
    field[np.abs(field) < tiny] = tiny        # a surface through a grid point makes slivers that weld into bare edges
    v, f, _, _ = marching_cubes(field, 0, spacing=(step,) * 3)
    m = trimesh.Trimesh(v + lo, f[:, ::-1], process=False)
    if m.volume < 0:
        m.invert()
    return one_body(m, names)


def one_body(m: trimesh.Trimesh, names=()) -> trimesh.Trimesh:
    if not m.is_watertight:
        raise ValueError('the solid is not closed')
    parts = m.split(only_watertight=False)
    if len(parts) > 1:
        loose = [f'{abs(p.volume):.2f} mm3 at {p.centroid.round(1).tolist()}' for p in
                 sorted(parts, key=lambda p: -abs(p.volume))[1:]]
        raise ValueError(f'{len(parts)} separate bodies: joint missing at {"; ".join(loose[:5])} (wires {", ".join(names)})')
    return m


def finger_hole(bore_mm: float, length: float = 60.0):
    """The exact finger hole to cut last (a manifold3d cylinder along Y, 360 facets)."""
    import manifold3d
    return manifold3d.Manifold.cylinder(length, bore_mm / 2, bore_mm / 2, 360, True).rotate((90, 0, 0))
