"""A ring drawn from curves marked on its photo (bench.start): one or several wires with open ends, crossings and swirls,
or an outline as the top, laid on the finger's cylinder, each with its own width and thickness. The inner diameter is the
ordered one. A curve's place on the finger is read; its thickness is not, and the back that the view hides is not.

  camera: {top: {centre: [x, y]}}      # looking straight down on the top; centre: the photo point over the finger's axis,
                                       # the finger running up the photo. Or `camera: {ring: ...}` for a three-quarter view
  - {name: over, shape: curve, points: [[x, y], ..], width_px: 40, thick_mm: 1.3}     # closed: true; smooth: false
  - {name: shank, shape: shank, width_mm: 2.2, thick_mm: 1.3, ends: [[x, y], [x, y]]}  # the plain band; ends: where
                                                                    # it meets the top, one each side (or gap_deg: 70)
"""
import json
import time
from dataclasses import fields
from pathlib import Path

import manifold3d as m3d
import numpy as np

from bench import camera, fit_photo, start
from bench.checklist import Order
from bench.piece import Piece
from cad import pendants

SHAPES = ('curve', 'shank')
STEP_MM = 0.45


def _marks_on_finger(cam: camera.Camera, pixels: np.ndarray, radius: float, name: str) -> np.ndarray:
    """Photo pixels -> (arc length from the head at `radius`, y): the first hit on the cylinder round the finger."""
    origin, ray = (np.broadcast_to(a, (len(pixels), 3)) for a in cam.rays(pixels))
    a = (ray[:, [0, 2]] ** 2).sum(1)
    b = 2 * (origin[:, [0, 2]] * ray[:, [0, 2]]).sum(1)
    c = (origin[:, [0, 2]] ** 2).sum(1) - radius ** 2
    under = b * b - 4 * a * c
    if (under < 0).any():
        raise ValueError(f'{name}: {pixels[under < 0][0].round().tolist()} lies outside the finger\'s own outline '
                         f'({2 * radius:.1f} mm): a part standing off the finger is not a curve on it')
    hit = origin + ray * ((-b - np.sqrt(under)) / (2 * a))[:, None]
    return np.stack([np.unwrap(np.arctan2(hit[:, 0], hit[:, 2])) * radius, hit[:, 1]], 1)


def _swept(flat: np.ndarray, width: float, thick: float, radius: float, r_in: float) -> m3d.Manifold:
    """A wire of an elliptical section along flat points (arc, y), wrapped round the finger: its underside on r_in.
    A chain of hulls, so a curve that crosses itself stays one solid."""
    ball = m3d.Manifold.sphere(width / 2, 16).scale((1, 1, thick / width))
    at = [ball.translate((float(u), float(v), thick / 2)) for u, v in flat]
    made = m3d.Manifold.batch_boolean([m3d.Manifold.batch_hull([a, b]) for a, b in zip(at, at[1:])], m3d.OpType.Add)

    def wrap(v):
        u, y, h = v
        return (r_in + h) * np.sin(u / radius), y, (r_in + h) * np.cos(u / radius)
    return made.refine_to_length(STEP_MM).warp(wrap)


def part(element: dict, cam: camera.Camera, r_in: float) -> m3d.Manifold:
    """One element's solid. element: a curve's pixels, or the shank's arc."""
    name, thick = element['name'], float(element.get('thick_mm', start.THICK_MM))
    radius = r_in + thick / 2
    if element['shape'] == 'shank':
        width, gap = float(element['width_mm']), float(element.get('gap_deg', 0))
        first, last = gap / 2, 360 - gap / 2
        if ends := element.get('ends'):                                # where the band meets the top, on each side
            a, b = sorted(np.degrees(_marks_on_finger(cam, np.asarray([p], float), radius, name)[0, 0] / radius) % 360
                          for p in ends)
            if not a < 180 < b:
                raise ValueError(f'{name}: `ends` are two points, one on each side of the top')
            first, last = a, b
        arc = np.radians(np.linspace(first, last, int((last - first) / 3) + 2)) * radius
        flat = np.stack([arc, np.zeros(len(arc))], 1)
    else:
        width = float(element.get('width_mm') or element.get('width_px', 0) / cam.px_per_mm)
        p = np.asarray(element.get('points', []), float)
        if len(p) < 2:
            raise ValueError(f'{name}: a curve has two points or more')
        closed, fine = bool(element.get('closed')), STEP_MM * cam.px_per_mm
        p = np.c_[p, np.zeros(len(p))]
        p = (pendants._catmull(p, closed, fine) if element.get('smooth', True) else pendants._resample_line(p, fine, closed))
        if closed:
            p = np.vstack([p, p[:1]])
        flat = _marks_on_finger(cam, p[:, :2], radius, name)
    if min(width, thick) < 2 * start.FLOOR_MM:
        raise ValueError(f'{name}: {width:.2f} x {thick:.2f} mm is thinner than {2 * start.FLOOR_MM} mm cannot be cast')
    return _swept(flat, width, thick, radius, r_in)


