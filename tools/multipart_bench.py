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
    pj = out / 'probe.json'
    summary = json.loads(pj.read_text()) if pj.exists() else {}
    for cid in a.only or GENERATED + ('CB10', 'CB23'):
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
        if not stl.exists():  # never generated (nothing to sculpt): the photo is all there is
            summary[cid] = s
            print(json.dumps(s), flush=True)
            continue
        mesh = trimesh.load(stl, force='mesh')
        s['mesh'] = {'extents_mm': np.round(mesh.extents, 2).tolist(), 'faces': len(mesh.faces),
                     'bodies': len(mesh.split(only_watertight=False)), 'watertight': bool(mesh.is_watertight),
                     'volume_mm3': round(float(mesh.volume), 1)}
        _views_png(mesh, out / f'{cid}_views.jpg', cid)
        s['profiles'] = _profiles(mesh)
        summary[cid] = s
        print(json.dumps({k: v for k, v in s.items() if k != 'profiles'}), flush=True)
    (out / 'probe.json').write_text(json.dumps(summary, indent=1))


PART_READINGS = OUT / 'part_readings.json'
KARAT = 18
PAIR_GAP = 3.0  # earring.PAIR_GAP


def face_grid(man, features, path, px=420):
    """The sculpted part seen from the front (+Z), shaded from its surface normals, with the reading's (u, v) grid
    (u −1 … 1 left → right, v 0 … 1 top → bottom, every 0.1) and each read feature drawn at its place: where a
    face feature is read from, and where it landed (parts.face_point uses the same box)."""
    import seats as S
    from PIL import Image, ImageDraw
    tm = S.manifold_to_trimesh(man)
    lo, hi = tm.bounds
    w, h = hi[0] - lo[0], hi[1] - lo[1]
    k = px / max(w, h)
    W, H = int(w * k), int(h * k)
    X, Y = np.meshgrid(lo[0] + (np.arange(W) + 0.5) / k, hi[1] - (np.arange(H) + 0.5) / k)
    org = np.c_[X.ravel(), Y.ravel(), np.full(X.size, hi[2] + 5.0)]
    _, idx, tri = tm.ray.intersects_location(org, np.tile([0, 0, -1.0], (len(org), 1)), multiple_hits=False)
    shade = np.full(X.size, 255.0)
    shade[idx] = 40 + 200 * np.clip(tm.face_normals[tri] @ np.array([-0.35, 0.45, 0.82]), 0, 1)
    im = Image.fromarray(shade.reshape(H, W).astype(np.uint8)).convert('RGB')
    d = ImageDraw.Draw(im)
    for t in np.round(np.arange(-1, 1.01, 0.1), 1):
        x = (t + 1) / 2 * W
        d.line([(x, 0), (x, H)], fill=(255, 120, 0) if t == 0 else (120, 170, 255), width=2 if t == 0 else 1)
        d.text((x + 2, 2), f'{t:g}', fill=(0, 0, 160))
    for t in np.round(np.arange(0, 1.01, 0.1), 1):
        y = t * H
        d.line([(0, y), (W, y)], fill=(120, 170, 255), width=1)
        d.text((2, y + 2), f'{t:g}', fill=(0, 0, 160))
    for f in features or []:
        x, y = (f['u'] + 1) / 2 * W, f['v'] * H
        r = max(f['L'], f['W']) / 2 * k
        d.ellipse([x - r, y - r, x + r, y + r], outline=(0, 170, 60) if f['kind'] == 'stone' else (200, 0, 0), width=3)
        d.text((x + r + 2, y - 6), f.get('id', ''), fill=(0, 0, 0))
    im.save(path, quality=88)
    return {'box_mm': [round(float(w), 2), round(float(h), 2)], 'px_per_mm': round(float(k), 2)}


def part_readings() -> dict:
    return json.loads(PART_READINGS.read_text(encoding='utf-8'))['pieces']


def mark(cid, stage, t0=[None]):
    """One progress line per stage with the peak memory, so a runner that dies shows where."""
    import resource
    import time
    t0[0] = t0[0] or time.time()
    print(f'[{cid}] {stage}: {time.time() - t0[0]:.0f}s, peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.1f} GB',
          flush=True)


def tmesh(man):
    import seats as S
    return S.manifold_to_trimesh(man)


