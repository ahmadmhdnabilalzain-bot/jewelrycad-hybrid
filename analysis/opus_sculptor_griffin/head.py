"""The masses in clay.   head.py <work folder with masks.npz>   -> <folder>/core.ply; about a minute"""
import sys, time, numpy as np
from relief import *
from loft import loft
from base import edge_px, over_px, store
from marks import MARKS
from cams import meet
from lines import S, ONE, H, W, height
def dense3(q, gap=.06):
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; s, i = np.unique(s, return_index=True); u = np.linspace(0, s[-1], max(8, int(s[-1]/gap))); return np.stack([np.interp(u, s, q[i, k]) for k in range(3)], 1)
OFF = ('ear', 'crest')
if __name__ == '__main__':
    t = time.time(); D = sys.argv[1]; M = np.load(f'{D}/masks.npz'); M = {v: M[v] for v in 'FRLB'}; plain = loft(.2)
    L = {n: p for n, (k, p) in lines(body=plain).items() if not n.startswith(OFF)}; P = np.concatenate(list(L.values())); e = edge_px(M, 'core', calm=dict(F=9, B=9)); w = np.ones(len(P))
    # marks measured on open skin between the lines, held firmly; the beak's left flank has none, so the right one's are carried over at half strength (a guess, named in README)
    Q = np.array([meet(C, MARKS[n])[0] for n in ('beak scratch R', 'lip dashes R', 'lip chip', 'cheek groove head L', 'cheek groove head R', 'eye L middle', 'eye R middle')]); Q = np.r_[Q, Q[:2]*[1, 1, -1]+[0, 0, -.1]]; P = np.r_[Q, P]; w = np.r_[np.full(7, 5.), np.full(2, 1.2), w]
    v, f = mesh_of(plain, .6); k = thin(P, .6); v = even(pull(v, f, P[k], np.where(w[k] > 1, w[k], .6), e, C, 400, 5, over=over_px()), f, 3); k = thin(P, .4)
    v = even(pull(v, f, P[k], np.where(w[k] > 1, w[k], .5), e, C, 60, 4, over=over_px()), f, 3); print('calm mass', misses(v, f, P, e, C), round(time.time()-t), flush=True); store(D, 'calm', v, f)
    v, f = split(v, f); k = thin(P, .3); v = even(pull(v, f, P[k], np.where(w[k] > 1, w[k], .5), e, C, 15, 3, over=over_px()), f, 2); print('mass', len(v), misses(v, f, P, e, C), round(time.time()-t), flush=True); store(D, 'core', v, f)
    F = field(v, f, .15); T = {}
    for n, p in L.items():
        if H.get(n): T[n] = foot(F, p[np.isfinite(p[:, 0])], 0), H[n]
    for n, (k, view, px, h) in ONE.items(): T[n] = laid(F, {view: px}, 0), h
    def smooth(p): return nd.gaussian_filter1d(dense3(p), 6, axis=0, mode='nearest')
    np.savez(f'{D}/lips.npz', **{n: smooth(foot(F, L[n][np.isfinite(L[n][:, 0])], -r)) for n, r in (('jaw R edge', .3), ('jaw L edge', .3), ('lip R lower edge', .28), ('lip L lower edge', .28))})
    out = {}
    for n, (q, h) in T.items():
        q = nd.gaussian_filter1d(dense3(q), 5, axis=0, mode='nearest')
        out[n] = np.r_[q, [[height(n, h), W.get(n, .4 if h > 0 else .3), 0]]]
    np.savez(f'{D}/relief.npz', **out); print(len(out), 'rolls and grooves laid', round(time.time()-t))
