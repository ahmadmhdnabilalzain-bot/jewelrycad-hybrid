"""91: stacked full-length strips (designer above, ours below), cropped to the metal, plus 100 % crops of the clasp end
and the middle from the 3000 px top view (same camera)."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
R, OUT = Path(sys.argv[1]), Path(sys.argv[2])
def label(im, t):
    d = ImageDraw.Draw(im); d.rectangle([0, 0, 9 * len(t) + 16, 26], fill='white'); d.text((8, 7), t, fill='black'); return im
def rows(img):
    m = np.asarray(img.convert('HSV'), float)[:, :, 1] > 70   # gold is saturated, the studio grey is not
    ys = np.where(m.any(1))[0]; xs = np.where(m.any(0))[0]
    return ys.min(), ys.max(), xs.min(), xs.max()
for v, big in (('hero', R / 'r91'), ('top', R / 'r91')):
    D = Image.open(big / f'designer/{v}.png').convert('RGB'); O = Image.open(big / f'ours/{v}.png').convert('RGB')
    bd, bo = rows(D), rows(O)
    y0, y1 = min(bd[0], bo[0]) - 10, max(bd[1], bo[1]) + 10; x0, x1 = min(bd[2], bo[2]) - 10, max(bd[3], bo[3]) + 10
    a, b = D.crop((x0, y0, x1, y1)), O.crop((x0, y0, x1, y1))
    c = Image.new('RGB', (a.width, 2 * a.height + 6), 'white'); c.paste(label(a, f'designer {v}'), (0, 0)); c.paste(label(b, f'ours {v}'), (0, a.height + 6))
    if c.width > 1600: c = c.resize((1600, int(c.height * 1600 / c.width)))
    c.save(OUT / f'91_{v}_stack.jpg', quality=85)
D = Image.open(R / 'r91_big/designer/top.png').convert('RGB'); O = Image.open(R / 'r91_big/ours/top.png').convert('RGB')
bd, bo = rows(D), rows(O); n = 600
yc = (bd[0] + bd[1]) // 2
for name, x in (('middle', (bd[2] + bd[3]) // 2 - n // 2), ('designer_clasp_end', bd[3] - n + 20), ('ours_clasp_end', bo[3] - n + 20)):
    pair = Image.new('RGB', (2 * n, n), 'white')
    pair.paste(label(D.crop((x, yc - n // 2, x + n, yc + n // 2)), f'designer {name}, 100%'), (0, 0))
    pair.paste(label(O.crop((x, yc - n // 2, x + n, yc + n // 2)), f'ours same window'), (n, 0))
    pair.save(OUT / f'91_crop100_{name}.jpg', quality=88)
print('ok')
