"""The ram's metal step, prepared before the form is signed off: the skin handed over by `locks.finish`, solid and hollow, then the casting checks.
The hollow lies in the skull (horns, ears, loop and cobra stay solid) and drains by two holes no photo shows: nape and jaw.

    PYTHONPATH=../../engine:. ../../.venv/bin/python -P metal.py OUT [FIELD.npy [DETAIL.npy]]      # FIELD: a kept form.build(.1).f; DETAIL: detail.py's field of the same form
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.ndimage import gaussian_filter

import castability
import detail
import final_check
import form
from bench import clay, hollow, locks

BLUR = .07                     # mm, the same last smoothing as `Clay.mesh`: the metal's skin is the skin the judges saw

WALL = 1.5                     # mm. 1.1 (agent/skills/sculpting.md) left 10 to 11 feeders, 1.5 with the taper 5 and no abrupt step
ROOTS, TAPER = 4., .4          # the room reaches (ROOTS - WALL / TAPER) mm past the bare skull at most, and closes gently: TAPER mm of depth for each mm outwards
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
    """The field (mm, + inside the room) of the room in the skull and its two drains, on the solid's grid; mm3 of the room."""
    skull = form.block()
    form.skull(skull)
    out = ndimage.distance_transform_edt(skull.f > 0).astype(np.float32) * skull.step
    deep = np.where(skull.f > 0, -out, hollow._depth(clay.Clay(skull.f, skull.lo, skull.step)))      # mm inside the bare skull, - outside it
    # the room does not end at the skull: it tapers on into the roots of horns, ears and loop, so that no thin wall meets a thick root
    depth = np.minimum(hollow._depth(solid), (deep + ROOTS) * TAPER)
    room = ndimage.binary_opening(depth > wall, hollow._ball(4))
    lab, n = ndimage.label(room)
    room = lab == 1 + np.argmax(np.bincount(lab.ravel())[1:])
    near = ndimage.binary_dilation(room, iterations=2)
    field = np.where(near, gaussian_filter(np.clip(depth - wall, -2, 2), 2), -2)       # its skin follows the depth, not the voxels
    g = solid.lo + np.stack(np.indices(field.shape), -1) * solid.step
    for a, d in DRAINS:
        d = np.array(d) / np.linalg.norm(d)
        q = g - np.array(a, float)
        t = q @ d
        field = np.maximum(field, DRAIN / 2 - np.linalg.norm(q - np.maximum(t, 0)[..., None] * d, axis=-1))
    return field.astype(np.float32), room.sum() * solid.step ** 3


def taken_out(solid, room, step):
    """The solid (its grid may be finer) less the room (a field on a grid of `step` from the same corner)."""
    f = solid.field.copy()
    y, z = (np.arange(n) * solid.step / step for n in f.shape[1:])
    for k in range(len(f)):                                  # plane by plane: the fine grid is 2 GB
        at = np.meshgrid(y, z, indexing='ij')
        f[k] = np.maximum(f[k], ndimage.map_coordinates(room, [np.full(at[0].shape, k * solid.step / step), *at], order=1, mode='nearest'))
    return clay.Clay(f, solid.lo, solid.step)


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
    plain = skin(*sys.argv[2:3])
    room, mm3 = hollowed(plain)
    if len(sys.argv) > 3:
        fine = form.block(detail.STEP)
        fine.f = np.load(sys.argv[3])
        solid = clay.Clay(fine.f, fine.lo, fine.step)
    else:
        solid = plain
    for name in ('solid', 'hollow'):
        metal, report = locks.finish(solid if name == 'solid' else taken_out(solid, room, plain.step))
        print(name, 'locks.finish', report, 'closed', metal.is_watertight, 'bodies', metal.body_count, metal.extents.round(2), flush=True)
        np.savez(out / f'{name}.npz', v=metal.vertices, f=metal.faces, n=metal.vertex_normals)
        metal.export(out / f'{name}.stl')
        checked(metal, name, out)
        for r in final_check.check_bodies(metal, final_check.Expected('pendant', 1)):
            print('  ', r, flush=True)
