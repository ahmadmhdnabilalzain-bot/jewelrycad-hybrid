"""A full shared-prong eternity (MatrixGold's eternity tools): rounds all the way round the finger, nearly touching, on
a band no wider than they are, each seat open to the finger and scalloped on both sides.

    build(stone_d, id_mm, karat=18) -> Assembly (the band and its row)

At every joint two claws stand out toward the band's edges, 40 deg off the line of travel, in the V between the rounds;
each ends in a flat rounded tip lying over both girdles. The stones keep the gap GAP_MM, their size trimmed by TRIM_MM at
most to close the circle; where that is not enough the gap widens instead (meta "said" either way). A part arc across the top is cad.row_head's job (head.shared_prong). A
full eternity cannot be resized afterwards: order it to the finger's size.
Not compared with a photo of a real piece."""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

import seat_rules
import seats
from cad import contour as K
from cad import heads as H
from cad.types import Assembly, Part, PlanGap, StonePlacement

SIZES_MM = (1.5, 3.5)    # the stone; proven (cad/test_eternity)
ID_MM = (14.0, 22.0)     # the ring's inside; proven (cad/test_eternity)
GAP_MM = 0.1             # girdle to girdle
TRIM_MM = 0.1            # a stone is trimmed this much at most to close the circle
CULET_MM = 0.85          # a culet over the finger (band under it, round its light hole)
HOLE_WALL_MM = 0.5       # metal beside a light hole, to the band's side
BAND_OVER_D = 0.95       # the band's width over the stone's, where the light hole's wall allows it
CLAW_OFF = 0.42          # a claw's centre off the row's middle, x the pitch: 40 deg from the line of travel
LAP_MM = 0.18            # a tip's lap over each girdle


def _layout(stone_d: float, id_mm: float) -> tuple[int, float, float]:
    """(stones, their size, the girdle circle's radius). Trimmed by TRIM_MM at most to close the circle at GAP_MM (a
    photo reads a stone no finer); where that is not enough the size stays and the gap widens."""
    def around(d: float) -> tuple[float, float]:
        pr = H.proportions("round", d)
        r = id_mm / 2 + CULET_MM + pr["pavilion"] + pr["girdle"] / 2
        return r, pr["girdle"] / 2 * stone_d / r + GAP_MM    # the girdles lean together below their middles

    def closing(n: int) -> float:
        d = stone_d
        for _ in range(3):
            r, gap = around(d)
            d = 2 * r * math.sin(math.pi / n) - gap
        return math.floor(d * 1000) / 1000
    r, gap = around(stone_d)
    most = int(math.pi / math.asin((stone_d + gap) / 2 / r))    # as many as fit at the size asked
    n, d = most + 1, closing(most + 1)                          # one more, each trimmed
    if stone_d - d > TRIM_MM:
        n, d = most, stone_d
    return n, d, around(d)[0]


def _claws(d: float, pitch: float, r: float, n: int, under: float, r_in: float, half_w: float,
           karat: int) -> m3d.Manifold:
    """One joint's pair, at the top of the ring (x along the row, y across it, z out from the ring's centre)."""
    pr = H.proportions("round", d)
    rp = seat_rules.prong_diameter(d, "round", karat) / 2
    rt = min(max(0.14 * d, 0.22), 0.36)
    th = math.pi / n                                            # half the angle between two stones
    c = math.cos(th)
    rise = LAP_MM * pr["crown"] / (d * (1 - pr["table"]) / 2)   # how high the crown stands where the lap ends
    height = pr["girdle"] / 2 + rise                            # the tip's middle over its girdle: it lies on the crown
    half = (r + height) * math.tan(th)                          # joint to a stone's axis there: the stones lean apart
    foot_z = max(r_in + under - 1.0, r_in + 0.35 + 1.2 * rp)      # inside the band, never down to the finger
    out = []
    for side in (-1.0, 1.0):
        v = CLAW_OFF * pitch
        far = math.hypot(half, v)
        move = (far - (d / 2 + rt - LAP_MM)) / far  # each disc this share of the way to its stone's middle
        top = (0.0, side * v, r / c - 0.1)
        foot = (0.0, side * min(v, half_w - 1.2 * rp), foot_z)     # flush with the side face: the claw grows out
        post = m3d.Manifold.batch_hull([K.ball(1.2 * rp, foot), K.ball(rp, top)])
        flat = m3d.Manifold.sphere(rt, 24).scale((1.0, 1.0, 0.6))
        x = half * move                                         # toward the stone, from the joint
        z = (r + height - x * math.sin(th)) / c                 # `height` over that stone's girdle plane
        discs = [flat.translate((s * x, side * v * (1 - move), z)) for s in (-1.0, 1.0)]
        out += [post, m3d.Manifold.batch_hull([*discs, K.ball(0.85 * rp, top)])]
    return K.union(out)


