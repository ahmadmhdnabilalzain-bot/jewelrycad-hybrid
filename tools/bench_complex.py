"""Complex-design benchmark (founder ledger #48): the standard regression set at mermaid difficulty or harder.

usage: uv run python tools/bench_complex.py <stage> [--only CB01,CB02] [--budget 480] [--work bench]
stages
  fetch     candidates.json → resolve each product page to its photo (og:image / JSON-LD), download, check
            size, perceptual-hash it against the training photos (--training DIR) → <work>/photos/<id>.<ext>,
            <work>/manifest.csv, <work>/fetch_log.json. No credits. Runs on GitHub Actions (the cloud session's
            network policy does not reach the brand sites).
  probe     Tripo balance vs the credits the selected designs still need (no credits; exit 1 if short)
  generate  selected photos → engine/preprocess.py → Tripo v3.1 Ultra (detailed geometry, autofix) → <work>/tripo/
            Hard caps: at most MAX_GENERATIONS new tasks and --budget credits per run; the balance is re-read
            before every paid task (tools/tripo_generate.py). Existing GLBs and task ids are never paid again.
  evaluate  every GLB → scale to the category's nominal size → engine/repair.py → engine/castability.py →
            judge sheets (photo vs point-splat renders of the repaired mesh, the calibrated layout of
            analysis/judge_calibration) → <work>/eval/<id>.*, <work>/eval/results.json. No credits.
  report    recorded judgments + readings + eval results → <work>/BENCH_TABLE.md (for COMPLEX_BENCHMARK.md)

Inputs in analysis/bench_complex/: candidates.json (pages), selection.json (the ids that enter the benchmark,
in generation priority order), readings.json (the designer reading per photo), judgments.json (recorded
vision-judge scores, engine/judge.py rubric).
"""
from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import multiprocessing
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / 'analysis' / 'bench_complex'
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))

MAX_GENERATIONS = 12  # founder budget for bench-complex-v1: 12 generations = 480 credits
CREDITS_PER_RUN = 40
MODEL = 'v3.1-20260211'  # Tripo v3.1, geometry_quality detailed (Ultra), the Phase 0b default input
MIN_SIDE_PX = 400
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
      'Chrome/126.0 Safari/537.36')
NOMINAL_MM = {  # largest extent of one piece, from the category (real size comes from the order later)
    'ring_figurative': 24, 'ring_floral_pave': 26, 'ring_openwork': 23, 'ring_signet': 22,
    'ring_band': 22, 'ring_solitaire': 22, 'pendant': 40, 'earrings': 35, 'bracelet': 68,
}
KIND = {'pendant': 'pendant', 'earrings': 'earring', 'bracelet': 'bracelet'}  # castability kind; rings: 'ring'
MANIFEST_FIELDS = ['id', 'category', 'brand_style', 'why_hard', 'source_url', 'image_url', 'sha256', 'width',
                   'height', 'nearest_training', 'dhash_distance', 'status']


def load_json(name):
    with open(BENCH / name, encoding='utf-8') as f:
        return json.load(f)


def candidates():
    return {c['id']: c for c in load_json('candidates.json')['candidates']}


def selection():
    p = BENCH / 'selection.json'
    return load_json('selection.json')['ids'] if p.exists() else list(candidates())


def generation_order():
    """The ids Tripo runs on, most important first (at most MAX_GENERATIONS)."""
    p = BENCH / 'selection.json'
    return (load_json('selection.json').get('generate') if p.exists() else None) or selection()[:MAX_GENERATIONS]


# ---------------------------------------------------------------------------------------------------------
# fetch

_META = [
    r'<meta[^>]+(?:property|name)=["\'](?:og:image(?::secure_url)?|twitter:image(?::src)?)["\'][^>]*content=["\']([^"\']+)',
    r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\'](?:og:image(?::secure_url)?|twitter:image(?::src)?)',
    r'<link[^>]+rel=["\']image_src["\'][^>]*href=["\']([^"\']+)',
]


