"""The lion head of rehearsal_r5: one sculpted volume, plain forms first, folds and beads laid on its skin afterwards.

Local frame, mm: a from the beaded neck ring (0) to the snout (about 7.2), u outwards from the bangle's centre line (the
rail's cells end at 3.75), q across the head, + to the bangle's flank, - to the twin head. Read on the museum's views:
_1 (the judged one) for lengths, the ear's strand and the foot, _2 and _4 for the profile, the jaw band and the ear, _3 and
_6 for the face. The volume is a signed distance on a grid (negative inside), so forms run into each other without a seam.
"""
from __future__ import annotations

from functools import lru_cache

import manifold3d as m3d
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, map_coordinates
from scipy.spatial import cKDTree

import seats
from bench import checklist, crevices
from bench import clay as mesh_clay

LENGTH = 7.2                 # neck ring to snout (photo _1)
HALF_W = 4.04                # the head's middle from the bangle's
STEP = .045                  # the grid: under the finest printer pixel rule that counts here (0.1 mm)
LOW, HIGH = np.array([-.5, -4.7, -4.7]), np.array([7.9, 5.9, 5.3])
PEAR = (3.6, 2.9)            # the diamond on the forehead
PEAR_A = 1.75                # its middle, from the neck ring
BEAD, PITCH, PROUD = .40, .40, .21     # face beads: polishing takes about 0.1 of the top, the printers' detail is 0.10 to 0.13
WEB = .3                     # from the middle between two heads to where their skins stand free (the printers' finest gap is 0.17)
SILL_UP = .45                 # how much higher than the feet touch: the bar between two heads at the wrist is over 0.65 everywhere
BLUR = .02                   # over the grid at the end: .036 rolled the ridges too
VALLEY = .07                 # radius of every valley's floor: unseen, and wide enough for a printer (0.17 at half depth, before 0.11)
THIN_FROM = (1.6, -1.6)       # along, up: where a light head's wall begins to thin, over 1.2 mm
HEEL = .85                   # how far the foot's edge towards the rail is sloped off
PLEATS = 12                  # round an ear; 0.5 mm apart where it is widest
SLOT = (1.36, 1.05, 5.1, .45)           # the one opening at the wrist: its middle (the rail's own slot), half width, where its round end lies, how far its rim is rounded
SLOT_LIP = (1.0, .9)         # the floor is this thick at the slot's rim and thins out over so much
WRIST, ARCH = -4.2, (3.3, -6.7, 2.75)     # where a head ends at the wrist, and the round arch in it: along, up, radius
FACETS_MM = .0005           # facets that leave the skin by less are merged


def _smin(x, y, k):
    h = np.maximum(k - np.abs(x - y), 0) / k
    return np.minimum(x, y) - h * h * k / 4


def _even(line, sigma):
    """A line of points smoothed along its length, its ends kept."""
    straight = np.linspace(line[0], line[-1], len(line))
    d = line - straight
    pad = np.concatenate([-d[::-1][:-1], d, -d[::-1][1:]])      # turned over at both ends: they stay where they are
    return straight + gaussian_filter1d(pad, sigma, axis=0)[len(line) - 1:2 * len(line) - 1]


def _smax(x, y, k):
    return -_smin(-x, -y, k)


def _curve(x, at, values):
    return PchipInterpolator(at, values)(x)


