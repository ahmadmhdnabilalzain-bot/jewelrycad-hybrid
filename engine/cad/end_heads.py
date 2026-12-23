"""Two heads on the ends of a bypass band (toi et moi; pairs/rg173: a 1 + 6 cluster beside a tube-set stone).

The band runs once round the finger; each end leaves the ring's middle plane and finishes inside its own head, and the
two heads stand side by side over the finger and share a wall, so the ring is one body. A head is

- `bezel`    a tube round one stone, open to the finger (setting.bezel_tube)
- `disc`     a cluster in a rimmed disc, its stones held by shared beads, hollow from the finger side
- `claw`     a claw head on a pad

`layout` is the one place that decides where heads and stones stand: the intent writes its stones down from it, and
`build` makes the metal for exactly those. Ring frame (cad.types.FRAME: finger axis Y, head +Z), mm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

from cad import contour as K
from cad import heads as H
from cad.types import Part, PlanGap

TEMPLATE = "head.end"
KINDS = ("bezel", "disc", "claw")

CULET_MM = 0.6            # the deepest culet over the finger
SHARE_MM = 0.2            # the two heads' walls run this far into each other
FINGER_SPREAD_MM = 4.5    # the heads stand at most this far apart along the finger; larger ones step round the band
STEEPEST_DEG, FLATTEST_DEG = 90, 40  # the line through both heads, from the band's direction
RIM_MM, RIM_FIT_MM = 0.5, 0.08       # a disc's rim (pairs/rg173: 4.55 over 3.55) and its clearance to the stones
RIM_OVER_GIRDLE_MM = 0.1
ROUND_ASPECT = 1.2        # a cluster no longer than this x its width stands in a round disc
BEAD_BITE_MM = 0.14       # a disc's bead leans this far over the girdles it holds
FLOOR_MM = 0.9            # a disc's floor under its seats
PAD_SCALE = 0.86          # a claw head's pad, x the stone's outline
PAD_MM = 1.2              # ... and its least height over the finger
FADE_DEG = 100.0          # the band is back in the ring's middle plane this far from the top
END_W_OVER_BOTTOM = 0.72  # a band end's width over the band's at the bottom (pairs/rg173)
END_W_SHARE = 0.75        # ... and at most this x its head's width
UNDER_MM = 0.5            # every head reaches this far below the finger's surface: the bore trims it


@dataclass(frozen=True)
class HeadSpec:
    """One end's head: its stones (x along the band, y along the finger, about the head's centre)."""
    kind: str
    shape: str
    length: float      # of one stone, along the finger
    width: float
    slots: tuple = ((0.0, 0.0),)
    material: str = "diamond"


@dataclass(frozen=True)
class End:
    spec: HeadSpec
    theta_deg: float   # where the head stands round the finger
    y: float           # ... and along it
    seat: float        # its seat plane over the finger
    radius: float      # its metal's reach from its centre


@dataclass(frozen=True)
class Layout:
    r_in: float
    ends: tuple        # (End at +theta, End at -theta)

    @property
    def top(self) -> float:
        return max(e.seat + H.girdle_z(e.spec.shape, e.spec.width) + sum(
            H.proportions(e.spec.shape, e.spec.width)[k] for k in ("girdle", "crown")) for e in self.ends)

    @property
    def footprint(self) -> tuple[float, float]:
        """The heads' extent along the band and along the finger."""
        xs = [s * (self.r_in * math.sin(math.radians(e.theta_deg)) + s * e.radius) for e in self.ends for s in (-1, 1)]
        ys = [e.y + s * e.radius for e in self.ends for s in (-1, 1)]
        return 2 * max(abs(x) for x in xs), max(ys) - min(ys)


def _margin(spec: HeadSpec, karat: int) -> float:
    """The metal outside the stones' girdles."""
    import seat_rules
    if spec.kind == "bezel":
        return H.HEAD_RULES["fit"] + seat_rules.bezel_walls(spec.width, karat)[0]
    if spec.kind == "disc":
        return RIM_FIT_MM + RIM_MM
    return 0.6 * H.prong_d(spec.width, karat, spec.shape)


def _outside(spec: HeadSpec) -> np.ndarray:
    """What the head's margin of metal runs round: its stones' girdles, or its disc's edge. (x along the band, y along
    the finger.)"""
    if spec.kind != "disc":
        return _girdles(spec)
    e = _disc_edge(spec).at(-RIM_FIT_MM)
    return np.c_[-e[:, 1], e[:, 0]]


def _girdles(spec: HeadSpec) -> np.ndarray:
    """Every girdle point of the head, about its centre, (x along the band, y along the finger)."""
    p = H.outline(spec.shape, spec.length, spec.width).at(0.0)[:, ::-1]  # the length lies along the finger
    return np.vstack([p + np.asarray(s, float) for s in spec.slots])


