"""Probe for tools.yaml#shank_sweep and #boolean_union (not a CI test: CadQuery is not a project dependency yet).

Checks that a CadQuery multisection sweep of a tapered half-shank gives a valid solid, and that
manifold3d accepts its tessellation only after the vertices are welded.

Run:  uv run --no-project --python 3.13 --with cadquery --with manifold3d --with numpy --with trimesh \
          python probes/shank_sweep_probe.py
Result 2026-10-20 (cadquery 2.x, manifold3d 3.x):
    sweep: Solid valid=True volume=97.41
    raw tessellation -> manifold3d: Error.NotManifold (per-face vertices are not shared)
    welded (trimesh merge_vertices) -> watertight=True, NoError, volume=97.36 (0.05 % chord loss at tol 0.005)
"""
import math

import cadquery as cq
import manifold3d as m3d
import numpy as np
import trimesh

ID = 17.32          # US 7
R = ID / 2


def section(theta_deg, w, t):
    """Rect w (along the finger axis Y) x t (radial), inner face on the rail; theta 0 = 12 o'clock."""
    th = math.radians(theta_deg)
    origin = cq.Vector(R * math.sin(th), 0, R * math.cos(th))
    tangent = cq.Vector(math.cos(th), 0, -math.sin(th))
    plane = cq.Plane(origin=origin, xDir=cq.Vector(0, 1, 0), normal=tangent)
    return cq.Workplane(plane).center(0, t / 2).rect(w, t).val()


# half-shank from the right shoulder (40 deg) to the bottom (180 deg), tapering 3.0x1.8 -> 2.0x1.7
angles, widths, thicks = [40, 90, 135, 180], [3.0, 2.6, 2.2, 2.0], [1.8, 1.7, 1.7, 1.7]
pts = [cq.Vector(R * math.sin(math.radians(a)), 0, R * math.cos(math.radians(a))) for a in (40, 110, 180)]
path = cq.Wire.assembleEdges([cq.Edge.makeThreePointArc(*pts)])
wires = [section(a, w, t) for a, w, t in zip(angles, widths, thicks)]

solid = cq.Solid.sweep_multi(wires, path, makeSolid=True, isFrenet=False)
print("sweep:", type(solid).__name__, "valid", solid.isValid(), "volume", round(solid.Volume(), 2))

verts, faces = solid.tessellate(0.005, 0.1)
V = np.array([(p.x, p.y, p.z) for p in verts], dtype=np.float32)
F = np.array(faces, dtype=np.uint32)
raw = m3d.Manifold(m3d.Mesh(vert_properties=V, tri_verts=F))
print("raw tessellation:", raw.status())

mesh = trimesh.Trimesh(V, F, process=True)
mesh.merge_vertices(digits_vertex=6)
welded = m3d.Manifold(m3d.Mesh(vert_properties=mesh.vertices.astype(np.float32),
                               tri_verts=mesh.faces.astype(np.uint32)))
print("welded:", "watertight", mesh.is_watertight, welded.status(), "volume", round(welded.volume(), 2))
assert welded.status() == m3d.Error.NoError
