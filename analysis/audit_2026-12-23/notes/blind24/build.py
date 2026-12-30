"""Session 24's blind pieces for audit 02. DO NOT READ if you are marking them: run, then look at the picture only.

    PYTHONPATH=engine python analysis/audit_2026-12-23/notes/blind24/build.py ring1 OUT      (ring1..3, pend1, pend2)

Writes OUT/photo.png (1500 px, transparent ground) and OUT/given.txt. `--key` after OUT also prints the truth.
"""
import json
import shutil
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from bench import camera, look
from scipy.spatial.transform import Rotation

BORE = {'ring1': 16.5, 'ring2': 18.2, 'ring3': 17.3}
RINGS = {  # plain radial, plain wide, head radial, head wide, swell half-angle deg, fall-off power, stone across, turn, lean
    'ring1': (1.15, 1.9, 2.55, 3.7, 62, 1.6, 4.6, 33, 27),
    'ring2': (1.35, 2.6, 1.95, 5.2, 78, 1.0, 5.4, -28, 31),
    'ring3': (1.05, 1.5, 2.9, 2.6, 46, 2.4, 3.8, 24, 23),
}


def man(mesh: trimesh.Trimesh) -> m3d.Manifold:
    return m3d.Manifold(m3d.Mesh(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.uint32)))


def mesh_of(body: m3d.Manifold) -> trimesh.Trimesh:
    out = body.to_mesh()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)


def rod(a, b, r: float) -> m3d.Manifold:
    ball = m3d.Manifold.sphere(r, 32)
    return m3d.Manifold.batch_hull([ball.translate(tuple(a)), ball.translate(tuple(b))])


def stone(d: float, centre) -> trimesh.Trimesh:
    """A round brilliant's silhouette: table .55 across, crown .16 high, pavilion .43 deep."""
    a = np.linspace(0, 2 * np.pi, 33)[:-1]
    rings = [(0.275 * d, 0.16 * d), (0.5 * d, 0.0)]
    pts = [np.column_stack([r * np.cos(a), r * np.sin(a), np.full(len(a), z)]) for r, z in rings]
    hull = trimesh.Trimesh(np.vstack([*pts, [[0, 0, -0.43 * d]]])).convex_hull
    return hull.apply_translation(centre)


def band(bore: float, t0, w0, ts, ws, half, power) -> tuple[m3d.Manifold, list]:
    """A band whose radial thickness and width swell towards the head (+Z). Finger axis Y."""
    n, k = 360, 48
    theta = np.linspace(-np.pi, np.pi, n, endpoint=False)
    bump = np.clip(1 - np.abs(np.degrees(theta)) / half, 0, 1) ** power
    thick, wide = t0 + (ts - t0) * bump, w0 + (ws - w0) * bump
    phi = np.linspace(0, 2 * np.pi, k, endpoint=False)
    c, s = np.cos(phi), np.sin(phi)
    u = np.sign(c) * np.abs(c) ** 0.6                  # a soft rectangle: flat inside, rounded edges
    v = np.sign(s) * np.abs(s) ** 0.6
    r = bore / 2 + thick[:, None] * (u + 1) / 2
    y = wide[:, None] * v / 2
    verts = np.stack([r * np.sin(theta)[:, None], y, r * np.cos(theta)[:, None]], axis=2).reshape(-1, 3)
    faces = []
    for i in range(n):
        for j in range(k):
            a, b = i * k + j, ((i + 1) % n) * k + j
            d, e = i * k + (j + 1) % k, ((i + 1) % n) * k + (j + 1) % k
            faces += [[a, b, e], [a, e, d]]
    mesh = trimesh.Trimesh(verts, faces, process=False)
    if mesh.volume < 0:
        mesh.invert()
    rows = [[int(a), round(float(thick[i]), 2), round(float(wide[i]), 2)]
            for a in range(-90, 91, 15) for i in [int(np.argmin(np.abs(np.degrees(theta) - a)))]]
    return man(mesh), rows