class Clay:
    """The volume being formed."""

    def __init__(self):
        self.axes = [np.arange(lo, hi, STEP) for lo, hi in zip(LOW, HIGH)]
        self.p = np.stack(np.meshgrid(*self.axes, indexing='ij'), -1)
        self.f = np.full(self.p.shape[:3], 5.0)

    def ellipsoid(self, centre, radii, turn=None):
        p = self.p - centre
        if turn is not None:
            p = p @ turn
        k0 = np.linalg.norm(p / radii, axis=-1)
        return k0 * (k0 - 1) / np.maximum(np.linalg.norm(p / np.square(radii), axis=-1), 1e-6)

    def box(self, centre, half, r):
        d = np.abs(self.p - centre) - (np.array(half) - r)
        return np.linalg.norm(np.maximum(d, 0), axis=-1) + np.minimum(d.max(-1), 0) - r

    def add(self, shape, k=.3):
        self.f = _smin(self.f, shape, k)

    def cut(self, shape, k=.2):
        self.f = _smax(self.f, -shape, k)

    def _at(self, field, points):
        return map_coordinates(field, ((np.asarray(points) - LOW) / STEP).T, order=1, mode='nearest')

    def on_skin(self, points):
        """The points moved onto the skin, and the skin's normals there."""
        p = np.array(points, float)
        soft = gaussian_filter(self.f, .12 / STEP)
        slope = [g for g in np.gradient(soft, STEP)]
        for _ in range(12):
            n = np.stack([self._at(g, p) for g in slope], -1)
            n /= np.maximum(np.linalg.norm(n, axis=1), 1e-6)[:, None]
            p = p - np.clip(self._at(self.f, p), -.4, .4)[:, None] * n
        return p, n

    def path(self, guide, step):
        """Points every `step` mm along a smooth line through `guide`, laid on the skin."""
        def spaced(points, by):
            at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
            s = np.linspace(0, at[-1], max(2, round(at[-1] / by) + 1))
            return np.stack([np.interp(s, at, points[:, i]) for i in range(3)], -1)
        g = np.array(guide, float)
        at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=1))]
        fine, _ = self.on_skin(CubicSpline(at, g)(np.linspace(0, at[-1], 200)))
        fine = _even(fine, .12 * 200 / at[-1])              # laid on the grid's own steps the line would run in teeth
        return self.on_skin(spaced(fine, step))

    def balls(self, centres, radius):
        """Distance to balls; radius: one, or one for each."""
        r = np.broadcast_to(radius, len(centres))
        reach = r.max() + .5
        lo = np.clip(((centres.min(0) - reach - LOW) / STEP).astype(int), 0, None)
        hi = ((centres.max(0) + reach - LOW) / STEP).astype(int) + 2
        part = tuple(slice(a, b) for a, b in zip(lo, hi))
        d, i = cKDTree(centres).query(self.p[part].reshape(-1, 3), workers=-1)
        out = np.full(self.f.shape, 5.0)
        out[part] = (d - r[i]).reshape(self.p[part].shape[:3])
        return out

    def roll(self, guide, radius, lift=0.0, k=.12, dig=False, ends=(1., 1.)):
        """A smooth fold along a line on the skin (dig: a groove). radius swells in the middle to full, `ends` shares there."""
        c, n = self.path(guide, .04)
        c, n = _even(c, 4), _even(n, 6)
        t = np.linspace(0, 1, len(c))
        r = radius * np.interp(t, (0, .3, .7, 1), (ends[0], 1, 1, ends[1]))
        shape = self.balls(c + lift * n, r)
        self.cut(shape, k) if dig else self.add(shape, k)

    def beads(self, guide, size=BEAD, pitch=PITCH, proud=PROUD):
        c, n = self.path(guide, pitch)
        self.add(self.balls(c + (proud - size / 2) * n, size / 2), .04)

    def round_valleys(self, radius: float) -> None:
        _round_valleys(self.f, LOW, radius)

    def solid(self) -> m3d.Manifold:
        return _solid(gaussian_filter(self.f, BLUR / STEP))


def _round_valleys(f: np.ndarray, low, radius: float) -> None:
    """Every valley filled up to where a ball of `radius` rests; ridges stay as they are. Polish and investment get no
    further in, and a printer needs a floor as wide as two of its pixels."""
    from skimage.measure import marching_cubes
    reach = radius + 2 * STEP
    skin = marching_cubes(f, 0.)[0] * STEP + low
    near = np.argwhere((f > 0) & (f < 1.5 * reach))
    out, _ = cKDTree(skin).query(near * STEP + low, distance_upper_bound=2 * reach, workers=-1)
    away = np.where(f > 0, np.maximum(f, reach), -reach)
    away[tuple(near.T)] = np.minimum(out, 2 * reach)
    rests = marching_cubes(away, radius)[0] * STEP + low                    # where the ball's middle can be, at the nearest
    band = near[out < radius]
    far, _ = cKDTree(rests).query(band * STEP + low, workers=-1)
    at = tuple(band.T)
    f[at] = np.minimum(f[at], radius - far)


