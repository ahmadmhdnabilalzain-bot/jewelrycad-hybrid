"""Built for one photo's ring (rg190 and rg230), not a ring style: do not pick it for a new ring.

Round-wire rings (brief 16): a thin closed band, a head without gallery made of wire, one stone in a tube bezel.

The reading picks the wire head: a loop motif gives two round-wire loops standing over the band, the scroll motif a
fan of ball-ended C scrolls lying on it, mirrored across the stone. Stone size and band come from the recommendation.
The layouts are in mm at the US 7 finger (REF_ID_MM) and scale with the finger hole; wire gauges do not scale.
Sources: the training pairs analysis/pairs/rg190.md (loops, wire 1.07, tube, ball end) and rg230.md (five curls,
wire 0.67, ball ends), their curve positions traced on the two photos (rg190, rg230, training split).
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np
from scipy.interpolate import CubicSpline

from cad import contour as K
from cad import heads as H
from cad import intent as I
from cad import ornaments as O
from cad import plan as P
from cad import shank_designs as SD
from cad.types import Part, PlanGap

TEMPLATE_PREFIX = "wire."
TECHNIQUE = "twisted_wire.round_wire_loop"

REF_ID_MM = 17.32          # the US 7 finger hole the layouts are drawn at
LOOP_D = 1.05              # loop wire (pairs/rg190: d_eq 1.07, about the band's thickness)
SCROLL_D = 0.67            # scroll wire (pairs/rg230: 0.66-0.67), over the 0.25 structural floor (castability)
BALL_D = 0.9               # the ball that ends a scroll (pairs/rg230: about 0.9)
LOOP_BALL_D = 0.7          # the small ball beside the loops' bezel (read off the rg190 photo)
SINK_MM = 0.2              # a wire lying on the band is sunk this far into it (pairs/rg230: overlap >= 0.1)
BAND_MIN_T = 1.05          # a shank's thickness floor (CONVENTIONS §2: 1.0) plus the tessellation's margin
TUBE_TOP_MM = 2.0          # the bezel's lip over the finger; its foot is flush with the hole (pairs/rg190: 2.15)
# The band under the head stands 0.64 of the tube high: final_check.measure_band counts a band's width only where it
# is at least half the thickest metal at that angle, which beside the tube's edge is the tube's full height.
BAND_HEAD_T = 0.64 * TUBE_TOP_MM
HEAD_T_DEG = 60.0          # the band is back to its own thickness this far round from the head
BAND_HEAD_W = 1.3          # its width under the head, which a D section keeps to 0.8 of its height (HEAD_BAND 0.9)
CURVE_STEP_MM = 0.2
PIECE_STEPS = 10           # a wire is swept in pieces this many steps long: a curl's turns may run into each other,
#                            and only separate solids are united where they do

# Two loops as points (x along the band, y along the finger, height over the finger), stone axis at (0, 0).
# Each runs from the band (first point) up over its top and ends inside the bezel (last point). The roots climb over the
# band's middle: off centre, final_check reads the slanted wire as a thin ridge and no band width beside it.
LOOPS = (
    ((-1.3, 0.0, 0.55), (-2.06, 0.72, 1.8), (-2.82, 1.44, 2.41), (-3.3, 2.28, 3.11),
     (-3.24, 3.03, 3.74), (-2.65, 3.89, 4.46), (-1.68, 4.48, 4.96), (-0.6, 4.68, 5.13), (0.62, 4.64, 5.1),
     (1.34, 4.47, 4.95), (2.1, 4.01, 4.57), (2.39, 3.35, 4.01), (2.39, 2.63, 3.4), (2.09, 1.85, 2.75),
     (1.54, 1.25, 2.25), (0.78, 0.81, 1.7), (0.2, 0.45, 1.3)),
    ((3.5, 0.0, 0.6), (2.8, 0.0, 0.85), (2.35, 0.0, 1.55), (2.25, 0.0, 2.45), (2.15, 0.2, 3.2), (1.97, 0.69, 3.84),
     (1.59, 1.24, 4.17), (1.13, 1.71, 4.2), (0.47, 2.18, 3.81), (-0.19, 2.48, 3.13), (-0.76, 2.56, 2.17),
     (-1.04, 2.5, 1.52), (-1.0, 2.17, 0.95), (-0.69, 1.73, 0.8), (-0.33, 1.3, 0.9), (0.0, 0.5, 1.0)),
)
LOOP_BALL = (-0.95, -0.35, 1.25)   # the small ball end beside the bezel


class Curl:
    """One ball-ended C scroll in plan view: a spiral of radius r0 -> r1 round `centre`, from angle `start` (deg),
    turning `turns` (positive counter-clockwise), and the points the stem passes on its way from the bezel."""

    def __init__(self, centre, r0, r1, start, turns, via):
        self.centre, self.r0, self.r1, self.start, self.turns, self.via = centre, r0, r1, start, turns, via


SIDE = Curl((-3.2, 0.0), 1.45, 0.55, 90.0, 1.15, ((-1.7, 1.35),))  # over the band, one each side of the stone
REAR = Curl((-1.5, 3.45), 1.45, 0.6, 90.0, 1.15, ((1.3, 1.4), (0.7, 3.4)))  # behind, stems from across: they cross
BACK = Curl((0.0, 2.15), 0.95, 0.5, 200.0, -1.1, ((-0.75, 1.3),))  # the small one on the mirror plane


def motif_of(spec) -> str | None:
    """The wire head the reading's motif names: "loops", "scrolls" or None."""
    if any("loop" in m for m in spec.motifs):
        return "loops"
    return "scrolls" if "motif.scroll" in spec.motifs else None


