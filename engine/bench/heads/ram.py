"""The ram's head of Greek and later gold bangles: a long arched nose, ridged horns curled round the ears, almond eyes
with lids under a brow, punched wool, a beaded collar. Its tables are millimetres of the Met's 253527 (37.11.11, .12),
whose heads look steeply down while the tube comes from behind and below: `COLLAR` is where the tube starts, and which way."""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from .. import forms
from ..forms import Stroke
from .rig import Rig, Species

LANDMARKS = dict(brow=(0, 0, 0), browL=(-3.3, 3.75, .1), browR=(-3.3, -3.75, .1), eyeL=(-4.0, 3.9, -1.6), eyeR=(-4.0, -3.9, -1.6),
                 nose=(4.0, 0, -8.6), mouthL=(.3, 1.8, -8.4), mouthR=(.3, -1.8, -8.4), jaw=(.7, 0, -11.3),
                 earL=(-10.1, 6.3, -1.5), earR=(-10.1, -6.3, -1.5), hornL=(-3.9, 4.4, -2.9), hornR=(-3.9, -4.4, -2.9),
                 hornbackL=(-13.2, 5.6, -3.2), hornbackR=(-13.2, -5.6, -3.2), hornlowL=(-8.0, 5.8, -8.0),
                 hornlowR=(-8.0, -5.8, -8.0), crown=(-8.2, 0, 3.9), nape=(-16.9, 0, -2.6), throat=(-9.9, 0, -12.0))

# masses in the middle plane: (point, half in the plane, half across), y = 0
COLLAR, TUBE = (np.array([-13.4, 0, -7.3]), np.array([.80, 0, .60])), 5.85       # the tube's end: middle, way into the head; radius
NECK = [((-14.6, 0, -8.2), 5.75, 5.75), ((-12.4, 0, -6.5), 5.9, 5.75), ((-9.2, 0, -4.5), 6.5, 5.3), ((-6.0, 0, -3.8), 6.3, 4.5)]
SKULL = ((-4.6, 0, -2.9), (4.9, 3.75, 5.45))
FACE = [((-3.4, 0, -2.6), 4.1, 3.5), ((-1.1, 0, -3.9), 3.45, 3.1), ((.8, 0, -5.8), 2.65, 2.35), ((2.05, 0, -7.9), 2.0, 1.9),
        ((2.5, 0, -9.15), 1.75, 1.7)]
CHIN = [((-1.6, 0, -7.2), 1.3, 1.8), ((0, 0, -9.0), 1.2, 1.5), ((1.0, 0, -10.05), 1.1, 1.2)]
# the side of the head, y its left
CHEEK = ((-2.0, 1.7, -5.4), (2.0, 1.1, 2.4))
HORN = [(-5.4, 1.3, 1.4), (-7.6, 2.5, 2.5), (-9.9, 3.8, 2.0), (-11.7, 4.7, .2), (-12.3, 5.2, -2.6), (-11.4, 5.4, -5.1),
        (-9.3, 5.4, -6.8), (-6.8, 5.2, -7.0), (-4.7, 4.7, -5.9), (-3.8, 4.1, -4.3), (-3.95, 3.8, -3.1)]
HORN_HALF = [(1.3, 1.3), (1.3, 1.5), (1.2, 1.55), (1.1, 1.5), (1.05, 1.45), (1.05, 1.45), (1.05, 1.4), (1.0, 1.4), (.95, 1.25),
             (.85, 1.05), (.6, .65)]                              # out of the head, across the horn
CURL_MIDDLE, HORN_LEAN = (-7.9, 0, -2.3), .4                      # the horn leans out from there: its inner edge stands highest
HORN_BED = 1.1
RIDGES, RIDGE_DEEP, SMOOTH_FROM = 30, .11, .75                    # notches along the horn, as a share of its half; its tip is plain
EAR = [(-6.9, 4.5, -3.2), (-8.0, 5.1, -3.0), (-9.2, 5.8, -2.3), (-10.4, 6.4, -1.4)]
EAR_HALF = [(.8, 1.2), (.95, 1.65), (.75, 1.3), (.28, .28)]       # out of the head, across the ear
EAR_CUP = [(-7.4, 6.0, -3.2), (-8.3, 6.35, -2.8), (-9.7, 6.95, -1.8)]
EAR_CUP_HALF = [(.4, .7), (.85, 1.1), (.35, .25)]
# lines and small forms laid on the skin: (x, z) of the head's side, the skin gives y
BROW = [(-5.0, -1.0), (-4.2, -.35), (-3.2, -.05), (-2.1, -.25), (-1.2, -1.0), (-.6, -2.1)]
EYE = [(-3.9, -1.6), (-1.25, -1.95)]                              # back corner, front corner
UPPER_LID = [(-4.4, -1.65), (-3.6, -.95), (-2.6, -.7), (-1.7, -1.1), (-1.05, -2.1)]
LOWER_LID = [(-3.9, -1.9), (-3.2, -2.5), (-2.3, -2.6), (-1.25, -2.15)]
EYEBALL, PUPIL = (.5, .85, 1.08), .16                             # half sizes out, up, along; the punched dot in it
TEAR = [(-.75, -2.3), (0, -3.4), (.5, -4.6)]
MOUTH = [(.2, -8.35), (1.1, -9.2), (2.0, -10.0), (2.65, -10.5)]
NOSTRIL = [(3.05, -8.0), (3.25, -8.75), (3.05, -9.4)]
WING = [(2.2, -7.0), (2.35, -8.0), (2.2, -9.0)]                   # the groove behind the nostril
WOOL_PITCH, WOOL_PIT, WOOL_STRAY = .52, (.21, .15), .10                            # mm between punched dots; their radius, how deep; off the row
WOOL_CLEAR = .30                                                  # mm between a dot's middle and a horn, an ear or the face
BEAD, BEADS, WIRE = .32, 58, .26                                  # the collar's grains (radius, count) and the wires beside them


