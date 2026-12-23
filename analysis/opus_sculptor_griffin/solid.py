"""Closed mesh -> field on a grid (mm, negative inside)."""
import numpy as np, numba as nb
from core import Field, LO, HI
from scipy import ndimage as nd
from scipy.spatial import cKDTree
@nb.njit(fastmath=True)
def _fill(v, f, lo, h, nx, ny, nz):
    """Crossings of every triangle with the grid's lines along Y; a cell is inside where the signed count is not 0."""
    c = np.zeros((nx, ny, nz), np.int16)
    for t in range(len(f)):
        a, b, d = v[f[t,0]], v[f[t,1]], v[f[t,2]]
        ux, uz, wx, wz = b[0]-a[0], b[2]-a[2], d[0]-a[0], d[2]-a[2]; det = ux*wz-uz*wx
        if abs(det) < 1e-14: continue
        i0 = max(int(np.ceil((min(a[0],b[0],d[0])-lo[0])/h)), 0); i1 = min(int(np.floor((max(a[0],b[0],d[0])-lo[0])/h)), nx-1)
        k0 = max(int(np.ceil((min(a[2],b[2],d[2])-lo[2])/h)), 0); k1 = min(int(np.floor((max(a[2],b[2],d[2])-lo[2])/h)), nz-1)
        for i in range(i0, i1+1):
            for k in range(k0, k1+1):
                px, pz = lo[0]+i*h-a[0], lo[2]+k*h-a[2]; s = (px*wz-pz*wx)/det; r = (ux*pz-uz*px)/det
                if s >= 0 and r >= 0 and s+r < 1:
                    j = int(np.ceil((a[1]+s*(b[1]-a[1])+r*(d[1]-a[1])-lo[1])/h)); j = min(max(j, 0), ny-1); c[i,j,k] += 1 if det > 0 else -1
    for i in range(nx):
        for k in range(nz):
            n = 0
            for j in range(ny): n += c[i,j,k]; c[i,j,k] = n
    return c
def field(v, f, step, lo=LO, hi=HI, band=3.):
    v = np.asarray(v, float); lo = np.asarray(lo, float); jit = np.array([1.3e-5, 2.1e-5, 1.7e-5]); n = np.ceil((np.asarray(hi)-lo)/step).astype(int)+1
    ins = _fill(v+jit, np.asarray(f), lo, step, *n) != 0
    far = nd.distance_transform_edt(ins)*step+nd.distance_transform_edt(~ins)*step; out = np.where(ins, -far, far).astype(np.float32)
    # exact near the skin: distance to the plane of the nearest dense sample
    q = v[f]; fn = np.cross(q[:,1]-q[:,0], q[:,2]-q[:,0]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    vn = np.zeros_like(v); [np.add.at(vn, f[:,k], fn) for k in range(3)]; vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    near = np.argwhere(far < 4.2*step); x = lo+near*step; d, i = cKDTree(v).query(x, k=6, workers=-1); w = 1/(d+.15*step)**3; w /= w.sum(1, keepdims=True)
    s = (((x[:,None]-v[i])*vn[i]).sum(-1)*w).sum(1); s = np.sign(out[tuple(near.T)])*np.clip(np.abs(s), 1e-3, 3*step) if False else np.clip(s, -5*step, 5*step)
    out[tuple(near.T)] = s
    # farther out: the way to the nearest exact cell plus what that cell says, so that the field stays smooth where swells carry the skin away
    m = np.zeros(out.shape, bool); c = near[np.abs(s) < .9*step]; m[tuple(c.T)] = True; w, i = nd.distance_transform_edt(~m, return_indices=True); g = w*step*np.where(ins, -1, 1)+out[tuple(i)]*(w > 0)
    k = (far >= 4.2*step); out[k] = g[k].astype(np.float32); return Field(out, step, lo)
