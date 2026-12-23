"""The head to head (analysis/audit_2026-12-23/MASTER_BENCH.md, "When may we say better"): one design, our solid and a
real designer's, the same camera, scale, gold and light, no names.

    uv run python tools/head_to_head.py piece agent/pieces/<id> PHOTO OUT         # our build as ours.stl, camera, stones
    uv run python tools/head_to_head.py run CASE.json OUT --keys KEYS             # measure; write the blind sheet
    uv run python tools/head_to_head.py tally CASE_OUT.. --keys KEYS              # CASE_OUT/answers/*.txt: the readers

OUT and KEYS stay outside the repository (it is public and the sheets show the designer's piece). A reader gets
OUT/reader.txt and OUT/sheet.jpg only. KEYS holds which letter is ours and the measurements.
A case may name three versions instead ("versions": ["old", "new", "designer"], one entry each): a practice pack, in
which the readers rank all three.

CASE.json (paths relative to it):
    {"id": "..", "kind": "sculpted|filigree|stones|plain", "honest": true, "photo": "cut-out.png", "camera": {..},
     "photo_stones": 0, "ring": true,
     "ours": {"stl": "..", "stones": "stones.json", "minutes": 40}, "designer": {"stl": ".."}}
camera: bench.camera.Camera.to_dict(), the photo's lens and view. Every file, ours too, is turned, moved and given one
uniform scale until its outline best fits the photo (the photo carries no mm). Only the pictures and the outline use
that fit; every mm, weight and wall is read from the file as it is. The fit forgives where and how big a file is.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))

import castability
import export
import finish_metrics
import units
from bench import judging, look
from bench.camera import Camera, photo_mask
from cad import quality
import preprocess  # noqa: E402

MIN_DESIGNS, MIN_READERS = 10, 3
HARD_KINDS = ('sculpted', 'filigree')
HOLDOUTS = tuple(f'H{i}' for i in range(1, 8))     # spent (analysis/BLIND_HOLDOUT.md)
# how far apart two numbers must be to count; inside it, a tie
OUTLINE, DETAIL, AREA, THIN_MM, CRISP, NOISE_RATIO, NOISE_UM, WEIGHT_RATIO = .01, .10, .95, .02, .05, 1.25, 1.0, 1.10
CAST = {'pass': 2, 'warn': 1, 'fail': 0}
MAX_MINUTES = 60
TURN_MARGIN = .01            # two turns this close in score cannot be told apart
SCALE_WARN = .10             # a file that needs more than this to lie on the photo is named
EDGE = 60                   # Sobel magnitude (0-255 grey) that counts as an edge
EDGE_PX = 700               # both pictures are read at this width
QUESTIONS = {'closer': 'CLOSER', 'better': 'BETTER_MADE'}
READER = """You are a senior jeweller. {count} CAD files, {letters}, were made of the same design. You do not know who made any.
Open only this picture: {sheet}
Row 1: the customer's photo, then {letters}, all from the photo's camera. Row 2: the files as matt metal under one low
light. Row 3: the same detail close up: photo, then each file. Then one row for each file, {letters}, from other sides,
at one scale. No stones are drawn; judge the seats and claws.
1. Which is closer to the photo?
2. Which is better made (what would you rather cast and sell)?
Answer in exactly these lines and nothing else; {how}
CLOSER: {form}
BETTER_MADE: {form}
WHY: one sentence
"""


def reader(sheet_path, key: dict) -> str:
    letters = sorted(key)
    three = len(letters) == 3
    return READER.format(
        sheet=sheet_path, count='Three' if three else 'Two', letters=', '.join(letters[:-1]) + f' and {letters[-1]}',
        how=('rank all three, best first, ">" for better than and "=" where they are equal to your eye.' if three else
             'CANNOT TELL is a right answer when they are equal to your eye.'),
        form='for example C > A = B' if three else 'A | B | CANNOT TELL')


def outside(path) -> Path:
    path = Path(path).resolve()
    if path.is_relative_to(ROOT):
        raise ValueError(f'{path} is inside the repository, which is public: write outside it')
    return path


def honest(design: str, claimed: bool) -> bool:
    """A design decoded in analysis/pairs was read from the designer's file; a holdout is spent."""
    return bool(claimed) and design not in HOLDOUTS and not (ROOT / 'analysis' / 'pairs' / f'{design}.md').exists()


# ---------------------------------------------------------------- one side

