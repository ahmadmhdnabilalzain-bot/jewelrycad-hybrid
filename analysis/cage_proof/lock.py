"""One lock of the kada head with `clay.lock`, on the big form that head.py fitted: its crest path, widths and heights
read from view 1 (px of the crop). `lock.jpg` shows it beside the photo and the old head.

    python analysis/cage_proof/head.py out/ && python analysis/cage_proof/lock.py out/     # writes out/lock.stl
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

import head
from bench import clay

PATH = [(50, 133), (58, 115), (72, 99), (90, 89), (110, 83), (130, 79), (147, 81), (155, 89), (150, 96), (143, 93)]
WIDE_PX = [9, 16, 24, 32, 34, 31, 24, 15, 9, 0]
HIGH_MM = (.3, .7, 1.0, 1.2, 1.3, 1.2, 1.0, .8, .55, .3)


def main(out: str) -> None:
    cam = head.camera('view1')
    form = clay.load(Path(out) / 'head.stl')
    work = clay.model(form, clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), step=.07,
                      box=form.mesh.bounds + [[-2], [2]])
    metal, report = clay.finish(clay.masses(work, cam, [clay.lock(cam, PATH, np.array(WIDE_PX) / cam.px_per_mm, HIGH_MM, off=-.35, root=1.5)]))
    metal.export(Path(out) / 'lock.stl')
    print(report)


if __name__ == '__main__':
    main(sys.argv[1])
