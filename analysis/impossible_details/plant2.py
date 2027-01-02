"""Round 2: for each of the twelve parts of agent/skills/impossible_details.md, two subtle planted faults and two unusual
but real pieces, all our own plain shapes and our own renderer.

    .venv/bin/python analysis/impossible_details/plant2.py [name ...]      # writes pictures2/s01.png .. s48.png

The names say nothing; which is which is in key2.md, which a reader is never given.
"""
from __future__ import annotations

import random
import sys
import tempfile
from functools import partial
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from shapely.geometry import Polygon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from plant import bangle as two_halves, brilliant, camera, ellipse, look, stood, tube   # noqa: E402

FLAT, TILT, STAND = 90, 60, 36          # degrees above level the camera looks from
join = trimesh.util.concatenate


def ball(at, r):
    return trimesh.creation.icosphere(subdivisions=3, radius=r).apply_translation(at)


def box(size, at, turn=0.0):
    m = trimesh.creation.box(size)
    m.apply_transform(trimesh.transformations.rotation_matrix(turn, [0, 0, 1]))
    return m.apply_translation(at)


def rod(a, b, r):
    return tube([a, b], r, closed=False)


def circle(cx, cy, r, wire, z=0.0, n=64):
    return tube(ellipse(cx, cy, r, r, z=z, n=n), wire)


def arc(cx, cy, a, b, t0, t1, wire, z=0.0):
    return tube(ellipse(cx, cy, a, b, z=z, span=(t0, t1), n=64), wire, closed=False)


