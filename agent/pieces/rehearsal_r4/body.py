"""The hollow ring: its chased skin (heads' plumage, scrollwork, joint collar), the cavity and the drain windows."""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
from scipy.ndimage import gaussian_filter

import layout as L
import relief as R
from mesh import torus, capped

LOBE_MM = .8
STEP_PHI, STEP_PSI = .122, .55          # deg: under 0.1 mm on the outer face, the sign-off's facet bar
SMOOTH_MM = .84                         # the relief is evened by this much: tighter turns fail the surface check
RELIEF = .97                            # of the drawn heights
BULKHEAD_DEG, PIN_BOSS_R = 2.2, 2.9     # solid metal at the splits (deg of phi) and round the pins (mm): closure.py
CAVITIES = ((20.0, 176.0), (184.0, 346.0))      # where drain windows may stand
HOLE_EVERY_DEG, HOLE_R, HOLE_PSI = 11.0, 1.5, 228.0     # low on the inner face, out of sight

_ARC_PHI = np.linspace(0, 180, 3601)
_ARC = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(L.centre(_ARC_PHI), axis=0), axis=1))])


def along(phi_abs):
    """mm along the middle line from the front, for phi in 0..180."""
    return np.interp(phi_abs, _ARC_PHI, _ARC)


def round_mm_per_deg(phi_abs):
    """Section arc per degree of psi (mean over the section)."""
    a, b = L.radii(phi_abs)
    return np.pi * (3 * (a + b) - np.sqrt((3 * a + b) * (a + 3 * b))) / 360


def at(phi, psi):
    """A place of the ornament, (phi, psi) in degrees -> sheet (x, y) mm."""
    return np.array([float(along(phi)), float(psi * round_mm_per_deg(phi))])


def _path(places):
    return [at(p, q) for p, q in places]


def _boss(phi, psi, r, h) -> list:
    c = at(phi, psi)
    ring = R.spiral(c, r * .62, r * .62, 1.0, 0)
    return [R.dot(c, 2 * r, h), R.line(ring, .35, .3, sink=True), R.dot(c, r * .7, h + .35)]


def _volute(phi, psi, r, h, start, handed) -> list:
    """A rolled acanthus: a swelling spiral band with a groove along it and a knob in its eye."""
    c = at(phi, psi)
    band = R.spiral(c, r * .38, r, 1.35, start, handed, 90)
    groove = R.spiral(c, r * .40, r * .98, 1.35, start, handed, 90)
    return [R.line(band, (1.0, 1.5, 2.1, .9), (h * .8, h, h * .9, .5)),
            R.line(groove[8:80], (.25, .45, .25), (.35, .5, .3), sink=True)] + _boss(phi, psi, r * .42, h * 1.05)


def _leaf(places, width, h) -> list:
    p = _path(places)
    return [R.line(p, (.5, width, width * .8, .3), (h * .6, h, h * .7, .2)),
            R.line(p, (.2, .35, .2), (.25, .45, .15), sink=True)]


def _ring_line(phi, width, h) -> R.Stroke:
    return R.line(_path([(phi, q) for q in np.linspace(-150, 150, 13)]), width, h)


def head_strokes() -> list:
    """What lies flat on the head (beak, eye domes, curls and collets are solids of heads.py)."""
    s = []
    for psi_to in (-24, 4, 28):                                            # three layered leaves between the eyes
        s += _leaf([(25, psi_to * .3), (31, psi_to * .8), (39, psi_to)], 3.0, 1.7)
    for k, psi in enumerate((34, 43, 52)):                                        # brow bands over the beak
        s.append(R.line(_path([(14.5, psi - 6), (19, psi + 5), (24, psi + 2), (28, psi - 9)]), (.5, 1.2, 1.3, .5),
                        (.8, 1.4 - .15 * k, 1.2, .5)))
    for psi in (-42, -54, -66):                                                   # jaw feathers under it
        s += _leaf([(15, psi + 8), (21, psi - 3), (28, psi), (35, psi + 10)], 1.5, 1.0)
    s += _volute(38, 46, 3.6, 1.6, 200, -1) + _volute(38, -52, 3.2, 1.4, 150, 1)
    s += _volute(27, -98, 2.8, 1.2, 0, 1) + _volute(30, 100, 2.8, 1.1, 0, -1)
    for psi in np.arange(-126, 127, 9):                                           # the head's ruffled edge
        s.append(R.dot(at(43.5, psi), 1.5, 1.0))
    s.append(_ring_line(45.3, .7, .7))
    return s


