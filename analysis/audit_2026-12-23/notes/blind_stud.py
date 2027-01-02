"""A blind proof of bench.start on studs no library head built. Run from the repo root:

    PYTHONPATH=engine uv run --no-sync python analysis/audit_2026-12-23/notes/blind_stud.py render SEED OUT
    ... the marker writes OUT/elements.yaml from OUT/photo.png (agent/skills/start.md), then:
    (cd engine && PYTHONPATH=. uv run --no-sync python -m bench.start OUT)
    PYTHONPATH=engine uv run --no-sync python analysis/audit_2026-12-23/notes/blind_stud.py compare SEED OUT

SEED sets claws, claw diameter, basket depth, stone, clocking and lean. Do not look at them before the marks are written.
OUT/given.txt holds the one dimension a customer would give."""
import json
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image, ImageDraw

from bench import camera
from cad import heads as H                                  # the gem's own shape only: no metal comes from the library

SIZE, MM_PX = 600, .014


def values(seed: int) -> dict:
    r = np.random.default_rng(seed)
    claws = int(r.choice([3, 4, 5, 6]))
    return dict(claws=claws, claw_d=round(float(r.uniform(.5, 1.0)), 2), depth=round(float(r.uniform(1.4, 3.0)), 2),
                stone=round(float(r.uniform(3.8, 5.8)), 1), first=round(float(r.uniform(0, 360 / claws)), 1),
                lean=round(float(r.uniform(18, 35)), 1))


def _wire(points, r):
    ball = lambda p: m3d.Manifold.sphere(r, 24).translate([float(v) for v in p])    # noqa: E731
    return sum((m3d.Manifold.batch_hull([ball(a), ball(b)]) for a, b in zip(points, points[1:])), m3d.Manifold())


def _ring(radius, z, r):
    t = np.linspace(0, 2 * np.pi, 49)
    return _wire(np.stack([radius * np.cos(t), radius * np.sin(t), np.full_like(t, z)], 1), r)


def _mesh(m):
    made = m.to_mesh()
    return trimesh.Trimesh(made.vert_properties[:, :3], made.tri_verts)


def built(c: dict):
    """(head, post, gem) with the stone's girdle at z = 0, facing +Z."""
    R, d, depth = c['stone'] / 2, c['claw_d'], c['depth']
    head = _ring(R * .62, -depth, d * .45) + _ring(R * .86, -depth * .5, d * .4)
    for k in range(c['claws']):
        a = np.radians(c['first'] + 360 * k / c['claws'])
        u = np.array([np.cos(a), np.sin(a), 0])
        at = lambda rad, z, u=u: u * rad + [0, 0, z]        # noqa: E731
        head += _wire([at(R * .62, -depth), at(R * 1.04, -.1), at(R * 1.02, .14 * c['stone']), at(R * .84, .2 * c['stone'])], d / 2)
    head += m3d.Manifold.cube((R * 1.3, d, .7), True).translate((0, 0, -depth))
    post = m3d.Manifold.cylinder(10, .45, .45, 24).translate((0, 0, -depth - 10))
    gem = _mesh(H.gem_solid('round', c['stone'], c['stone']))
    gem.apply_translation((0, 0, -gem.bounds[1, 2] + .17 * c['stone']))
    return _mesh(head), _mesh(post), gem


def _draw(cam, meshes):
    im = Image.new('RGBA', (2 * SIZE, 2 * SIZE))
    d, faces = ImageDraw.Draw(im), []
    for m, colour in meshes:
        px, depth = cam.project(m.vertices)
        for f, n in zip(m.faces, m.face_normals @ cam.rot.T):
            if n[2] > -.05:
                light = .35 + .65 * max(0.0, float(n @ (-.4, .5, .77)))
                faces.append((depth[f].mean(), [tuple(p) for p in px[f] * 2], tuple(int(v * light) for v in colour) + (255,)))
    for _, poly, colour in sorted(faces, key=lambda t: t[0]):
        d.polygon(poly, fill=colour)
    return im.resize((SIZE, SIZE), Image.LANCZOS)


def render(seed: int, out: Path) -> None:
    c = values(seed)
    head, post, gem = built(c)
    cam = camera.facing((SIZE, SIZE), MM_PX, (SIZE / 2, SIZE / 2), (c['lean'], 0.0))
    out.mkdir(parents=True, exist_ok=True)
    _draw(cam, [(head, (215, 170, 80)), (post, (200, 160, 80)), (gem, (225, 235, 255))]).save(out / 'photo.png')
    (out / 'order.json').write_text(json.dumps({'kind': 'earrings'}))
    (out / 'given.txt').write_text(f'overall head width {np.ptp(head.vertices[:, 0]):.2f} mm\n')


def compare(seed: int, out: Path) -> None:
    c = values(seed)
    truth = built(c)[0]
    space = {'__file__': str(out / 'build.py'), '__name__': 'piece_build'}
    exec(compile((out / 'build.py').read_text(), 'build.py', 'exec'), space)
    piece = space['build'](out / 'photo.png')
    body = min(piece.metal.split(only_watertight=False), key=lambda b: b.bounds[0][0]).copy()
    stone = min(piece.stones, key=lambda s: s.position[0])
    girdle = np.array(stone.position)                        # both about the stone's girdle middle
    body.apply_translation(-girdle)
    a, b = body.sample(5000), truth.sample(5000)
    top = body.vertices[body.vertices[:, 2] > body.vertices[:, 2].max() - .05]
    pitch = 360 / c['claws']
    off = (np.degrees(np.arctan2(top[:, 1], top[:, 0])) - c['first'] + pitch / 2) % pitch - pitch / 2
    print('true', c)
    print(f'draft stone {stone.size_mm[0]:.2f} mm; claw angle off {np.median(np.abs(off)):.1f} deg;',
          f'median surface mm {np.median(trimesh.proximity.closest_point(truth, a)[1]):.2f} draft>true,',
          f'{np.median(trimesh.proximity.closest_point(body, b)[1]):.2f} true>draft')
    print('claws and basket depth as drafted: see build.py and start.md (basket floor true: depth under the girdle above)')


if __name__ == '__main__':
    what, seed, out = sys.argv[1], int(sys.argv[2]), Path(sys.argv[3]).resolve()
    {'render': render, 'compare': compare}[what](seed, out)
