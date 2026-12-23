"""Evaluate issues #69 and #75 on the complex benchmark (run by tools/inlays_hidden.py evaluate, on GitHub Actions).

Per design and route:
  repaired AI mesh (release bench-complex-v1, or this work's GLBs repaired the same way)
  → photo-matched pose (engine/photo_map.py)
  → hidden sides completed by convention (engine/hidden_sides.py)
  → stones and inlays cut (engine/inlays.py)
  → castability (engine/castability.py) and judge sheets, before and after; a detection overlay and close-ups
    of every holder and cell, for the vision judge (this Claude session, ledger #35)
No credits. Outputs in <work>/eval/: <key>_{before,after}_sheet.jpg, <key>_detect.jpg, <key>_detail.jpg,
<key>_after.stl, <key>_castability.json, <key>.json; results.json collects the <key>.json.
"""
from __future__ import annotations

import csv
import json
import math
import time
from pathlib import Path

import numpy as np
import preprocess  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / 'analysis' / 'bench_complex'

# Bench pieces whose reading has set coloured stones (eyes, cabochons) or inlays, generated in bench-complex-v1
INLAY_IDS = ['CB01', 'CB03', 'CB05', 'CB13', 'CB16', 'CB17', 'CB21']
# Off-angle photos (side, top, near vertical, occluded part) and their routes
HIDDEN = [('CB05', 'multiview'), ('CB05', 'fused'), ('CB08', 'single'), ('CB09', 'single'), ('CB09', 'multiview'),
          ('CB09', 'fused'), ('CB04', 'single'), ('CB06', 'single')]
NOMINAL_MM = {'ring_figurative': 24, 'ring_floral_pave': 26, 'ring_openwork': 23, 'ring_signet': 22,
              'pendant': 40, 'earrings': 35, 'bracelet': 68}  # as tools/bench_complex.py
KIND = {'pendant': 'pendant', 'earrings': 'earring', 'bracelet': 'bracelet'}


def readings() -> dict:
    return json.loads((BENCH / 'readings.json').read_text())['readings']


def categories(work: Path) -> dict:
    with open(work / 'bench' / 'manifest.csv', newline='', encoding='utf-8') as f:
        return {r['id']: r['category'] for r in csv.DictReader(f)}


def jobs(work: Path, only=()) -> list[dict]:
    out = []
    seen = set()
    for cid in INLAY_IDS:
        out.append({'id': f'{cid}-single', 'cid': cid, 'route': 'single'})
        seen.add(f'{cid}-single')
    for cid, route in HIDDEN:
        key = f'{cid}-{route}'
        if key not in seen:
            out.append({'id': key, 'cid': cid, 'route': route})
            seen.add(key)
    return [j for j in out if not only or j['cid'] in only or j['id'] in only]


def _mesh(job, work: Path, cat: str):
    import trimesh
    import repair as R
    stl = work / 'bench' / f"{job['cid']}_repaired.stl"
    if job['route'] == 'single' and stl.exists():
        return trimesh.load(stl, force='mesh'), 'bench-complex-v1 repaired'
    if job['route'] == 'fused':  # the single-image mesh; the multiview mesh is fused in evaluate()
        return _mesh({**job, 'route': 'single', 'id': f"{job['cid']}-single"}, work, cat)
    glb = work / 'tripo' / f"{job['id']}.glb"
    if not glb.exists():  # the bench's own single-image GLB
        glb = work / 'bench' / f"{job['cid']}.glb"
    raw = R.scale_to(R.load_mesh(glb, units='none'), NOMINAL_MM[cat])
    fixed, rep = R.repair(raw)
    return fixed, f"{glb.name} repaired ({rep['shells_in']} → {rep['shells_out']} shells)"


def _photo(job, work: Path) -> Path:
    for p in (work / 'bench' / f"{job['cid']}.input.png", work / 'tripo' / f"{job['cid']}.input.png"):
        if p.exists():
            return p
    raise FileNotFoundError(job['cid'])


