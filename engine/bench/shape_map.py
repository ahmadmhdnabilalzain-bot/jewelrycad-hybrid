"""The shape of the visible side, read from the photo by Google's image model: a surface normal map and a relative depth
map, 1:1 with the photo's pixels, checked against each other, and measured against a build. A guide while shaping, never a
gate: nothing here can accept or turn down a piece. Page: agent/skills/shape_map.md.

    python -m bench.shape_map get photo.png [folder]              # from the job folder; needs the network
    python -m bench.shape_map compare build.py photo.png [folder]

Off unless JEWELLER_SHAPE_MAP=1: it sends the customer's photo to Google. On the runner the key is GEMINI_API_KEY; without
it no key is sent (work sessions add it to the request themselves). Same view as the photo only, never another one.

Camera space: x right, y up, z towards the viewer. Millimetres and sizes come from our camera and the order, never from a
map; counts, sizes and outlines come from the photo, never from a map.

The limits below rest on two rings (rg193, rg230) measured against their designers' STL, about 25 regions in all
(analysis/audit_2026-12-23/nano_banana_shape.md). Checked again on five pieces, leaving one out each time: no setting
did better on all of them, so they stand. TODO: set them again when many more pieces are measured.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numba as nb
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy import sparse
from scipy.sparse.linalg import spsolve

import preprocess

LOG = logging.getLogger('bench.shape_map')
SETTING, KEY = 'JEWELLER_SHAPE_MAP', 'GEMINI_API_KEY'
URL = 'https://generativelanguage.googleapis.com/v1beta/models/gemini-nano-banana-3:generateContent'
TIMEOUT_S, ATTEMPTS, PAUSE_S = 180, 2, 5          # one map takes 40 to 90 s
MOST_REQUESTS = 6                                 # a job: two maps, each with one retry, and one more round
PRICES = (1.5e-6, 7.5e-6, 30e-6)                  # dollars a token: prompt, thinking, picture

WORK = 256                   # px, longest side, at which the checks and the measure run
GRID = 4                     # regions: this many rows and columns over the piece
MIN_OVERLAP = .85            # outline against the photo's mask; the two rings gave .94 to .96
MIN_MIRROR = .10             # mean outward component along the outline; the rings gave .27 to .35 either way round
MAX_MISFIT = .135            # region: median |depth - depth that the normals give|, share of the depth span
MIN_GRADIENT = .5            # region: cosine between the slopes of depth and normals (the one missed band region had .35)
HOLE_DEPTH, MAX_HOLES = .08, .02      # pixels far below their surroundings that the normals do not show; share of a region
NARROW = 11                  # px at the working size: the widest valley that is taken for a line
MIN_REGION = .01             # share of the piece: a smaller region is not judged, so its depth is not used
MIN_NZ = .3                  # steeper than this the normals say nothing sure about the slope

SAME = (' The object is one piece of fine jewelry on a plain background. Treat polished metal and gemstones as opaque '
        'matte surfaces: read their true shape, not the reflections in them. Keep every edge, opening, prong and stone '
        'exactly where it is in the image.')
PROMPTS = {
    'normal': 'Generate a camera-space 3D surface normal map aligned 1:1 with every pixel of this image (+x right, +y up, '
              '+z toward viewer; R = (1 - nx)/2 * 255, G = (1 + ny)/2 * 255, B = (1 + nz)/2 * 255): camera-facing (+Z) is '
              'light blue (128, 128, 255), left-facing (-X) is pinkish red (255, 128, 128), right-facing (+X) is teal (0, '
              '128, 128), upward-facing (+Y) is light green (128, 255, 128), downward-facing (-Y) is purple (128, 0, 128), '
              'tilted up+camera is pale cyan (128, 218, 218), tilted left+camera is orchid pink (218, 128, 218), and '
              'tilted right+camera is medium blue (37, 128, 218), blending smoothly across curves while stripping away all '
              'lighting, shadows, and textures. Predict the 3D surface normals of the jewelry only and fill the background '
              'with solid black.' + SAME,
    'depth': 'Produce a relative depth map of this image in pure grayscale, aligned 1:1 with every pixel: the point of the '
             'jewelry nearest to the camera is white (255), the point of the jewelry farthest from the camera is dark gray '
             '(40), and every point between them has a brightness that falls linearly with its distance from the camera. '
             'Blend depth smoothly without original colors, textures, or shadows. Fill the background with solid black (0).'
             + SAME}


class NoMap(RuntimeError):
    """Google gave no map; the words are for the report."""


def enabled() -> bool:
    return os.environ.get(SETTING) == '1'


# ---------------------------------------------------------------- the pictures' own code

def decode(picture: Image.Image) -> np.ndarray:
    """Unit normals of a normal map as it is coded in PROMPTS."""
    g = np.asarray(picture.convert('RGB'), float) / 255
    v = np.stack([1 - 2 * g[..., 0], 2 * g[..., 1] - 1, 2 * g[..., 2] - 1], -1)
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def _work_size(shape) -> tuple[int, int]:
    """(width, height) at which a mask of this shape is worked on."""
    h, w = shape
    k = WORK / max(h, w)
    return max(1, round(w * k)), max(1, round(h * k))


# ---------------------------------------------------------------- the checks

@dataclass
class Checked:
    normals: np.ndarray          # h x w x 3 at the working size, mirrored axes turned back; zero where not to be used
    fg: np.ndarray               # where the normal map may be read
    depth: np.ndarray            # the map's brightness, 40 (far) to 255 (near): relative, no unit
    depth_ok: np.ndarray         # where the depth may be read
    report: dict


def _overlap(a: np.ndarray, b: np.ndarray) -> float:
    return float((a & b).sum() / max((a | b).sum(), 1))


def _mirrored(v: np.ndarray, seen: np.ndarray, mask: np.ndarray) -> tuple[float, float]:
    """Along the photo's outline a surface faces outwards: the mean outward part of x (left-right) and y (up-down)."""
    inside = ndi.distance_transform_edt(np.pad(mask, 1))
    gy, gx = (g[1:-1, 1:-1] for g in np.gradient(inside))
    rim = (inside[1:-1, 1:-1] > 0) & (inside[1:-1, 1:-1] <= 3) & seen
    if not rim.any():
        return 0.0, 0.0
    return float((v[rim][:, 0] * -gx[rim]).mean()), float((v[rim][:, 1] * gy[rim]).mean())


