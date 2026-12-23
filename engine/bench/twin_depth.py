"""Depth from one photo of a piece that repeats itself: mirror twins, or equal parts round an axis.

    got = solve(cam, marks, mirror=True)      # marks: (n, 2, 2): the photo's px of a place and of its mirror twin
    got = solve(cam, marks, turns=6)          # marks: (n, 6, 2): a place on each of 6 repeats, in turn; NaN = not seen
    got.points   # (n, copies, 3) mm: the camera's piece axes, the marked places' middle at the origin
    got.error_mm # (n, copies): one standard deviation, from the click error

A twin is the same place seen by a second camera: the reflected one (François, Medioni, Waupotitsch, "Mirror symmetry
⇒ 2-view stereo geometry", Image and Vision Computing 21(2), 2003; repeats round an axis are the same with turned
cameras). So the depth comes from how far off the mirror plane (off the axis) the photo was taken: `angle_deg`. The lens
must be known (cam.focal: flat_camera.lens_from_photo); through an unknown one the depth is not told at all.

Refused: a predicted error over max_error_mm (seen too straight on), and clicks that the symmetry cannot explain within
tol_mm (not symmetric, or a wrong twin). What it CANNOT see: an asymmetry that moves a twin along the line it is seen on
anyway (in a left-right photo, sideways more than up and down) reads as another depth, in silence. Mark more pairs than
needed, and compare.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

from .camera import Camera

TOL_MM = 0.3            # clicks missed by more than this once the symmetry is fitted: not that symmetric
MAX_ERROR_MM = 0.5      # the typical point's stated error above this: the photo does not tell the depth
FACE_DEG = 3.0          # how well a face's tilt is read off a round stone (flat_camera.TOLD_TILT_PCT's clicks)
STARTS = 80             # axis directions tried for repeats


@dataclass(frozen=True)
class Depths:
    points: np.ndarray       # (n, copies, 3) mm
    error_mm: np.ndarray     # (n, copies)
    normal: np.ndarray       # the mirror plane's normal, or the axis
    angle_deg: float         # line of sight off the mirror plane, or off the axis
    rms_mm: float            # how far the clicks are missed


def _moves(normal: np.ndarray, through: np.ndarray, turns: int | None) -> list[tuple[np.ndarray, np.ndarray]]:
    """(R, t) per copy: copy j of the place X is R X + t."""
    if turns is None:
        r = np.eye(3) - 2 * np.outer(normal, normal)
        return [(np.eye(3), np.zeros(3)), (r, through - r @ through)]
    k = np.array([[0, -normal[2], normal[1]], [normal[2], 0, -normal[0]], [-normal[1], normal[0], 0]])
    out = []
    for j in range(turns):
        a = 2 * np.pi * j / turns
        r = np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k
        out.append((r, through - r @ through))
    return out


def _triangulate(rays: np.ndarray, seen: np.ndarray, moves) -> np.ndarray:
    """Each place from its copies' rays: the X whose copies lie nearest them."""
    out = []
    for place, has in zip(rays, seen):
        a, b = [], []
        for d, (r, t), h in zip(place, moves, has):
            if h:
                off = np.eye(3) - np.outer(d, d)
                a.append(off @ r)
                b.append(-off @ t)
        out.append(np.linalg.lstsq(np.vstack(a), np.concatenate(b), rcond=None)[0])
    return np.array(out)


