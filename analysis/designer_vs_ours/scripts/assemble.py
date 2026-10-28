"""Side-by-side sheets and 100 % crops (busiest area by local gradient energy) for the README."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
R, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)

def label(im, text):
    d = ImageDraw.Draw(im); d.rectangle([0, 0, 9 * len(text) + 16, 26], fill='white'); d.text((8, 7), text, fill='black')
    return im

def sbs(a, b, la, lb, w=800):
    A = Image.open(a).convert('RGB'); B = Image.open(b).convert('RGB') if b else None
    A = A.resize((w, int(A.height * w / A.width)))
    c = Image.new('RGB', (2 * w if B else w, A.height), 'white')
    c.paste(label(A, la), (0, 0))
    if B:
        c.paste(label(B.resize((w, A.height)), lb), (w, 0))
    return c

def busiest(img, size):
    g = np.asarray(img.convert('L').filter(ImageFilter.FIND_EDGES), float)
    k = size
    ii = np.pad(g, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    s = ii[k:, k:] - ii[:-k, k:] - ii[k:, :-k] + ii[:-k, :-k]
    y, x = np.unravel_index(np.argmax(s[::8, ::8]), s[::8, ::8].shape)
    return x * 8, y * 8

def pair_sheets(key, views, big_view='hero'):
    for v in views:
        sbs(R / f'r{key}/designer/{v}.png', R / f'r{key}/ours/{v}.png', f'designer {v}', f'ours {v}').save(
            OUT / f'{key}_{v}_sbs.jpg', quality=85)
    big = R / f'r{key}_big'
    if big.exists():
        D = Image.open(big / f'designer/{big_view}.png').convert('RGB'); O = Image.open(big / f'ours/{big_view}.png').convert('RGB')
        n = 600
        for who, img in (('designer', D), ('ours', O)):
            x, y = busiest(img, n)
            crop = img.crop((x, y, x + n, y + n))
            other = O if who == 'designer' else D   # the same window in the other render (same camera)
            pair = Image.new('RGB', (2 * n, n), 'white')
            pair.paste(label(crop, f'{who} busiest, 100% ({x},{y})'), (0, 0))
            pair.paste(label(other.crop((x, y, x + n, y + n)), f"{'ours' if who == 'designer' else 'designer'} same window"), (n, 0))
            pair.save(OUT / f'{key}_crop100_{who}_busiest.jpg', quality=88)


# usage: assemble.py RENDERS OUT key:view,view[:bigview] ...   (default: 011 and sun, hero/front/top)
specs = sys.argv[3:] or ['011:hero,front,top:hero', 'sun:hero,front,top:hero']
for sp in specs:
    k, vs, *bv = sp.split(':')
    pair_sheets(k, vs.split(','), bv[0] if bv else 'hero')
if not sys.argv[3:] and (R / 'rala').exists():
    for v in ('hero', 'front'):
        sbs(R / f'rala/designer/{v}.png', None, f'designer {v} (ours: none)', '').save(OUT / f'3alola_{v}.jpg', quality=85)
print('ok', sorted(p.name for p in OUT.iterdir()))
