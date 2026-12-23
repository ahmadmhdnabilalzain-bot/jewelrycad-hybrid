"""The first hour's opening step: from order.json and photo.png to a build.py that already lies on the photo's outline.

    python -m bench.start <job folder>        # from engine/; then fill <job>/elements.yaml and run it again

No model is asked: the agent reads the photo and writes elements.yaml (page: agent/skills/start.md). Each element
becomes a named part, the simplest solid on its own outline, for the live bench and for `build(photo)`. The view is taken
as face-on; depth and thickness are starting values that no photo shows.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from dataclasses import fields
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
import yaml
from PIL import Image, ImageDraw, ImageOps
from scipy import ndimage as ndi
from skimage.measure import approximate_polygon, find_contours

from . import camera, cutout, finished, fit_photo, stones_on_photo
from .checklist import Order

SHAPES = ('plate', 'dome', 'wire', 'stones')
ASSUMED_MM = dict(ring=24.0, pendant=35.0, earrings=20.0, bracelet=70.0, necklace=160.0, brooch=45.0)   # longest side
LEVELS = 10                    # steps of a starting dome
THICK_MM = 1.2                 # a plate's and a dome's starting depth, until a stated size or a second view says
MARK = '# written by bench.start: '
TEMPLATE = """# What the photo shows. Fill this in from the photo, then run `python -m bench.start <job>` again.
# Points are photo pixels. One element per thing a jeweller would make separately.
#   - {name: band, shape: wire, points: [[x, y], ..], width_px: 60}           # along its middle
#   - {name: face, shape: plate, points: [[x, y], ..], thick_mm: 1.2, z_mm: 0}   # its outline; holes: [[..], ..] its openings
#   - {name: boss, shape: dome, points: [[x, y], ..], height_mm: 2.0, z_mm: 1.2} # its outline
#   - {name: melee, shape: stones, points: [[x, y], ..]}                      # the outline of one field of stones
# scale: {from: [x, y], to: [x, y], mm: 17.3}        # any one dimension, if the order states one
# vocabulary: [settings.pave]                          # agent design vocabulary ids, for the nearest finished pieces
elements:
"""


def read_order(folder: Path) -> dict:
    path = folder / 'order.json'
    if not path.is_file():
        raise ValueError(f'{path}: no order. Write at least {{"kind": "ring"}}')
    order = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(order, dict) or not order.get('kind'):
        raise ValueError(f'{path}: give "kind" (ring, pendant, earrings, bracelet, necklace, brooch)')
    return order


def cut_out(folder: Path) -> Image.Image:
    """The photo with the piece's mask as its alpha; written to cutout.png."""
    photo = ImageOps.exif_transpose(Image.open(folder / 'photo.png'))
    if 'A' not in photo.getbands() or np.asarray(photo.getchannel('A')).min() > 128:
        try:
            photo = cutout.cut(photo).image
        except cutout.NotPlain as e:
            raise ValueError(f'photo.png cannot be cut out here ({e}). From engine/: keep the original, then '
                             'python preprocess.py <original> <job>/photo.png') from e
    photo.convert('RGBA').save(folder / 'cutout.png')
    return photo.convert('RGBA')


def scale_of(order: dict, spec: dict, mask: np.ndarray) -> tuple[float, str, str | None]:
    """(mm per pixel, where it comes from, the question to ask first or None)."""
    if given := spec.get('scale'):
        px = float(np.hypot(*np.subtract(given['to'], given['from'])))
        if not (px > 0 and given['mm'] > 0):
            raise ValueError(f'elements.yaml scale needs two different points and mm above 0, got {given}')
        return given['mm'] / px, 'elements.yaml scale', None
    holes, n = ndi.label(ndi.binary_fill_holes(mask) & ~mask)
    if order['kind'] == 'ring' and order.get('inner_diameter_mm') and n:
        big = 1 + int(np.argmax(ndi.sum_labels(np.ones_like(holes), holes, np.arange(1, n + 1))))
        y, x = np.nonzero(holes == big)
        if len(x) > .08 * mask.sum():
            d = np.stack([x - x.mean(), y - y.mean()])
            long_px = 4 * np.sqrt(np.linalg.eigvalsh(np.cov(d))[-1])             # a filled ellipse's long axis
            return order['inner_diameter_mm'] / long_px, 'the finger hole seen in the photo', None
    ys, xs = np.nonzero(mask)
    longest = max(np.ptp(xs), np.ptp(ys))
    assumed = ASSUMED_MM.get(order['kind'])
    if assumed is None:
        raise ValueError(f'unknown kind {order["kind"]!r}: one of {sorted(ASSUMED_MM)}')
    return assumed / longest, f'ASSUMED: longest side {assumed} mm', (
        'one real dimension of the piece (add `scale:` to elements.yaml). Every size below is assumed until then')


