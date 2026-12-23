"""Synthetic whole-photo scenes like Tripo makes them, for engine/test_nonring*.py."""
import math
from types import SimpleNamespace as NS

import numpy as np
import trimesh

import nonring as N


def union(parts):
    return trimesh.boolean.union(parts, engine='manifold')


def cyl(a, b, r, sections=24):
    return trimesh.creation.cylinder(radius=r, segment=[a, b], sections=sections)


def disc(c, r=6.0, h=2.0):
    d = trimesh.creation.cylinder(radius=r, height=h, sections=96)  # face XY, normal Z
    d.apply_translation(c)
    return d


def chain_scene():
    """A 12 mm pendant disc hanging at the bottom of a V chain (Ø 0.6 wire) 80 mm across, Y up, face XY."""
    top = np.array([0, 6.5, 0])
    parts = [disc([0, 0, 0]), cyl([0, 5.5, 0], top, 0.6)]
    for s in (-1, 1):
        parts.append(cyl(top, [s * 40, 70, 0], 0.3))
    return union(parts)


def pair_scene():
    """Two 12 mm drops 30 mm apart, each with a Ø 0.5 French-hook-like wire rising 14 mm above it, face YZ like
    Tripo's H7 (normal X)."""
    parts = []
    for z in (-15, 15):
        d = disc([0, 0, 0])
        d.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0]))
        d.apply_translation([0, 0, z])
        parts += [d, cyl([0, 5.5, z], [0, 20, z], 0.25), cyl([0, 20, z], [0, 20, z + 5], 0.25)]
    return union(parts)


def loop_scene(r=30.0, minor=2.5):
    """A bracelet loop of centreline radius r, axis Z."""
    return trimesh.creation.torus(major_radius=r, minor_radius=minor, major_sections=128, minor_sections=24)


def spec(category, ptype, findings=(), stones=(), symmetry='mirror'):
    st = [NS(role=s[0], shape=s[1], count=s[2], size_mm_est=s[3]) for s in stones]
    return NS(piece=NS(category=category, type=ptype), findings=[NS(type=t) for t in findings], stones=st,
              symmetry=symmetry, main_stone=lambda: st[0] if st else None)


def repaired(cp):
    """The job's repair of the cast part (floor=True as in run_job: the caps must not read as a photo floor, H4)."""
    out, rep = N.repair_part(cp, floor=True)
    assert rep['solid'] and not rep.get('floor_sheets'), (rep['volume_mm3'], rep['solid_mm3_grid'], rep.get('floor_sheets'))
    return out


def grid(m, cells=160):
    return N.analysis_grid(m, cells=cells, repaired=m)


def cuff_scene():
    """A bracelet loop with a gap at one side."""
    cuff = loop_scene()
    cut = trimesh.creation.box([20, 20, 10])
    cut.apply_translation([30, 0, 0])
    cuff = trimesh.boolean.difference([cuff, cut], engine='manifold')
    return cuff