def plane_limb(h: Rig, table, power: float = 2.0) -> forms.Limb:
    """A limb down the middle of the head from (point, half in the plane, half across)."""
    points, up, across = zip(*table)
    return h.limb(points, np.c_[across, up], (0, 1, 0), power)


def dots(centres, radius: float) -> forms.Shape:
    """Many equal balls as one form, piece coordinates; close together they are a wire."""
    tree = cKDTree(centres)
    return forms.Shape(lambda p: tree.query(p)[0] - radius,
                       np.stack([np.min(centres, 0) - radius, np.max(centres, 0) + radius]))


def onto(h: Rig, work, start, way, reach: float) -> np.ndarray:
    """Table points walked along `way` until they meet the metal; those that pass it stay out (nan)."""
    p, way = np.array(start, float), np.broadcast_to(np.asarray(way, float), np.shape(start))
    gone = np.zeros(len(p))
    for _ in range(60):
        d = forms.distance(work, h.at(p)) / h.place.scale
        step = np.clip(.8 * d, -.3, .6)
        p, gone = p + step[:, None] * way, gone + step
    return np.where((np.abs(d) < .03)[:, None] & (gone < reach)[:, None], p, np.nan)


def laid(h: Rig, work, line, lift: float = 0.0) -> np.ndarray:
    """(x, z) points of the head's side, on its skin and `lift` out of it, table coordinates."""
    x, z = np.array(line, float).T
    p = onto(h, work, np.c_[x, np.full(len(x), 7.0), z], (0, -1, 0), 8.0)
    if np.isnan(p).any():
        raise ValueError(f'{h.species.name}: {line[int(np.isnan(p).any(1).argmax())]} lies beside the head, not on its side')
    return p + [0, lift, 0]


def wool(h: Rig, body, bare) -> Stroke:
    """Punched dots all over the skull and neck, none under or against what is added later (`bare`): they would be shut in."""
    axis = np.array([p for p, *_ in NECK] + [(-3.2, 0, -1.6)])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(axis, axis=0), axis=1))]
    starts, ways, stray = [], [], np.random.default_rng(1)
    for i, at in enumerate(np.arange(1.9, s[-1] + 5, WOOL_PITCH * .87)):
        mid = np.array([np.interp(min(at, s[-1]), s, axis[:, k]) for k in range(3)])
        lean = max(at - s[-1], 0) / 5 * np.radians(80)                  # past the axis' end the rows fan over the forehead
        u, v = COLLAR[1], np.array([0, 1, 0])
        w = np.cross(u, v)
        rows = 2 * np.pi * 5.6 * np.cos(lean) / WOOL_PITCH
        t = (np.arange(int(rows)) + i % 2 / 2) * 2 * np.pi / int(rows)
        way = np.cos(lean) * (np.outer(np.cos(t), v) + np.outer(np.sin(t), w)) + np.sin(lean) * u
        starts.append(mid + 8 * way + stray.normal(0, WOOL_STRAY, way.shape))
        ways.append(-way)
    starts, ways = np.concatenate(starts), np.concatenate(ways)
    p = onto(h, body, starts, ways, 9.0)
    ok = ~np.isnan(p).any(1)
    ok[ok] = forms.distance(bare, h.at(p[ok])) > h.size(WOOL_CLEAR)
    r, deep = WOOL_PIT
    return h.carve(dots(h.at(p[ok] - (r - deep) * ways[ok]), h.size(r)), .06)


def ring(along: float, radius: float, n: int) -> np.ndarray:
    """n points round the tube's end, `along` mm into the head from it."""
    middle, way = COLLAR
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return middle + along * way + radius * (np.outer(np.cos(t), (0, 1, 0)) + np.outer(np.sin(t), np.cross(way, (0, 1, 0))))