def solve(cam: Camera, marks, *, mirror: bool = False, turns: int | None = None, click_px: float = 1.5, known=None,
          face: bool = False, tol_mm: float = TOL_MM, max_error_mm: float = MAX_ERROR_MM) -> Depths:
    """See the module. marks: (places, copies, 2) px. known: ((place, copy), (place, copy), mm), a length that sets the
    scale; without it the marks' middle is taken to lie cam.dist from the lens.
    face: cam's +Z is the piece's face, read from something known (flat_camera.camera_from_stone, camera_from_length with
    tilt_deg): the mirror plane contains it (the axis runs along it) to within FACE_DEG. Far better depth."""
    px = np.asarray(marks, float)
    if mirror == (turns is not None):
        raise ValueError('say which symmetry: mirror=True, or turns=the number of repeats round the axis')
    copies = 2 if mirror else int(turns)
    if px.ndim != 3 or px.shape[1:] != (copies, 2) or copies < 2:
        raise ValueError(f'marks must be (places, {copies}, 2) pixels, NaN where a copy is not seen')
    seen = np.isfinite(px).all(2)
    px, seen = px[seen.sum(1) >= 2], seen[seen.sum(1) >= 2]
    if len(px) != len(np.asarray(marks)):
        raise ValueError('every place must be marked on 2 copies or more: leave the others out')
    if mirror and len(px) < 2:
        raise ValueError('mark 2 pairs or more (6 or more, spread apart, tell the depth far better)')
    if not (mirror or seen.sum() * 2 >= len(px) * 3 + 6):
        raise ValueError('too few marks for the places and the axis: mark more repeats')
    centre = np.array([cam.cx, cam.cy])
    front = cam.rot[:, 2]                                                       # the piece's +Z in camera space
    d = np.concatenate([(np.nan_to_num(px) - centre) * (1, -1) / cam.focal, -np.ones((*px.shape[:2], 1))], 2)
    rays = d / np.linalg.norm(d, axis=2, keepdims=True)
    middle = rays[seen].mean(0)
    middle = middle / -middle[2] * cam.dist                                     # where the piece is taken to stand

    def proj(x):
        return centre + cam.focal * x[..., :2] * (1, -1) / -x[..., 2:]

    def residual(q):
        normal = q[:3] / np.linalg.norm(q[:3])
        through, places = q[3:6], q[6:].reshape(-1, 3)
        moves = _moves(normal, through, turns)
        x = np.stack([places @ r.T + t for r, t in moves], 1)
        at = x[seen].mean(0)
        # the clicks, then what the photo leaves free: the scale, the normal's length, the point's place on the plane/axis
        gauge = [(at[2] + cam.dist) / 0.01, (np.linalg.norm(q[:3]) - 1) * 100]
        gauge += list(np.cross(normal, through - at) / 0.01) if turns is None else [normal @ (through - at) / 0.01]
        if face:        # the face's direction lies in the mirror plane, or is the axis
            held = [normal @ front] if turns is None else list(np.cross(normal, front))
            gauge += [v / np.sin(np.radians(FACE_DEG)) for v in held]
        return np.concatenate([((proj(x) - np.nan_to_num(px)) / click_px)[seen].ravel(), gauge])

    starts = []
    if mirror:
        both = np.cross(rays[:, 0], rays[:, 1])                                 # lens, place and twin lie in one plane
        seen_by = np.linalg.svd(both)[2][-1]
        if face:
            seen_by = seen_by - (seen_by @ front) * front
        side = np.cross(seen_by, front)                                         # the out-of-line part is the weakest
        for lean in (0, -10, 10, -25, 25, -45, 45):                             # so it is started from several turns
            normal = np.cos(np.radians(lean)) * seen_by + np.sin(np.radians(lean)) * side / max(np.linalg.norm(side), 1e-9)
            normal /= np.linalg.norm(normal)
            through = []
            for a, b in rays:                                                   # the plane n.x = h, per pair
                u, v, _ = np.linalg.svd(np.column_stack([-a, b, -normal]))[2][-1]
                h = normal @ (u * a + v * b) / 2
                through.append(u / h * a[2] if h else 0.0)                      # the place's z where h = 1
            z = float(np.median(through))
            if z:
                starts.append((normal, normal * cam.dist / -z))                 # h signed so that z comes out -dist
    else:
        k = np.arange(STARTS) + 0.5
        z, a = 1 - 2 * k / STARTS, np.pi * (1 + 5 ** 0.5) * k                   # spread evenly over the sphere
        starts = [(n, middle) for n in np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)]

    def first(start):
        return np.concatenate([start[0], start[1], _triangulate(rays, seen, _moves(*start, turns)).ravel()])

    guesses = sorted((first(s) for s in starts), key=lambda q: np.sum(residual(q) ** 2))[:6]
    fits = [least_squares(residual, q, x_scale='jac', max_nfev=200) for q in guesses]

    def possible(q):
        """Every copy in front of the lens, and the whole no larger than its distance from it."""
        n = q[:3] / np.linalg.norm(q[:3])
        x = np.stack([q[6:].reshape(-1, 3) @ r.T + t for r, t in _moves(n, q[3:6], turns)], 1)[seen]
        return x[:, 2].max() < 0 and np.ptp(x, axis=0).max() < cam.dist

    fits = [f for f in fits if possible(f.x)]
    if not fits:
        raise ValueError('seen too straight on to tell the depth: no piece in front of the lens explains these clicks; '
                         'use a photo taken more from the side, and check the twins')
    best = min(fits, key=lambda r: r.cost)
    q = best.x
    normal = q[:3] / np.linalg.norm(q[:3])
    through, places = q[3:6], q[6:].reshape(-1, 3)
    moves = _moves(normal, through, turns)
    x = np.stack([places @ r.T + t for r, t in moves], 1)

    missed = np.linalg.norm(proj(x) - np.nan_to_num(px), axis=2)[seen]
    at = x[seen].mean(0)
    rms_mm = float(np.sqrt(np.mean(missed ** 2)) * -at[2] / cam.focal)
    sight = at / np.linalg.norm(at)
    off = abs(normal @ (through - 0)) if mirror else 0.0
    angle = float(np.degrees(np.arcsin(min(1.0, off / np.linalg.norm(at))) if mirror else
                             np.arccos(min(1.0, abs(normal @ sight)))))

    # the error of each place: the clicks' through the fit (first order), the whole's place aside
    _, sing, vt = np.linalg.svd(best.jac, full_matrices=False)
    cov = (vt.T / np.maximum(sing, sing[0] * 1e-9) ** 2) @ vt
    dof = max(1, 2 * int(seen.sum()) - len(places) * 3 - 3)
    cov *= max(1.0, float(np.sum(residual(q)[:2 * int(seen.sum())] ** 2)) / dof)
    jac_x = np.empty((x.size, len(q)))
    for i in range(len(q)):
        dq = np.zeros(len(q))
        dq[i] = 1e-6
        n2 = (q + dq)[:3] / np.linalg.norm((q + dq)[:3])
        x2 = np.stack([(q + dq)[6:].reshape(-1, 3) @ r.T + t for r, t in _moves(n2, (q + dq)[3:6], turns)], 1)
        jac_x[:, i] = (x2 - x).ravel() / 1e-6
    error = np.sqrt(np.maximum(0, np.einsum('ij,jk,ik->i', jac_x, cov, jac_x))).reshape(-1, 3)
    error = np.linalg.norm(error, axis=1).reshape(x.shape[:2])

    if rms_mm > tol_mm:
        raise ValueError(f'not symmetric to {tol_mm} mm: the clicks are missed by {rms_mm:.2f} mm once the symmetry is '
                         'fitted; check the twins, their order and the number of repeats')
    typical = float(np.median(error[seen]))
    if not typical <= max_error_mm:
        raise ValueError(f'seen too straight on to tell the depth: {angle:.0f} deg off the '
                         f'{"mirror plane" if mirror else "axis"}, stated error {typical:.2f} mm (limit {max_error_mm}); '
                         'use a photo taken more from the side, or mark more places')
    points = x
    if known:
        (i, a), (j, b), mm = known
        k = mm / np.linalg.norm(x[i, a] - x[j, b])
        points, error, rms_mm, at = x * k, error * k, rms_mm * k, at * k
    return Depths((points - at) @ cam.rot, error, normal @ cam.rot, angle, rms_mm)
