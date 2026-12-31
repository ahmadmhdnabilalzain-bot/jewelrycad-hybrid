"""The stones of a bangle, cuff or strip: exactly the count that was read, each in a real seat, centred on the front.

- pave: a hexagonal field on the crown; every seat is cut to the stone, drilled through, and closed by beads shared
  between the stones (20.stl; seats.bead_diameter);
- flush and bezel: a wall that rises past the girdle, for the setter to burnish over the stone;
- prong: the claw basket of seat.py standing on the band (a box station), or, where a beaded box was read, a square
  box with a bead-tipped post at each corner sunk into the band.

A stone's local frame: girdle centre at the origin, table +Z, length along the band. Units mm."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
from scipy.spatial import cKDTree

import bracelet as BR
import detail_metrics as DM
import export as E
import findings as F
import seats as S

from . import seat
from .bangle_curves import Curve
from .bangle_surfaces import Band
from .model import BEADED_BOX, BraceletError, Design, Gem

PAVE_GAP = 0.15  # metal between two girdles (track K 0.22; seats.pave_pitch 0.05 leaves no wall between open seats)
BEAD_REACH = 0.9  # a bead ends inside this share of the girdle radius, over the crown
GIRDLE_UNDER = 0.10  # a pave girdle lies this share of the stone under the surface
FIELD_EDGE = 0.8  # plain metal outside the outer rows
FRONT_SHARE = 0.42  # a pave field covers at most this share of the loop before it takes another row
MAX_FIELD_WIDTH = 10.0
STONE_EDGE = 1.2  # metal either side of a single stone
STONE_SPACE = 0.8  # metal between two single stones
SEAT_FLOOR = 0.4  # metal under a culet
BEZEL_WALL, BEZEL_RISE = 0.5, 0.75  # wall thickness; how much of the crown height the wall covers
DRILL = 8.0  # light holes are drilled right through the band
SCATTER = (-1.0, 0.45, 0.9, -0.35)  # sideways places of a scatter, as a share of the free half width
STATION_SPREAD = 0.72  # stations spread over this share of the front
SETTINGS = ("pave", "flush", "bezel", "prong")
# the beaded box head, as shares of the stone's radius unless in mm
BOX_MARGIN = 0.3  # mm the box's sides stand outside the girdle
BOX_CAVITY = 0.75  # half side of the square opening: the box top is the ledge the pavilion bears on
BOX_LEDGE = 0.25  # mm the box top lies under the girdle plane, the posts standing free above it
BOX_SINK = 1.6  # mm a box reaches into the band, past the creases of a rope
BOX_FLOOR = 0.4  # ... keeping this much over the inner face
BEAD_TIP = 0.75  # bead radius on a post, x the post's diameter
BEAD_Z = 0.35  # bead centre over the girdle plane


def is_field(gem: Gem) -> bool:
    return gem.setting == "pave" or gem.arrangement == "pave_field"


def _row_pitch(d: float) -> float:
    return (d + PAVE_GAP) * math.sqrt(3) / 2


def field_width(d: float, rows: int) -> float:
    return (rows - 1) * _row_pitch(d) + d + 2 * FIELD_EDGE


def field_rows(gem: Gem, room: float) -> int:
    """Rows of a pave field: three (one or two for a handful of stones, as read on X06 and X15), more only when the
    field would run past the front of the piece (`room` mm)."""
    d = gem.width
    first = 3 if gem.count >= 24 else 2 if gem.count >= 10 else 1
    most = first
    while field_width(d, most + 1) <= MAX_FIELD_WIDTH:
        most += 1
    for rows in range(first, most + 1):
        if math.ceil(gem.count / rows) * (d + PAVE_GAP) <= room:
            return rows
    return most


def check_supported(design: Design) -> None:
    for g in design.gems:
        if g.setting not in SETTINGS:
            raise BraceletError(f"bangle stones: no builder for a {g.setting!r} setting ({g.count} x {g.shape}); "
                                f"it builds {SETTINGS}")
        if is_field(g) and g.shape != "round":
            raise BraceletError(f"bangle stones: a pave field takes round stones, not {g.shape}")


def needs(design: Design, loop: float) -> tuple[float, float]:
    """(width, wall) the stones ask of the band. loop: the length round the outside."""
    width = wall = 0.0
    for g in design.gems:
        crown, girdle, pavilion = (f * g.width for f in E.CUTS.get(g.shape, E.CUTS["round"])[1:])
        if is_field(g):
            width = max(width, field_width(g.width, field_rows(g, FRONT_SHARE * loop)))
            wall = max(wall, GIRDLE_UNDER * g.width + pavilion + SEAT_FLOOR)
        elif g.setting != "prong":  # a claw basket stands on the band
            width = max(width, g.width + 2 * STONE_EDGE)
            wall = max(wall, (crown if g.setting == "flush" else 0.0) + girdle + pavilion + SEAT_FLOOR)
    return width, wall


def _rounded_square(half: float, radius: float) -> m3d.CrossSection:
    side = 2 * (half - radius)
    return m3d.CrossSection.square([side, side], True).offset(radius, m3d.JoinType.Round, 2.0, seat.CLAW_N)


def _beaded_box(d: float, karat: int, bottom: float) -> m3d.Manifold:
    """A square box for a round stone of diameter d (girdle at z = 0, its base at z = bottom) with a post at each
    corner carrying a bead over the girdle. The stone's seat is not cut yet."""
    r = d / 2
    post = F.karat_value(BR.prong_d(d, "round"), "round", karat)
    at = (r + post / 2 - seat.CLAW_BITE) / math.sqrt(2)  # a post bites the girdle as a claw does
    half = r + BOX_MARGIN
    _, _, girdle, pavilion = (f * d for f in E.CUTS["round"])
    floor = -(girdle / 2 + pavilion + 0.2)  # under the culet
    walls = m3d.Manifold.extrude(_rounded_square(half, half - at), -BOX_LEDGE - bottom).translate([0, 0, bottom])
    cavity = m3d.Manifold.extrude(_rounded_square(BOX_CAVITY * r, 0.2), -floor).translate([0, 0, floor])
    stem = m3d.Manifold.cylinder(BEAD_Z + 2 * BOX_LEDGE, post / 2, post / 2, seat.CLAW_N).translate(
        [0, 0, -2 * BOX_LEDGE])
    bead = m3d.Manifold.sphere(BEAD_TIP * post, DM.segments(BEAD_TIP * post, multiple=4)).translate([0, 0, BEAD_Z])
    corners = [(stem + bead).translate([x, y, 0]) for x in (-at, at) for y in (-at, at)]
    return m3d.Manifold.batch_boolean([walls - cavity, *corners], m3d.OpType.Add)