def metal(elements: list, cam: camera.Camera, r_in: float):
    """All elements as one body; a part that does not touch the rest is named, not bridged."""
    solids = {e['name']: part(e, cam, r_in) for e in elements}
    whole = m3d.Manifold.batch_boolean(list(solids.values()), m3d.OpType.Add)
    bodies = sorted((b for b in whole.decompose() if b.volume() > start.SPECK_MM3), key=lambda b: -b.volume())
    if len(bodies) > 1:
        apart = [n for n, s in solids.items() if (s ^ bodies[0]).volume() <= start.SPECK_MM3]
        raise ValueError(f'these do not touch the rest: {", ".join(apart)}. Let the curves meet, or narrow the shank\'s gap_deg')
    return start._mesh(bodies[0], 'ring of curves')


def build_piece(elements: list, seen: dict, r_in: float, order: dict) -> Piece:
    cam = camera.Camera(**{**seen, 'rot': np.array(seen['rot'])})
    return Piece(metal(elements, cam, r_in), [], Order(**order), cam, None)


def run(folder: Path, order: dict, cut, spec: dict) -> dict:
    t0 = time.monotonic()
    mask = np.asarray(cut.getchannel('A')) > 128
    if order['kind'] != 'ring' or not order.get('inner_diameter_mm'):
        raise ValueError('shape: curve is for a ring with "inner_diameter_mm" in order.json')
    elements, marks = spec['elements'], spec.get('camera') or {}
    for e in elements:
        if e.get('shape') not in SHAPES:
            raise ValueError(f'element {e.get("name")!r}: no draft for this shape: {e.get("shape")} (beside curves: {SHAPES})')
        if not str(e.get('name', '')).isidentifier():
            raise ValueError(f'element name {e.get("name")!r}: give each element its own plain name')
    question, scale_from = None, 'the camera marks'
    if top := marks.get('top'):
        mm_px, scale_from, question = start.scale_of(order, spec, mask)
        cam, note = camera.facing(cut.size, float(mm_px), tuple(top['centre'])), 'taken as straight above the top, as marked'
    elif marks:
        cam, note = start.camera_of_marks(order, marks, mask)
        if 'ring' in marks:
            camera.band_over(folder / 'cutout.png', cam, order['inner_diameter_mm']).save(folder / 'camera.png')
            start._under_its_limit(cam, note)
    else:
        raise ValueError('curves need a camera: `camera: {top: {centre: [x, y]}}` or `camera: ring:`')
    r_in = order['inner_diameter_mm'] / 2
    made = metal(elements, cam, r_in)
    kept = {f.name: order[f.name] for f in fields(Order) if f.name in order and f.name != 'bail'}
    kept.setdefault('design', 'design')
    kept['karat'] = f'{start.karat_of(order)}k'
    text = '\n'.join(['"""A ring of curves from bench.start: change a curve\'s points, width or thickness."""',
                      'from bench import ring_curves', '', f'ELEMENTS = {elements!r}', f'CAMERA = {cam.to_dict()!r}', '', '',
                      'def build(photo):', f'    return ring_curves.build_piece(ELEMENTS, CAMERA, {r_in!r}, {kept!r})', ''])
    build = start._write_build(folder, text)

    width = min(cut.width, fit_photo.WIDTH)
    have = fit_photo.shadow(cam, made, width)
    regions = fit_photo.regions(fit_photo._shrunk(mask, width), have, cut.width / width / cam.px_per_mm)
    parts = []
    for e in elements:
        p = np.asarray(e.get('points', []), float)
        parts.append(dict(name=e['name'], shape=e['shape'], points=e.get('points', []), args={},
                          box_px=[*p.min(0).round().tolist(), *p.max(0).round().tolist()] if len(p) else 'not on the photo'))
    start.picture(folder, cut, mask, have, parts)
    seconds = round(time.monotonic() - t0, 1)
    lines = [f'# Start of {folder.name}', ''] + ([f'**Ask first: {question}.**', ''] if question else [])
    lines += [f'- scale: {1 / cam.px_per_mm:.4f} mm per px, from {scale_from}', f'- camera: {note}',
              f'- written: {build} in {seconds} s', f'- inner diameter: {2 * r_in} mm as ordered', '',
              f"## Outline against the photo: overlap {regions['overlap']}, worst {regions['worst_mm']} mm at the {regions['worst']}",
              '', '## Not finished: a draft, not the piece', '']
    for e in elements:
        if e['shape'] == 'shank':
            lines.append(f"- {e['name']}, back of the shank: not seen. {e['width_mm']} x {e.get('thick_mm', start.THICK_MM)} mm "
                         'as given; ask the customer')
        elif 'thick_mm' not in e:
            lines.append(f"- {e['name']}: thickness not read, {start.THICK_MM} mm assumed")
    lines += ['- thickness and section of every curve: taken as given, a photo from above does not show them',
              '- stones, seats and prongs on the curves are not set']
    (folder / 'start.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return dict(mm_per_px=1 / cam.px_per_mm, question=question, parts=parts, regions=regions, build=build, seconds=seconds, flat=False)
