"""Is there gold over a set stone's edge for the setter to push down on it? Read on the metal as written, round each
stone set in a wall (bezel, collet, tray, tube, flush) every STEP_DEG degrees.

    rows = held.lips(metal, stones)     # one row per such stone; claw, bead, channel and tension stones have none

The stone's edge is where it has drawn in DRAWN_MM from its girdle outline: the top of an upright side, a girdle, or
the foot of a dome. The lip is the metal standing over that edge within REACH_MM of the outline. A direction is held
when the lip stands need_mm(stone) over the edge and is as thick as the wall table's lip, or when metal is already closed
over the stone there. This module only measures; nothing is refused by it.

need_mm: a faceted stone, the lip our own collet is built with (seats.collet_lip: BZ-001, half the crown, never under
0.15, from the girdle's lower edge) less the girdle; a flat back, 0.15 over its upright side. LIP_MM, the lip's
thickness at that height, is OURS, no source: the thinnest lip on a signed piece (rg173, 0.12). The wall table's lip
(0.25 to 0.4) is what we draw, and our own bezels read 0.22 there, so it is no floor.
"""
from __future__ import annotations

import numpy as np
import trimesh

import export
import rays
import seat_rules
import seats
from cad import quality

STEP_DEG = 4
DRAWN_MM = 0.005
ROUNDING_MM = 0.005
REACH_MM = 0.15          # metal that starts further off the outline cannot be pushed onto the stone
FAR_MM = 1.0             # no lip is followed further than this past the outline
GRAIN_MM = 0.02
LIP_MM = 0.12
CLAWS = ("prong", "claw", "pave", "bead", "channel", "tension")


def walled(stone) -> bool:
    """Set by pushing a wall over it: every setting that is no claw, bead or two-sided one, and a flat back not clawed."""
    setting = str(stone.setting or "")
    return not any(c in setting for c in CLAWS) and (quality.wall_setting(setting) or stone.shape == "cabochon"
                                                     or any(w in setting for w in ("tube", "tray", "collet")))


def need_mm(stone) -> float:
    """How high over the stone's edge the lip has to stand."""
    if stone.shape == "cabochon":
        return seat_rules.bezel_lip_height(0.0)
    width = min(stone.dims)
    return seats.collet_lip(width) - export.CUTS.get(stone.shape, export.CUTS["round"])[2] * width


def _round_it(stone) -> tuple[np.ndarray, np.ndarray]:
    """The girdle outline every STEP_DEG degrees, in the stone's own x, y: the points and the outward normals."""
    ring = (export.girdle_outline(stone, 720) if stone.shape == "cabochon"
            else export._outline(stone.shape, *stone.dims, 720))
    ring = np.vstack([ring, ring[:1]])
    a, b = ring[:-1], ring[1:]
    points, normals = [], []
    for t in np.radians(np.arange(0, 360, STEP_DEG)):
        u = np.array([np.cos(t), np.sin(t)])
        edge = b - a
        den = u[0] * edge[:, 1] - u[1] * edge[:, 0]
        ok = np.abs(den) > 1e-12
        far = np.where(ok, (a[:, 0] * edge[:, 1] - a[:, 1] * edge[:, 0]) / np.where(ok, den, 1), -1)
        along = np.where(ok, (a[:, 0] * u[1] - a[:, 1] * u[0]) / np.where(ok, den, 1), -1)
        hit = (far > 0) & (along >= -1e-9) & (along <= 1 + 1e-9)
        k = np.flatnonzero(hit)[np.argmax(far[hit])]
        n = np.array([edge[k, 1], -edge[k, 0]]) / np.linalg.norm(edge[k])
        points.append(u * far[k])
        normals.append(n if n @ u > 0 else -n)
    return np.array(points), np.array(normals)


def _widest(free: np.ndarray) -> int:
    """The widest run of True round the circle, in degrees."""
    if free.all():
        return 360
    turned = np.roll(free, -int(np.flatnonzero(~free)[0]))
    run = best = 0
    for f in turned:
        run = run + 1 if f else 0
        best = max(best, run)
    return best * STEP_DEG


def lips(metal: trimesh.Trimesh, stones) -> list[dict]:
    out = []
    offsets = np.round(np.arange(-0.3, FAR_MM + GRAIN_MM / 2, GRAIN_MM), 3)
    for k, placed in enumerate(stones):
        stone = quality._export_stone(placed)
        if not walled(stone):
            continue
        x, y, axis = export._frame(stone)
        pos = np.asarray(stone.position, float)
        points, normals = _round_it(stone)
        world = lambda p: pos + p[..., :1] * x + p[..., 1:2] * y
        inner = world(points - DRAWN_MM * normals)
        body = export.gem_mesh(stone, 720)
        top = float(((np.asarray(body.vertices) - pos) @ axis).max()) + 3.0
        down = np.tile(-axis, (len(inner), 1))
        edge = top - rays.first_hit(body, inner + top * axis, down)[0]

        samples = world(points[:, None, :] + offsets[None, :, None] * normals[:, None, :]) + top * axis
        dist = rays.first_hit(metal, samples.reshape(-1, 3), np.tile(-axis, (samples[..., 0].size, 1)))[0]
        over = (top - dist).reshape(len(points), len(offsets)) - edge[:, None]     # metal's height over the edge
        over[~np.isfinite(over)] = -np.inf

        need = need_mm(stone) - ROUNDING_MM
        high, thick, closed = np.zeros(len(points)), np.zeros(len(points)), np.zeros(len(points), bool)
        for i, row in enumerate(over):
            closed[i] = bool((row[offsets < -quality.STONE["contact_mm"]] > 0.0).any())
            near = np.flatnonzero((offsets >= -quality.STONE["contact_mm"]) & (offsets <= REACH_MM) & (row > GRAIN_MM))
            if not len(near):
                continue
            end = near[0]
            while end + 1 < len(row) and row[end + 1] > GRAIN_MM:
                end += 1
            lip = row[near[0]:end + 1]
            high[i] = max(0.0, float(lip[:int(round(0.6 / GRAIN_MM))].max()))
            stands = lip >= need
            if stands.any():
                first = int(np.argmax(stands))
                length = int(np.argmin(np.append(stands[first:], False)))
                thick[i] = length * GRAIN_MM

        tall = closed | (high >= need)
        holds = closed | (tall & (thick >= LIP_MM - ROUNDING_MM))
        out.append({"stone": k, "shape": stone.shape, "setting": stone.setting, "size_mm": float(min(stone.dims)),
                    "at": pos.round(2).tolist(), "azimuths": len(points), "edge_mm": round(float(np.median(edge)), 3),
                    "high_mm": round(float(np.median(high)), 3), "thick_mm": round(float(np.median(thick)), 3),
                    "high_share": round(float(tall.mean()), 3), "held_share": round(float(holds.mean()), 3),
                    "bare_deg": _widest(~holds), "bare_high_deg": _widest(~tall),
                    "need_mm": round(need_mm(stone), 3), "lip_need_mm": LIP_MM})
    return out
