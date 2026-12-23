"""Session D's blind drawing: comfort-fit band, a bezel collar with its seat and hole, 90 milgrain beads. All in mm,
finger axis Z, angle from +X toward +Y. Run: python build.py  ->  ring.stl"""
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

R_OUT, HALF_W, CORNER = 10.60, 3.0, 0.30
C_IN, R_IN = 24.15, 15.15          # the inner face: the one arc through (9.30, +-3) and (9.00, 0)
AROUND, ARC = 480, 24              # facets round the band; per corner (chord error under 0.001 mm)


def arc(cr, cz, rad, a0, a1, n):
    a = np.linspace(a0, a1, n)
    return np.c_[cr + rad * np.cos(a), cz + rad * np.sin(a)]


def section():
    """(r, z), counter-clockwise: outer face, top side, inner arc, bottom side, every corner a 0.30 radius."""
    fz = HALF_W - CORNER
    fr = C_IN - np.sqrt((R_IN - CORNER) ** 2 - fz ** 2)          # inner corner's centre, inside the inner arc
    t = np.arctan2(fz, fr - C_IN)                                # direction from the inner arc's centre to it
    half = 2 * np.pi - t if t < 0 else 2 * np.pi - t             # its mirror below
    top = arc(fr, fz, CORNER, np.pi / 2, t, ARC)
    inner = arc(C_IN, 0.0, R_IN, t, half, 4 * ARC)
    bottom = arc(fr, -fz, CORNER, 2 * np.pi - t, 3 * np.pi / 2, ARC)
    return np.vstack([arc(R_OUT - CORNER, -fz, CORNER, -np.pi / 2, 0.0, ARC),
                      arc(R_OUT - CORNER, fz, CORNER, 0.0, np.pi / 2, ARC),
                      top, inner[1:-1], bottom])


def along_x(radius, x0, x1):
    return m3d.Manifold.cylinder(x1 - x0, radius, radius, 360).rotate((0, 90, 0)).translate((x0, 0, 0))


def build():
    band = m3d.Manifold.revolve(m3d.CrossSection([section().tolist()]), AROUND)
    ring = band + along_x(2.0, 9.90, 11.80) - along_x(1.5, 11.10, 12.5) - along_x(1.0, 8.0, 11.2)
    # its top reaches z = 2.70, the line where the corner rounding starts: a facet corner exactly there pinches the STL,
    # so the sphere's facets are turned a little (the sphere is the same)
    grain = m3d.Manifold.sphere(0.30, 40).rotate((3.1, 2.3, 0)).translate((R_OUT, 0, 2.40))
    return m3d.Manifold.batch_boolean([ring] + [grain.rotate((0, 0, 4.0 * i)) for i in range(90)], m3d.OpType.Add)


if __name__ == "__main__":
    m = build().to_mesh()
    out = trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=False)
    out.export(Path(__file__).with_name("ring.stl"))
    back = trimesh.load(Path(__file__).with_name("ring.stl"))
    r = np.hypot(back.vertices[:, 0], back.vertices[:, 1])
    print("watertight", back.is_watertight, "bodies", len(back.split()), "faces", len(back.faces))
    print("volume", round(back.volume, 3), "bounds", back.bounds.round(3).tolist())
    mid = back.vertices[(np.abs(back.vertices[:, 2]) < 0.05) & (back.vertices[:, 0] < 0)]
    print("inner radius at mid-width", round(float(np.hypot(mid[:, 0], mid[:, 1]).min()), 3))
