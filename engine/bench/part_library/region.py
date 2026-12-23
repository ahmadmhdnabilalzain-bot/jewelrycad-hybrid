"""A surface texture inside an outline traced on the photo: the rest of the face stays polished.

    metal = textured(metal, trace.to_chart(cam, trace.Flat(), traced_px), 'hammered')

The textures and their gauges are `texture.apply_layers`; this finds the faces. It reads the outline from the top
(+Z), so for a band use `texture.apply_layers` with a region name.
"""
from __future__ import annotations

import shapely
import texture
import trimesh

KINDS = ('hammered', 'florentine', 'rigato', 'bark', 'diamond_cut', 'scale', 'brushed', 'fur')
AREA_FROM = 3.0       # mm2: smaller than this a texture does not read
EDGE = 0.1            # mm, faces are split to this before the outline picks them: a coarser border shows its teeth


def textured(metal: trimesh.Trimesh, outline, kind: str, **gauges) -> trimesh.Trimesh:
    """outline: (x, y) mm; kind: one of KINDS; gauges: pitch, depth, width, angle_deg as `texture.TEXTURES` has them."""
    if kind not in KINDS:
        raise ValueError(f'texture {kind!r}: one of {KINDS}')
    edge = shapely.Polygon(outline)
    if not edge.is_valid or edge.area < AREA_FROM:
        raise ValueError(f'the outline must not cross itself and holds at least {AREA_FROM:g} mm2')

    def facing(m):
        return m.face_normals[:, 2] > 0.35

    near = shapely.contains_xy(edge.buffer(2 * EDGE), *metal.triangles_center[:, :2].T)
    corners = shapely.intersects(edge, shapely.polygons(metal.triangles[:, :, :2]))
    fine, _, _ = texture.refine(metal, facing(metal) & (near | corners), EDGE)
    inside = shapely.contains_xy(edge, *fine.vertices[:, :2].T)
    mask = facing(fine) & inside[fine.faces].all(1)     # a face over the edge would carry the cut outside
    if not mask.any():
        raise ValueError('no face of the metal lies inside the outline, seen from the top')
    out, _ = texture.apply_layers(fine, [{'kind': kind, 'region': mask, **gauges}], ring=False, clean=False)
    return out
