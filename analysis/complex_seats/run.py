"""Seats on the complex benchmark (#113 detector, #67 freeform seats), on the cached Tripo meshes only.

usage: uv run python analysis/complex_seats/run.py <bench dir> <out dir> [CB01 CB02 ...] [--no-render]

<bench dir> holds release bench-complex-v1's repaired meshes (rep/CBxx_repaired.stl, from
bench_repaired_stl.zip) and the exact Tripo uploads (CBxx.png = CBxx.input.png, RGBA with the preprocess mask).
No Tripo credits are spent. Per piece:

1. seat_detect.detect(mesh, DesignSpec reading, photo): pavé fields, stone widths and positions;
2. recommend.recommend(spec, seat_mm=…): the measured width against the photo-ratio size;
3. complex_seats.build: seats, through-holes, beads, skin, gems (stone type diamond_natural, 18k);
4. castability before/after (castability.analyse), measured seat checks;
5. a job folder engine/verify.py reads (job_report.json, metal STL, renders), verified for stone_seats,
   watertight and castability; design_match is added from the recorded vision judgments (judgments.json).

Writes <out>/<id>/... and <out>/results.json.
"""
import json
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import castability  # noqa: E402
import castfix  # noqa: E402
import complex_seats  # noqa: E402
import design_spec as D  # noqa: E402
import recommend  # noqa: E402
import seat_detect  # noqa: E402
import verify  # noqa: E402

STONE_PIECES = ['CB01', 'CB02', 'CB03', 'CB05', 'CB09', 'CB16', 'CB17', 'CB21']
READINGS = json.loads((ROOT / 'analysis/bench_complex/readings.json').read_text())['readings']
RESULTS = {r['id']: r for r in json.loads((ROOT / 'analysis/bench_complex/results.json').read_text())}
REGIONS = json.loads((ROOT / 'analysis/complex_seats/stone_regions.json').read_text())['regions']
STONE_TYPE, KARAT = 'diamond_natural', 18
REUSE = os.environ.get('REUSE_DETECT') == '1'  # development: rebuild from the cached detection
CAT = {'ring': 'ring', 'pendant': 'pendant', 'earring': 'earring', 'bracelet': 'bracelet'}


def cast(mesh, kind):
    rep, _ = castability.analyse(np.asarray(mesh.triangles, np.float64), kind=kind, scale=1.0)
    return rep


def gold_colour(spec):
    c = spec.metal.colour if spec.metal else None
    return c if c in ('yellow', 'rose', 'white') else 'yellow'


