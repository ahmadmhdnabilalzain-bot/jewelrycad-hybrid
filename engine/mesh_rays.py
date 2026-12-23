"""Exact ray crossings of a closed triangle mesh on a regular grid of rays, in numpy, without a ray library.

Two grids, both for engine/final_check.py:
    lattice(triangles, step)              parallel rays along +Z: how many times metal covers each place (winding), so a
                                          volume counted twice, or a shell turned inside out, is seen and located
    radial(triangles, d_theta, step)      rays from the finger axis (+Y through the origin) outwards: the wall of a band at
                                          every angle and across its width

A ray's winding number rises by one where it enters the surface and falls by one where it leaves; metal is winding >= 1.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

CHUNK = 2_000_000       # ray-triangle candidates tested at once (about 500 MB of temporaries)
OFFSET = 0.3819660113   # the grid's sub-step offset: no ray runs along a face edge of an axis-aligned model


@dataclass
class Crossings:
    """Crossings sorted by ray, then by distance. winding[i] is the winding number just after crossing i."""
    ray: np.ndarray
    dist: np.ndarray
    winding: np.ndarray
    n_rays: int
    open_rays: int      # rays whose winding does not return to 0: the surface is open or was cut there

    def spans(self):
        """(ray, start, end, winding) of every stretch between two successive crossings of one ray."""
        same = self.ray[1:] == self.ray[:-1]
        i = np.flatnonzero(same)
        return self.ray[i], self.dist[i], self.dist[i + 1], self.winding[i]

    def runs(self):
        """(ray, start, end) of every unbroken stretch of metal (winding >= 1)."""
        before = np.r_[0, self.winding[:-1]]
        before[np.r_[True, self.ray[1:] != self.ray[:-1]]] = 0
        enter = np.flatnonzero((before < 1) & (self.winding >= 1))
        leave = np.flatnonzero((before >= 1) & (self.winding < 1))
        if len(enter) != len(leave):    # an open ray: keep the rays that close
            ok = np.isin(np.arange(self.n_rays), self._unbalanced(), invert=True)
            enter, leave = enter[ok[self.ray[enter]]], leave[ok[self.ray[leave]]]
        return self.ray[enter], self.dist[enter], self.dist[leave]

    def _unbalanced(self):
        last = np.r_[self.ray[1:] != self.ray[:-1], True]
        return self.ray[last][self.winding[last] != 0]


def _expand(lo, hi):
    """(owner, a, b) for every integer pair in the boxes lo[i]..hi[i] (inclusive, two columns)."""
    n = np.maximum(hi - lo + 1, 0)
    count = n[:, 0] * n[:, 1]
    own = np.repeat(np.arange(len(lo)), count)
    k = np.arange(int(count.sum())) - np.repeat(np.cumsum(count) - count, count)
    return own, lo[own, 0] + k // n[own, 1], lo[own, 1] + k % n[own, 1]


def _batches(lo, hi):
    count = np.prod(np.maximum(hi - lo + 1, 0), axis=1)
    live = np.flatnonzero(count)
    if not len(live):
        return []
    edges = np.flatnonzero(np.diff(np.cumsum(count[live]) // CHUNK)) + 1
    return np.split(live, edges)


def _side(direction, aside, p, q):
    """Which side of the edge p-q the ray passes: > 0 or < 0, never 0 for an edge that has a length across the ray. A ray
    straight through an edge or a corner is read as if it ran a hair beside it, by the same hair for every triangle there:
    exactly one of the two that share the edge is hit. Swapping p and q only turns the sign."""
    side = np.einsum('ij,ij->i', direction, np.cross(p, q))
    on = np.flatnonzero(side == 0)
    if len(on):
        d, u, along = direction[on], aside[on], (p - q)[on]
        first = np.einsum('ij,ij->i', np.cross(d, u), along)        # a hair along `aside`
        then = np.einsum('ij,ij->i', np.cross(d, np.cross(d, u)), along)          # and a hair of that hair square to it
        side[on] = np.sign(np.where(first != 0, first, then))
    return side


def _hit(tri, origin, direction, aside):
    """(hit mask, distance, +1 entering / -1 leaving) of one ray per triangle. aside: a direction square to each ray, the
    same for every triangle that ray is tested with."""
    a, b, c = tri[:, 0] - origin, tri[:, 1] - origin, tri[:, 2] - origin
    ea, eb, ec = _side(direction, aside, b, c), _side(direction, aside, c, a), _side(direction, aside, a, b)
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    total = np.einsum('ij,ij->i', direction, normal)
    hit = (((ea > 0) & (eb > 0) & (ec > 0)) | ((ea < 0) & (eb < 0) & (ec < 0))) & (total != 0)
    dist = np.einsum('ij,ij->i', a, normal)[hit] / total[hit]
    return hit, dist, np.where(ea[hit] < 0, 1, -1)


def _sorted(ray, dist, sign, n_rays) -> Crossings:
    order = np.lexsort((dist, ray))
    ray, dist, sign = ray[order], dist[order], sign[order]
    total = np.cumsum(sign)
    first = np.r_[True, ray[1:] != ray[:-1]] if len(ray) else np.zeros(0, bool)
    base = (total - sign)[first]
    winding = total - np.repeat(base, np.diff(np.r_[np.flatnonzero(first), len(ray)]))
    last = np.r_[ray[1:] != ray[:-1], True] if len(ray) else first
    return Crossings(ray, dist, winding, n_rays, int((winding[last] != 0).sum()))


def _collect(tri, lo, hi, rays_of, n_rays) -> Crossings:
    out = []
    for batch in _batches(lo, hi):
        own, i, j = _expand(lo[batch], hi[batch])
        ray, origin, direction, aside = rays_of(i, j)
        hit, dist, sign = _hit(tri[batch[own]], origin, direction, aside)
        out.append((ray[hit], dist, sign))
    if not out:
        return _sorted(np.zeros(0, np.int64), np.zeros(0), np.zeros(0, np.int64), n_rays)
    return _sorted(*(np.concatenate(x) for x in zip(*out)), n_rays)


def lattice(tri: np.ndarray, step: float) -> tuple[Crossings, np.ndarray]:
    """Rays along +Z on a step x step grid over the whole mesh. Returns the crossings (dist = z) and each ray's x, y."""
    xy = tri[:, :, :2]
    org = xy.min((0, 1)) - step * OFFSET
    nx, ny = (np.ceil((xy.max((0, 1)) - org) / step).astype(int) + 1)
    lo = np.ceil((xy.min(1) - org) / step).astype(np.int64)
    hi = np.floor((xy.max(1) - org) / step).astype(np.int64)

    def rays_of(i, j):
        o = np.column_stack([org[0] + i * step, org[1] + j * step, np.zeros(len(i))])
        return i * ny + j, o, np.broadcast_to([0.0, 0.0, 1.0], o.shape), np.broadcast_to([0.0, 1.0, 0.0], o.shape)

    i, j = np.divmod(np.arange(nx * ny), ny)
    return _collect(tri, lo, hi, rays_of, int(nx * ny)), np.column_stack([org[0] + i * step, org[1] + j * step])