@dataclass
class Setting:
    """What the stones do to the band: metal to add, cutters, beads to add after the cut, the stones, and the
    stretches (u0, u1) that carry seats cut into the surface (a relief surface is made plain there)."""
    add: list = field(default_factory=list)
    cut: list = field(default_factory=list)
    beads: list = field(default_factory=list)
    stones: list = field(default_factory=list)
    seats: list = field(default_factory=list)
    heads: set = field(default_factory=set)  # the Gem.head kinds built

    def apply(self, body: m3d.Manifold) -> m3d.Manifold:
        if self.add:
            body = m3d.Manifold.batch_boolean([body, *self.add], m3d.OpType.Add)
        if self.cut:
            body = m3d.Manifold.batch_boolean([body, *self.cut], m3d.OpType.Subtract)
        if self.beads:
            body = m3d.Manifold.batch_boolean([body, *self.beads], m3d.OpType.Add)
        return body


def _stone(gem: Gem, frame: np.ndarray) -> E.Stone:
    size = (gem.width,) if gem.shape == "round" else (gem.length, gem.width)
    return E.Stone(gem.shape, size, tuple(frame[:, 3]), tuple(frame[:, 2]), gem.setting, tuple(frame[:, 0]),
                   gem.material)


def _local(gem: Gem) -> E.Stone:
    return _stone(gem, np.c_[np.eye(3), np.zeros(3)])


def _prism(shape: str, L: float, W: float, z0: float, z1: float, n: int = 48) -> m3d.Manifold:
    outline = np.asarray(E._outline("oval" if shape == "cabochon" else shape, L, W, n), float)
    return m3d.Manifold.extrude(m3d.CrossSection([outline]), z1 - z0).translate([0, 0, z0])


def _pave_seat(d: float) -> m3d.Manifold:
    """The stone's body grown by the fit, open above the girdle, with a light hole under the culet."""
    r, n = d / 2 + seat.FIT, 32
    _, _, girdle, pavilion = (f * d for f in E.CUTS["round"])
    hole, z = 0.45 * d / 2, girdle / 2
    drop = pavilion * (1 - hole / (d / 2))
    profile = [(0, -DRILL), (hole, -DRILL), (hole, -z - drop - seat.FIT), (r, -z - seat.FIT), (r, d), (0, d)]
    return m3d.Manifold.revolve(m3d.CrossSection([np.array(profile, float)]), n)


