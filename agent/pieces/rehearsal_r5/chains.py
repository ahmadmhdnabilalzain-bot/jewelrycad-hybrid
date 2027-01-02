"""The chain clusters of rehearsal_r5: two cast end bars with their bought screws, and four strands of bought rolo chain a side.

An end bar is a pin along Z through the arm's lug (flower head in front, plain head behind) with a stirrup to a
cross rail on which the strands hang. A strand is a run of round links turned 90 degrees to each other, closed at
each end by a wider ring round its rail. Paths are read on the photo (pixels) with a depth (mm) chosen so that the
strands pass each other.
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy.interpolate import CubicSpline

sys.path.insert(0, str(Path(__file__).parent))
import body
import clasp
import lions
from bench.solids import joined as _union

ARM_END = {'left': np.array([-27.6, -1.7, 0.0]), 'right': np.array([26.5, -1.7, 0.0])}
WIRE, LINK_OD, END_OD = 1.0, 3.1, 4.2                  # photo: solid rolo links with a small hole; END_OD clears the rail
PITCH = 1.3                                            # interlocked links overlap by a hair or more from 1.1 mm
END_PITCH = 1.78                                       # a rail ring and its neighbour: clear of the rail
END_REACH = 0.5                                        # mm from a rail to its end ring's middle
CROSS_DROP = 3.8                                       # mm from the pin to the cross rail
CROSS_TURN = np.radians(50)                            # the cross rail turns out of the photo plane by this
CROSS_HALF = 7.6
LEAD = 4.0                                             # mm a strand runs straight before its clasp rail
LINK_SEG, WIRE_SEG = 96, 40
COIL_D, COIL_RIDGE = 4.0, 0.55                         # photo: the chunky coil beside the flower head
COIL_AT = (1.5, 2.45, 3.4, 4.35)                       # mm along X from the pin, inwards
FLOWER_IN = 0.7
BOSS_R, BOSS_Z = 1.3, (3.3, 6.2)                       # the boss that takes the pin's thread, hidden by the coil
TAP_D, TAP_TOP = .95, BOSS_Z[1] - .25                   # M1.2 x 0.25: nominal less the pitch
EYE_FLAT = .7
PIN_BACK, EYE_HOLE = -6.0, 1.5                         # middle of the pin's round head, behind the eye
COIL_Z = 5.2                                           # in front of the lug, which fills z -3..3

# (photo x, photo y, depth mm), from under the cross rail to over the clasp; left strand first
PATHS = {
    'left': (
        ((900, 1440, -3.6), (835, 1560, -3.0), (815, 1700, -3.0), (825, 1850, -2.6), (864, 1985, -0.9)),
        ((948, 1451, -0.9), (900, 1580, -0.3), (890, 1720, 0.0), (905, 1850, 0.3), (947, 1961, -0.9)),
        ((975, 1428, 2.2), (948, 1580, 2.4), (945, 1720, 3.1), (975, 1850, 2.4), (1030, 1948, 1.0)),
        ((1040, 1410, 4.3), (1035, 1550, 3.3), (1028, 1700, -0.3), (1055, 1820, 0.3), (1110, 1920, -0.3)),
    ),
    'right': (
        ((2319, 1420, 2.1), (2215, 1530, -1.7), (2149, 1649, -1.9), (2097, 1752, -6.4)),
        ((2357, 1426, -0.9), (2281, 1569, -4.2), (2241, 1701, -1.3), (2216, 1811, -3.4), (2168, 1889, -0.3)),
        ((2414, 1481, -2.2), (2339, 1591, 0.2), (2344, 1720, 1.6), (2321, 1851, 2.2), (2238, 1941, -0.9)),
        ((2456, 1430, -5.5), (2455, 1601, -2.9), (2445, 1750, 1.2), (2410, 1880, -0.2), (2319, 1994, 1.2)),
    ),
}


def _unit(v) -> np.ndarray:
    return v / np.linalg.norm(v)


def _ball(p, r: float) -> m3d.Manifold:
    return m3d.Manifold.sphere(r, body.segments(2 * r)).translate(tuple(p))


def _bar(a, b, d: float) -> m3d.Manifold:
    return m3d.Manifold.batch_hull([_ball(a, d / 2), _ball(b, d / 2)])


def _ring(centre, t: np.ndarray, a: np.ndarray, od: float) -> m3d.Manifold:
    """A link whose plane holds the chain's direction t and the direction a."""
    ring = m3d.Manifold.revolve(m3d.CrossSection.circle(WIRE / 2, WIRE_SEG).translate(((od - WIRE) / 2, 0)), LINK_SEG)
    frame = np.column_stack([a, t, np.cross(a, t), centre])
    return ring.transform(frame)