def _apart(a: np.ndarray, b: np.ndarray, u: np.ndarray, gap: float) -> float:
    """How far apart along u the heads with outsides a and b stand to be `gap` apart (each taken as its convex hull,
    so the distance only grows on the way out)."""
    from shapely.affinity import translate
    from shapely.geometry import MultiPoint
    A, B = MultiPoint(a).convex_hull, MultiPoint(b).convex_hull
    lo, hi = 0.0, float(np.ptp(a @ u) + np.ptp(b @ u) + gap + 1.0)
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if translate(A, *(mid * u)).distance(B) < gap else (lo, mid)
    return hi


def layout(first: HeadSpec, second: HeadSpec, id_mm: float, karat: int) -> Layout:
    """Where the two heads stand: side by side along the finger, as rg173's, or, when that would be wider than
    FINGER_SPREAD_MM, on a diagonal that steps round the band. Balanced about the top of the ring."""
    for s in (first, second):
        if s.kind not in KINDS:
            raise PlanGap(f"no head of the kind {s.kind!r} for a band's end (known: {', '.join(KINDS)})")
    r = id_mm / 2
    a, b = _outside(first), _outside(second)
    ma, mb = _margin(first, karat), _margin(second, karat)
    for deg in range(STEEPEST_DEG, FLATTEST_DEG - 1, -5):
        u = np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))])
        sep = _apart(a, b, u, ma + mb - SHARE_MM)
        if sep * u[1] <= FINGER_SPREAD_MM:
            break
    # the metal's middle over the top of the ring, along the line and across it
    out_a, out_b = float((a @ u).max() + ma), float(-(b @ u).min() + mb)
    at_a = (sep + out_b - out_a) / 2
    ends = []
    for spec, at in ((first, at_a), (second, at_a - sep)):
        pr = H.proportions(spec.shape, spec.width)
        seat = CULET_MM + pr["pavilion"] - H.girdle_z(spec.shape, spec.width)
        x, y = at * u
        reach = float(np.linalg.norm(_outside(spec), axis=1).max() + _margin(spec, karat))
        ends.append(End(spec, math.degrees(x / (r + seat)), float(y), seat, reach))
    return Layout(r, tuple(ends))


def _frame(lay: Layout, e: End) -> np.ndarray:
    """4 x 4 head -> ring: the head's seat plane at z = 0, its stones' length (local x) along the finger."""
    t = math.radians(e.theta_deg)
    n = np.array([math.sin(t), 0.0, math.cos(t)])
    M = np.eye(4)
    M[:3, 0], M[:3, 2] = (0.0, 1.0, 0.0), n
    M[:3, 1] = np.cross(n, M[:3, 0])
    M[:3, 3] = (lay.r_in + e.seat) * n + np.array([0.0, e.y, 0.0])
    return M


def _local(spec: HeadSpec) -> list[tuple[float, float]]:
    """The slots in the head's own frame (local x along the finger, local y against the band's direction)."""
    return [(float(y), float(-x)) for x, y in spec.slots]


def _below(lay: Layout, e: End) -> float:
    """From the seat plane down past the finger's surface under the whole head."""
    drop = lay.r_in - math.sqrt(max(lay.r_in ** 2 - min(e.radius, 0.9 * lay.r_in) ** 2, 0.0))
    return e.seat + drop + UNDER_MM


def _bezel(lay: Layout, e: End, karat: int, name: str) -> Part:
    s = e.spec
    pr = H.proportions(s.shape, s.width)
    import seat_rules
    top = H.girdle_z(s.shape, s.width) + pr["girdle"] + seat_rules.bezel_lip_height(pr["crown"])
    down = _below(lay, e)
    part = H.bezel_head(s.shape, s.length, s.width, height=top + down, karat=karat, material=s.material, name=name)
    # the tube's bore is cut from the band's end inside it too
    rim = H.outline(s.shape, s.length, s.width)
    k = H.seats.RULES["cone_rim_ratio"] - 2 * H.BEZEL_RIM_STEP / s.width
    part.cutters.append(K.loft([(rim.at(0.0, k), -down - 0.1), (rim.at(0.0, k), 0.01)]))
    return part


def _disc_edge(spec: HeadSpec) -> K.Contour:
    """The inside of a disc's rim, in the head's own frame: a circle round a cluster about as long as it is wide, else
    the outline its stones draw."""
    g = np.vstack([H.outline(spec.shape, spec.length, spec.width).at(0.0) + p for p in _local(spec)])
    if np.ptp(g[:, 0]) < ROUND_ASPECT * np.ptp(g[:, 1]) and np.ptp(g[:, 1]) < ROUND_ASPECT * np.ptp(g[:, 0]):
        r = float(np.linalg.norm(g, axis=1).max()) + RIM_FIT_MM
        t = np.linspace(0, 2 * math.pi, K.segments(r), endpoint=False)
        return K.contour(np.c_[r * np.cos(t), r * np.sin(t)])
    hull = m3d.CrossSection.hull_points(g.tolist()).offset(RIM_FIT_MM, m3d.JoinType.Round, 2.0, 64).simplify(0.005)
    return K.contour(np.asarray(hull.to_polygons()[0], float))


