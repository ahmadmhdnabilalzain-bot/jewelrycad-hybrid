"""The kada's whole left head (Met 446732), every form a crest-led lock (`bench.locks`), as clay: `head(step)`.

Pixels: 'side' is view 1's crop and 'front' view 2's crop in agent/pieces/met446732/sheet.jpg, both enlarged five times; checked
and corrected on the Met's originals (README), cut to the same frames.
View 2 shows the head's other half; both halves are made alike about z = 0, though the maker's middle lies about 0.8 mm off.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'agent/pieces/met446732'), str(Path(__file__).resolve().parent)]
import build as old
from bench import locks as lock
from bench import clay
from bench.camera import Camera
from bench.locks import Lock
from region import camera as side_camera

MIDDLE = -.4                    # mm: where view 2's middle line is taken to lie, half way between the maker's and ours
K2, CORNER2 = .3256, (968, 1494)                              # view 2 px -> its crop: scale and the crop's corner


def front_camera(times: float = 5, box=(0, 0, 264, 210)) -> Camera:
    """View 2's crop. It looks at the piece moved by -old.AT_2."""
    v = old.view_2()
    return Camera(v.rot, v.dist, v.focal * K2 * times, ((v.cx - CORNER2[0]) * K2 - box[0]) * times,
                  ((v.cy - CORNER2[1]) * K2 - box[1]) * times, int((box[2] - box[0]) * times), int((box[3] - box[1]) * times))


class Places:
    """Reads lines on the plain head: pixels of a view, or places round the head's own axis."""
    def __init__(self, plain: clay.Clay):
        self.plain = plain

    def front(self, px) -> np.ndarray:
        line, _ = lock._curve(px, 60)
        shifted = replace(self.plain, lo=self.plain.lo - old.AT_2)
        p = clay._hits(shifted, front_camera(), line) + old.AT_2
        if np.isnan(p).any():
            raise ValueError(f'the front line from {px[0]} misses the head')
        p[:, 2] = np.abs(p[:, 2] - MIDDLE)
        return p[::4] if len(p) > 20 else p

    def middle(self, *shares, z: float = 0.0) -> np.ndarray:
        """Along the middle of the face, at shares of the head's axis."""
        c, _, out = old._axis_at(np.linspace(shares[0], shares[-1], 14))
        return old._met(self.plain, c + 11 * out + [0, 0, z], -out)

    def ring(self, share: float) -> np.ndarray:
        """Half round the head, from the brow side over the cheek to the wrist side."""
        a = np.linspace(-.12, np.pi + .12, 24)
        c, _, out = old._axis_at(np.full(24, share))
        way = out * np.cos(a)[:, None] + np.sin(a)[:, None] * [0, 0, 1]
        return old._met(self.plain, c + 11 * way, -way)