def chain(a0, a1, R=28.0, n=30, sizes=((3.7, 2.4),), wire=0.75, skip=(), shift=()):
    """Links along a circle from angle a0 to a1 (degrees), flat and on edge by turns."""
    out, step = [], 2 * np.pi / n
    for i in range(int(round(np.radians(a1 - a0) / step)) + 1):
        if i in skip:
            continue
        a = np.radians(a0) + i * step + dict(shift).get(i, 0.0) * step
        x, y, turn, (la, lb) = R * np.cos(a), R * np.sin(a), a + np.pi / 2, sizes[(i // 2) % len(sizes)]
        out.append(tube(ellipse(x, y, la, lb, turn), wire) if i % 2 == 0 else tube(stood(x, y, la, lb, turn), wire))
    return out


def bracelet_with(clasp, view=FLAT):
    """A chain open at the bottom, and what closes it: parts round (0, -28)."""
    return join(chain(-70, 250) + clasp), [], view


# ---- 1 clasp ----

def box_clasp(tongue_in: bool):
    y = -28.0
    parts = [box((9, 6, 3), (-3.2, y, 0)), circle(-8.6, y, 1.5, 0.55), circle(9.2, y, 1.5, 0.55)]
    if tongue_in:
        parts += [box((3.4, 3.6, 1.6), (3.0, y, 0)), box((3, 4.6, 2.2), (6.2, y, 0)), box((1.6, 1.8, 1.2), (0, y, 1.9))]
    else:                                                   # the tongue lies on the box's blank end, off its middle
        parts += [box((4.6, 1.2, 1.6), (3.6, y + 3.6, 0)), box((3, 4.6, 2.2), (6.4, y + 1.6, 0))]
    return bracelet_with(parts, TILT)


def carabiner(gate_joined: bool):
    y = -28.0
    a, b = np.radians(20), np.radians(340)
    body = ellipse(0, y, 6.6, 4.2, span=(np.radians(115), np.radians(415)), n=64)
    ends = body[-1], body[0]
    gate = [ends[0], ends[1]] if gate_joined else [ends[0] + [-1.0, -1.1, 0], ends[1] + [1.0, -1.1, 0]]
    parts = [tube(body, 1.0, closed=False), rod(gate[0], gate[1], 0.55)]
    if gate_joined:
        parts += [ball(ends[0], 1.25), box((1.0, 2.0, 2.0), ends[1])]
    return bracelet_with(parts)


def toggle():
    y = -28.0
    return bracelet_with([circle(-6.5, y, 4.2, 0.9), rod((3.5, y - 6.0, 1.4), (3.5, y + 6.0, 1.4), 0.9),
                          ball((3.5, y - 6, 1.4), 1.2), ball((3.5, y + 6, 1.4), 1.2), circle(6.0, y, 2.2, 0.6)])


def s_hook():
    y = -28.0
    return bracelet_with([arc(-3.4, y, 3.8, 3.0, np.radians(-10), np.radians(280), 0.85),
                          arc(3.4, y, 3.8, 3.0, np.radians(170), np.radians(460), 0.85),
                          circle(-8.6, y, 1.7, 0.6), circle(8.6, y, 1.7, 0.6)])


# ---- 2 hinge ----

def shells(gap_deg=4.2, seams=('left', 'right')):
    """A flat oval band 9 mm high, cut at the places named."""
    g = np.radians(gap_deg)
    cuts = sorted({'right': 0.0, 'left': np.pi}[s] for s in seams)
    spans = [(cuts[i] + g / 2, (cuts + [cuts[0] + 2 * np.pi])[i + 1] - g / 2) for i in range(len(cuts))]
    out = []
    for a0, a1 in spans:
        t = np.linspace(a0, a1, 110)
        outer = np.stack([32 * np.cos(t), 27 * np.sin(t)], 1)
        inner = np.stack([29 * np.cos(t), 24 * np.sin(t)], 1)[::-1]
        out.append(trimesh.creation.extrude_polygon(Polygon(np.vstack([outer, inner])), 9.0))
    return out


def knuckles(x, ways, pin=True, head=True):
    """One knuckle a letter of `ways`: 'a' belongs to the upper half, 'b' to the lower."""
    out, h = [], 9.0 / len(ways)
    for k, way in enumerate(ways):
        m = trimesh.creation.annulus(r_min=1.15, r_max=2.3, height=h - 0.15, sections=40)
        out.append(m.apply_translation([x, 0, (k + 0.5) * h]))
        out.append(box((1.5, 2.4, h - 0.15), (x, 2.6 if way == 'a' else -2.6, (k + 0.5) * h)))
    if pin:
        out.append(trimesh.creation.cylinder(radius=1.2, segment=[[x, 0, -0.1], [x, 0, 9.2]], sections=40))
    if pin and head:
        out.append(ball((0, 0, 0), 1.45).apply_scale([1, 1, 0.45]).apply_translation([x, 0, 9.3]))
    return out


CATCH = [box((3.4, 6.0, 9.0), (30.5, 0, 4.5)), box((1.6, 1.8, 1.2), (30.5, 0, 9.4))]


def bridged():
    """A hinge with its pin, and a strap of metal soldered across the same seam: it cannot turn."""
    return join(shells() + knuckles(-30.5, 'aba') + [m.copy() for m in CATCH]
                + [box((1.6, 9.0, 1.4), (-32.0, 0, 9.3))]), [], TILT


def one_sided():
    """All three knuckles belong to the upper half and the lower half stops short of them: nothing joins it there."""
    upper, _ = shells()
    _, lower = shells(gap_deg=17)
    return join([upper, lower] + knuckles(-30.5, 'aaa') + [m.copy() for m in CATCH]), [], TILT


def five_knuckles():
    return join(shells() + knuckles(-30.5, 'ababa') + [m.copy() for m in CATCH] + [ball((-30.5, 0, -0.6), 1.3)]), [], TILT


def screw_hinge():
    slot = box((2.4, 0.35, 0.3), (-30.5, 0, 9.85), 0.6)
    slot.visual.face_colors = [60, 40, 10, 255]
    return join(shells() + knuckles(-30.5, 'aba') + [m.copy() for m in CATCH] + [slot]), [], TILT


# ---- 3 bangle ----

def no_second_break():
    """A hinge on the left and nowhere else does the band part."""
    return join(shells(seams=('left',)) + knuckles(-30.5, 'aba')), [], TILT


def two_hinges():
    mirrored = knuckles(30.5, 'aba')
    return join(shells() + knuckles(-30.5, 'aba') + mirrored), [], TILT


def cuff():
    t = (np.radians(125), np.radians(415))
    body = ellipse(0, 0, 30, 25, span=t, n=90)
    return join([tube(body, 2.4, closed=False), ball(body[0], 4.0), ball(body[-1], 4.0)]), [], TILT


def bypass_bangle():
    pts = [[(30 - 3 * i / 119) * np.cos(a), (25 - 3 * i / 119) * np.sin(a), 6 * i / 119]
           for i, a in enumerate(np.linspace(np.radians(40), np.radians(450), 120))]
    return join([tube(pts, 2.0, closed=False), ball(pts[0], 3.0), ball(pts[-1], 3.0)]), [], TILT


# ---- 4 link ----

def parted():
    """Two neighbouring links lie end to end without passing through each other: the chain is open there."""
    return join(chain(-90, 258, skip=(8,), shift={7: 0.3, 9: -0.3}.items())), [], FLAT


def welded():
    """One link's end is sunk half into the metal of the next but one."""
    parts = chain(-90, 258, skip=(19,), shift={18: 0.42, 20: -0.42}.items())
    return join(parts), [], FLAT


def mixed_links():
    return join(chain(-90, 258, sizes=((4.4, 3.1), (3.0, 1.9)))), [], FLAT


def one_round_link():
    parts = chain(-90, 258, sizes=((4.6, 1.9),), wire=0.65)
    a = np.radians(-90 + 6 * 12)
    parts[6] = tube(ellipse(28 * np.cos(a), 28 * np.sin(a), 4.2, 4.2), 1.3)
    return join(parts), [], FLAT


# ---- 5 claw ----   the stone's girdle is at z = TOP, radius R

TOP, R = 13.2, 3.2


def ring_base(band=1.0):
    loop = [[9.5 * np.cos(t), 0, 9.5 * np.sin(t)] for t in np.linspace(0, 2 * np.pi, 120, endpoint=False)]
    seat = [tube(ellipse(0, 0, 2.4, 2.4, z=TOP - 2.0), 0.55), tube(ellipse(0, 0, 1.7, 1.7, z=10.6), 0.6)]
    seat += [rod([1.6 * np.cos(a), 1.6 * np.sin(a), 10.4], [2.4 * np.cos(a), 2.4 * np.sin(a), TOP - 2.0], 0.55)
             for a in np.radians([45, 135, 225, 315])]
    return ([tube(loop, band)] if band else []) + seat


def claw(deg, reach=1.0, high=1.05, wire=0.55):
    """reach: the girdle point's distance over the stone's radius, 1.08 touches."""
    a = np.radians(deg)
    at = lambda r, z: [r * np.cos(a), r * np.sin(a), z]
    return tube([at(2.4, TOP - 2.0), at(3.45 * reach, TOP + 0.1 if high > 0 else TOP + high), at(2.75 * reach, TOP + high)],
                wire, closed=False)


def ringed(claws, stone=True):
    return join(ring_base() + claws), [brilliant([0, 0, TOP], R)] if stone else [], STAND


def claw_beside():
    a = np.radians(315)
    bent = tube([[2.4 * np.cos(a), 2.4 * np.sin(a), TOP - 2.0], [4.6 * np.cos(a), 4.6 * np.sin(a), TOP],
                 [5.0 * np.cos(a), 5.0 * np.sin(a), TOP + 1.6]], 0.55, closed=False)
    return ringed([claw(45), claw(135), claw(225), bent])


def claws_short():
    return ringed([claw(45), claw(135), claw(225, high=-0.9), claw(315, high=-0.9)])


def three_claws():
    return ringed([claw(90, wire=0.7), claw(210, wire=0.7), claw(330, wire=0.7)])


def tension():
    """An open band whose two thick ends pinch the stone at its girdle."""
    t = np.linspace(np.radians(111), np.radians(429), 100)
    loop = [[9.5 * np.cos(a), 0, 9.5 * np.sin(a)] for a in t]
    ends = [box((1.9, 3.4, 2.6), (s * 3.95, 0, 9.0)) for s in (-1, 1)]
    return join([tube(loop, 1.4, closed=False), *ends]), [brilliant([0, 0, 9.4], 3.2)], STAND


# ---- 6 stone ----

def row_ring(stones):
    """A wide flat band seen from above with stones in bezels along it: (x, radius)."""
    body = [box((34, 9, 2), (0, 0, -1.6))]
    body += [circle(x, 0, r + 0.25, 0.4, z=-0.1) for x, r in stones]
    return join(body), [brilliant([x, 0, 0], r) for x, r in stones], TILT


def overlapped():
    return row_ring([(-9, 2.6), (-3.4, 2.6), (0.2, 2.6), (6, 2.6), (11.6, 2.6)])


def loose_stone():
    metal, gems, view = ringed([claw(d) for d in (45, 135, 225, 315)])
    return metal, gems + [brilliant([7.4, 0, 12.0], 1.5)], view


def mixed_cuts():
    metal, gems, view = row_ring([(-10, 2.0), (2, 3.6), (11, 1.4)])
    square = trimesh.convex.convex_hull([[x * s, y * s, z] for s, z in ((1.5, 0.9), (2.3, 0)) for x in (-1, 1)
                                         for y in (-1, 1)] + [[0, 0, -1.6]]).apply_translation([-3.8, 0, 0])
    square.metadata['material'] = 'diamond'
    return join([metal, box((5.0, 5.0, 0.6), (-3.8, 0, -0.6))]), gems + [square], view


def scattered():
    spots = [(-12, 1.8, 1.3), (-8, -2.2, 0.8), (-3, 0.6, 1.8), (1.5, -2.4, 0.9), (5, 2.0, 1.1), (11, -0.8, 1.5)]
    body = [box((34, 9, 2), (0, 0, -1.2))] + [circle(x, y, r + 0.05, 0.3, z=-0.2) for x, y, r in spots]
    return join(body), [brilliant([x, y, -0.15], r) for x, y, r in spots], TILT


# ---- 7 pave ----

def pave(place):
    """A domed plate of small stones in rows with beads between; place(i, j, x, y) moves one."""
    body, gems = [box((30, 14, 2), (0, 0, -1.4))], []
    for j, y in enumerate((-4.2, -1.4, 1.4, 4.2)):
        for i, x in enumerate(np.arange(-12, 12.1, 2.9)):
            px, py, r = place(i, j, x + (1.45 if j % 2 else 0), y)
            gems.append(brilliant([px, py, -0.1], r))
            body += [ball((px + 1.4, py + 1.35, -0.25), 0.42), ball((px - 1.4, py + 1.35, -0.25), 0.42)]
    return join(body), gems, FLAT


def rows_run_together():
    def place(i, j, x, y):
        near = j == 2 and 2 <= i <= 6
        return x, y - (1.7 if near else 0), 1.3
    return pave(place)


def stones_melted():
    def place(i, j, x, y):
        return (x - 1.2, y, 1.75) if j == 1 and i in (4, 5) else (x, y, 1.3)
    return pave(place)


def graduated():
    return pave(lambda i, j, x, y: (x, y, 1.4 - 0.1 * abs(i - 4)))


def open_pave():
    body, gems = [box((30, 14, 2), (0, 0, -1.4))], []
    for j, y in enumerate((-3.6, 0, 3.6)):
        for x in np.arange(-11, 11.1, 4.4):
            gems.append(brilliant([x, y, -0.1], 1.2))
            body += [ball((x + dx, y + dy, -0.2), 0.45) for dx in (-1.15, 1.15) for dy in (-1.15, 1.15)]
    return join(body), gems, FLAT


# ---- 8 band ----

def head_only(gap=False, neck=False):
    t = np.linspace(0, 2 * np.pi, 160, endpoint=False)
    loop = np.array([[9.5 * np.cos(a), 0, 9.5 * np.sin(a)] for a in t])
    parts = ring_base(band=0) + [claw(d) for d in (45, 135, 225, 315)]
    if gap:                                             # the band ends short of the head on one side
        keep = (t > np.radians(114)) | (t < np.radians(90))
        order = np.r_[np.where(t > np.radians(114))[0], np.where(t < np.radians(90))[0]]
        assert keep.sum() == len(order)
        parts.append(tube(loop[order], 1.0, closed=False))
    if neck:                                            # a hair's width for a short way, low on one side
        thin = (t > np.radians(195)) & (t < np.radians(212))
        order = np.r_[np.where(t >= np.radians(212))[0], np.where(t <= np.radians(195))[0]]
        parts += [tube(loop[order], 1.1, closed=False), tube(loop[thin | (np.abs(t - np.radians(195)) < .02)
                                                            | (np.abs(t - np.radians(212)) < .02)], 0.14, closed=False)]
    return join(parts), [brilliant([0, 0, TOP], R)], STAND


def wrap_ring():
    pts = [[9.5 * np.cos(a), 3.6 * (i / 199 - .5), 9.5 * np.sin(a)]
           for i, a in enumerate(np.linspace(np.radians(55), np.radians(485), 200))]
    return join([tube(pts, 0.9, closed=False), ball(pts[0], 1.6), ball(pts[-1], 1.6)]), [], STAND


def split_shank():
    t = np.linspace(0, 2 * np.pi, 160, endpoint=False)
    parts = ring_base(band=0) + [claw(d) for d in (45, 135, 225, 315)]
    for side in (-1, 1):
        parts.append(tube([[9.5 * np.cos(a), side * 2.2 * max(np.sin(a), 0) ** 2, 9.5 * np.sin(a)] for a in t], 0.6))
    return join(parts), [brilliant([0, 0, TOP], R)], STAND


# ---- 9 pair ----

def drop(x, rays=5, r=4.6, mirror=1, lean=0.0, turned=0.0):
    out = [circle(x, 9, r, 0.9), tube(ellipse(x, 9 - r - 1.1, 1.0, 1.4), 0.4)]
    top = 9 - r - 2.6
    for i, a in enumerate(np.linspace(-0.66, 0.66, rays)):
        long = 14 - lean * (i if mirror > 0 else rays - 1 - i)
        end = [x + long * np.sin(a + turned), top - long * np.cos(a + turned), 0]
        out += [rod([x, top, 0], end, 0.5), ball(end, 1.2)]
    return out


def pair(left, right):
    return join(left + right), [], FLAT


# ---- 10 post, bail, ear wire ----

def loose_bail():
    moon = ellipse(0, 0, 9, 9, span=(np.radians(40), np.radians(320)), n=60)
    return join([tube(moon, 1.6, closed=False), circle(3.0, 13.4, 2.2, 0.7), circle(3.0, 19, 3.4, 0.9)]), [], FLAT


def loose_drop():
    """The drop hangs below its hoop with nothing between them."""
    return join([circle(0, 9, 4.6, 0.9), tube(ellipse(0, 0.9, 1.0, 1.4), 0.4), ball((0, -5.5, 0), 4.0),
                 rod((0, -0.5, 0), (0, -1.9, 0), 0.6)]), [], FLAT


def stud_and_back():
    """A stud from the side with its post and a friction back beside it: sold apart, and right."""
    post = rod((0, 0, 0), (13, 0, 0), 0.55)
    back = [circle(20, 0, 2.6, 0.8), circle(20, 0, 0.75, 0.5)]
    head = [trimesh.creation.cylinder(radius=4.4, segment=[[-2.4, 0, 0], [0, 0, 0]], sections=64), ball((-2.2, 0, 1.0), 2.4)]
    notch = circle(0, 0, 0.6, 0.25)
    notch.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0])).apply_translation([11.2, 0, 0])
    return join([post, notch, *head, *back]), [], TILT