def page_images(page_html: str, base_url: str) -> list[str]:
    """Product image URLs in a page, best first: og:image / twitter:image, JSON-LD "image", image_src."""
    from urllib.parse import urljoin
    found = []
    for pat in _META:
        found += re.findall(pat, page_html, flags=re.I)
    for block in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page_html, flags=re.S | re.I):
        try:
            data = json.loads(block.strip())
        except ValueError:
            continue
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x
            elif isinstance(x, dict):
                img = x.get('image')
                if isinstance(img, str):
                    found.append(img)
                elif isinstance(img, list):
                    found += [i if isinstance(i, str) else i.get('url', '') for i in img if i]
                elif isinstance(img, dict):
                    found.append(img.get('url', ''))
                stack += [v for k, v in x.items() if k != 'image' and isinstance(v, (dict, list))]
    out = []
    for u in found:
        u = urljoin(base_url, html.unescape(u.strip()))
        if u.startswith('http') and u not in out and not re.search(r'logo|sprite|placeholder|favicon', u, re.I):
            out.append(u)
    return out


def dhash(img, size=16):
    """Difference hash (size×size bits) of an image, for near-duplicate detection against training photos."""
    import numpy as np
    from PIL import Image
    g = img.convert('L').resize((size + 1, size), Image.LANCZOS)
    a = np.asarray(g, dtype=np.int16)
    return (a[:, 1:] > a[:, :-1]).flatten()


def training_hashes(root):
    from PIL import Image
    hashes = {}
    for p in sorted(Path(root).rglob('*')):
        if p.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp'):
            try:
                with Image.open(p) as im:
                    hashes[str(p.relative_to(root))] = dhash(im)
            except Exception:  # noqa: BLE001 - unreadable vendor files are skipped
                pass
    return hashes


