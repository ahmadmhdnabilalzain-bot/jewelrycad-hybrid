"""A closed skin (triangle mesh) that is pulled, stiffly at first and softly at last, onto the traced lines in space and onto the four outlines.
It cannot tear or grow crumbs, and between the lines it runs as a bent sheet does.  Undercuts are free."""
import numpy as np, scipy.sparse as sp
from scipy.sparse.linalg import splu
from scipy import ndimage as nd
from scipy.spatial import cKDTree
import trimesh
from skimage.measure import marching_cubes
from core import thin, unit

def adjacency(n, f):
    i = np.r_[f[:,0], f[:,1], f[:,2]]; j = np.r_[f[:,1], f[:,2], f[:,0]]
    A = sp.coo_matrix((np.ones(len(i)), (i, j)), (n, n)).tocsr(); A = ((A+A.T) > 0).astype(float); return A
def lap(n, f):
    A = adjacency(n, f); return sp.diags(1/np.asarray(A.sum(1)).ravel())@A-sp.identity(n)
def vnormals(v, f):
    c = np.cross(v[f[:,1]]-v[f[:,0]], v[f[:,2]]-v[f[:,0]]); n = np.zeros_like(v)
    for k in range(3): np.add.at(n, f[:,k], c)
    return unit(n)
def even(v, f, turns=10, plump=True):
    """Slide the corners along the skin until the triangles are even."""
    L = lap(len(v), f)
    for _ in range(turns): d = L@v; n = vnormals(v, f); v = v+.6*(d-n*(d*n).sum(1, keepdims=True))
    return v
def skin_of(F, step):
    """Skin of a field, triangles of about `step`."""
    k = max(1, int(round(step/F.step))); g = nd.gaussian_filter(F.f, .35*k)[::k, ::k, ::k]
    v, f, _, _ = marching_cubes(np.pad(g, 1, constant_values=5.), 0); v = (v-1)*F.step*k+F.lo
    m = trimesh.Trimesh(v, f, process=True); m = max(m.split(only_watertight=False), key=lambda a: len(a.faces)); trimesh.repair.fix_normals(m)
    return even(np.array(m.vertices), np.array(m.faces))
def mesh_of(F, step):
    k = max(1, int(round(step/F.step))); g = nd.gaussian_filter(F.f, .35*k)[::k, ::k, ::k]
    v, f, _, _ = marching_cubes(np.pad(g, 1, constant_values=5.), 0); v = (v-1)*F.step*k+F.lo
    m = trimesh.Trimesh(v, f, process=True); m = max(m.split(only_watertight=False), key=lambda a: len(a.faces)); m.fix_normals()
    v, f = np.array(m.vertices), np.array(m.faces)
    if trimesh.Trimesh(v, f, process=False).volume < 0: f = f[:, ::-1]
    return even(v, f), f
def split(v, f):
    m = trimesh.Trimesh(v, f, process=False); u = m.edges_unique; mid = v[u].mean(1); e = m.faces_unique_edges+len(v)
    f = np.concatenate([np.c_[f[:,0], e[:,0], e[:,2]], np.c_[f[:,1], e[:,1], e[:,0]], np.c_[f[:,2], e[:,2], e[:,1]], e]); return np.r_[v, mid], f

def rim(v, n, cam, s=.12):
    """Corners on the outer edge as the camera sees it: index, px."""
    px, _ = cam.project(v); q = np.round((px-px.min(0))*s).astype(int)+6; W = np.zeros(q.max(0)+7, bool); W[q[:,0], q[:,1]] = True
    W = nd.binary_fill_holes(nd.binary_closing(W, iterations=3)); deep = nd.distance_transform_edt(W)
    d = unit(v-cam.eye); k = np.flatnonzero((np.abs((n*d).sum(1)) < .45) & (deep[q[:,0], q[:,1]] < 2.6)); return k, px[k]

