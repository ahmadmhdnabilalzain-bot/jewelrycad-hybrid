"""The room under each set stone, read on the metal as written: how deep, how big, walled in or open, the gold behind it.

    rows = under_stone.rooms(metal, stones)         # one row per stone
    notes = under_stone.said(metal, stones, hollow)  # a line for a closed pocket nobody declared; never a refusal

Straight down from the stone's underside, on a grid over its outline. A spot has a closed room under it when metal ends the
ray and metal stands round the middle of the gap on nearly every side: a pocket cut behind a stone to save gold, which
`final_check.check_hollow_walls` cannot see unless the builder declares it, as the skin it samples reads no bore there. A
ray that gets out of the back (a light hole, an open culet) may still end on the far side of a ring or a necklace, where
nothing stands round it; a room with such a way out as wide as a drain hole (final_check.DRAIN_HOLE_MM) is no closed one
(glbr0031: boxes with a 2.4 mm hole in the floor). A gallery between claws is not walled in.
"""
from __future__ import annotations

import numpy as np
import trimesh
from matplotlib.path import Path

import export
import final_check
import rays

GRAIN_SHARE = 1 / 16     # of the stone's longer side: the grid
GRAIN_MM = 0.3           # never coarser
GAP_MM = 0.05            # a stone rests on its seat within this
ROUND = 16               # directions round the middle of a gap
WALLED = 0.9             # of them that have to meet metal
# A pocket is told from a seat's own clearance by both. OURS, from the stored pieces (handover/night/piece-1-rooms.md).
POCKET_MM3 = 1.5
POCKET_SHARE = 0.25      # of the stone's underside


def _grid(stone) -> tuple[np.ndarray, float]:
    """Points inside the stone's outline, in its own x, y, and the grid's step."""
    ring = (export.girdle_outline(stone, 360) if stone.shape == 'cabochon'
            else export._outline(stone.shape, *stone.dims, 360))
    step = min(max(stone.dims) * GRAIN_SHARE, GRAIN_MM)
    lo, hi = ring.min(0), ring.max(0)
    grid = np.stack(np.meshgrid(*(np.arange(a + step / 2, b, step) for a, b in zip(lo, hi))), -1).reshape(-1, 2)
    return grid[Path(ring).contains_points(grid)], step


def rooms(metal: trimesh.Trimesh, stones) -> list[dict]:
    out = []
    for k, stone in enumerate(stones):
        x, y, axis = export._frame(stone)
        flat, step = _grid(stone)
        pos = np.asarray(stone.position, float)
        body = export.gem_mesh(stone, 360)
        low = float(((np.asarray(body.vertices) - pos) @ axis).min()) - 1.0
        foot = pos + flat[:, :1] * x + flat[:, 1:] * y + low * axis
        up = rays.first_hit(body, foot, np.tile(axis, (len(foot), 1)))[0]
        foot, up = foot[np.isfinite(up)], up[np.isfinite(up)]
        under = foot + up[:, None] * axis
        down = np.tile(-axis, (len(under), 1))
        gap, normal = rays.first_hit(metal, under, down)
        through = ~np.isfinite(gap)
        gap[~through & (normal @ -axis > 0)] = 0.0                 # the stone's underside lies in the gold already
        loose = through | (gap > GAP_MM)
        deep = np.flatnonzero(~through & loose)
        x2, y2 = np.cos(np.arange(ROUND) * 2 * np.pi / ROUND), np.sin(np.arange(ROUND) * 2 * np.pi / ROUND)
        way = x2[:, None] * x + y2[:, None] * y
        middle = under[deep] - gap[deep, None] / 2 * axis
        beside = np.isfinite(rays.first_hit(metal, np.repeat(middle, ROUND, 0), np.tile(way, (len(deep), 1)))[0])
        deep = deep[beside.reshape(-1, ROUND).mean(1) >= WALLED]
        out_mm2 = (loose.sum() - len(deep)) * step * step
        level = deep[normal[deep] @ axis > 0.7]                    # not the slanting edge of the floor
        behind = rays.first_hit(metal, under[level] - (gap[level] + 1e-3)[:, None] * axis, down[level])[0]
        out.append({'stone': k, 'shape': stone.shape, 'setting': stone.setting, 'size_mm': [float(v) for v in stone.dims],
                    'at': pos.round(2).tolist(),
                    'deep_mm': round(float(gap[deep].max(initial=0)), 2),
                    'mid_mm': round(float(np.median(gap[deep])), 2) if len(deep) else 0.0,
                    'room_mm3': round(float(gap[deep].sum() * step * step), 2),
                    'closed_share': round(len(deep) / len(under), 2), 'way_out_mm2': round(float(out_mm2), 2),
                    'behind_mm': round(float(behind.min(initial=np.inf)), 2)})
    return out


def closed(row: dict) -> bool:
    """Whether the room is a pocket: more than a seat's own clearance, and with no way out as wide as a drain hole."""
    return (row['room_mm3'] >= POCKET_MM3 and row['closed_share'] >= POCKET_SHARE
            and row['way_out_mm2'] < np.pi / 4 * final_check.DRAIN_HOLE_MM ** 2)


def said(metal: trimesh.Trimesh, stones, hollow: str | None = None) -> list[str]:
    """One line for each closed pocket under a stone on a piece whose builder declares no hollow (Order.hollow)."""
    if hollow:
        return []
    return [f"stone {r['stone']}: a closed pocket under it, {r['deep_mm']:.2f} mm deep, {r['room_mm3']:.1f} mm3, "
            f"{r['behind_mm']:.2f} mm of metal behind it at the thinnest, and nobody declares it (Order.hollow, Order.wall_mm): "
            'the wall behind it is not checked, and resin and investment leave it only through the seat'
            for r in rooms(metal, stones) if closed(r)]
