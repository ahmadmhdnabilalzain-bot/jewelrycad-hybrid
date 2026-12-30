"""The ram's metal step, prepared before the form is signed off: the skin handed over by `locks.finish`, solid and hollow, then the casting checks.
The hollow lies in the skull alone (horns, ears, loop and cobra stay solid) and drains by two holes no photo shows: nape and jaw.

    PYTHONPATH=../../engine:. ../../.venv/bin/python -P metal.py OUT [FIELD.npy]      # FIELD: a kept build of form.build(.1).f
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.ndimage import gaussian_filter

import castability
import final_check
import form
from bench import clay, hollow, locks

BLUR = .07                     # mm, the same last smoothing as `Clay.mesh`: the metal's skin is the skin the judges saw

WALL = 1.1                     # mm, agent/skills/sculpting.md: a closed body that must feed
DRAIN = 2.2                    # mm; the check asks for 2.0
DRAINS = (((0, -1, -6), (0, -.55, -.84)), ((0, -7, 2), (0, -.8, -.6)))      # from inside the skull, and which way out: nape, underside of the jaw


def skin(field=None):
    c = form.block()
    if field is None:
        c = form.build()
    else:
        c.f = np.load(field)
    return clay.Clay(gaussian_filter(c.f, BLUR / c.step).astype(np.float32), c.lo, c.step)


def hollowed(solid, wall=WALL):
    """The solid's clay with the skull taken out from within. Returns (clay, mm3 taken out)."""
    skull = form.block()
    form.skull(skull)
    depth = np.minimum(hollow._depth(solid), hollow._depth(clay.Clay(skull.f, skull.lo, skull.step)))
    room = ndimage.binary_opening(depth > wall, hollow._ball(4))
    lab, n = ndimage.label(room)
    room = lab == 1 + np.argmax(np.bincount(lab.ravel())[1:])
    near = ndimage.binary_dilation(room, iterations=2)
    inner = gaussian_filter(np.clip(depth - wall, -2, 2), 2)       # its skin follows the depth, not the voxels
    field = solid.field.copy()
    field[near] = np.maximum(field[near], inner[near])
    g = solid.lo + np.stack(np.indices(field.shape), -1) * solid.step
    for a, d in DRAINS:
        d = np.array(d) / np.linalg.norm(d)
        q = g - np.array(a, float)
        t = q @ d
        bore = DRAIN / 2 - np.linalg.norm(q - np.maximum(t, 0)[..., None] * d, axis=-1)
        field = np.maximum(field, bore)
    return clay.Clay(field.astype(np.float32), solid.lo, solid.step), room.sum() * solid.step ** 3


def checked(metal, name, out):
    t = time.time()
    rep, F = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
    (out / f'{name}.json').write_text(json.dumps(rep, indent=1, default=castability._json_default))
    print(f'{name}: {rep["verdict"]}, {metal.volume / 1000:.2f} cm3, {time.time() - t:.0f} s')
    for k, v in rep['checks'].items():
        print('  ', k, v['verdict'], *(f'\n      {r}' for r in v.get('reasons', [])))
    return rep, F


if __name__ == '__main__':
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    solid = skin(*sys.argv[2:3])
    for name, made in (('solid', solid), ('hollow', hollowed(solid)[0])):
        metal, report = locks.finish(made)
        print(name, 'locks.finish', report, 'closed', metal.is_watertight, metal.extents.round(2))
        metal.export(out / f'{name}.stl')
        checked(metal, name, out)
        for r in final_check.check_bodies(metal, final_check.Expected('pendant', 1)):
            print('  ', r)