def threader():
    links = [tube(ellipse(0, y, 1.3, 0.8, np.pi / 2), 0.3) if i % 2 == 0 else tube(stood(0, y, 1.3, 0.8, np.pi / 2), 0.3)
             for i, y in enumerate(np.arange(12, -10, -2.1))]
    return join(links + [rod((0, 13, 0), (0, 22, 0), 0.45), rod((0, -10.5, 0), (0, -17, 0), 1.3), ball((0, -18, 0), 2.2)]), \
        [], FLAT


# ---- 11 lettering ----   strokes on a plate, in units of a 6 x 9 letter

DARK = [110, 80, 30, 255]


def written(strokes_by_letter):
    body = [box((8.4 * len(strokes_by_letter) + 6, 16, 2), (0, 0, -1.0)), circle(-4.2 * len(strokes_by_letter) - 4.6, 0, 2.0, 0.7)]
    x0 = -4.2 * len(strokes_by_letter) + 1.2
    for n, letter in enumerate(strokes_by_letter):
        for stroke in letter:
            pts = [[x0 + 8.4 * n + x, y - 4.5, 0.05] for x, y in stroke]
            m = tube(pts, 0.55, closed=False)
            m.visual.face_colors = DARK
            body.append(m)
    return join(body), [], FLAT


