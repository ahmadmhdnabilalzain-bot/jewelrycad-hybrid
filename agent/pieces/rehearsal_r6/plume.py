"""The main casting of rehearsal_r6: feather plates, crest with its curled ribbons, the halo, the bail, the drop eyes."""
from __future__ import annotations

from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
from shapely.geometry import Point, Polygon

import seats

import solids
import stones as setting
import trace as read

EYE_R, EYE_WIRE = 0.85, 0.7
WALL_MM = 1.6                        # every field stands on the same wall: no lump behind a thin part


def under(top: float, back: float, wall: float = WALL_MM) -> float:
    """The underside below a field at `top`; `back` takes gold out of the lightweight version from behind."""
    return max(back, top - wall + back)
LINK_MM = 1.2                        # from a drop's eye up to the eye that carries it
EYE_Z = 1.4
DROP_ROOM = 0.15
SLIVER_MM = 0.3
BAIL_BACK = 0.6                      # the bail plate stands off the back plane
BAIL_Z = -0.55                       # the chain loop lies behind the bail plate
LOOP_R, LOOP_WIRE = 1.65, 1.1


@dataclass
class Work:
    parts: list = field(default_factory=list)
    cuts: list = field(default_factory=list)
    seats: list = field(default_factory=list)          # stones.Seat: one stone, its cutters and bead heads
    after: list = field(default_factory=list)          # metal added once every seat is cut: no seat may open it
    spots: list = field(default_factory=list)          # places for small stones, sized and set at the end


def _row(path: np.ndarray, tops: np.ndarray) -> list:
    """A row of small stones along the top of a rolled ribbon."""
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    out = []
    for at in np.arange(1.0, run[-1] - 0.6, read.RIBBON_STEP_MM):
        i = min(int(np.searchsorted(run, at)) - 1, len(tops) - 1)
        x, y = path[i] + (path[i + 1] - path[i]) * (at - run[i]) / (run[i + 1] - run[i])
        out.append(setting.Spot(float(x), float(y), read.RIBBON_STONE_MM, float(tops[i])))
    return out


def loop_centre() -> tuple[float, float, float]:
    x, y = read.mm(read.BAIL_LOOP[0], [read.BAIL_LOOP[1:]])[0]
    return float(x), float(y), BAIL_Z


def _halo() -> tuple[np.ndarray, Polygon]:
    """The halo plate's outline and the centre pear's, mm."""
    def pear(spec):
        crop, at, width, length = spec
        x, y = read.mm(crop, [at])[0]
        out = seats.stone_outline('pear', read.length(crop, length), read.length(crop, width))
        return np.c_[x - out[:, 1], y + out[:, 0]]
    return pear(read.HALO_PLATE), Polygon(pear(read.HALO_CENTRE))


def _plates(back: float):
    """(outline, field height) of every plate, lowest listed first."""
    return [(solids.smooth_closed(read.mm(crop, points)), top) for _, crop, top, points in read.PLATES]


def _field_at(x: float, y: float, plates) -> float:
    """The height of the field seen at (x, y): the highest plate there, or the nearest one."""
    here = [top for shape, top in plates if Polygon(shape).contains(Point(x, y))]
    if here:
        return max(here)
    return min(plates, key=lambda p: Polygon(p[0]).distance(Point(x, y)))[1]


def _drop_rooms() -> m3d.CrossSection:
    """What the drops' own eyes and stems need: they hang one link under the leaf tips."""
    rooms = m3d.CrossSection()
    for *_, stem_top, _small in read.DROPS:
        x, y = read.mm('drop', [stem_top])[0]
        hole = m3d.CrossSection.circle(EYE_R + EYE_WIRE / 2 + DROP_ROOM, solids.SEG)
        stem = m3d.CrossSection.square([1.6, 6.0], True).translate([0.0, -3.0])
        rooms += (hole + stem).translate([float(x), float(y)])
    return rooms


def _trimmed(outline: m3d.CrossSection, rooms: m3d.CrossSection) -> m3d.CrossSection:
    """A plate with the drops' room taken out, and no sliver left standing beside it."""
    round_ = m3d.JoinType.Round
    return outline if (outline ^ rooms).area() == 0 else \
        (outline - rooms).offset(-SLIVER_MM, round_, 2.0, solids.SEG).offset(SLIVER_MM, round_, 2.0, solids.SEG)


def _leaves(work: Work, plates, halo, back: float) -> None:
    """The plates with their edges. A plate's edge stops where a higher plate lies over it."""
    covered, rooms = solids.section(halo), _drop_rooms()
    for shape, top in sorted(plates, key=lambda p: -p[1]):
        outline = _trimmed(solids.section(shape).offset(read.PLATE_GROW_MM, m3d.JoinType.Miter, 3.0), rooms)
        work.parts.append(solids.slab(outline, under(top, back), top))
        work.parts.append(solids.slab(solids.edge(outline) - covered, top - 0.2, top + solids.EDGE_UP))
        covered = covered + outline
    for crop, line, width, start, end in read.RIBBONS:
        path = solids.smooth(read.mm(crop, line))
        for i, top in enumerate(np.linspace(start, end, len(path) - 1)):
            work.parts += solids.ribbon(path[i:i + 2], width, under(top, back, 3.0) if top > 4.5 else 1.5 + back, top)
        if width > 1.5:
            work.spots += _row(path, np.linspace(start, end, len(path) - 1))
    for crop, x, y, r, top in read.VOLUTE_FLOOR:
        disc = m3d.CrossSection.circle(read.length(crop, r), solids.SEG).translate(read.mm(crop, [(x, y)])[0].tolist())
        work.parts.append(solids.slab(disc, under(top, back), top))