def pull(v, f, P, w, edges, C, bend, turns=4, rest=None, reach=2.5, over=None, slide=.12, keep=.0):
    """P: places (w their weight); edges {view: (px, outward way px)}; bend: stiffness of the change; rest: shape the change is measured from."""
    n = len(v); rest = v if rest is None else rest; L = lap(n, f); Q = bend*(L.T@L)+ (keep+1e-6)*sp.identity(n)
    for t in range(turns):
        N = vnormals(v, f); T = cKDTree(v); rows, tgt, nor, wt = [], [], [], []
        d, i = T.query(P, k=6)
        # three nearest corners share the pull
        o = 1/(d[:, :4]+.05)**2; o /= o.sum(1, keepdims=True); ok = d[:, 0] < reach
        I = [i[ok, :4]]; O = [o[ok]]; tgt.append(P[ok]); wt.append(w[ok]); nor.append(unit((N[i[ok, :4]]*o[ok][..., None]).sum(1)))
        for view, (px, way) in edges.items():
            if len(px) < 3: continue
            cam = C[view]; k, q = rim(v, N, cam)
            if len(k) < 5: continue
            up = N[k]@cam.R.T; up2 = unit(np.stack([up[:,0], -up[:,1]], 1)); s = cam.px_mm
            dd, j = cKDTree(np.c_[q/s, up2*.8]).query(np.c_[px/s, way*.8]); ok = dd < reach
            a = v[k[j]]; oo, ray = cam.rays(px); p = oo+ray*((a-oo)*ray).sum(1, keepdims=True); m = unit(a*0+N[k[j]]-ray*(N[k[j]]*ray).sum(1, keepdims=True))
            I.append(np.repeat(k[j][ok, None], 4, 1)); O.append(np.full((ok.sum(), 4), .25)); tgt.append(p[ok]); wt.append(np.full(ok.sum(), .8)); nor.append(m[ok])
        if over is not None:
            for view, (px, way, test) in over.items():
                cam = C[view]; ray = unit(v-cam.eye); k = np.flatnonzero((np.abs((N*ray).sum(1)) < .4) & test(v)); q, _ = cam.project(v[k]); s = cam.px_mm
                up = N[k]@cam.R.T; up2 = unit(np.stack([up[:,0], -up[:,1]], 1)); dd, j = cKDTree(np.c_[q/s, up2*.8]).query(np.c_[px/s, way*.8]); ok = dd < 1.5
                a = v[k[j]]; oo, ray = cam.rays(px); p = oo+ray*((a-oo)*ray).sum(1, keepdims=True)
                I.append(np.repeat(k[j][ok, None], 4, 1)); O.append(np.full((ok.sum(), 4), .25)); tgt.append(p[ok]); wt.append(np.full(ok.sum(), .6)); nor.append(N[k[j]][ok])
        I, O, tgt, nor, wt = np.concatenate(I), np.concatenate(O), np.concatenate(tgt), np.concatenate(nor), np.concatenate(wt)
        B = sp.csr_matrix((O.ravel(), (np.repeat(np.arange(len(I)), 4), I.ravel())), (len(I), n))
        # pull mostly along the skin's normal; a little sideways, so that a ridge finds its line
        now = B@v; r = tgt-now; r = nor*(r*nor).sum(1, keepdims=True)+slide*(r-nor*(r*nor).sum(1, keepdims=True)); goal = now+r
        W = sp.diags(wt**2); A = (Q+B.T@W@B).tocsc(); x = splu(A, permc_spec='MMD_AT_PLUS_A', options=dict(SymmetricMode=True)).solve(np.asarray(Q@rest+B.T@(W@goal)))
        v = x
    return v
def misses(v, f, P, edges, C):
    N = vnormals(v, f); d, i = cKDTree(v).query(P); n = np.abs(((P-v[i])*N[i]).sum(1)); out = {'lines': (np.median(n), np.percentile(n, 95))}
    for view, (px, way) in edges.items():
        if len(px) < 3: continue
        k, q = rim(v, N, C[view]); dd = cKDTree(q).query(px)[0]/C[view].px_mm; out[view] = (np.median(dd), np.percentile(dd, 95))
    return {a: tuple(round(float(x), 3) for x in b) for a, b in out.items()}