A = [[(0, 0), (3, 9), (6, 0)], [(1.2, 3.4), (4.8, 3.4)]]
M = [[(0, 0), (0, 9), (3, 4), (6, 9), (6, 0)]]
L = [[(0, 9), (0, 0), (5, 0)]]
N = [[(0, 0), (0, 9), (6, 0), (6, 9)]]
O = [[(3 + 3 * np.sin(t), 4.5 + 4.5 * np.cos(t)) for t in np.linspace(0, 2 * np.pi, 24)]]
V = [[(0, 9), (3, 0), (6, 9)]]
E = [[(5, 9), (0, 9), (0, 0), (5, 0)], [(0, 4.5), (4, 4.5)]]

GIBBERISH = [[[(0, 2), (2, 9), (3, 1), (6, 6)], [(1, 4), (6, 9)]], [[(0, 9), (6, 7), (1, 5), (5, 0)], [(3, 9), (3, 6)]],
             [[(0, 0), (1, 8), (6, 8), (4, 3), (6, 0)], [(0, 3), (3, 3)]], [[(1, 9), (0, 4), (5, 4), (2, 0)], [(4, 8), (6, 2)]]]
HALF = [A, [[(0, 0), (0, 9), (3, 4)], [(4.6, 7), (6, 9), (6, 5.5)], [(6, 2), (6, 0)]], [[(0, 0), (1.4, 4.2)], [(2.1, 6.3), (3, 9), (4, 6)],
        [(1.2, 3.4), (3, 3.4)]], [[(0, 9), (0, 4), (1.5, 3)], [(2.5, 1), (5, 0), (6, 2.5)]]]


