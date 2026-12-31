"""The ring, camera and photo test_head_to_head.py and test_head_to_head_sheets.py both use."""
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'engine')]

from bench import camera as CAM
from bench import look

tmp = Path(tempfile.mkdtemp())


def ring(granules=8) -> trimesh.Trimesh:
    """A 1.6 mm band round a 17 mm finger (axis Y) with a row of 1.4 mm granules on its head (+Z)."""
    band = trimesh.creation.torus(major_radius=9.3, minor_radius=0.8, major_sections=96, minor_sections=24)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    parts = [band]
    for a in np.linspace(-0.55, 0.55, 8)[:granules]:
        ball = trimesh.creation.icosphere(subdivisions=2, radius=0.7)
        ball.apply_translation((10.3 * np.sin(a), 0, 10.3 * np.cos(a)))
        parts.append(ball)
    return trimesh.boolean.union(parts, engine='manifold')


def save(mesh, name) -> Path:
    mesh.export(tmp / f'{name}.stl')
    return tmp / f'{name}.stl'


cam = CAM.facing((600, 600), 0.04, (300, 300))
designer = ring()
alpha = look.silhouette(cam, designer, 600)
photo = tmp / 'photo.png'
Image.fromarray(np.dstack([np.full((*alpha.shape, 3), 128, np.uint8), alpha.astype(np.uint8) * 255])).save(photo)
