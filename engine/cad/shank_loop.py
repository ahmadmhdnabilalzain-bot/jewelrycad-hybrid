"""Built for one photo's ring (rg158), not a ring style: do not pick it for a new ring.

The open crossover with a swirl (brief 16; training pair rg158): a flat band open at the head; from one end a flat
strip rises to a pointed tip and comes down into an S-shaped pave ribbon that dives into the other end, and a round wire
loop sweeps from the strip round to that end.

The motif is drawn flat (arc mm from the head, mm along the finger; head-on as the photo shows it) and wrapped onto the
finger, so it keeps its millimetres at every ring size while the band closes to the size ordered.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import CubicSpline

from cad import contour as K
from cad import shanks as SH
from cad.shank_designs import Context, Design
from cad.types import Part, PlanGap

TEMPLATE_PREFIX = "shank.loop"
BAND_T = 1.1             # pairs/rg158: band 1.00 thick; 0.1 over the floor, the loop's foot notches it
STRIP_W = 1.25           # the flat strip rising to the tip (rg158: 0.8 x the band)
WIRE_D = 0.95            # the round loop wire (rg158: 0.79; kept at a castable 0.95)
RIBBON_T = 1.3           # the pave ribbon: a 1.4 mm stone's pavilion (0.6) over 0.6 of metal
RIBBON_WALL = 0.2        # ribbon metal beside its largest stone, each side
GRADE = (0.70, 0.90, 1.00, 0.95, 0.82, 0.68)   # rg158's six stones, small - large - small
STONE_GAP = 0.12         # metal between two girdles (cad.plan.STONE_GAP_MM 0.1)
GIRDLE_SINK = 0.12       # a girdle's middle under the ribbon's top
EDGE = 0.12
STEP_MM = 0.12
# flat drawing (arc mm, finger-axis mm), read off the pair's head-on render; ends are buried in their neighbours
ENDS = {"left": (-5.3, 0.4), "right": (4.3, -2.6)}
END_BLEND_DEG = 75.0     # the band leaves its centre line over this arc before each end
STRIP = ((ENDS["left"], (-3.4, 1.6), (-1.6, 3.0), (-0.15, 4.35)),
         ((-0.15, 4.35), (0.35, 2.7), (0.8, 1.2), (1.4, 0.25)))
RIBBON = ((-2.15, 0.45), (-1.55, -0.15), (-0.4, -0.45), (1.0, -0.3), (2.45, -0.02), (3.6, -0.02), (4.45, -0.55),
          (4.55, -1.6), ENDS["right"])
LOOP = ((-1.5, 3.0), (-2.9, 4.45), (-4.5, 4.35), (-5.55, 2.2), (-5.2, -0.8), (-3.6, -3.4), (-0.7, -4.45),
        (1.9, -4.0), (3.9, -2.75))
WEB = ((-2.45, 2.35), (-2.05, 1.3), (-2.0, 0.35))


def matches(spec) -> bool:
    sh, head = spec.shank, spec.head
    return bool(sh and head and sh.style == "shank.crossover" and sh.open and head.style == "head.none_openwork"
                and "motif.swirl" in spec.motifs)


def _spline(knots) -> CubicSpline:
    P = np.asarray(knots, float)
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    return CubicSpline(s, P, axis=0, bc_type="natural")


def _flat(knots) -> np.ndarray:
    spline = _spline(knots)
    n = max(4, math.ceil(spline.x[-1] / STEP_MM) + 1)
    return spline(np.linspace(0.0, spline.x[-1], n))


def _wrap(flat: np.ndarray, r: float) -> np.ndarray:
    """Flat (arc, axial) points onto the cylinder of radius r about the finger (ring frame: finger Y, head +Z)."""
    th = flat[:, 0] / r
    return np.c_[r * np.sin(th), flat[:, 1], r * np.cos(th)]


def _sweep(path: np.ndarray, section: np.ndarray, what: str):
    """A (dr, da) section carried along a path on the finger: dr radial, da across the path in the finger's surface."""
    from cad.plan import _rings_solid
    tangent = np.gradient(path, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    radial = np.c_[path[:, 0], np.zeros(len(path)), path[:, 2]]
    radial /= np.linalg.norm(radial, axis=1, keepdims=True)
    side = np.cross(tangent, radial)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    V = path[:, None, :] + radial[:, None, :] * section[None, :, 0:1] + side[:, None, :] * section[None, :, 1:2]
    try:
        return _rings_solid(V)
    except PlanGap as err:
        raise PlanGap(f"{what}: {err}") from err


def _flat_section(w: float, t: float) -> np.ndarray:
    return np.asarray(SH._profile_points(w, t, "flat", EDGE)[0], float)


def _round_section(d: float) -> np.ndarray:
    a = np.linspace(0.0, 2 * math.pi, max(24, K.segments(d / 2)), endpoint=False)
    return np.c_[d / 2 * np.cos(a), d / 2 * np.sin(a)]


def _strip(knots, w: float, t: float, r_in: float, what: str):
    """A flat strip on the finger, its inner face at r_in (wrapped at its mid thickness), with round ends."""
    path = _wrap(_flat(knots), r_in)
    mid = _wrap(_flat(knots), r_in + t / 2)
    ends = [K.ball(min(w, t) / 2, mid[i]) for i in (0, -1)]
    return K.union([_sweep(path, _flat_section(w, t), what), *ends])


def _wire(knots, d: float, r_mid: float, what: str):
    path = _wrap(_flat(knots), r_mid)
    ends = [K.ball(d / 2, path[i]) for i in (0, -1)]
    return K.union([_sweep(path, _round_section(d), what), *ends])


def _band(r0: float, width: float):
    """The open band: one sweep from the right end round the bottom to the left end."""
    end = {k: v[0] / (r0 + BAND_T / 2) for k, v in ENDS.items()}
    th = np.linspace(end["right"], 2 * math.pi + end["left"], 260)
    blend = math.radians(END_BLEND_DEG)
    y = (ENDS["right"][1] * SH._smooth(1 - (th - th[0]) / blend)
         + ENDS["left"][1] * SH._smooth(1 - (th[-1] - th) / blend))
    path = np.c_[r0 * np.sin(th), y, r0 * np.cos(th)]
    ends = [K.ball(BAND_T / 2, p) for p in (_wrap(np.array([ENDS[k]]), r0 + BAND_T / 2)[0] for k in ENDS)]
    return K.union([_sweep(path, _flat_section(width, BAND_T), "the open band"), *ends])


def _sizes(count: int, largest: float) -> list[float]:
    """`count` stones graded small - large - small (GRADE resampled), in calibrated steps."""
    import seats
    u = np.linspace(0.0, 1.0, count) if count > 1 else np.array([0.5])
    return [float(seats.snap_stone(largest * g)) for g in np.interp(u, np.linspace(0, 1, len(GRADE)), GRADE)]


def _along_ribbon(sizes: list[float]) -> list[float]:
    """Each stone's arc length along the ribbon: touching girdles STONE_GAP apart, the row centred on the ribbon's
    head-on stretch."""
    steps = [(a + b) / 2 + STONE_GAP for a, b in zip(sizes, sizes[1:])]
    at = np.r_[0.0, np.cumsum(steps)]
    spline = _spline(RIBBON)
    start, stop = spline.x[1] - 0.6, spline.x[6] + 0.4   # the head-on stretch, short of the turn into the band
    if at[-1] > stop - start + 0.6:
        raise PlanGap(f"shank.loop: {len(sizes)} stones need {at[-1]:.1f} mm of ribbon, it shows {stop - start:.1f}")
    return [float(v) for v in start + (stop - start - at[-1]) / 2 + at]


def _stones(spec, rec, r0: float) -> list:
    from cad.intent import StoneIntent, stone_dims
    out, r = [], r0 + RIBBON_T - GIRDLE_SINK
    spline = _spline(RIBBON)
    for i, g in enumerate(spec.stones):
        largest = stone_dims(rec, i, g)[1]
        sizes = _sizes(int(g.count), largest)
        for d, s in zip(sizes, _along_ribbon(sizes)):
            flat = spline(s)[None, :]
            pos = _wrap(flat, r)[0]
            th = flat[0, 0] / r
            out.append(StoneIntent(g.shape, (d, d), tuple(np.round(pos, 4).tolist()),
                                   (round(math.sin(th), 6), 0.0, round(math.cos(th), 6)), "pave", "ribbon", i))
    return out


def design(ctx: Context) -> Design:
    from cad.intent import Element
    spec, rec, r0 = ctx.spec, ctx.rec, ctx.id_mm / 2
    band_w = round(float(rec.shank["width_bottom"].value), 3)
    stones = _stones(spec, rec, r0)
    if not stones:
        raise PlanGap("shank.loop: the reading's swirl carries a pave ribbon but names no stone")
    ribbon_w = round(max(max(s.size_mm) for s in stones) + 2 * RIBBON_WALL, 3)
    surface = {"edges": "soft", "edge_radius": EDGE}
    band = Element("shank", "shank", "shank.loop.band", "shanks", params={"w": band_w, "t": BAND_T}, surface=surface,
                   covers=["shank.profile", "shank.open"])
    loop = Element("loop", "ornament", "shank.loop.wire", "shanks", params={"wire_d": WIRE_D, "strip_w": STRIP_W},
                   surface=surface, covers=["head.style", "openwork", "motif:motif.swirl"])
    ribbon = Element("ribbon", "setting", "shank.loop.ribbon", "shanks", params={"w": ribbon_w, "t": RIBBON_T},
                     surface=surface, covers=["shank.style", "technique:pave.bead_set"])
    ctx.report.append({"element": "shank", "photo": "open crossover with a swirl", "sketch": "-",
                       "intent": f"{band_w} x {BAND_T} band open at the head, wire loop Ø{WIRE_D}, a {ribbon_w} ribbon "
                                 f"with {len(stones)} graded stones", "why": "cad.shank_loop; analysis/pairs/rg158.md"})
    half_x = max(abs(x) for x, _ in LOOP) + WIRE_D / 2
    half_y = max(abs(y) for _, y in LOOP) + WIRE_D / 2
    return Design([band, loop, ribbon], stones, band_w, BAND_T, r0 + RIBBON_T + 0.3, (2 * half_x, 2 * half_y))


ROW_BEAD_X_STONE = 0.4     # a row's cast pin (hand-raised beads are 0.2-0.25 x: PV-040; the rule's 0.5 x read heavy)
ROW_BEAD_MIN_MM = 0.40     # the smallest that prints, casts and holds (PV-019, min.bead.18k)
ROW_BEAD_NOTE = ("Row beads: the cast file carries them as ball-topped pins at the girdles; the setter pushes each over "
                 "and rounds it with a beading tool. The pictures show the beads as set.")


def _row_beads(placed: list, *, karat: int) -> list:
    """At each junction a pair of beads, one each side of the row line, each biting both neighbours; on a stone's open
    side (a run's end, a wide gap) its own pair on the diagonals. One bead size a row, grown from ROW_BEAD_X_STONE only as
    far as the pair needs to stand apart: smaller beads doubled into lumps, one bead left two opposite points."""
    import seats
    from cad.plan import _bead, _own_beads, stone_frame, BEAD_BITE_MM, BEAD_LIFT
    P = [np.asarray(s.position, float) for s in placed]
    D = [min(s.size_mm) for s in placed]
    bd = max(ROW_BEAD_MIN_MM, ROW_BEAD_X_STONE * max(D), seats.bead_floor(max(D), karat))
    largest = 1.35 * max(seats.pave_bead(d, karat) for d in D)  # a junction that asks for more is a gap, not two neighbours

    def pair(i: int, j: int, bd: float):
        """(from stone i along the row, off the row line) of the pair's beads, or None where they would not bite both
        stones and stand apart."""
        pitch = float(np.linalg.norm(P[j] - P[i]))
        at = pitch / 2 + (D[i] - D[j]) / 4  # midway between the girdles
        off2 = min((w / 2 + bd / 2 - BEAD_BITE_MM) ** 2 - x ** 2 for w, x in ((D[i], at), (D[j], pitch - at)))
        return (at / pitch, math.sqrt(off2)) if off2 >= (0.45 * bd) ** 2 else None

    near = [(i, j) for i in range(len(placed)) for j in range(i + 1, len(placed)) if pair(i, j, largest)]
    for i, j in near:
        while not pair(i, j, bd):
            bd = min(bd + 0.01, largest)
    toward, out = [[] for _ in placed], []

    def stand(q, n, d):
        out.append(seats.place(_bead(bd, BEAD_LIFT * d, fine=True), stone_frame(q, n)))

    for i, j in near:
        step = P[j] - P[i]
        part, off = pair(i, j, bd)
        n = np.add(placed[i].direction, placed[j].direction)
        side = np.cross(n, step)
        for sign in (1, -1):
            stand(P[i] + step * part + sign * off * side / np.linalg.norm(side), n, 0.5 * (D[i] + D[j]))
        toward[i].append(step)
        toward[j].append(-step)
    for s, p, d, held in zip(placed, P, D, toward):
        for q in _own_beads(s, bd):
            if all(np.dot(q - p, t) <= 0 for t in held):
                stand(q, s.direction, d)
    return out


def build(d: dict, e: dict, karat: int) -> list[Part]:
    r0 = d["id_mm"] / 2
    p = e["params"]
    if e["template"] == "shank.loop.band":
        return [Part(e["name"], "shank", _band(r0, float(p["w"])))]
    if e["template"] == "shank.loop.wire":
        r_mid = r0 + BAND_T * 0.75
        strips = [_strip(k, float(p["strip_w"]), BAND_T, r0, "the strip") for k in STRIP]
        wires = [_wire(LOOP, float(p["wire_d"]), r_mid, "the wire loop"),
                 _wire(WEB, float(p["wire_d"]), r0 + p["wire_d"] / 2, "the web")]
        return [Part(e["name"], "ornament", K.union(strips + wires))]
    if e["template"] == "shank.loop.ribbon":
        from cad.plan import _stones_of, seat_stones
        solid = _strip(RIBBON, float(p["w"]), float(p["t"]), r0, "the pave ribbon")
        cutters, _, placed = seat_stones(_stones_of(d, e["name"]), e["name"], karat)
        return [Part(e["name"], "setting", solid, placed, cutters=cutters, retainers=_row_beads(placed, karat=karat),
                     meta={"row_beads": True})]
    raise PlanGap(f"no builder for {e['template']} ({e['name']})")
