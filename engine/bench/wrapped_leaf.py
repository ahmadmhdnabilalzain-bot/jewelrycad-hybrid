"""A raised leaf or petal on any surface, its facets under the print-detail bar.

    place(t, across, lift) -> xyz     # t 0..1 base to tip, across: mm from the midrib, lift: mm over the surface
    solid = leaf(place, Leaf(half=1.2, height=.9, curl=.5))

For a turned collar, a bangle's side, a bail. Midrib, a groove each side, a raised rim; sinks `sink` mm to unite."""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

Place = Callable[[float, float, float], np.ndarray]

ACROSS_EDGE_MM = 0.08     # facet across the section: under the printer's 0.1 mm detail edge
ALONG_EDGE_MM = 0.09      # facet along the leaf, where it bends gently
FOOT_MM = 0.05            # the rim stands this far over the surface


@dataclass(frozen=True)
class Leaf:
    half: float             # mm, half the width at the broadest
    height: float           # mm the midrib stands over the surface at its highest
    curl: float = 0.0       # mm the tip turns up beyond that
    groove: float = 0.25    # floor of the grooves as a share of the midrib (1: no grooves)
    sink: float = 0.35      # mm under the surface

    def __post_init__(self) -> None:
        for name in ('half', 'height', 'sink'):
            if not getattr(self, name) > 0:
                raise ValueError(f'leaf: {name} must be over 0 mm, got {getattr(self, name)!r}')
        if self.curl < 0 or not 0 <= self.groove <= 1:
            raise ValueError(f'leaf: curl must be 0 mm or more and groove 0..1, got {self.curl!r} and {self.groove!r}')


def _width(f: np.ndarray, half: float) -> np.ndarray:
    """Narrow at the base, broad, then pointed."""
    return half * np.maximum(np.sin(math.pi * (.16 + .84 * f)), .05) ** .85


def _height(f: np.ndarray, shape: Leaf) -> np.ndarray:
    return shape.height * np.sin(math.pi * (.12 + .6 * f)) ** .7 + shape.curl * f ** 4


def _section(x: np.ndarray, groove: float) -> np.ndarray:
    """Height across (-1..1) as a share of the midrib's."""
    return (1 - x ** 8) * (groove + (1 - groove) * np.cos(math.pi * x) ** 2)


def _closed(rings: list[np.ndarray]) -> m3d.Manifold:
    """The solid through rings of equally many points, both ends capped."""
    m, n = len(rings), len(rings[0])
    verts = np.concatenate([*rings, rings[0].mean(0)[None], rings[-1].mean(0)[None]])
    i, j = np.meshgrid(np.arange(m - 1), np.arange(n), indexing='ij')
    a, b = i * n + j, i * n + (j + 1) % n
    j = np.arange(n)
    tri = np.concatenate([np.stack([a, b, b + n], -1).reshape(-1, 3), np.stack([a, b + n, a + n], -1).reshape(-1, 3),
                          np.c_[np.full(n, m * n), (j + 1) % n, j],
                          np.c_[np.full(n, m * n + 1), (m - 1) * n + j, (m - 1) * n + (j + 1) % n]]).astype(np.uint32)
    for faces in (tri, tri[:, ::-1]):               # `place` may be left- or right-handed
        solid = m3d.Manifold(m3d.Mesh(np.asarray(verts, np.float32), np.ascontiguousarray(faces)))
        if solid.status() == m3d.Error.NoError and solid.volume() > 0:
            return solid
    raise ValueError('leaf: the skin does not close to a solid; `place` folds over itself')


def leaf(place: Place, shape: Leaf) -> m3d.Manifold:
    """The leaf's solid on the surface that `place(t, across_mm, lift_mm)` describes."""
    spine = np.array([place(t, 0.0, float(h)) for t, h in zip(np.linspace(0, 1, 40), _height(np.linspace(0, 1, 40), shape))])
    length = float(np.linalg.norm(np.diff(spine, axis=0), axis=1).sum())
    f = np.linspace(0, 1, max(8, math.ceil(length / ALONG_EDGE_MM) + 1))
    # sine spacing: close at the two edges, where the section drops; the widest step, in the middle, is the edge limit
    # The step is taken from the section as it lies on the surface, not from `half`: a lifted leaf on a round form is wider.
    widest = max(zip(np.linspace(0, 1, 9), _width(np.linspace(0, 1, 9), shape.half)), key=lambda tw: tw[1])
    crest = float(_height(np.array(widest[0]), shape))
    probe = np.linspace(-1, 1, 81)
    across = np.array([place(widest[0], u * widest[1], FOOT_MM + crest * y) for u, y in zip(probe, _section(probe, shape.groove))])
    run = float(np.linalg.norm(np.diff(across, axis=0), axis=1).sum())
    count = max(17, math.ceil(math.pi * run / (2 * ACROSS_EDGE_MM)) + 1)
    x = np.sin(np.linspace(-math.pi / 2, math.pi / 2, count))
    side_count = max(3, math.ceil((FOOT_MM + shape.sink) / ACROSS_EDGE_MM) + 1)
    drop = np.linspace(FOOT_MM, -shape.sink, side_count)[1:-1]
    rings = []
    for t, w, h in zip(f, _width(f, shape.half), _height(f, shape)):
        top = [place(t, u * w, FOOT_MM + h * y) for u, y in zip(x, _section(x, shape.groove))]
        under = [place(t, u * w, -shape.sink) for u in x[::-1]]
        right = [place(t, w, z) for z in drop]
        left = [place(t, -w, z) for z in drop[::-1]]
        rings.append(np.array(top + right + under + left))
    return _closed(rings)
