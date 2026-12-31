"""The hollow ram at its two drains and cut open, and both weights on their sprues. inside.py FOLDER OUT (metal.py's folder; writes OUT/hollow_inside.jpg, OUT/feeding.jpg)."""
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import trimesh

import json
from pathlib import Path

import metal


def load(name):
    z = np.load(Path(sys.argv[1]) / f'{name}.npz')
    return z['v'], z['f'], z['n']


def seen(ax, body, out, up, name, step=.09):
    """Matt metal seen against `out` (the way from the piece to the eye): dots all over its skin, the nearest one wins."""
    v, f, n = body
    out = np.array(out, float) / np.linalg.norm(out)
    side = np.cross(up, out)
    side /= np.linalg.norm(side)
    up = np.cross(out, side)
    p, k = trimesh.sample.sample_surface(trimesh.Trimesh(v, f, process=False), 6_000_000, seed=0)       # even dots: a sprue's long triangles leave no holes
    m = n[f[k]].mean(1)
    m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
    a, b, d = ((p @ k) for k in (side, up, out))
    i, j = ((a - a.min()) / step).astype(int), ((b - b.min()) / step).astype(int)
    order = np.argsort(d)
    im = np.full((j.max() + 1, i.max() + 1), np.nan)
    im[j[order], i[order]] = (.25 + .75 * np.clip(m @ ((out + .5 * up + .4 * side) / 1.19), 0, 1))[order]
    ax.imshow(im, origin='lower', cmap='gray', vmin=0, vmax=1.05, extent=[a.min(), a.max(), b.min(), b.max()])
    ax.set_title(name), ax.axis('off')


def cut(ax, body, at, normal, i, j, name):
    v, f, _ = body
    s = trimesh.intersections.mesh_plane(trimesh.Trimesh(v, f, process=False), normal, at)
    ax.plot(s[:, :, i].T, s[:, :, j].T, color='#8a6a10', lw=1.4)
    ax.set_aspect('equal'), ax.grid(alpha=.3), ax.set_title(name)


hollow = load('hollow')
fig, ax = plt.subplots(2, 2, figsize=(17, 17.6))
seen(ax[0, 0], hollow, metal.AWAY, (0, .656, -.755), 'HOLLOW, the side that lies on the chest: both drains')
seen(ax[0, 1], hollow, (0, -.656, .755), (0, .755, .656), 'HOLLOW, from below as it hangs: no drain shows')
cut(ax[1, 0], hollow, (0, 0, 0), (1, 0, 0), 2, 1, 'HOLLOW cut down the middle, mm')
cut(ax[1, 1], hollow, (0, -2, 0), (0, 1, 0), 0, 2, 'HOLLOW cut across at eye height, mm')
fig.suptitle(f'Both drains taper ({metal.DRAIN} mm inside, {metal.DRAIN + 4 * metal.WIDER:.1f} mm at the skin): a turned plug wedges and cannot fall in. Wash the investment out,\nsolder the nape plug first, close the jaw plug last by laser only (no torch once the air is shut in), file flush, polish.\nNo photo shows the back: the backs of ears and horns and the throat are our reading; photos of them would settle it.', fontsize=14)
plt.tight_layout(rect=(0, 0, 1, .985))
plt.savefig(Path(sys.argv[2]) / 'hollow_inside.jpg', dpi=90, pil_kwargs={'quality': 88})
fig, ax = plt.subplots(2, 2, figsize=(17, 19))
for row, name in zip(ax, ('solid', 'hollow')):
    v, f, _ = load(name)
    whole, _ = metal.fed(trimesh.Trimesh(v, f, process=False), name)
    body = whole.vertices, whole.faces, whole.vertex_normals
    r = json.loads((Path(sys.argv[1]) / f'{name}_feeding.json').read_text())
    seen(row[0], body, (1, .1, -.35), (0, 1, 0), f'{name.upper()} on its sprues, from the side and behind. Casting check with sprues: {r["verdict"]}')
    row[1].axis('off')
    row[1].text(0, .95, f'{name.upper()}: sprues, all on the back, cut off and filed flush\n\n' + '\n'.join(f'{q["where"]}:  {q["mm_across"]} mm across, at {q["at_mm"]} mm' for q in r['sprues']), va='top', fontsize=13)
plt.tight_layout()
plt.savefig(Path(sys.argv[2]) / 'feeding.jpg', dpi=90, pil_kwargs={'quality': 88})