def rounded(solid: m3d.Manifold, radius: float) -> m3d.Manifold:
    """Forms laid against each other, run together as solder does: each valley's floor round, the ridges as they are."""
    here = mesh_clay._from_mesh(seats.manifold_to_trimesh(solid), STEP, None)
    f, low = np.pad(np.asarray(here.field, float), 8, mode='edge'), np.asarray(here.lo, float) - 8 * STEP
    _round_valleys(f, low, radius)
    return _solid(gaussian_filter(f, BLUR / STEP), low)


def _combed(v: np.ndarray, tri: np.ndarray, rounds: int = 6) -> np.ndarray:
    """The grid's fine steps taken out of the mesh: each point towards the middle of its neighbours and nearly as far back
    (Taubin), so that the volume stays and only what is as fine as the grid goes."""
    from scipy.sparse import coo_matrix, diags
    a, b = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]).T
    near = coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), (len(v), len(v))).tocsr()
    near.data[:] = 1
    near = diags(1 / np.asarray(near.sum(1)).ravel()) @ near
    for _ in range(rounds):
        for share in (.5, -.52):
            v = v + share * (near @ v - v)
    return v


def _solid(f: np.ndarray, low=LOW) -> m3d.Manifold:
    from skimage.measure import marching_cubes
    f[[0, -1]] = f[:, [0, -1]] = f[:, :, [0, -1]] = 1.0
    v, tri, _, _ = marching_cubes(f, 0.0, spacing=(STEP,) * 3, gradient_direction='ascent')
    v = _combed(v, tri)
    out = m3d.Manifold(m3d.Mesh(np.asarray(v + low, np.float32), np.ascontiguousarray(tri[:, ::-1], np.uint32)))
    if out.status() != m3d.Error.NoError:
        raise ValueError(f'the form does not close: {out.status()}')
    whole = max(out.decompose(), key=lambda m: m.volume()) if out.volume() > 0 else None
    if whole is None:
        raise ValueError('the form is inside out')
    return whole.simplify(FACETS_MM)


def _turn(axis, deg):
    from scipy.spatial.transform import Rotation
    return Rotation.from_rotvec(np.radians(deg) * np.array(axis, float)).as_matrix()


def _masses(c: Clay) -> None:
    c.add(c.box((2.0, 1.4, 0), (2.6, 2.35, 3.95), .8), .1)                              # skull, behind it the rail
    c.add(c.ellipsoid((3.9, 1.75, 0), (2.85, 2.45, 4.0)), .7)                            # cheeks, round every way
    c.add(c.ellipsoid((5.1, 2.0, 0), (1.95, 1.75, 2.6)), .6)                             # the muzzle in front of them
    for s in (1, -1):                                                                    # jowls, as wide as the brow
        c.add(c.ellipsoid((4.75, 1.25, s * 2.35), (1.95, 1.35, 1.7)), .45)
    a, u, q = np.moveaxis(c.p, -1, 0)                                                    # the foot: a spool, waisted
    waist = 1.0 * np.clip(1 - ((u + 1.7) / 1.9) ** 2, 0, 1) + .9 * (u > -1.7) * np.clip((u + 1.7) / 1.9, 0, 1) ** 2
    foot = _smax(_smax(np.abs(a - 2.95) - (3.6 - .8 * waist), np.abs(q) - (3.85 - .8 * waist), .4), np.abs(u + 2.1) - 2.1, .3)
    c.add(foot, .9)
    c.cut(np.hypot(a - ARCH[0], u - ARCH[1]) - ARCH[2], .25)                                        # its arch at the wrist


def _rod(c: Clay, points, radii, k):
    t = np.linspace(0, 1, 80)
    c.add(c.balls(CubicSpline(np.linspace(0, 1, len(points)), np.array(points, float))(t),
                  np.interp(t, np.linspace(0, 1, len(radii)), radii)), k)