def matches(spec) -> bool:
    return (spec.piece.category == "ring" and spec.head is not None and spec.head.style == "head.none_openwork"
            and TECHNIQUE in spec.techniques and spec.shank is not None and spec.shank.style == "shank.plain"
            and len(spec.stones) == 1 and spec.stones[0].count == 1 and spec.stones[0].setting == "bezel"
            and motif_of(spec) is not None)


# --- The bezel ---------------------------------------------------------------------------------------------------

def _bezel(shape: str, L: float, W: float, id_mm: float, karat: int) -> Part:
    """cad.heads' bezel standing on the stone axis at the head: foot flush with the finger hole, lip TUBE_TOP_MM up,
    its seat cutter's light hole run down through the band that crosses the tube (the culet stands free)."""
    part = H.bezel_head(shape, L, W, height=TUBE_TOP_MM, karat=karat, name="bezel")
    part.cutters.append(H.seat_cutter(shape, L, W, depth=TUBE_TOP_MM))
    M = np.eye(4)
    M[2, 3] = id_mm / 2 - part.meta["bottom"]
    return H.place(part, M)


# --- The design --------------------------------------------------------------------------------------------------

def _band(spec, rec, id_mm: float) -> tuple[dict, dict]:
    """The closed band's params and path: the recommendation's widths, never under the floors."""
    wb = float(rec.shank["width_bottom"].value)
    wt = max(float(rec.shank["width_top"].value), BAND_HEAD_W)
    tb = max(float(rec.shank["thickness_bottom"].value), BAND_MIN_T)
    theta = np.arange(0.0, 181.0, 5.0)
    down = (1 - np.cos(np.radians(theta))) / 2   # 0 at the head, 1 at the bottom
    w = wt + (wb - wt) * down
    t = BAND_HEAD_T + (tb - BAND_HEAD_T) * np.minimum(theta / HEAD_T_DEG, 1.0)
    path = {"theta": theta.tolist(), "w": w.round(4).tolist(), "t": t.round(4).tolist(), "y": [0.0] * len(theta),
            "r_in": [id_mm / 2] * len(theta)}
    params = {"profile": spec.shank.profile, "shaped": True, "edge_round": float(rec.shank["edge_round"].value)}
    return params, path


