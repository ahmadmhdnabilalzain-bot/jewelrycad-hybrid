"""One photo's camera for a chain or bracelet that does not lie flat: one lens, and a pose for every link.

    fit = fit_links(size_px, [Link(points, pins, pixels), ...], length_mm=180, count=18, focal_px=lens_from_photo(photo))
    Piece(..., camera=fit.camera, poses=fit.poses)

Each link is a shape that is known: `points` on it (4 or more, in its casting's own coordinates, not all in one
plane) and the two `pins` where it meets the link before and after, with `pixels` where those points are in the photo.
Links are given in their order along the chain. All poses are solved together, and neighbours must meet at their pins.

The photo gives no scale by itself. It comes from the order (length_mm over count links) or from one known stone, never
from a guess. Read `joint_mm` and `link_mm`: above LIMIT_MM the fit is refused. `unsure` names the links whose lean
could be read the other way at nearly the same cost: LOOK at those over the photo.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from .camera import Camera

LIMIT_MM = 0.5           # a joint left open, or a link's clicks missed, by more than this: refused
CLICK_PX = 1.5           # how well a click lands
JOINT_MM = 0.2           # how well two links' pins are held together against the clicks
LONG_LENS_MM = 2000.0    # without lens data the photo is read as taken from this far (as camera.facing does)
NEAR_COST = 4.0          # a second reading of a link within this much cost (two clicks' worth of sigma) is as good
ASK_PCT = 5.0            # two stated sizes further apart than this are a question to the customer
NO_LENS_PCT = 3.0        # without lens data: pins of synthetic 90 mm chains came out up to 2.8 % of the length off
FLAT = 0.1               # points spread less than this share off their plane do not tell which way a link leans
OTHER_DEG = 15.0         # turned this far from the chosen one, it is another reading


@dataclass(frozen=True)
class Link:
    points: np.ndarray       # n x 3, on the link, in its own coordinates (any unit, one for all links)
    pins: np.ndarray         # 2 x 3, where it meets the link before and the link after
    pixels: np.ndarray       # n x 2, the points in the photo


@dataclass(frozen=True)
class LinkFit:
    camera: Camera           # the one lens
    poses: tuple             # per link, 4x4: its coordinates into the camera's (Piece.poses)
    joint_mm: tuple          # per joint, how far the two pins are left apart
    link_mm: tuple           # per link, the clicks' root mean square miss at the link's depth
    unsure: tuple            # links (counted from 1) whose lean the photo does not tell
    mm_per_unit: float
    questions: tuple         # what to ask the customer: two stated sizes that are over ASK_PCT apart


def _asked(links, length_mm, count, stone, unit: float) -> tuple[tuple, float | None]:
    """(questions, the worst disagreement in % or None where nothing bears the order out). The photo has no scale of its
    own: what can be held against the order is the links as drawn (their units are mm) and a stone of stated size."""
    if not (length_mm and count):
        return (), None
    pitch = float(np.mean([np.linalg.norm(l.pins[1] - l.pins[0]) for l in links]))
    found = [(abs(count * pitch / length_mm - 1),
              f'the order says {length_mm:g} mm in {count} links, the links as drawn make {count * pitch:.1f} mm')]
    if stone:
        found.append((abs(stone[1] / stone[0] / unit - 1),
                      f'the stone is stated as {stone[1]:g} mm and comes to {stone[0] * unit:.2f} mm by the ordered length'))
    if len(links) > count:
        found.append((len(links) * pitch / length_mm - 1,
                      f'{len(links)} links are seen and the ordered length of {length_mm:g} mm holds {count}'))
    questions = tuple(f'ask the customer: {said} ({100 * off:.0f} % apart)' for off, said in found if 100 * off > ASK_PCT)
    return questions, 100 * max(off for off, _ in found)


def _read(links, length_mm, count, stone) -> tuple[list[Link], float]:
    """The links as arrays, checked, and the mm that one unit of them is."""
    out = []
    for i, link in enumerate(links, 1):
        p, pins, px = (np.asarray(v, float) for v in (link.points, link.pins, link.pixels))
        if p.ndim != 2 or p.shape[1:] != (3,) or len(p) < 4 or px.shape != (len(p), 2):
            raise ValueError(f'link {i}: give 4 or more points (x, y, z) and one clicked pixel for each')
        if pins.shape != (2, 3) or not np.linalg.norm(pins[1] - pins[0]) > 0:
            raise ValueError(f'link {i}: give its two pins, apart from each other')
        spread = np.linalg.svd(p - p.mean(0), compute_uv=False)
        if spread[2] < FLAT * spread[0]:
            raise ValueError(f'link {i}: its points lie in one plane, and its lean then reads either way: click one off '
                             'it too (its raised middle, the far edge of its wire). A piece that lies flat as a whole is '
                             'read with flat_camera.camera_from_length instead')
        out.append(Link(p, pins, px))
    if len(out) < 2:
        raise ValueError('give 2 or more links; one flat piece is read with bench.flat_camera')
    if length_mm and count:
        return out, length_mm / count / float(np.mean([np.linalg.norm(l.pins[1] - l.pins[0]) for l in out]))
    if stone:
        return out, stone[1] / stone[0]
    raise ValueError('the photo gives no scale: use the order\'s length, never a guess (length_mm and count of its '
                     'links), or one known stone as stone=(its size in the links\' units, its mm)')


def fit_links(size_px, links, *, length_mm: float | None = None, count: int | None = None, stone=None,
              focal_px: float | None = None, closed: bool = False) -> LinkFit:
    """See the module. length_mm, count: the ordered length and how many links make it (not only those seen).
    closed: the last link given also meets the first (a bangle's halves, a fastened bracelet, every link given)."""
    links, unit = _read(links, length_mm, count, stone)
    shapes = [(l.points * unit, l.pins * unit, l.pixels) for l in links]
    centre = np.array(size_px, float) / 2
    meet = [(i, i + 1) for i in range(len(links) - 1)] + ([(len(links) - 1, 0)] if closed else [])
    px_per_mm = float(np.median([np.ptp(px, axis=0).max() / np.ptp(p, axis=0).max() for p, _, px in shapes]))
    focal = float(focal_px or LONG_LENS_MM * px_per_mm)

    def seen(x, p):
        """A link's points in camera space (lens at 0, looking down -z); x: rotation vector and centre."""
        return Rotation.from_rotvec(x[:3]).apply(p) + x[3:]

    def miss(x, shape):
        p, _, px = shape
        q = seen(x, p)
        return ((centre + focal * q[:, :2] * (1, -1) / -q[:, 2:] - px) / CLICK_PX).ravel()

    def readings(shape):
        """The link alone, from every side: [(cost, x)], best first, one per distinct turn."""
        p, _, px = shape
        depth = focal / (np.ptp(px, axis=0).max() / np.ptp(p, axis=0).max())
        u = (px.mean(0) - centre) * (1, -1) / focal
        found = []
        for start in Rotation.create_group('O'):
            at = np.array([*u * depth, -depth]) - start.apply(p.mean(0))
            r = least_squares(miss, [*start.as_rotvec(), *at], args=(shape,), x_scale=[1, 1, 1, 5, 5, depth / 10])
            found.append((2 * r.cost, r.x))
        kept = []
        for cost, x in sorted(found, key=lambda f: f[0]):
            if seen(x, p)[:, 2].max() < 0 and all(_turn(x, y) > OTHER_DEG for _, y in kept):
                kept.append((cost, x))
        if not kept:
            raise ValueError('no pose puts a link in front of the lens: check its points and clicks')
        return kept[:4]

    def together(start):
        def residual(flat):
            x = flat.reshape(-1, 6)
            joints = [(seen(x[a], shapes[a][1])[1] - seen(x[b], shapes[b][1])[0]) / JOINT_MM for a, b in meet]
            return np.concatenate([miss(v, s) for v, s in zip(x, shapes)] + joints)
        r = least_squares(residual, np.concatenate(start), x_scale=np.tile([1, 1, 1, 5, 5, focal / px_per_mm / 10], len(start)))
        return 2 * r.cost, r.x.reshape(-1, 6)

    alone = [readings(s) for s in shapes]
    cost, x = together([a[0][1] for a in alone])
    other_cost = {}                               # link -> cheapest fit with it turned another way
    changed = True
    while changed:                                # a link read the wrong way round shows when its neighbours join it
        changed = False
        for i, options in enumerate(alone):
            for _, y in options:
                if _turn(y, x[i]) <= OTHER_DEG:
                    continue
                trial_cost, trial = together([y if j == i else v for j, v in enumerate(x)])
                if _turn(trial[i], x[i]) <= OTHER_DEG:
                    continue
                if trial_cost < cost - 1e-6:
                    other_cost[i], cost, x, changed = cost, trial_cost, trial, True
                else:
                    other_cost[i] = min(trial_cost, other_cost.get(i, np.inf))

    link_mm = tuple(float(np.sqrt(np.mean(np.sum((miss(v, s) * CLICK_PX).reshape(-1, 2) ** 2, 1))) * -seen(v, s[0])[:, 2].mean()
                          / focal) for v, s in zip(x, shapes))
    joint_mm = tuple(float(np.linalg.norm(seen(x[a], shapes[a][1])[1] - seen(x[b], shapes[b][1])[0])) for a, b in meet)
    worst = int(np.argmax(link_mm))
    if link_mm[worst] > LIMIT_MM:
        raise ValueError(f'link {worst + 1}: its clicks are missed by {link_mm[worst]:.2f} mm (limit {LIMIT_MM}): check '
                         'their order and that the shape given is this link\'s')
    if joint_mm and max(joint_mm) > LIMIT_MM:
        i = int(np.argmax(joint_mm))
        raise ValueError(f'joint between links {meet[i][0] + 1} and {meet[i][1] + 1} is {max(joint_mm):.2f} mm open (limit {LIMIT_MM}): '
                         'check the links\' order, that none is left out, their pins and the ordered length')

    depth = float(np.median([-seen(v, s[0])[:, 2].mean() for v, s in zip(x, shapes)]))
    poses = []
    for v in x:
        pose = np.eye(4)
        pose[:3, :3] = Rotation.from_rotvec(v[:3]).as_matrix() * unit
        pose[:3, 3] = v[3:] + (0, 0, depth)
        poses.append(pose)
    questions, check = _asked(links, length_mm, count, stone, unit)
    pitch = unit * float(np.mean([np.linalg.norm(l.pins[1] - l.pins[0]) for l in links]))
    parts = {'joints open': round(100 * max(joint_mm) / pitch, 2)}
    if not focal_px:
        parts['no lens data'] = NO_LENS_PCT
    band = {'error_from': parts, 'scale_error_pct': round(sum(parts.values()), 2)}
    if check is not None and (questions or stone):
        band['check_pct'] = round(check, 2)
        band['scale_error_pct'] = max(band['scale_error_pct'], band['check_pct'])
    if questions:
        band['question'] = '; '.join(questions)
    camera = Camera(np.eye(3), depth, focal, float(centre[0]), float(centre[1]), int(size_px[0]), int(size_px[1]), band=band)
    unsure = tuple(i + 1 for i, c in sorted(other_cost.items()) if c - cost < NEAR_COST)
    return LinkFit(camera, tuple(poses), joint_mm, link_mm, unsure, unit, questions)


def _turn(x, y) -> float:
    """Degrees between two poses' rotations."""
    return float(np.degrees((Rotation.from_rotvec(x[:3]) * Rotation.from_rotvec(y[:3]).inv()).magnitude()))
