"""A row of large stones across the top of a ring: the shared-prong row and the bar (cad.plan's head.shared_prong and
head.bar).

- `head.shared_prong`  the stones follow the finger. The band itself widens and thickens under them (`carry`), every
                       stone sits in a cone cut into it with a light hole below, and at each joint a pair of claws
                       holds both neighbours. Gauges: pairs/adcad323 (head width = stone + 0.95, tips over the crowns).
- `head.bar`           the stones stand in one plane on a straight block with a rim on both sides and a pair of
                       beads in every gap. Gauges: pairs/fivestone; bench_setting channel.bead_set_bar.

`layout` is the one place that decides where the stones stand; the intent writes its stones down from it and `build`
makes the metal for exactly those. Ring frame (cad.types.FRAME: finger axis Y, head +Z), mm. Stone width = across the
finger, unless the row turns its stones (east-west is along the row, the way a row is read).
"""
from __future__ import annotations

import math
import warnings
from dataclasses import dataclass, replace

import manifold3d as m3d
import numpy as np
from scipy.ndimage import gaussian_filter1d

import seat_rules
from cad import contour as K
from cad import heads as H
from cad.types import Assembly, Part, PlanGap, StonePlacement

SHARED, BAR = "head.shared_prong", "head.bar"
TEMPLATES = (SHARED, BAR)

GAP_MM = {SHARED: 0.12, BAR: 0.2}  # girdle to girdle: a shared claw or bead reaches over both stones across it
BITE_MM = {SHARED: 0.18, BAR: 0.12}  # how far a claw or bead leans over each girdle it holds
# A culet over the finger, above its light hole. pairs/fivestone has blind seats under its 1.5 mm stones; ours are
# open: a stone never stands on its culet, it can be cleaned, and one cast in place needs the hole (CIP-034).
CULET_MM = {SHARED: 0.6, BAR: 1.2}
SIDE_MM = {SHARED: 0.47, BAR: 0.6}  # metal beside a stone: the shoulder a claw stands on, the bar's rim
SINK_OVER_W = 0.10       # a shared-prong girdle stands this x the stone's width over the band, light from the side
CHANNEL_MM = 0.3         # the bar's stones stand in a channel this deep, its rim level with the girdles
CHANNEL_FIT_MM = 0.05    # each side (bead_set_bar channel_width)
BAR_END_MM = 0.75        # the bar past its last bead
BEAD_OVER_W = 0.37       # a bar's bead over its stone (pairs/fivestone 0.55 on 1.5)
BLEND_DEG = 35.0         # the band is back to its own section this far past the row
ROW_END_DEG = 100.0      # a row across the top runs no further round: the back stays a sizing segment
ROW_FIT_DEG = 75.0       # stones read too large for their count step down until the row ends here (a half eternity)
LEAST_STONE_MM = 1.2
SMOOTH_SAMPLES = 2.4     # the band's own samples are smoothed over this many before the row's section is blended in
FOOT_MM = 0.6            # a claw starts this deep in the metal
SHARED_CLAW = 1.3        # a claw that holds two stones over the one-stone claw (pairs/adcad323 0.9 along the row)
CLAW_FOOT = 1.2          # a claw's foot over its tip
CLAW_MARGIN = 1.15       # a claw thickened to reach is this much over the least that does, so the pair stands apart


@dataclass(frozen=True)
class Seat:
    """One stone of a row: its girdle centre, its table normal and the direction of the row through it."""
    position: np.ndarray
    normal: np.ndarray
    along: np.ndarray