def _face(c: Clay) -> None:
    for s in (1, -1):
        c.cut(c.ellipsoid((5.0, 4.35, s * 2.2), (1.0, .85, 1.35), _turn((1, 0, 0), s * 24)), .4)    # the hollow the eye lies in
        c.add(c.ellipsoid((5.05, 3.3, s * 2.3), (.55, .42, .85), _turn((1, 0, 0), s * 26)), .1)     # the eye, falling outwards
    a, u, q = np.moveaxis(c.p, -1, 0)                                                    # the nose: a wedge under a sharp crest,
    q = np.abs(q)                                                                        # narrow at the brow, wide at the nostrils
    crest = _curve(a, (-1, 3.3, 3.9, 4.8, 5.8, 6.35, 6.75, 7.15, 9), (3.9, 3.9, 4.35, 4.6, 4.7, 4.45, 3.7, 2.3, 0))
    half = _curve(a, (-1, 3.3, 4.2, 5.3, 6.4, 7.0, 9), (.38, .38, .42, .64, .95, .85, .8))
    wedge = _smax((u - crest + .62 * q) / 1.18, (q - half) * .95, .16)
    c.add(_smax(_smax(wedge, 2.2 - u, .2), 3.3 - a, .2), .14)
    for s in (1, -1):
        _rod(c, [(5.7, 3.45, .7 * s), (6.45, 3.2, .98 * s), (6.75, 2.75, .85 * s)], (.2, .36, .28), .15)   # nostril wing
        c.cut(c.balls(np.array([(7.05, 2.75, .5 * s)]), .2), .1)
        _rod(c, [(6.85, 2.3, .12 * s), (6.85, 1.95, .55 * s), (6.6, 1.65, 1.05 * s)], (.2, .4, .25), .12)  # the split upper lip
    c.cut(c.ellipsoid((7.0, 1.3, 0), (.75, .36, 1.0)), .15)                              # the open mouth


def _folds(c: Clay) -> None:
    for s in (1, -1):
        _rod(c, [(4.45, 4.0, s * .85), (4.35, 4.0, s * 1.7), (4.45, 3.5, s * 2.7), (4.8, 2.55, s * 3.6)], (.3, .46, .5, .24), .2)       # lid
        c.roll([(5.45, 3.5, s * 1.3), (5.7, 2.9, s * 2.2), (5.45, 2.45, s * 3.1), (5.0, 2.3, s * 3.7)], .16, .0, .1, ends=(.6, .5))   # under it
        c.roll([(5.9, 3.4, s * 1.35), (6.35, 2.7, s * 1.9), (6.2, 2.0, s * 2.5)], .2, .0, .15, ends=(.5, .4))        # cheek fold
        c.cut(c.balls(c.on_skin([(5.3, 3.6, s * 2.25)])[0], np.array([.2])), .12)                                    # pupil: a dimple


def _ear(c: Clay, s: int) -> None:
    """A pleated bud, closed, leaning back on the head's corner and drawn out to a blunt tip (photos _1, _4, _5). The pleats
    are shallow valleys in one body: nothing stands free."""
    line = [(1.95, .9, 3.75), (1.9, 2.2, 4.1), (1.8, 3.3, 4.2), (1.62, 4.25, 4.15), (1.45, 4.85, 4.05)] if s > 0 else \
        [(1.95, 1.6, -3.3), (1.9, 2.6, -3.45), (1.8, 3.5, -3.5), (1.65, 4.3, -3.5), (1.5, 4.8, -3.5)]
    t = np.linspace(0, 1, 60)
    at = CubicSpline(np.linspace(0, 1, 5), np.array(line, float))(t)
    width = PchipInterpolator((0, .25, .55, .82, 1), (.45, .82, 1.1, .85, .3))(t) * (1. if s > 0 else .8)
    near, i = cKDTree(at).query(c.p.reshape(-1, 3), workers=-1)
    way = np.gradient(at, axis=0)
    way /= np.linalg.norm(way, axis=1)[:, None]
    side = np.cross(way, (0., 0., 1.))
    side /= np.linalg.norm(side, axis=1)[:, None]
    off = c.p.reshape(-1, 3) - at[i]
    turn = np.arctan2((off * np.cross(way, side)[i]).sum(1), (off * side[i]).sum(1))
    share = np.clip((width[i] - .3) / .5, 0, 1)                                         # they run out at the tip and the foot
    pleat = .13 * share * (.5 - .5 * np.cos(PLEATS * turn))
    c.add((near - width[i] + pleat).reshape(c.f.shape), .12)


