"""A picture of a part to look at (no Blender): front, three quarters and side.

    show(metal, 'out.png')
"""
from __future__ import annotations

import numpy as np
from judge import render_mesh
from PIL import Image

VIEWS = ((0, 0, 0), (35, 30, 0), (90, 0, 0))     # azimuth, elevation, roll; front is down +Z


def show(metal, path, size: int = 500, views=VIEWS) -> None:
    Image.fromarray(np.hstack(render_mesh(metal, views, size=size))).save(path)