@dataclass(frozen=True)
class Layout:
    template: str
    shape: str
    row_mm: float        # the stone's size along the row
    across_mm: float     # ... and across it (along the finger)
    r_in: float
    girdle: float        # girdle centre over the finger, at the top of the ring
    pitch: float         # girdle centre to girdle centre
    seats: tuple
    asked: tuple | None = None  # (row_mm, across_mm) as ordered, when `fitted` had to step the stones down

    @property
    def note(self) -> str:
        """The line the maker must read when the row is not the one asked for; "" when it is."""
        if not self.asked:
            return ""
        return (f"{len(self.seats)} stones of {self.asked[0]:g} x {self.asked[1]:g} mm asked, too long for this finger; "
                f"set at {self.row_mm:g} x {self.across_mm:g} mm")

    @property
    def width(self) -> float:
        """The size the stone's depth goes by."""
        return min(self.row_mm, self.across_mm)

    @property
    def head_w(self) -> float:
        """The head's metal along the finger."""
        return self.across_mm + 2 * SIDE_MM[self.template]

    @property
    def half_deg(self) -> float:
        """Where the row ends, from the top."""
        if self.template == BAR:
            return math.degrees(math.atan2(self.bar_length / 2, self.r_in + self.girdle))
        return len(self.seats) * self.pitch_deg / 2  # counted, not read off the last stone: past 180 deg that wraps

    @property
    def pitch_deg(self) -> float:
        return math.degrees(2 * math.asin(min(1.0, self.pitch / 2 / (self.r_in + self.girdle))))

    @property
    def bar_length(self) -> float:
        return len(self.seats) * self.pitch + 2 * BAR_END_MM

    @property
    def under(self) -> float:
        """The band's thickness under the stones."""
        if self.template == BAR:
            return self.girdle - CHANNEL_MM
        return self.girdle - SINK_OVER_W * self.width


def layout(template: str, shape: str, count: int, row_mm: float, across_mm: float, id_mm: float) -> Layout:
    """Where `count` stones stand. PlanGap when they do not fit across the top of the finger."""
    if template not in TEMPLATES:
        raise PlanGap(f"no stone row for {template}")
    r_in, w = id_mm / 2, min(row_mm, across_mm)
    pr = H.proportions(shape, w)
    girdle = CULET_MM[template] + pr["pavilion"] + pr["girdle"] / 2
    # the girdles of a row round the finger lean together under their middle: the gap is kept at their lower edges
    r = r_in + girdle
    lean = pr["girdle"] / 2 * row_mm / r if template == SHARED else 0.0
    pitch = row_mm + GAP_MM[template] + lean
    if template == BAR:
        xs = (np.arange(count) - (count - 1) / 2) * pitch
        up, along = np.array([0.0, 0.0, 1.0]), np.array([1.0, 0.0, 0.0])
        seats = [Seat(np.array([x, 0.0, r]), up, along) for x in xs]
        if xs[-1] > r_in:  # its light hole would come down beside the finger and cut the ring through (3 x 10 mm)
            raise PlanGap(f"{count} x {shape} {row_mm:g} mm in a bar: the end stones stand {xs[-1]:.1f} mm from the "
                          f"middle, past the finger ({r_in:.1f} mm); order a shared-prong row")
    else:
        step = 2 * math.asin(min(1.0, pitch / 2 / r))
        seats = []
        for a in (np.arange(count) - (count - 1) / 2) * step:
            up = np.array([math.sin(a), 0.0, math.cos(a)])
            seats.append(Seat(r * up, up, np.array([math.cos(a), 0.0, -math.sin(a)])))
    out = Layout(template, shape, row_mm, across_mm, r_in, girdle, pitch, tuple(seats))
    if out.half_deg > ROW_END_DEG:
        raise PlanGap(f"{count} x {shape} {row_mm:g} mm along the row reach {out.half_deg:.0f} deg from the top "
                      f"(at most {ROW_END_DEG:.0f})")
    return out


def fitted(template: str, shape: str, count: int, row_mm: float, across_mm: float, id_mm: float) -> Layout:
    """The layout of a counted row. The count is what the photo shows and the size its weak number (the larger side of a
    fancy stone read as its width, adcad323): stones that would run past ROW_END_DEG step down by 0.1 mm of width,
    their proportions kept, until the row ends at ROW_FIT_DEG."""
    try:
        return layout(template, shape, count, row_mm, across_mm, id_mm)
    except PlanGap:
        w = min(row_mm, across_mm)
        for k in np.arange(math.floor(10 * w) / 10, LEAST_STONE_MM - 1e-9, -0.1) / w:
            try:
                lay = layout(template, shape, count, round(k * row_mm, 2), round(k * across_mm, 2), id_mm)
            except PlanGap:
                continue
            if lay.half_deg <= ROW_FIT_DEG:
                lay = replace(lay, asked=(row_mm, across_mm))
                warnings.warn(lay.note, stacklevel=2)
                return lay
        raise