def _wall_seat(gem: Gem, top: float) -> m3d.Manifold:
    """Seat of a flush or bezel stone: its body, a straight wall above the girdle, a light hole."""
    grow = 2 * seat.FIT
    opening = _prism(gem.shape, gem.length + grow, gem.width + grow, 0.0, top)
    hole = m3d.Manifold.cylinder(DRILL, 0.22 * gem.width, 0.22 * gem.width, 32).translate([0, 0, -DRILL])
    return m3d.Manifold.batch_boolean([seat.gem_solid(_local(gem), seat.FIT), opening, hole], m3d.OpType.Add)


class Layout:
    """Places the design's stones on a plain-crowned band between u0 and u1, about `centre`."""

    def __init__(self, curve: Curve, band: Band, u0: float, u1: float, centre: float, karat: int):
        self.curve, self.band, self.karat, self.centre = curve, band, karat, centre
        self.arch = band.arch()
        self.top = band.depth
        start, middle, end = (curve.along(u, self.top) for u in (u0, centre, u1))
        self.room = 2 * min(middle - start, end - middle)
        self.out = Setting()

    def _frame(self, x: float, across: float, lift: float) -> np.ndarray:
        """Stone frame x mm along the crown from the centre, `across` mm round the arch, lifted off the surface."""
        P, N = self.arch.at(np.array(self.arch.length / 2 + across))
        u = float(self.curve.u_beside(self.centre, x, self.top))
        y, z = P + lift * N
        return self.curve.frame(u, float(y), float(z), (float(N[0]), float(N[1])))

    def _span(self, x0: float, x1: float) -> tuple:
        return tuple(self.curve.u_beside(self.centre, [x0, x1], self.top))

    def pave(self, gem: Gem, rows: int) -> None:
        """A field of gem.count stones about the centre."""
        d, pitch, row = gem.width, gem.width + PAVE_GAP, _row_pitch(gem.width)
        n = np.full(rows, gem.count // rows) + (np.arange(rows) < gem.count % rows)
        reach = int(n.max()) // 2 + 3
        grid = [(np.arange(-reach, reach) + (0.25 if k % 2 else 0.75)) * pitch for k in range(-1, rows + 1)]
        across = (np.arange(-1, rows + 1) - (rows - 1) / 2) * row
        spots = np.array([(x, across[k + 1]) for k in range(rows)
                          for x in sorted(grid[k + 1], key=lambda x: (round(abs(x), 6), x))[:n[k]]])
        cutter, lift = _pave_seat(d), -GIRDLE_UNDER * d
        for x, s in spots:
            frame = self._frame(x, s, lift)
            self.out.cut.append(cutter.transform(frame))
            self.out.stones.append(_stone(gem, frame))
        gap = pitch / math.sqrt(3)  # stone centre to the middle of each triangle of the lattice
        radius = max(S.pave_bead(d, self.karat) / 2, gap - BEAD_REACH * d / 2 + 0.04)
        triangles = [((a + b) / 2, across[k] + side * row / 3) for k in range(rows + 2) for side in (-1, 1)
                     if 0 <= k + side < rows + 2 for a, b in zip(grid[k][:-1], grid[k][1:])]
        near, _ = cKDTree(spots).query(np.array(triangles))
        bead = m3d.Manifold.sphere(radius, 20)
        for (x, s), dist in zip(triangles, near):
            if dist < gap * 1.02:
                self.out.beads.append(bead.transform(self._frame(x, s, 0.02)))
        half = n.max() * pitch / 2 + radius + 0.3
        self.out.seats.append(self._span(-half, half))

    def single(self, gem: Gem, x: float, across: float = 0.0) -> None:
        crown = E.CABOCHON_DOME * gem.width if gem.shape == "cabochon" else E.CUTS.get(
            gem.shape, E.CUTS["round"])[1] * gem.width
        girdle = E.CUTS["round"][2] * gem.width
        if gem.head == BEADED_BOX:
            frame = self._box(gem, x, across)
        elif gem.setting == "prong":
            frame = self._basket(gem, x, across)
        elif gem.setting == "flush":
            frame = self._frame(x, across, -crown - girdle / 2)
            self.out.cut.append(_wall_seat(gem, gem.width).transform(frame))
        else:
            frame = self._frame(x, across, girdle)
            grow = 2 * BEZEL_WALL
            rim = _prism(gem.shape, gem.length + grow, gem.width + grow, -SEAT_FLOOR - girdle, BEZEL_RISE * crown)
            self.out.add.append(rim.transform(frame))
            self.out.cut.append(_wall_seat(gem, gem.width).transform(frame))
        self.out.stones.append(_stone(gem, frame))
        if gem.setting != "prong":
            half = gem.length / 2 + BEZEL_WALL + 0.3
            self.out.seats.append(self._span(x - half, x + half))

    def _basket(self, gem: Gem, x: float, across: float) -> np.ndarray:
        """The claw basket, its lower gallery sunk into the band on a solid foot; the culet stays clear above it."""
        b = seat.basket(gem.shape, gem.length, gem.width, self.karat, gem.material)
        frame = self._frame(x, across, -b.bottom - seat.FRAME_T)
        foot = _prism(gem.shape, 0.72 * gem.length, 0.72 * gem.width, b.bottom - 1.0, b.bottom + 0.3)
        self.out.add += [b.metal.transform(frame), foot.transform(frame)]
        return frame

    def _box(self, gem: Gem, x: float, across: float) -> np.ndarray:
        """The beaded box, its girdle high enough that the culet stays over the band, its walls sunk into it."""
        _, _, girdle, pavilion = (f * gem.width for f in E.CUTS["round"])
        lift = girdle / 2 + pavilion + 0.2
        frame = self._frame(x, across, lift)
        sink = min(BOX_SINK, self.band.depth - BOX_FLOOR)
        self.out.add.append(_beaded_box(gem.width, self.karat, -lift - sink).transform(frame))
        self.out.cut.append(seat.gem_solid(_local(gem), seat.FIT).transform(frame))
        self.out.heads.add(BEADED_BOX)
        return frame

    def place(self, design: Design) -> Setting:
        """Fields first, about the centre; single stones evenly over the front, or either side of a field."""
        fields = [g for g in design.gems if is_field(g)]
        if len(fields) > 1:
            raise BraceletError(f"bangle stones: {len(fields)} pave fields of different stones on one band")
        edge = 0.0  # half of the front already taken
        for g in fields:
            rows = field_rows(g, FRONT_SHARE * self.curve.along(self.curve.length, self.top))
            length = math.ceil(g.count / rows) * (g.width + PAVE_GAP) + 2 * FIELD_EDGE
            if length > self.room:
                raise BraceletError(f"bangle stones: {g.count} pave stones of {g.width} mm in {rows} rows need "
                                    f"{length:.1f} mm, the piece has {self.room:.1f}")
            self.pave(g, rows)
            edge = length / 2
        singles = _interleaved([g for g in design.gems if not is_field(g)])
        if singles:
            for gem, x, across in self._places(singles, edge):
                self.single(gem, x, across)
        if len(self.out.stones) != sum(g.count for g in design.gems):
            raise BraceletError(f"bangle stones: {len(self.out.stones)} placed, the reading has "
                                f"{sum(g.count for g in design.gems)}")
        return self.out

    def _places(self, singles: list, edge: float) -> list:
        longest = max(g.length for g in singles) + 2 * BEZEL_WALL * any(g.setting != "flush" for g in singles)
        pitch, n = longest + STONE_SPACE, len(singles)
        if edge:  # either side of the field, outward
            x = np.array([(-1) ** k * (edge + (k // 2 + 0.5) * pitch) for k in range(n)])
        else:
            spread = any(g.role == "station" or g.arrangement == "scatter" for g in singles)
            if spread and n > 1:
                pitch = max(pitch, STATION_SPREAD * self.room / (n - 1))
            x = (np.arange(n) - (n - 1) / 2) * pitch
        if np.abs(x).max() + longest / 2 > self.room / 2:
            raise BraceletError(f"bangle stones: {n} stones of up to {longest:.1f} mm need "
                                f"{2 * np.abs(x).max() + longest:.1f} mm, the front has {self.room:.1f}")
        free = max(0.0, self.band.width / 2 - max(g.width for g in singles) / 2 - STONE_EDGE)
        return [(g, float(xi), free * SCATTER[k % 4] if g.arrangement == "scatter" else 0.0)
                for k, (g, xi) in enumerate(zip(singles, x))]


def _interleaved(gems: list) -> list:
    """One entry per stone, the groups mixed evenly along the row."""
    order = [((i + 0.5) / g.count, k, g) for k, g in enumerate(gems) for i in range(g.count)]
    return [g for _, _, g in sorted(order, key=lambda t: t[:2])]


__all__ = ["Layout", "Setting", "check_supported", "needs"]