def _integrate(v: np.ndarray, fg: np.ndarray) -> np.ndarray:
    """The height (px, towards the viewer) whose slopes the normals give, over one connected part; mean zero."""
    nz = np.maximum(v[..., 2], MIN_NZ)
    slopes = (-v[..., 0] / nz, v[..., 1] / nz)                     # dz/dcolumn, dz/drow
    index = -np.ones(fg.shape, int)
    count = int(fg.sum())
    index[fg] = np.arange(count)
    cols, vals, rhs, rows = [], [], [], []
    done = 0
    for (dr, dc), p in zip(((0, 1), (1, 0)), slopes):
        first = (slice(0, fg.shape[0] - dr), slice(0, fg.shape[1] - dc))
        next_ = (slice(dr, None), slice(dc, None))
        both = fg[first] & fg[next_]
        n = int(both.sum())
        rows.append(np.repeat(np.arange(done, done + n), 2))
        cols.append(np.stack([index[first][both], index[next_][both]], 1).ravel())
        vals.append(np.tile([-1.0, 1.0], n))
        rhs.append((p[first][both] + p[next_][both]) / 2)
        done += n
    a = sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), (done, count))
    z = spsolve((a.T @ a + 1e-7 * sparse.eye(count)).tocsc(), a.T @ np.concatenate(rhs))
    out = np.zeros(fg.shape)
    out[fg] = z - z.mean()
    return out


def _straight(x: np.ndarray, y: np.ndarray, floor: float) -> np.ndarray:
    """(a, b) of y = a x + b that the bulk of the points lie on (re-weighted least squares, about the median error)."""
    design = np.stack([x, np.ones_like(x)], 1)
    w = np.ones_like(x)
    for _ in range(20):
        line = np.linalg.lstsq(design * w[:, None], y * w, rcond=None)[0]
        w = 1 / np.sqrt(np.maximum(np.abs(y - design @ line), floor))
    return line