def _boss(x: float, y: float, d: float, top: float, back: float) -> m3d.Manifold:
    r = d / 2 + 0.65
    return solids.slab(m3d.CrossSection.circle(r, solids.SEG).translate([x, y]), back, top)


def _collets(work: Work, items, back: float) -> list:
    spots = []
    for crop, px, py, dpx, top in items:
        x, y = read.mm(crop, [(px, py)])[0]
        d = read.length(crop, dpx)
        work.parts.append(_boss(x, y, d, top, under(top, 0.0, 3.2)))
        spots.append(setting.Spot(x, y, d, top))
    return spots


def _bail(work: Work, back: float) -> list:
    crop, points, top = read.BAIL_PLATE
    outline = solids.section(read.mm(crop, points))
    low = BAIL_BACK + back
    _, body, body_top = read.BAIL_BODY
    body_cs = solids.section(read.mm(crop, body))
    work.parts.append(solids.slab(body_cs, low, body_top))
    for width in (0.5,):
        work.parts.append(solids.slab(solids.edge(body_cs, width), body_top - 0.2, body_top + 0.6))
    work.parts.append(solids.slab(outline, low, top + back * 0.5))
    work.parts.append(solids.slab(solids.edge(outline, 0.4), top - 0.2, top + solids.EDGE_UP + back * 0.5))
    for line in read.BAIL_ARMS:
        path = solids.smooth(read.mm(crop, line))
        work.parts += solids.bar(np.c_[path, np.full(len(path), 1.5)], 0.55)
    work.after += solids.ring(loop_centre(), LOOP_R, LOOP_WIRE, 'X')
    pave = [setting.Spot(*read.mm(c, [(x, y)])[0], read.length(c, d), top + back * 0.5)
            for c, x, y, d in read.BAIL_PAVE]
    collets = [(c, x, y, d, 2.6) for c, x, y, d in read.BAIL_COLLETS]
    return pave + _collets(work, collets, back)


def _drop_eyes(work: Work, plates) -> None:
    """An eye under each leaf tip that carries a drop, on a short neck into the leaf."""
    for name, *_, stem_top, _small in read.DROPS:
        x, y = read.mm('drop', [stem_top])[0]
        centre = np.array([x, y + 2 * LINK_MM, EYE_Z])
        work.parts += solids.ring(centre, EYE_R, EYE_WIRE, 'Z')
        near = min((q for shape, _ in plates for q in shape), key=lambda q: np.hypot(*(q - centre[:2])))
        start = centre + (0, EYE_R, 0)
        inward = np.array([near[0] - start[0], near[1] - start[1], 0.0])
        work.parts += solids.bar([start, start + inward * 1.25], 0.5)


def _clear_drops(work: Work) -> None:
    """Nothing of the plume, ribbon or bead, stands where a drop's eye and stem hang."""
    work.cuts.append(solids.slab(_drop_rooms(), -5.0, 12.0))


def plume(back: float) -> Work:
    work, plates = Work(), _plates(back)
    halo, centre_outline = _halo()
    _leaves(work, plates, halo, back)

    halo_cs = solids.section(halo)
    work.parts.append(solids.slab(halo_cs, under(read.HALO_TOP, back, 2.0), read.HALO_TOP))
    work.parts.append(solids.slab(solids.edge(halo_cs, 0.35), read.HALO_TOP - 0.2, read.HALO_TOP + 0.3))
    crop, at, width, length = read.HALO_CENTRE
    cx, cy = read.mm(crop, [at])[0]
    grips, centre = setting.pear(cx, cy, read.length(crop, length), read.length(crop, width), read.HALO_TOP, back, 8)
    work.parts += grips
    work.seats.append(centre)

    ring = [setting.Spot(*read.mm(c, [(x, y)])[0], read.length(c, d), read.HALO_TOP) for c, x, y, d in read.HALO]
    halo_poly = Polygon(halo)
    pave = []
    for crop, items in read.PAVE.items():
        for x, y, d in items:
            px, py = read.mm(crop, [(x, y)])[0]
            if halo_poly.buffer(0.4).contains(Point(px, py)):
                continue                                  # hidden under the halo plate
            pave.append(setting.Spot(px, py, read.length(crop, d), _field_at(px, py, plates)))
    top_collets = _collets(work, read.COLLETS, back)
    bail = _bail(work, back)
    # a generated spot gives way to a stone read on the photo
    row = [s for s in work.spots
           if all(np.hypot(s.x - o.x, s.y - o.y) > (s.seen + o.seen) / 2 + setting.GAP_MM for o in pave + top_collets)]
    round_ = setting.calibrated(top_collets) + setting.calibrated(ring, keep_out=centre_outline) \
        + setting.grown(setting.calibrated(pave + row), read.PAVE_GROW) + setting.calibrated(bail)
    rooms = _drop_rooms()                     # a stone there would lose its bead stems to the room
    round_ = [(s, d) for s, d in round_
              if (m3d.CrossSection.circle(d / 2 + setting.BED_MM, solids.SEG).translate([s.x, s.y]) ^ rooms).area() == 0]
    beads, fitted = setting.rounds(round_, back)
    work.parts += beads
    work.seats += fitted

    # the bail stem joins the top bezel, and that bezel joins the crest
    tx, ty = read.mm(read.COLLETS[2][0], [read.COLLETS[2][1:3]])[0]
    work.parts += solids.bar([(tx, ty - 1.5, 2.2), (tx, ty - 3.4, 2.2)], 0.8)
    work.parts += solids.bar([(tx, ty + 1.5, 1.6), (tx, ty + 3.2, 1.6)], 0.7)
    _drop_eyes(work, plates)
    _clear_drops(work)
    return work
