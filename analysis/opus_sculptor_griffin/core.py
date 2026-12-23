"""The head's body as one closed form: a smooth implicit surface through every traced line and both kinds of outline.

Step 1 (`Form`): a stiff smooth body (r^3 kernel, smoothing) through all places.  Step 2 (`settle`): soft local bumps that bring the skin
onto each ridge and valley exactly.  Outline pixels have no depth of their own: each sight line is made to graze the skin where it passes nearest."""
import numpy as np, numba as nb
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

@nb.njit(parallel=True, fastmath=True)
def _cubic(X, C, w, poly):
    out = np.empty(len(X))
    for i in nb.prange(len(X)):
        s = poly[0]+poly[1]*X[i,0]+poly[2]*X[i,1]+poly[3]*X[i,2]
        for j in range(len(C)):
            r2 = (X[i,0]-C[j,0])**2+(X[i,1]-C[j,1])**2+(X[i,2]-C[j,2])**2
            s += w[j]*r2*np.sqrt(r2)
        out[i] = s
    return out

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

def stiff(P, N, soft, d=.7, step=.5, lo=LO, hi=HI, inside=None):
    """Smooth body through places P with outward normals N.  soft: mm^3-like smoothing, larger = calmer."""
    C = np.concatenate([P, P+N*d, P-N*d]); v = np.r_[np.zeros(len(P)), np.full(len(P), d), np.full(len(P), -d)]
    s = np.r_[np.full(len(P), soft), np.full(2*len(P), soft*4)]
    if inside is not None: C = np.concatenate([C, inside[:, :3]]); v = np.r_[v, -inside[:, 3]]; s = np.r_[s, np.full(len(inside), soft*20)]
    r = np.linalg.norm(C[:, None]-C[None], axis=-1); A = r**3; n = len(C)
    A[np.diag_indices(n)] += s*(8*np.pi)*1.0
    Q = np.c_[np.ones(n), C]; M = np.block([[A, Q], [Q.T, np.zeros((4, 4))]])
    x = np.linalg.solve(M, np.r_[v, np.zeros(4)])
    X = grid(step, lo, hi)
    return Field(_cubic(X.reshape(-1, 3), C, x[:n], x[n:]).reshape(X.shape[:3]), step, lo)

def finer(F, step, hi=HI):
    X = grid(step, F.lo, hi)
    return Field(F(X, order=3).astype(np.float32), step, F.lo)

def true_distance(F, largest=True):
    """The same skin, the field in true mm; loose crumbs and bubbles go."""
    f = F.f
    if largest:
        l, n = nd.label(f < 0)
        if n > 1: f = np.where((f < 0) & (l != 1+np.argmax(np.bincount(l.ravel())[1:])), F.step*.5, f)
        l, n = nd.label(f >= 0)
        if n > 1: f = np.where((f >= 0) & (l != 1+np.argmax(np.bincount(l.ravel())[1:])), -F.step*.5, f)
    g = np.sqrt(sum(d**2 for d in np.gradient(f, F.step))); s = f < 0
    skin = (s != nd.minimum_filter(s, 3)) | (s != nd.maximum_filter(s, 3))
    v = np.clip(f/np.maximum(g, .3), -1.5*F.step, 1.5*F.step)
    far, at = nd.distance_transform_edt(~skin, return_indices=True); w = np.abs(v[tuple(at)])*np.where((v[tuple(at)] < 0) == s, 1, -1)
    return Field(np.where(skin, v, np.where(s, -1, 1)*np.maximum(far*F.step+w, .3*F.step)).astype(np.float32), F.step, F.lo)

@nb.njit(parallel=True, fastmath=True)
def _bumps(X, C, w, R, start, order, cell, lo, dims):
    out = np.zeros(len(X), np.float32)
    for i in nb.prange(len(X)):
        a, b, c = [int((X[i,k]-lo[k])/cell) for k in range(3)]; s = 0.
        for p in range(max(a-1,0), min(a+2, dims[0])):
            for q in range(max(b-1,0), min(b+2, dims[1])):
                for r in range(max(c-1,0), min(c+2, dims[2])):
                    k = (p*dims[1]+q)*dims[2]+r
                    for m in range(start[k], start[k+1]):
                        j = order[m]
                        d = np.sqrt((X[i,0]-C[j,0])**2+(X[i,1]-C[j,1])**2+(X[i,2]-C[j,2])**2)/R
                        if d < 1: s += w[j]*(1-d)**4*(4*d+1)
        out[i] = s
    return out

def bumps(X, C, w, R):
    lo = C.min(0)-R*1.01; dims = np.ceil((C.max(0)+R*1.01-lo)/R).astype(int)+1
    c = ((C-lo)/R).astype(int); k = (c[:,0]*dims[1]+c[:,1])*dims[2]+c[:,2]
    order = np.argsort(k, kind='stable'); start = np.searchsorted(k[order], np.arange(dims.prod()+1))
    X = np.asarray(X, float); ok = ((X > lo) & (X < lo+dims*R)).all(1); out = np.zeros(len(X), np.float32)
    out[ok] = _bumps(X[ok], C, w, R, start, order, R, lo, dims)
    return out

def settle(F, P, want=0., R=1.6, ridge=.05, band=2.5, cap=1.5):
    """Move the skin onto places P (field value `want` there) by soft bumps of radius R."""
    res = np.clip(F(P)-want, -cap, cap); t = cKDTree(P)
    from scipy.sparse import coo_matrix, identity
    from scipy.sparse.linalg import cg
    d = t.sparse_distance_matrix(t, R, output_type='coo_matrix'); q = d.data/R
    K = coo_matrix(((1-q)**4*(4*q+1), (d.row, d.col)), d.shape).tocsr()
    w, _ = cg(K+ridge*identity(len(P)), res, rtol=1e-4, maxiter=600)
    near = np.abs(F.f) < band; ij = np.argwhere(near); X = F.lo+ij*F.step
    G = F.f.copy(); G[near] -= bumps(X, P, w, R)
    return Field(G, F.step, F.lo)

def graze(F, cam, px, near, span=16., n=400):
    """Where each sight line passes the skin nearest: place, field value there."""
    o, d = cam.rays(px); m = ((near-o)*d).sum(1); t = m[:, None]+np.linspace(-span, span, n)[None]
    v = F(o+d[:, None]*t[..., None]); k = v.argmin(1); r = np.arange(len(px))
    k = np.clip(k, 1, n-2); a, b, c = v[r,k-1], v[r,k], v[r,k+1]
    e = np.clip(.5*(a-c)/np.maximum(a-2*b+c, 1e-6), -.5, .5); tt = t[r,k]+e*(t[0,1]-t[0,0])
    p = o+d*tt[:, None]; return p, F(p), d
