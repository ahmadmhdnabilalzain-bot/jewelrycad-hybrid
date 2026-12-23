"""Five neighbouring locks of the kada head with `clay.lock`, on the big form that head.py fitted: crest paths, widths and
heights read from view 1 (px of the crop). Each grows out of the skin over the first third of its length and has a fine
groove along its crest. `lock.jpg` shows them beside the photo and the old head, in raking light and in gold.

    python analysis/cage_proof/head.py out/ && python analysis/cage_proof/lock.py out/     # writes out/lock.stl
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

import head
from bench import clay

# crest from root to tip, widths in px spread along it, heights in mm along it; listed from the lowest to the highest
LOCKS = [
    ([(167, 149), (187, 139), (204, 127), (219, 113), (226, 104)], [14, 28, 30, 22, 0], (.3, .7, .8, .6, .2)),
    ([(138, 150), (153, 134), (174, 127), (194, 118), (211, 107), (223, 99)], [16, 30, 34, 30, 20, 0], (.4, .8, .95, .8, .5, .2)),
    ([(108, 153), (119, 132), (141, 119), (166, 116), (185, 109), (199, 97), (206, 90)], [16, 32, 36, 34, 28, 18, 0],
     (.4, .9, 1.1, 1.0, .8, .5, .2)),
    ([(56, 98), (70, 80), (90, 66), (114, 56), (140, 53), (160, 60), (166, 69), (159, 72)], [12, 22, 26, 26, 22, 16, 10, 0],
     (.3, .6, .8, .8, .7, .6, .4, .2)),
    ([(50, 133), (58, 115), (72, 99), (90, 89), (110, 83), (130, 79), (147, 81), (155, 89), (150, 96), (143, 93)],
     [9, 16, 24, 32, 34, 31, 24, 15, 9, 0], (.3, .7, 1.0, 1.2, 1.3, 1.2, 1.0, .8, .55, .3)),
]
GROOVE_MM = (.4, .15)       # width, depth: a chaser's line along the crest
GROOVE_PART = (.2, .8)       # of the crest's points: not into the root, not to the tip


def locks(form: clay.Clay, cam) -> clay.Clay:
    parts = []
    for crest, wide, high in LOCKS:
        length = np.linalg.norm(np.diff(crest, axis=0), axis=1).sum() / cam.px_per_mm
        parts.append(clay.lock(cam, crest, np.array(wide) / cam.px_per_mm, high, off=-.2, root=length / 3))
    work = clay.masses(form, cam, parts)
    for part in parts:
        run = np.asarray(part.crest)
        run = run[int(GROOVE_PART[0] * len(run)):int(GROOVE_PART[1] * len(run))]
        work = clay.carve(work, clay.trace_line(work, cam, run), *GROOVE_MM, profile='v', sharp=.5, taper=.3)
    return work


def main(out: str) -> None:
    form = clay.load(Path(out) / 'head.stl')
    work = clay.model(form, clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), step=.07,
                      box=form.mesh.bounds + [[-2], [2]])
    metal, report = clay.finish(locks(work, head.camera('view1')))
    metal.export(Path(out) / 'lock.stl')
    print(report)


if __name__ == '__main__':
    main(sys.argv[1])
