"""The relief of the kada's beast head, worked in clay on the big form that head.py fitted. Every line is traced on the
museum's two views (px of the crops), by eye, on the new form; nothing of the old build's chasing is used.

    python analysis/cage_proof/head.py out/ && python analysis/cage_proof/relief.py out/     # writes out/relief.stl
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

import head
from bench import clay
from bench.camera import Camera

STEP = .07                                   # mm, the clay's grid
MASS = 2.0                                   # mm wide: a raised stroke from here up is a lock or the lobe

# (what, view, tool, width mm, height or depth mm, pixels). Locks and lobe first, then the cuts between them.
STROKES = [
    ('lock top', 1, clay.raise_, 2.0, 0.6, [(66, 84), (84, 70), (112, 55), (140, 52), (160, 60)]),
    ('lock 1', 1, clay.raise_, 2.9, 0.9, [(56, 118), (68, 99), (87, 87), (112, 81), (140, 78), (158, 80)]),
    ('lock 2', 1, clay.raise_, 2.4, 0.85, [(113, 144), (121, 131), (141, 120), (166, 117), (185, 110), (199, 98)]),
    ('lock 3', 1, clay.raise_, 2.3, 0.8, [(140, 145), (153, 134), (174, 128), (194, 119), (211, 108), (222, 102)]),
    ('lock 4', 1, clay.raise_, 2.0, 0.7, [(167, 147), (187, 139), (204, 127), (219, 114)]),
    ('lock groove 1', 1, clay.carve, .7, .35, [(98, 150), (106, 130), (125, 112), (152, 108), (178, 101)]),
    ('lock groove 2', 1, clay.carve, .6, .3, [(129, 154), (139, 139), (160, 130), (180, 122), (206, 106)]),
    ('lock groove top', 1, clay.carve, .7, .35, [(48, 128), (58, 98), (78, 76), (108, 66), (140, 64), (162, 70)]),
    ('curl', 1, clay.raise_, .7, .35, [(96, 122), (86, 119), (79, 127), (82, 138), (92, 140), (98, 132), (92, 127), (87, 130)]),
    ('curl 2', 1, clay.raise_, .6, .3, [(62, 134), (56, 128), (49, 132), (50, 140), (58, 142)]),
    ('lobe', 2, clay.raise_, 4.2, 1.1, [(42, 60), (57, 70), (84, 75), (118, 78), (148, 84), (166, 96)]),
    ('back lock', 2, clay.raise_, 3.0, 0.85, [(104, 41), (140, 48), (178, 53), (208, 66), (228, 86), (238, 108)]),
    ('lobe groove', 2, clay.carve, .7, .4, [(74, 102), (90, 98), (112, 102), (138, 112), (162, 115), (175, 108)]),
    ('lobe upper groove', 2, clay.carve, .6, .3, [(66, 59), (90, 62), (124, 61), (158, 67), (178, 84), (180, 102)]),
    ('lobe end', 2, clay.carve, .5, .25, [(150, 100), (162, 104), (172, 98), (172, 90), (166, 86)]),
    ('upper lid', 2, clay.raise_, .8, .4, [(66, 39), (73, 32), (84, 31), (93, 36), (99, 44)]),
    ('lower lid', 2, clay.raise_, .7, .3, [(69, 47), (80, 49), (92, 47)]),
    ('eye ball', 2, clay.raise_, 1.3, .5, [(79, 39), (85, 39)]),
    ('pupil', 2, clay.carve, .5, .25, [(81, 38), (82.5, 38)]),
    ('mouth', 2, clay.carve, .7, .4, [(72, 152), (86, 166), (107, 172), (134, 172), (160, 166), (175, 158)]),
    ('lower lip', 2, clay.carve, .5, .25, [(80, 164), (96, 177), (122, 180), (150, 180), (168, 174)]),
    ('lip curl', 2, clay.carve, .5, .3, [(72, 152), (78, 148), (85, 151), (84, 158)]),
    ('nostril ring', 2, clay.raise_, .6, .3, [(181, 131), (188, 137), (182, 145), (174, 140), (178, 132)]),
    ('nostril', 2, clay.carve, .6, .35, [(181, 138), (182.5, 138)]),
    ('nose crease', 2, clay.carve, .5, .3, [(200, 132), (212, 139), (228, 142)]),
    ('nose bridge', 2, clay.carve, .5, .3, [(206, 119), (222, 122)]),
    ('nose end', 2, clay.carve, .7, .35, [(222, 74), (240, 100), (246, 124), (240, 146)]),
    ('collar cut 1', 2, clay.carve, .6, .3, [(30, 52), (22, 80), (22, 110), (30, 132)]),
    ('rosette boss', 2, clay.raise_, 1.2, .45, [(63, 134), (68, 134)]),
]
# the rosette's rays and the punched ground of the cheek
STROKES += [(f'ray {i}', 2, clay.carve, .3, .15,
             [(65 + r * np.cos(t), 134 - r * np.sin(t)) for r in (8.5, 13.5)])
            for i, t in enumerate(np.radians(np.arange(80, 291, 17)))]
STROKES += [(f'dot {i}', 2, clay.carve, .35, .15, [(x, y), (x + 1.2, y)])
            for i, (x, y) in enumerate((x + (6 if k % 2 else 0), y) for k, y in enumerate((112, 119, 126, 133))
                                       for x in range(98, 152, 12))]


STROKES.sort(key=lambda s: not (s[2] is clay.raise_ and s[3] >= MASS))
LAST_MASS = [s[0] for s in STROKES if s[2] is clay.raise_ and s[3] >= MASS][-1]


def main(out: str) -> None:
    out = Path(out)
    d = json.loads((out / 'view2.json').read_text())
    cams = {1: head.camera('view1'),
            2: Camera(np.array(d['rot']), d['dist'], d['focal'], d['cx'], d['cy'], d['width'], d['height'])}
    form = clay.load(out / 'head.stl')
    box = form.mesh.bounds + [[-2], [2]]                      # room for what is raised
    work = clay.model(form, clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), step=STEP, box=box)
    refused, done = [], []
    for what, view, tool, width, depth, px in STROKES:
        try:
            line = clay.trace_line(work, cams[view], px)
            run = {}
            if tool is clay.raise_ and width >= MASS:        # a lock: thin at the root and the tip, full in the middle
                width, depth = np.array([.45, 1, 1, .7, .35]) * width, np.array([.4, 1, 1, .7, .25]) * depth
                run = dict(sharp=.7, taper=1.6)
            elif len(px) >= 3:
                run = dict(taper=.8)
            work = tool(work, line, width=width, **{'height' if tool is clay.raise_ else 'depth': depth}, **run)
            done.append((what, line))
        except ValueError as e:                              # the tool's own refusal: the line, the wall or the grid
            refused.append(f'{what}: {e}')
        if what == LAST_MASS:                                # one skin again before anything is cut into it
            for _, line in done:
                for point in line.points[::max(len(line.points) // 6, 1)]:
                    work = clay.smooth(work, clay.Ball(point, 1.2), .08)
    metal, report = clay.finish(work)
    metal.export(out / 'relief.stl')
    print(f'{len(STROKES) - len(refused)} of {len(STROKES)} strokes; {report}')
    print('\n'.join(refused))


if __name__ == '__main__':
    main(sys.argv[1])