def sculpted_part(cid, work, pr, log):
    """The cached bench mesh → the ONE sculpted part: engine frame, one copy of a pair, segmented at its necks,
    the keep window, the reading's scale anchor, top at y = 0."""
    import trimesh
    import parts as PT
    import seats as S
    seg = pr['segment']
    stl = work / 'eval' / f'{cid}_repaired.stl'
    glb = work / 'tripo' / f"{pr.get('generate', {}).get('name', cid)}.glb"
    if stl.exists() and not glb.exists():  # bench_repaired_stl.zip was repaired at the old 500k budget: the Tripo GLB,
        tm = trimesh.load(stl, force='mesh')  # where cached, is repaired again at the deliverable budget (#280)
    else:  # engine/repair.py at the category's nominal size, as the bench does
        import repair as R
        import bench_complex as BC
        raw = R.scale_to(R.load_mesh(glb, units='none'), BC.NOMINAL_MM[pr['category']])
        tm, rep = R.repair(raw)
        log['repair'] = {k: rep.get(k) for k in ('watertight', 'shells_in', 'shells_out', 'faces_out', 'path')}
    tm.merge_vertices()
    man = S.trimesh_to_manifold(tm)
    import repair as R
    from detail_metrics import DELIVER_FACES
    if man.num_tri() > DELIVER_FACES:  # the deliverable budget (ledger #57): the head is trimmed out of this copy, so a
        man, _ = R.decimate_clean(man, DELIVER_FACES)  # tighter cap decimated the kept sculpt (CB17: 109k faces, #280)
    man = PT.reframe(man, seg['front'])
    copies = PT.split_copies(man, seg['copies'], axis=0) if seg['copies'] >= 2 else [man]
    log['copies_in_mesh'] = len(copies)
    log['copy_volumes_mm3'] = [round(c.volume(), 1) for c in copies]
    one = copies[0]
    log['tripo_copy_extents_mm'] = np.round(np.ptp(np.asarray(one.bounding_box()).reshape(2, 3), 0), 2).tolist()
    mark(cid, f'copies {len(copies)}, {one.num_tri()} faces')
    if seg.get('weld'):
        segs = [{'man': one, 'volume': round(one.volume(), 2)}]
    else:
        segs = PT.segment(one)
    log['segments'] = [{k: v for k, v in s.items() if k != 'man'} for s in segs]
    mark(cid, f'segments {len(segs)}')
    head = segs[0]['man']
    if seg.get('keep_y'):
        bb = one.bounding_box()
        h = bb[4] - bb[1]
        hi, lo = bb[4] - seg['keep_y'][0] * h, bb[4] - seg['keep_y'][1] * h
        head = head.trim_by_plane([0, 1, 0], lo).trim_by_plane([0, -1, 0], -hi)
        head = max(head.decompose(), key=lambda b: b.volume())
        log['keep_y_mm'] = [round(lo, 2), round(hi, 2)]
    if seg.get('mirror_complete'):  # the sculpt stopped at a symmetry line: complete it (PT.mirror_complete)
        head, mc = PT.mirror_complete(head)
        log['mirror_complete'] = mc
    if seg.get('tilt_deg'):  # Tripo laid the figure back (CB17: the face looked up): turn it about X to the front
        head = head.rotate([float(seg['tilt_deg']), 0.0, 0.0])
        log['tilt_deg'] = seg['tilt_deg']
    sc = seg['scale']
    head, k = PT.scale_to(head, sc['mm'], sc['axis'])
    log['scale'] = round(k, 4)
    head = PT.recentre(head)
    log['sculpted_extents_mm'] = np.round(np.ptp(np.asarray(head.bounding_box()).reshape(2, 3), 0), 2).tolist()
    root = next(p for p in pr['parts'] if p.get('build') == 'sculpted')
    if root.get('open_back'):  # hollow from the back first, so the pavé holes open into it
        head, hb = PT.open_back(head, root['open_back'])
        log['open_back'] = hb
        mark(cid, f"open back {hb.get('volume_before')} → {hb.get('volume_after')} mm3")
    stones = []
    face = None
    sculpt = tmesh(head)  # the kept Tripo sculpt, before any CAD: graded on its own after the pavé (#280)
    (OUT / cid).mkdir(parents=True, exist_ok=True)
    log['face_grid'] = face_grid(head, root.get('features'), OUT / cid / 'face_grid.jpg')
    if root.get('features'):  # eyes / nose found on the sculpt before the pavé, so the pavé keeps clear of them
        face = PT.face_features(head, root['features'], KARAT, root.get('pave', {}).get('stone_mm', 1.0))
        log['face'] = face['report']
        mark(cid, f"face features {sum(r['placed'] for r in face['report'])}/{len(face['report'])} placed")
    if root.get('pave'):  # the melted pavé rebuilt by the rules (engine/surface_pave.py)
        pv = root['pave']
        mark(cid, f'pavé on {head.num_tri()} faces')
        head, stones, rep = PT.pave_sculpted(head, pv.get('stone_mm', 1.0), pv.get('above', 0.0),
                                             pv.get('front_only', False), keepout=face and face['keepout'])
        log['pave'] = {k: v for k, v in rep.items() if isinstance(v, (int, float, str))}
    if face:
        head = PT.apply_face(head, face)
        stones = list(stones) + face['stones']
    log['detail'] = sculpt_detail(tmesh(head), sculpt)
    mark(cid, f"detail: sculpt chord p95 {log['detail']['regions']['sculpt']['chord_um']['p95']} um")
    return head, copies, segs, stones


