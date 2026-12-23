"""Clay seen through a photo's camera: matt grey, one key light, a little sky, crevices darkened."""
import numpy as np, numba as nb
from scipy import ndimage as nd
from PIL import Image

@nb.njit(parallel=True, fastmath=True)
def _cast(f, lo, h, O, D, t0, t1):
    n = len(D); T = np.full(n, np.nan, np.float32); nx, ny, nz = f.shape
    def val(p0, p1, p2):
        a, b, c = (p0-lo[0])/h, (p1-lo[1])/h, (p2-lo[2])/h
        if a < 0 or b < 0 or c < 0 or a >= nx-1 or b >= ny-1 or c >= nz-1: return 9.
        i, j, k = int(a), int(b), int(c); a -= i; b -= j; c -= k
        return ((f[i,j,k]*(1-a)+f[i+1,j,k]*a)*(1-b)+(f[i,j+1,k]*(1-a)+f[i+1,j+1,k]*a)*b)*(1-c)+((f[i,j,k+1]*(1-a)+f[i+1,j,k+1]*a)*(1-b)+(f[i,j+1,k+1]*(1-a)+f[i+1,j+1,k+1]*a)*b)*c
    for r in nb.prange(n):
        t = t0; old = 1.; tp = t0
        while t < t1:
            v = val(O[r,0]+t*D[r,0], O[r,1]+t*D[r,1], O[r,2]+t*D[r,2])
            if v < 0:
                a, b = tp, t
                for _ in range(8):
                    m = .5*(a+b)
                    if val(O[r,0]+m*D[r,0], O[r,1]+m*D[r,1], O[r,2]+m*D[r,2]) < 0: b = m
                    else: a = m
                T[r] = .5*(a+b); break
            tp = t; t += min(max(.6*v, .35*h), .8) if v < 9 else .3
    return T

def cast(F, cam, box, scale):
    """box px of the photo, scale out px per photo px -> depth along each ray, places."""
    x0, y0, x1, y1 = box; W, H = int((x1-x0)*scale), int((y1-y0)*scale)
    u, v = np.meshgrid((np.arange(W)+.5)/scale+x0, (np.arange(H)+.5)/scale+y0)
    o, d = cam.rays(np.stack([u, v], -1).reshape(-1, 2)); mid = -cam.t[2]
    T = _cast(F.f, F.lo, F.step, np.broadcast_to(o, d.shape).copy(), d, mid-24, mid+24)
    return T.reshape(H, W), (o+d*T[:, None]).reshape(H, W, 3), d.reshape(H, W, 3)

def picture(F, cam, box, scale=1., tone=(205, 200, 192), occl=True):
    T, X, D = cast(F, cam, box, scale); hit = np.isfinite(T); im = np.full(T.shape+(3,), 246, np.uint8)
    p = X[hit]; n = F.normal(p, F.step*.75)
    key = cam.R.T@np.array([-.30, .74, .60]); fill = cam.R.T@np.array([.75, .15, .65])
    sh = .20+.58*np.clip(n@(key/np.linalg.norm(key)), 0, 1)+.24*np.clip(n@(fill/np.linalg.norm(fill)), 0, 1)+.06*n[:, 1]
    if occl:
        ao = 0
        for r in (.25, .6, 1.2): ao = ao+np.clip((r-F(p+n*r))/r, 0, 1.5)/3
        sh = sh*(1-.62*np.clip(ao, 0, 1))
    im[hit] = np.clip(sh[:, None]*np.array(tone)*1.12, 0, 255)
    return Image.fromarray(im)
def beside(photo, clay): 
    h = min(photo.height, clay.height); c = Image.new('RGB', (photo.width+clay.width+20, h), 'white'); c.paste(photo, (0, 0)); c.paste(clay, (photo.width+20, 0)); return c