def forms(at: Places) -> list:
    """From the lowest to the highest: locks, and balls as (place, half, high)."""
    f = at.front
    return [
        # collar: three narrow turned rings
        *(Lock(at.ring(share), back=.55, lead=.55, high=high, hollow=.0, under=.1, root=.1, heel=0, tip=0) for share, high in ((.022, .8), (.066, .95), (.110, .8))),
        # the crown: broad and low, its edges run under the rims; then the bridge and the bulb of the nose, a bead between them
        Lock(at.middle(.335, .665), back=[2.0, 3.0, 3.3, 3.2, 2.4], lead=[2.0, 3.0, 3.3, 3.2, 2.4], high=[.35, .5, .56, .52, .38], hollow=.0, under=0, root=.3, heel=2, tip=2),
        Lock(at.middle(.66, .95), back=[1.3, 1.7, 1.8, 1.9, 1.8], lead=[1.3, 1.7, 1.8, 1.9, 1.8], high=[.45, .65, .95, 1.1, .95], hollow=.0, under=0, root=.5, grow=1, heel=1.6, tip=1.6),
        (at.middle(.685, .695)[7], .8, 1.0),
        # the end of the muzzle, in front of the folds
        Lock([(1175, 740), (1212, 640), (1225, 530), (1215, 430), (1180, 340)], back=[1.0, 1.2, 1.2, 1.1, .7], lead=[.7, .9, .9, .8, .5], high=[.7, .9, .95, .9, .6], side='right', hollow=.1),
        # the lower lip round the open corner of the mouth, the ball in it
        Lock([(905, 800), (935, 838), (1010, 842), (1090, 812), (1150, 757), (1168, 690)], back=[.6, .8, .9, .9, .8, .5], lead=[.25, .35, .4, .4, .35, .25], high=[.6, .8, .85, .9, .85, .6], side='left', hollow=.2),
        ((1035, 783), .55, .7),
        # leaves behind the eye, between the collar and the folds
        Lock([(425, 985), (400, 920), (420, 860), (480, 815), (520, 800)], back=[1.3, 1.3, 1.2, .9, .5], lead=[.7, .8, .8, .6, .3], high=[.5, .8, .95, .9, .6], run_on=True),
        Lock([(205, 790), (270, 850), (350, 880), (430, 865), (480, 825)], back=[.6, .8, .85, .7, .4], lead=[.4, .5, .55, .5, .3], high=[.7, .95, 1.05, 1.0, .7], side='right'),
        Lock([(195, 725), (260, 775), (340, 805), (420, 805), (480, 775), (500, 735)], back=[.6, .8, .85, .75, .55, .3], lead=[.4, .5, .55, .5, .4, .2], high=[.8, 1.05, 1.15, 1.1, .95, .7], side='right'),
        # the low band that carries the lid's line on under the lobe's claws
        Lock([(560, 585), (650, 545), (760, 520), (860, 488), (925, 430), (945, 385)], back=[.4, .8, .9, .8, .6, .3], lead=[.3, .6, .7, .65, .5, .25], high=[.5, .8, .95, .95, .85, .6], side='right', hollow=.2, root=.3, heel=2, tip=1.6),
        # the upper lip, then the folds one over the other, each with a tip that turns
        Lock([(850, 868), (880, 800), (955, 735), (1050, 675), (1125, 605), (1160, 530), (1150, 470)], back=[1.5, 1.4, 1.3, 1.2, 1.0, .7, .4],
             lead=[.9, .8, .7, .65, .6, .45, .25], high=[.6, .85, 1.0, 1.0, .95, .8, .6], run_on=True, ridge=.55),
        Lock([(752, 880), (785, 820), (840, 745), (930, 670), (1020, 600), (1090, 520), (1118, 455), (1105, 418), (1080, 420)],
             back=[1.3, 1.35, 1.35, 1.1, .9, .65, .45, .35, .25], lead=[.9, .9, .9, .8, .7, .55, .4, .3, .2], high=[.6, .9, 1.2, 1.2, 1.15, 1.05, .95, .85, .7],
             run_on=True, ridge=.55, tip=.8, strands=((.55, .16),)),
        Lock([(642, 905), (660, 820), (700, 735), (770, 665), (850, 612), (930, 575), (990, 550), (1022, 560), (1025, 588)],
             back=[1.2, 1.25, 1.25, 1.0, .75, .55, .4, .3, .2], lead=[.95, 1.0, 1.0, .85, .65, .5, .4, .3, .2], high=[.65, 1.0, 1.3, 1.4, 1.35, 1.35, 1.35, 1.3, 1.1],
             run_on=True, ridge=.55, tip=.8),
        Lock([(530, 930), (528, 840), (555, 730), (630, 640), (740, 585), (860, 545), (965, 475), (1010, 415), (1005, 372), (972, 362)],
             back=[1.5, 1.4, 1.3, 1.25, 1.2, 1.1, .85, .55, .4, .25], lead=[1.0, 1.1, 1.15, 1.1, 1.0, .95, .75, .5, .35, .2],
             high=[.65, 1.1, 1.55, 1.8, 1.75, 1.65, 1.5, 1.3, 1.15, 1.0], run_on=True, ridge=.55, tip=.8),
        # the nostril: a hood that lies over a ball, a small cup against the head
        ((1040, 368), .95, 1.0),
        Lock([(925, 300), (965, 258), (1035, 224), (1105, 236), (1144, 285), (1138, 345), (1098, 398)],
             back=[.5, .9, 1.1, 1.1, .95, .7, .35], lead=[.2, .45, .65, .7, .6, .4, .2], high=[.6, 1.0, 1.35, 1.45, 1.3, 1.05, .65],
             side='right', hollow=.15, under=.35, root=.4, grow=.5, heel=1.6, tip=1.4),
        # the eye: a ball sunk under the brow, the lower lid, then the upper lid, which lies over the ball and over both corners
        ((462, 672), 1.5, 1.0),
        Lock([(338, 690), (385, 730), (455, 750), (530, 728), (585, 680), (625, 625)], back=[.4, .8, 1.0, 1.0, .8, .4], lead=[.12, .3, .4, .4, .3, .12],
             high=[.5, .85, 1.0, 1.0, .85, .5], side='left', hollow=.45, under=.3, root=.15, heel=1.5, tip=1.8),
        Lock([(665, 588), (610, 592), (545, 592), (475, 598), (405, 625), (352, 680), (318, 748)], back=[.35, .7, 1.05, 1.15, 1.0, .7, .3], lead=[.15, .4, .6, .65, .5, .3, .12],
             high=[.55, .95, 1.3, 1.42, 1.3, .95, .5], side='left', hollow=.35, under=.35, root=.2, heel=2.0, tip=2.0),
        ((283, 668), .5, .95),
        # the rim along the lobe on the crown's side; in front it flares into the first of the cut leaves
        Lock([(240, 712), (210, 670), (240, 570), (320, 455), (440, 365), (600, 298), (740, 280), (835, 312), (885, 372), (890, 430)],
             back=[.25, .4, .5, .6, .7, .85, .95, .85, .6, .3], lead=[.2, .35, .4, .45, .55, .7, .8, .75, .55, .25], high=[.6, .85, .95, 1.05, 1.15, 1.25, 1.4, 1.45, 1.3, .95],
             side='right', root=.2, hollow=.35, under=.3, tip=1.6),
        # two leaves nested under the lobe's end: their roots lie inside its body, their tips just pass it
        Lock([(690, 352), (780, 342), (850, 372), (892, 425), (896, 482)], back=[.4, .65, .75, .6, .3], lead=[.4, .7, .85, .75, .35],
             high=[.8, 1.4, 1.6, 1.45, 1.0], side='right', hollow=.2, root=.2, heel=2, tip=1.3),
        Lock([(735, 480), (805, 492), (858, 515), (890, 548)], back=[.35, .5, .55, .3], lead=[.35, .55, .6, .35],
             high=[.8, 1.3, 1.35, 1.0], side='left', hollow=.2, root=.2, heel=1.6, tip=1.1),
        # the lobe, the brow over the eye: a slim S that swells into a round bulb
        Lock([(262, 712), (243, 645), (285, 565), (350, 500), (440, 452), (560, 418), (690, 398), (795, 416), (872, 478)],
             back=[.3, .5, .75, 1.0, 1.25, 1.4, 1.5, 1.5, 1.2], lead=[.25, .45, .75, 1.05, 1.35, 1.65, 1.9, 1.85, 1.3],
             high=[.6, .95, 1.3, 1.6, 1.8, 2.0, 2.12, 2.05, 1.7], side='right', hollow=.0, root=.15, grow=.1, tip=2.3),
        # the rim's tail curls into a small volute beside the fan
        Lock(at.front([(470, 470), (400, 480), (350, 515), (348, 570), (385, 603), (425, 580), (418, 545)]), back=[.5, .7, .75, .7, .6, .45, .25], lead=[.25, .38, .42, .42, .4, .32, .2],
             high=[.7, 1.0, 1.15, 1.15, 1.1, 1.0, .85], side='left', hollow=.2, root=.3, heel=1.4, tip=.8),
    ]


