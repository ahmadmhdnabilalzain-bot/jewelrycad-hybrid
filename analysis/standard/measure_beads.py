"""Beads and seats of a designer's cluster head built from separate shells: sizes against the seat mouth.

    uv run python analysis/standard/measure_beads.py FILE.stl ...      # the numbers in beads.md
"""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))
import seats


def shells(m):
    for c in m.split(only_watertight=False):
        yield c, (2 - c.euler_number) // 2

def bead(c):
    v = c.vertices - c.vertices.mean(0); _, _, vt = np.linalg.svd(v, full_matrices=False); a = vt[0] * np.sign(vt[0][2])
    t = v @ a; r = np.linalg.norm(v - np.outer(t, a), axis=1)
    if np.ptp(t) < 1.3 * 2 * r.max(): return None
    tip = c.vertices[np.argmax(c.vertices[:, 2])]
    head = c.vertices[t > t.max() - r.max()].mean(0)
    if not .35 <= 2 * r.max() <= .9 or a[2] < np.cos(np.radians(25)): return None
    return {'d': 2 * r.max(), 'xy': head[:2], 'tip': c.bounds[1, 2], 'tilt': np.degrees(np.arccos(min(1, a[2])))}

def seat(c):
    zt = c.bounds[1, 2]
    sec = c.section(plane_origin=(0, 0, zt - .015), plane_normal=(0, 0, 1))
    if sec is None: return None
    loops = []
    for l in sec.discrete:
        q = np.asarray(l)[:, :2]; x, y = q[:, 0], q[:, 1]
        area = .5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))); centre = (q.max(0) + q.min(0)) / 2
        rad = np.linalg.norm(q - centre, axis=1)
        loops.append((2 * np.sqrt(area / np.pi), centre, rad.std() / rad.mean()))
    if len(loops) < 2: return None
    loops.sort(key=lambda l: l[0])
    d, centre, rough = loops[0]
    if rough > .05 or not .6 < d < 4: return None
    return {'d': d, 'xy': centre, 'z': zt, 'wall': (loops[-1][0] - d) / 2}

out = {}
for p in map(Path, sys.argv[1:]):
    m = trimesh.load(p); B, H = [], []
    for c, g in shells(m):
        if max(c.extents) > 3.5: continue
        if g == 0 and (b := bead(c)): B.append(b)
        elif g == 1 and (s := seat(c)): H.append(s)
    res = []
    for h in H:
        d = h['d']; near = []
        for b in B:
            v = b['xy'] - h['xy']; dist = np.linalg.norm(v)
            if b['tip'] > h['z'] - .05 and d * .3 < dist < d / 2 + b['d'] / 2 + .12: near.append((np.arctan2(v[1], v[0]), dist, b))
        if not near: res.append({'d': d, 'n': 0}); continue
        near.sort(key=lambda t: t[0])
        ang = np.array([t[0] for t in near]); half = np.array([np.arcsin(min(1, t[2]['d'] / 2 / t[1])) for t in near])
        gap = np.diff(np.r_[ang, ang[0] + 2 * np.pi]); bare = gap - half - np.roll(half, -1)
        table = h['z'] + seats.GEM['girdle'] * d + seats.crown_height(d)
        res.append({'d': d, 'n': len(near), 'bead': [t[2]['d'] for t in near], 'reach': [d / 2 + t[2]['d'] / 2 - t[1] for t in near],
                    'tip': [t[2]['tip'] - table for t in near], 'arc': float(np.degrees(bare.max())) if len(near) > 1 else None, 'wall': h['wall']})
    out[p.stem] = {'beads': [b['d'] for b in B], 'seats': res}
    md = lambda a: f'{np.median(a):.2f} ({np.min(a):.2f}-{np.max(a):.2f})' if len(a) else '-'
    held = [r for r in res if r['n']]
    print(p.stem, f'| bead shells {len(B)} d {md([b["d"] for b in B])} tilt {md([b["tilt"] for b in B])} | seats {len(H)} mouth {md([h["d"] for h in H])}')
    print('     held seats', len(held), 'beads per seat', md([r['n'] for r in held]), 'bead/mouth', md([x / r['d'] for r in held for x in r['bead']]),
          'reach mm', md([x for r in held for x in r['reach']]), 'tip-table mm', md([x for r in held for x in r['tip']]),
          '/d', md([x / r['d'] for r in held for x in r['tip']]), 'arc', md([r['arc'] for r in held if r['arc'] is not None]), flush=True)