def traced(mask: np.ndarray) -> tuple[list, list]:
    """The mask's largest outline and the openings inside it, as polygons."""
    def lines(m):
        return [np.round(approximate_polygon(q - 1, 2.0)[:, ::-1], 1).tolist() for q in find_contours(np.pad(m, 1).astype(float), .5)]
    filled = ndi.binary_fill_holes(mask)
    holes, n = ndi.label(filled & ~mask)
    big = [i for i in range(1, n + 1) if (holes == i).sum() >= .002 * mask.sum()]
    outer = max(lines(filled), key=lambda q: np.prod(np.ptp(q, axis=0)))
    return outer, [line for i in big for line in lines(holes == i)]


def _ball(at, r: float) -> m3d.Manifold:
    return m3d.Manifold.sphere(r, 24).translate(tuple(map(float, at)))


def solid(shape: str, points, mm_px: float, centre, *, thick_mm: float = THICK_MM, height_mm: float = 2.0,
          width_px: float = 0.0, z_mm: float = 0.0, stones=(), holes=()) -> trimesh.Trimesh:
    """One element's starting solid, in piece mm: x right, y up, z towards the lens. centre: the photo pixel over 0, 0."""
    p = np.atleast_2d(np.asarray(points, float))
    xy = np.stack([(p[:, 0] - centre[0]) * mm_px, (centre[1] - p[:, 1]) * mm_px], 1)
    if shape == 'wire':
        r = width_px * mm_px / 2
        if not r > 0 or len(p) < 2:
            raise ValueError('a wire needs width_px above 0 and two points or more')
        ends = [_ball((x, y, z_mm), r) for x, y in xy]
        made = m3d.Manifold.batch_boolean([m3d.Manifold.batch_hull([a, b]) for a, b in zip(ends, ends[1:])], m3d.OpType.Add)
    elif shape == 'stones':
        if not len(stones):
            raise ValueError('no stones were read in this field: give their places as shape: dome elements')
        made = m3d.Manifold.batch_boolean([_ball(((x - centre[0]) * mm_px, (centre[1] - y) * mm_px, z_mm), d * mm_px / 2)
                                           for x, y, d in stones], m3d.OpType.Add)
    else:
        if len(p) < 3:
            raise ValueError(f'a {shape} needs an outline of 3 points or more')
        lines = [xy] + [np.stack([(q[:, 0] - centre[0]) * mm_px, (centre[1] - q[:, 1]) * mm_px], 1)
                        for q in (np.asarray(h, float) for h in holes)]
        face = m3d.CrossSection(lines, m3d.FillRule.EvenOdd)
        if shape == 'plate':
            made = face.extrude(thick_mm)
        else:
            # a dome as LEVELS steps, each the outline drawn in by what a half ellipse of this height takes off there
            low, high = 0.0, float(np.ptp(xy, axis=0).max())
            for _ in range(20):
                mid = (low + high) / 2
                low, high = (mid, high) if face.offset(-mid, m3d.JoinType.Round).area() > 0 else (low, mid)
            steps = []
            for i in range(LEVELS):
                up = i / LEVELS
                ring = face.offset(-low * (1 - np.sqrt(1 - up ** 2)), m3d.JoinType.Round)
                steps.append(ring.extrude(.3 + height_mm * (i + 1) / LEVELS))
            made = m3d.Manifold.batch_boolean(steps, m3d.OpType.Add)
        made = made.translate((0.0, 0.0, float(z_mm)))
    return _mesh(made, shape)


def _mesh(made: m3d.Manifold, what: str) -> trimesh.Trimesh:
    if made.status() != m3d.Error.NoError or made.is_empty():
        raise ValueError(f'no solid came of this {what} ({made.status()}): its outline crosses itself or encloses nothing')
    v = made.to_mesh()
    return trimesh.Trimesh(v.vert_properties[:, :3], v.tri_verts)


def join(solids) -> trimesh.Trimesh:
    """The parts as one mesh; those that touch are one body."""
    made = [m3d.Manifold(m3d.Mesh(np.asarray(s.vertices, np.float32), np.asarray(s.faces, np.uint32))) for s in solids]
    for one in made:
        _mesh(one, 'part')                                                        # an open part would vanish from the sum
    return _mesh(m3d.Manifold.batch_boolean(made, m3d.OpType.Add), 'build')


