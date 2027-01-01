"""How the head hangs on a cord laid round the bar in its neck: statics on the cast file.   hang.py <file.stl> [cord mm]
The cord bears on the bar's inner side and its two ends leave through the open neck. The head turns until its centre of gravity lies under that place. Along the bar the cord stays only
where friction holds it: the slope of the bar against the level there, and the least friction that takes. Not measured: the body under it, knots, the cord's stiffness, wear."""
import os, sys, numpy as np, trimesh
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '../../engine')]
from scipy import ndimage as nd
from places import C
SCALE = .982; NECK = np.array([-1., 0., 0.])      # up, when the head hangs straight down along the sculpt's own axis
def bar_line():
    """The bar's middle line, as compose.py draws it from the back photo."""
    w = []
    for px in [(1526, 1746), (1817, 1711), (2099, 1670), (2382, 1589), (2668, 1479)]: o, d = C['B'].rays(np.array(px, float)); w.append(o+d*((-16.6-o[0])/d[0]))
    return nd.gaussian_filter1d(np.stack([np.interp(np.linspace(0, 4, 400), range(5), c) for c in np.array(w).T], 1), 30, axis=0, mode='nearest')
if __name__ == '__main__':
    m = trimesh.load(sys.argv[1]); cord = float(sys.argv[2]) if len(sys.argv) > 2 else 2.; g = m.center_mass; way = bar_line()*SCALE; n = len(way)
    d = np.gradient(way, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); k = np.arange(20, n-19, 12)
    X = np.array([1., 0., 0.]); out = X-(d[k]@X)[:, None]*d[k]; out /= np.linalg.norm(out, axis=1, keepdims=True)      # from the bar's middle square into the head
    hit = m.ray.intersects_location(way[k], out, multiple_hits=False); r = np.full(len(k), np.nan); r[hit[1]] = np.linalg.norm(hit[0]-way[k][hit[1]], axis=1); ok = r < 1.5
    bear = way[k]+out*(r+cord/2)[:, None]; up = bear-g; up /= np.linalg.norm(up, axis=1, keepdims=True); slope = np.degrees(np.arcsin(np.einsum('ij,ij->i', d[k], up))); tilt = np.degrees(np.arccos(np.clip(up@NECK, -1, 1)))
    nod = np.degrees(np.arctan2(up[:, 1], -up[:, 0])); roll = np.degrees(np.arctan2(up[:, 2], -up[:, 0]))
    print('volume %.1f mm3, centre of gravity %s, bar from %s to %s' % (m.volume, g.round(2), way[0].round(1), way[-1].round(1)))
    print('place along the bar mm from its middle | tilt of the neck off upright | nod (+ crown side up) | to the side (+ head\'s right up) | slope of the bar | friction needed')
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]; s -= s[-1]/2
    for i in np.flatnonzero(ok)[::3]: print('%6.2f   %5.1f   %+5.1f   %+5.1f   %+5.1f   %.2f' % (s[k[i]], tilt[i], nod[i], roll[i], slope[i], abs(np.tan(np.radians(slope[i])))))
    j = np.flatnonzero(ok); b = j[np.abs(slope[j]).argmin()]; print('level at %.2f mm: tilt %.1f, nod %+.1f, side %+.1f; friction .3 holds it from %.2f to %.2f mm' % (s[k[b]], tilt[b], nod[b], roll[b], *[f(s[k[j]][np.abs(slope[j]) < np.degrees(np.arctan(.3))]) for f in (np.min, np.max)]))
    far = np.linalg.norm(bear-g, axis=1); print('left free to slide it', 'comes back to the level place' if far[b] >= far[j].max()-1e-3 else 'runs away from the level place towards an end (the level place is a balance on a point)')
    # the mouth of the neck: the plane through its rim
    v = m.vertices[m.vertices[:, 0] < m.bounds[0, 0]+2.2]; a = np.arctan2(v[:, 2]-way[:, 2].mean(), v[:, 1]-way[:, 1].mean()); rim = np.array([v[q][v[q][:, 0].argmin()] for q in (np.digitize(a, np.linspace(-np.pi, np.pi, 73)) == i for i in range(1, 73)) if q.any()])
    u = np.linalg.svd(rim-rim.mean(0))[2][2]; u *= np.sign(u@NECK); print('the neck\'s rim lies square to %s, %.1f degrees off the axis; from the level place the head hangs %.1f degrees off it' % (u.round(2), np.degrees(np.arccos(u@NECK)), np.degrees(np.arccos(u@up[b]))))
