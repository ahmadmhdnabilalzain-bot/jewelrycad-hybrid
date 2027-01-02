"""Every photo beside the clay from the same camera, and how far the outlines miss each other.

    ../../.venv/bin/python look.py folder_of_photos out.jpg [step mm = .1] [F|L|R|Q ...]
"""
import sys
import time

import numba as nb
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree

import cams
import form
import traces
from marks import _AT

BOX = {'F': (1380, 1410), 'L': (1400, 1420), 'R': (1300, 1370), 'Q': (1680, 2204)}
MM = {'F': 37.7, 'L': 41.6, 'R': 38.1, 'Q': 57.2}


@nb.njit(cache=True)
def raster(px, z, faces, w, h):
    zb, who = np.full((h, w), -1e30), np.full((h, w), -1)
    bar = np.zeros((h, w, 2), np.float32)
    for f in range(len(faces)):
        i, j, k = faces[f]
        x0, y0, x1, y1, x2, y2 = px[i, 0], px[i, 1], px[j, 0], px[j, 1], px[k, 0], px[k, 1]
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12:
            continue
        for y in range(max(int(np.ceil(min(y0, y1, y2))), 0), min(int(max(y0, y1, y2)), h - 1) + 1):
            for x in range(max(int(np.ceil(min(x0, x1, x2))), 0), min(int(max(x0, x1, x2)), w - 1) + 1):
                a = ((y1 - y2) * (x - x2) + (x2 - x1) * (y - y2)) / den
                b = ((y2 - y0) * (x - x2) + (x0 - x2) * (y - y2)) / den
                if a < -1e-6 or b < -1e-6 or a + b > 1 + 1e-6:
                    continue
                q = a * z[i] + b * z[j] + (1 - a - b) * z[k]
                if q > zb[y, x]:
                    zb[y, x], who[y, x] = q, f
                    bar[y, x, 0], bar[y, x, 1] = a, b
    return who, bar


def see(mesh, cam, view, wide, box=None):
    """The clay's normals and places from a photo's camera, in the crop's frame `wide` px across."""
    v, F, n = mesh
    x, y, k = _AT[view]
    b = box or (0, 0, *BOX[view])
    scale = wide / (b[2] - b[0])
    px, z = cam.project(v)
    px = ((px - [x, y]) / k - b[:2]) * scale
    who, bar = raster(px, z, F.astype(np.int64), wide, int((b[3] - b[1]) * scale))
    on = who >= 0
    f, w = F[who[on]], np.column_stack([bar[on], 1 - bar[on].sum(1)])[..., None]
    return on, (n[f] * w).sum(1), (v[f] * w).sum(1)


def clay(c, mesh, cam, view, wide, box=None):
    on, n, p = see(mesh, cam, view, wide, box)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    m = n @ cam.R.T
    light = np.array([-.45, .7, .55]) / np.linalg.norm([-.45, .7, .55])
    lit = np.clip(m @ light, 0, 1) * .62 + (m[:, 1] * .5 + .5) * .18 + np.clip(m[:, 2], 0, 1) * .22
    shut = np.zeros(len(p))
    for r in (.3, .7, 1.2):                                 # corners that see little of the sky
        q = (p + n * r - c.lo) / c.step
        shut += np.clip(r - nd.map_coordinates(c.f, q.T, order=1, mode='nearest'), 0, r) / r / 3
    lit *= 1 - .6 * shut
    out = np.full((*on.shape, 3), 246.)
    out[on] = np.clip(lit, 0, 1)[:, None] ** .9 * [222, 208, 194] + 14
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), on