def scroll_strokes() -> list:
    """The repeat from the head's collar to the joint collar: big rolled leaves that lap over each other, turned alternately."""
    s = []
    for k, phi in enumerate(np.arange(53.0, 160.0, 18.0)):
        hand = 1 if k % 2 == 0 else -1
        s += _volute(phi, 14 * hand, 5.4, 2.3, 90 + 180 * (k % 2), hand)
        s += _volute(phi + 9, 82, 3.9, 1.9, 270 * (k % 2), -hand)
        s += _volute(phi + 9, -76, 3.9, 1.9, 90, hand)
        s += _leaf([(phi + 2, -24 * hand), (phi + 9, -46 * hand), (phi + 14, -10 * hand), (phi + 11, 24 * hand)], 3.4, 2.0)
        s += _leaf([(phi - 6, 40), (phi + 1, 54), (phi + 7, 38)], 2.6, 1.5)
        s += _leaf([(phi - 6, -36), (phi + 1, -50), (phi + 7, -34)], 2.6, 1.5)
        s += _leaf([(phi - 6, 106), (phi + 1, 128), (phi + 8, 112)], 2.4, 1.2)
        s += [R.dot(at(phi + 9, q), 2.2, 1.6) for q in (40 * hand,)]
        s += [R.line(R.spiral(at(phi, 140), .5, 2.3, 1.2, 180 * (k % 2), hand), (.9, 1.4, .8), (.7, .9, .4))]
    return s


def collar_strokes() -> list:
    """The narrow banded collar of the back joint."""
    return [_ring_line(172.0, 1.3, 1.1), _ring_line(175.2, 1.0, .8), _ring_line(178.8, 1.1, 1.1)]


def heights(phi: np.ndarray, psi: np.ndarray) -> np.ndarray:
    """Relief in mm on the grid phi x psi (deg); both sides of the ring are the same, mirrored."""
    p, q = np.meshgrid(np.abs(L.wrap(phi)), L.wrap(psi), indexing='ij')
    x, y = along(p), q * round_mm_per_deg(p)
    h = R.apply(x, y, head_strokes() + scroll_strokes() + collar_strokes())
    swell = LOBE_MM * np.cos(2 * np.pi * (p - 53.0) / 18.0) * np.clip((p - 40) / 10, 0, 1) * np.clip((165 - p) / 8, 0, 1)
    outer_side = np.clip(np.cos(np.radians(q)) + .75, 0, 1)                  # the inner face stays even, for the wrist
    return RELIEF * gaussian_filter(h, SMOOTH_MM / .09, mode='wrap') + swell * outer_side


def outer(phi, psi, h) -> m3d.Manifold:
    p, q = np.meshgrid(phi, psi, indexing='ij')
    return torus(L.surface(p, q, h)[0], 'ring skin')


def sleeve(span, lift: float) -> m3d.Manifold:
    """The plain tube over a span of phi (deg), `lift` mm fatter: space to keep clear of."""
    p, q = np.meshgrid(np.linspace(*span, 40), np.linspace(0, 360, 180, endpoint=False), indexing='ij')
    return capped(L.surface(p, q, lift)[0], 'sleeve')


def windows() -> list:
    """Round openings through the inner face into each hollow: the investment gets in and the piece is lighter."""
    holes = []
    for first, last in CAVITIES:
        for phi in np.arange(first + 5, last - 4, HOLE_EVERY_DEG):
            skin, normal = L.surface(phi, HOLE_PSI, 0.0)
            start = skin - normal * 4.0
            turn = np.degrees(np.arctan2(normal[1], normal[0]))
            tilt = np.degrees(np.arccos(normal[2]))
            hole = m3d.Manifold.cylinder(6.0, HOLE_R, HOLE_R, 96).rotate([0, float(tilt), float(turn)])
            holes.append(hole.translate(start.tolist()))
    return holes


def ring() -> m3d.Manifold:
    """The chased ring, still solid: hollow_skin takes the middle out of the finished union."""
    phi = np.arange(0, 360, STEP_PHI)
    psi = np.arange(0, 360, STEP_PSI)
    return outer(phi, psi, heights(phi, psi))


def joint_blocks(stacks) -> list:
    """What stays solid for the joints: a bulkhead at each split and a boss round each pin."""
    blocks = [sleeve((phi - BULKHEAD_DEG, phi + BULKHEAD_DEG), 2.4) for phi in (L.HINGE_PHI, L.CLASP_PHI)]
    for stack in stacks:
        x0, y0, z0, x1, y1, z1 = stack.pin.bounding_box()
        boss = m3d.Manifold.cylinder(z1 - z0, PIN_BOSS_R, PIN_BOSS_R, 48)
        blocks.append(boss.translate([(x0 + x1) / 2, (y0 + y1) / 2, z0]))
    return blocks