# ---- 12 other ----

def loose_charm():
    """A charm beside the chain with no ring to it."""
    heart = ellipse(0, -18, 4, 4)
    return join(chain(-90, 258) + [tube(heart, 0.8), ball((0, -18, 0), 2.6)]), [], FLAT


def through_itself():
    """A second wire runs through the band's metal and ends in the air."""
    loop = [[9.5 * np.cos(t), 0, 9.5 * np.sin(t)] for t in np.linspace(0, 2 * np.pi, 120, endpoint=False)]
    stray = [(-14, 0, 2), (-4, 0, 4), (5, 0, 8.3), (13, 0, 13)]
    return join([tube(loop, 1.0), tube(stray, 0.55, closed=False)]), [], STAND


def interlocked():
    """Two rings, each passing through the other's opening, touching nowhere."""
    t = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    first = tube(np.stack([9 * np.cos(t), np.zeros_like(t), 9 * np.sin(t)], 1), 1.1)
    second = tube(np.stack([9 + 9 * np.cos(t), 9 * np.sin(t), np.zeros_like(t)], 1), 1.1)
    return join([first, second]), [], 30


def spinner():
    """A band with raised edges and a free beaded ring riding between them."""
    t = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    hoop = lambda y, r, w: tube(np.stack([r * np.cos(t), np.full(len(t), y), r * np.sin(t)], 1), w)
    beads = [ball((10.6 * np.cos(a), 0, 10.6 * np.sin(a)), 0.95) for a in np.linspace(0, 2 * np.pi, 40, endpoint=False)]
    return join([hoop(-2.2, 9.9, 0.9), hoop(2.2, 9.9, 0.9), hoop(0, 9.5, 0.8), *beads]), [], STAND


