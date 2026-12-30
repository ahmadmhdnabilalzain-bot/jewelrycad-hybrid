"""Quick bench for one form at a time: every stage of the build kept on disk under a key of the code it uses, so a change rebuilds only what comes
after it; crops of photo | before | after, in matt clay and in the photo's own light (`metal`: the photo's median colour for every direction of skin,
read once on the state before).

    PYTHONPATH=. python checks/kit/stage.py out.jpg "[('F',460,680,960,1000)]" [last stage] [step]       with PHOTOS and CACHE set"""
import hashlib, inspect, os, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
import cams, form, look, traces
from clay import Clay
from marks import _AT

C, PHOTOS, CACHE = cams.load(), os.environ['PHOTOS'], Path(os.environ['CACHE'])


def code(f, seen):
    if id(f) in seen:
        return ''
    seen.add(id(f))
    s, names, todo = inspect.getsource(f), set(), [f.__code__]
    while todo:
        k = todo.pop()
        names |= set(k.co_names)
        todo += [q for q in k.co_consts if inspect.iscode(q)]
    for n in sorted(names):
        v = getattr(form, n, None)
        if inspect.isfunction(v) and v.__module__ == 'form':
            s += code(v, seen)
        elif n.isupper() and v is not None and n not in ('CAM', 'HERE'):
            s += n + repr(v)
        if inspect.isfunction(getattr(Clay, n, None)):
            s += code(getattr(Clay, n), seen)
    return s


def build(last=None, step=.1):
    key, field, c = str(step), None, form.block(step)
    for name, f in form.STAGES:
        key = hashlib.md5((key + name + code(getattr(f, 'func', f), set()) + repr(getattr(f, 'keywords', '')) + ''.join((form.HERE / q).read_text() for q in ('horns.json', 'roots.json') if 'horn' in name)).encode()).hexdigest()
        p = CACHE / f'{name}_{key[:12]}.npy'
        if p.exists():
            field = p
        else:
            if field is not None:
                c.f = np.load(field)
            f(c)
            np.save(p, c.f)
            print('built', name, flush=True)
            field = p
        if name == last:
            break
    c.f = np.load(field)
    return c


def metal(before):
    """view -> 65 x 65 colours over the skin's direction as the camera sees it."""
    out = {}
    mesh = before.mesh()
    for v in 'FLRQ':
        x, y, k = _AT[v]
        w, h = look.BOX[v]
        on, n, p = look.see(mesh, C[v], v, w)
        a = nd.gaussian_filter(np.asarray(traces.photo(v, PHOTOS).crop((x, y, int(x + w * k), int(y + h * k))).resize((w, h), 3)).astype(float), (1.5, 1.5, 0))
        ok = (a[..., 0] - a[..., 2] > 26)[on]
        n = (n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)) @ C[v].R.T
        i = np.clip(((n[ok, :2] + 1) * 32).round().astype(int), 0, 64)
        s, m = np.zeros((65, 65, 3)), np.zeros((65, 65))
        np.add.at(s, tuple(i.T), a[on][ok]), np.add.at(m, tuple(i.T), 1)
        c, t = np.zeros((65, 65, 3)), np.zeros((65, 65))
        for b in (1.2, 3, 8):
            q = nd.gaussian_filter(m, b)
            g = nd.gaussian_filter(s, (b, b, 0)) / np.maximum(q, 1e-9)[..., None]
            u = np.clip(q / 3, 0, 1) * (1 - t)
            c += g * u[..., None]
            t += u
        out[v] = c / np.maximum(t, 1e-6)[..., None]
    return out


def lit(c, mesh, view, wide, box, cap):
    on, n, p = look.see(mesh, C[view], view, wide, box)
    n = (n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)) @ C[view].R.T
    a = np.stack([nd.map_coordinates(cap[view][..., k], (n[:, :2].T + 1) * 32, order=1, mode='nearest') for k in range(3)], 1)
    shut = np.zeros(len(p))
    N = n @ C[view].R
    for r in (.3, .7, 1.2):
        shut += np.clip(r - nd.map_coordinates(c.f, ((p + N * r - c.lo) / c.step).T, order=1, mode='nearest'), 0, r) / r / 3
    out = np.full((*on.shape, 3), 175.)
    out[on] = a * (1 - .65 * shut)[:, None] ** [1, 1.15, 1.4]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def grid(im, box):
    d, s = ImageDraw.Draw(im), im.width / (box[2] - box[0])
    w = box[2] - box[0]
    m = 20 if w < 260 else 50 if w < 700 else 200
    for t in range((box[0] // m + 1) * m, box[2], m):
        d.line([((t - box[0]) * s, 0), ((t - box[0]) * s, 9)], fill=(0, 90, 255), width=2), d.text(((t - box[0]) * s + 3, 1), str(t), fill=(0, 0, 255))
    for t in range((box[1] // m + 1) * m, box[3], m):
        d.line([(0, (t - box[1]) * s), (9, (t - box[1]) * s)], fill=(0, 90, 255), width=2), d.text((11, (t - box[1]) * s - 5), str(t), fill=(0, 0, 255))
    return im


def rim(v):
    p = CACHE / f'rim_{v}.npy'
    if not p.exists():
        x, y, k = _AT[v]
        m = traces.mask(v, PHOTOS)
        np.save(p, (np.argwhere(m ^ nd.binary_erosion(m, border_value=1))[:, ::-1] - [x, y]) / k)
    return np.load(p)


def lined(im, v, b):
    a, s = np.asarray(im).copy(), im.width / (b[2] - b[0])
    q = ((rim(v) - b[:2]) * s).astype(int)
    q = q[(q > 0).all(1) & (q[:, 0] < im.width - 1) & (q[:, 1] < im.height - 1)]
    a[q[:, 1], q[:, 0]] = a[q[:, 1] + 1, q[:, 0]] = (230, 0, 60)
    return Image.fromarray(a)


def sheet(states, boxes, out, cap, wide=560, marks=True, ways='cm'):
    rows, ms = [], [s.mesh() for s in states]
    for v, *b in boxes:
        x, y, k = _AT[v]
        h = int((b[3] - b[1]) * wide / (b[2] - b[0]))
        im = traces.photo(v, PHOTOS).crop((int(x + b[0] * k), int(y + b[1] * k), int(x + b[2] * k), int(y + b[3] * k))).resize((wide, h), 3)
        row = [grid(im, b) if marks else im]
        for way in ways:
            for s, m in zip(states, ms):
                q = look.clay(s, m, C[v], v, wide, b)[0] if way == 'c' else lit(s, m, v, wide, b, cap)
                if way == 'c' and s is states[-1] and marks:
                    q = lined(q, v, b)
                row.append(grid(q, b) if marks else q)
        rows.append(row)
    o = Image.new('RGB', (len(rows[0]) * (wide + 6), sum(r[0].height + 6 for r in rows)), 'white')
    y = 0
    for r in rows:
        for i, q in enumerate(r):
            o.paste(q, (i * (wide + 6), y))
        y += r[0].height + 6
    o.save(out, quality=92)


def old(step=.1):
    c = form.block(step)
    c.f = np.load(CACHE / 'old.npy')
    return c


if __name__ == '__main__':
    now = build(sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != '-' else None)
    if not (CACHE / 'old.npy').exists():
        np.save(CACHE / 'old.npy', now.f)
    if not (CACHE / 'cap.npz').exists():
        np.savez(CACHE / 'cap.npz', **metal(old()))
    sheet([old(), now], eval(sys.argv[2]), sys.argv[1], np.load(CACHE / 'cap.npz'))