def sheet(mesh, photo: Path, pose, path: Path, label: str, metal='yellow') -> float:
    """The calibrated judge layout (tools/bench_complex.judge_sheet), with the photo-matched tile rendered from
    photo_map's pose (rolls to ±90°, refined at the photo's resolution). Returns the photo IoU at that pose."""
    from PIL import Image, ImageDraw
    import judge as J
    import photo_map
    import bench_complex as B
    pts, nrm = J.sample_surface(mesh, int(9 * 384 * 384), 0)
    pc, nc = (pts - pose.centre) @ pose.frame.T, nrm @ pose.frame.T
    views = [pose.view] + B.STD_VIEWS
    cands = [Image.fromarray(J.render_points(pc, nc, J.view_rotation(*v), 384, metal=metal)[0]) for v in views]
    ref = preprocess.open_photo(photo).convert('RGBA')
    bg = Image.new('RGBA', ref.size, (255, 255, 255, 255))
    bg.alpha_composite(ref)
    ref = bg.convert('RGB')
    ref.thumbnail((576, 576))
    canvas = Image.new('RGB', (576 + 3 * 288, 576 + 30), 'white')
    canvas.paste(ref, ((576 - ref.width) // 2, 30 + (576 - ref.height) // 2))
    for i, im in enumerate(cands):
        canvas.paste(im.resize((288, 288)), (576 + (i % 3) * 288, 30 + (i // 3) * 288))
    d = ImageDraw.Draw(canvas)
    d.text((6, 8), f'{label}   REFERENCE PHOTO', fill='black')
    d.text((582, 8), 'CANDIDATE: photo-matched view (photo_map pose), then 3/4, front, top, side', fill='black')
    d.line([(576, 0), (576, 606)], fill='black', width=2)
    canvas.save(path, quality=88)
    return round(photo_map.mesh_iou(pose, mesh), 4)


def _align(other, base):
    """Rigidly align another route's mesh to the single-image mesh (tools/score_phase0.align: PCA × 24 flips + ICP)."""
    import judge as J
    import score_phase0 as P
    a, _ = J.sample_surface(other, 60_000, 1)
    b, _ = J.sample_surface(base, 60_000, 2)
    _, T = P.align(a, b)
    out = other.copy()
    out.apply_transform(T)
    return out


def _cast(mesh, path: Path, kind: str) -> dict:
    import castability as CA
    import bench_complex as B
    mesh.export(path)
    rep, F = CA.analyse(str(path), kind=kind, scale=1.0, max_points=2_000_000)
    path.with_name(path.stem + '_castability.json').write_text(json.dumps(rep, indent=1, default=CA._json_default))
    if F is not None:
        CA.heatmap(F, str(path.with_name(path.stem + '_heat.png')), path.stem)
    return {'verdict': rep['verdict'], 'checks': {k: v.get('verdict') for k, v in rep.get('checks', {}).items()},
            'summary': B.cast_summary(rep)}


def detect_overlay(rgb, pose, regions, plan, path: Path, label: str):
    from PIL import Image, ImageDraw
    from scipy import ndimage
    im = (rgb * 255).astype(np.uint8).copy()
    for r in regions:
        edge = r.mask & ~ndimage.binary_erosion(r.mask, iterations=2)
        im[edge] = (0, 200, 255) if r.kind == 'stone' else (255, 40, 40)
    out = Image.fromarray(im)
    d = ImageDraw.Draw(out)
    for st in plan.stones:
        uv, _ = pose.project(st.centre[None])
        x, y = uv[0]
        rr = max(4, 0.5 * max(st.size) * pose.px_per_mm)
        d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=(0, 255, 0), width=3)
        d.text((x + rr + 2, y), f"{st.region.role} {st.size[0]}x{st.size[1]} ({st.region.source})", fill=(0, 120, 0))
    d.text((6, 6), f'{label}: cyan = stone regions, red = inlay regions, green = placed stones', fill=(0, 0, 0))
    out.thumbnail((1200, 1200))
    out.save(path, quality=88)


def _view_along(n: np.ndarray, up_hint: np.ndarray) -> np.ndarray:
    n = n / np.linalg.norm(n)
    y = up_hint - n * (up_hint @ n)
    if np.linalg.norm(y) < 1e-6:
        y = np.cross(n, [1.0, 0, 0])
    y /= np.linalg.norm(y)
    return np.stack([np.cross(y, n), y, n])


def detail_sheet(mesh, rgb, pose, res, path: Path, label: str, tile=360):
    """Close-ups for the judge: each holder (looking down its axis) and each inlay cell group, next to the same
    spot in the photo."""
    from PIL import Image, ImageDraw
    import judge as J
    pts, nrm = J.sample_surface(mesh, 2_500_000, 0)
    spots = []
    for gem in res.stones:
        spots.append(('stone', np.asarray(gem.position), np.asarray(gem.direction), 1.6 * max(gem.dims) + 1.0))
    cells = [s for s in res.settings if s.kind.startswith('inlay_cell')]
    if cells:
        by_cell = {}
        for s in cells:
            by_cell.setdefault(s.meta['cell'], []).append(s.meta['origin'])
        big = sorted(by_cell.values(), key=len, reverse=True)[:3]
        for orig in big:
            o = np.mean(orig, 0)
            spots.append(('cell', o, pose.view_dir, 4.0))
    spots = spots[:8]
    if not spots:
        return
    rows = []
    up = pose.R[1]
    for kind, c, n, half in spots:
        Rv = _view_along(n, up)
        pc = (c - 0) @ Rv.T
        img, _ = J.render_points(pts, nrm, Rv, tile, frame=(pc[0], pc[1], half))
        # the photo around the same point
        uv, _ = pose.project(c[None])
        r = half * pose.px_per_mm
        x, y = uv[0]
        crop = Image.fromarray((rgb * 255).astype(np.uint8)).crop((int(x - r), int(y - r), int(x + r), int(y + r)))
        crop = crop.resize((tile, tile))
        # the photo-matched view, zoomed
        Rp = pose.R
        pp = (c - pose.centre) @ Rp.T
        imgp, _ = J.render_points(pts - pose.centre, nrm, Rp, tile, frame=(pp[0], pp[1], half))
        rows.append((kind, crop, Image.fromarray(imgp), Image.fromarray(img)))
    W = 3 * tile
    canvas = Image.new('RGB', (W, 24 + len(rows) * tile), 'white')
    d = ImageDraw.Draw(canvas)
    d.text((6, 6), f'{label}: photo crop | after, photo-matched view | after, looking down the holder/cell axis',
           fill='black')
    for i, (kind, a, b, cimg) in enumerate(rows):
        y0 = 24 + i * tile
        canvas.paste(a, (0, y0))
        canvas.paste(b, (tile, y0))
        canvas.paste(cimg, (2 * tile, y0))
        d.text((4, y0 + 4), kind, fill='red')
    canvas.save(path, quality=86)


def evaluate(job: dict, work: Path) -> dict:
    import judge as J
    import photo_map
    import hidden_sides
    import inlays
    import bench_complex as B
    t0 = time.time()
    ev = work / 'eval'
    ev.mkdir(parents=True, exist_ok=True)
    key, cid = job['id'], job['cid']
    cat = categories(work)[cid]
    spec = readings()[cid]['design_spec']
    kind = KIND.get(cat, 'ring')
    mesh, src = _mesh(job, work, cat)
    photo = _photo(job, work)
    rgb, alpha = J.load_rgb(str(photo))
    out = {'id': key, 'cid': cid, 'route': job['route'], 'category': cat, 'mesh': src,
           'view_angle': spec.get('view', {}).get('angle')}
    pose = photo_map.fit_pose(mesh, rgb, alpha)
    out['pose'] = {'view': pose.view, 'sil_iou': pose.iou, 'photo_iou': pose.photo_iou, 'edge': pose.edge,
                   'alternatives': pose.alternatives}
    out['before'] = {'photo_iou': sheet(mesh, photo, pose, ev / f'{key}_before_sheet.jpg', f'{key} BEFORE')}
    out['before']['castability'] = _cast(mesh, ev / f'{key}_before.stl', kind)
    # second route: the parts the multiview mesh has and the single-image mesh lost
    if job['route'] == 'fused':
        import trimesh
        import repair as R
        mv = trimesh.load(work / 'eval' / f"{cid}-multiview_before.stl", force='mesh') \
            if (work / 'eval' / f"{cid}-multiview_before.stl").exists() else \
            R.repair(R.scale_to(R.load_mesh(work / 'tripo' / f'{cid}-multiview.glb', units='none'), NOMINAL_MM[cat]))[0]
        mesh, out['fusion'] = hidden_sides.fuse_views(mesh, _align(mv, mesh), pose)
    # hidden sides
    mesh_h, hrep = hidden_sides.complete(mesh, pose, spec)
    hole = hrep.pop('_hole', None)
    out['hidden'] = hrep
    plane = None
    if spec.get('symmetry') == 'mirror' and hole is not None:
        c, n, err = hidden_sides.mirror_plane(mesh_h, {'_hole': hole}, pose)
        plane = (c, n)
        out['mirror_plane_error_mm'] = round(err, 3)
    # stones and inlays: per copy when the photo shows several (a pair of earrings, #193), else on the whole
    split = inlays.run_copies(mesh_h, rgb, alpha, spec) if plane is None else None
    if split is not None:
        res, records = split
        regions = [r for _, rs, _ in records for r in rs]
        for k, (p, rs, pl) in enumerate(records, 1):
            detect_overlay(rgb, p, rs, pl, ev / f'{key}_detect_copy{k}.jpg', f'{key} copy {k}')
    else:
        records = None
        regions = inlays.detect(rgb, pose.mask, spec)
        plan = inlays.place(mesh_h, pose, regions, spec, plane, rgb)
        detect_overlay(rgb, pose, regions, plan, ev / f'{key}_detect.jpg', key)
        res = inlays.build(mesh_h, plan, karat=18)
    out['regions'] = [{'kind': r.kind, 'colour': r.colour, 'role': r.role, 'area_px': int(r.area_px),
                       'compact': round(r.compact, 3)} for r in regions]
    out['inlays'] = res.report
    out['expected'] = {'stone_groups': [(g.get('role'), g.get('shape'), g.get('count'), g.get('colour'))
                                        for _, g in inlays.stone_groups(spec)],
                       'inlay_materials': inlays.inlay_materials(spec)}
    final = res.mesh
    out['after'] = {'photo_iou': sheet(final, photo, pose, ev / f'{key}_after_sheet.jpg', f'{key} AFTER (#69 + #75)'),
                    'watertight': bool(final.is_watertight), 'volume_mm3': round(float(final.volume), 2)}
    out['after']['castability'] = _cast(final, ev / f'{key}_after.stl', kind)
    try:
        if records is not None:  # close-ups per copy, each from its own pose
            at = 0
            for k, (p, _, pl) in enumerate(records, 1):
                sub = inlays.Result(final, [], res.stones[at:at + len(pl.stones)], [], {})
                at += len(pl.stones)
                detail_sheet(final, rgb, p, sub, ev / f'{key}_detail_copy{k}.jpg', f'{key} copy {k}')
        else:
            detail_sheet(final, rgb, pose, res, ev / f'{key}_detail.jpg', key)
    except Exception as e:  # noqa: BLE001 - a missing close-up is not a result
        out['detail_error'] = repr(e)[:300]
    # the 3DM with the gem bodies and the inlay layer
    import export
    light = final.simplify_quadric_decimation(face_count=60_000)
    export.export_3dm(light, res.stones, (), {'design': key}, ev / f'{key}.3dm', inlays=res.inlays)
    out['seconds'] = round(time.time() - t0, 1)
    (ev / f'{key}.json').write_text(json.dumps(out, indent=1, default=_jd))
    return json.loads(json.dumps(out, default=_jd))


def _jd(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.bool_):
        return bool(o)
    return str(o)