def run_one(k, bench, out, render=True):
    t0 = time.time()
    job = out / k
    (job / 'input').mkdir(parents=True, exist_ok=True)
    mesh, budget = complex_seats.budget(trimesh.load(bench / 'rep' / f'{k}_repaired.stl'))
    photo = Image.open(bench / f'{k}.png')
    photo.save(job / 'input' / f'{k}.png')
    spec = D.from_dict(READINGS[k]['design_spec'])
    kind = 'ring' if spec.piece.category == 'ring' else None

    cache = job / 'detect.pkl'
    if REUSE and cache.exists():
        det = pickle.loads(cache.read_bytes())
    else:
        det = seat_detect.detect(mesh, spec, photo=photo, regions=REGIONS.get(k))
        det.field = None  # the dense samples are not needed after detection
        cache.write_bytes(pickle.dumps(det))
    t_det = time.time() - t0
    measured = seat_detect.seat_mm(det)
    size = {'us_size': 7} if spec.piece.category == 'ring' else {}
    rec_photo = recommend.recommend(spec, karat=KARAT, **size)
    rec = recommend.recommend(spec, karat=KARAT, seat_mm=measured, **size)
    sizes = [{'group': i, 'role': g.role, 'photo_mm': round(float(a['size']['width']), 2),
              'measured_mm': measured.get(i), 'used_mm': round(float(b['size']['width']), 2)}
             for i, (g, a, b) in enumerate(zip(spec.stones, rec_photo.stones, rec.stones))]
    # build at the size recommend kept (the measured one unless it was outside 0.5–2× the photo size)
    for g in det.groups:
        if g.get('found') != 'none':
            g['width_mm'] = next(s['used_mm'] for s in sizes if s['group'] == g['group'])

    before = cast(mesh, kind)
    built = complex_seats.build(mesh, det, spec, stone_type=STONE_TYPE, karat=KARAT,
                                photo_mm={x['group']: x['photo_mm'] for x in sizes}, cast_before=before)
    # the job's castfix step (#135) after the seats, kept out of the seats' cutters; the seats are then measured
    # again on the repaired metal
    # (ring-only, as in the job: on CB16, a pendant, castfix graded its own pinched float32 output a pass and the
    # cleaned result failed flow and clearance)
    fixed, cfix = (castfix.fix(built.metal, keep_out=complex_seats.keep_out(built.settings), kind=kind)
                   if kind == 'ring' else (built.metal, {'changed': False, 'reason': 'not a ring (job: ring-only)'}))
    cfix = {x: cfix.get(x) for x in ('changed', 'before', 'after', 'added_mm3', 'added_pct', 'verdict', 'reason')}
    if cfix['changed']:
        fixed, cfix['finish'] = complex_seats.finish(fixed)
        built.metal = fixed
        for row in built.rows:
            g = next((x for x in det.groups if x['group'] == row.get('group')), None)
            if 'measured' not in row or g is None:
                continue
            ms = [complex_seats.measure(fixed, st) for st in built.settings
                  if st.kind == 'surface_pave' and st.meta.get('field') in (g.get('fields') or [])]
            row['measured_before_castfix'] = row['measured']
            row['measured'] = {'fields': ms, 'ok': all(m['ok'] for m in ms),
                               'problems': [p for m in ms for p in m['problems']]}
    after = cast(built.metal, kind)
    built.metal.export(job / f'{k}_seated.stl')
    gems_meta = [{'shape': g.shape, 'size_mm': list(g.size_mm), 'position': list(map(float, g.position)),
                  'direction': list(map(float, g.direction))} for g in built.gems]
    (job / 'gems.json').write_text(json.dumps(gems_meta))
    # seat centres per pavé field and the AI form's flow report: for attributing hot spots (#67)
    seats_meta = [{'field': st.meta.get('field'), 'kind': st.kind, 'centres': [list(map(float, f[:3, 3]))
                   for f in st.meta.get('seat_frames', [])], 'closed': list(map(bool, st.meta.get('closed') or []))}
                  for st in built.settings if st.kind == 'surface_pave']
    (job / 'seats.json').write_text(json.dumps(seats_meta))
    (job / 'cast_before.json').write_text(json.dumps(before, default=verify._plain))

    renders = []
    if render:
        import render as R
        if R.find_blender() is not None:
            files = R.render_job(built.metal, built.gems, job / 'renders', metal=gold_colour(spec), karat=f'{KARAT}k',
                                 preset='preview', name=k, kind=kind)
            renders = [str(Path(f).relative_to(job)) for f in files]

    steps = [
        {'step': 'understand', 'status': 'ok', 'verdict': 'pass',
         'report': {'provider': 'recorded (bench-complex-v1 readings)', 'spec': spec.to_dict()}},
        {'step': 'recommend', 'status': 'ok', 'verdict': 'pass', 'report': {'stone_sizes': sizes,
                                                                          'warnings': rec.warnings}},
        {'step': 'seat_detect', 'status': 'ok', 'verdict': 'pass', 'report': det.report},
        {'step': 'stone_options', 'status': 'ok', 'verdict': 'pass', 'report': {'chosen': STONE_TYPE}},
        {'step': 'seats', 'status': 'ok', 'verdict': 'pass' if built.report['watertight'] else 'fail',
         'report': built.report},
        {'step': 'castfix', 'status': 'ok', 'verdict': cfix['verdict'], 'report': cfix},
        {'step': 'castability', 'status': 'ok', 'verdict': after['verdict'], 'report': after},
    ]
    report = {'design': k, 'photo': f'{k}.png', 'status': 'ok',
              'order': {'karat': f'{KARAT}k', 'stone_type': STONE_TYPE, 'weight_version': 'recommended'},
              'steps': steps,
              'output': {'files': {'stl': f'{k}_seated.stl'}, 'renders': renders, 'solid': built.report['watertight']}}
    (job / 'job_report.json').write_text(json.dumps(report, indent=1, default=verify._plain))
    v = verify.verify(job, checks=('stone_seats', 'watertight', 'castability'), mesh=built.metal)
    res = {
        'id': k, 'category': spec.piece.category, 'seconds': round(time.time() - t0, 1),
        'detect_seconds': round(t_det, 1), 'label': det.report['label'],
        'groups': det.groups, 'stone_sizes': sizes,
        'rows': built.rows, 'gems': len(built.gems), 'bodies': built.report['bodies'],
        'chips_dropped': built.report['chips_dropped'], 'watertight': built.report['watertight'],
        'castability_before': before['verdict'], 'castability_after': after['verdict'], 'castfix': cfix,
        'cast_sub_before': {n: c.get('verdict') for n, c in before.get('checks', {}).items()},
        'cast_sub_after': {n: c.get('verdict') for n, c in after.get('checks', {}).items()},
        'verify': v.to_dict(), 'renders': renders, 'input_budget': budget,
    }
    (job / 'result.json').write_text(json.dumps(res, indent=1, default=verify._plain))
    return res


def main(argv):
    bench, out = Path(argv[0]), Path(argv[1])
    ids = [a for a in argv[2:] if a.startswith('CB')] or STONE_PIECES
    render = '--no-render' not in argv
    out.mkdir(parents=True, exist_ok=True)
    allp = out / (argv[argv.index('--results') + 1] if '--results' in argv else 'results.json')
    results = json.loads(allp.read_text()) if allp.exists() else {}
    for k in ids:
        try:
            results[k] = run_one(k, bench, out, render)
        except Exception as e:  # recorded, never hidden
            import traceback
            results[k] = {'id': k, 'error': f'{type(e).__name__}: {e}', 'traceback': traceback.format_exc(limit=8)}
        allp.write_text(json.dumps(results, indent=1, default=verify._plain))
        r = results[k]
        print(k, r.get('error') or {key: r[key] for key in ('seconds', 'castability_before', 'castability_after',
                                                          'watertight', 'bodies', 'gems')},
              [(x['role'], x['count'], x['size_mm'][0], x.get('measured', {}).get('ok')) for x in r.get('rows', [])],
              flush=True)


if __name__ == '__main__':
    main(sys.argv[1:])
