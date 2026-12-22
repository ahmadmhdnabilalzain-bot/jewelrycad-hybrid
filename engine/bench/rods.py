"""Round bars that run free in space, as one closed solid with a fillet at every joint: prongs, baskets, galleries,
under-frames, cages, hooks.

    claw = Rod('claw 1', [(x, y, z), ...], diameter=[1.0, 1.1, 1.15])
    metal = solid([claw, Rod('ball 1', [tip], 1.28), ring('rail', 3.3, -.75, .8)], fillet=.12, step=.04)

A wire that lies on a surface or round the finger is easier in wires.py. Seats are cut afterwards by CAD.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh

from .wires import MAX_CELLS, SLAB, blend, surface

SPACING = 0.02               # mm between the samples of a bar's middle line


@dataclass(frozen=True)
class Rod:
    """points: (x, y, z) of the bar's middle; one point is a ball. diameter: one number, or one per point. closed: the
    line returns to its first point (a rail). Ends are round."""
    name: str
    points: object
    diameter: object = 1.0
    closed: bool = False

    def line(self) -> np.ndarray:
        """Rows of x, y, z, radius along the bar, SPACING apart."""
        from scipy.interpolate import splev, splprep
        p = np.asarray(self.points, float)
        if p.ndim != 2 or p.shape[1] != 3:
            raise ValueError(f'bar {self.name}: points must be rows of (x, y, z)')
        d = np.broadcast_to(np.asarray(self.diameter, float), len(p))
        if len(p) == 1:
            return np.array([[*p[0], d[0] / 2]])
        if self.closed:
            p, d = np.vstack([p, p[:1]]), np.append(d, d[0])
        tck, u = splprep(p.T, s=0, k=min(3, len(p) - 1), per=self.closed)
        length = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
        t = np.linspace(0, 1, max(8, int(1.3 * length / SPACING)))
        return np.stack([*splev(t, tck), np.interp(t, u, d) / 2], 1)


def ring(name: str, radius: float, z: float, diameter: float, n: int = 48) -> Rod:
    """A round rail about the z axis."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return Rod(name, np.stack([radius * np.cos(a), radius * np.sin(a), np.full(n, float(z))], 1), diameter, True)


def solid(rods, fillet: float = 0.12, step: float = 0.05, base=None) -> trimesh.Trimesh:
    """One closed mesh, facets about `step` mm. base: anything with `bounds` and `distance(points)` (wires.RingBand).
    Raises when it is not one closed body, naming the loose piece and its place."""
    from scipy.spatial import cKDTree
    lines = [r.line() for r in rods]
    pad = 3 * step + fillet
    lo = np.min([(c[:, :3] - c[:, 3:]).min(0) for c in lines] + ([base.bounds[0]] if base else []), 0) - pad
    hi = np.max([(c[:, :3] + c[:, 3:]).max(0) for c in lines] + ([base.bounds[1]] if base else []), 0) + pad
    axes = [np.arange(a, b + step, step) for a, b in zip(lo, hi)]
    shape = [len(a) for a in axes]
    if np.prod(shape) > MAX_CELLS:
        raise ValueError(f'{np.prod(shape):,} grid cells: use a larger step than {step} mm')
    trees = [cKDTree(c[:, :3]) for c in lines]
    field = np.empty(shape, np.float32)
    for i in range(0, shape[0], SLAB):
        p = np.stack(np.meshgrid(axes[0][i:i + SLAB], *axes[1:], indexing='ij'), -1).reshape(-1, 3)
        d = base.distance(p) if base else np.full(len(p), 9.0)
        for c, tree in zip(lines, trees):
            far, k = tree.query(p, distance_upper_bound=c[:, 3].max() + 4 * fillet + 4 * step)
            ok = np.isfinite(far)
            d[ok] = blend(d[ok], far[ok] - c[k[ok], 3], fillet)
        field[i:i + SLAB] = d.reshape(-1, *shape[1:])
    return surface(field, lo, step, [r.name for r in rods])


def threaded_post(diameter: float, start: float, end: float, pitch: float = 0.25, depth: float = 0.06,
                  plain: float = 1.0) -> trimesh.Trimesh:
    """A bought screw post along Z from `start` to `end`, for the 3DM and the pictures (never cast). `plain`: the smooth
    length at `start` that sits in the casting. Pitch and depth: M1 coarse thread (ISO 261: 0.25 mm); measure on the photo."""
    length = abs(end - start)
    turns, around = np.arange(0, length + 1e-9, pitch / 8), 48
    phi = np.linspace(0, 2 * np.pi, around, endpoint=False)
    along, turn = np.meshgrid(turns, phi, indexing='ij')
    saw = np.abs((along / pitch - turn / (2 * np.pi)) % 1 - .5) * 2                      # 0 in the root, 1 on the crest
    fade = np.clip((along - plain) / pitch, 0, 1) * np.clip((length - along) / pitch, 0, 1)
    r = diameter / 2 - depth * (1 - saw) * fade - .15 * diameter * np.clip(1 - (length - along) / (.2 * diameter), 0, 1)
    z = start + np.sign(end - start) * along
    pts = np.stack([r * np.cos(turn), r * np.sin(turn), z], -1).reshape(-1, 3)
    a = (np.arange(len(turns) - 1)[:, None] * around + np.arange(around)).ravel()
    b = (np.arange(len(turns) - 1)[:, None] * around + (np.arange(around) + 1) % around).ravel()
    faces = [np.stack([a, b, a + around], 1), np.stack([b, b + around, a + around], 1)]
    first, last = len(pts), len(pts) + 1
    ring, top = np.arange(around), (len(turns) - 1) * around
    faces += [np.stack([np.full(around, first), np.roll(ring, -1), ring], 1),
              np.stack([np.full(around, last), top + ring, top + np.roll(ring, -1)], 1)]
    mesh = trimesh.Trimesh(np.vstack([pts, [[0, 0, start], [0, 0, z[-1, 0]]]]), np.vstack(faces), process=False)
    trimesh.repair.fix_normals(mesh)
    return mesh