def cross_rail(side: str) -> tuple[np.ndarray, np.ndarray]:
    """Middle and direction of the rail under an end bar; its direction goes to the photo's right."""
    turn = CROSS_TURN if side == 'left' else -CROSS_TURN
    return ARM_END[side] - (0, CROSS_DROP, 0), np.array([np.cos(turn), 0.0, np.sin(turn)])


def _flower(centre) -> list[m3d.Manifold]:
    return body.bud(centre, 1.75)


def _rope(a, b, r: float) -> list[m3d.Manifold]:
    """A bar that reads as wound rope: beads run together."""
    steps = int(np.ceil(np.linalg.norm(b - a) / (0.9 * r))) + 1
    return [_bar(a, b, 1.4 * r), *(_ball(a + k * (b - a), r) for k in np.linspace(0, 1, steps))]


def _coil(centre, inward: int) -> list[m3d.Manifold]:
    """The photo's rope coil: ridged rings on a core along X, running from the flower head towards the wrist side
    (inward: +1 on the left arm, -1 on the right); the arm's flaring collar fills the other side."""
    core = _bar(centre, centre + (inward * COIL_AT[-1], 0, 0), 2.5)                 # the rings sunk into it: on 1.8 they only kissed it
    ridge = m3d.Manifold.revolve(m3d.CrossSection.circle(COIL_RIDGE, 96).translate((COIL_D / 2 - COIL_RIDGE, 0)), body.segments(COIL_D))
    along_x = np.array([[0.0, 0, 1], [1, 0, 0], [0, 1, 0]])
    return [core, *(ridge.transform(np.column_stack([along_x, centre + (inward * x, 0, 0)])) for x in COIL_AT)]


@lru_cache
def end_bar(side: str) -> tuple[m3d.Manifold, m3d.Manifold, m3d.Manifold]:
    """(stirrup as finished, its pin, stirrup as cast: a plain hole of tap size where the bench cuts the thread). The stirrup: rope coil and flower head in front, an eye behind, the cross rail between. The
    pin goes in from behind, through the eye and the arm's lug, and is screwed into the boss under the coil."""
    hub = ARM_END[side]
    mid, u = cross_rail(side)
    coil, back = hub + (0, 0, COIL_Z), hub - (0, 0, 4.2)
    inward = 1 if side == 'left' else -1
    head = coil + (inward * FLOWER_IN, 0, COIL_D / 2 - 0.2)                          # its petals sunk into the rings
    boss = body.cylinder_z(*hub[:2], BOSS_R, BOSS_Z[0], BOSS_Z[1])
    eye_ = _ball(back, 1.5).trim_by_plane((0, 0, 1), back[2] - EYE_FLAT).trim_by_plane((0, 0, -1), -back[2] - EYE_FLAT)     # a knife edge round its hole else
    boss = boss + body.cylinder_z(*hub[:2], 1.05, BOSS_Z[1] - .2, BOSS_Z[1] + .75)      # under the flower: in a valley between two rings the gold over the screw hole was .42
    parts = [boss, eye_, *_coil(coil, inward), *_flower(head),
            _bar(coil + (inward * FLOWER_IN, 0, 0), head, 1.4), _bar(mid - CROSS_HALF * u, mid + CROSS_HALF * u, 1.2)]
    ends = (mid + CROSS_HALF * u, mid - CROSS_HALF * u)
    front = hub + (0, .9, 4.2)                            # so high that the rope runs into the coil and does not only brush it
    pins = (front, back) if side == 'left' else (back, front)
    for end, pin in zip(ends, pins):
        parts += [*_rope(pin, end, 0.6), _ball(end, 1.0)]  
    pin, hole = body.screw(*hub[:2], PIN_BACK, BOSS_Z[1] - .45, plain=BOSS_Z[0] + .1 - PIN_BACK, d=body.BAR_PIN_D, pitch=body.BAR_PITCH)
    eye = body.cylinder_z(*hub[:2], EYE_HOLE / 2, -8.0, BOSS_Z[0] + .1)
    # the collars after it: on its grid their thin rims went rough
    bar = _union([lions.rounded(_union(parts), lions.VALLEY + .03), *clasp.collars(mid, u)]) - eye
    bar = body.closed(bar, [])
    return bar - hole, pin + _ball(hub + (0, 0, PIN_BACK), .95), bar - body.cylinder_z(*hub[:2], TAP_D / 2, BOSS_Z[0], TAP_TOP)