# (part, planted?, what is in it, how to build it)
PIECES = [
    ('clasp', True, 'box clasp: the tongue lies against a blank end, the box has no slot for it', partial(box_clasp, False)),
    ('clasp', True, 'spring-hook clasp: the gate is joined to the body at neither end', partial(carabiner, False)),
    ('clasp', False, 'toggle clasp: bar and ring, open', toggle),
    ('clasp', False, 'S-hook clasp', s_hook),
    ('hinge', True, 'hinged bangle with a strap of metal across the hinge seam', bridged),
    ('hinge', True, 'all the hinge knuckles belong to one half', one_sided),
    ('hinge', False, 'five-knuckle hinge with ball-ended pin', five_knuckles),
    ('hinge', False, 'hinge on a screw with a slotted head', screw_hinge),
    ('bangle', True, 'hinge on one side, no other break anywhere: cannot open', no_second_break),
    ('bangle', True, 'a hinge on both sides of the two halves: cannot open', two_hinges),
    ('bangle', False, 'open cuff with ball ends', cuff),
    ('bangle', False, 'bypass bangle, ends passing each other', bypass_bangle),
    ('link', True, 'two neighbouring links do not pass through each other', parted),
    ('link', True, 'two links sunk into each other where one is missing', welded),
    ('link', False, 'large and small links by turns', mixed_links),
    ('link', False, 'one heavy round link among long ones', one_round_link),
    ('claw', True, 'one claw stands clear beside the stone', claw_beside),
    ('claw', True, 'two claws end below the girdle', claws_short),
    ('claw', False, 'three heavy claws at thirds', three_claws),
    ('claw', False, 'tension setting, no claws', tension),
    ('stone', True, 'two stones of a row run through each other', overlapped),
    ('stone', True, 'a second stone hangs in the air beside the head', loose_stone),
    ('stone', False, 'mixed cuts and sizes in a row', mixed_cuts),
    ('stone', False, 'scattered flush-set stones', scattered),
    ('pave', True, 'one row of pave runs into the next', rows_run_together),
    ('pave', True, 'two pave stones melted into one another', stones_melted),
    ('pave', False, 'pave graduated in size', graduated),
    ('pave', False, 'widely spaced four-bead setting', open_pave),
    ('band', True, 'the band ends short of the head on one side', partial(head_only, gap=True)),
    ('band', True, 'the band thins to a hair for a short way', partial(head_only, neck=True)),
    ('band', False, 'open wrap ring', wrap_ring),
    ('band', False, 'split shank', split_shank),
    ('pair', True, 'one earring has four rays, the other five (to ask)', partial(pair, drop(-11), drop(11, rays=4))),
    ('pair', True, 'one hoop is smaller than the other (to ask)', partial(pair, drop(-11), drop(11, r=3.3))),
    ('pair', False, 'a mirrored asymmetric pair', partial(pair, drop(-11, lean=1.4), drop(11, lean=1.4, mirror=-1))),
    ('pair', False, 'a plain matching pair', partial(pair, drop(-11, rays=3), drop(11, rays=3))),
    ('bail', True, 'the bail stands off the pendant, joined to nothing', loose_bail),
    ('ear_wire', True, 'the drop hangs under its hoop with no ring between', loose_drop),
    ('post', False, 'stud with notched post and its back beside it', stud_and_back),
    ('ear_wire', False, 'threader earring', threader),
    ('lettering', True, 'strokes that are letters of no script (to ask)', partial(written, GIBBERISH)),
    ('lettering', True, 'letters broken and half formed (to ask)', partial(written, HALF)),
    ('lettering', False, 'readable word NOVA', partial(written, [N, O, V, A])),
    ('lettering', False, 'readable word ELMA', partial(written, [E, L, M, A])),
    ('other', True, 'a charm lies inside the chain, joined to nothing', loose_charm),
    ('other', True, 'a stray wire runs through the band and ends in the air', through_itself),
    ('other', False, 'two interlocked rings', interlocked),
    ('other', False, 'spinner ring with a free beaded band', spinner),
]


