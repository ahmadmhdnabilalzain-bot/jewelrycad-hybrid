"""Three locks of the kada head with `clay.masses`, on the big form that head.py fitted: outlines and crests traced on
view 1 (px of the crop), listed from the lowest to the highest. `locks.jpg` shows them beside the photo and the old head.

    python analysis/cage_proof/head.py out/ && python analysis/cage_proof/locks.py out/     # writes out/locks.stl
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

import head
from bench import clay

LOCK3=clay.Mass([(130,152),(146,132),(170,120),(194,110),(214,98),(228,96),(234,108),(218,130),(196,144),(170,154),(146,162),(132,162)], .8,
                crest=[(140,151),(156,137),(176,129),(198,120),(214,108),(228,101)])
LOCK2=clay.Mass([(100,150),(106,126),(122,112),(146,105),(170,101),(192,90),(210,82),(216,92),(204,110),(184,123),(160,130),(140,136),(126,148),(114,163)], 1.0,
                crest=[(108,151),(118,130),(138,119),(164,115),(188,104),(208,87)])
LOCK1=clay.Mass([(46,128),(56,98),(76,78),(104,64),(138,60),(168,68),(176,82),(166,96),(140,100),(114,104),(94,114),(78,128),(68,142),(52,142)], 1.2,
                crest=[(56,130),(66,104),(86,86),(112,78),(142,76),(168,81)])


def main(out: str) -> None:
    form = clay.load(Path(out) / 'head.stl')
    work = clay.model(form, clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), step=.07,
                      box=form.mesh.bounds + [[-2], [2]])
    metal, report = clay.finish(clay.masses(work, head.camera('view1'), [LOCK3, LOCK2, LOCK1]))
    metal.export(Path(out) / 'locks.stl')
    print(report)


if __name__ == '__main__':
    main(sys.argv[1])
