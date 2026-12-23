"""Groove, petal, scale and eye depths on four figurative practice meshes (training-data-v1, training_originals.zip).

usage: uv run python grooves.py <folder holding the STLs> <output folder>
Section lines are pixel coordinates of the height maps this writes; *_lines.png shows where they fall.
"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.signal import find_peaks

T, OUT = Path(sys.argv[1]), Path(sys.argv[2])
STL = {'panther': '03.stl', 'dragon': 'dragon.stl', 'sunflower': '1.stl', 'scroll': 'drnGNf.stl'}
PX = 0.045
STEP = 0.02  # mm between samples

for name, mode in (('panther', 'front'), ('dragon', 'top'), ('sunflower', 'top'), ('scroll', 'wrap')):
    p = trimesh.sample.sample_surface(trimesh.load(T / STL[name]), 6_000_000, seed=0)[0].astype(np.float32)
    x, y, z = p.T
    if mode == 'front':
        keep = (x < x.min() + 8) & (z > 0)
        u, v, h = y[keep], -z[keep], -x[keep]
    elif mode == 'top':
        keep = z > z.max() - 0.45 * (z.max() - z.min())
        u, v, h = x[keep], y[keep], z[keep]
    else:
        r = np.hypot(x, z); R = np.percentile(r, 80)
        u, v, h = np.arctan2(x, z) * R, y, r
        print(name, 'unwrap radius', round(float(R), 2))
    iu = ((u - u.min()) / PX).astype(int); iv = ((v - v.min()) / PX).astype(int)
    H = np.full((iv.max() + 1, iu.max() + 1), -1e9, np.float32)
    np.maximum.at(H, (iv, iu), h.astype(np.float32))
    hole = H < -1e8
    filled = ndi.grey_closing(np.where(hole, -1e9, H), size=3)
    H = np.where(hole, filled, H); H[H < -1e8] = np.nan
    med = ndi.median_filter(np.nan_to_num(H, nan=-1e3), size=3); H = np.where(np.isnan(H), H, med); H[H < -100] = np.nan
    np.save(OUT / f'{name}_H.npy', H)
    A = np.nan_to_num(H, nan=np.nanmin(H) - 1)
    gy, gx = np.gradient(A, PX)
    n = np.dstack([-gx, -gy, np.ones_like(A)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    light = np.array([-0.5, -0.6, 0.62]); light /= np.linalg.norm(light)
    s = (np.clip(n @ light, 0, 1) * 235 + 20).astype(np.uint8); s[np.isnan(H)] = 255
    im = Image.fromarray(s).convert('RGB')
    d = ImageDraw.Draw(im)
    for k in range(0, H.shape[1], 100):
        d.line([(k, 0), (k, 12)], fill='red'); d.text((k + 2, 12), str(k), fill='red')
    for k in range(100, H.shape[0], 100):
        d.line([(0, k), (12, k)], fill='red'); d.text((14, k - 5), str(k), fill='red')
    im.save(OUT / f'{name}.png'); print(name, H.shape)

def arc(cx, cy, r, a0, a1):
    a = np.radians(np.linspace(a0, a1, 40)); return list(zip(cx + r * np.cos(a), cy + r * np.sin(a)))

SETS = {  # feature: (model, [polylines in height-map pixels], min prominence mm, quadratic detrend)
    'toe': ('panther', [[(28,158),(50,157),(72,148),(94,132)], [(30,166),(52,165),(76,155),(100,138)], [(32,150),(50,148),(68,140),(88,126)],
                        [(150,160),(172,171),(196,165),(216,142)], [(154,150),(174,160),(196,154),(214,132)]], 0.04, False),
    'petal': ('sunflower', [arc(245, 172, r, 125, 295) for r in (80, 86, 92, 98, 104)], 0.04, False),
    'granule': ('sunflower', [[(215, y), (278, y)] for y in (152, 162, 172, 182, 192)], 0.04, False),
    'scale': ('dragon', [[(28,185),(72,110)], [(35,205),(85,115)], [(20,165),(60,105)], [(50,215),(92,135)], [(32,230),(62,170)]], 0.03, True),
    'scroll': ('scroll', [[(x, 36), (x, 166)] for x in (85, 120, 175, 330, 600)], 0.04, False),
}

def profile(H, pts):
    out = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(int(np.hypot(x1 - x0, y1 - y0) * PX / STEP), 2)
        t = np.linspace(0, 1, n, endpoint=False)
        out.append(ndi.map_coordinates(H, [y0 + t * (y1 - y0), x0 + t * (x1 - x0)], order=1, mode='nearest'))
    return np.concatenate(out)

rows = {}
for feat, (model, lines, minp, detrend) in SETS.items():
    H = np.load(OUT / f'{model}_H.npy'); H = np.nan_to_num(H, nan=np.nanmin(H))
    im = Image.open(OUT / f'{model}.png').convert('RGB'); d = ImageDraw.Draw(im)
    g, crest = [], []
    for k, pts in enumerate(lines):
        d.line([tuple(map(float, p)) for p in pts], fill=(255, 0, 0), width=1)
        h = profile(H, pts).astype(float)
        if detrend:
            s = np.arange(len(h)); h = h - np.polyval(np.polyfit(s, h, 2), s)
        low, info = find_peaks(-h, prominence=minp)
        for i, p, lb, rb in zip(low, info['prominences'], info['left_bases'], info['right_bases']):
            lc = max(int(i) - 60, int(lb)) + int(np.argmax(h[max(int(i) - 60, int(lb)):i + 1]))
            rc = i + int(np.argmax(h[i:min(int(rb), int(i) + 60) + 1]))
            w = (rc - lc) * STEP
            if not 0.1 <= w <= 2.0 or p > 1.5:  # a gap or a through-hole, not a groove
                continue
            g.append((k, round(float(p), 3), round(float(w), 3), round(float(2 * np.degrees(np.arctan(w / 2 / p))), 1)))
            for c in (lc, rc):
                if 6 <= c < len(h) - 6:
                    a = np.polyfit(np.arange(-6, 7) * STEP, h[c - 6:c + 7], 2)[0]
                    if a < -0.05:
                        crest.append(-1 / (2 * a))
    im.save(OUT / f'{feat}_lines.png')
    D, W, A = (np.array([r[i] for r in g]) for i in (1, 2, 3))
    f = lambda v: f'{np.median(v):.2f} ({np.percentile(v, 10):.2f}-{np.percentile(v, 90):.2f})'
    print(f'{feat}: lines {len(lines)} grooves {len(g)} depth {f(D)} width {f(W)} depth/width {f(D / W)} angle {np.median(A):.0f} crest_r {f(np.array(crest))} n={len(crest)}')
    rows[feat] = dict(grooves=g, crest_radius_mm=[round(float(c), 3) for c in crest])
json.dump(rows, open(OUT / 'grooves.json', 'w'))

H = np.load(OUT / 'panther_H.npy')
for name, xs, y0, y1 in (('left', (110, 113, 116), 36, 66), ('right', (160, 163, 166), 42, 74)):
    for x in xs:
        h = profile(H, [(x, y0), (x, y1)])
        print(name, x, ' '.join(f'{v:.2f}' for v in (h - h.min())[::4]))
