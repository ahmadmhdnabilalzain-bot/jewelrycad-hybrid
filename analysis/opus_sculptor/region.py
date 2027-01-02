"""Brow, eye and folds of the kada's left head (Met 446732) in three ways, beside the photo: region.jpg.

    python analysis/opus_sculptor/region.py out/      # from the repository's root, engine environment; about 6 minutes

(a) the old build alone; (b) the old build with clay.masses, raise_ and carve over it; (c) `lock.lay`: crest-led locks on
the old build's sunk ground. All at a clay step of 0.06 mm, the half that view 1 shows, same camera, same light.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'agent/pieces/met446732')]
import build as old
import head_locks
import lock
from bench import checklist, clay, look, machines
from bench.camera import Camera

STEP = .06
CROP, BOX, TIMES = (0, 539), (36, 44, 232, 190), 6                  # the photo in sheet.jpg; the part shown; enlargement
OTHERS = (0, 1, 2, 3, 6, 7, 8, 12, 13, 14, 15, 17, 18, 19)           # the old rolls that (c) keeps: collar, dome, nose, mouth
ORDER = checklist.Order('bracelet', '18k', 'yellow', bodies=1, design='opus_region', bangle=True, length_mm=158.9)


def camera(times: float = 5, box=(0, 0, 264, 231)) -> Camera:
    d = json.loads((ROOT / 'analysis/cage_proof/cameras.json').read_text())['view1']
    return Camera(np.array(d['rot']), d['dist'], d['focal'] * times, (d['cx'] - box[0]) * times, (d['cy'] - box[1]) * times,
                  int((box[2] - box[0]) * times), int((box[3] - box[1]) * times))


def half(c: clay.Clay) -> clay.Clay:
    """The side of the hoop's plane that view 1 shows."""
    k = int((-.4 - c.lo[2]) / c.step)
    return replace(c, field=c.field[:, :, k:].copy(), lo=c.lo + [0, 0, k * c.step])


def closed(c: clay.Clay):
    c.field[:, :, 0] = np.maximum(c.field[:, :, 0], c.step)
    metal, _ = clay.finish(c)
    return metal


def with_masses(c: clay.Clay, cam: Camera) -> clay.Clay:
    M = clay.Mass
    third = M([(785, 860), (775, 780), (810, 720), (880, 670), (960, 620), (1040, 550), (1095, 480), (1130, 430), (1165, 450),
               (1140, 530), (1080, 610), (990, 680), (900, 740), (850, 800), (840, 860)], .30,
              crest=[(818, 850), (820, 790), (860, 730), (940, 672), (1040, 603), (1117, 515)])
    second = M([(640, 860), (645, 770), (690, 695), (760, 645), (840, 612), (905, 585), (925, 605), (870, 650), (800, 690),
                (750, 745), (735, 800), (740, 865)], .35, crest=[(692, 850), (696, 775), (738, 695), (802, 645), (885, 608)])
    first = M([(495, 860), (500, 750), (540, 660), (610, 595), (720, 555), (810, 540), (890, 515), (960, 455), (1010, 410),
               (1035, 430), (980, 520), (905, 575), (810, 605), (720, 630), (655, 690), (620, 760), (608, 865)], .40,
              crest=[(545, 850), (541, 758), (574, 676), (645, 612), (738, 578), (816, 560), (891, 534), (957, 487)])
    c = clay.masses(c, cam, [third, second, first])
    for px, wide, deep in (([(930, 575), (850, 618), (760, 645), (700, 690), (645, 755), (625, 850)], .42, .28),
                           ([(1090, 490), (1000, 585), (900, 660), (835, 700), (780, 755), (760, 850)], .42, .28),
                           ([(300, 640), (345, 560), (430, 512), (520, 492), (640, 508), (760, 508), (860, 472)], .42, .3)):
        c = clay.carve(c, clay.trace_line(c, cam, px), wide, deep, 'v', taper=.8, leave=.2)
    crest = [(310, 560), (380, 485), (480, 430), (600, 400), (720, 395), (810, 410)]
    return clay.raise_(c, clay.trace_line(c, cam, crest), 1.4, .15, 'round', taper=1.5)


def with_locks(plain: clay.Clay, cam: Camera) -> clay.Clay:
    rest = half(old.modelled(plain, [r for i, r in enumerate(old.ROLLS) if i in OTHERS]))
    ground, seen = half(old.ground(plain)), half(plain)
    base = lock.on(ground, gaussian_filter(ground.field, .4 / STEP))          # its kinks would print on every lock
    field = lock.lay(base, seen, rest.field, head_locks.SIDE, cam)
    field = lock.ball(base, seen, field, cam, *head_locks.EYE)
    return lock.on(ground, gaussian_filter(field, .7))                        # the sharp valleys have saw teeth without it


def main(out: str) -> None:
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    plain, trace = old.rough_clay(STEP), camera()
    was = half(old.head_clay(STEP))
    made = {'(a) old way: even bars': was, '(b) old + masses, raise_, carve': with_masses(was, trace),
            '(c) crest-led locks (lock.py)': with_locks(plain, trace)}
    wide, high = 784, 584
    sheet = Image.new('RGB', (4 * wide + 30, 2 * high + 50), 'white')
    draw, font = ImageDraw.Draw(sheet), ImageFont.load_default(22)
    photo = Image.open(ROOT / 'agent/pieces/met446732/sheet.jpg').convert('RGB')
    photo = photo.crop((CROP[0] + BOX[0], CROP[1] + BOX[1], CROP[0] + BOX[2], CROP[1] + BOX[3]))
    columns = [('photo, Met 446732 (public domain; 527 px copy)', [photo])]
    cam = camera(TIMES, BOX)
    for name, c in made.items():
        metal = closed(c)
        metal.export(out / f'{name[1]}.stl')
        found = machines.table(metal, ORDER)
        print(name, {k: found['measures'][k] for k in ('wall', 'wire', 'gap', 'detail')},
              'printers', sum(a['answer'] == 'yes' for a in found['printers'].values()), 'of', len(found['printers']))
        gold = look.render(metal, [], cam, out / name[1] / 'gold', views=('photo',), size=1176)['photo']
        low = look.raking(metal, cam, out / name[1] / 'low', views=('photo',), size=1176, above_deg=28)['photo']
        columns.append((name, [look.on_white(p).convert('RGB') for p in (gold, low)]))
    for i, (name, pictures) in enumerate(columns):
        draw.text((i * (wide + 10) + 4, 8), name, fill='black', font=font)
        for j, p in enumerate(pictures):
            sheet.paste(p.resize((wide, high), Image.LANCZOS), (i * (wide + 10), 40 + j * (high + 10)))
    sheet.save(out / 'region.jpg', quality=92)


if __name__ == '__main__':
    main(sys.argv[1])
