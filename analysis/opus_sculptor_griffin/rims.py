"""The ears' rims measured: how thick the metal stands .1 and .25 mm below the rim's crest, in cuts square to it.   rims.py <clay.npz>      mm at the final size."""
import sys, numpy as np
from drawn import Line, course
from places import C
from see import cast
from sculpt import load
import forms
F = load(sys.argv[1]); S = .982
for s in 'LR':
    v, hollows = forms.EARS[s]; cam = C[v]; q, _ = course(Line(hollows[0].px, 0., closed=True), cam.px_mm, .2); out = []
    a = (q.min(0)-20).astype(int); b = (q.max(0)+20).astype(int); X = cast(F, cam, (*a, *b), 1/2)[1]; p = np.array([X[min(int((y-a[1])/2), X.shape[0]-1), min(int((x-a[0])/2), X.shape[1]-1)] for x, y in q]); ok = np.isfinite(p).all(1); p = p[ok].astype(float); d = np.asarray(cam.rays(q[ok])[1], float)
    for i in range(len(p)):
        t = p[(i+1) % len(p)]-p[i-1]; t /= np.linalg.norm(t); n = -d[i]+(d[i]@t)*t; n /= np.linalg.norm(n); w = np.cross(n, t); x = np.arange(-1.5, 1.5, .02); z = np.arange(.8, -.9, -.02); m = F((p[i]+x[:, None, None]*w+z[None, :, None]*n).reshape(-1, 3)).reshape(len(x), len(z)) < 0
        top = np.where(m.any(1), m.argmax(1), 999); near = np.abs(x) < .35; c = np.where(near)[0][top[near].argmin()]; row = []
        for down in (.1, .25):
            k = min(top[c]+int(down/S/.02), len(z)-1); l = m[:, k]; lo = hi = c
            while lo > 0 and l[lo-1]: lo -= 1
            while hi < len(x)-1 and l[hi+1]: hi += 1
            row.append((hi-lo)*.02*S)
        out.append(row)
    out = np.array(out)
    for j, n in enumerate(('.1 ', '.25')): i = out[:, j].argmin(); print('ear', s, n, 'mm down: thinnest %.2f at' % out[i, j], p[i].round(1).tolist(), ' tenth %.2f  middle %.2f  under .35: %d of %d cuts' % (*np.quantile(out[:, j], (.1, .5)), (out[:, j] < .35).sum(), len(out)))
