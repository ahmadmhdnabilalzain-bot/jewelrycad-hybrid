"""Multi-part, articulated and paired bench pieces (#68): rebuild them from the CACHED bench GLBs, no new credits.

usage: uv run python tools/multipart_bench.py <stage> --work DIR [--only CB16,CB17]
stages
  probe  photo, its object mask and copies, and views + slice profiles of the repaired bench mesh → <out>/probe/
         (what the segmentation is designed on)
  run    engine/parts.py on every multi-part bench piece: segment the AI mesh, build the part graph from the
         reading, connect the parts with real findings, lay the cast parts out flat, mirror the pair; then
         castability on the flat cast layout AND on the assembled (cast-in-place) piece, and per-part judge
         sheets (#96 layout) → <out>/<id>/...
  judge  the recorded per-part vision judgments (analysis/multipart/judgments.json) + the geometry agreement
         → <out>/results.json and the table in analysis/MULTIPART.md

<work> holds what the workflow downloads from release bench-complex-v1: photos/<id>.*, tripo/<id>.glb and
eval/<id>_repaired.stl (the bench's own repaired mesh at the category's nominal size). The multi-part pieces of
the bench are the readings whose copies ≥ 2 or whose engineered list names articulated parts or findings
between parts (CB10, CB16, CB17, CB18, CB23); CB10 and CB23 were never generated (nothing to sculpt) and are
built fully engineered from their reading.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))

OUT = ROOT / 'analysis' / 'multipart'
READINGS = ROOT / 'analysis' / 'bench_complex' / 'readings.json'
GENERATED = ('CB16', 'CB17', 'CB18')


def readings() -> dict:
    return json.loads(READINGS.read_text(encoding='utf-8'))['readings']


def photo_of(work: Path, cid: str) -> Path:
    hits = sorted((work / 'photos').glob(f'{cid}.*'))
    if not hits:
        raise FileNotFoundError(f'{cid}: no photo in {work}/photos')
    return hits[0]


def _thumb(path, out, side=768):
    from PIL import Image
    im = Image.open(path).convert('RGB')
    im.thumbnail((side, side))
    im.save(out, quality=85)
    return im.size


def _views_png(mesh, out, label, size=384):
    """Front (+Z camera), back, side, top and 3/4 point-splat views of a mesh, with its extents in the title."""
    from PIL import Image, ImageDraw
    import judge as J
    views = [(0, 0, 0), (180, 0, 0), (90, 0, 0), (0, 85, 0), (35, 25, 0)]
    ims = J.render_mesh(mesh, views, size)
    canvas = Image.new('RGB', (size * len(ims), size + 24), 'white')
    for i, im in enumerate(ims):
        canvas.paste(Image.fromarray(im), (i * size, 24))
    e = np.round(mesh.extents, 2).tolist()
    ImageDraw.Draw(canvas).text((4, 6), f'{label}  extents {e} mm   views: front(az0) back side(az90) top 3/4',
                                fill='black')
    canvas.save(out, quality=85)


def _profiles(mesh, n=60):
    """Occupancy profiles along X and Y (fraction of the surface samples per slab, and the slab's extent in the
    other in-plane axis): where the parts and the pair split."""
    import trimesh
    p, _ = trimesh.sample.sample_surface(mesh, 120000, seed=0)
    out = {}
    for ax, other in ((0, 1), (1, 0)):
        lo, hi = p[:, ax].min(), p[:, ax].max()
        edges = np.linspace(lo, hi, n + 1)
        idx = np.clip(np.digitize(p[:, ax], edges) - 1, 0, n - 1)
        rows = []
        for i in range(n):
            q = p[idx == i]
            rows.append([round(float((edges[i] + edges[i + 1]) / 2), 2), round(len(q) / len(p), 4),
                         round(float(np.ptp(q[:, other])) if len(q) else 0.0, 2),
                         round(float(np.ptp(q[:, 2])) if len(q) else 0.0, 2)])
        out['xyz'[ax]] = rows  # [centre, share of samples, extent in the other axis, depth]
    return out


def stage_probe(a):
    import trimesh
    from PIL import Image
    import judge as J
    import parts as PT
    work = Path(a.work)
    out = OUT / 'probe'
    out.mkdir(parents=True, exist_ok=True)
    rd = readings()
    summary = {}
    for cid in a.only or GENERATED:
        s = {'id': cid, 'copies_read': rd[cid]['design_spec']['view']['copies']}
        ph = photo_of(work, cid)
        s['photo_px'] = _thumb(ph, out / f'{cid}_photo.jpg')
        rgb, alpha = J.load_rgb(str(ph))
        mask = J.object_mask(rgb, alpha)
        Image.fromarray((mask * 255).astype(np.uint8)).resize(Image.open(out / f'{cid}_photo.jpg').size).save(
            out / f'{cid}_mask.png')
        s['copies'] = PT.find_copies(mask)
        inp = work / 'tripo' / f'{cid}.input.png'
        if inp.exists():
            _thumb(inp, out / f'{cid}_input.jpg')
        stl = work / 'eval' / f'{cid}_repaired.stl'
        mesh = trimesh.load(stl, force='mesh')
        s['mesh'] = {'extents_mm': np.round(mesh.extents, 2).tolist(), 'faces': len(mesh.faces),
                     'bodies': len(mesh.split(only_watertight=False)), 'watertight': bool(mesh.is_watertight),
                     'volume_mm3': round(float(mesh.volume), 1)}
        _views_png(mesh, out / f'{cid}_views.jpg', cid)
        s['profiles'] = _profiles(mesh)
        summary[cid] = s
        print(json.dumps({k: v for k, v in s.items() if k != 'profiles'}), flush=True)
    (out / 'probe.json').write_text(json.dumps(summary, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('stage', choices=['probe', 'run', 'judge'])
    ap.add_argument('--work', default='bench')
    ap.add_argument('--only', type=lambda s: [x for x in s.split(',') if x], default=None)
    a = ap.parse_args(argv)
    {'probe': stage_probe}[a.stage](a)


if __name__ == '__main__':
    main()