def _cells(mask: np.ndarray):
    """(name, mask of the cell) over the piece's box."""
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    for row in range(GRID):
        for col in range(GRID):
            cell = np.zeros(mask.shape, bool)
            cell[y0 + (y1 - y0) * row // GRID:y0 + (y1 - y0) * (row + 1) // GRID,
                 x0 + (x1 - x0) * col // GRID:x0 + (x1 - x0) * (col + 1) // GRID] = True
            yield f'row {row + 1} column {col + 1}', cell


def _smooth(a: np.ndarray, fg: np.ndarray, sigma: float) -> np.ndarray:
    weight = ndi.gaussian_filter(fg.astype(float), sigma)
    return ndi.gaussian_filter(np.where(fg, a, 0.0), sigma) / np.maximum(weight, 1e-6)


def _depth_against_normals(v, fg, depth, mask, report) -> np.ndarray:
    """Where the depth agrees with the normals, region by region; report['regions'] says why where it does not."""
    ok = np.zeros(fg.shape, bool)
    labels, n = ndi.label(fg)
    if not n:
        report['depth'] = {'use': False, 'why': 'no pixel has both maps'}
        return ok
    main = labels == np.bincount(labels.ravel())[1:].argmax() + 1          # one integration has one unknown height
    height = _integrate(v, main)
    core = ndi.binary_erosion(main, iterations=3)
    deep_core = ndi.binary_erosion(main, iterations=4)
    span = max(float(np.ptp(np.percentile(depth[main], [1, 99]))), 1.0)
    cells = [(name, cell) for name, cell in _cells(mask) if (cell & mask).any()]
    judged = [(name, cell) for name, cell in cells if (cell & main).sum() >= MIN_REGION * fg.sum()]
    good = main.copy()
    for _ in range(8):                    # fit again on the regions that agree, so that a wrong band cannot tilt the fit
        line = _straight(height[good], depth[good], 2.0)
        misfit = np.abs(depth - (line[0] * height + line[1])) / span
        bad = [name for name, cell in judged if np.median(misfit[cell & main]) > MAX_MISFIT]
        left = main & ~np.any([cell for name, cell in judged if name in bad] or [np.zeros(fg.shape, bool)], axis=0)
        if left.sum() < 200 or (left == good).all():
            break
        good = left
    fitted = line[0] * height + line[1]
    dy, dx = np.gradient(_smooth(depth, main, 1.5))
    ny, nx = np.gradient(_smooth(fitted, main, 1.5))
    def pit(a):                                    # how far a pixel lies below a narrow valley's two sides; a step is none
        a = np.where(main, a, 0.0)
        return ndi.grey_closing(a, size=NARROW) - a
    holes = deep_core & (pit(depth) - pit(fitted) > HOLE_DEPTH * span)
    for name, cell in cells:
        part = cell & main
        row = {'region': name, 'box': None, 'depth': 'may be used'}
        ys, xs = np.nonzero(cell)
        row['box'] = [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]
        why = []
        if (name, cell) not in judged and not any(name == j for j, _ in judged):
            why.append('too little of it to check')
        else:
            m, c = float(np.median(misfit[part])), part & core
            cos = float((dx[c] * nx[c] + dy[c] * ny[c]).sum()
                        / (np.linalg.norm(np.r_[dx[c], dy[c]]) * np.linalg.norm(np.r_[nx[c], ny[c]]) + 1e-9))
            row.update(misfit=round(m, 3), slope_agreement=round(cos, 2))
            if m > MAX_MISFIT:
                why.append('depth and normals disagree')
            if c.sum() > 30 and cos < MIN_GRADIENT:
                why.append('depth and normals slope different ways')
            if holes[part].mean() > MAX_HOLES:
                why.append('holes in the depth where the surface has none')
        if why:
            row['depth'] = 'not to be used: ' + ', '.join(why)
        else:
            ok |= part
        report['regions'].append(row)
    ok &= ~ndi.binary_dilation(holes, iterations=2)
    return ok


def check(normal: Image.Image | None, depth: Image.Image | None, mask: np.ndarray) -> Checked:
    """The maps against the photo's own mask and against each other. What fails is refused or marked, never kept."""
    size = _work_size(mask.shape)
    mask = np.asarray(Image.fromarray(np.asarray(mask, bool)).resize(size, Image.NEAREST))
    nothing = np.zeros(mask.shape, bool)
    report = {'normals': {'use': False, 'why': 'no normal map', 'unmirrored': []},
              'depth': {'use': False, 'why': 'no depth map'}, 'regions': []}
    v, seen = np.zeros((*mask.shape, 3)), nothing
    if normal is not None:
        small = normal.convert('RGB').resize(size, Image.BOX)
        seen = np.asarray(small).max(-1) > 60
        v = decode(small)
        overlap = _overlap(seen, mask)
        report['normals']['outline_overlap'] = round(overlap, 3)
        if overlap < MIN_OVERLAP:
            report['normals']['why'] = f'its outline overlaps the photo\'s {overlap:.2f}, under {MIN_OVERLAP}'
        else:
            turn = _mirrored(v, seen, mask)
            names = ('left-right', 'up-down')
            report['normals']['outward'] = {name: round(t, 2) for name, t in zip(names, turn)}
            if unsure := [name for name, t in zip(names, turn) if abs(t) < MIN_MIRROR]:
                report['normals']['why'] = f'{" and ".join(unsure)}: cannot tell whether it is mirrored'
            else:
                for axis, t in enumerate(turn):
                    if t < 0:
                        v[..., axis] *= -1
                        report['normals']['unmirrored'].append(names[axis])
                report['normals'].update(use=True, why='')
    fg = seen & mask if report['normals']['use'] else nothing
    v = np.where(fg[..., None], v, 0)
    values, ok = np.zeros(mask.shape), nothing
    if depth is not None:
        small = depth.convert('L').resize(size, Image.BOX)
        values = np.asarray(small, float)
        overlap = _overlap(values > 25, mask)
        report['depth']['outline_overlap'] = round(overlap, 3)
        if overlap < MIN_OVERLAP:
            report['depth']['why'] = f'its outline overlaps the photo\'s {overlap:.2f}, under {MIN_OVERLAP}'
        elif not fg.any():
            report['depth']['why'] = 'no normal map to check it against'
        else:
            report['depth'].update(use=True, why='')
            ok = _depth_against_normals(v, fg & (values > 25), values, mask, report)
    return Checked(v, fg, values, ok, report)


# ---------------------------------------------------------------- Google

def _scrub(text: str, key: str | None) -> str:
    return text.replace(key, '***') if key else text


def _ask(body: bytes, opener, sleep, count) -> dict:
    """One map's answer. A timeout, a busy or a broken server is tried once more; a refusal is not."""
    key = os.environ.get(KEY)
    headers = {'Content-Type': 'application/json', **({'x-goog-api-key': key} if key else {})}
    why = ''
    for attempt in range(ATTEMPTS):
        if not count():
            raise NoMap(f'this job has asked Google {MOST_REQUESTS} times; it asks no more')
        try:
            with opener(urllib.request.Request(URL, body, headers), timeout=TIMEOUT_S) as got:
                return json.loads(got.read())
        except urllib.error.HTTPError as e:
            why = _scrub(f'Google answered {e.code}: {e.read()[:300].decode(errors="replace")}', key)[:200]
            if e.code != 429 and e.code < 500:
                raise NoMap(why) from None
        except TimeoutError:
            why = f'Google timed out after {TIMEOUT_S} s'
        except (urllib.error.URLError, ConnectionError, ValueError) as e:
            why = _scrub(f'no readable answer from Google: {e}', key)[:200]
        LOG.error('shape map, attempt %d of %d: %s', attempt + 1, ATTEMPTS, why)
        if attempt + 1 < ATTEMPTS:
            sleep(PAUSE_S)
    raise NoMap(why)


def _picture_of(answer: dict) -> Image.Image:
    candidates = answer.get('candidates') or [{}]
    for part in candidates[0].get('content', {}).get('parts', []):
        if 'inlineData' in part and not part.get('thought'):
            try:
                im = Image.open(io.BytesIO(base64.b64decode(part['inlineData']['data'])))
                im.load()
            except (OSError, ValueError, KeyError) as e:
                raise NoMap(f'Google sent a picture that cannot be read: {e}') from None
            if abs(im.width / im.height - 1) > .02:
                raise NoMap(f'Google sent a map of {im.width} x {im.height}; a square one was asked for')
            return im
    reason = answer.get('promptFeedback', {}).get('blockReason') or candidates[0].get('finishReason')
    raise NoMap(f'Google refused the picture ({reason})')


def _cost(answer: dict) -> float:
    u = answer.get('usageMetadata', {})
    names = ('promptTokenCount', 'thoughtsTokenCount', 'candidatesTokenCount')
    return sum(u.get(name, 0) * price for name, price in zip(names, PRICES))


def get(photo, store, opener=urllib.request.urlopen, sleep=time.sleep) -> dict:
    """Both maps of this photo into `store`, checked; its report. A map already there is not bought again. When Google
    gives none the report says why and the job goes on without it."""
    if not enabled():
        return {'status': 'off', 'why': f'shape maps are off ({SETTING} is not 1)'}
    store = Path(store)
    store.mkdir(parents=True, exist_ok=True)
    with preprocess.open_photo(photo) as im:
        im = im.convert('RGBA')
    if im.getchannel('A').getextrema()[0] > 128:
        raise ValueError('the photo has a background: cut the piece out first (engine/preprocess.py)')
    mark = hashlib.sha256(im.tobytes()).hexdigest()[:16]
    old = json.loads((store / 'report.json').read_text()) if (store / 'report.json').is_file() else {}
    spent = {'requests': old.get('requests', 0), 'dollars': old.get('dollars', 0.0)}
    if old.get('photo') != mark:
        for name in ('raw_normal.png', 'raw_depth.png', 'normal.png', 'depth.png', 'unusable.png'):
            (store / name).unlink(missing_ok=True)

    def count() -> bool:
        if spent['requests'] >= MOST_REQUESTS:
            return False
        spent['requests'] += 1
        (store / 'report.json').write_text(json.dumps({'status': 'asking', 'photo': mark, **spent}))
        return True

    side = max(im.size)
    at = ((side - im.width) // 2, (side - im.height) // 2)
    square = Image.new('RGBA', (side, side), 'white')
    square.alpha_composite(im, at)
    sent = io.BytesIO()
    square.convert('RGB').save(sent, 'PNG')                  # drawn anew: nothing of the file's metadata goes out
    maps, missing = {}, []
    for kind, prompt in PROMPTS.items():
        raw = store / f'raw_{kind}.png'
        if not raw.is_file():
            if missing:
                continue                                     # Google is not answering: do not pay to hear it twice
            body = {'contents': [{'role': 'user', 'parts': [
                        {'inlineData': {'mimeType': 'image/png', 'data': base64.b64encode(sent.getvalue()).decode()}},
                        {'text': prompt}]}],
                    'generationConfig': {'responseModalities': ['IMAGE'], 'thinkingConfig': {'thinkingLevel': 'high'},
                                         'imageConfig': {'imageSize': '2K', 'aspectRatio': '1:1'}}}
            try:
                answer = _ask(json.dumps(body).encode(), opener, sleep, count)
                spent['dollars'] = round(spent['dollars'] + _cost(answer), 4)
                _picture_of(answer).convert('RGB').resize((side, side), Image.LANCZOS) \
                    .crop((*at, at[0] + im.width, at[1] + im.height)).save(raw)
            except NoMap as e:
                LOG.error('no %s map: %s', kind, e)
                missing.append(f'{kind}: {e}')
                continue
        with Image.open(raw) as picture:
            maps[kind] = picture.convert('RGB')

    report = {'status': 'no_map', 'photo': mark, **spent}
    if missing:
        report['why'] = '; '.join(missing)
    if 'normal' in maps:
        mask = np.asarray(im.getchannel('A')) > 128
        got = check(maps['normal'], maps.get('depth'), mask)
        report.update(got.report)
        if got.report['normals']['use']:
            report['status'] = 'maps'
            _publish(store, maps, got, mask)
        else:
            report['why'] = f'normal map refused: {got.report["normals"]["why"]}'
    (store / 'report.json').write_text(json.dumps(report, indent=1))
    return report


def _publish(store: Path, maps: dict, got: Checked, mask: np.ndarray) -> None:
    """normal.png (mirrored axes turned back), depth.png, unusable.png (white: do not use the depth there), all 1:1 with
    the photo's pixels."""
    rgb = np.array(maps['normal'])
    seen = rgb.max(-1) > 60
    for channel, name in enumerate(('left-right', 'up-down')):
        if name in got.report['normals']['unmirrored']:
            rgb[..., channel] = np.where(seen, 255 - rgb[..., channel], 0)
    rgb[~mask] = 0
    Image.fromarray(rgb).save(store / 'normal.png')
    if 'depth' in maps:
        maps['depth'].convert('L').save(store / 'depth.png')
    usable = np.asarray(Image.fromarray(got.depth_ok).resize(mask.shape[::-1], Image.NEAREST))
    Image.fromarray(((mask & ~usable) * 255).astype(np.uint8)).save(store / 'unusable.png')


def load(store) -> Checked:
    """The published maps of a job, at the working size."""
    store = Path(store)
    report = json.loads((store / 'report.json').read_text())
    if report.get('status') != 'maps':
        raise NoMap(f'this job has no shape map: {report.get("why", report.get("status"))}')
    with Image.open(store / 'normal.png') as im:
        size = _work_size((im.height, im.width))
        small = im.convert('RGB').resize(size, Image.BOX)
    with Image.open(store / 'unusable.png') as im:
        unusable = np.asarray(im.resize(size, Image.NEAREST)) > 0
    fg = np.asarray(small).max(-1) > 60
    depth = np.zeros(fg.shape)
    if (store / 'depth.png').is_file():
        with Image.open(store / 'depth.png') as im:
            depth = np.asarray(im.resize(size, Image.BOX), float)
    ok = fg & ~unusable & (depth > 25) & report['depth']['use']
    return Checked(np.where(fg[..., None], decode(small), 0), fg, depth, ok, report)


# ---------------------------------------------------------------- one mass, for sculpting

COVERED = .8                 # share of a traced outline that the normal map must cover
STATIONS = 9                 # points of the crest line


def mass_of(maps: Checked, cam, outline_px) -> dict:
    """One domed body under a closed outline traced on the photo, read from the normal map, in the words of
    bench.clay.Mass: outline and crest in photo pixels, height in mm along the view, flank 'full' or 'flat'; plus
    flank_deg, the median lean of the surface left and right of the crest (as the photo shows it, along the crest).
    Slopes come from the map, millimetres from the camera. Nothing confirms the normals: the photo wins."""
    outline = np.asarray(outline_px, float)
    h, w = maps.fg.shape
    k = cam.width / w                                              # photo px in a working px
    drawn = Image.new('1', (w, h))
    ImageDraw.Draw(drawn).polygon([tuple(p) for p in outline / k], fill=1)
    traced = np.asarray(drawn)
    labels, n = ndi.label(traced & maps.fg)
    part = labels == np.bincount(labels.ravel())[1:].argmax() + 1 if n else traced & False
    if part.sum() < max(COVERED * traced.sum(), 50):
        raise ValueError(f'the normal map reads {part.sum() / max(traced.sum(), 1):.0%} of this outline: not enough for a mass')
    z = _integrate(maps.normals, part)
    ys, xs = np.nonzero(part)
    edge = part & ~ndi.binary_erosion(part, iterations=2)
    ey, ex = np.nonzero(edge)
    skin = np.linalg.lstsq(np.stack([ex, ey, np.ones_like(ex)], 1), z[edge], rcond=None)[0]      # the skin it stands on
    rise = np.where(part, z - (np.stack([np.arange(w)[None, :].repeat(h, 0), np.arange(h)[:, None].repeat(w, 1),
                                         np.ones((h, w))], -1) @ skin), 0)
    top = float(np.percentile(rise[part], 98))
    if top <= -float(np.percentile(rise[part], 2)):
        raise ValueError('the map shows a hollow inside this outline, not a mass')

    at = np.stack([xs, ys], 1) + .5
    middle = at.mean(0)
    axis = np.linalg.svd(at - middle, full_matrices=False)[2][0]
    axis = axis if axis[np.abs(axis).argmax()] > 0 else -axis
    along, up = (at - middle) @ axis, rise[part]
    cuts = np.linspace(*np.percentile(along, [3, 97]), STATIONS + 1)
    crest = []
    for lo, hi in zip(cuts[:-1], cuts[1:]):
        slab = (along >= lo) & (along <= hi)
        if slab.sum() > 3:
            high = slab & (up >= np.percentile(up[slab], 90))
            crest.append(at[high].mean(0))
    crest = np.array(crest)

    line = Image.new('1', (w, h))
    ImageDraw.Draw(line).line([tuple(p) for p in crest], fill=1)
    d = ndi.distance_transform_edt(part)[part]
    u = d / np.maximum(d + ndi.distance_transform_edt(~np.asarray(line))[part], 1e-9)
    flank = min(('full', 3), ('flat', 6), key=lambda f: np.abs(up - top * (1 - (1 - u) ** f[1])).mean())[0]

    lean = np.degrees(np.arccos(np.clip(maps.normals[..., 2][part], -1, 1)))
    side = axis[0] * (at[:, 1] - middle[1]) - axis[1] * (at[:, 0] - middle[0])                 # < 0: left, y is down
    return {'outline': outline.round(1).tolist(), 'height': round(top * k / cam.px_per_mm, 2),
            'crest': (crest * k).round(1).tolist(), 'flank': flank,
            'flank_deg': [round(float(np.median(lean[s]))) for s in (side < 0, side > 0)]}


# ---------------------------------------------------------------- the measure against a build

def raster(meshes, cam, size: int = WORK) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(depth mm towards the viewer, nan where nothing; camera-space face normals; index of the mesh seen, -1 none)
    of the meshes through the photo's camera, at `size` px on the photo's longest side."""
    w, h = _work_size((cam.height, cam.width))
    k = size / WORK
    w, h = round(w * k), round(h * k)
    k = w / cam.width
    tris, depths, normals, owner = [], [], [], []
    for i, mesh in enumerate(meshes):
        uv, z = cam.project(mesh.vertices)
        tris.append((uv * k)[mesh.faces])
        depths.append(z[mesh.faces])
        normals.append(mesh.face_normals @ cam.rot.T)
        owner.append(np.full(len(mesh.faces), i))
    z, face = _fill(np.concatenate(tris), np.concatenate(depths), cam.dist, h, w)
    normals, owner = np.concatenate(normals), np.concatenate(owner)
    hit = face >= 0
    return np.where(hit, z, np.nan), np.where(hit[..., None], normals[face], 0), np.where(hit, owner[face], -1)


@nb.njit(cache=False)
def _fill(tri, z, dist, height: int, width: int):
    """Nearest triangle of every pixel. 1 / (lens distance - z) runs straight across a triangle on the picture."""
    near = np.zeros((height, width))
    face = np.full((height, width), -1)
    for t in range(len(tri)):
        (ax, ay), (bx, by), (cx, cy) = tri[t]
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if not np.isfinite(area) or area == 0.0:
            continue
        x0, x1 = max(0, int(np.ceil(min(ax, bx, cx) - .5))), min(width - 1, int(np.floor(max(ax, bx, cx) - .5)))
        for y in range(max(0, int(np.ceil(min(ay, by, cy) - .5))), min(height - 1, int(np.floor(max(ay, by, cy) - .5))) + 1):
            for x in range(x0, x1 + 1):
                px, py = x + .5, y + .5
                u = ((bx - px) * (cy - py) - (cx - px) * (by - py)) / area
                v = ((cx - px) * (ay - py) - (ax - px) * (cy - py)) / area
                if u < -1e-9 or v < -1e-9 or u + v > 1 + 1e-9:
                    continue
                q = u / (dist - z[t, 0]) + v / (dist - z[t, 1]) + (1 - u - v) / (dist - z[t, 2])
                if q > near[y, x]:
                    near[y, x], face[y, x] = q, t
    return dist - 1 / np.where(near > 0, near, 1.0), face


def compare(maps: Checked, cam, metal, stones=None, picture=None) -> dict:
    """The build seen through the photo's camera against the maps: median angle (degrees) and depth (mm) error, whole and
    by region, the worst first. Stones hide metal and are not measured. Depth is compared after the best straight line from
    map brightness to the build's own depth, so a build stretched evenly in depth shows in the angles, not in the depth."""
    meshes = [metal, *([stones] if stones is not None else [])]
    z, normals, which = raster(meshes, cam)
    mine = which == 0
    if mine.shape != maps.fg.shape:
        raise ValueError(f'the camera\'s picture is {cam.width} x {cam.height}, not the photo of the maps')
    angle = np.degrees(np.arccos(np.clip((normals * maps.normals).sum(-1), -1, 1)))
    seen = ndi.binary_erosion(mine & maps.fg)
    both = seen & maps.depth_ok
    out = {'whole': {'angle_deg': None, 'depth_mm': None,
                     'photo_without_build': round(float((maps.fg & (which < 0)).sum() / max(maps.fg.sum(), 1)), 3),
                     'build_without_photo': round(float((mine & ~maps.fg).sum() / max(mine.sum(), 1)), 3)},
           'regions': [], 'worst': []}
    error = np.full(mine.shape, np.nan)
    if both.sum() > 50:
        line = _straight(z[both], maps.depth[both], 2.0)
        if line[0] > 0:
            error = np.abs(maps.depth - (line[0] * z + line[1])) / line[0]
        else:
            out['whole']['note'] = 'the map\'s depth runs against the build\'s: front and back are swapped, or far off'
    def median(values):
        return round(float(np.median(values)), 2) if len(values) > 20 else None
    out['whole']['angle_deg'] = median(angle[seen])
    out['whole']['depth_mm'] = median(error[both & np.isfinite(error)])
    k = cam.width / mine.shape[1]
    for name, cell in _cells(maps.fg | mine):
        part = cell & seen
        if part.sum() < MIN_REGION * maps.fg.sum():          # a sliver must not rank among the worst places
            continue
        ys, xs = np.nonzero(cell)
        row = {'region': name, 'box': [round(float(v * k)) for v in (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)],
               'angle_deg': median(angle[part]), 'depth_mm': median(error[cell & both & np.isfinite(error)])}
        if not (cell & maps.depth_ok).any():
            row['depth'] = 'the map\'s depth is not to be used here'
        out['regions'].append(row)
    measured = [r for r in out['regions'] if r['angle_deg'] is not None]
    out['worst'] = sorted(measured, key=lambda r: (-r['angle_deg'], -(r['depth_mm'] or 0)))[:3]
    if picture is not None:
        _side_by_side(maps, normals, mine, angle, seen, out['worst'], k).save(picture)
    return out


def _side_by_side(maps, normals, mine, angle, seen, worst, k) -> Image.Image:
    """Map's normals | build's normals | angle error (white 0 to red 60 degrees and over), the worst regions boxed."""
    def coded(v, mask):
        g = np.stack([(1 - v[..., 0]) / 2, (1 + v[..., 1]) / 2, (1 + v[..., 2]) / 2], -1)
        return (np.where(mask[..., None], g, 0) * 255).astype(np.uint8)
    heat = np.full((*mine.shape, 3), 255.0)
    heat[maps.fg | mine] = 190
    t = np.clip(angle / 60, 0, 1)
    heat[seen] = (np.stack([np.full_like(t, 235), 235 * (1 - t), 235 * (1 - t)], -1))[seen]
    h, w = mine.shape
    zoom = max(1, round(600 / max(h, w)))
    sheet = Image.new('RGB', (3 * w * zoom, h * zoom + 24), 'white')
    draw = ImageDraw.Draw(sheet)
    for i, (title, data) in enumerate((('map read from the photo', coded(maps.normals, maps.fg)),
                                       ('your build', coded(normals, mine)),
                                       ('angle error, worst boxed', heat.astype(np.uint8)))):
        sheet.paste(Image.fromarray(data).resize((w * zoom, h * zoom), Image.NEAREST), (i * w * zoom, 24))
        draw.text((i * w * zoom + 6, 6), title, fill='black')
    for n, row in enumerate(worst, 1):
        box = [v / k * zoom for v in row['box']]
        for i in range(3):
            draw.rectangle([box[0] + i * w * zoom, box[1] + 24, box[2] + i * w * zoom, box[3] + 24], outline=(0, 0, 0), width=2)
            draw.text((box[0] + i * w * zoom + 4, box[1] + 28), str(n), fill=(0, 0, 0))
    return sheet


def main(argv) -> int:
    logging.basicConfig(format='%(message)s')
    if len(argv) >= 2 and argv[0] == 'get':
        report = get(argv[1], argv[2] if len(argv) > 2 else 'shape_map')
        print(json.dumps(report, indent=1))
        return 0                                             # no map is no error: the job goes on
    if len(argv) >= 3 and argv[0] == 'compare':
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
        from bench_exam import load_build

        from .piece import as_photographed
        store = Path(argv[3] if len(argv) > 3 else 'shape_map')
        maps = load(store)
        piece = as_photographed(load_build(Path(argv[1]).resolve().parent)(Path(argv[2]).resolve()).shown())
        stones = None
        if piece.stones:
            from .look import gems
            stones = trimesh.util.concatenate(gems(piece.stones))
        got = compare(maps, piece.camera, piece.metal, stones, picture=store / 'compare.png')
        print(json.dumps(got, indent=1))
        print(f'picture: {store / "compare.png"}. A guide only: it decides nothing.')
        return 0
    print('usage: python -m bench.shape_map get photo.png [folder] | compare build.py photo.png [folder]', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