def _disc(lay: Layout, e: End, karat: int, name: str) -> Part:
    s = e.spec
    spots = _local(s)
    inner, pr, down = _disc_edge(s), H.proportions(s.shape, s.width), _below(lay, e)
    zt = H.girdle_z(s.shape, s.width) + pr["girdle"]
    rim_top = zt + RIM_OVER_GIRDLE_MM
    drum = K.slab(inner, -down, rim_top, RIM_MM, round_top=0.15) - K.slab(inner, 0.0, rim_top + 1.0)
    if s.shape == "round":
        d = H.prong_d(s.width, karat)
        beads = H.gap_beads(np.array(spots), s.width, d, BEAD_BITE_MM)
        tip = H.retainer_top(s.width, zt, d) - d / 2
        held = [m3d.Manifold.batch_hull([K.ball(d / 2, (x, y, -FLOOR_MM / 2)), K.ball(d / 2, (x, y, tip))]) for x, y in beads]
        part = Part(name, "head", K.union([drum, *held]),
                    [H.stone(s.shape, s.length, s.width, "cluster", s.material, name, p) for p in spots],
                    [H.seat_cutter(s.shape, s.length, s.width, depth=down, hole_ratio=H.HEAD_RULES["cup_hole_ratio"])
                     .translate([*p, 0.0]) for p in spots])
    else:
        part = H.cluster_head([{"shape": s.shape, "L": s.length, "W": s.width, "x": x, "y": y} for x, y in spots],
                              karat=karat, material=s.material, name=name)
        part.shape = drum + part.shape
    # hollow from the finger, its wall the rim's and a little more
    if down - UNDER_MM > FLOOR_MM + 0.3:
        part.cutters.append(K.slab(inner, -down - 0.1, -FLOOR_MM, -0.35, round_top=0.25))
    return part


def _claw(lay: Layout, e: End, karat: int, name: str) -> Part:
    s = e.spec
    part = H.claw_head(s.shape, s.length, s.width, karat=karat, material=s.material, name=name)
    down = _below(lay, e)
    top = max(part.meta["basket_z"] + 0.4, PAD_MM - e.seat)
    pad = K.loft([(H.outline(s.shape, s.length, s.width, fill=True).at(d, PAD_SCALE), z)
                  for d, z in ((0.0, -down), (0.0, top - 0.25), (-0.08, top - 0.08), (-0.25, top))])
    part.shape = part.shape + pad
    part.cutters.append(H.seat_cutter(s.shape, s.length, s.width, depth=down + 0.1))
    return part


def build(name: str, lay: Layout, which: int, karat: int) -> Part:
    """The head of one end, in the ring frame."""
    e = lay.ends[which]
    part = {"bezel": _bezel, "disc": _disc, "claw": _claw}[e.spec.kind](lay, e, karat, name)
    part.meta = {"kind": "end", "head": e.spec.kind, "stones": len(e.spec.slots), "theta_deg": round(e.theta_deg, 2)}
    return H.place(part, _frame(lay, e))


def stones(lay: Layout, which: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """(girdle centre, table normal) of the end's stones."""
    e = lay.ends[which]
    M = _frame(lay, e)
    z = H.girdle_z(e.spec.shape, e.spec.width) + H.proportions(e.spec.shape, e.spec.width)["girdle"] / 2
    return [((M @ np.array([x, y, z, 1.0]))[:3], M[:3, 2]) for x, y in _local(e.spec)]


def strand(lay: Layout, path: dict) -> dict:
    """The band from the first head round the bottom to the second, each end inside its head. Its section is the
    bottom's, drawing in evenly to END_W_SHARE of its head (pairs/rg173: 1.43 at the bottom, 1.0 at the head, one
    thickness); its centre line leaves the ring's middle plane from FADE_DEG on."""
    a, b = lay.ends
    th = np.linspace(a.theta_deg, 360.0 + b.theta_deg, 145)
    off = np.minimum(th, 360.0 - th)  # from the top, either way
    wb, tb = float(path["w"][-1]), float(path["t"][-1])
    y, w = np.zeros_like(th), np.full_like(th, wb)
    for e, side in ((a, th <= 180), (b, th > 180)):
        def fade(to: float) -> np.ndarray:
            k = np.clip((off - abs(e.theta_deg)) / (to - abs(e.theta_deg)), 0.0, 1.0)
            return 1 - k * k * (3 - 2 * k)
        end_w = min(END_W_OVER_BOTTOM * wb, END_W_SHARE * 2 * e.radius)
        y = np.where(side, e.y * fade(FADE_DEG), y)
        w = np.where(side, wb + (end_w - wb) * fade(150.0), w)
    n = len(th)
    return {"theta": th.tolist(), "w": w.round(4).tolist(), "t": [tb] * n, "y": y.round(4).tolist(), "r_in": [lay.r_in] * n}