def shade(cam: Camera, mesh: trimesh.Trimesh, width: int) -> np.ndarray:
    """A quick grey picture of the solid from the camera (painter's order, one side light, nearer is brighter): for the
    fit, not for eyes."""
    k = width / cam.width
    at, depth = cam.project(mesh.vertices)
    light = np.array((-.5, .6, .62)) @ cam.rot
    near = depth[mesh.faces].mean(1)
    near = (near - near.min()) / max(np.ptp(near), 1e-9)       # a step between two faces that look one way still shows
    lit = np.clip(mesh.face_normals @ (light / np.linalg.norm(light)), 0, 1)
    grey = (30 + 110 * lit + 100 * near).astype(np.uint8)
    im = Image.new('L', (width, round(cam.height * k)), 255)
    d = ImageDraw.Draw(im)
    for i in np.argsort(depth[mesh.faces].mean(1)):
        d.polygon([tuple(q) for q in at[mesh.faces[i]] * k], fill=int(grey[i]))
    return np.asarray(im)


def _edges(grey: np.ndarray) -> np.ndarray:
    g = np.asarray(grey, float)
    return ndimage.gaussian_filter(np.hypot(ndimage.sobel(g, 0), ndimage.sobel(g, 1)), 2)


def place(mesh: trimesh.Trimesh, cam: Camera, mask: np.ndarray, photo) -> tuple[trimesh.Trimesh, float, list[str]]:
    """A copy turned, moved and uniformly scaled until its outline and what is inside it lie best on the photo's; that
    scale; and what cannot be trusted about the fit."""
    small = mesh.simplify_quadric_decimation(face_count=8000) if len(mesh.faces) > 8000 else mesh
    width = 300
    target = np.asarray(Image.fromarray(mask).resize((width, round(width * cam.height / cam.width))))
    middle = mesh.bounds.mean(0)
    # the photo's centre of mass, on the plane through the piece's origin: where the solid starts
    origin, ray = cam.rays(np.argwhere(mask).mean(0)[::-1])
    aim = origin + ray * (cam.dist / -(ray @ cam.towards_viewer))

    def transform(turn: Rotation, x) -> np.ndarray:
        m = np.eye(4)
        m[:3, :3] = (Rotation.from_rotvec(x[:3]) * turn).as_matrix() * math.exp(x[6])
        m[:3, 3] = aim + x[3:6] - m[:3, :3] @ middle
        return m

    shot = preprocess.open_photo(photo).convert('RGBA')
    seen = _edges(np.asarray(look.on_white(shot).convert('L').resize(target.shape[::-1])))
    inside = ndimage.binary_erosion(target, iterations=4)

    def miss(x, turn, solid) -> float:
        b = look.silhouette(cam, solid.copy().apply_transform(transform(turn, x)), width)
        return 1 - (b & target).sum() / max((b | target).sum(), 1)

    def score(x, turn, solid) -> float:
        """The outline's miss, less what the insides agree on: a ring turned about itself keeps its outline."""
        drawn = _edges(shade(cam, solid.copy().apply_transform(transform(turn, x)), width))
        agree = np.corrcoef(drawn[inside], seen[inside])[0, 1]
        return miss(x, turn, solid) - .3 * float(np.nan_to_num(agree))

    turns = list(Rotation.create_group('O'))

    def fit(solid, starts):
        """(score, x, turn) of each start, refined."""
        out = []
        how = {'method': 'Powell', 'options': {'xtol': 1e-3, 'maxiter': 20}}
        for turn in starts:
            # first move and scale only: where the outline says nothing about the turn, a free turn drifts
            held = np.zeros(7)
            held[3:] = minimize(lambda t: miss(np.r_[0, 0, 0, t], turn, solid), np.zeros(4), **how).x
            free = minimize(miss, held, args=(turn, solid), **how).x
            out.append(min(((score(x, turn, solid), x, turn) for x in (held, free)), key=lambda f: f[0]))
        return sorted(out, key=lambda f: f[0])

    def nearest(solid, n):
        return sorted(turns, key=lambda turn: score(np.zeros(7), turn, solid))[:n]

    found = fit(small, nearest(small, 4) + [Rotation.identity()])                # the last: the file's own frame
    best, x, turn = found[0]
    pose = Rotation.from_rotvec(x[:3]) * turn
    others = [f[0] for f in found[1:] if ((Rotation.from_rotvec(f[1][:3]) * f[2]) * pose.inv()).magnitude() > math.radians(20)]
    doubts = ['turn not certain'] if others and others[0] - best < TURN_MARGIN else []
    mirrored = small.copy().apply_transform(np.diag((-1.0, 1, 1, 1)))
    if fit(mirrored, nearest(mirrored, 1))[0][0] < best - TURN_MARGIN:
        doubts.append('fits the photo better mirrored')
    return mesh.copy().apply_transform(transform(turn, x)), round(math.exp(x[6]), 3), doubts


