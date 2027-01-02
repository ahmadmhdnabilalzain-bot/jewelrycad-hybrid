"""The metal step in one go, on an accepted form: hand-over (locks.finish), casting check, sign-off.
    python cast.py skin  <work with cast_<name>.npz from metal.py> <name> <karat> <out>      # <out>/<name>.stl; 4 min, 5.4 GB
    python cast.py check <work> <name> <karat> <out>      # the casting check alone
    python cast.py sign  <work> <name> <karat> <out>      # the whole sign-off
sign: 5 min, 8 GB. The scale of size.py is laid on here, last."""
import gc, json, os, resource, sys, threading, time
import numpy as np, trimesh
from scipy import ndimage as nd
from scipy.spatial import cKDTree
AGAIN = .08       # mm: the same once more after the hand work, away from every stroke
PINCH = [(.822, 1.206, 3.338, .45, .08), (-15.3, -3.05, -4., .5, .2)]      # x, y, z, reach, evening (mm): behind the left ruff the valley's floor closes to a sharp stretch .6 mm long, no stroke near; refused as a nick in one alloy, a hair from it in the others; the first: a nick .026 mm deep in a valley floor, found on the last clay
VALLEY = .1      # mm: knife valleys between locks hold investment and leave saw teeth (66, 13 allowed)
KEEP = [(4.8, -.3, -.7, 2.9), (.9, 1.92, 3.49, 2.), (.79, 1.9, -4.17, 2.)]      # place and radius, mm: the fan's rays, wide enough to cast, and the two eyes; not filled there, or every edge in them goes round. Everything else is filled, and the hand work is cut after it
STEP = .044       # mm: under locks.HAND_OVER_STEP (.045)
SCALE = .982      # size.py, metal.py
LONG = 26.0      # mm, the ordered longest side: README "Size"; the museum's record says 25.4
BAR = (-16.3, -1.45, -3.19), (-16.3, 1.16, 7.01), 2., (-1., 0., 0.), (0., 1., 0.), 'the crown of the head'       # the bar in the neck as delivered (compose.bar_line x SCALE); a cord: 2 mm is our choice, the museum names none; up as it hangs, its front, what that is
OURS = 'Two changes of ours on the bar, not on the museum\'s piece: it stands 0.5 mm nearer the crown, or the head would nod 7 degrees (5 allowed); and its hidden side has a dip for the cord, or the cord would slide to one end and the head hang askew. Do not fill or file the dip.'
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:] = [os.path.join(HERE, '../../engine')]+[p for p in sys.path if os.path.abspath(p or '.') != HERE]      # this folder has a sculpt.py of its own that would hide the engine's
import castability
from bench import checklist, clay, crossbar, locks
def pinch(f, lo):
    """Fills the named short sharp valley floors; metal is only added."""
    for *c, reach, even in PINCH:
        h = reach+.5+4*even; a = np.maximum(np.round((np.array(c)-h-lo)/STEP).astype(int), 0); s = tuple(slice(i, i+int(2*h/STEP)) for i in a); g = f[s]; y = np.stack(np.meshgrid(*[l+(i+np.arange(n))*STEP for l, i, n in zip(lo, a, g.shape)], indexing='ij'), -1)
        w = np.clip((reach+.5-np.linalg.norm(y-c, axis=-1))/.5, 0, 1); w = w*w*(3-2*w); add = np.maximum(g-nd.gaussian_filter(g, even/STEP), 0)*w; skin = np.abs(g) < .04; print('pinch filled, most at the skin %.3f mm' % add[skin].max()); f[s] = g-add
