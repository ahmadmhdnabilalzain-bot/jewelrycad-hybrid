"""The judge's lines, measured on photo and clay from the same camera (mm): ../../.venv/bin/python checks/judge_lines.py PHOTOS"""
import sys
sys.path.insert(0, '.')
import numpy as np
import cams, form, look, place
from scipy.spatial import cKDTree

folder = sys.argv[1]
C, mesh, shape = cams.load(), form.build(.1).mesh(), {}
for v in 'FLRQ':
    d, a, b, m, on = look.miss(mesh, C[v], v, folder)
    shape[v] = a, b, m, on, d
k = {**look.MM, 'Q': look.MM['Q'] / 1.107}


def miss(name, v, x0, y0, x1, y1):
    a, b, *_ = shape[v]
    s = 1.107 if v == 'Q' else 1
    box = lambda e: e[(e[:, 1] > x0 * s) & (e[:, 1] < x1 * s) & (e[:, 0] > y0 * s) & (e[:, 0] < y1 * s)]
    e = cKDTree(b).query(box(a))[0] / look.MM[v]
    print(f'{name:44} {v}  median {np.median(e):.2f}  worst {e.max():.2f}')


def span(name, v, row=None, col=None, lo=0, hi=9999):
    out = []
    for q in shape[v][2:4]:
        i = np.where(q[row] if row is not None else q[:, col])[0]
        i = i[(i > lo) & (i < hi)]
        out.append((i.min(), i.max()))
    (a, b), (c, d) = out
    print(f'{name:44} {v}  photo {(b - a) / k[v]:.2f}  clay {(d - c) / k[v]:.2f}; edges off by {(c - a) / k[v]:+.2f} and {(d - b) / k[v]:+.2f}')


miss('- horn, lower outer edge', 'F', 130, 930, 330, 1290), miss('- horn, lower outer edge', 'R', 300, 900, 900, 1300)
miss('- horn, upper arm', 'F', 150, 440, 540, 700), miss('- horn, upper arm', 'R', 290, 500, 680, 900)
miss('- horn, tip', 'F', 330, 1290, 430, 1360), miss('- horn, tip', 'R', 1040, 1290, 1160, 1340), miss('- horn, tip', 'Q', 170, 1980, 280, 2100)
miss('+ horn, upper arm', 'F', 850, 450, 1210, 700), miss('+ horn, outer edge', 'L', 670, 490, 1100, 1250), miss('+ horn, tip', 'F', 1000, 1200, 1090, 1260)
miss('ring, back edge', 'L', 1200, 330, 1400, 760), miss('ring, back edge', 'R', 10, 350, 200, 800)
span('disc, height at its middle (first is the top)', 'L', col=1200, hi=215), span('disc, height at its middle', 'F', col=663, hi=70)
for r in (300, 340, 380):
    span(f'hood, width at row {r}', 'F', row=r, lo=450, hi=900)
miss('chin tab', 'L', 150, 1335, 310, 1395), miss('chin tab', 'F', 650, 1365, 770, 1400)
on, n, p = look.see(mesh, C['F'], 'F', look.BOX['F'][0])
x = np.full((*on.shape, 3), np.nan)
x[on] = np.where(p[:, 2:] > 1, p, np.nan)                 # the face only, not the ear behind it
head = [(y, np.nanmin(x[y, 420:700, 0])) for y in range(640, 800) if np.isfinite(x[y, 420:700, 0]).any()]
y = min(head, key=lambda q: q[1])
print(f'brow, widest on the - side: photo x -7.1 at row 738; clay x {y[1]:.2f} at row {y[0]} ({(y[0] - 738) / 37.7:+.2f} mm down)')
for v, name, photo in (('L', 'brow edge above the eye, +', [(588, 755), (558, 766), (527, 775)]), ('R', 'brow edge above the eye, -', [(774, 764), (802, 769), (831, 775)])):
    q, n2 = form.at(form.build(.15), v, photo)
    print(name, 'x on the clay', q[:, 0].round(2), '; from photo pairs', '6.8 6.9 6.9' if v == 'L' else '-7.1 -6.7 -6.3')
