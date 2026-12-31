"""The third set for the judge's card (RJ-04): what our own catalogue pieces could not carry. A closed gap, the dot of an
Arabic letter gone or moved, one engraved line gone, relief 30 % shallower. Ten cases, four true, on small pieces made
here.

    python analysis/judge_card/fine2.py OUT_DIR --key KEY.json --seed N

Pass mark, fixed before any reading: every fault named in a remark, no true piece refused."""
from __future__ import annotations

import argparse
import json
import random
import shutil
import tempfile
from pathlib import Path

import cases
import fine
import numpy as np
import trimesh
from bench import judging
from bench.camera import Camera
from bench.checklist import Order
from bench.piece import Piece
from manifold3d import CrossSection, FillRule, Manifold
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from scipy.spatial.transform import Rotation

FAR, FRAME_PX, FILL_PX = 400.0, 900, 760


def disc(r: float, h: float, z: float = 0.0) -> Manifold:
    return Manifold.cylinder(h, r, r, 96).translate((0, 0, z))


def box(size, at) -> Manifold:
    return Manifold.cube(size, True).translate(at)


def bail(top: float) -> Manifold:
    ring = (CrossSection.circle(1.9, 64) - CrossSection.circle(1.1, 64)).extrude(1.2)
    return ring.translate((0, top + 1.2, 0))


def letter(char: str) -> list[CrossSection]:
    """The letter's separate marks, biggest first (the body, then its dot), 10 mm on the longer side, centred."""
    path = TextPath((0, 0), char, size=10, prop=FontProperties(family='DejaVu Sans', weight='bold'))
    whole = CrossSection(path.to_polygons(), FillRule.EvenOdd)
    x0, y0, x1, y1 = whole.bounds()
    whole = whole.translate((-(x0 + x1) / 2, -(y0 + y1) / 2)).scale((10 / max(x1 - x0, y1 - y0),) * 2)
    return sorted(whole.decompose(), key=lambda c: -c.area())


def lettered(char: str, dot: str = 'kept') -> Manifold:
    marks = letter(char)
    if len(marks) != 2:
        raise ValueError(f'{char!r} has {len(marks)} marks, expected a body and one dot')
    body, point = marks
    if dot == 'moved':
        point = point.translate((2.4, 0))
    out = disc(9, 1.2) + bail(9) + body.extrude(.8).translate((0, 0, 1.1))
    return out if dot == 'gone' else out + point.extrude(.8).translate((0, 0, 1.1))


def open_ring(closed: bool = False) -> Manifold:
    band = (CrossSection.circle(10, 128) - CrossSection.circle(8.2, 128)).extrude(2.2)
    if closed:
        return band
    band -= box((1.6, 5, 6), (0, 9, 0))
    for x in (-1.3, 1.3):
        band += Manifold.sphere(1.25, 48).translate((x + (.45 if x > 0 else -.45), 9, 1.1))
    return band


def crescent(closed: bool = False) -> Manifold:
    shape = CrossSection.circle(9, 128) - CrossSection.circle(6, 128).translate((0, 1.2))
    out = shape.extrude(1.6)
    if not closed:
        out -= box((1.2, 6, 6), (0, -6, 0))
    return out + bail(7.6)


def tag(lines: int = 3) -> Manifold:
    out = box((14, 22, 1.4), (0, 0, .7)) - Manifold.cylinder(4, 1.3, 1.3, 48).translate((0, 8.6, -1))
    for y, width in ((2.5, 10), (-1.5, 8), (-5.5, 10))[:3] if lines == 3 else ((2.5, 10), (-5.5, 10)):
        out -= box((width, .55, 1), (0, y, 1.4))
    return out


def medal(relief: float = 1.0) -> Manifold:
    petal = Manifold.sphere(1.0, 48).scale((3.4, 1.5, 1.5 * relief)).translate((4.2, 0, 0))
    flower = Manifold.sphere(1.0, 48).scale((2.0, 2.0, 2.2 * relief))
    for turn in range(8):
        flower += petal.rotate((0, 0, 45 * turn))
    flower -= box((30, 30, 10), (0, 0, -5))
    return disc(10, 1.2) + bail(10) + flower.translate((0, 0, 1.1))


DESIGNS = {'beh': lambda: lettered('ب'), 'nun': lambda: lettered('ن'), 'open_ring': open_ring,
           'crescent': crescent, 'tag': tag, 'medal': medal}
FAULTS = (('beh', 'dot_gone', lambda: lettered('ب', 'gone')), ('nun', 'dot_moved', lambda: lettered('ن', 'moved')),
          ('open_ring', 'gap_closed', lambda: open_ring(True)), ('crescent', 'gap_closed', lambda: crescent(True)),
          ('tag', 'line_gone', lambda: tag(2)), ('medal', 'relief_shallow', lambda: medal(.7)))
TRUE = ('beh', 'open_ring', 'tag', 'medal')


def piece(solid: Manifold) -> Piece:
    mesh = cases._mesh(solid)
    centre = mesh.bounds.mean(axis=0)
    mesh.apply_translation(-centre)
    rot = Rotation.from_euler('xy', (-16, 14), degrees=True).as_matrix().T
    shown = mesh.vertices @ rot.T
    k = FILL_PX / float(np.ptp(shown[:, :2], axis=0).max())
    camera = Camera(rot, FAR, k * FAR, FRAME_PX / 2, FRAME_PX / 2, FRAME_PX, FRAME_PX)
    return Piece(trimesh.Trimesh(mesh.vertices, mesh.faces), [], Order('pendant'), camera, [])


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('out', type=Path)
    a.add_argument('--key', type=Path, required=True)
    a.add_argument('--seed', type=int, required=True)
    a = a.parse_args()
    out, key = a.out.resolve(), a.key.resolve()
    if key.is_relative_to(out):
        raise ValueError('the key must not lie among the cases: a reader is given that folder')
    out.mkdir(parents=True, exist_ok=True)
    names = random.Random(a.seed)
    rows = [(d, None, DESIGNS[d]) for d in TRUE] + list(FAULTS)
    names.shuffle(rows)
    order = sorted(DESIGNS)
    written = []
    with tempfile.TemporaryDirectory() as work:
        photos = {}
        for design, fault, make in rows:
            shown = piece(make())
            if fault and fine.changed(piece(DESIGNS[design]()), shown) < fine.MIN_PIXELS:
                raise ValueError(f'{design} {fault}: nobody could see it from the camera')
            if design not in photos:
                rng = np.random.default_rng([a.seed, order.index(design)])
                photos[design] = cases.stand_in_photo(piece(DESIGNS[design]()), rng, Path(work) / design)[0]
            case = ''.join(names.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(6))
            pack = Path(work) / case
            text = judging.pack(photos[design], shown, pack, size=900)
            (out / case).mkdir()
            for picture in 'ABC':
                shutil.copyfile(pack / f'{picture}.jpg', out / case / f'{picture}.jpg')
            (out / case / 'card.txt').write_text(text.replace(str(pack), f'{out.name}/{case}'), encoding='utf-8')
            written.append({'case': case, 'design': design, 'fault': fault})
            key.write_text(json.dumps(written, indent=1) + '\n', encoding='utf-8')
            print(case, flush=True)


if __name__ == '__main__':
    main()
