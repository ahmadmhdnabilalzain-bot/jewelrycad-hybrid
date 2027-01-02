"""Two sculpted pieces made with bench.blender, through the casting checks, drawn.   (from engine/)
    python ../analysis/blender_skills/proof.py <out folder>
A leaf pendant (veins, curl, twist) and a fox head, the head also built with bench.forms for comparison."""
import sys
import time
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFilter
from scipy.spatial.transform import Rotation

import castability
from bench import blender, camera, checklist, forms, look
from bench.bail import Bail

LENGTH, HALF, WALL = 24.0, 6.5, 0.9


def took(label, start):
    print(f'{label}: {time.time() - start:.1f} s', flush=True)


def mesh(solid):
    m = solid.to_mesh64()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=False)


def manifold(m):
    return m3d.Manifold(m3d.Mesh64(np.asarray(m.vertices, float), np.asarray(m.faces, np.uint64)))


def circle(r, n=64, squash=1.0):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.column_stack([r * np.cos(a), r * squash * np.sin(a)])


def half_width(t):
    return np.maximum(HALF * np.sin(np.pi * np.clip(t, 0, 1) ** 0.8) ** 0.85, 0.35)


def leaf():
    t0 = time.time()
    nt, nw = 70, 41
    t, w = np.linspace(0, 1, nt), np.linspace(-1, 1, nw)
    x = np.repeat(t * LENGTH, nw)
    y = (half_width(t)[:, None] * w[None]).ravel()
    v = np.column_stack([x, y, 0.035 * y**2])                                  # cupped across
    f = [q for i in range(nt - 1) for j in range(nw - 1) for p in [i * nw + j]
         for q in ((p, p + nw, p + nw + 1), (p, p + nw + 1, p + 1))]
    body = blender.thicken(trimesh.Trimesh(v, f, process=False), WALL)

    px = 24                                                                    # picture pixels per mm
    pic = Image.new('L', (int(LENGTH * px), int(2 * HALF * px)), 0)
    d = ImageDraw.Draw(pic)
    at = lambda u, s: (u * px, (HALF - s) * px)
    d.line([at(0, 0), at(LENGTH * 0.93, 0)], fill=255, width=int(0.8 * px))
    for u0 in np.arange(0.14, 0.75, 0.13):
        for side in (-1, 1):
            u = np.linspace(0, 0.17, 12)
            s = side * half_width(u0 + u) * np.sin(u / 0.17 * np.pi / 2) * 0.8
            d.line([at((u0 + a) * LENGTH, b) for a, b in zip(u, s)], fill=200, width=int(0.5 * px), joint='curve')
    pic = np.asarray(pic.filter(ImageFilter.GaussianBlur(0.22 * px)), float) / 255
    body = blender.displace(body, pic, (0, -HALF, LENGTH, HALF), 0.35, edge_mm=0.12)
    body = blender.smooth(body, strength=1.2, iterations=12)                   # rounds the rim and the veins

    stalk = blender.sweep([(-3.2, 0, 0.9), (-1.2, 0, 0.2), (1.0, 0, 0.15), (3.0, 0, 0.15)], circle(0.75),
                          scale=[0.9, 1.0, 0.9, 0.5])
    body = mesh(manifold(body) + manifold(stalk))
    body = blender.bend(body, 55, along='x', toward='z', edge_mm=0.13)
    body = blender.twist(body, 22, along='x', edge_mm=0.13)

    # hang it tip down; the bail is an exact ring at the stalk's end, its opening side to side
    body.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, (0, 0, 1)))
    top = body.vertices[body.vertices[:, 1] > body.bounds[1][1] - 0.4].mean(0)
    ring = m3d.Manifold.revolve(m3d.CrossSection.circle(0.6, 96).translate((1.7, 0)), 128)      # 5 degrees a facet
    ring = ring.rotate((0, 90, 0)).translate((float(top[0]), float(top[1]) + 1.5, float(top[2])))
    metal = mesh(manifold(body) + ring)
    took('leaf built', t0)
    return metal, Bail((float(top[0]), float(top[1]) + 1.5, float(top[2])), 'X', 1.0)


# ---- the fox head: the same masses twice ----

EARS = [np.array([(-0.9, s * 2.1, 1.8), (-1.7, s * 3.5, 5.6), (-2.3, s * 4.1, 8.0)]) for s in (-1, 1)]
MUZZLE = np.array([(1.5, 0, -0.6), (4.6, 0, -1.4), (7.6, 0, -1.7)])
CHEEKS = [(0.2, s * 2.6, -1.0) for s in (-1, 1)]
EYES = [(3.25, s * 2.15, 1.15) for s in (-1, 1)]
NOSE = (7.9, 0, -1.25)
NECK = np.array([(-0.5, 0, -0.5), (-3.2, 0, -3.0), (-4.6, 0, -6.2)])


def cuts(solid):
    """Eyes: almond hollows with a bead left in each; mouth line. Exact booleans, the same for both heads."""
    for p in EYES:
        s = np.sign(p[1])
        hollow = m3d.Manifold.sphere(1.0, 48).scale((1.15, 0.8, 0.65)).rotate((0, 0, float(s) * 30)).translate(p)
        solid = solid - hollow + m3d.Manifold.sphere(0.68, 48).translate((p[0] - 0.45, p[1] - s * 0.3, p[2] - 0.05))
    for s in (-1, 1):
        line = blender.sweep([(7.9, 0, -2.25), (5.6, s * 1.25, -2.3), (3.2, s * 2.3, -1.9)], circle(0.28))
        solid = solid - manifold(line)
    return solid


