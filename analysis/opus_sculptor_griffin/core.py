"""Fields on a grid (mm, negative inside) and small helpers."""
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree

LO, HI = np.array([-21., -11.5, -12.]), np.array([10.5, 12.5, 12.])

def unit(v): return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

def thin(P, gap):
    """At least `gap` between places; earlier ones win."""
    t = cKDTree(P); keep = np.ones(len(P), bool)
    for i in range(len(P)):
        if keep[i]:
            for j in t.query_ball_point(P[i], gap):
                if j > i: keep[j] = False
    return keep

class Field:
    """Distance-like field on a grid."""
    def __init__(s, f, step, lo=LO): s.f, s.step, s.lo = f, step, np.asarray(lo, float)
    def __call__(s, p, order=1):
        q = (np.asarray(p, float)-s.lo)/s.step
        return nd.map_coordinates(s.f, np.moveaxis(q, -1, 0), order=order, mode='nearest')
    def normal(s, p, e=None):
        e = e or s.step; p = np.asarray(p, float)
        return unit(np.stack([s(p+d)-s(p-d) for d in np.eye(3)*e], -1))
    def points(s): return s.lo + np.stack(np.meshgrid(*[np.arange(n) for n in s.f.shape], indexing='ij'), -1)*s.step

def grid(step, lo=LO, hi=HI):
    n = np.ceil((np.asarray(hi)-lo)/step).astype(int)+1
    return np.asarray(lo) + np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing='ij'), -1)*step