def _parts_of(spec: dict, cut: Image.Image) -> list[dict]:
    out, names = [], set()
    for e in spec['elements']:
        name, shape = str(e.get('name', '')), e.get('shape')
        if not name.isidentifier() or name in names:
            raise ValueError(f'element name {name!r}: give each element its own plain name')
        names.add(name)
        if shape not in SHAPES:
            raise ValueError(f'element {name!r}: shape {shape!r} is not one of {SHAPES}')
        if not e.get('points'):
            raise ValueError(f'element {name!r} has no points')
        made = {k: e[k] for k in ('thick_mm', 'height_mm', 'width_px', 'z_mm', 'holes') if k in e}
        part = dict(name=name, shape=shape, points=e['points'], args=made)
        if shape == 'stones':
            got = stones_on_photo.find_stones(np.asarray(cut), e['points'])
            made['stones'] = [[round(float(x), 1), round(float(y), 1), round(float(d), 1)]
                              for (x, y), d in zip(got.pixels, got.seen_px)]
            part['read'] = f'{len(got.pixels)} stones: {got.why}'
        p = np.asarray(e['points'], float)
        part['box_px'] = [*p.min(0).round().tolist(), *p.max(0).round().tolist()]
        out.append(part)
    return out


def _script(order: dict, parts: list, mm_px: float, centre, size) -> str:
    kept = {f.name: order[f.name] for f in fields(Order) if f.name in order and f.name != 'bail'}
    kept.setdefault('design', 'design')
    drawn = [p for p in parts if p['shape'] != 'stones' or p['args'].get('stones')]
    body = ['"""A starting shape from bench.start: every solid is the simplest one on its outline. Make each part right."""',
            'from bench import camera, start', 'from bench.piece import Piece', 'from bench.checklist import Order', '',
            f'MM_PX = {float(mm_px)!r}', f'CENTRE = ({centre[0]:.1f}, {centre[1]:.1f})', '', '',
            'def camera_of(photo):', f'    return camera.facing(({size[0]}, {size[1]}), MM_PX, CENTRE)', '', '']
    for p in drawn:
        args = ''.join(f', {k}={v!r}' for k, v in p['args'].items())
        body += [f"def part_{p['name']}(photo):", f"    return start.solid({p['shape']!r}, {p['points']}, MM_PX, CENTRE{args})", '', '']
    listed = ', '.join(f"Part('{p['name']}', part_{p['name']}, photo" + (", material='white')" if p['shape'] == 'stones' else ')')
                       for p in drawn)
    metal = ', '.join(f"part_{p['name']}(photo)" for p in drawn if p['shape'] != 'stones')
    body += ['def parts(photo):', '    from bench.live import Part', f'    return [{listed}]', '', '',
             'def build(photo):', f'    return Piece(start.join([{metal}]), [], Order(**{kept!r}), camera_of(photo), [])', '']
    return '\n'.join(body)


def _write_build(folder: Path, text: str) -> str:
    """build.py, unless someone has worked on it: then build.new.py."""
    path = folder / 'build.py'
    if path.is_file():
        first, _, rest = path.read_text(encoding='utf-8').partition('\n')
        if first != MARK + hashlib.sha256(rest.encode()).hexdigest()[:16]:
            path = folder / 'build.new.py'
    path.write_text(f'{MARK}{hashlib.sha256(text.encode()).hexdigest()[:16]}\n{text}', encoding='utf-8')
    return path.name


def nearest(order: dict, spec: dict) -> list[str]:
    ids = set(spec.get('vocabulary') or [])
    if not ids:
        return ['none looked up: add `vocabulary: [ids]` to elements.yaml']
    if order['kind'] not in finished.FAMILY_WORDS:
        return [f'none looked up: {order["kind"]!r} is no family of the finished pieces {list(finished.FAMILY_WORDS)}']
    return [f'{p.id}: shares {", ".join(shared)} (agent/pieces/{p.id}/)' for p, shared in finished.most_like(order['kind'], ids)] or [
        'no finished piece shares an element']