HOLD = {18: .5, 22: .6}      # mm, by karat: the hollow stays this far from the finished, cut outside, whatever was cut there
# place, reach, mm: here the light version keeps the standard one's wall, .1 mm more, inside only; the sign-off refused the hollow's pocket in the right ear's root as too deep for its width (2.08, 2 allowed) and a nick at its narrow end in the beak's tip
STOUTER = {'18k_light': [((-1., 6.5, 5.4), 1.7, .1), ((6.2, -2.8, -.3), .9, .1)]}
def hold(f, lo, work, least, stouter=()):
    """Metal only inside: where the hollow comes nearer than `least` to the outside as it is after the last cut, it gives way. On every second cell, blended; not in the neck's mouth nor between the lips, where the hollow opens, and not in the outer .3 mm."""
    z = np.load(os.path.join(work, 'closed.npz')); c, cs, cl = z['f'], float(z['step'])*SCALE, z['lo']*SCALE; c = nd.distance_transform_edt(c < 0, sampling=cs).astype(np.float32); g = f[::2, ::2, ::2]; h = 2*STEP; x = [lo[d]+np.arange(g.shape[d])*h for d in range(3)]
    deep = np.stack([nd.map_coordinates(c, np.stack(np.broadcast_arrays((q-cl[0])/cs, ((x[1]-cl[1])/cs)[:, None], ((x[2]-cl[2])/cs)[None])), order=1, mode='nearest') for q in x[0]]).astype(np.float32); del c
    near = nd.distance_transform_edt(~((g > 0) & (deep < .25)), sampling=h).astype(np.float32)-h/2      # from the outside's air
    w = np.clip((deep-.3)/.1, 0, 1)*np.clip((x[0]+14.2)/.8, 0, 1)[:, None, None]; lips = np.clip((x[0]+2.5)/.8, 0, 1)[:, None]*np.clip((-1.2-x[1])/.8, 0, 1)[None]; w *= 1-lips[..., None]
    add = nd.gaussian_filter(np.maximum(g-(near-least), 0)*w*(near < least+.1), .7).astype(np.float32); inner = (np.abs(g) < h/2) & (deep > .3); print('inside held %.2f mm from the cut outside: moved at most %.3f mm' % (least, add[inner].max()), flush=True)
    for c, reach, more in stouter:
        far = np.sqrt((x[0]-c[0])[:, None, None]**2+(x[1]-c[1])[None, :, None]**2+(x[2]-c[2])[None, None]**2); k = np.clip((reach+.8-far)/.8, 0, 1)*np.clip((deep-.3)/.1, 0, 1); add += (more*k*k*(3-2*k)).astype(np.float32); print('stouter inside at', c, 'moved %.3f mm' % add[inner & (far < reach)].max(), flush=True)
    for i in range(0, len(f), 24):
        k = np.arange(i, min(i+24, len(f)))/2; a = nd.map_coordinates(add, np.stack(np.broadcast_arrays(k[:, None, None], (np.arange(f.shape[1])/2)[None, :, None], (np.arange(f.shape[2])/2)[None, None])), order=1, mode='nearest'); f[i:i+24] -= a
def form(n_, karat=18, stouter=()):
    """The cast field as the bench's clay, at the final size, cut to its box. Capped at .6 mm: locks.finish resamples it by a cubic, which rings at the jump beside the bar and left a loose body in the empty neck."""
    z = np.load(n_); g, step, lo = z['f'], float(z['step']), z['lo']; a, b = (q(np.argwhere(g < .3), 0) for q in (np.min, np.max)); a = np.maximum(a-3, 0); b = np.minimum(b+4, g.shape)
    f = (np.clip(g[tuple(slice(i, j) for i, j in zip(a, b))], -.6, .6)*SCALE).astype(np.float32); g = nd.gaussian_filter(f, VALLEY/(step*SCALE)); k = np.argwhere(np.abs(f) < .3); y = (np.array(lo)+(a+k)*step)*SCALE; z = np.load(os.path.join(os.path.dirname(n_), 'marks.npz')); eyes = [(*(q[:, :3].mean(0)*SCALE), 2.) for q in z['ways'][z['hoops']]]; w = np.zeros(f.shape, np.float32); w[tuple(k.T)] = np.min([np.clip((np.linalg.norm(y-q[:3], axis=1)-q[3])/.4, 0, 1) for q in KEEP+eyes], 0); g = f+(g-f)*w; d = f-np.minimum(f, g); skin = np.abs(f) < .04; print('valleys filled, mm at the skin: 99 %% %.3f, most %.3f' % (np.percentile(d[skin], 99), d[skin].max()), flush=True); f = np.minimum(f, g)      # metal is added where the evened skin lies outside, at the bottom of valleys; ridges and planes stay
    n = np.array(f.shape); lo, step = (lo+a*step)*SCALE, step*SCALE
    m = np.ceil((n-1)*step/STEP).astype(int)+1; k = np.arange(m.max())*STEP/step      # finer between its points by the same cubic locks.finish uses; its own doubling (.034) needs more than 15 GB for a whole head
    c = nd.spline_filter(f, 3, output=np.float32, mode='nearest'); out = np.empty(m, np.float32); marks = os.path.join(os.path.dirname(n_), 'marks.npz')
    for q in range(m[0]): out[q] = nd.map_coordinates(c, np.stack(np.broadcast_arrays(k[q], k[:m[1], None], k[None, :m[2]])), order=3, prefilter=False, mode='nearest')
    out = nd.gaussian_filter(out, .04/STEP)      # as detail.EVEN
    if os.path.exists(marks):      # the hand work last, on the finest cells, at the final size
        import importlib.util; spec = importlib.util.spec_from_file_location('griffin_detail', os.path.join(HERE, 'detail.py')); d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d); z = np.load(marks); d.work(out, np.array(lo), STEP, dict(z), SCALE); d.torn(out, np.array(lo), STEP, z['rim'], SCALE)
        tree = cKDTree(z['ways'][:, :, :3].reshape(-1, 3)*SCALE); soft = nd.gaussian_filter(out, AGAIN/STEP)      # the planes and blows cut the valleys' floors sharp again: filled once more where no stroke lies
        for i in range(0, len(out), 24):
            g = out[i:i+24]; k = np.argwhere(soft[i:i+24] < g-.002); k = k[np.abs(g[tuple(k.T)]) < .2]
            if not len(k): continue
            y = np.array(lo)+(k+[i, 0, 0])*STEP; w = np.min([np.clip((tree.query(y, distance_upper_bound=.7, workers=-1)[0]-.35)/.3, 0, 1)]+[np.clip((np.linalg.norm(y-q[:3], axis=1)-q[3])/.4, 0, 1) for q in KEEP+eyes], 0); old = g[tuple(k.T)]; g[tuple(k.T)] = (old+(soft[i:i+24][tuple(k.T)]-old)*w).astype(np.float32)
    pinch(out, np.array(lo))
    hold(out, np.array(lo), os.path.dirname(n_), HOLD[karat], stouter)
    return clay.Clay(out, lo, STEP)
