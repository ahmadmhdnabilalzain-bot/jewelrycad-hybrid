"""The solids test_round_trip.py and test_round_trip_record.py both compare."""
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from trimesh.transformations import rotation_matrix

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'engine')]

import round_trip as R

tmp = Path(tempfile.mkdtemp())


def piece(leaves=((0, 3.2), (25, 2.6), (70, 2.0)), major=9.3, tall=0.55) -> trimesh.Trimesh:
    """A band with flat leaves at uneven angles, each leaning to one side: it has no mirror image of itself."""
    band = trimesh.creation.torus(major_radius=major, minor_radius=0.8, major_sections=96, minor_sections=24)
    band.apply_transform(rotation_matrix(np.pi / 2, (1, 0, 0)))
    parts = [band]
    for deg, long in leaves:
        leaf = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
        leaf.apply_scale((long / 2, 1.3, tall)).apply_transform(rotation_matrix(0.6, (0, 0, 1)))
        leaf.apply_translation((0, 0.9, 10.1)).apply_transform(rotation_matrix(np.radians(deg), (0, 1, 0)))
        parts.append(leaf)
    return trimesh.boolean.union(parts, engine='manifold')


def save(mesh, name) -> Path:
    mesh.export(tmp / f'{name}.stl')
    return tmp / f'{name}.stl'


original = save(piece(), 'original')


def against(mesh, name) -> dict:
    return R.compare_solids(save(mesh, name), original, towards=(0, 0, 1))
