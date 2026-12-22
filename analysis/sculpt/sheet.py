"""Side-by-side sheet of figure-ring meshes, no GPU and no OpenGL (a numba z-buffer rasteriser):

    uv run python analysis/sculpt/sheet.py OUT.jpg label=path[,label=path...] [--photo P]

One row per view (3/4 hero, side along the finger axis, top), columns photo | each mesh (STL/PLY/GLB), 600 px tiles,
orthographic, one camera and one mm scale for every mesh (fitted to their joint bounds).

Frames (ring frame: finger axis Y, head +Z, mm). Per path, `@keep`, `@align` or (default) auto:
- GLB: analysis/finish/prep.prepare (the job's load + repair + ring frame at US 7); cached in $SHEET_CACHE (~2 min, ~6 GB first time);
- STL/PLY already in ring frame (a bore of finger size centred on the Y axis): used as is;
- otherwise (designer files): pipeline.canonicalise, else sculpt.figure_frame's bore. Its turn about the finger axis
  and the sense of that axis are then matched to the first GLB, else the first mesh that needed no alignment
  (chamfer distance); a file already in ring frame gets at most a half turn about Z, when that fits clearly better.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import numpy as np  # noqa: E402
import trimesh  # noqa: E402
from numba import njit  # noqa: E402

TILE, SS = 600, 2
BG = 255
GOLD = np.array([0.93, 0.73, 0.38])
# (name, direction from the piece to the camera, up)
VIEWS = [('3/4 hero', (0.55, -0.68, 0.48), (0, 0, 1)),
         ('side', (0.0, -1.0, 0.0), (0, 0, 1)),
         ('top', (0.0, 0.0, 1.0), (0, 1, 0))]


# ---------------------------------------------------------------- loading and frames

def load_mesh(path) -> trimesh.Trimesh:
    """Geometry only, vertices merged (STL soup, GLB texture seams)."""
    m = trimesh.load(str(path), force='mesh', process=False)
    out = trimesh.Trimesh(np.asarray(m.vertices, np.float64), np.asarray(m.faces), process=False)
    out.merge_vertices()
    return out


def light_copy(m: trimesh.Trimesh, faces: int = 400_000) -> trimesh.Trimesh:
    if len(m.faces) <= faces:
        return m.copy()
    import fast_simplification
    v, f = fast_simplification.simplify(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.int32),
                                        target_reduction=1 - faces / len(m.faces))
    return trimesh.Trimesh(v, f)


def in_ring_frame(m: trimesh.Trimesh) -> bool:
    """A finger-sized hole seen along Y, centred on the axis, with the mass above it (+Z)."""
    import pipeline as P
    V = np.asarray(m.vertices)
    V = V[::max(1, len(V) // 200_000)]
    r, c = P._enclosed_disc(V[:, [0, 2]], 0.1)
    if c is None or not (6.0 < r < 12.5) or np.hypot(*c) > 1.5:
        return False
    mid = (V.min(0) + V.max(0)) / 2
    return bool(mid[2] > 0.5 and mid[2] > abs(mid[0]) and abs(mid[1]) < 3.0)


def finger_frame(m: trimesh.Trimesh):
    """(4x4 into the ring frame or None, finger-hole diameter or None, how). engine/pipeline.canonicalise on a
    decimated copy (its transform is read off its own to_canonical calls), else engine/sculpt.figure_frame."""
    import pipeline as P
    import sculpt as S
    small = light_copy(m)
    calls, orig = [], P.to_canonical

    def record(*a):
        calls.append(orig(*a))
        return calls[-1]
    P.to_canonical = record
    try:
        _, rep = P.canonicalise(small)
    except Exception as e:  # a bare figure with nothing to fit
        rep, calls = {'source': f'canonicalise failed: {type(e).__name__}'}, []
    finally:
        P.to_canonical = orig
    if rep['source'].startswith('shank') and 12 < rep['id_mm'] < 25:
        T = calls[0]
        for t in calls[1:]:
            T = t @ T
        return T, rep['id_mm'], rep['source']
    fr = S.figure_frame(small, 'ring')
    if fr.kind == 'ring' and 12 < 2 * fr.radius < 25:
        T = orig(np.asarray(fr.center), np.asarray(fr.axis), np.asarray(fr.up))
        return T, 2 * float(fr.radius), 'sculpt.figure_frame bore'
    return None, None, 'no finger hole'


def load_aligned(path, mode='auto'):
    """(mesh, how, was_realigned)."""
    path = Path(path)
    if mode == 'auto' and path.suffix.lower() in ('.glb', '.gltf'):
        st = path.stat()
        key = hashlib.md5(f'{path.resolve()} {st.st_size} {st.st_mtime_ns}'.encode()).hexdigest()[:12]
        cache = Path(os.environ.get('SHEET_CACHE') or Path(tempfile.gettempdir()) / 'sheet_cache')
        f = cache / f'{path.stem}_{key}.ply'
        if f.exists():
            return trimesh.load(f, process=False), 'finish/prep.prepare (cached)', False
        # its own process: the repair peaks near 6 GB on a 50 MB GLB, all returned to the machine afterwards
        cache.mkdir(parents=True, exist_ok=True)
        part = f.with_name(f'part_{f.name}')
        r = subprocess.run([sys.executable, str(ROOT / 'analysis' / 'finish' / 'prep.py'), str(path), str(part)],
                           capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f'prep failed on {path} (exit {r.returncode}): {r.stderr[-800:]}')
        part.rename(f)
        return trimesh.load(f, process=False), 'finish/prep.prepare', False
    m = load_mesh(path)
    if mode == 'keep' or (mode == 'auto' and in_ring_frame(m)):
        return m, 'as is (ring frame)', False
    T, _, how = finger_frame(m)
    if T is None:
        m.apply_translation(-m.bounds.mean(0))
        return m, 'NOT ALIGNED: no finger hole (centred only)', False
    m.apply_transform(T)
    return m, how, True


def _rot_y(a):
    c, s = np.cos(a), np.sin(a)
    T = np.eye(4)
    T[0, 0], T[0, 2], T[2, 0], T[2, 2] = c, s, -s, c
    return T


def match_turn(m: trimesh.Trimesh, ref: trimesh.Trimesh, full=True):
    """Turn m about the finger axis (and reverse the axis) to lie best over ref: the bore alone fixes neither.
    full=False (a file already in ring frame): only the half turn that reverses the finger sense (about Z), and only
    when it fits clearly better; a designer file may sit that way round."""
    from scipy.spatial import cKDTree

    def pts(x):
        p = trimesh.sample.sample_surface(x, 4000, seed=0)[0]
        return np.asarray(p)
    a, b = pts(m), pts(ref)
    k = np.sqrt((b ** 2).sum(1).mean() / (a ** 2).sum(1).mean())  # ring sizes differ: compare shapes
    tb = cKDTree(b)
    flip = np.diag([-1.0, -1.0, 1.0, 1.0])

    def score(T):
        q = a @ T[:3, :3].T * k
        d1 = tb.query(q)[0]
        d2 = cKDTree(q).query(b)[0]
        return np.minimum(d1, 3).mean() + np.minimum(d2, 3).mean()
    cands = [] if not full else [(score(_rot_y(np.radians(d)) @ F), d, i) for i, F in enumerate((np.eye(4), flip))
             for d in range(-180, 180, 4)]
    if not full:
        keep, turn = score(np.eye(4)), score(flip)
        if turn > 0.85 * keep:
            return None
        m.apply_transform(flip)
        return f'half turn about Z (chamfer {turn / 2:.2f} mm, as filed {keep / 2:.2f})'
    s, d, i = min(cands)
    m.apply_transform(_rot_y(np.radians(d)) @ (flip if i else np.eye(4)))
    return f'turned {d} deg about the finger axis{", axis reversed" if i else ""} (chamfer {s / 2:.2f} mm)'


# ---------------------------------------------------------------- rendering

@njit(cache=True)
def _raster(P, F, size, zbuf, idx):
    """P: (n,3) pixel x, pixel y, depth towards the camera. Fills idx with the nearest triangle per pixel."""
    for t in range(F.shape[0]):
        i, j, k = F[t, 0], F[t, 1], F[t, 2]
        x0, y0, z0 = P[i, 0], P[i, 1], P[i, 2]
        x1, y1, z1 = P[j, 0], P[j, 1], P[j, 2]
        x2, y2, z2 = P[k, 0], P[k, 1], P[k, 2]
        xa = max(int(np.ceil(min(x0, x1, x2) - 0.5)), 0)
        xb = min(int(np.floor(max(x0, x1, x2) - 0.5)), size - 1)
        ya = max(int(np.ceil(min(y0, y1, y2) - 0.5)), 0)
        yb = min(int(np.floor(max(y0, y1, y2) - 0.5)), size - 1)
        if xa > xb or ya > yb:
            continue
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12:
            continue
        for y in range(ya, yb + 1):
            for x in range(xa, xb + 1):
                px, py = x + 0.5, y + 0.5
                a = ((y1 - y2) * (px - x2) + (x2 - x1) * (py - y2)) / den
                b = ((y2 - y0) * (px - x2) + (x0 - x2) * (py - y2)) / den
                c = 1.0 - a - b
                if a < -1e-7 or b < -1e-7 or c < -1e-7:
                    continue
                z = a * z0 + b * z1 + c * z2
                if z > zbuf[y, x]:
                    zbuf[y, x] = z
                    idx[y, x] = t


def render(V, F, FN, view, up, centre, half_mm):
    """One TILE×TILE shaded orthographic view (uint8 RGB)."""
    from scipy import ndimage
    d = np.asarray(view, float) / np.linalg.norm(view)
    r = np.cross(up, d)
    r /= np.linalg.norm(r)
    u = np.cross(d, r)
    size = TILE * SS
    px = size / (2 * half_mm)
    q = V - centre
    P = np.column_stack([(q @ r) * px + size / 2, size / 2 - (q @ u) * px, q @ d])
    zbuf = np.full((size, size), -np.inf)
    idx = np.full((size, size), -1, np.int64)
    _raster(P, F, size, zbuf, idx)
    hit = idx >= 0
    n = FN[idx[hit]] @ np.array([r, u, d]).T  # camera coordinates
    n = n * np.where(n[:, 2] < 0, -1.0, 1.0)[:, None]  # two-sided: inverted shells still shade
    refl = 2 * n[:, 2:3] * n - np.array([0, 0, 1.0])

    def lobe(v, l, p):
        l = np.asarray(l, float) / np.linalg.norm(l)
        return np.clip(v @ l, 0, 1) ** p
    env = 0.22 + 0.30 * np.clip(0.5 + 0.5 * refl[:, 1], 0, 1) + 0.55 * lobe(refl, (-0.6, 0.6, 0.5), 8) \
        + 0.35 * lobe(refl, (0.9, 0.1, 0.35), 14)
    shade = env + 0.28 * lobe(n, (-0.4, 0.6, 0.7), 1)
    spec = 0.45 * lobe(refl, (-0.5, 0.65, 0.57), 60)
    # cavity darkening from depth, so relief and undercuts read
    z = np.where(hit, zbuf, 0.0)
    w = hit.astype(float)
    s = 0.35 * px
    mean = ndimage.gaussian_filter(z * w, s) / np.maximum(ndimage.gaussian_filter(w, s), 1e-6)
    ao = 1.0 - 0.45 * np.clip((mean - z)[hit] / 0.7, 0, 1)
    img = np.full((size, size, 3), BG / 255.0)
    img[hit] = np.clip(GOLD * (shade * ao)[:, None] + (spec * ao)[:, None], 0, 1)
    img = img.reshape(TILE, SS, TILE, SS, 3).mean((1, 3))
    return (img * 255 + 0.5).astype(np.uint8)


def _font(n):
    from PIL import ImageFont
    try:
        return ImageFont.truetype('DejaVuSans.ttf', n)
    except OSError:
        return ImageFont.load_default()


def _label(tile, text):
    from PIL import ImageDraw
    d = ImageDraw.Draw(tile)
    d.rectangle((0, 0, TILE, 30), fill=(238, 238, 238))
    d.text((10, 5), text, fill=(20, 20, 20), font=_font(18))
    return tile


def main(argv=None):
    from PIL import Image, ImageDraw, ImageOps
    argv = list(sys.argv[1:] if argv is None else argv)
    photo = None
    if '--photo' in argv:
        i = argv.index('--photo')
        photo = argv[i + 1]
        del argv[i:i + 2]
    out, specs = Path(argv[0]), ','.join(argv[1:]).split(',')
    t0 = time.time()
    items = []
    for spec in specs:
        label, path = spec.split('=', 1)
        mode = 'auto'
        if path.endswith(('@keep', '@align')):
            path, mode = path.rsplit('@', 1)
        mesh, how, moved = load_aligned(path, mode)
        items.append({'label': label, 'mesh': mesh, 'how': how, 'moved': moved, 'mode': mode,
                      'glb': path.lower().endswith(('.glb', '.gltf'))})
    ref = next((it for it in items if it['glb']), None) \
        or next((it for it in items if not it['moved'] and not it['how'].startswith('NOT')), None)
    for it in items:
        if ref is None or it is ref or it['glb'] or it['mode'] == 'keep' or it['how'].startswith('NOT'):
            continue
        note = match_turn(it['mesh'], ref['mesh'], full=it['moved'])
        if note:
            it['how'] += '; ' + note
    # one camera per view, fitted to the joint bounds
    lo = np.min([it['mesh'].bounds[0] for it in items], axis=0)
    hi = np.max([it['mesh'].bounds[1] for it in items], axis=0)
    centre = (lo + hi) / 2
    half = []
    for _, view, up in VIEWS:
        d = np.asarray(view, float) / np.linalg.norm(view)
        r = np.cross(up, d)
        r /= np.linalg.norm(r)
        u = np.cross(d, r)
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) - centre
        ext = max(np.abs(it['mesh'].vertices[::7] @ a - centre @ a).max() for it in items for a in (r, u))
        half.append(min(ext, np.abs(corners @ np.c_[r, u]).max()) * 1.13)
    ncol = len(items) + (1 if photo else 0)
    sheet = Image.new('RGB', (TILE * ncol, TILE * len(VIEWS)), 'white')
    x0 = 0
    if photo:
        p = ImageOps.exif_transpose(Image.open(photo)).convert('RGBA')
        p = Image.alpha_composite(Image.new('RGBA', p.size, 'white'), p).convert('RGB')
        p.thumbnail((TILE, TILE - 30))
        for row in range(len(VIEWS)):
            tile = Image.new('RGB', (TILE, TILE), 'white')
            tile.paste(p, ((TILE - p.size[0]) // 2, 30 + (TILE - 30 - p.size[1]) // 2))
            sheet.paste(_label(tile, 'photo'), (0, row * TILE))
        x0 = TILE
    for col, it in enumerate(items):
        m = it['mesh']
        V, F = np.asarray(m.vertices, np.float64), np.asarray(m.faces, np.int64)
        FN = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        FN /= np.maximum(np.linalg.norm(FN, axis=1), 1e-30)[:, None]
        for row, ((vname, view, up), h) in enumerate(zip(VIEWS, half)):
            tile = Image.fromarray(render(V, F, FN, view, up, centre, h))
            tile = _label(tile, f"{it['label']}: {vname}  ({len(F) / 1e6:.2f} M faces)")
            sheet.paste(tile, (x0 + col * TILE, row * TILE))
    g = ImageDraw.Draw(sheet)
    for i in range(1, ncol):
        g.line((i * TILE, 0, i * TILE, sheet.size[1]), fill=(180, 180, 180))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=90)
    print(json.dumps({'out': str(out), 'seconds': round(time.time() - t0, 1),
                      'meshes': [{'label': it['label'], 'faces': len(it['mesh'].faces), 'frame': it['how'],
                                  'extents_mm': np.round(it['mesh'].extents, 2).tolist()} for it in items]}))


if __name__ == '__main__':
    main()