if __name__ == '__main__':
    what, work, name, karat, out = sys.argv[1:6]; os.makedirs(out, exist_ok=True); t = time.time(); stl = f'{out}/{name}.stl'
    say = lambda *a: print(*a, f'[{time.time()-t:.0f} s, most {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1e6:.1f} GB]', flush=True)
    if what == 'skin':
        def sweep():      # each round of facets.even leaves a whole mesh in a reference cycle, and Python's collector does not know how big it is: 14 GB and killed without this
            while True: time.sleep(3); gc.collect()
        threading.Thread(target=sweep, daemon=True).start()
        f = form(f'{work}/cast_{name}.npz', int(karat[:-1]), STOUTER.get(name, ())); np.savez(f'{work}/metal_{name}.npz', f=f.field, step=f.step/SCALE, lo=np.array(f.lo)/SCALE); say('grid', f.field.shape, 'step', f.step); metal, report = locks.finish(f); say('locks.finish', report, 'closed', metal.is_watertight, 'size', metal.extents.round(2)); metal.export(stl); sys.exit()
    metal = trimesh.load(stl)
    if what == 'check':
        r, _ = castability.analyse(metal.triangles, kind='ornament', karat=int(karat[:-1]), scale=1.); json.dump(r, open(f'{out}/{name}_casting.json', 'w'), indent=1, default=str); say('casting', r['verdict'])
        for k, v in r['checks'].items(): print(' ', k, v['verdict'], *(v.get('reasons') or [])[:4], sep=' | ')
        for w in r.get('karat_warnings') or []: print('  soft gold:', w['text'])
    if what == 'sign': r = checklist.sign_off(metal, [], checklist.Order(kind='ornament', karat=karat, design=f'griffin head {name}', length_mm=LONG, crossbar=checklist.Crossbar(*BAR)), f'{out}/{name}', photo_stones=[], remarks=(f'Patches under 0.5 mm are raised edges (eye rings, brow edges, crest point, ear edges): no wall behind them is thin. Polisher: no wheel on the eye rings and the brow edges, both are only about 0.3 mm wide. The skin over the hollow is at least {HOLD[int(karat[:-1])]:.1f} mm everywhere.', f'Ordered at {LONG} mm, our size from the proportions in the photos: the museum gives 25.4 mm for this side.', OURS)); say('castable', r['castable'], 'grams', r['grams']); print('failing', *r['failing'], 'notes', *r['notes'], sep='\n  ')