def ring(name: str):
    t0, w0, ts, ws, half, power, d, turn, lean = RINGS[name]
    bore = BORE[name]
    body, rows = band(bore, t0, w0, ts, ws, half, power)
    top = bore / 2 + ts
    girdle = top + 0.45 * d
    body += m3d.Manifold.cylinder(girdle - top + 0.3 - 0.12 * d, 0.3 * d, 0.46 * d, 64).translate((0, 0, top - 0.3))
    body -= m3d.Manifold.cylinder(d, 0.2 * d, 0.45 * d, 64).translate((0, 0, girdle - 0.6 * d))
    for a in np.radians([45, 135, 225, 315]):
        foot = np.array([0.36 * d * np.cos(a), 0.36 * d * np.sin(a), top - 0.1])
        knee = np.array([0.53 * d * np.cos(a), 0.53 * d * np.sin(a), girdle])
        tip = np.array([0.43 * d * np.cos(a), 0.43 * d * np.sin(a), girdle + 0.17 * d])
        body += rod(foot, knee, 0.42) + rod(knee, tip, 0.42)
    body -= m3d.Manifold.cylinder(40, bore / 2, bore / 2, 360, True).rotate((90, 0, 0))
    front = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)      # along the finger, head up
    rot = front @ Rotation.from_euler('zx', (turn, lean), degrees=True).as_matrix()
    key = {'inner_diameter_mm': bore, 'stone_mm': d, 'columns': 'deg from head (- is picture left), radial mm, wide mm',
           'rows': rows}
    return body, [stone(d, (0, 0, girdle))], rot, f'inner diameter {bore} mm', key


def pendant(name: str):
    """Face +Z, +Y up."""
    if name == 'pend1':
        a = np.linspace(0, 2 * np.pi, 120, endpoint=False)
        rim = np.column_stack([5.3 * np.sin(a) * (0.55 + 0.45 * np.sin(a / 2)), 8.4 * np.cos(a), np.zeros(len(a))])
        body = m3d.Manifold.batch_boolean([rod(p, q, 0.62) for p, q in zip(rim, np.roll(rim, -1, axis=0))], m3d.OpType.Add)
        d, at = 4.4, np.array([0.0, -3.1, 0.4])
        body += m3d.Manifold.cylinder(1.4, 0.42 * d, 0.52 * d, 48).translate((at[0], at[1], at[2] - 1.5))
        body -= m3d.Manifold.cylinder(3.0, 0.2 * d, 0.46 * d, 48).translate((at[0], at[1], at[2] - 2.4))
        body += rod((0, -8.4, 0), at + (0, -0.45 * d, -0.9), 0.6) + rod((0, 8.4, 0), at + (0, 0.45 * d, -0.9), 0.5)
        top, turn, lean, gems = 8.4, 14, -12, [stone(d, at)]
    else:
        disc = m3d.Manifold.sphere(7.2, 160).scale((1.0, 1.0, 0.36))
        body = disc - m3d.Manifold.sphere(6.4, 120).scale((1.0, 1.0, 0.36)).translate((0, 0, -0.9))
        body = body.trim_by_plane((0.0, 0.0, 1.0), 0.0)
        for i in range(6):
            a = np.radians(60 * i + 30)
            body -= m3d.Manifold.cylinder(12, 1.05, 1.05, 48, True).translate((3.9 * np.cos(a), 3.9 * np.sin(a), 0))
        d = 3.6
        body += m3d.Manifold.cylinder(1.0, 0.55 * d, 0.55 * d, 48).translate((0, 0, 2.0))
        body -= m3d.Manifold.cylinder(2.0, 0.46 * d, 0.46 * d, 48).translate((0, 0, 2.55))
        top, turn, lean, gems = 7.2, -19, -16, [stone(d, (0, 0, 3.0))]
    loop = m3d.Manifold.revolve(m3d.CrossSection.circle(0.55, 32).translate((1.7, 0)), 96).rotate((0, 90, 0))
    body += loop.translate((0, top + 1.45, 0 if name == 'pend1' else 0.55))
    rot = Rotation.from_euler('xy', (lean, turn), degrees=True).as_matrix()
    width = round(float(np.ptp(mesh_of(body).vertices[:, 0])), 2)
    key = {'width_mm': width, 'stone_mm': d, 'extents_mm': mesh_of(body).extents.round(2).tolist()}
    return body, gems, rot, f'overall width {width} mm', key


def main(name: str, out: str, *flags: str) -> None:
    body, gems, rot, given, key = (ring if name in RINGS else pendant)(name)
    body = max(body.decompose(), key=lambda m: m.volume())
    metal = mesh_of(body)
    seen = metal.vertices @ rot.T
    mid, k = (seen.min(0) + seen.max(0)) / 2, 1200 / np.ptp(seen[:, :2], axis=0).max()
    cam = camera.Camera(rot, 250.0, 250.0 * k, float(750 - mid[0] * k), float(750 + mid[1] * k), 1500, 1500)
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    made = look.render(metal, gems, cam, folder / 'views', 'yellow', views=('photo',), size=1500, room='tent')
    shutil.move(made['photo'], folder / 'photo.png')
    shutil.rmtree(folder / 'views')
    (folder / 'given.txt').write_text(given + '\n')
    if '--key' in flags:
        print(json.dumps(key))


if __name__ == '__main__':
    main(*sys.argv[1:])