def carry(lay: Layout, path: dict, floor_t: float) -> dict:
    """The band's path made to carry the row: as wide as the head and as thick as the stones need under it, back to its
    own section BLEND_DEG further round. Beside a bar the band keeps its own thickness: the block brings the metal."""
    th = np.abs(np.asarray(path["theta"], float))
    k = np.clip((lay.half_deg + BLEND_DEG - th) / BLEND_DEG, 0.0, 1.0)
    k = k * k * (3 - 2 * k)
    w, t = (gaussian_filter1d(np.asarray(path[c], float), SMOOTH_SAMPLES, mode="mirror") for c in ("w", "t"))
    head_t = lay.under if lay.template == SHARED else max(floor_t, min(lay.under, float(t.max())))
    wide, thick = np.maximum(w, w + k * (lay.head_w - w)), t + k * (head_t - t)
    return {**path, "w": np.round(wide, 3).tolist(), "t": np.round(np.maximum(thick, floor_t), 3).tolist()}


def ring(lay: Layout, band_w: float, band_t: float, karat: int, material: str = "diamond") -> Assembly:
    """A plain half-round band of `band_w` x `band_t` carrying the row: the band widened and thickened by `carry`, then
    the row `build` makes over it. Union, mesh and stones: cad.plan.union / to_mesh, Assembly.stones()."""
    from cad.plan import _closed_loop, _tube
    deg = list(range(0, 181, 5))
    flat = {"theta": deg, "w": [band_w] * len(deg), "t": [band_t] * len(deg), "y": [0.0] * len(deg),
            "r_in": [lay.r_in] * len(deg), "mirror": True}
    path = carry(lay, flat, band_t)
    asm = Assembly(meta={"intent": {"id_mm": 2 * lay.r_in}})
    asm.add(Part("shank", "shank", _tube(_closed_loop(path), "d", 0.15, closed=True)[0]),
            build("row", lay, path, karat, material))
    return asm


def _reach_x(lay: Layout, radius: float) -> float:
    """How far along the row from a stone's middle a joint's holder stands, at the height it closes over the girdle."""
    if lay.template != SHARED:
        return lay.pitch / 2
    top = H.retainer_top(lay.width, H.proportions(lay.shape, lay.width)["girdle"] / 2, 2 * radius)
    # the stones of a row round the finger lean apart upwards: at the claw's dome the joint is further from them
    return (lay.r_in + lay.girdle + top - radius) * math.tan(math.radians(lay.pitch_deg / 2))


def _holder_offset(lay: Layout, radius: float) -> float:
    """How far off the row's centre line a claw or bead of `radius` stands at a joint, so that it leans BITE_MM over the
    girdles on both sides. PlanGap when no place does."""
    c = H.outline(lay.shape, max(lay.row_mm, lay.across_mm), lay.width)
    outline = c.at(0.0) if lay.row_mm >= lay.across_mm else c.at(0.0)[:, ::-1]
    v = np.arange(0.0, lay.across_mm / 2 + radius, 0.005)
    q = np.c_[np.full(len(v), _reach_x(lay, radius)), v]
    near = np.linalg.norm(q[:, None] - outline[None], axis=2).min(axis=1)
    held = np.flatnonzero(near <= radius - BITE_MM[lay.template])
    if not len(held):
        raise PlanGap(f"a holder of {2 * radius:.2f} mm does not reach the stones {lay.pitch:.2f} mm apart")
    return float(v[held[-1]])


def _joints(lay: Layout) -> list[tuple[np.ndarray, np.ndarray]]:
    """(point between two girdles, outward normal) of every joint and of the row's two ends."""
    s = lay.seats
    if lay.template == BAR:
        up = s[0].normal
        return [(s[0].position + (i - 0.5) * lay.pitch * s[0].along, up) for i in range(len(s) + 1)]
    a0 = math.radians(lay.half_deg)
    r = lay.r_in + lay.girdle
    out = []
    for a in np.linspace(-a0, a0, len(s) + 1):
        up = np.array([math.sin(a), 0.0, math.cos(a)])
        # between the two stones' middles: a claw's foot is measured from here, its tip from `_lift` higher
        out.append((r * math.cos(math.radians(lay.pitch_deg / 2)) * up, up))
    return out


def holder_radius(lay: Layout, karat: int) -> float:
    """The tip radius of the row's claws or beads."""
    if lay.template == BAR:
        return BEAD_OVER_W * lay.width / 2
    radius = SHARED_CLAW * seat_rules.prong_diameter(lay.width, lay.shape, karat) / 2
    for _ in range(3):  # large stones lean further apart: a claw thick enough to reach both
        radius = max(radius, CLAW_MARGIN * (_reach_x(lay, radius) - lay.row_mm / 2 + BITE_MM[lay.template]))
    return radius