def design(ctx: SD.Context) -> SD.Design:
    spec, rec, id_mm = ctx.spec, ctx.rec, ctx.id_mm
    group = spec.stones[0]
    L, W = I.stone_dims(rec, 0, group)
    motif = motif_of(spec)
    params, path = _band(spec, rec, id_mm)
    back_w, back_t = path["w"][-1], path["t"][-1]
    bezel = _bezel(group.shape, L, W, id_mm, ctx.karat)
    stone = bezel.stones[0]
    motif_id = next(m for m in spec.motifs if "loop" in m or m == "motif.scroll")
    d = LOOP_D if motif == "loops" else SCROLL_D
    wires = _wires(motif, BAND_HEAD_T, id_mm, bezel_r=_bezel_r(W))
    points = np.vstack([p for p, _ in wires])
    elements = [
        I.Element("shank", "shank", "wire.band", "shanks", params, path, I._surface("band"),
                  covers=["shank.style", "shank.profile"]),
        I.Element("wire_head", "head", "wire.head", "ornaments", {"motif": motif, "wire_d": d, "band_t": BAND_HEAD_T}, None,
                  I._surface("wire"), ["open wire: no gallery, the finger side of the band only"],
                  covers=["head.style", "openwork", f"technique:{TECHNIQUE}", f"motif:{motif_id}"]),
        I.Element("bezel", "setting", "wire.bezel", "heads", {"shape": group.shape, "stone": [L, W]}, None,
                  I._surface("collet"), ["open to the finger under the stone"], covers=["technique:setting.bezel_tube"]),
    ]
    size = (round(W, 3),) if L == W else (round(L, 3), round(W, 3))
    stones = [I.StoneIntent(group.shape, size, tuple(round(v, 4) for v in stone.position), (0.0, 0.0, 1.0), "bezel",
                            "bezel", 0, None if L == W else (0.0, 1.0, 0.0))]
    top = max(TUBE_TOP_MM, float(max(np.hypot(points[:, 0], points[:, 2]).max() - id_mm / 2 + d / 2, 0.0)))
    ctx.report.append({"element": "wire_head", "photo": f"{motif_id}: wire head on a thin band, no gallery",
                       "sketch": "-", "intent": f"{motif} of round wire Ø{d}, one {group.shape} {W:.2f} mm in a tube "
                       f"bezel, band {back_w:.2f} x {back_t:.2f} at the back, {BAND_HEAD_T:.2f} thick under the head",
                       "why": "cad.shank_wire; pairs/rg190, rg230"})
    footprint = tuple(float(v) for v in (np.abs(points[:, :2]).max(0) + d / 2))
    return SD.Design(elements, stones, back_w, back_t, id_mm / 2 + top, footprint)


def _bezel_r(W: float) -> float:
    """Where a wire ends inside the bezel's wall: half way through it, clear of the stone."""
    return W / 2 + 0.25


# --- The wires ---------------------------------------------------------------------------------------------------

def _smooth(points: np.ndarray, end_tangent: np.ndarray | None = None) -> np.ndarray:
    """A cubic spline through the control points, sampled every CURVE_STEP_MM; end_tangent: the unit direction it
    arrives in (to meet the curve that follows without a kink)."""
    u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    ends = ((2, np.zeros(points.shape[1])), (2, np.zeros(points.shape[1])) if end_tangent is None else (1, end_tangent))
    return CubicSpline(u, points, axis=0, bc_type=ends)(np.linspace(0, u[-1], math.ceil(u[-1] / CURVE_STEP_MM) + 1))


def curl_points(curl: Curl, k: float, bezel_r: float) -> np.ndarray:
    """A scroll's centreline in plan view (x, y): the stem out of the bezel's wall, then the spiral into its eye."""
    c = np.array(curl.centre) * k
    u = np.linspace(0.0, 1.0, 60)
    r = k * curl.r0 * (curl.r1 / curl.r0) ** u
    a = np.radians(curl.start + 360.0 * curl.turns * u)
    spiral = c + np.c_[r * np.cos(a), r * np.sin(a)]
    via = np.array(curl.via) * k
    root = via[0] / np.linalg.norm(via[0]) * bezel_r
    ahead = spiral[1] - spiral[0]
    stem = _smooth(np.vstack([root, via, spiral[0]]), ahead / np.linalg.norm(ahead))
    return np.vstack([stem[:-1], spiral])