def miss(mesh, cam, view, folder):
    """The photo's outline against the clay's, both ways, mm (openings included)."""
    x, y, k = _AT[view]
    w, h = BOX[view]
    m = traces.mask(view, folder)[int(y):int(y + h * k), int(x):int(x + w * k)]
    on = see(mesh, cam, view, m.shape[1])[0][:m.shape[0]]
    m = m[:on.shape[0]]
    keep = np.ones(m.shape, bool)                          # not judged where the stand touches the outline, or in a named shadow
    from skimage.draw import polygon
    for q in traces.STAND[view] + traces.SHADOW[view]:
        q = (np.array(q, float)) * k
        r, c = polygon(q[:, 1], q[:, 0], m.shape)
        keep[r, c] = False
    keep = ~nd.binary_dilation(~keep, iterations=10)
    rim = lambda a: np.argwhere((a ^ nd.binary_erosion(a, border_value=1)) & keep)
    a, b = rim(m), rim(on)
    d = cKDTree(b).query(a)[0] / MM[view], cKDTree(a).query(b)[0] / MM[view]
    return d, a, b, m, on


def main(folder, out, step='.1', *views):
    t = time.time()
    c = form.build(float(step))
    mesh = c.mesh()
    C = cams.load()
    v, F, _ = mesh
    vol = abs(np.einsum('ij,ij->i', v[F[:, 0]], np.cross(v[F[:, 1]], v[F[:, 2]])).sum() / 6)
    ends = np.ptp(v, axis=0)
    print(f'size x y z {ends.round(1)} mm, volume {vol / 1000:.2f} cm3, {vol / 1000 * 17:.0f} to {vol / 1000 * 19:.0f} g if solid gold (recorded 65 g)')
    cells = []
    wide = 1500
    for view in views or 'FLRQ':
        (d1, d2), a, b, m, on = miss(mesh, C[view], view, folder)
        e = np.r_[d1, d2]
        print(f'{view} outline miss: median {np.median(e):.2f}  90 % under {np.percentile(e, 90):.2f}  worst {e.max():.2f} mm')
        k = _AT[view][2]
        far = np.vstack([a[d1 > .6], b[d2 > .6]])
        dots = np.zeros(m.shape, bool)
        dots[np.clip(far[:, 0], 0, m.shape[0] - 1), np.clip(far[:, 1], 0, m.shape[1] - 1)] = True
        lab, n = nd.label(nd.binary_dilation(dots, iterations=8))
        print('   over .6 mm at (crop px):', ', '.join(f'{int(x / k)},{int(y / k)} ({(lab == i + 1)[dots].sum() / MM[view]:.0f} mm long)' for i, (y, x) in enumerate(nd.center_of_mass(dots, lab, range(1, n + 1)))) or 'nowhere')
        x, y, k = _AT[view]
        w, h = BOX[view]
        im = traces.photo(view, folder).crop((x, y, int(x + w * k), int(y + h * k)))
        pic = clay(c, mesh, C[view], view, wide)[0]
        im = im.resize(pic.size, Image.LANCZOS)
        q = np.asarray(pic).copy()
        lines = q.copy()
        for r, col in ((a, (230, 0, 60)),):
            r = (r / k * wide / w).astype(int)
            for dy in range(-1, 2):
                for dx in range(-1, 2):
                    lines[np.clip(r[:, 0] + dy, 0, q.shape[0] - 1), np.clip(r[:, 1] + dx, 0, q.shape[1] - 1)] = col
        cells.append((im, pic, Image.fromarray(lines)))
    names = dict(F='front', L='left_profile', R='right_profile', Q='three_quarter')
    base = out.rsplit('.', 1)[0]
    for view, q in zip(views or 'FLRQ', cells):               # the judges' pictures: photo | clay, 3000 px wide
        o = Image.new('RGB', (2 * wide + 12, q[0].height), 'white')
        o.paste(q[0], (0, 0)), o.paste(q[1], (wide + 12, 0))
        o.save(f'{base}_{names[view]}.jpg', quality=90)
    for n, name in ((1, out), (2, out.rsplit('.', 1)[0] + '_lines.jpg')):
        o = Image.new('RGB', (2 * wide + 12, sum(q[0].height + 12 for q in cells)), 'white')
        y = 0
        for q in cells:
            o.paste(q[0], (0, y)), o.paste(q[n], (wide + 12, y))
            y += q[0].height + 12
        o.save(name, quality=91)
    print('all', round(time.time() - t, 1), 's')


if __name__ == '__main__':
    main(*sys.argv[1:])