def sculpt_detail(paved, sculpt) -> dict:
    """detail_metrics on the paved head, with the Tripo-kept sculpt and what the CAD changed (seats, beads, face
    features, the sculpt the cuts re-triangulated) graded apart, so the beads' dense facets can't outvote a coarse
    sculpt in the whole-head p95 (#280)."""
    import detail_metrics as DM
    kept = DM.kept_mask(paved, sculpt)
    m = DM.measure(paved, regions={'sculpt': kept, 'changed': ~kept})
    return m | {'printer_ready': DM.printer_ready(m), 'floor_sculpt': DM.floor_check(m['regions']['sculpt'])}


def _render_strip(mans, path, label, views=((0, 0, 0), (35, 25, 0)), size=384, metal='yellow'):
    from PIL import Image, ImageDraw
    import judge as J
    tiles = []
    for name, m in mans:
        ims = J.render_mesh(tmesh(m), list(views), size, metal=metal)
        tiles.append((name, ims))
    W = size * len(views)
    canvas = Image.new('RGB', (W * min(3, len(tiles)), (size + 22) * ((len(tiles) + 2) // 3) + 24), 'white')
    d = ImageDraw.Draw(canvas)
    d.text((4, 4), label, fill='black')
    for i, (name, ims) in enumerate(tiles):
        x, y = (i % 3) * W, 24 + (i // 3) * (size + 22)
        d.text((x + 4, y + 2), name[:60], fill='black')
        for k, im in enumerate(ims):
            canvas.paste(Image.fromarray(im), (x + k * size, y + 20))
    canvas.save(path, quality=85)


HANG_VIEWS = [(0, 0, 0), (35, 25, 0), (90, 0, 0), (0, 80, 0)]  # front, 3/4, side, top, in the hang frame


def hang_sheet(mesh, photo, path, label, metal='yellow'):
    """The calibrated judge layout (bench_complex.judge_sheet: the photo, the photo-matched view, then standard
    views) but in the piece's HANG frame (bail/post up, front +Z) instead of the PCA frame, which lays a tassel
    sideways or turns a chandelier upside down. The photo-matched view is searched over the view sphere with the
    piece upright (rolls ±40°)."""
    from PIL import Image, ImageDraw
    import judge as J
    pts, nrm = J.sample_surface(mesh, int(9 * 384 * 384), 0)
    pts = pts - pts.mean(0)
    bank = J.silhouette_bank(pts[:: max(1, len(pts) // 60000)])
    rgb, alpha = J.load_rgb(str(photo))
    ref = Image.fromarray((rgb * 255).astype(np.uint8))
    s = 1024 / max(ref.size)
    small = ref.resize((round(ref.width * s), round(ref.height * s)), Image.LANCZOS)
    a2 = None if alpha is None else np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).resize(small.size)) / 255
    sil = J.silhouette_match(bank, J.object_mask(np.asarray(small) / 255.0, a2))
    views = [(sil['azim'], sil['elev'], sil['roll'])] + HANG_VIEWS
    cands = [Image.fromarray(J.render_points(pts, nrm, J.view_rotation(*v), 384, metal=metal)[0]) for v in views]
    ref.thumbnail((576, 576))
    canvas = Image.new('RGB', (576 + 3 * 288, 576 + 30), 'white')
    canvas.paste(ref, ((576 - ref.width) // 2, 30 + (576 - ref.height) // 2))
    for i, im in enumerate(cands):
        canvas.paste(im.resize((288, 288)), (576 + (i % 3) * 288, 30 + (i // 3) * 288))
    d = ImageDraw.Draw(canvas)
    d.text((6, 8), f'{label}   REFERENCE PHOTO', fill='black')
    d.text((582, 8), 'CANDIDATE (assembled hang): photo-matched view, then front, 3/4, side, top', fill='black')
    d.line([(576, 0), (576, 606)], fill='black', width=2)
    canvas.save(path, quality=88)
    return {'silhouette': sil}


def parts_sheet(asm, layout, photo, path, label, metal):
    """#96 layout for a multi-part piece: the photo, a top-down close-up at 384 px of every DISTINCT part type,
    cropped to the part, and the flat casting layout."""
    from PIL import Image, ImageDraw
    import judge as J
    seen, tiles = set(), []
    for p in asm.parts:
        key = (p.role, p.dims.get('length'), p.dims.get('inlay'), p.dims.get('shape'), p.dims.get('stone'),
               p.build)
        if key in seen:
            continue
        seen.add(key)
        tiles.append((p.name, J.render_mesh(tmesh(p.man), [(0, 0, 0)], 384, metal=metal)[0]))
    import manifold3d as m3d
    flat = m3d.Manifold.batch_boolean([m for _, m in layout], m3d.OpType.Add)
    flat_im = J.render_mesh(tmesh(flat), [(0, 0, 0)], 768, metal=metal)[0]
    ref = Image.open(photo).convert('RGB')
    ref.thumbnail((768, 768))
    cols = 4
    rows = (len(tiles) + cols - 1) // cols
    canvas = Image.new('RGB', (768 + cols * 384, max(768 + 30, rows * 410 + 30) + 800), 'white')
    canvas.paste(ref, (0, 30))
    d = ImageDraw.Draw(canvas)
    d.text((6, 8), f'{label}   REFERENCE PHOTO', fill='black')
    d.text((774, 8), 'CANDIDATE: one close-up per distinct part type (front view), then the flat casting layout',
           fill='black')
    for i, (name, im) in enumerate(tiles):
        x, y = 768 + (i % cols) * 384, 30 + (i // cols) * 410
        d.text((x + 4, y), name[:50], fill='black')
        canvas.paste(Image.fromarray(im), (x, y + 18))
    y0 = max(768 + 30, rows * 410 + 30)
    d.text((6, y0 + 4), 'FLAT CASTING LAYOUT (cast parts only; bought jump rings / posts / clips not in the STL)', fill='black')
    canvas.paste(Image.fromarray(flat_im), (0, y0 + 24))
    canvas.save(path, quality=88)
    return len(tiles)


def cast_check(man, kind, path=None):
    """engine/castability.py on a manifold (our own mm), with the clearance numbers that matter here."""
    import castability as CA
    tm = tmesh(man)
    rep, F = CA.analyse(np.asarray(tm.triangles), kind=kind, scale=1.0, max_points=1_500_000)
    if path is not None:
        Path(path).write_text(json.dumps(rep, indent=1, default=CA._json_default))
    cl = rep.get('checks', {}).get('clearance', {})
    th = rep.get('checks', {}).get('thickness', {}).get('thickness_mm', {})
    return {'verdict': rep.get('verdict'), 'checks': {k: v.get('verdict') for k, v in rep.get('checks', {}).items()},
            'wall_p5_mm': th.get('p5'),
            'bodies': rep.get('repair', {}).get('bodies'), 'fusing_pairs': cl.get('n_fusing_pairs'),
            'touching_pairs': cl.get('touching_pairs'), 'min_gap_mm': cl.get('min_gap_mm'),
            'reasons': {k: v.get('reasons', [])[:3] for k, v in rep.get('checks', {}).items() if v.get('verdict') != 'pass'}}


def run_one(cid, work, pr, out_dir):
    import time
    import manifold3d as m3d
    import earring as E
    import export as X
    import parts as PT
    t0 = time.time()
    d = OUT / cid
    d.mkdir(parents=True, exist_ok=True)
    log = {'id': cid, 'category': pr['category'], 'anchor': pr['anchor']}
    metal = pr.get('metal', 'yellow')
    mark(cid, 'start')
    g = pr.get('generate', {}).get('name')
    if g and (work / 'tripo' / f'{g}.input.png').exists():  # what Tripo was given, next to its report
        _thumb(work / 'tripo' / f'{g}.input.png', d / 'tripo_input.jpg', 384)
    head, copies, segs, head_stones = sculpted_part(cid, work, pr, log)
    mark(cid, 'sculpted part')
    _render_strip([(f'tripo copy {i + 1}', c) for i, c in enumerate(copies)]
                  + [(f'segment {i + 1} ({s["volume"]} mm3)', s['man']) for i, s in enumerate(segs[:5])]
                  + [('sculpted part kept (scaled)', head)], d / 'segmentation.jpg',
                  f'{cid}: Tripo mesh in the engine frame → copies → segments at necks → the sculpted part kept')
    asm = PT.assemble_piece(head, pr['parts'], KARAT, head_stones)
    mark(cid, 'assembled')
    log['missing_parts'] = asm.missing
    log['joints'] = asm.joints
    log['bought'] = asm.bought
    log['notes'] = asm.notes
    pair = pr['segment']['copies'] >= 2
    sides = [asm]
    if pair:
        score = E.mirror_score(head)
        # the reading's pair mode wins: a three-quarter head is near-symmetric in bulk (CB17 0.014) yet the photo's
        # pair faces each other, so it is a mirror, never a copy
        mode = pr['segment'].get('pair') or ('copy' if score < 0.02 else 'mirror')
        log['pair'] = {'mode': mode, 'mirror_score': round(score, 4), 'tripo_generations': 1}
        other = PT.mirror_pair(asm) if mode == 'mirror' else asm
        bb = asm.metal().bounding_box()
        ob = other.metal().bounding_box()
        shift = (bb[3] - ob[0]) + PAIR_GAP
        sides.append(PT.Assembly([p.moved((shift, 0, 0)) for p in other.parts],
                                 [(n, m.translate([shift, 0, 0])) for n, m in other.rings], other.joints,
                                 [(n, m.translate([shift, 0, 0])) for n, m in other.findings], other.bought, other.notes))
        for b in log['bought']:
            b['qty'] = b.get('qty', 1) * 2
    # every part a separate watertight body; all clearances
    groups = [g for s in sides for g in s.cast_groups()]
    for i, s in enumerate(sides):
        for g in s.cast_groups():
            g.name = g.name if len(sides) == 1 else f'E{i + 1} {g.name}'
    log['cast_parts'] = [{'name': g.name, 'bodies': len(g.man.decompose()), 'volume_mm3': round(g.man.volume(), 2),
                          'watertight': all(b.status() == m3d.Error.NoError for b in g.man.decompose())}
                         for g in sides[0].cast_groups()]
    mans = [p.man for p in asm.parts] + [m for _, m in asm.rings]
    log['min_gap_assembled_mm'] = PT.sibling_gaps(mans)
    layout = []
    x = 0.0
    for i, s in enumerate(sides):  # one block of castings per earring, side by side
        lay = PT.layout_flat(s.cast_groups(), origin=(x, 0.0))
        layout += [(f'E{i + 1} {n}' if pair else n, m) for n, m in lay]
        x = max(m.bounding_box()[3] for _, m in lay) + 4.0
    flat = m3d.Manifold.batch_boolean([m for _, m in layout], m3d.OpType.Add)
    log['flat_layout'] = {'castings': len(layout), 'bodies': len(flat.decompose()),
                          'min_gap_mm': PT.sibling_gaps([m for _, m in layout], 3.0)}
    kind = {'pendant': 'pendant', 'earrings': 'earring'}.get(pr['category'], 'auto')
    mark(cid, f'flat layout {flat.num_tri()} faces')
    log['castability_flat'] = cast_check(flat, kind, d / 'castability_flat.json')
    mark(cid, 'castability flat')
    log['castability_cast_in_place'] = cast_check(asm.cast_in_place(), kind, d / 'castability_cast_in_place.json')
    mark(cid, 'castability cast in place')
    # factory files: metal STL (flat layout) + 3DM (metal, stones, bought findings) + spec sheet
    stones = [s for s in asm.stones]
    finds = [(n, tmesh(m)) for s in sides for n, m in s.rings + s.findings]
    meta = {'design': f'{cid} multi-part', 'metal': f'gold_{KARAT}k_{metal}' if metal in ('white', 'rose') else f'gold_{KARAT}k_yellow',
            'notes': 'Cast parts laid out flat; bought: ' + '; '.join(f"{b['item']} {b['spec']} ×{b.get('qty', 1)}" for b in log['bought'])}
    if meta['metal'] not in X.METALS:
        meta['metal'] = f'gold_{KARAT}k_yellow'
    # the measured wall (castability p5): export's own ray estimate (min_wall_estimate) runs a 32 GB runner out
    # of memory on a large round part such as a paved head (#68 runs 7-11)
    meta['min_wall_mm'] = log['castability_flat'].get('wall_p5_mm')
    try:
        files = X.deliver(out_dir / cid, tmesh(flat), stones, meta, findings=finds, stem=cid)
        log['files'] = {k: Path(v).name for k, v in files.items() if not isinstance(v, list)}
        log['weights_g'] = json.loads(Path(files['manifest']).read_text())['metal'].get('weights_g')
    except Exception as e:  # noqa: BLE001 - the report shows it
        log['files_error'] = repr(e)[:300]
    mark(cid, 'factory files')
    # judge sheets: the assembled hang (both copies for a pair) and the #96 per-part sheet
    hang = m3d.Manifold.batch_boolean([p.man for s in sides for p in s.parts] + [m for s in sides for _, m in s.rings]
                                      + [m for s in sides for _, m in s.findings], m3d.OpType.Add)
    info = hang_sheet(tmesh(hang), photo_of(work, cid), d / 'sheet_assembled.jpg', f'{cid} assembled', metal=metal)
    log['silhouette_iou'] = round(float(info['silhouette']['iou']), 3)
    log['part_types'] = parts_sheet(asm, layout, photo_of(work, cid), d / 'sheet_parts.jpg', cid, metal)
    log['seconds'] = round(time.time() - t0, 1)
    (d / 'report.json').write_text(json.dumps(log, indent=1, default=str))
    return log


def run_line(cid, work, pr, out_dir):
    """A piece with nothing to sculpt (CB23): ONE engineered hinged link repeated to the ordered length + a box
    clasp, the parts laid out flat, a 4-link assembled preview for the clearance and the judge."""
    import time
    import manifold3d as m3d
    import export as X
    import parts as PT
    t0 = time.time()
    d = OUT / cid
    d.mkdir(parents=True, exist_ok=True)
    ln = pr['line']
    metal = pr.get('metal', 'yellow')
    link = PT.cluster_link(ln['stones'], ln['pitch'], KARAT, ln.get('hinge_len', 7.2))
    H = PT.hinged_line(link, ln['length_mm'], KARAT)
    log = {'id': cid, 'category': pr['category'], 'anchor': pr['anchor'], 'links': H['n'],
           'length_mm': H['length_mm'], 'ordered_mm': ln['length_mm'], 'link': link['dims'], 'clasp': H['clasp'],
           'missing_parts': [], 'notes': H['notes'],
           'joints': [{'parent': f'link {i + 1:02d}', 'child': f'link {i + 2:02d}', 'kind': 'hinge',
                       'parent_child': H['preview_gap_mm']} for i in range(H['n'] - 1)],
           'bought': [H['pins']]}
    groups = H['parts']
    log['cast_parts'] = [{'name': g.name, 'bodies': len(g.man.decompose()), 'volume_mm3': round(g.man.volume(), 2),
                          'watertight': g.man.status() == m3d.Error.NoError} for g in groups[:1] + groups[-2:]]
    layout = PT.layout_flat(groups, cols=5)
    flat = m3d.Manifold.batch_boolean([m for _, m in layout], m3d.OpType.Add)
    log['flat_layout'] = {'castings': len(layout), 'bodies': len(flat.decompose()),
                          'min_gap_mm': PT.sibling_gaps([m for _, m in layout], 3.0)}
    preview = m3d.Manifold.batch_boolean(H['preview'], m3d.OpType.Add)
    log['min_gap_assembled_mm'] = H['preview_gap_mm']
    log['castability_flat'] = cast_check(flat, 'bracelet', d / 'castability_flat.json')
    log['castability_cast_in_place'] = cast_check(preview, 'bracelet', d / 'castability_cast_in_place.json')
    stones = [X.Stone(s.shape, s.size_mm, s.position, s.direction, s.setting, s.x_axis) for s in link['stones']]
    meta = {'design': f'{cid} hinged line', 'metal': f'gold_{KARAT}k_{metal}' if metal in ('white', 'rose') else f'gold_{KARAT}k_yellow',
            'notes': f"{H['n']} identical cast links + box clasp, laid out flat; bought: {H['pins']['item']} {H['pins']['spec']} ×{H['pins']['qty']}"}
    if meta['metal'] not in X.METALS:
        meta['metal'] = f'gold_{KARAT}k_yellow'
    # the measured wall (castability p5): export's own ray estimate (min_wall_estimate) runs a 32 GB runner out
    # of memory on a large round part such as a paved head (#68 runs 7-11)
    meta['min_wall_mm'] = log['castability_flat'].get('wall_p5_mm')
    try:
        files = X.deliver(out_dir / cid, tmesh(flat), stones, meta, stem=cid)
        log['files'] = {k: Path(v).name for k, v in files.items() if not isinstance(v, list)}
        log['weights_g'] = json.loads(Path(files['manifest']).read_text())['metal'].get('weights_g')
    except Exception as e:  # noqa: BLE001
        log['files_error'] = repr(e)[:300]
    info = hang_sheet(tmesh(preview), photo_of(work, cid), d / 'sheet_assembled.jpg', f'{cid} assembled (4 links)', metal=metal)
    log['silhouette_iou'] = round(float(info['silhouette']['iou']), 3)
    asm = PT.Assembly([PT.Part('link', 'link', link['man'], stones=link['stones'], dims={'length': ln['pitch']})]
                      + groups[-2:], [], log['joints'])
    log['part_types'] = parts_sheet(asm, layout, photo_of(work, cid), d / 'sheet_parts.jpg', cid, metal)
    log['seconds'] = round(time.time() - t0, 1)
    (d / 'report.json').write_text(json.dumps(log, indent=1, default=str))
    return log


def _run_safe(args):
    cid, work, pr, out_dir = args
    try:
        if 'line' in pr:
            return run_line(cid, Path(work), pr, Path(out_dir))
        return run_one(cid, Path(work), pr, Path(out_dir))
    except Exception as e:  # noqa: BLE001 - one piece failing must not hide the others
        import traceback
        log = {'id': cid, 'error': repr(e)[:500], 'trace': traceback.format_exc()[-3000:]}
        (OUT / cid).mkdir(parents=True, exist_ok=True)
        (OUT / cid / 'report.json').write_text(json.dumps(log, indent=1))
        return log


def stage_run(a):
    work = Path(a.work)
    out_dir = work / 'out'
    out_dir.mkdir(parents=True, exist_ok=True)
    prs = part_readings()
    import multiprocessing
    # one fresh process per piece: numpy/manifold3d memory is not returned between pieces (bench_complex)
    with multiprocessing.get_context('spawn').Pool(1, maxtasksperchild=1) as pool:
        logs = pool.map(_run_safe, [(cid, str(work), prs[cid], str(out_dir)) for cid in a.only or list(prs)], 1)
    for log in logs:
        print(json.dumps({k: v for k, v in log.items() if k in ('id', 'error', 'castability_flat',
                                                                  'castability_cast_in_place', 'min_gap_assembled_mm',
                                                                  'silhouette_iou', 'seconds')}), flush=True)


BUDGET = 120  # credits for #68's new generations, all runs together (founder: max 120)
CREDITS_PER_RUN = 40


def stage_generate(a):
    """Pieces whose part reading asks for a sculpt the bench never generated (CB10): crop the photo to the CAST
    part (the chain is bought), preprocess, ONE Tripo generation, cache-aware (tools/tripo_generate.generate looks
    the content key up first). Hard cap BUDGET credits across runs, counted from the task records on release
    multipart-v1 (downloaded into <work>/tripo before this stage)."""
    import tripo_generate as T
    from PIL import Image
    work = Path(a.work)
    out = work / 'tripo'
    out.mkdir(parents=True, exist_ok=True)
    prs = part_readings()
    name = lambda c: prs[c]['generate'].get('name', c)  # noqa: E731 - the GLB a piece reads
    gen = [c for c in (a.only or list(prs)) if prs[c].get('generate')]
    todo = [c for c in gen if not (out / f'{name(c)}.glb').exists()]
    # every paid record of this issue, also superseded ones (CB10's first, single-image GLB)
    paid = {c for c in prs if prs[c].get('generate')} | {name(c) for c in gen} | set(PAID_BEFORE)
    spent = sum(float(json.loads(p.read_text()).get('credits_consumed') or CREDITS_PER_RUN)
                for p in out.glob('*.task.json') if p.name.split('.')[0] in paid)
    print(f'to generate: {[name(c) for c in todo]}; spent so far {spent:.0f} of {BUDGET}')
    if not todo:
        return
    hdr = {'Authorization': f'Bearer {T.api_key()}'}
    base = T.pick_base(hdr)
    for cid in todo:
        g = prs[cid]['generate']
        cost = CREDITS_MULTIVIEW if g.get('route') == 'multiview' else CREDITS_PER_RUN
        if spent + cost > BUDGET:
            print(f'stop before {cid}: {spent:.0f} + {cost} > {BUDGET}')
            break
        bal = T.balance(base, hdr)
        if bal < cost:
            print(f'stop before {cid}: balance {bal}')
            break
        hid = name(cid)
        im = Image.open(photo_of(work, cid)).convert('RGB')
        x0, y0, x1, y1 = g['crop']  # fractions of the photo: the cast part only
        crop = out / f'{hid}.crop.png'
        im.crop((round(x0 * im.width), round(y0 * im.height), round(x1 * im.width), round(y1 * im.height))).save(crop)
        png = T.preprocess_photo(hid, crop, out)
        if g.get('route') == 'multiview':  # the hidden back and sides (tools/tripo_generate.generate_multiview)
            T.generate_multiview(base, hid, png, MODEL, hdr, out, autofix=True)
        else:
            T.generate(base, hid, png, MODEL, hdr, out, autofix=True)
        got = sum(float(json.loads(p.read_text()).get('credits_consumed') or 0) for p in out.glob(f'{hid}.*task.json'))
        spent += got or cost
        print(f'{hid}: generated, cost {got or cost}; spent {spent:.0f} of {BUDGET}')


CREDITS_MULTIVIEW = 50  # image-to-multiview 10 + multiview-to-model 40 (analysis/multiview/MULTIVIEW_RESULTS.md)
PAID_BEFORE = ('CB10',)  # run 39459986623: CB10 single image, 40 credits (a half dome: replaced by CB10mv)
MODEL = 'v3.1-20260211'  # the bench's model (tools/bench_complex.py MODEL)


JUDGMENTS = OUT / 'judgments.json'


def agreement_of(log: dict) -> dict:
    """The geometry signals a vision MATCH must agree with (#96)."""
    cf, cc = log.get('castability_flat', {}), log.get('castability_cast_in_place', {})
    return {'all_parts_built': not log.get('missing_parts'),
            'every_casting_watertight': all(p['watertight'] for p in log.get('cast_parts', [])),
            'parts_separate': log.get('flat_layout', {}).get('min_gap_mm', 0) >= 1.0,
            'joints_clear_0.3': all(min(v for k, v in j.items() if k in ('ring_parent', 'ring_child', 'parent_child'))
                                    >= 0.3 for j in log.get('joints', [])),
            'castable_flat': cf.get('verdict') in ('pass', 'warn'),
            # the 0.3 gap rule itself (the clearance check also reports thin prongs, a gauge question)
            'clearance_cast_in_place': cc.get('fusing_pairs') == 0 and cc.get('touching_pairs') == 0,
            'silhouette': (log.get('silhouette_iou') or 0) >= __import__('parts').SIL_AGREE}


def stage_judge(a):
    import parts as PT
    jd = json.loads(JUDGMENTS.read_text(encoding='utf-8'))['judgments'] if JUDGMENTS.exists() else {}
    rows, res = [], {}
    for cid in a.only or list(part_readings()):
        rp = OUT / cid / 'report.json'
        if not rp.exists():
            continue
        log = json.loads(rp.read_text())
        if 'error' in log:
            res[cid] = {'error': log['error']}
            rows.append(f"| {cid} | error: {log['error'][:80]} | | | | | |")
            continue
        ag = agreement_of(log)
        j = jd.get(cid)
        v = PT.judge_piece(j['assembled'], j['parts'], ag) if j else {'verdict': 'not judged', 'agreement': ag}
        res[cid] = {'verdict': v, 'castability_flat': log['castability_flat']['verdict'],
                    'clearance_cast_in_place': log['castability_cast_in_place']['checks'].get('clearance'),
                    'fusing_pairs': log['castability_cast_in_place']['fusing_pairs'],
                    'castings': log['flat_layout']['castings'], 'joints': len(log['joints']),
                    'min_joint_gap_mm': min((min(x for k, x in jj.items() if k in ('ring_parent', 'ring_child', 'parent_child'))
                                             for jj in log['joints']), default=None),
                    'pair': log.get('pair'), 'silhouette_iou': log.get('silhouette_iou')}
        r = res[cid]
        w = v.get('assembled', {}).get('weighted'), v.get('parts', {}).get('weighted')
        rows.append(f"| {cid} | {r['castings']} castings, {r['joints']} joints (min gap {r['min_joint_gap_mm']} mm) | "
                    f"{r['castability_flat'].upper()} | {r['clearance_cast_in_place']} ({r['fusing_pairs']} fusing) | "
                    f"{w[0]} / {w[1]} | {'yes' if v.get('geometry_agrees') else 'no'} | **{str(v['verdict']).upper()}** |")
    (OUT / 'results.json').write_text(json.dumps(res, indent=1))
    table = ['| id | parts | castability (flat) | clearance cast in place | judge assembled / per part | geometry agrees | verdict |',
             '|---|---|---|---|---|---|---|'] + rows
    (OUT / 'results.md').write_text('\n'.join(table) + '\n')
    print('\n'.join(table))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('stage', choices=['probe', 'generate', 'run', 'judge'])
    ap.add_argument('--work', default='bench')
    ap.add_argument('--only', type=lambda s: [x for x in s.split(',') if x], default=None)
    a = ap.parse_args(argv)
    {'probe': stage_probe, 'generate': stage_generate, 'run': stage_run, 'judge': stage_judge}[a.stage](a)


if __name__ == '__main__':
    main()
