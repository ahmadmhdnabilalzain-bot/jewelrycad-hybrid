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

from .wires import MAX_CELLS, SLAB, _without_pinholes, one_body, skin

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


def _join(d, n, e, m, fillet: float):
    """Distances d, e to two bodies with their outward directions n, m -> the union with a fillet, and its direction. The
    fillet belongs to a corner: where both skins run the same way (a ball on its prong, two bars end in end) it fades to
    nothing. A fillet there would swell the metal at every bar that joins, and four bars in one joint became a lump."""
    k = fillet * np.clip(1 - np.einsum('ij,ij->i', n, m), 1e-6, 1)
    share = np.clip(.5 + .5 * (e - d) / k, 0, 1)[:, None]                    # of the first body in the direction
    both = n * share + m * (1 - share)
    return (np.minimum(d, e) - np.maximum(k - np.abs(d - e), 0) ** 2 / (4 * k),
            both / np.maximum(np.linalg.norm(both, axis=1, keepdims=True), 1e-9))


def _outward(base, p, d, step: float) -> np.ndarray:
    """The direction away from `base` at p, whose distances d are known."""
    n = np.stack([base.distance(p + step * axis) - d for axis in np.eye(3)], 1)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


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
        d = np.asarray(base.distance(p), float) if base else np.full(len(p), 9.0)
        n = _outward(base, p, d, step) if base else np.zeros((len(p), 3))
        for c, tree in zip(lines, trees):
            reach = c[:, 3].max() + 4 * fillet + 4 * step
            # only the grid inside the bar's own box: a wide gallery of 30 bars was searched whole for each (162 s, now 64)
            x, y, z = (np.flatnonzero((a > c[:, j].min() - reach) & (a < c[:, j].max() + reach))
                       for j, a in enumerate((axes[0][i:i + SLAB], *axes[1:])))
            near = ((x[:, None, None] * shape[1] + y[:, None]) * shape[2] + z).ravel()
            far, k = tree.query(p[near], distance_upper_bound=reach)
            ok = np.isfinite(far)
            at, far, k = near[ok], far[ok], k[ok]
            away = p[at] - c[k, :3]
            away /= np.maximum(far[:, None], 1e-9)
            d[at], n[at] = _join(d[at], n[at], far - c[k, 3], away, fillet)
        field[i:i + SLAB] = d.reshape(-1, *shape[1:])
    return one_body(_without_pinholes(skin(field, lo, step)), [r.name for r in rods])


def threaded_post(diameter: float, start: float, end: float, pitch: float = 0.25, depth: float = 0.06,
                  plain: float = 1.0) -> trimesh.Trimesh:
    """A bought screw post along Z from `start` to `end`, for the 3DM and the pictures (never cast). `plain`: the smooth
    length at `start` that sits in the casting. Pitch and depth: M1 coarse thread (ISO 261: 0.25 mm); measure on the photo.
    The thread is right-handed whichever way the post points: a bought screw back goes onto no other."""
    length, way = abs(end - start), np.sign(end - start)
    turns, around = np.arange(0, length + 1e-9, pitch / 8), 48
    phi = np.linspace(0, 2 * np.pi, around, endpoint=False)
    along, turn = np.meshgrid(turns, phi, indexing='ij')
    saw = np.abs((along / pitch - way * turn / (2 * np.pi)) % 1 - .5) * 2                # 0 in the root, 1 on the crest
    fade = np.clip((along - plain) / pitch, 0, 1) * np.clip((length - along) / pitch, 0, 1)
    r = diameter / 2 - depth * (1 - saw) * fade - .15 * diameter * np.clip(1 - (length - along) / (.2 * diameter), 0, 1)
    z = start + way * along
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
