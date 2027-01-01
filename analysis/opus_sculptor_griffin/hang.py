"""How the head hangs on a cord laid round the bar in its neck: statics on the cast file, no friction.   hang.py <file.stl> [cord mm]
Neck up, beak down. The cord runs square to the bar, under it, and leaves upwards on both sides of it: so the head nods about the bar's middle, and it swings to the side about the cord, which lies on the
bar's inner side. Along the bar the cord comes to rest where the centre of gravity hangs lowest under it: a place settles only if that is so for its neighbours too; a straight bar has no such place but its
ends. Not measured: the body under it, knots, the cord's stiffness, wear."""
import os, sys, numpy as np, trimesh
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '../../engine')]
import compose
SCALE = .982; LIMIT = 5.      # degrees: engine/cad/pendant_hang.MAX_TILT_DEG
FIRM = 3.      # degrees: a place that lets go at a lighter slant than this is the grain of the file, no rest
def bar(m, cord):
    """Along the bar every .05 mm: place, the cord's middle where it lies on the bar, the bar's middle, its thickness both ways."""
    way = compose.bar_line()*SCALE; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]; s -= s[-1]/2; at = np.arange(-5.5, 5.51, .05); p = np.stack([np.interp(at, s, c) for c in way.T], 1); d = np.gradient(p, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); X = np.array([1., 0, 0]); Y = np.cross(d, X)
    def reach(v):
        q = np.full(len(p), np.nan); w, ray, _ = m.ray.intersects_location(p, np.broadcast_to(v, p.shape), multiple_hits=False); q[ray] = np.linalg.norm(w-p[ray], axis=1); q[q > 1.6] = np.nan; return q
    i, o, a, b = reach(X), reach(-X), reach(Y), reach(-Y); ok = np.isfinite(i+o+a+b); at, p, d, Y, i, o, a, b = (q[ok] for q in (at, p, d, Y, i, o, a, b)); r = cord/2
    lie = np.array([np.max(i[np.abs(at-t) < r]+np.sqrt(np.maximum(r*r-(at[np.abs(at-t) < r]-t)**2, 0))) for t in at])      # a round cord cannot follow a dip narrower than itself
    mid = p+Y*((a-b)/2)[:, None]; return at, mid+X*lie[:, None], mid, d, i+o, a+b
def engine(m, cord, at):
    """The same rest by the engine's own statics (bench/hanging.py), the head turning freely about the bar's middle at that place. Its pendant check (bench/bail.py) does not fit: it pushes a straight chain through the opening, and this cord comes back out of the neck on both sides."""
    from bench import hanging as H
    a, _, mid, d, *_ = bar(m, cord); k = np.abs(a-at).argmin(); up = np.array([-1., 0, 0]); r = H.hang([H.Free('head', m, tuple(mid[k]), swing_deg=0.)], wear=H.Wear(tuple(up), tuple(np.cross(d[len(d)//2], up)))); return r.lines()
def rest(m, cord):
    g = m.center_mass; at, lie, mid, d, deep, wide = bar(m, cord); e = d[len(d)//2]; f = np.cross([1., 0, 0], e); f *= np.sign(f[1]); q = lie-g; far = np.hypot(q@e, q[:, 0]); k = np.flatnonzero((far[1:-1] > far[:-2]) & (far[1:-1] >= far[2:]))+1
    side = np.degrees(np.arctan2(q@e, -q[:, 0])); nod = np.degrees(np.arctan2((mid-g)@f, -(mid-g)[:, 0])); out = []
    for i in k[(at[k] > -4.5) & (at[k] < 4.5)]:
        lo, hi = i, i
        while lo > 0 and far[lo-1] <= far[lo]: lo -= 1
        while hi < len(far)-1 and far[hi+1] <= far[hi]: hi += 1
        push = np.degrees(np.gradient(far[lo:hi+1], at[lo:hi+1])); firm = min(push.max(), -push.min())
        if firm > FIRM: out.append(dict(at=at[i], side=side[i], nod=nod[i], tilt=np.degrees(np.arccos(np.cos(np.radians(side[i]))*np.cos(np.radians(nod[i])))), from_=at[lo], to=at[hi], holds=firm))
    return out, dict(at=at, side=side, nod=nod, far=far, deep=deep, wide=wide), g
if __name__ == '__main__':
    m = trimesh.load(sys.argv[1]); cord = float(sys.argv[2]) if len(sys.argv) > 2 else 2.; out, a, g = rest(m, cord); print('centre of gravity', g.round(2), 'bar at its thinnest %.2f mm deep, %.2f wide' % (a['deep'].min(), a['wide'].min()))
    for r in out: print('settles %.2f mm from the bar\'s middle: %.1f degrees to the side, nods %.1f to the %s, in all %.1f (limit %g: %s); comes back from anywhere between %.2f and %.2f mm, against a pull up to %.1f degrees aslant' % (r['at'], r['side'], abs(r['nod']), 'crown' if r['nod'] > 0 else 'jaw', r['tilt'], LIMIT, 'passes' if r['tilt'] <= LIMIT else 'FAILS', r['from_'], r['to'], r['holds']))
    if out: print('by the engine\'s statics:', *engine(m, cord, out[0]['at']))
    if not out: i = np.abs(a['side']).argmin(); print('settles nowhere on the bar: level %.2f mm from its middle (nod %.1f), from there the cord runs to an end, %.0f or %.0f degrees to the side' % (a['at'][i], a['nod'][i], a['side'][0], a['side'][-1]))
