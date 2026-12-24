"""Clay seen through a photo's camera: matt grey, one key light from above, a broad soft one from the camera's side (as the museum's), a little sky, crevices darkened; the same in every view."""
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

def sky(F, p, n, turns=10, reach=25.):
    """How much open sky each place sees."""
    k = np.arange(turns)+.5; z = 1-k/turns*.92; a = k*2.39996; d = np.stack([np.sqrt(1-z*z)*np.cos(a), np.sqrt(1-z*z)*np.sin(a), z], 1)
    u = np.cross(n, np.where(np.abs(n[:, :1]) < .8, [[1., 0, 0]], [[0, 1., 0]])); u /= np.linalg.norm(u, axis=1, keepdims=True); w = np.cross(n, u); s = np.zeros(len(p)); g = np.random.default_rng(0).random(len(p))*2*np.pi; c, e = np.cos(g)[:, None], np.sin(g)[:, None]; u, w = u*c+w*e, w*c-u*e; o = p+n*F.step*1.6
    for q in d: s += q[2]*np.isnan(_cast(F.f, F.lo, F.step, o, u*q[0]+w*q[1]+n*q[2], 0., reach))
    return s/d[:, 2].sum()
def picture(F, cam, box, scale=1., tone=(205, 200, 192), occl=True):
    T, X, D = cast(F, cam, box, scale); hit = np.isfinite(T); im = np.full(T.shape+(3,), 246, np.uint8)
    im[nd.binary_fill_holes(hit) & ~hit] = 60      # looked right through the piece: dark, as the photos show it, not background white
    p = X[hit]; q = nd.spline_filter(nd.gaussian_filter(F.f, .7), output=np.float32); at = (p-F.lo)/F.step      # slopes from a slightly evened copy (.07 mm; .1 spread a square ledge over .27 mm in the pictures): read straight off thin walls they show the grid as rings (under .01 mm in the clay itself)
    n = np.stack([nd.map_coordinates(q, (at+d).T, order=3, prefilter=False)-nd.map_coordinates(q, (at-d).T, order=3, prefilter=False) for d in np.eye(3)], 1); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    key = cam.R.T@np.array([-.30, .74, .60]); fill = cam.R.T@np.array([.75, .15, .65])
    front = cam.R.T@np.array([.1, .2, 1.])
    sh = .12+.44*np.clip(n@(key/np.linalg.norm(key)), 0, 1)+.30*np.clip(n@(front/np.linalg.norm(front)), 0, 1)+.18*np.clip(n@(fill/np.linalg.norm(fill)), 0, 1)+.06*n[:, 1]
    if occl:
        m = np.zeros(T.shape); m[hit] = sky(F, p, n); z = np.where(hit, T, 1e3); num, den = np.zeros(T.shape), np.zeros(T.shape)      # smoothed over neighbours at the same depth
        r = max(2, int(4*scale))
        for a in range(-r, r+1):
            for b in range(-r, r+1): w = np.abs(np.roll(z, (a, b), (0, 1))-z) < .35; num += np.roll(m, (a, b), (0, 1))*w; den += w
        calm = (num/den)[hit]
        ao = 0
        for r in (.25, .6, 1.2): ao = ao+np.clip((r-F(p+n*r))/r, 0, 1.5)/3
        sh = sh*(1-.45*np.clip(ao, 0, 1))*(.45+.55*calm)*1.12
    im[hit] = np.clip(sh[:, None]*np.array(tone)*1.12, 0, 255)
    return Image.fromarray(im)
def beside(photo, clay): 
    h = min(photo.height, clay.height); c = Image.new('RGB', (photo.width+clay.width+20, h), 'white'); c.paste(photo, (0, 0)); c.paste(clay, (photo.width+20, 0)); return c
