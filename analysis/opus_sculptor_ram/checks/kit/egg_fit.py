"""An egg (ellipsoid) from the outlines of several photos: every sight line along the outline must just touch it. Least squares, seconds.
egg_fit.fit({'L': crop px, ...}, start middle, start half axes, tilt): middle, half axes, rotation (columns), miss in mm per view."""
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
import cams
from traces import full

C = cams.load()


def touch(ray, m, half, R):
    e, d = ray
    a, b = (e - m) @ R / half, d @ R / half
    t = -(a * b).sum(-1) / (b * b).sum(-1)
    return (np.linalg.norm(a + b * t[:, None], axis=1) - 1) * np.mean(half)


def fit(px, m, half, turn=(0, 0, 0), round_=False):
    rays = {v: C[v].ray(full(v, q)) for v, q in px.items()}
    w = {v: 1 / np.sqrt(len(q)) for v, q in px.items()}
    un = lambda x: (x[:3], np.exp(x[3:6]) if not round_ else np.full(3, np.exp(x[3])), Rotation.from_rotvec(x[6:]).as_matrix())
    f = least_squares(lambda x: np.concatenate([touch(rays[v], *un(x)) * w[v] for v in px]), np.r_[m, np.log(half), turn], loss='soft_l1', f_scale=.02)
    m, half, R = un(f.x)
    return m, half, R, {v: round(float(np.sqrt(np.mean(touch(rays[v], m, half, R) ** 2))), 3) for v in px}