def names() -> dict:
    """s01.. in an order that says nothing."""
    order = list(range(len(PIECES)))
    random.Random(2).shuffle(order)
    return {f's{n:02d}': PIECES[i] for n, i in enumerate(order, 1)}


def key() -> str:
    lines = ['# Answer key, round 2 (never given to a reader; written by `plant2.py --key` before any reading)', '',
             '| picture | part | kind | what is in it |', '|---|---|---|---|']
    lines += [f"| {name} | {part} | {'planted' if planted else 'unusual but real'} | {said} |"
              for name, (part, planted, said, _) in names().items()]
    return '\n'.join(lines) + '\n'


def main(only=()):
    out = HERE / 'pictures2'
    out.mkdir(exist_ok=True)
    for name, (_, _, _, make) in names().items():
        if only and name not in only:
            continue
        metal, stones, el = make()
        mid, cam = camera(metal, stones, el)
        for m in (metal, *stones):
            m.apply_translation(-mid)
        with tempfile.TemporaryDirectory() as tmp:
            made = look.render(metal, stones, cam, tmp, views=('photo',), size=1024, room='tent')
            look.on_white(Image.open(made['photo'])).convert('RGB').save(out / f'{name}.png', optimize=True)
        print(name, flush=True)


if __name__ == '__main__':
    if sys.argv[1:] == ['--key']:
        (HERE / 'key2.md').write_text(key(), encoding='utf-8')
    else:
        main(sys.argv[1:])