@dataclass
class RadialGrid:
    crossings: Crossings
    theta: np.ndarray   # radians, 0 = +X, pi/2 = +Z
    y: np.ndarray

    @property
    def shape(self):
        return len(self.theta), len(self.y)


def radial(tri: np.ndarray, d_theta: float, step: float) -> RadialGrid:
    """Rays from the +Y axis outwards, one per d_theta (radians) and per `step` of the width."""
    n_t = int(round(2 * math.pi / d_theta))
    d_theta = 2 * math.pi / n_t
    y0 = float(tri[:, :, 1].min()) - step * OFFSET
    n_y = int(math.ceil((float(tri[:, :, 1].max()) - y0) / step)) + 1
    ang = np.arctan2(tri[:, :, 2], tri[:, :, 0])
    rel = ang - ang[:, :1]
    ang = ang[:, :1] + (rel + math.pi) % (2 * math.pi) - math.pi     # a triangle across +-180 deg stays in one piece
    shift = OFFSET * d_theta
    lo = np.column_stack([np.ceil((ang.min(1) - shift) / d_theta), np.ceil((tri[:, :, 1].min(1) - y0) / step)])
    hi = np.column_stack([np.floor((ang.max(1) - shift) / d_theta), np.floor((tri[:, :, 1].max(1) - y0) / step)])

    def rays_of(i, j):
        th = shift + i * d_theta
        o = np.column_stack([np.zeros(len(i)), y0 + j * step, np.zeros(len(i))])
        return ((i % n_t) * n_y + j, o, np.column_stack([np.cos(th), np.zeros(len(i)), np.sin(th)]),
                np.broadcast_to([0.0, 1.0, 0.0], o.shape))

    cross = _collect(tri, lo.astype(np.int64), hi.astype(np.int64), rays_of, n_t * n_y)
    return RadialGrid(cross, shift + np.arange(n_t) * d_theta, y0 + np.arange(n_y) * step)