def _path(side: str, strand: int) -> CubicSpline:
    mid, u = cross_rail(side)
    seat = clasp.BOX if side == 'left' else clasp.TONGUE
    top = mid + clasp.STRAND_AT[strand] * u
    bottom = seat.rail(strand)
    points = [top, top - (0, 2.6, 0)]
    read = [clasp.px_to_mm(x, y, z) for x, y, z in PATHS[side][strand]]
    points += [p for p in read if np.dot(p - bottom, seat.y) > LEAD]     # the last mm run straight into the rail
    points += [bottom + 3.0 * seat.y, bottom + 1.5 * seat.y, bottom]
    points = np.array(points)
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    return CubicSpline(s, points, bc_type='natural')


def _links_at(side: str, index: int):
    """(point and direction at d mm along a strand, where its links' middles lie)."""
    spline = _path(side, index)
    s = np.linspace(spline.x[0], spline.x[-1], 2000)
    points = spline(s)
    length = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    total = length[-1]

    def at(d: float) -> tuple[np.ndarray, np.ndarray]:
        sd = np.interp(d, length, s)
        return spline(sd), _unit(spline(sd, 1))

    first, last = END_REACH + END_PITCH, total - END_REACH - END_PITCH
    gaps = int((last - first) // PITCH)
    return at, np.r_[END_REACH, np.linspace(first, last, gaps + 1), total - END_REACH]


def strand_size(side: str, index: int) -> tuple[int, float]:
    """(links between the two end rings, mm from rail to rail): what is ordered."""
    _, places = _links_at(side, index)
    return len(places) - 2, float(places[-1] + END_REACH)


def strand(side: str, index: int) -> m3d.Manifold:
    """One strand of chain from its cross rail to its clasp rail, as one body."""
    at, places = _links_at(side, index)

    u_top = cross_rail(side)[1]
    u_bottom = (clasp.BOX if side == 'left' else clasp.TONGUE).x

    def flat(axis, t) -> np.ndarray:
        """The direction across a link that goes round a rail along `axis`."""
        return _unit(np.cross(axis, t))

    # carry a frame along the chain without twisting, then spread the twist the far rail asks for over the links
    base, carried = [], flat(u_top, at(places[0])[1])
    for d in places:
        t = at(d)[1]
        carried = _unit(carried - np.dot(carried, t) * t)
        base.append(carried)
    t_end = at(places[-1])[1]
    want = flat(u_bottom, t_end)
    have = base[-1]
    quarter = (len(places) - 1) * np.pi / 2
    turned = np.cos(quarter) * have + np.sin(quarter) * np.cross(t_end, have)
    twist = np.arctan2(np.dot(np.cross(turned, want), t_end), np.dot(turned, want))
    twist = (twist + np.pi / 2) % np.pi - np.pi / 2                      # a link looks the same half a turn round

    links = []
    for i, (d, a) in enumerate(zip(places, base)):
        centre, t = at(d)
        angle = i * np.pi / 2 + twist * i / (len(places) - 1)
        across = np.cos(angle) * a + np.sin(angle) * np.cross(t, a)
        od = END_OD if i in (0, len(places) - 1) else LINK_OD
        links.append(_ring(centre, t, across, od))
    return _union(links)


def tapped(side: str) -> m3d.Manifold:
    """Where the cast end bar and the finished one differ: the thread."""
    return body.cylinder_z(*ARM_END[side][:2], body.BAR_PIN_D / 2 + .1, BOSS_Z[0] - .1, BOSS_Z[1])


def build_chains() -> tuple[list, list, list[tuple[str, str]]]:
    """(cast end bars, bought bodies, links): each arm holds its end bar, each end bar its four strands."""
    cast, bodies, links = [], [], []
    for side in ('left', 'right'):
        bar, pin, _ = end_bar(side)
        cast.append((f'endbar_{side}', bar))
        bodies.append((f'barpin_{side}', pin))
        links += [(f'endbar_{side}', f'barpin_{side}'), (f'endbar_{side}', f'arm_{side}')]
        for i in range(4):
            name = f'chain_{side}_{i + 1}'
            bodies.append((name, strand(side, i)))
            links.append((f'endbar_{side}', name))
    return cast, bodies, links