def scale_warnings(scales: dict) -> list[str]:
    return [f'{who}: scaled by {s} to lie on the photo (over {SCALE_WARN:.0%})' for who, s in scales.items()
            if abs(s - 1) > SCALE_WARN]


def edge_share(picture: Image.Image) -> float:
    """Share of the piece's pixels that lie on an edge: what there is to see on it."""
    k = EDGE_PX / picture.width
    im = picture.convert('RGBA').resize((EDGE_PX, max(1, round(picture.height * k))), Image.LANCZOS)
    inside = ndimage.binary_erosion(np.asarray(im.getchannel('A')) > 128, iterations=3)
    grey = np.asarray(look.on_white(im).convert('L'), float)
    steep = np.hypot(ndimage.sobel(grey, 0), ndimage.sobel(grey, 1)) / 4
    return float((steep > EDGE)[inside].mean()) if inside.any() else 0.0


def draw(mesh: trimesh.Trimesh, photo, cam: Camera, out: Path, box, size: int, samples: int) -> dict[str, Image.Image]:
    """The pictures of one side: 'photo' and 'matt' from the photo's camera, then the free views at the common box."""
    how = dict(colour='yellow', size=size, samples=samples)
    made = look.render(mesh, [], cam, out / 'gold', views=('photo',), room=look.photo_room(photo), **how)
    made |= look.render(mesh, [], cam, out / 'free', views=('front', 'top', 'side', 'back'), box=box, **how)
    made['close'] = look.render(mesh, [], zoom(cam, close_window(photo.filename)), out / 'close', views=('photo',),
                                room=look.photo_room(photo), **how)['photo']
    made['matt'] = look.render(mesh, [], cam, out / 'matt', views=('photo',),
                               light={'clock': 10.5, 'above_deg': look.RAKING_DEG}, **how)['photo']
    return {name: Image.open(path).convert('RGBA') for name, path in made.items()}


def zoom(cam: Camera, window) -> Camera:
    """The same camera, its frame filled by one window of the photo (x0, y0, x1, y1)."""
    k = cam.width / (window[2] - window[0])
    return Camera(cam.rot, cam.dist, cam.focal * k, (cam.cx - window[0]) * k, (cam.cy - window[1]) * k,
                  cam.width, round((window[3] - window[1]) * k))