def build(stone_d: float, id_mm: float, karat: int = 18, material: str = "diamond") -> Assembly:
    """The whole ring: rounds of stone_d all round an inside of id_mm, shared claws. See the module's notes."""
    from cad.plan import stone_frame
    if not SIZES_MM[0] - 1e-9 <= stone_d <= SIZES_MM[1] + 1e-9:
        raise PlanGap(f"a shared-prong eternity is proven for stones {SIZES_MM[0]:g} to {SIZES_MM[1]:g} mm, not "
                      f"{stone_d:g}: resize the stones, or set smaller ones as pave (cad.heads.pave_band)")
    if not ID_MM[0] - 1e-9 <= id_mm <= ID_MM[1] + 1e-9:
        raise PlanGap(f"a shared-prong eternity is proven for an inside of {ID_MM[0]:g} to {ID_MM[1]:g} mm, not "
                      f"{id_mm:g}: give the ring's inner diameter, not its circumference or size number")
    n, d, r = _layout(stone_d, id_mm)
    r_in, pr = id_mm / 2, H.proportions("round", d)
    pitch = 2 * r * math.sin(math.pi / n)
    under = r - r_in - 0.1 * d                                  # the band's top a little under the girdles
    bore = min(0.45 * d, max(H.LIGHT_HOLE_LEAST_MM, d - 2 * 0.75))
    half = min(max(BAND_OVER_D * d / 2, bore / 2 + HOLE_WALL_MM), d / 2)
    section = m3d.CrossSection.square((under, 2 * half), True).offset(-0.2, m3d.JoinType.Round).offset(
        0.2, m3d.JoinType.Round, 2.0, 32)
    band = m3d.Manifold.revolve(section.translate((r_in + under / 2, 0)), 4 * 48).rotate((90, 0, 0))

    # a U right through under every stone, between the claws' walls; above the culet, so the light hole keeps its metal
    low = r - 0.75 * pr["pavilion"] - pr["girdle"] / 2
    u = 0.34 * d
    cut = m3d.Manifold.batch_hull([m3d.Manifold.cylinder(2 * d, u, u, 48, True).rotate((90, 0, 0))
                                   .translate((0.0, 0.0, z)) for z in (low + u, r + d)])
    pair = _claws(d, pitch, r, n, under, r_in, half, karat)
    seat = H.seat_cutter("round", d, d, depth=r - r_in + 1.0, hole_ratio=bore / d)
    stones, cutters, claws, side_cuts = [], [], [], []
    for i in range(n):
        a = (i - (n - 1) / 2) * 360.0 / n                        # joints fall between, one stone pair over the top
        side_cuts.append(cut.rotate((0, a, 0)))
        claws.append(pair.rotate((0, a + 180.0 / n, 0)))
        up = np.array([math.sin(math.radians(a)), 0.0, math.cos(math.radians(a))])
        x = np.array([up[2], 0.0, -up[0]])
        middle = (0.0, 0.0, H.girdle_z("round", d) + pr["girdle"] / 2)
        cutters.append(seats.place(seat, stone_frame(r * up, up, x, middle)))
        stones.append(StonePlacement("round", (d,), tuple(r * up), tuple(up), "prong", None, material, "row"))
    row = Part("row", "head", K.union(claws), stones, cutters, meta={"kind": "eternity", "holders": 2 * n})
    meta = {"intent": {"id_mm": id_mm}, "culet_over_finger_mm": round(r - r_in - pr["pavilion"] - pr["girdle"] / 2, 3)}
    gap = pitch - d
    if stone_d - d > 0.02:
        meta["said"] = f"stones trimmed from {stone_d:g} to {d:g} mm so that {n} of them close the circle"
    elif gap > GAP_MM + 0.06:
        meta["said"] = f"{n} stones of {d:g} mm close the circle with a gap of {gap:.2f} mm, not {GAP_MM:g}"
    asm = Assembly(meta=meta)
    asm.add(Part("shank", "shank", band - K.union(side_cuts)), row)
    return asm
