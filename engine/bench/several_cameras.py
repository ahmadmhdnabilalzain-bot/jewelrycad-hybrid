"""How well each camera of several photos is held. A small miss on the marks does not say: marks that lie on one side of a
photo leave its camera free to turn (the sculptor's griffin: 0.1 mm median miss, side cameras 11 degrees wrong). Fit with
some marks kept out, then

    refused, open_lines = several_cameras.check(cameras, marks, held)

cameras: {photo: anything with project(points mm) -> (pixels, nearness)}. marks: {name: {photo: (u, v)}}. held: the names
kept out of the fit. Mark points seen from both sides. Pass hard points only: the edge of a round form is another
place in each photo, and two such marks refused the griffin's right fit.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

CLICK_PX = 1.5          # how well a click lands, at least
MISS_SHARE = .015       # of the marks' span: a mark missed by more says the cameras are wrong
SHARED = 6              # marks each camera needs that another photo sees too
SLACK_DEG = 3.0         # a camera that 2 sigma of click noise turns further than this is not held


def _points(cameras, marks) -> dict:
    """Each mark's place where its own pixels are missed least."""
    return {n: least_squares(lambda p, seen=seen: np.concatenate(
        [cameras[v].project(p[None])[0][0] - px for v, px in seen.items()]), np.zeros(3)).x for n, seen in marks.items()}


def _px_per_mm(camera, p) -> float:
    at = camera.project(np.vstack([p, p + np.eye(3)]))[0]
    return float(np.linalg.norm(at[1:] - at[0], axis=1).max())


def _slack(cameras, marks, points, sigma) -> tuple[dict, str, float]:
    """({camera: degrees}, mark, mm): 2 sigma of each camera's turn and of the worst placed mark, the first camera held still."""
    names, free = list(points), list(cameras)[1:]
    start = np.array([points[n] for n in names])
    mid = start.mean(0)

    def size(p):
        return np.median(np.linalg.norm(p - p.mean(0), axis=1))

    def miss(x):
        turns, p = x[:6 * len(free)].reshape(-1, 6), start + x[6 * len(free):].reshape(-1, 3)
        moved = {v: mid + (p - mid) @ Rotation.from_rotvec(t[:3]).as_matrix().T + t[3:] for v, t in zip(free, turns)}
        out = [(cameras[v].project(moved.get(v, p)[i:i + 1])[0][0] - px) / sigma[v]
               for i, n in enumerate(names) for v, px in marks[n].items()]
        return np.r_[np.ravel(out), (size(p) - size(start)) / .01]           # the photos give no scale

    jac = least_squares(miss, np.zeros(6 * len(free) + 3 * len(names)), max_nfev=1).jac
    cov = np.linalg.pinv(jac.T @ jac)
    spread = lambda at: float(2 * np.sqrt(max(np.linalg.eigvalsh(cov[at:at + 3, at:at + 3]).max(), 0)))
    turn = {v: np.degrees(spread(6 * i)) for i, v in enumerate(free)}
    mm, worst = max((spread(6 * len(free) + 3 * i), n) for i, n in enumerate(names))
    return turn, worst, mm


def check(cameras: dict, marks: dict, held) -> tuple[list[str], list[str]]:
    """(refused, open lines). See the module."""
    if unknown := sorted({v for seen in marks.values() for v in seen} - set(cameras)):
        raise ValueError(f'marks are seen in photos with no camera: {unknown}')
    if missing := sorted(set(held) - set(marks)):
        raise ValueError(f'held marks are not among the marks: {missing}')
    both = {n: seen for n, seen in marks.items() if len(seen) > 1}
    if len(both) < SHARED:
        raise ValueError(f'{len(both)} marks are seen in two photos or more, {SHARED} are needed')
    points = _points(cameras, both)
    names = list(both)
    # the marks' size in mm, read off each photo's own pixels: a point that the cameras throw far away cannot widen it
    across = []
    for v, camera in cameras.items():
        seen = [(points[n], d[v]) for n, d in both.items() if v in d]
        if len(seen) > 1:
            px = np.array([q for _, q in seen], float)
            across.append(np.linalg.norm(px[:, None] - px[None], axis=2).max()
                          / np.median([_px_per_mm(camera, p) for p, _ in seen]))
    span = float(max(across))
    refused, told, sq = [], [], {v: [] for v in cameras}
    for n in names:
        off = {v: float(np.linalg.norm(cameras[v].project(points[n][None])[0][0] - px)) for v, px in both[n].items()}
        for v, d in off.items():
            sq[v].append(d * d)
        mm = max(d / _px_per_mm(cameras[v], points[n]) for v, d in off.items())
        if mm > MISS_SHARE * span:
            kept = ', which was kept out of the fit,' if n in held else ''
            refused.append(f"mark '{n}'{kept} is missed by {mm:.2f} mm ({MISS_SHARE * span:.2f} allowed): the cameras are "
                           'wrong, or that mark is')
    for v in cameras:
        shared = len(sq[v])
        if shared < SHARED:
            told.append(f'OPEN: camera {v} shares {shared} marks with the other photos, {SHARED} are needed')
    if not set(held) & set(names):
        told.append('OPEN: no mark was kept out of the fit, so nothing tests these cameras')
    sigma = {v: max(np.sqrt(np.mean(s)) if s else 0.0, CLICK_PX) for v, s in sq.items()}
    turn, worst, mm = _slack(cameras, both, points, sigma)
    for v, deg in turn.items():
        if deg > SLACK_DEG:
            told.append(f'OPEN: camera {v} is held only to {deg:.1f} degrees')
    if mm > MISS_SHARE * span:
        told.append(f"OPEN: mark '{worst}' is held only to {mm:.2f} mm of depth")
    return refused, told
