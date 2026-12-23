"""The bodies: plain masses pulled onto the traced lines and the outlines.

    base.py <folder with masks.npz> [core|ears]        # writes <folder>/core.ply, earR.ply, earL.ply; about a minute"""
import sys, time, numpy as np, trimesh
from core import *
from places import *
from loft import loft
from skin import *

def edge_px(masks, name, every=9, calm={}):
    out = {}
    for v in 'FRLB':
        c, w = outline(masks, v, every, False); c = nd.gaussian_filter1d(c, calm.get(v, .01), axis=0, mode='wrap'); t = unit(np.roll(c, -2, 0)-np.roll(c, 2, 0)); way = np.stack([t[:,1], -t[:,0]], 1)
        m = nd.gaussian_filter(masks[v].astype(float), 4); q = c+way*8; inside = m[np.clip(q[:,1].astype(int), 0, m.shape[0]-1), np.clip(q[:,0].astype(int), 0, m.shape[1]-1)] > .5
        way[inside] *= -1; k = w == name; out[v] = (c[k], way[k])
    return out
def over_px():
    q = dense(OVER['F'], 120); t = unit(np.gradient(q, axis=0)); way = np.stack([t[:,1], -t[:,0]], 1); way[way[:,1] > 0] *= -1
    return dict(F=(q, way, lambda v: (v[:,1] > 3) & (v[:,1] < 7) & (v[:,0] > -3) & (np.abs(v[:,2]) < 7)))
def capsules(parts, lo, hi, step, k=1.2):
    """Soft union of tapered rods ((a, b, ra, rb), ..)."""
    X = grid(step, lo, hi); out = None
    for a, b, ra, rb in parts:
        a, b = np.array(a, float), np.array(b, float); t = np.clip(((X-a)@(b-a))/((b-a)@(b-a)), 0, 1)
        d = np.linalg.norm(X-a-t[..., None]*(b-a), axis=-1)-(ra+t*(rb-ra))
        if out is None: out = d
        else: h = np.clip(k-np.abs(out-d), 0, None)/k; out = np.minimum(out, d)-h*h*k/4
    return Field(out.astype(np.float32), step, lo)
def grow(name, F, P, masks, sizes, bends, over=None):
    e = edge_px(masks, name); v, f = mesh_of(F, sizes); w = np.ones(len(P))
    print(name, len(v), 'plain', misses(v, f, P, e, C))
    for lv, (bend, turns, gap) in enumerate(bends):
        if gap < 0: v, f = split(v, f); gap = -gap
        k = thin(P, gap); v = pull(v, f, P[k], w[k], e, C, bend, turns, over=over); v = even(v, f, 3)
        print('  bend', bend, len(v), misses(v, f, P, e, C), flush=True)
    return v, f
def store(D, n, v, f): trimesh.Trimesh(v, f, process=False).export(f'{D}/{n}.ply')
if __name__ == '__main__':
    t = time.time(); D = sys.argv[1]; what = sys.argv[2] if len(sys.argv) > 2 else 'core ears'
    masks = np.load(f'{D}/masks.npz'); masks = {v: masks[v] for v in 'FRLB'}; plain = loft(.2); L = {n: p for n, (k, p) in lines(body=plain).items()}
    if 'core' in what:
        P = np.concatenate([p for n, p in L.items() if not n.startswith('ear ')])
        store(D, 'core', *grow('core', plain, P, masks, .6, [(300, 4, .6), (30, 4, .4), (4, 4, .3), (1.5, 3, -.2), (.4, 3, .15)], over_px())); print(round(time.time()-t))
    for s, z in (('R', 1), ('L', -1)):
        if 'ears' not in what: break
        P = np.concatenate([L[f'ear {s} outer rim'], L[f'ear {s} inner rim']]); lo, hi = np.array([-13., 1., 3. if z > 0 else -12.5]), np.array([4., 11., 12.5 if z > 0 else -3.])
        E = capsules([((-.2, 6.3, z*5.6), (-4., 5.6, z*6.8), 1.2, 2.0), ((-4., 5.6, z*6.8), (-8., 4.8, z*7.6), 2.0, 1.8), ((-8., 4.8, z*7.6), (-11., 3.8, z*6.), 1.8, 1.0)], lo, hi, .15)
        store(D, 'ear'+s, *grow(f'ear {s}', E, P, masks, .3, [(30, 4, .4), (3, 4, .3), (.5, 4, .2)])); print('ear', s, round(time.time()-t))