def close_window(photo) -> tuple[int, int, int, int]:
    """The square, two fifths of the piece's box wide, where the photo has the most edges."""
    im = preprocess.open_photo(photo).convert('RGBA')
    x0, y0, x1, y1 = judging._crop(im)
    side = max(x1 - x0, y1 - y0) * 2 // 5
    grey = np.asarray(look.on_white(im).convert('L'), float)
    steep = np.hypot(ndimage.sobel(grey, 0), ndimage.sobel(grey, 1)) / 4
    steep *= ndimage.binary_erosion(np.asarray(im.getchannel('A')) > 128, iterations=3)
    y, x = np.unravel_index(ndimage.uniform_filter((steep > EDGE).astype(float), side).argmax(), grey.shape)
    return int(x - side // 2), int(y - side // 2), int(x - side // 2 + side), int(y - side // 2 + side)


def file_unit(stl) -> float:
    """10 for a file drawn in cm, 1 for mm (engine/units.py)."""
    return units.detect(trimesh.load(stl, force='mesh').triangles)[0]


def load_mm(stl, unit: float) -> trimesh.Trimesh:
    return trimesh.load(stl, force='mesh').apply_scale(unit)


def solid_numbers(mesh: trimesh.Trimesh, ring=True) -> dict:
    """What a solid's file says about itself, the same way for every file (mm)."""
    out = {}
    finish = finish_metrics.measure(mesh, ring=False)
    out |= {'noise_um': finish.get('surface_noise_um'), 'crispness': finish.get('edge_crispness'),
            'seats': finish.get('seat_count') or 0}
    report, field = castability.analyse(mesh.triangles, kind='ring' if ring else 'pendant', karat=18, scale=1.0,
                                        designer_file=True)
    weight = report['checks'].get('weight') or {}
    out['area_mm2'] = round(float(weight.get('surface_mm2', mesh.area)), 1)     # the union's: no buried faces
    # castability mends what it reads. A capped hole or a surface left out is metal the file does not say: unmeasured
    mended = report.get('repair') or {}
    out['notes'] = [f'{mended[k]} {k.replace("_", " ")}' for k in ('holes_capped', 'open_shells', 'debris_dropped')
                    if mended.get(k)]
    # trimesh's shell split fills a small hole without saying so, so the file's own open edges are counted too
    open_edges = int((np.unique(mesh.edges_sorted, axis=0, return_counts=True)[1] == 1).sum())
    out['notes'] += [f'{open_edges} open edges'] if open_edges else []
    whole = not (open_edges or mended.get('holes_capped') or mended.get('open_shells'))
    out['castable'] = report['verdict'] if whole else None
    out['thinnest_mm'] = round(float(np.percentile(field['T'], 1)), 3) if whole and field is not None else None
    out['grams_18k'] = weight.get('grams', {}).get('gold_18k_yellow') if whole else None
    return out


def measure_side(stl, photo, cam: Camera, *, stones=None, minutes=None, views=None, ring=True, shown=None,
                 unit=1.0) -> dict:
    """Every number of one solid, the same way for both. views: its pictures (`draw`), for the edges. shown: the
    solid as fitted to the photo (`place`), for the outline; everything else is read from the file."""
    mesh = load_mm(stl, unit)
    out = {'minutes': minutes,
           'outline': look.outline(preprocess.open_photo(photo), cam, shown or mesh)['overlap']}
    out |= solid_numbers(mesh, ring)
    if stones is not None:
        held = 0
        if stones and mesh.is_volume:
            given = [export.Stone(**s) for s in stones]
            held = sum(not r['problems'] for r in quality.stone_checks(export._manifold(mesh), given)['rows'])
        elif stones:
            held = None
            out['notes'].append('not a closed solid: no stone checked in it')
        out['stones'] = {'listed': len(stones), 'held': held}
    if views:
        box = judging._crop(preprocess.open_photo(photo))
        seen = views['photo'].resize((cam.width, cam.height), Image.LANCZOS).crop(box)
        shot = preprocess.open_photo(photo).convert('RGBA').crop(box)
        out['detail_vs_photo'] = round(edge_share(seen) / max(edge_share(shot), 1e-6), 3)
    return out


# ---------------------------------------------------------------- both sides

def _axis(a, b, beats) -> str:
    """a's standing against b. beats(x, y): x is clearly better than y."""
    if a is None or b is None:
        return 'unmeasured'
    return 'better' if beats(a, b) else 'worse' if beats(b, a) else 'tie'


def _stones(a: dict, b: dict, photo_stones: int) -> str:
    """Listed stones count against the photo's and must be held; where a side has no list (a designer's STL), the seats
    found in the metal by the same detector on both."""
    la, lb = a.get('stones'), b.get('stones')
    if any(s and s['held'] is None for s in (la, lb)):
        return 'unmeasured'
    if la and lb:
        def got(s):
            return min(s['held'], photo_stones), min(s['listed'], photo_stones), s['held'] - s['listed']
        return _axis(got(la), got(lb), lambda x, y: x > y)
    if not photo_stones:
        return 'tie'
    verdict = _axis(min(a['seats'], photo_stones), min(b['seats'], photo_stones), lambda x, y: x > y + .1 * photo_stones)
    short = [s is not None and min(s['held'], s['listed']) < photo_stones for s in (la, lb)]
    return 'worse' if short[0] and not short[1] else 'better' if short[1] and not short[0] else verdict


def compare(a: dict, b: dict, photo_stones: int) -> dict:
    """Each axis of a against b: better, tie, worse or unmeasured. minutes is a's own, against the hour."""
    def axis(key, beats):
        return _axis(a.get(key), b.get(key), beats)
    return {
        'outline': axis('outline', lambda x, y: x > y + OUTLINE),
        'detail': axis('detail_vs_photo', lambda x, y: abs(x - 1) < abs(y - 1) - DETAIL),
        'area': axis('area_mm2', lambda x, y: y < AREA * x),
        'thinnest': axis('thinnest_mm', lambda x, y: x > y + THIN_MM),
        'crispness': axis('crispness', lambda x, y: x > y + CRISP),
        'noise': axis('noise_um', lambda x, y: y > x * NOISE_RATIO + NOISE_UM),
        'stones': _stones(a, b, photo_stones),
        'weight': axis('grams_18k', lambda x, y: y > x * WEIGHT_RATIO),
        'castable': _axis(CAST.get(a.get('castable')), CAST.get(b.get('castable')), lambda x, y: x > y),
        'minutes': 'unmeasured' if a.get('minutes') is None else 'tie' if a['minutes'] <= MAX_MINUTES else 'worse'}


def sides(seed=None, names=('ours', 'designer')) -> dict:
    """Which file is A: chance, unless a seed is given."""
    pick = random.SystemRandom() if seed is None else random.Random(seed)
    return dict(zip('ABC', pick.sample(names, len(names))))


def _cell(im: Image.Image, label: str, side: int) -> Image.Image:
    out = Image.new('RGB', (side, side), 'white')
    fit = look.on_white(im)
    k = min((side - 10) / fit.width, (side - 40) / fit.height)     # up as well as down: the photo's crop is small
    fit = fit.resize((round(fit.width * k), round(fit.height * k)), Image.LANCZOS)
    out.paste(fit, ((side - fit.width) // 2, 36 + (side - 36 - fit.height) // 2))
    ImageDraw.Draw(out).text((12, 6), label, fill='black', font_size=26)
    return out


def sheet(photo, pictures: dict, key: dict, cam: Camera, side: int = 700) -> Image.Image:
    box = judging._crop(preprocess.open_photo(photo))

    def seen(letter, view):
        return pictures[key[letter]][view].resize((cam.width, cam.height), Image.LANCZOS).crop(box)
    letters = sorted(key)
    rows = [[_cell(preprocess.open_photo(photo).convert('RGBA').crop(box), 'photo', side)]
            + [_cell(seen(x, 'photo'), x, side) for x in letters],
            [_cell(seen(x, 'matt'), f'{x}, matt', side) for x in letters],
            [_cell(preprocess.open_photo(photo).convert('RGBA').crop(close_window(photo)), 'photo, close', side)]
            + [_cell(pictures[key[x]]['close'], f'{x}, close', side) for x in letters]]
    rows += [[_cell(pictures[key[x]][v], f'{x}, {v}', side) for v in ('front', 'top', 'side', 'back')] for x in letters]
    out = Image.new('RGB', (4 * side, len(rows) * side), 'white')
    for j, row in enumerate(rows):
        for i, cell in enumerate(row):
            out.paste(cell, (i * side, j * side))
    return out


def run(case_path, out, keys, seed=None, size: int = 900, samples: int = 24) -> dict:
    case_path, out, keys = Path(case_path).resolve(), outside(out), outside(keys)
    if keys.is_relative_to(out):
        raise ValueError('the key folder is inside the sheet folder: a reader would see it')
    case = json.loads(case_path.read_text(encoding='utf-8'))
    here, ring = case_path.parent, case.get('ring', True)
    photo, cam = here / case['photo'], Camera(**{**case['camera'], 'rot': np.array(case['camera']['rot'])})
    mask = photo_mask(preprocess.open_photo(photo))
    work = keys / f'{case["id"]}.work'
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    versions = case.get('versions', ['ours', 'designer'])
    if len(versions) not in (2, 3) or versions[-1] != 'designer':
        raise ValueError(f'versions {versions}: two or three, the designer\'s last')
    meshes, scales, mm, doubts = {}, {}, {}, []
    for who in versions:
        # our builds are mm; a designer's file may be in cm: read once, the same factor for all its numbers
        mm[who] = file_unit(here / case[who]['stl']) if who == 'designer' else 1.0
        meshes[who], scales[who], unsure = place(load_mm(here / case[who]['stl'], mm[who]), cam, mask, photo)
        doubts += [f'{who}: {d}' for d in unsure]
    box = trimesh.util.concatenate([trimesh.primitives.Box(bounds=m.bounds) for m in meshes.values()]).bounds
    pictures, measured = {}, {}
    for who in versions:                                       # one after another: memory
        entry = case[who]
        pictures[who] = draw(meshes[who], preprocess.open_photo(photo), cam, work / who, box, size, samples)
        stones = entry.get('stones')
        measured[who] = measure_side(here / entry['stl'], photo, cam, ring=ring, minutes=entry.get('minutes'),
                                     views=pictures[who], shown=meshes[who], unit=mm[who], stones=None if stones is None else json.loads((here / stones).read_text()))
    key = sides(seed, versions)
    sheet(photo, pictures, key, cam).save(out / 'sheet.jpg', quality=92)
    (out / 'reader.txt').write_text(reader(out / 'sheet.jpg', key), encoding='utf-8')
    def against(x, y):
        return compare(measured[x], measured[y], case.get('photo_stones', 0))
    if len(versions) == 2:
        axes = against(*versions)
    else:
        old, new, theirs = versions
        axes = {f'{x} against {y}': against(x, y) for x, y in ((new, old), (old, theirs), (new, theirs))}
    record = {'id': case['id'], 'kind': case['kind'],
              'honest': len(versions) == 2 and honest(case['id'], case.get('honest')),
              'unit_scale': mm, 'scale': scales, 'warnings': scale_warnings(scales) + doubts, 'sheet_dir': str(out),
              'axes': axes} | measured
    (keys / f'{case["id"]}.json').write_text(json.dumps(key), encoding='utf-8')
    (keys / f'{case["id"]}.measure.json').write_text(json.dumps(record, indent=1), encoding='utf-8')
    return record


# ---------------------------------------------------------------- the readers

def read_answer(text: str, key: dict) -> dict:
    out = {}
    for name, word in QUESTIONS.items():
        said = [line.split(':', 1)[1].strip(' *.').upper() for line in text.splitlines()
                if line.strip(' *').upper().startswith(word + ':')]
        if len(key) == 3:
            ranks = [group.split('=') for group in said[0].split('>')] if len(said) == 1 else []
            if sorted(x.strip() for group in ranks for x in group) != sorted(key):
                raise ValueError(f'no single "{word}:" line ranking {", ".join(sorted(key))} once each')
            out[name] = {key[x.strip()]: i for i, group in enumerate(ranks) for x in group}
        elif len(said) != 1 or said[0] not in ('A', 'B', 'CANNOT TELL'):
            raise ValueError(f'no single "{word}: A | B | CANNOT TELL" line in this answer')
        else:
            out[name] = key.get(said[0], 'tie')
    return out


def wilson(share: float, n: int, z: float = 1.96) -> tuple[float, float]:
    mid = (share + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(share * (1 - share) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return round(max(0.0, mid - half), 3), round(min(1.0, mid + half), 3)


def _votes(votes: list) -> dict:
    """Two sides: each name's picks. Three: for every pair, who was ranked above whom."""
    if not votes or isinstance(votes[0], str):
        return {'ours': votes.count('ours'), 'designer': votes.count('designer'), 'cannot_tell': votes.count('tie')}
    out = {}
    for x, y in (('old', 'new'), ('old', 'designer'), ('new', 'designer')):
        out |= {f'{x}>{y}': sum(r[x] < r[y] for r in votes), f'{y}>{x}': sum(r[y] < r[x] for r in votes),
                f'{x}={y}': sum(r[x] == r[y] for r in votes)}
    return out


def tally(designs: list[dict]) -> dict:
    """designs: {'id', 'kind', 'honest', 'axes', 'answers': [read_answer..]}. Only honest designs count. The interval
    is over designs, not readings: readers of one design see the same two files."""
    counted = [d for d in designs if d['honest']]
    reasons, out = [], {'designs': len(designs), 'honest': len(counted)}
    if len(counted) < MIN_DESIGNS:
        reasons.append(f'{len(counted)} honest designs; the bar needs at least {MIN_DESIGNS}')
    hard = sum(d['kind'] in HARD_KINDS for d in counted)
    if 2 * hard <= len(counted):
        reasons.append(f'{hard} of {len(counted)} are sculpted or filigree; the bar needs most of them')
    few = [d['id'] for d in counted if len(d['answers']) < MIN_READERS]
    if few:
        reasons.append(f'fewer than {MIN_READERS} readers: {", ".join(few)}')
    for q, title in (('closer', 'closer to the photo'), ('better', 'better made')):
        votes = [a[q] for d in counted for a in d['answers']]
        ours, theirs = votes.count('ours'), votes.count('designer')
        scores = [float(np.mean([{'ours': 1, 'tie': .5, 'designer': 0}[a[q]] for a in d['answers']]))
                  for d in counted if d['answers']]
        row = {'ours': ours, 'designer': theirs, 'cannot_tell': votes.count('tie')}
        if scores:
            share = float(np.mean(scores))                     # "cannot tell" is half a win
            row |= {'ours_share': round(share, 3)} | dict(zip(('low', 'high'), wilson(share, len(scores))))
        out[q] = row
        if ours < theirs:
            reasons.append(f'readers pick ours as {title} less often than the designer\'s ({ours} against {theirs})')
    out['practice'] = []
    for d in designs:
        if not d['honest']:
            row = {'id': d['id'], 'axes': d['axes'], 'scale': d.get('scale')}
            for q in QUESTIONS:
                row[q] = _votes([a[q] for a in d['answers']])
            out['practice'].append(row)
    for axis in sorted({a for d in counted for a in d['axes']}):
        for state, words in (('worse', 'ours is worse on'), ('unmeasured', 'not measured:')):
            at = [d['id'] for d in counted if d['axes'].get(axis) == state]
            if at:
                reasons.append(f'{words} {axis}: {", ".join(at)}')
    out['verdict'] = 'NOT SHOWN' if reasons else 'BETTER'
    out['reasons'] = reasons
    if not reasons:
        out['still_to_do'] = 'these readers are ours: a senior jeweller looks at the same pairs, and a caster casts some'
    return out


def read_case(sheet_dir: Path, keys: Path) -> dict:
    record = next((r for p in keys.glob('*.measure.json')
                   if (r := json.loads(p.read_text(encoding='utf-8')))['sheet_dir'] == str(sheet_dir)), None)
    if record is None:
        raise ValueError(f'no record in {keys} for {sheet_dir}')
    key = json.loads((keys / f'{record["id"]}.json').read_text(encoding='utf-8'))
    record['answers'] = [read_answer(p.read_text(encoding='utf-8'), key)
                         for p in sorted((sheet_dir / 'answers').glob('*.txt'))]
    return record


# ---------------------------------------------------------------- our build as files

def load_build(folder: Path):
    """A piece's build.py as a module, its own folder importable beside it."""
    import importlib.util
    sys.path.insert(0, str(folder))
    spec = importlib.util.spec_from_file_location('piece_build', folder / 'build.py')
    module = sys.modules['piece_build'] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def piece(folder, photo, out) -> None:
    """agent/pieces/<id>/build.py run on the photo, written as the files a case needs. ours.stl is the delivered STL,
    what the caster gets: the build's main writes it, into OUT/delivered."""
    out, folder, photo = outside(out), Path(folder).resolve(), Path(photo).resolve()
    delivered = out / 'delivered'
    delivered.mkdir(parents=True, exist_ok=True)
    if (folder / 'camera.json').exists():                        # the committed fit, not a new one
        shutil.copy(folder / 'camera.json', delivered)
    module = load_build(folder)
    made = module.build(photo)
    if len(made.poses) > 1:
        raise ValueError('castings posed one by one: the delivered STL does not lie as the photo shows them')
    module.main(str(photo), str(delivered))
    stl, = delivered.glob('*_mm.stl')
    shutil.copy(stl, out / 'ours.stl')
    made.camera.save(out / 'camera.json')
    (out / 'stones.json').write_text(json.dumps([asdict(s) for s in made.stones], default=float), encoding='utf-8')
    print(json.dumps({'faces': len(trimesh.load(stl, force='mesh').faces), 'stones': len(made.stones),
                      'photo_stones': sum(g.count for g in made.photo_stones)}))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='do', required=True)
    p = sub.add_parser('piece')
    p.add_argument('folder'), p.add_argument('photo'), p.add_argument('out')
    r = sub.add_parser('run')
    r.add_argument('case'), r.add_argument('out'), r.add_argument('--keys', required=True)
    t = sub.add_parser('tally')
    t.add_argument('sheets', nargs='+'), t.add_argument('--keys', required=True)
    a = ap.parse_args(argv)
    if a.do == 'piece':
        piece(a.folder, a.photo, a.out)
    elif a.do == 'run':
        record = run(a.case, a.out, a.keys)
        print(json.dumps({k: record[k] for k in ('id', 'honest', 'unit_scale', 'scale', 'warnings', 'axes')}, indent=1))
    else:
        keys = Path(a.keys).resolve()
        print(json.dumps(tally([read_case(Path(s).resolve(), keys) for s in a.sheets]), indent=1))


if __name__ == '__main__':
    main()
