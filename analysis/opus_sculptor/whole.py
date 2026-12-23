"""The kada's whole left head (Met 446732), every form a crest-led lock (lock.py), as clay: `head(step)`.

Pixels: 'side' is view 1's crop and 'front' view 2's crop in agent/pieces/met446732/sheet.jpg, both enlarged five times.
View 2 shows the head's other half; both halves are made alike about z = 0, though the maker's middle lies about 0.8 mm off.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'agent/pieces/met446732'), str(Path(__file__).resolve().parent)]
import build as old
import lock
from bench import clay
from bench.camera import Camera
from lock import Lock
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
        # collar: two turned rings, the front one over the back one
        Lock(at.ring(.035), back=.8, lead=.65, high=.95, side='right', hollow=.0, under=.1, root=.1, heel=0, tip=0),
        Lock(at.ring(.105), back=.8, lead=.55, high=.9, side='right', hollow=.35, under=.1, root=.1, heel=0, tip=0),
        # the crown: broad and low, its edges run under the rims; then the bridge and the bulb of the nose, a bead between them
        Lock(at.middle(.335, .665), back=[2.0, 3.0, 3.3, 3.2, 2.4], lead=[2.0, 3.0, 3.3, 3.2, 2.4], high=[.45, .65, .72, .68, .5], hollow=.0, under=0, root=.3, heel=2, tip=2),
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
             lead=[.9, .8, .7, .65, .6, .45, .25], high=[.6, .85, 1.0, 1.0, .95, .8, .6], run_on=True),
        Lock([(752, 880), (785, 820), (840, 745), (930, 670), (1020, 600), (1090, 520), (1118, 455), (1105, 418), (1080, 420)],
             back=[1.6, 1.7, 1.7, 1.4, 1.1, .8, .5, .35, .25], lead=[.9, .9, .9, .8, .7, .55, .4, .3, .2], high=[.6, .9, 1.2, 1.2, 1.15, 1.05, .95, .85, .7],
             run_on=True, tip=.8, strands=((.55, .16),)),
        Lock([(642, 905), (660, 820), (700, 735), (770, 665), (850, 612), (930, 575), (990, 550), (1022, 560), (1025, 588)],
             back=[1.5, 1.6, 1.6, 1.3, .95, .65, .4, .3, .2], lead=[.95, 1.0, 1.0, .85, .65, .5, .4, .3, .2], high=[.65, 1.0, 1.3, 1.4, 1.35, 1.35, 1.35, 1.3, 1.1],
             run_on=True, tip=.8),
        Lock([(530, 930), (528, 840), (555, 730), (630, 640), (740, 585), (860, 545), (965, 475), (1010, 415), (1005, 372), (972, 362)],
             back=[1.5, 1.4, 1.3, 1.25, 1.2, 1.1, .85, .55, .4, .25], lead=[1.0, 1.1, 1.15, 1.1, 1.0, .95, .75, .5, .35, .2],
             high=[.65, 1.05, 1.4, 1.6, 1.55, 1.5, 1.4, 1.25, 1.15, 1.0], run_on=True, tip=.8),
        # the wing of the nose: it leaves the bulb, runs round the nostril and curls into it
        Lock([(930, 320), (965, 262), (1035, 222), (1110, 238), (1145, 300), (1125, 365), (1070, 392), (1025, 368), (1028, 335)],
             back=[.6, .9, 1.1, 1.0, .85, .65, .5, .35, .22], lead=[.25, .4, .5, .5, .45, .42, .36, .25, .16], high=[.7, 1.0, 1.25, 1.35, 1.3, 1.25, 1.2, 1.05, .85],
             side='right', hollow=.15, under=.3, root=.5, grow=.6, heel=1.6, tip=1.0),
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
        # leaves cut into the lobe's end: their roots lie inside its body, their tips come out from under it like claws
        Lock([(650, 372), (745, 362), (828, 388), (885, 445), (902, 505), (884, 550)], back=[.4, .7, .8, .7, .5, .25], lead=[.4, .7, .8, .7, .5, .25],
             high=[.8, 1.4, 1.62, 1.5, 1.3, .95], side='right', hollow=.2, root=.2, heel=2, tip=1.5),
        Lock([(640, 470), (735, 478), (805, 502), (848, 540), (850, 580), (822, 604)], back=[.4, .6, .75, .65, .45, .22], lead=[.4, .6, .7, .6, .4, .2],
             high=[.8, 1.2, 1.45, 1.4, 1.25, 1.0], side='left', hollow=.2, root=.2, heel=2, tip=1.4),
        # the lobe, the brow over the eye
        Lock([(262, 712), (245, 645), (285, 545), (360, 468), (470, 412), (590, 392), (710, 402), (805, 440), (862, 505)],
             back=[.3, .5, .8, 1.15, 1.45, 1.65, 1.6, 1.2, .5], lead=[.25, .5, .9, 1.4, 1.95, 2.3, 2.1, 1.4, .5],
             high=[.6, .9, 1.25, 1.55, 1.85, 2.05, 2.08, 1.9, 1.35], side='right', hollow=.0, root=.15, grow=.1, tip=2.4),
        # the rim's tail curls into a small volute beside the fan
        Lock(at.front([(470, 470), (400, 480), (350, 515), (348, 570), (385, 603), (425, 580), (418, 545)]), back=[.5, .7, .75, .7, .6, .45, .25], lead=[.25, .38, .42, .42, .4, .32, .2],
             high=[.7, 1.0, 1.15, 1.15, 1.1, 1.0, .85], side='left', hollow=.2, root=.3, heel=1.4, tip=.8),
    ]


def frill(at: Places) -> list:
    """The fan behind the crown: broad petals round a bead, the valleys between them run in to the bead."""
    p = at.middle(.225, .385)
    c = p[7]
    n = at.plain.normal(c[None])[0]
    t = clay._unit(p[8] - p[6])
    side = np.cross(n, t)
    side = side if side[2] > 0 else -side
    out = []
    for deg in (76, 98, 119, 140, 160, 180):
        a = np.radians(deg)
        way = t * np.cos(a) + side * np.sin(a)
        long = 3.4 if deg > 90 else 2.6
        out.append(Lock(np.array([c + way * r for r in (.35, 1.2, 2.1, long)]), back=[.18, .34, .52, .55], lead=[.16, .3, .46, .5], high=[.65, .9, 1.05, .8],
                        hollow=.0, under=0, root=.12, crisp=.12, heel=.3, tip=.9, side='left'))
    return out + [(c, .8, 1.3)]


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
    for one in made[:2] + frill(at) + made[2:]:
        if isinstance(one, Lock):
            field = lock.lay(base, seen, field, [one], cam)
        else:
            field = lock.ball(base, seen, field, cam, *one)
    z = plain.lo[2] + step * np.arange(n)
    j = (np.abs(z) - base.lo[2]) / step
    lo = np.clip(np.floor(j).astype(int), 0, field.shape[2] - 2)
    w = (j - lo).astype(np.float32)
    whole = field[:, :, lo] * (1 - w) + field[:, :, lo + 1] * w
    form = replace(plain, field=gaussian_filter(whole, 1.0).astype(np.float32))
    return old.hammered(form)