def _flank(c: Clay) -> None:
    c.cut(c.ellipsoid((3.7, -3.5, 4.35), (2.35, 2.1, 1.0)), .1)                          # the foot is scooped, a bright rim round it
    c.roll([(1.45, -3.6, 3.9), (1.75, -2.4, 3.7), (3.0, -1.5, 3.5), (4.6, -1.55, 3.5), (5.75, -2.5, 3.7), (6.1, -3.6, 3.9)], .17, .03, .1)
    c.roll([(2.45, 4.5, 4.0), (2.95, 3.2, 4.2), (3.05, 1.8, 4.2), (2.6, .5, 4.1), (1.8, -.7, 4.0), (.95, -1.5, 3.9)], .2, .04, .1, ends=(.8, .5))   # strand
    c.roll([(2.15, 1.0, 4.1), (1.75, .1, 4.0), (1.0, -.5, 3.95)], .16, .03, .1, ends=(.6, .5))
    c.roll([(1.35, 1.1, 4.0), (1.0, .5, 4.0), (.9, -.1, 3.95)], .14, .03, .1, ends=(.6, .5))


JAW = ((6.5, 1.45, 1.45), (6.35, 1.2, 2.4), (5.75, .75, 3.4), (4.7, .25, 3.95), (3.7, .15, 4.0), (3.05, .5, 4.0))


def _trims(c: Clay) -> None:
    """The bead rows, last: along the brow, under the eye and in the jaw's band between its two rims."""
    for s in (1, -1):
        c.beads([(4.05, 4.3, s * .75), (3.75, 4.2, s * 1.65), (3.7, 3.7, s * 2.6), (4.1, 2.75, s * 3.7)])
        c.beads([(6.05, 2.75, s * 2.15), (5.85, 2.2, s * 2.85), (5.35, 1.85, s * 3.5)], .34, .36, .19)
        jaw = np.array(JAW if s > 0 else JAW[:3]) * (1, 1, s)
        c.beads(jaw)
        for up in (.36, -.34):
            c.roll(jaw + (0, up, 0), .1, .02, .06)
    c.beads([(.42, 3.4, 4.0), (.42, 2, 4.1), (.42, 0, 4.0), (.42, -2, 3.7), (.42, -3.6, 3.7)], .7, .74, .42)                      # neck ring


def clay(plain: bool = False) -> Clay:
    c = Clay()
    _masses(c)
    _face(c)
    _folds(c)
    for s in (1, -1):
        _ear(c, s)
    _flank(c)
    if not plain:
        _trims(c)
    a, u, _ = np.moveaxis(c.p, -1, 0)                                                    # its foot stands .45 lower than the rail: no edge on the wrist
    c.f = _smax(c.f, (HEEL - (a - LOW[0]) - (u - WRIST)) / 2 ** .5, .3)
    c.f = np.maximum(c.f, -(c.p[..., 2] + HALF_W + .15))                                 # it meets its twin in one plane
    return c


@lru_cache(2)
def head(plain: bool = False) -> m3d.Manifold:
    """One head in its own frame; the other side of the bangle takes it mirrored in q. Its chance crevices, between a bead
    and the next form, are closed here once (0.03 mm3) and not in each of the eight on the bangle."""
    c = clay(plain)
    if plain:
        return c.solid()
    c.round_valleys(VALLEY)
    solid = c.solid()
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=1, bangle=True)
    return crevices.close_solid(solid, [], order, .19)[0]


def web() -> m3d.Manifold:
    """What fills the crevice where two heads lean on each other: the outline there, a little smaller, laid across."""
    side = head(True).transform(np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, HALF_W]], float)).slice(WEB)
    side = side.offset(-.06, m3d.JoinType.Round, 2., 32)
    return m3d.Manifold.extrude(side, WEB + .1).translate((0, 0, -HALF_W - .1)) + sill()


