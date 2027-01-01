"""Thin stretches of a written casting that wax can break at, against the floors of printed and injected wax.

    PYTHONPATH=engine uv run --no-sync python handover/night/wax_floors.py piece.stl

A tool, not a check: nothing in sign_off calls it, and it refuses nothing (1 to 30 minutes a piece). Its table of the
stored pieces and the source rows are in wax_floors.md beside it. "held 0" means only that no sample of floor thickness
lies within 0.3 mm of the patch: it is NOT proof that the stretch is loose.
"""
from __future__ import annotations

import sys

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import castability as C

C.through.__defaults__ = (-0.9, 2_000, None)          # smaller batches: the large pieces ran out of 15 GB


def holders(F, idx, floor):
    """The thicker metal the patch runs into: groups of samples at least `floor` thick beside it."""
    P=F['P']; some=idx[::max(1,len(idx)//3000)]
    hit=np.zeros(len(P),bool)
    for a in range(0,len(some),500):
        for x in F['tree'].query_ball_point(P[some[a:a+500]], 0.3): hit[x]=True
    n=np.flatnonzero(hit)
    n=n[F['T'][n]>=floor]
    if not len(n): return []
    n=n[::max(1,len(n)//6000)]
    pairs=cKDTree(P[n]).query_pairs(0.45, output_type='ndarray')
    lab=connected_components(coo_matrix((np.ones(len(pairs)),(pairs[:,0],pairs[:,1])),shape=(len(n),len(n))),directed=False)[1]
    return [P[n[lab==k]] for k in range(lab.max()+1) if (lab==k).sum()>=4]

def places(bodies, F, floor):
    out=[]
    for p in C._face_patches(bodies, F, floor, 0.5, [(0.0, 20.0)])[0]:
        idx=p['idx']; Q=F['P'][idx]; u=Q-Q.mean(0)
        axes=np.linalg.svd(u,full_matrices=False)[2]
        ext=[float(np.ptp(u@a)) for a in axes]
        held=holders(F, idx, floor)
        if len(held)>=2:
            c=[h.mean(0) for h in held]; span=max(float(np.linalg.norm(a-b)) for a in c for b in c)
        elif held:
            span=float(cKDTree(held[0]).query(Q)[0].max())
        else: span=ext[0]
        kind='wire' if ext[1] < 2.5*p['mm'] else 'wall'
        out.append({'mm':round(p['mm'],2),'len':round(span,1),'held':len(held),'kind':kind,'width':round(ext[1],1),'at':np.round(C.patch_place({'P':F['P'],'T':F['T']},idx,p['mm']),1).tolist()})
    one=[]                                  # a wall's two faces are one place
    for r in sorted(out, key=lambda r: -r['len']):
        if not any(np.linalg.norm(np.subtract(r['at'],o['at'])) <= r['mm']+0.3 and abs(r['len']-o['len'])<=0.25*o['len']+0.3 for o in one):
            one.append(r)
    return one

def breaks(r):
    """The floor the rows give this place, by route; None where it stands above it."""
    wire=r['kind']=='wire'
    printed = 0.8 if (not wire or r['held']>=2) else 1.0
    injected = 0.8 if wire else 1.0
    return {'printed': r['mm']<printed, 'injected': r['mm']<injected}

def read(path) -> list[dict]:
    """Every place under a floor that is at least twice as long as it is thick (a stub is no place), longest for its
    thickness first."""
    m = trimesh.load(path)
    _, bodies, _ = C._read_solid(np.asarray(m.triangles), 1.0, None, False, False)
    F = C.thickness_field(bodies)
    rows = places(bodies, F, 1.0)
    for r in rows:
        r.update(breaks(r))
    rows = [r for r in rows if r['len'] >= 2 * r['mm'] and (r['printed'] or r['injected'])]
    return sorted(rows, key=lambda r: -r['len'] / max(r['mm'], 0.05))


if __name__ == '__main__':
    for row in read(sys.argv[1]):
        print(row)