def rosette_at(at: Places) -> np.ndarray:
    return at.middle(.225, .385)[7]


def cut(form: clay.Clay, a: np.ndarray, b: np.ndarray, r) -> None:
    """Takes round grooves out of the field, in place: from a[i] to b[i], r the tool's radius, one or one each. a = b: a punched dimple."""
    for p, q, r in zip(a, b, np.broadcast_to(r, len(a))):
        lo, hi = np.minimum(p, q) - r - 3 * form.step, np.maximum(p, q) + r + 3 * form.step
        win = tuple(slice(max(int(x), 0), int(y) + 1) for x, y in zip((lo - form.lo) / form.step, (hi - form.lo) / form.step))
        g = np.stack(np.meshgrid(*(form.lo[k] + form.step * np.arange(form.field.shape[k])[win[k]] for k in range(3)), indexing='ij'), -1)
        w = q - p
        t = np.clip(((g - p) @ w) / max(w @ w, 1e-12), 0, 1)
        form.field[win] = np.maximum(form.field[win], r - np.linalg.norm(g - p - t[..., None] * w, axis=-1))


def rays(form: clay.Clay, at: Places) -> None:
    """The rosette's cuts: short, on the collar's side of the bead, where the photo shows them."""
    c = rosette_at(at)
    n = at.plain.normal(c[None])[0]
    t = clay._unit(np.diff(at.middle(.25, .35), axis=0)[7])
    side = np.cross(n, t)
    a = np.radians(np.arange(99, 270, 18))
    way = np.cos(a)[:, None] * t + np.sin(a)[:, None] * side
    line = [old._met(form, c + way * r + 3 * n, np.tile(-n, (len(a), 1))) for r in (1.25, 1.6, 2.0)]
    for p, q in zip(line, line[1:]):
        cut(form, p + .06 * n, q + .06 * n, RAY)