def fetch_one(c, out, session, log):
    from PIL import Image
    for page in c['pages']:
        entry = {'id': c['id'], 'page': page}
        log.append(entry)
        try:
            r = session.get(page, timeout=40)
            entry['page_status'] = r.status_code
            if r.status_code != 200:
                continue
            imgs = page_images(r.text, r.url)
        except Exception as e:  # noqa: BLE001
            entry['error'] = repr(e)[:200]
            continue
        entry['images'] = imgs[:6]
        for u in imgs[:6]:
            try:
                ir = session.get(u, timeout=60, headers={'Referer': page})
                if ir.status_code != 200:
                    continue
                im = Image.open(io.BytesIO(ir.content))
                im.load()
            except Exception:  # noqa: BLE001
                continue
            if min(im.size) < MIN_SIDE_PX:
                entry.setdefault('too_small', []).append([u, im.size])
                continue
            ext = {'JPEG': 'jpg', 'PNG': 'png', 'WEBP': 'webp'}.get(im.format, 'png')
            path = out / f"{c['id']}.{ext}"
            if im.format in ('JPEG', 'PNG'):
                path.write_bytes(ir.content)
            else:
                path = out / f"{c['id']}.png"
                im.save(path)
            return {'source_url': page, 'image_url': u, 'path': path, 'width': im.size[0], 'height': im.size[1],
                    'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    return None


def stage_fetch(a):
    import numpy as np
    import requests
    from PIL import Image
    work = Path(a.work)
    photos = work / 'photos'
    photos.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers.update({'User-Agent': UA, 'Accept-Language': 'en-GB,en;q=0.9',
                      'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8'})
    train = training_hashes(a.training) if a.training else {}
    print(f'{len(train)} training photos hashed')
    mpath = work / 'manifest.csv'
    old = {}
    if a.only and mpath.exists():  # an --only run updates those rows and keeps the rest
        with open(mpath, encoding='utf-8') as f:
            old = {r['id']: r for r in csv.DictReader(f)}
    for cid in a.only or []:
        for p in photos.glob(f'{cid}.*'):
            p.unlink()
    rows, log = [], []
    for cid, c in candidates().items():
        if a.only and cid not in a.only:
            if cid in old:
                rows.append(old[cid])
            continue
        got = fetch_one(c, photos, s, log)
        row = {k: c.get(k, '') for k in ('id', 'category', 'brand_style', 'why_hard')}
        if got is None:
            row.update(source_url=c['pages'][0], status='unresolved')
        else:
            row.update({k: got[k] for k in ('source_url', 'image_url', 'sha256', 'width', 'height')}, status='ok')
            if train:
                with Image.open(got['path']) as im:
                    h = dhash(im)
                name, dist = min(((n, int(np.count_nonzero(h != t))) for n, t in train.items()), key=lambda x: x[1])
                row.update(nearest_training=name, dhash_distance=dist)
                if dist <= 40:  # of 256 bits: a near-duplicate of a training photo
                    row['status'] = 'training_duplicate'
        print(f"{cid}: {row['status']} {row.get('image_url', '')}", flush=True)
        rows.append(row)
    with open(mpath, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, MANIFEST_FIELDS)
        w.writeheader()
        w.writerows(rows)
    (work / 'fetch_log.json').write_text(json.dumps(log, indent=1))
    ok = sum(r['status'] == 'ok' for r in rows)
    print(f'{ok}/{len(rows)} resolved')


# ---------------------------------------------------------------------------------------------------------
# probe / generate (Tripo)

def manifest(work):
    with open(Path(work) / 'manifest.csv', encoding='utf-8') as f:
        return {r['id']: r for r in csv.DictReader(f)}


def photo_of(work, cid):
    hits = sorted((Path(work) / 'photos').glob(f'{cid}.*'))
    if not hits:
        raise FileNotFoundError(f'{cid}: no photo in {work}/photos')
    return hits[0]


def plan(work, only=None):
    """The designs this run may generate, in priority order, and the ones that still cost credits."""
    man = manifest(work)
    ids = [i for i in generation_order() if i in man and man[i]['status'] == 'ok' and (not only or i in only)]
    out = Path(work) / 'tripo'
    todo = [i for i in ids if not (out / f'{i}.glb').exists()]
    new = [i for i in todo if not (out / f'{i}.task.json').exists()]
    return ids, todo, new


def budget_check(n_new, budget, already_generated=0):
    """(ok, need, reason). Never more than MAX_GENERATIONS generations in total, nor more than the budget."""
    need = CREDITS_PER_RUN * n_new
    if already_generated + n_new > MAX_GENERATIONS:
        return False, need, f'{already_generated} + {n_new} generations > cap {MAX_GENERATIONS}'
    if need > budget:
        return False, need, f'{need} credits needed > budget {budget:.0f}'
    return True, need, ''


def task_cost(path):
    """Credits one finished task consumed, from its own record (None if unknown)."""
    try:
        c = json.loads(Path(path).read_text()).get('credits_consumed')
        return float(c) if c is not None else None
    except (OSError, ValueError):
        return None


def spent_so_far(out):
    """Credits already paid for this benchmark (all runs): each task's own credits_consumed, else the nominal
    price. The account balance is shared with other workflows (PR #46 job runs used the same key during the
    first run), so balance deltas over-count and are not used for the budget. A request without an answer
    (<id>.started.json) counts at the nominal price: it may have been charged."""
    return sum(task_cost(p) or CREDITS_PER_RUN for p in out.glob('*.task.json')) \
        + CREDITS_PER_RUN * len(list(out.glob('*.started.json')))


def stage_tripo(a, probe_only):
    import tripo_generate as T
    work = Path(a.work)
    out = work / 'tripo'
    out.mkdir(parents=True, exist_ok=True)
    ids, todo, new = plan(work, a.only)
    paid_before = len(list(out.glob('*.task.json')))
    spent_before = spent_so_far(out)
    left_budget = a.budget - spent_before  # --budget is the whole benchmark's budget, across runs
    ok, need, why = budget_check(len(new), left_budget, paid_before)
    hdr = {'Authorization': f'Bearer {T.api_key()}'}
    base = T.pick_base(hdr)
    bal = T.balance(base, hdr)
    print(f'{len(ids)} selected, {len(todo)} without a GLB, {len(new)} new tasks ≈ {need} credits; '
          f'already paid {paid_before} tasks / {spent_before:.0f} credits; budget left {left_budget:.0f} of '
          f'{a.budget:.0f}; balance {bal}')
    if probe_only:
        print(f'probe: {"OK" if ok and bal >= need else "SHORT"}' + (f' ({why})' if why else ''))
        sys.exit(0 if ok and bal >= need else 1)
    if not ok:  # run the first designs that fit, in priority order, and report the rest
        keep = max(0, min(MAX_GENERATIONS - paid_before, int(left_budget // CREDITS_PER_RUN)))
        print(f'cap: {why}; generating only the first {keep} new tasks; skipped: {new[keep:]}')
        todo = [i for i in todo if i not in new[keep:]]
        new = new[:keep]
    spent, per_run = 0.0, float(CREDITS_PER_RUN)
    for cid in todo:
        photo = T.preprocess_photo(cid, photo_of(work, cid), out)
        paid = not (out / f'{cid}.task.json').exists()
        if paid:
            before = T.balance(base, hdr)
            if before < per_run or spent + per_run > left_budget:
                print(f'stop before {cid}: balance {before}, spent {spent:.0f} of {left_budget:.0f} left; '
                      f'not generated: {[i for i in todo if not (out / f"{i}.glb").exists()]}')
                break
        try:
            T.generate(base, cid, photo, MODEL, hdr, out, autofix=True)
        except T.TripoUnknownCharge as e:  # maybe charged: a person looks before anything else is paid
            sys.exit(f'STOP at {cid}: {e}')
        except T.TripoError as e:  # moderation or a failed task: record it, keep going with the next design
            (out / f'{cid}.error.txt').write_text(str(e))
            print(f'{cid}: FAILED {e}')
        if paid:
            cost = task_cost(out / f'{cid}.task.json')
            if cost is None:  # no record of the task's own cost: the balance drop is the safe upper bound
                cost = before - T.balance(base, hdr)
            spent, per_run = spent + cost, max(per_run, cost)
            print(f'{cid}: cost {cost:.0f}, spent this run {spent:.0f}')
    print(f'spent this run: {spent:.0f} credits; benchmark total {spent_so_far(out):.0f} of {a.budget:.0f}')


# ---------------------------------------------------------------------------------------------------------
# evaluate (no credits)

STD_VIEWS = [(35, 25, 0), (0, 0, 0), (0, 80, 0), (90, 0, 0)]  # as analysis/judge_calibration/calibrate.py


def judge_sheet(mesh, photo, path, label, metal='yellow', frame=None, refine=False):
    """The calibrated judge layout: the reference photo, then the photo-matched view and 4 standard views.
    frame: (F rows = x, y head, z bore axis; centre) when the caller already knows the ring's frame. A big flat
    head can pull judge.canonical_frame's head direction 45-90° to one side (the argmax of the radial
    profile lands on the head's edge), out of reach of the ±40° roll search; comparisons between meshes of
    one piece (AI vs regenerated, #190) pass the same known frame to every sheet.
    refine: also return `silhouette_refined` (judge.silhouette_refine, a finer pose search than the bank's 20° steps,
    #223); the sheet's photo-matched view stays the bank's."""
    import numpy as np
    from PIL import Image, ImageDraw
    import judge as J
    pts, nrm = J.sample_surface(mesh, int(9 * 384 * 384), 0)
    feats = J.geometry_features(mesh)
    if frame is not None:
        F, c = np.asarray(frame[0], float), np.asarray(frame[1], float)
    else:
        bore = J.find_bore(pts) if feats.is_ring else None
        F = J.canonical_frame(pts, bore)
        c = bore['center'] if bore is not None else pts.mean(0)
    pts, nrm = (pts - c) @ F.T, nrm @ F.T
    sub = pts[:: max(1, len(pts) // 60000)]
    bank = J.silhouette_bank(sub)
    rgb, alpha = J.load_rgb(str(photo))
    ref = Image.fromarray((rgb * 255).astype(np.uint8))
    s = 1024 / max(ref.size)
    small = ref.resize((round(ref.width * s), round(ref.height * s)), Image.LANCZOS)
    a2 = None if alpha is None else np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).resize(small.size)) / 255
    mask = J.object_mask(np.asarray(small) / 255.0, a2)
    sil = J.silhouette_match(bank, mask)
    views = [(sil['azim'], sil['elev'], sil['roll'])] + STD_VIEWS
    cands = [Image.fromarray(J.render_points(pts, nrm, J.view_rotation(*v), 384, metal=metal)[0]) for v in views]
    ref.thumbnail((576, 576))
    # laid-flat multi-part pieces (#96): one top-down close-up per part type below the views, so the judge scores
    # the part types and not the hinges that dominate the overview
    layout = J.part_layout(pts)
    closes = J.part_closeups(pts, nrm, layout, 384, metal)[1][:9] if layout.laid_flat else []
    rows = (len(closes) + 2) // 3
    canvas = Image.new('RGB', (576 + 3 * 288, 576 + 30 + rows * 410), 'white')
    canvas.paste(ref, ((576 - ref.width) // 2, 30 + (576 - ref.height) // 2))
    for i, im in enumerate(cands):
        canvas.paste(im.resize((288, 288)), (576 + (i % 3) * 288, 30 + (i // 3) * 288))
    d = ImageDraw.Draw(canvas)
    for i, (cap, im) in enumerate(closes):
        x, y = 48 + (i % 3) * 464, 30 + 576 + 22 + (i // 3) * 410
        canvas.paste(im, (x, y))
        d.text((x, y - 16), cap, fill='black')
    d.text((6, 8), f'{label}   REFERENCE PHOTO', fill='black')
    d.text((582, 8), 'CANDIDATE (repaired mesh): photo-matched view, then 3/4, front, top, side', fill='black')
    d.line([(576, 0), (576, 606)], fill='black', width=2)
    canvas.save(path, quality=88)
    out = {'silhouette': sil, 'features': feats.to_json(), 'parts': layout.to_json()}
    if refine:
        out['silhouette_refined'] = J.silhouette_refine(sub, mask, bank)
    return out


def cast_summary(rep):
    """The few numbers per castability check that explain its verdict."""
    c = rep.get('checks', {})
    t, f, p, cl, w = (c.get(k, {}) for k in ('thickness', 'flow', 'print', 'clearance', 'weight'))
    out = {'bodies': rep.get('repair', {}).get('bodies')}
    if t:
        out['thickness'] = {'p5_mm': t.get('thickness_mm', {}).get('p5'), 'p50_mm': t.get('thickness_mm', {}).get('p50'),
                            'area_below_fail_mm2': t.get('thin_area_mm2', {}).get('below_fail'),
                            'tips_below_fail': t.get('tips_below_fail_floor')}
    if f:
        out['flow'] = {k: f.get(k) for k in ('n_porosity_risk', 'n_severe', 'n_suggested_sprues')}
    if p:
        out['print'] = {'reasons': p.get('reasons', [])[:3], 'islands': p.get('n_islands'),
                        'sealed_cavities': p.get('n_sealed_cavities')}
    if cl:
        out['clearance'] = {'fusing_pairs': cl.get('n_fusing_pairs'), 'min_gap_mm': cl.get('min_gap_mm')}
    if w:
        out['grams_18k_yellow_nominal'] = w.get('grams', {}).get('gold_18k_yellow')
    return out


def evaluate_one(args):
    cid, category, work = args
    import repair as R
    import castability as CA
    import judge as J  # noqa: F401
    work = Path(work)
    ev = work / 'eval'
    ev.mkdir(parents=True, exist_ok=True)
    res = {'id': cid, 'category': category, 'nominal_mm': NOMINAL_MM[category]}
    t = time.time()
    glb = work / 'tripo' / f'{cid}.glb'
    raw = R.scale_to(R.load_mesh(glb, units='none'), NOMINAL_MM[category])
    res['raw'] = {'faces': len(raw.faces), 'shells': R.count_shells(raw)}
    try:
        fixed, rep = R.repair(raw)
        stl = ev / f'{cid}_repaired.stl'
        fixed.export(stl)
        res['repair'] = {k: rep[k] for k in ('watertight', 'shells_in', 'shells_out', 'volume_mm3', 'faces_out',
                                             'genus', 'extents_mm', 'floor_removed', 'path', 'seconds')}
    except Exception as e:  # noqa: BLE001 - a failed repair is a benchmark result, not a crash
        res['repair'] = {'error': repr(e)[:300]}
        fixed, stl = raw, None
    try:
        crep, F = CA.analyse(str(stl) if stl else str(glb), kind=KIND.get(category, 'ring'),
                             scale=1.0 if stl else NOMINAL_MM[category] / raw.extents.max(), max_points=2_000_000)
        (ev / f'{cid}_castability.json').write_text(json.dumps(crep, indent=1, default=CA._json_default))
        if F is not None:
            CA.heatmap(F, str(ev / f'{cid}_heat.png'), cid)
        res['castability'] = {'verdict': crep['verdict'],
                              'checks': {k: v.get('verdict') for k, v in crep.get('checks', {}).items()},
                              'summary': cast_summary(crep)}
    except Exception as e:  # noqa: BLE001
        res['castability'] = {'verdict': 'error', 'error': repr(e)[:300]}
    try:
        info = judge_sheet(fixed, photo_of(work, cid), ev / f'{cid}_sheet.jpg', cid)
        res['silhouette_iou'] = round(float(info['silhouette']['iou']), 3)
        f = info['features']
        res['geometry'] = {'is_ring': f['is_ring'], 'scale_mm': round(f['scale_mm'], 2),
                           'symmetry': round(f['symmetry'], 3), 'openwork': round(f['openwork'], 3)}
    except Exception as e:  # noqa: BLE001
        res['sheet_error'] = repr(e)[:300]
    res['seconds'] = round(time.time() - t, 1)
    return res


def stage_evaluate(a):
    work = Path(a.work)
    man = manifest(work)
    glbs = sorted((work / 'tripo').glob('*.glb'))
    jobs = [(g.stem, man[g.stem]['category'], str(work)) for g in glbs
            if g.stem in man and (not a.only or g.stem in a.only)]
    path = work / 'eval' / 'results.json'
    done = {r['id']: r for r in json.loads(path.read_text())} if path.exists() else {}  # earlier designs
    results = []
    # one fresh process per design: numpy/manifold3d memory is not returned between designs
    with multiprocessing.get_context('spawn').Pool(1, maxtasksperchild=1) as pool:
        for r in pool.imap(evaluate_one, jobs):
            print(json.dumps(r), flush=True)
            results.append(r)
    done.update({r['id']: r for r in results})
    path.write_text(json.dumps([done[k] for k in sorted(done)], indent=1))


# ---------------------------------------------------------------------------------------------------------
# report

def stage_report(a):
    import judge as J
    work = Path(a.work)
    res = {r['id']: r for r in json.loads((work / 'eval' / 'results.json').read_text())} \
        if (work / 'eval' / 'results.json').exists() else {}
    jpath = BENCH / 'judgments.json'
    rec = J.RecordedVisionProvider(str(jpath)) if jpath.exists() else None
    lines = ['| id | category | repaired watertight | castability | silhouette IoU | judge scores '
             '(type/sil/motif/stones/prop/details) | weighted | verdict |', '|---' * 8 + '|']
    for cid in selection():
        r = res.get(cid, {})
        rep = r.get('repair', {})
        cast = r.get('castability', {}).get('verdict', '–')
        js, w, v = '–', '–', 'not generated' if cid not in res else '–'
        if rec and cid in rec.data:
            j = rec.judge([], None, key=cid)
            js = '/'.join(str(j.scores[k]) for k in J.RUBRIC_CRITERIA)
            w, v = f'{j.weighted:.2f}', J.rubric_verdict(j).upper()
        lines.append(f"| {cid} | {r.get('category', candidates()[cid]['category'])} | "
                     f"{rep.get('watertight', '–')} | {cast} | {r.get('silhouette_iou', '–')} | {js} | {w} | {v} |")
    (work / 'BENCH_TABLE.md').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description='complex-design benchmark')
    ap.add_argument('stage', choices=['fetch', 'probe', 'generate', 'evaluate', 'report'])
    ap.add_argument('--only', type=lambda s: [x for x in s.split(',') if x], default=None)
    ap.add_argument('--budget', type=float, default=MAX_GENERATIONS * CREDITS_PER_RUN)
    ap.add_argument('--work', default=str(ROOT / 'bench'))
    ap.add_argument('--training', default=None, help='training photos folder (fetch: duplicate check)')
    a = ap.parse_args(argv)
    a.budget = min(a.budget, MAX_GENERATIONS * CREDITS_PER_RUN)
    {'fetch': stage_fetch, 'probe': lambda x: stage_tripo(x, True), 'generate': lambda x: stage_tripo(x, False),
     'evaluate': stage_evaluate, 'report': stage_report}[a.stage](a)


if __name__ == '__main__':
    main(sys.argv[1:])