def _lift(lay: Layout) -> float:
    """How far over its joint point the girdles of a shared-prong row meet: each girdle plane touches the stones'
    circle at its stone's middle, so its edge stands outside it (0.1 mm at 2.5 mm stones, 0.8 mm at 6: CC-03)."""
    if lay.template != SHARED:
        return 0.0
    c = math.cos(math.radians(lay.pitch_deg / 2))
    return (lay.r_in + lay.girdle) * (1 / c - c)


def _holders(lay: Layout, karat: int) -> m3d.Manifold:
    """The claws or beads: a pair at every joint, each a round post from inside the metal to its tip over the crowns."""
    radius = holder_radius(lay, karat)
    pr = H.proportions(lay.shape, lay.width)
    top = H.retainer_top(lay.width, pr["girdle"] / 2, 2 * radius)  # over the girdle's middle
    off = _holder_offset(lay, radius)
    foot = lay.under - lay.girdle - FOOT_MM
    wide = CLAW_FOOT if lay.template == SHARED else 1.0
    out = []
    for q, up in _joints(lay):
        for side in (-1.0, 1.0):
            p = q + np.array([0.0, side * off, 0.0])
            out.append(m3d.Manifold.batch_hull([K.ball(wide * radius, p + up * foot), K.ball(radius, p + up * (_lift(lay) + top - radius))]))
    return K.union(out)


def _block(lay: Layout, band_t: float) -> m3d.Manifold:
    """The bar: a straight block with softened edges down into the band, a channel along it for the stones."""
    z1 = lay.r_in + lay.girdle + H.proportions(lay.shape, lay.width)["girdle"] / 2
    half = lay.bar_length / 2
    # its ends stand in the middle of the band there: ending at the finger they ran out to a knife edge
    z0 = math.sqrt(max((lay.r_in + band_t / 2) ** 2 - half ** 2, 0.0))
    e = 0.15
    corners = [K.ball(e, (sx * (half - e), sy * (lay.head_w / 2 - e), z))
               for sx in (-1, 1) for sy in (-1, 1) for z in (z0, z1 - e)]
    channel = m3d.Manifold.cube([len(lay.seats) * lay.pitch, lay.across_mm + 2 * CHANNEL_FIT_MM, 2 * CHANNEL_MM], True)
    return m3d.Manifold.batch_hull(corners) - channel.translate([0.0, 0.0, z1])


def build(name: str, lay: Layout, path: dict, karat: int, material: str = "diamond", setting: str = "prong") -> Part:
    """The row's metal over its band (`path`, from `carry`), its stones and their seats."""
    import seats
    from cad.plan import stone_frame
    metal = _holders(lay, karat)
    if lay.template == BAR:
        band_t = float(np.interp(lay.half_deg, np.abs(path["theta"]), path["t"]))
        metal = metal + _block(lay, band_t)
    L, W = max(lay.row_mm, lay.across_mm), lay.width
    middle = (0.0, 0.0, H.girdle_z(lay.shape, W) + H.proportions(lay.shape, W)["girdle"] / 2)
    # a bar's end stones stand higher over the finger than its middle one
    x = lay.bar_length / 2 if lay.template == BAR else 0.0
    rise = lay.r_in - math.sqrt(max(lay.r_in ** 2 - x ** 2, 0.0))
    cutter = H.seat_cutter(lay.shape, L, W, depth=lay.girdle + rise + 1.0)
    stones, cutters = [], []
    for s in lay.seats:
        x = s.along if lay.row_mm >= lay.across_mm else np.array([0.0, 1.0, 0.0])
        cutters.append(seats.place(cutter, stone_frame(s.position, s.normal, x, middle)))
        stones.append(StonePlacement(lay.shape, (W,) if lay.shape == "round" else (L, W), tuple(s.position),
                                     tuple(s.normal), setting, None if lay.shape in H.SQUARE else tuple(x), material, name))
    return Part(name, "head", metal, stones, cutters, meta={
        "kind": "row", "template": lay.template, "holders": 2 * (len(stones) + 1),
        "holder_d": round(2 * holder_radius(lay, karat), 3),
        "stock_mm": round(H.retainer_top(lay.width, H.proportions(lay.shape, lay.width)["girdle"] / 2,
                                         2 * holder_radius(lay, karat))
                          - H.proportions(lay.shape, lay.width)["girdle"] / 2
                          - H.proportions(lay.shape, lay.width)["crown"], 2),
        **({"said": lay.note} if lay.asked else {})})