def collar(h: Rig) -> list:
    """A row of grains between two wires, at the tube's end."""
    wires = []
    for along in (.35, 1.75):
        turn = ring(along, TUBE + .02, 48)
        wires.append(h.add(h.limb(np.vstack([turn, turn[:2]]), WIRE, COLLAR[1]), .06))
    return [*wires, h.add(dots(h.at(ring(1.05, TUBE + .02, BEADS)), h.size(BEAD)), .06)]


def horn(h: Rig) -> Stroke:
    """One curl on a bed that fills the gap to the head, thick at the crown and thin beside the eye, notched across all
    but its tip."""
    from scipy.interpolate import PchipInterpolator, splev, splprep
    tck, u = splprep(np.array(HORN).T, s=0)
    t = np.linspace(0, 1, 8 * RIDGES + 1)
    half = PchipInterpolator(u, np.array(HORN_HALF))(t)
    notch = np.where((np.arange(len(t)) % 8 == 0) & (t < SMOOTH_FROM), 1 - RIDGE_DEEP, 1.0)
    line = np.stack(splev(t, tck), 1)
    out = (line - CURL_MIDDLE) * [1, 0, 1]
    lean = [0, 1, 0] + HORN_LEAN * out / np.linalg.norm(out, axis=1, keepdims=True)
    curl = h.limb(line, half * notch[:, None], lean, 1.5)
    bed = h.limb(np.array(HORN) - [0, HORN_BED, 0], np.array(HORN_HALF) * .8, (0, 1, 0))
    return Stroke((Stroke(bed), h.add(curl, .15)), blend=h.size(.12))


def ear(h: Rig) -> list:
    leaf = h.limb(EAR, EAR_HALF, (0, 1, 0))
    return [h.add(leaf, .25), h.carve(h.limb(EAR_CUP, EAR_CUP_HALF, (0, 1, 0)), .10)]


def eye(h: Rig, face) -> list:
    """A socket whose corners stay open, a ball with a punched pupil, two lids, and the brow that ends as the tear line."""
    a, b = laid(h, face, EYE)
    middle, along = (a + b) / 2, (b - a) / np.linalg.norm(b - a)
    out = np.array([0, 1, 0])
    ball = h.add(h.ball(middle, EYEBALL, [out, np.cross(along, out), along]), .05)
    return [h.carve(h.limb([a, middle, b], [(.25, .3), (.5, .88), (.25, .3)], out), .12), ball,
            h.carve(h.ball(middle + EYEBALL[0] * out, (PUPIL,) * 3), .05),
            h.add(h.limb(laid(h, face, UPPER_LID, .04), [.14, .22, .26, .24, .16], (0, 1, 0)), .12),
            h.add(h.limb(laid(h, face, LOWER_LID), [.14, .2, .2, .14], (0, 1, 0)), .12),
            h.add(h.limb(laid(h, face, BROW, -.12), [.25, .42, .5, .46, .36, .2], (0, 1, 0)), .45),
            h.carve(h.limb(laid(h, face, TEAR, .05), [.12, .2, .1], (0, 1, 0)), .15)]


def mouth(h: Rig, face) -> list:
    """The lip line, the nostril and the groove behind it."""
    return [h.carve(h.limb(laid(h, face, MOUTH), [.12, .2, .22, .24], (0, 1, 0)), .12),
            h.carve(h.limb(laid(h, face, NOSTRIL), [.2, .4, .25], (0, 1, 0)), .10),
            h.carve(h.limb(laid(h, face, WING, .12), [.12, .22, .12], (0, 1, 0)), .25)]


def forms_(rig: Rig) -> tuple:
    """Neck and skull with their wool, the collar, the smooth face over them, then horns, ears, eyes and mouth."""
    sides = rig.sides
    middle, way = COLLAR
    skull = (Stroke(plane_limb(rig, NECK)), rig.add(rig.ball(*SKULL), 1.2), rig.cut(middle, -way, .10))
    face = (Stroke(plane_limb(rig, FACE, 2.2)), rig.add(plane_limb(rig, CHIN), .6),
            *[h.add(h.ball(*CHEEK), .8) for h in sides])
    smooth = Stroke(face, blend=rig.size(.35))
    plain = (*skull, smooth)
    ends = collar(rig)
    curls = [s for h in sides for s in (horn(h), *ear(h))]
    bare = (smooth, *ends, *[s for s in curls if s.op == 'add'])
    return (*skull, wool(rig, skull, bare), *ends, smooth, *[s for h in sides for s in (*eye(h, plain), *mouth(h, plain))],
            *curls)


SPECIES = Species('ram', LANDMARKS, ((-17.6, -7.0, -12.8), (4.2, 7.0, 4.0)), forms_)