def _on_band(xy: np.ndarray, height: float, r0: float) -> np.ndarray:
    """A plan-view curve laid round the finger at `height` over it: x runs round the band, y along the finger."""
    r = r0 + height
    phi = xy[:, 0] / r
    return np.c_[r * np.sin(phi), xy[:, 1], r * np.cos(phi)]


def _scroll_wires(band_t: float, id_mm: float, bezel_r: float) -> list[tuple[np.ndarray, list[np.ndarray]]]:
    k, height = id_mm / REF_ID_MM, band_t + SCROLL_D / 2 - SINK_MM
    out = []
    for curl, mirrored in ((SIDE, True), (REAR, True), (BACK, False)):
        xy = curl_points(curl, k, bezel_r)
        for side in ((1.0, -1.0) if mirrored else (1.0,)):
            pts = _on_band(xy * (side, 1.0), height, id_mm / 2)
            out.append((pts, [pts[-1]]))
    return out


def _loop_wires(id_mm: float) -> list[tuple[np.ndarray, list[np.ndarray]]]:
    """The loops in the ring frame; heights scale over the band's top, so their roots stay in the band."""
    k, r0 = id_mm / REF_ID_MM, id_mm / 2

    def place(p):
        x, y, h = p
        h = h if h <= 1.0 else 1.0 + (h - 1.0) * k
        x, y = x * k, y * k
        return np.array([x, y, math.sqrt((r0 + h) ** 2 - x ** 2)])

    out = [(_smooth(np.array([place(p) for p in loop])), []) for loop in LOOPS]
    out[0][1].append(place(LOOP_BALL))
    return out


def _wires(motif: str, band_t: float, id_mm: float, bezel_r: float) -> list[tuple[np.ndarray, list[np.ndarray]]]:
    """(centreline in the ring frame, ball centres) of every wire of the head."""
    return _loop_wires(id_mm) if motif == "loops" else _scroll_wires(band_t, id_mm, bezel_r)


# --- The build ---------------------------------------------------------------------------------------------------

def _round_wire(centreline: np.ndarray, d: float):
    """Round wire of Ø d along a centreline, flat-ended, as a manifold3d solid (a ring of points every
    CURVE_STEP_MM through cad.plan's ring solid, in pieces that share a step). Not cad.ornaments.wire: OCC's pipe
    sweep fails on these spatial splines at some finger sizes (MakeSolid: not done)."""
    path = O.resample(centreline, CURVE_STEP_MM)
    _, N, B = O.frames(path)
    a = np.linspace(0.0, 2 * math.pi, K.segments(d / 2), endpoint=False)
    rings = path[:, None, :] + d / 2 * (np.cos(a)[None, :, None] * N[:, None, :] + np.sin(a)[None, :, None] * B[:, None, :])
    pieces = [P._rings_solid(rings[i:i + PIECE_STEPS + 2]) for i in range(0, len(rings) - 2, PIECE_STEPS)]
    return m3d.Manifold.batch_boolean(pieces, m3d.OpType.Add)


def build(d: dict, e: dict, karat: int) -> list[Part]:
    id_mm = float(d["id_mm"])
    if e["template"] == "wire.band":
        return P.build_bands({"elements": [e], "id_mm": id_mm}, [])
    if e["template"] == "wire.bezel":
        L, W = e["params"]["stone"]
        return [_bezel(e["params"]["shape"], L, W, id_mm, karat)]
    if e["template"] != "wire.head":
        raise PlanGap(f"{e['name']}: cad.shank_wire builds no {e['template']}")
    setting = next(x for x in d["elements"] if x["template"] == "wire.bezel")
    motif, wd = e["params"]["motif"], e["params"]["wire_d"]
    wires = _wires(motif, e["params"]["band_t"], id_mm, _bezel_r(setting["params"]["stone"][1]))
    parts = [_round_wire(pts, wd) for pts, _ in wires]
    ball_d = LOOP_BALL_D if motif == "loops" else BALL_D
    parts += [O._ball(ball_d / 2, c) for _, ends in wires for c in ends]  # one ball each: O.granules takes two points or more
    return [Part(f"{e['name']}_{i}", "ornament", shape) for i, shape in enumerate(parts)]