def punched(form: clay.Clay, crown: np.ndarray, base: np.ndarray) -> None:
    """The crown matt from close punching: dimples `PUNCH` apart, only where the crown itself is the skin."""
    skin = form.mesh().triangles_center
    skin = skin[(skin[:, 2] >= 0)]
    ground = replace(form, field=crown)
    own = (np.abs(ground.distance(skin)) < .035) & (replace(form, field=base).distance(skin) > .25)
    skin = skin[own][cKDTree(skin[~own]).query(skin[own], workers=-1)[0] > EDGE]          # a clean margin beside the rims
    order = np.random.default_rng(446732).permutation(len(skin))
    tree, free = cKDTree(skin), np.ones(len(skin), bool)
    at = []
    for i in order:
        if free[i]:
            at.append(i)
            free[tree.query_ball_point(skin[i], PUNCH[0])] = False
    p = skin[at]
    p = np.vstack([p, p[p[:, 2] > PUNCH[0] / 2] * [1, 1, -1]])
    p = p + form.normal(p) * (PUNCH[1] - PUNCH[2])
    cut(form, p, p, PUNCH[1])


def nose(form: clay.Clay, at: Places) -> None:
    """The two notches beside the tongue of the nose, and the pit in the ring behind it."""
    for off in (-1, 1):
        t = np.linspace(0, 1, 14)
        c, _, out = old._axis_at(.765 + .085 * t)
        side = (.62 + .75 * t ** 1.8)[:, None] * [0, 0, off]                    # a comma: from the tongue's root out to its flare
        r = .18 + (NOTCH[0] - .18) * np.sin(np.pi * np.clip(.12 + .75 * t, 0, 1))
        p = old._met(form, c + 11 * out + side, -out) + (.45 * r)[:, None] * out
        cut(form, p[:-1], p[1:], r[1:])
    n = old._axis_at(np.array([.69]))[2]
    p = old._met(form, at.middle(.685, .695)[7:8] + 3 * n, -n) + .12 * n
    cut(form, p, p, NOTCH[1])


def over_the_tube(form: clay.Clay) -> clay.Clay:
    """The bare neck behind the collar raised over the hoop's bore: else the lighter head is .38 mm thick there."""
    a, b = old.hoop_place(np.array([-1.2, -4.2]), np.zeros(2), np.zeros(2))
    r = old.TUBE_R + OVER
    lo, hi = np.minimum(a, b) - r - .6, np.maximum(a, b) + r + .6
    win = tuple(slice(max(int(x), 0), int(y) + 1) for x, y in zip((lo - form.lo) / form.step, (hi - form.lo) / form.step))
    g = np.stack(np.meshgrid(*(form.lo[k] + form.step * np.arange(form.field.shape[k])[win[k]] for k in range(3)), indexing='ij'), -1)
    w = b - a
    long = np.linalg.norm(w)
    t = ((g - a) @ w) / long
    tube = np.maximum(np.linalg.norm(g - a - t[..., None] * w / long, axis=-1) - r, np.maximum(-t, t - long))       # flat ends
    field = form.field.copy()
    was = field[win]
    field[win] = np.minimum(was, tube) - np.maximum(.4 - np.abs(was - tube), 0) ** 2 / 1.6
    return replace(form, field=field)