def head_blender():
    t0 = time.time()
    ball = lambda r, c: trimesh.creation.icosphere(4, 1).apply_scale(r).apply_translation(c)
    parts = [ball((3.6, 3.3, 3.1), (0, 0, 0.3))]
    parts += [ball((2.0, 1.6, 1.8), c) for c in CHEEKS]
    parts.append(blender.sweep(MUZZLE, circle(1.0, squash=0.85), scale=[2.3, 1.35, 0.8]))
    parts.append(blender.sweep(NECK, circle(1.0), scale=[2.8, 2.6, 2.9]))
    for e in EARS:
        parts.append(blender.sweep(e, circle(1.0, squash=0.55), scale=[1.6, 1.15, 0.45]))
    skin = blender.remesh(parts, voxel_mm=0.12, smooth_iterations=8)
    inner = [blender.sweep(e[1:] + (0.55, 0, 0) - (0, 0, 0.3), circle(1.0, squash=0.6), scale=[0.7, 0.12]) for e in EARS]
    solid = manifold(skin)
    for i in inner:
        solid = solid - manifold(i)
    solid = cuts(solid + m3d.Manifold.sphere(0.75, 48).translate(NOSE))
    took('fox head, bench.blender', t0)
    return mesh(solid)


def head_forms():
    t0 = time.time()
    s = lambda shape, how='add', k=0.6: forms.Stroke(shape, how, k)
    work = [s(forms.Ball((0, 0, 0.3), (3.6, 3.3, 3.1)))]
    work += [s(forms.Ball(c, (2.0, 1.6, 1.8))) for c in CHEEKS]
    work += [s(forms.Limb(MUZZLE, [2.15, 1.25, 0.75])), s(forms.Limb(NECK, [2.8, 2.6, 2.9]))]
    work += [s(forms.Limb(e, [1.15, 0.8, 0.4]), k=0.4) for e in EARS]
    work += [s(forms.Limb(e[1:] + (0.55, 0, 0) - (0, 0, 0.3), [0.55, 0.15]), 'cut', 0.2) for e in EARS]
    work.append(s(forms.Ball(NOSE, (0.75, 0.75, 0.75)), k=0.15))
    solid = manifold(forms.solid(work, 0.09))
    solid = cuts(solid)
    took('fox head, bench.forms', t0)
    return mesh(solid)


def check(name, metal):
    t0 = time.time()
    rep, _ = castability.analyse(metal.triangles, scale=1.0)
    took(f'{name} castability.analyse', t0)
    print(name, 'verdict', rep['verdict'], {k: v.get('verdict') for k, v in rep['checks'].items()},
          'volume mm3', round(metal.volume, 1), 'bodies', metal.body_count, 'closed', metal.is_watertight)
    for k, v in rep['checks'].items():
        if v.get('verdict') != 'pass':
            print('   ', k, v.get('reasons'))


def pictures(metal, out, name, turn):
    """Matt metal from three sides: the form, not what a mirror makes of it."""
    shots = []
    for label, angles in turn:
        m = metal.copy()
        r = np.eye(4)
        r[:3, :3] = Rotation.from_euler('xyz', angles, degrees=True).as_matrix()
        m.apply_transform(r)
        m.apply_translation(-(m.bounds[0] + m.bounds[1]) / 2)
        cam = camera.facing((900, 900), float(max(m.extents[:2])) / 800, (450, 450))
        png = look.raking(m, cam, out / f'{name}_{label}', views=('photo',), above_deg=35)['photo']
        shots.append((label, look.on_white(png)))
    return shots


def sheet(rows, path):
    im = Image.new('RGB', (600 * 3, 640 * len(rows)), 'white')
    d = ImageDraw.Draw(im)
    for i, (title, shots) in enumerate(rows):
        for j, (label, shot) in enumerate(shots):
            im.paste(shot.resize((600, 600), Image.LANCZOS), (600 * j, 640 * i + 40))
            d.text((600 * j + 14, 640 * i + 8), f'{title}: {label}', fill=(20, 20, 20), font_size=26)
    im.save(path)


if __name__ == '__main__':
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    metal, bail = leaf()
    metal.export(out / 'leaf.stl')
    check('leaf', metal)
    t0 = time.time()
    rep = checklist.sign_off(metal, [], checklist.Order('pendant', karat='18k', bail=bail, design='blender_leaf'), out / 'leaf_signoff', photo_stones=[])
    took('leaf sign_off', t0)
    print('leaf sign_off castable', rep['castable'], 'failing', rep['failing'], 'notes', rep['notes'])
    heads = {'bench.blender': head_blender(), 'bench.forms': head_forms()}
    for name, m in heads.items():
        m.export(out / f'fox_{name.split(".")[1]}.stl')
        check(f'fox {name}', m)
    leaf_views = [('face', (0, 0, 0)), ('three-quarter', (0, 40, 0)), ('side', (0, 90, 0))]
    head_views = [('front', (-90, 0, -90)), ('three-quarter', (-75, 0, -50)), ('side', (-90, 0, 0))]
    sheet([('leaf, bench.blender', pictures(metal, out, 'leaf', leaf_views)),
           *[(f'fox, {n}', pictures(m, out, n, head_views)) for n, m in heads.items()]], out / 'proof.png')
