"""Flush (gypsy) set round stones, sunk into metal that is already there: a seat, a ledge and a hole right through.

    metal, stones = flush.set(band, [(x, y, z), ...], 2.0, normals=[...])     # points on the face, ways out of it

The stone's table lies flush with the face; the setter burnishes the edge of the seat over its crown. Pass `stones` to the
sign-off. Rows bead set in a plate are `bench.pave`; a raised collet is `seats.collet_setting`.

Numbers: knowledge/expert/bench_setting/rules_bezel_channel_flush.csv: hole 0.75 x stone (BZ-021), ledge 0.3 (BZ-022),
seat bur a little under the stone (BZ-023), metal deep enough for the stone (BZ-024).
"""
from __future__ import annotations

import export
import manifold3d as m3d
import numpy as np
import repair
import seats
import trimesh

from .. import wires

STONE = (1.0, 5.0)        # mm, round
BUR = 0.967               # x stone: the seat before the edge is burnished over (BZ-023)
HOLE = 0.75               # x stone, through (BZ-021) ...
LEDGE = 0.3               # mm ... but never leaving less ledge than this (BZ-022)
AROUND = 0.45             # mm of metal between a seat and the next one, or the edge (PV-001, the narrowest border)
TOUCH = 0.05              # mm a point may lie off the face it names


def table_above_girdle_middle(d: float) -> float:
    return seats.GEM["girdle"] * d / 2 + seats.crown_height(d)


def depth(d: float) -> float:
    """Table to culet: the metal a stone of `d` mm needs under the face, so that its point does not stand out."""
    pavilion = d / 2 * np.tan(np.radians(seats.GEM["pavilion_deg"]))
    return float(seats.crown_height(d) + seats.GEM["girdle"] * d + pavilion)


def _seat(d: float, through: float) -> m3d.Manifold:
    """The cutter: z = 0 at the face, the seat below it."""
    bur, hole = BUR * d / 2, min(HOLE * d, d - 2 * LEDGE) / 2
    girdle = -(seats.crown_height(d) + seats.GEM["girdle"] * d)          # the girdle's lower edge under the face
    floor = girdle - (bur - hole) * np.tan(np.radians(seats.GEM["pavilion_deg"]))
    profile = [(0, -through), (hole, -through), (hole, floor), (bur, girdle), (bur, 0.5), (0, 0.5)]
    # recorded at the depth its stone sits (set), so the pictures' check knows the seat without searching for it
    z0 = -table_above_girdle_middle(d) - seats.seat_level(('round', 'round', d, d, ()))
    cutter = m3d.CrossSection([profile]).revolve(96).translate((0, 0, -z0))
    return seats.tag_seat(cutter, 'round', 'round', d, d).translate((0, 0, z0))


def _frame(at: np.ndarray, out: np.ndarray) -> np.ndarray:
    """3 x 4: z to `out`, the origin at `at`."""
    other = np.array([1.0, 0, 0]) if abs(out[0]) < .9 else np.array([0, 1.0, 0])
    x = np.cross(other, out)
    x /= np.linalg.norm(x)
    return np.column_stack([x, np.cross(out, x), out, at])


def _reach(metal: trimesh.Trimesh, start: np.ndarray, way: np.ndarray) -> float:
    """How far from `start` along `way` to where the metal is left, mm; 0 where there is none."""
    hits, _, _ = metal.ray.intersects_location([start], [way])
    return float(((hits - start) @ way).min()) if len(hits) else 0.0


def set(metal: trimesh.Trimesh, at, stone: float, *, normals=(0, 0, 1)) -> tuple[trimesh.Trimesh, list]:
    """at: points on the face of `metal`; stone: diameter, mm; normals: the way out of the face, one or one per stone.
    Returns the metal with its seats and the stones (export.Stone, girdle centre)."""
    d = float(stone)
    if not STONE[0] <= d <= STONE[1]:
        raise ValueError(f'a stone of {d:g} mm: {STONE[0]:g} to {STONE[1]:g} mm are set flush here')
    points = np.atleast_2d(np.asarray(at, float))
    outs = np.broadcast_to(np.asarray(normals, float), points.shape)
    outs = outs / np.linalg.norm(outs, axis=1, keepdims=True)
    for i, p in enumerate(points):
        for q in points[:i]:
            if np.linalg.norm(p - q) - d < AROUND:
                raise ValueError(f'stones at {p.round(1).tolist()} and {q.round(1).tolist()}: under {AROUND} mm of metal '
                                 'between their seats')
    cutters, stones = [], []
    for p, out in zip(points, outs):
        deep = _reach(metal, p - TOUCH * out, -out)
        if not deep or not _reach(metal, p + TOUCH * out, -out) <= 2 * TOUCH:
            raise ValueError(f'{p.round(2).tolist()} is not on the metal\'s face')
        if deep + TOUCH < depth(d):
            raise ValueError(f'{deep + TOUCH:.1f} mm of metal under {p.round(1).tolist()}: a {d:g} mm stone is '
                             f'{depth(d):.1f} mm deep and its culet would stand out behind')
        x, y = _frame(p, out)[:, 0], _frame(p, out)[:, 1]
        for turn in np.linspace(0, 2 * np.pi, 16, endpoint=False):
            edge = p + (d / 2 + AROUND) * (np.cos(turn) * x + np.sin(turn) * y)
            if not _reach(metal, edge - TOUCH * out, -out):
                raise ValueError(f'under {AROUND} mm of metal round the seat at {p.round(1).tolist()}: the edge is too near')
        cutters.append(_seat(d, deep + 1.0).transform(_frame(p, out)))
        middle = p - table_above_girdle_middle(d) * out
        stones.append(export.Stone('round', (d,), tuple(float(v) for v in middle), tuple(float(v) for v in out),
                                   setting='flush'))
    cut = repair.to_manifold(metal) - m3d.Manifold.batch_boolean(cutters, m3d.OpType.Add)
    return wires.one_body(seats.manifold_to_trimesh(cut)), stones
