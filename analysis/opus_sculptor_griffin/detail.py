"""Tool marks, a layer of their own: cut into the finished skin, the form under them untouched.   detail.py <clay.npz> <out.npz> [step]
Each mark is one stroke of a round graver, read off the photo: where it starts, where it ends, how wide.  Only a patch is worked, on finer cells (a mark is .2 mm wide)."""
import sys, numpy as np
from scipy import ndimage as nd
from core import Field, LO
from places import C
from sculpt import load, keep
from see import cast
from hulls import smax
at = lambda x, y: (1700+x/1.1, 950+y/1.1)      # read off an enlargement of the right photo
#        start, end, width in the enlargement's px, depth mm
BACK = [((300,283),(277,325),17,.06), ((362,264),(312,326),22,.08), ((444,242),(390,304),27,.10), ((502,227),(460,285),27,.10), ((552,221),(512,279),25,.09), ((617,209),(580,273),27,.10), ((684,195),(652,242),27,.09), ((750,177),(731,240),31,.11), ((804,162),(789,231),34,.11), ((858,151),(858,204),34,.11), ((919,145),(911,169),20,.06)]
RIM = [((306,352),(268,414),26,.12), ((420,326),(338,398),24,.12), ((518,308),(454,384),27,.13), ((626,306),(560,358),25,.12), ((730,274),(656,338),27,.13), ((808,250),(738,304),27,.13), ((890,222),(840,266),23,.11), ((950,200),(896,246),23,.11), ((1034,164),(990,206),22,.1)]
PATCH = np.array([-9.5, 3., 2.]), np.array([3., 9.5, 11.9])
def cut(F, marks, view='R', step=.035):
    lo, hi = PATCH; n = np.round((hi-lo)/step).astype(int); X = np.stack(np.meshgrid(*[lo[i]+np.arange(n[i])*step for i in range(3)], indexing='ij'), -1).astype(np.float32)
    f = nd.map_coordinates(F.f, np.moveaxis((X-F.lo)/F.step, -1, 0), order=3, mode='nearest').astype(np.float32); f = nd.gaussian_filter(f, .05/step); G = Field(f, step, lo); plain = f.copy(); done = 0
    for a, b, w, deep in marks:
        a, b = np.array(at(*a)), np.array(at(*b)); u = np.linspace(0, 1, 15); q = a+(b-a)*u[:, None]; p = np.array([hit(F, view, x) for x in q]); ok = np.isfinite(p[:, 0])
        if ok.sum() < 5: print('misses the skin', a.round()); continue
        p, u = p[ok], u[ok]; e = .15; nrm = np.stack([F(p+e*np.eye(3)[i])-F(p-e*np.eye(3)[i]) for i in range(3)], 1); nrm = nd.gaussian_filter1d(nrm, 2, axis=0, mode='nearest'); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
        full = .3+.7*np.sin(np.pi*np.clip(u, 0, 1)**1.15)**.6; half = w/1.1/2/C[view].px_mm*full; d = deep*full; r = (half**2+d**2)/2/d; c = p+nrm*(r-d)[:, None]      # a drop: thin where the tool went in, round where it stopped
        l, k = (np.clip(np.floor((z-lo)/step).astype(int), 0, n) for z in ((c-r[:, None]).min(0)-.1, (c+r[:, None]).max(0)+.1)); s = tuple(slice(i, j) for i, j in zip(l, k)); Y = X[s]; best = np.full(Y.shape[:3], -9., np.float32)
        for i in range(len(c)-1):      # ball run from one place to the next
            v = c[i+1]-c[i]; t = np.clip(((Y-c[i])@v)/(v@v), 0, 1); best = np.maximum(best, r[i]+(r[i+1]-r[i])*t-np.linalg.norm(Y-c[i]-t[..., None]*v, axis=-1))
        f[s] = smax(f[s], best, .025); done += 1
    print(done, 'of', len(marks), 'marks cut; deepest', round(float((f-plain)[np.abs(plain) < step].max()), 3), 'mm; metal ever added:', bool((f < plain-1e-4).any())); return G
def hit(F, view, px): T, X, _ = cast(F, C[view], (px[0]-1, px[1]-1, px[0]+1, px[1]+1), 1); X = X.reshape(-1, 3); X = X[np.isfinite(X[:, 0])]; return X.mean(0) if len(X) else np.full(3, np.nan)
if __name__ == '__main__': F = load(sys.argv[1]); keep(sys.argv[2], cut(F, BACK+RIM, step=float(sys.argv[3]) if len(sys.argv) > 3 else .035))
