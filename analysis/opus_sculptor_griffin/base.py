"""Outline pixels of the head with their outward ways, for pulling the mass onto the photos."""
import numpy as np, trimesh
from core import *
from places import *

def edge_px(masks, name, every=9, calm={}):
    out = {}
    for v in 'FRLB':
        c, w = outline(masks, v, every, False); c = nd.gaussian_filter1d(c, calm.get(v, .01), axis=0, mode='wrap'); t = unit(np.roll(c, -2, 0)-np.roll(c, 2, 0)); way = np.stack([t[:,1], -t[:,0]], 1)
        m = nd.gaussian_filter(masks[v].astype(float), 4); q = c+way*8; inside = m[np.clip(q[:,1].astype(int), 0, m.shape[0]-1), np.clip(q[:,0].astype(int), 0, m.shape[1]-1)] > .5
        way[inside] *= -1; k = w == name if name else np.ones(len(w), bool); out[v] = (c[k], way[k])
    return out
def over_px():
    q = dense(OVER['F'], 120); t = unit(np.gradient(q, axis=0)); way = np.stack([t[:,1], -t[:,0]], 1); way[way[:,1] > 0] *= -1
    return dict(F=(q, way, lambda v: (v[:,1] > 3) & (v[:,1] < 7) & (v[:,0] > -3) & (np.abs(v[:,2]) < 7)))
def store(D, n, v, f): trimesh.Trimesh(v, f, process=False).export(f'{D}/{n}.ply')