def start(folder) -> dict:
    t0 = time.monotonic()
    folder = Path(folder)
    order, cut = read_order(folder), cut_out(folder)
    mask = np.asarray(cut.getchannel('A')) > 128
    if not mask.any():
        raise ValueError('the cut-out is empty: photo.png shows no piece')
    spec_path = folder / 'elements.yaml'
    spec = (yaml.safe_load(spec_path.read_text(encoding='utf-8')) or {}) if spec_path.is_file() else {}
    if not spec.get('elements'):
        outer, openings = traced(mask)
        body = dict(name='body', shape='plate', points=outer, holes=openings)
        if not spec_path.is_file():
            spec_path.write_text(TEMPLATE + '  - ' + json.dumps(body) + '\n', encoding='utf-8')
        spec = dict(spec, elements=[body])
    mm_px, scale_from, question = scale_of(order, spec, mask)
    mm_px = float(mm_px)
    ys, xs = np.nonzero(mask)
    centre = ((xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2)
    parts = _parts_of(spec, cut)
    drawn = [p for p in parts if p['shape'] != 'stones' or p['args'].get('stones')]
    if not drawn:
        raise ValueError('nothing to build: ' + '; '.join(f"{p['name']}: {p.get('read')}" for p in parts))
    solids = {p['name']: solid(p['shape'], p['points'], mm_px, centre, **p['args']) for p in drawn}
    cam = camera.facing(cut.size, mm_px, centre)
    width = min(cut.width, fit_photo.WIDTH)
    have = np.logical_or.reduce([fit_photo.shadow(cam, s, width) for s in solids.values()])
    regions = fit_photo.regions(fit_photo._shrunk(mask, width), have, mm_px * cut.width / width)
    build = _write_build(folder, _script(order, parts, mm_px, centre, cut.size))

    picture = Image.alpha_composite(Image.new('RGBA', cut.size, 'white'), cut).convert('RGB')
    red = np.asarray(Image.fromarray(have).resize(cut.size))
    picture = Image.fromarray(np.where((red ^ mask)[..., None], (np.asarray(picture) * .4 + np.array([255, 0, 0]) * .6),
                                       np.asarray(picture)).astype(np.uint8))
    draw = ImageDraw.Draw(picture)
    for p in parts:
        draw.rectangle(p['box_px'], outline=(0, 90, 255), width=2)
        draw.text((p['box_px'][0] + 3, p['box_px'][1] + 2), p['name'], fill=(0, 90, 255))
    picture.save(folder / 'start.png')

    seconds = round(time.monotonic() - t0, 1)
    lines = [f'# Start of {folder.name}', '']
    patches, n = ndi.label(mask)
    loose = sum((patches == i).sum() > .001 * mask.sum() for i in range(1, n + 1)) - 1
    if question:
        lines += [f'**Ask first: {question}.**', '']
    lines += [f'- scale: {mm_px:.4f} mm per px, from {scale_from}',
              '- camera: taken as face-on (camera.facing); if the piece is turned, fit it before judging depth',
              f'- cut-out: cutout.png, {int(mask.sum())} px of piece; picture: start.png (red: where the shape and the photo differ)',
              f'- written: {build} in {seconds} s']
    if loose > 0:
        lines += [f'- **{loose} separate patch(es) in the cut-out.** If they are shadow, not metal, cut the photo again before '
                  'trusting the table below']
    lines += ['', '## Parts', '', '| part | shape | box on the photo (px) | read |', '|---|---|---|---|']
    lines += [f"| {p['name']} | {p['shape']} | {p['box_px']} | {p.get('read', '')} |" for p in parts]
    lines += ['', f"## Outline against the photo: overlap {regions['overlap']}, worst {regions['worst_mm']} mm at the {regions['worst']}",
              '', '| region | wider mm | narrower mm |', '|---|---|---|']
    lines += [f"| {n} | {r['wider_mm']} | {r['narrower_mm']} |" for n, r in regions['regions'].items()]
    lines += ['', '## Nearest finished pieces', ''] + [f'- {s}' for s in nearest(order, spec)]
    library = Path(__file__).resolve().parents[2] / 'agent' / 'LIBRARY.md'
    lines += ['', '## Library parts (agent/LIBRARY.md)', '']
    lines += [f'- {h[3:]}' for h in library.read_text(encoding='utf-8').splitlines() if h.startswith('## ')]
    (folder / 'start.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return dict(mm_per_px=mm_px, question=question, parts=parts, regions=regions, build=build, seconds=seconds)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('python -m bench.start <job folder with order.json and photo.png>')
    done = start(sys.argv[1])
    if done['question']:
        print('ASK FIRST:', done['question'])
    print(f"{done['build']} and start.md written in {done['seconds']} s; overlap {done['regions']['overlap']}, worst "
          f"{done['regions']['worst_mm']} mm at the {done['regions']['worst']}")