def eased(form: clay.Clay) -> clay.Clay:
    """The one crevice evened twice as much as the rest, where a fold's root meets the jaw: it stayed a row of saw teeth."""
    g = np.stack(np.meshgrid(*(form.lo[k] + form.step * np.arange(form.field.shape[k]) for k in (0, 1)), indexing='ij'), -1)
    z = form.lo[2] + form.step * np.arange(form.field.shape[2])
    d = np.sqrt(((g - CREVICE[:2]) ** 2).sum(-1)[..., None] + (np.abs(z) - CREVICE[2]) ** 2)
    w = 1 - old.ease((d - .5) / .5)
    return replace(form, field=(form.field * (1 - w) + gaussian_filter(form.field, .12 / form.step) * w).astype(np.float32))


CREVICE = -15.12, 20.54, 3.8   # mm, on both sides


def slim(form: clay.Clay) -> clay.Clay:
    """The head brought to the depth read on the photo; the collar, which holds the hoop, keeps its own."""
    x, y = (form.lo[k] + form.step * np.arange(form.field.shape[k]) for k in (0, 1))
    xy = np.stack(np.meshgrid(x, y, indexing='ij'), -1).reshape(-1, 2)
    share = cKDTree(old._axis_at(np.linspace(0, 1, 400))[0][:, :2]).query(xy, workers=-1)[1] / 400
    thin = 1 - (1 - SLIM) * old.ease((share - .10) / .26).reshape(len(x), len(y))
    thin = gaussian_filter(thin, 1.0 / form.step).ravel()                      # the axis is read in steps: they must not show
    z = form.lo[2] + form.step * np.arange(form.field.shape[2])
    j = np.clip((z / thin[:, None] - form.lo[2]) / form.step, 0, len(z) - 1.001)
    k = j.astype(int)
    f = form.field.reshape(-1, len(z))
    row = np.arange(len(f))[:, None]
    return replace(form, field=(f[row, k] * (1 - (j - k)) + f[row, k + 1] * (j - k)).reshape(form.field.shape).astype(np.float32))


OVER = .17                     # mm of the head's own metal outside the hoop's tube, whose bore runs 4 mm into the neck
SLIM = .965                    # share of the depth kept in front of the collar: 12.4 mm over all, read on view 2 (README)
NOTCH = .45, .36               # mm, radius of the tool for the nose's notches and for the ring's pit
RAY = .19                      # mm, radius of the rosette's cuts: .36 wide at the skin, .13 deep
EDGE = .45                     # mm of plain metal between the punching and whatever lies over the crown
PUNCH = .33, .40, .028         # mm: apart, radius of the punch, depth; a dimple is .30 wide and shallow, a matt and not a row of holes


def head(step: float) -> clay.Clay:
    """Both halves alike, the skin joined, no hollow yet."""
    plain = old.rough_clay(step)
    ground = old.ground(plain)
    n = plain.field.shape[2]
    mid = int(round(-plain.lo[2] / step))
    cut = mid - int(.6 / step)
    side = lambda c: replace(c, field=c.field[:, :, cut:].copy(), lo=c.lo + [0, 0, cut * step])
    base = side(replace(ground, field=gaussian_filter(ground.field, .4 / step)))
    seen, cam, field = side(plain), side_camera(), side(ground).field
    at = Places(plain)
    made = forms(at)
    rosette = Lock(at.middle(.205, .405), back=[2.9, 3.0, 2.9], lead=[2.9, 3.0, 2.9], high=[.85, .9, .85], hollow=.0, under=0, root=.12, heel=2.8, tip=2.8)
    bead = (rosette_at(at), .85, 1.5)
    crown = lock.lay(base, seen, field, made[3:4], cam)
    for one in made[:3] + [rosette] + made[3:] + [bead]:
        if isinstance(one, Lock):
            field = lock.lay(base, seen, field, [one], cam)
        else:
            field = lock.ball(base, seen, field, cam, *one)
    z = plain.lo[2] + step * np.arange(n)
    j = (np.abs(z) - base.lo[2]) / step
    lo = np.clip(np.floor(j).astype(int), 0, field.shape[2] - 2)
    w = (j - lo).astype(np.float32)
    whole, crown, low = (gaussian_filter(f[:, :, lo] * (1 - w) + f[:, :, lo + 1] * w, 1.0).astype(np.float32) for f in (field, crown, base.field))
    form = replace(plain, field=whole)
    rays(form, at)
    nose(form, at)
    punched(form, crown, low)
    return eased(old.hammered(over_the_tube(slim(form))))