@lru_cache(1)
def sill() -> m3d.Manifold:
    """At the wrist a bar between the two feet, no lower than they are, and a block where it would leave a crevice under a
    knuckle. Both reach into the feet: ending on their skins they left feathers of 0.04. The hollow leaves it standing."""
    side = head(True).transform(np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, HALF_W]], float)).slice(WEB)
    foot = side.offset(-.06, m3d.JoinType.Round, 2., 32) ^ m3d.CrossSection.square((7.6, 1.3)).translate((-.6, -4.3))
    bar = foot
    for up in np.linspace(.1, SILL_UP, 6):                    # the skins part only 0.35 above the foot: higher, in the crevice
        bar += foot.translate((0, up))
    block = m3d.CrossSection([[(3.9, -3.3), (6.1, -3.3), (6.1, -2.9), (5.2, -2.5), (3.9, -2.5)]])
    return (m3d.Manifold.extrude(bar, WEB + .4) + m3d.Manifold.extrude(block, WEB + 1.3)).translate((0, 0, -HALF_W - .1))


@lru_cache(4)
def cavity(full: float, thin: float, floor: float = .7) -> m3d.Manifold:
    """The hollow of a head: its skin `full` further in, running out to `thin` past THIN_FROM, open behind to the rail and below to the wrist, and open to its
    twin's hollow: two walls back to back would be one lump."""
    c = clay(plain=True)
    inside = c.f < 0
    pad, ring = round(2.4 / STEP), round(.48 / STEP)
    behind, waist = inside[ring].copy(), round((-.2 - LOW[1]) / STEP)
    behind[:waist] |= inside[round((1.6 - LOW[0]) / STEP), :waist]                        # the waist of the foot has no wall across
    inside = np.concatenate([np.repeat(behind[None], pad + round(1.1 / STEP), 0), inside[ring + round(1.1 / STEP):]])
    inside[pad:pad + round(1.1 / STEP), waist:] = (c.f < 0)[ring:ring + round(1.1 / STEP), waist:]
    low, twin = round((-3.0 - LOW[1]) / STEP), round((WEB - HALF_W - LOW[2]) / STEP)
    inside[:, :low] = inside[:, low:low + 1]                                              # below it is open
    inside[:, :, :twin] = inside[:, :, twin:twin + 1]
    deep = distance_transform_edt(np.pad(inside, ((0, 0), (pad, 0), (pad, 0)), 'edge')) * STEP
    run = [np.clip((c.p[..., k] - THIN_FROM[k]) / 1.2, 0, 1) for k in (0, 1)]              # no step: it left notches where it met the rail's hollow
    wall = full + (thin - full) * np.prod([t * t * (3 - 2 * t) for t in run], 0)
    f = wall - deep[pad - ring:, pad:, pad:]
    # at the wrist a floor, and in it the rail's own slot carried on to a round end: one opening with one clean, rounded border
    a, u, q = np.moveaxis(c.p, -1, 0)
    mid, half, end, rim = SLOT
    slot = np.where(a > end - half, np.hypot(a - end + half, q - mid), np.abs(q - mid)) - half
    skin = np.maximum(WRIST, ARCH[1] + np.sqrt(np.maximum(ARCH[2] ** 2 - (a - ARCH[0]) ** 2, 0)))
    low_by = np.clip((skin + rim - u) / rim, 0, 1)
    low = skin + floor + np.maximum(SLOT_LIP[0] - floor, 0) * np.clip(1 - slot / SLOT_LIP[1], 0, 1)
    slot = slot - rim * (1 - np.sqrt(1 - low_by ** 2))
    f = np.minimum(np.maximum(f, low - u), np.where(u < low + .1, slot, 5.))                 # the hollow over the floor, and the slot through it
    f, on = gaussian_filter(f, .12 / STEP), 9
    m = _solid(np.concatenate([np.repeat(f[2:3], on, 0), f[2:]]))         # on through the head's back: ending at it leaves a film
    return m.translate(((2 - on) * STEP, 0, 0)) - sill()
