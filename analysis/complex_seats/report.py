"""Tables for analysis/COMPLEX_SEATS.md from run.py's results and the recorded vision judgments.

usage: uv run python analysis/complex_seats/report.py <out dir> [results_*.json ...]
Writes analysis/complex_seats/results.json (compact, committed) and prints the markdown tables.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import judge  # noqa: E402

HERE = Path(__file__).resolve().parent
ORDER = ['CB01', 'CB02', 'CB03', 'CB05', 'CB09', 'CB16', 'CB17', 'CB21']


def load(out, names):
    res = {}
    for n in names:
        p = Path(out) / n
        if p.exists():
            res |= json.loads(p.read_text())
    return res


def compact(r):
    rows = []
    for x in r.get('rows', []):
        m = x.get('measured') or {}
        if m.get('fields'):  # the stones actually seated (after the guards and the thin-seat drops)
            x = dict(x, count=int(sum(f['stones'] for f in m['fields'])))
        rows.append({k: x.get(k) for k in ('role', 'shape', 'count', 'count_read', 'size_mm', 'setting', 'cast_in_place',
                                            'seat', 'count_fit')}
                    | ({'measured': {'ok': m.get('ok'), 'problems': m.get('problems'),
                                     'fields': [{k: f.get(k) for k in ('stones', 'stone_d', 'sizes', 'pitch_p50', 'beads',
                                                                       'bead_d', 'beads_per_stone', 'hole_d',
                                                                       'through_or_open', 'blind', 'skin_p10_p50_p90',
                                                                       'skin_median', 'skin_share_in_range',
                                                                       'plate_share_ge_0.40', 'girdle_overlaps')}
                                                for f in m.get('fields', [])]}} if m else {}))
    return {k: r.get(k) for k in ('id', 'category', 'seconds', 'detect_seconds', 'stone_sizes', 'gems', 'bodies',
                                  'watertight', 'castability_before', 'castability_after', 'cast_sub_before',
                                  'cast_sub_after', 'input_budget', 'castfix')} | {
        'label': {k: (r.get('label') or {}).get(k) for k in ('pose', 'source', 'sparkle_agreement_in_read_region',
                                                            'texture_share', 'photo_pave_share')},
        'verify': {c['name']: {'status': c['status'], 'reason': c['reason']} for c in r['verify']['checks']},
        'rows': rows}


def seats_ok(c, j):
    v = c['verify']
    cast_ok = c['castability_after'] != 'fail' or c['castability_before'] == 'fail'
    return (v['stone_seats']['status'] == 'pass' and v['watertight']['status'] == 'pass' and cast_ok
            and (j or {}).get('stone_layout', 0) >= 3)


def main(argv):
    out = argv[0]
    names = argv[1:] or ['results_a.json', 'results_b.json', 'results.json']
    res = load(out, names)
    jpath = HERE / 'judgments.json'
    J = json.loads(jpath.read_text())['judgments'] if jpath.exists() else {}
    comp = {k: compact(res[k]) for k in ORDER if k in res and 'error' not in res[k]}
    errors = {k: res[k]['error'] for k in res if 'error' in res[k]}
    (HERE / 'results.json').write_text(json.dumps({'pieces': comp, 'errors': errors}, indent=1, default=str))

    print('| id | stone groups (placed / read, size) | measured seats | verify stone_seats | watertight, bodies | '
          'castability before → after | judge stone_layout | seats correct |')
    print('|---|---|---|---|---|---|---|---|')
    n_ok = 0
    for k in ORDER:
        if k not in comp:
            print(f'| {k} | error: {errors.get(k, "not run")} |||||||')
            continue
        c, j = comp[k], J.get(k)
        groups = '; '.join(f"{x['role']} {x['count']}/{x['count_read']} × {x['size_mm'][0]}" for x in c['rows'])
        meas = '; '.join(('ok' if x['measured']['ok'] else 'FAIL: ' + ', '.join(x['measured']['problems']))
                         for x in c['rows'] if 'measured' in x)
        ok = seats_ok(c, j)
        n_ok += ok
        print(f"| {k} | {groups} | {meas} | {c['verify']['stone_seats']['status']} | "
              f"{c['verify']['watertight']['status']}, {c['bodies']} | {c['castability_before']} → "
              f"{c['castability_after']} | {(j or {}).get('stone_layout', '–')} | {'✅' if ok else '❌'} |")
    print(f'\nseats correct: {n_ok} / {len(ORDER)}\n')

    print('| id | pavé field | stones | pitch p50 | beads (Ø, per stone) | hole Ø | through or open / blind | '
          'skin p10 / p50 / p90 | plate ≥ 0.40 | in 0.6–0.9 |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for k in ORDER:
        for x in (comp.get(k) or {}).get('rows', []):
            for i, f in enumerate((x.get('measured') or {}).get('fields', [])):
                print(f"| {k} | {x['role']} {i} | {f['stones']} ({f['sizes']}) | {f['pitch_p50']} | {f['bead_d']}, "
                      f"{f['beads_per_stone']} | {f['hole_d']} | {f['through_or_open']} / {f['blind']} | "
                      f"{f['skin_p10_p50_p90']} | {f['plate_share_ge_0.40']} | {f['skin_share_in_range']} |")

    print('\n| id | group | photo-ratio size | measured on the mesh | used | count read → placed |')
    print('|---|---|---|---|---|---|')
    for k in ORDER:
        c = comp.get(k)
        if not c:
            continue
        rows = {x['role']: x for x in c['rows']}
        for s in c['stone_sizes']:
            x = rows.get(s['role']) or {}
            cf = x.get('count_fit')
            print(f"| {k} | {s['role']} | {s['photo_mm']} | {s['measured_mm']} | {x.get('size_mm', [s['used_mm']])[0]}"
                  f"{' (count fit from ' + str(cf['first_mm']) + ')' if cf and x.get('size_mm', [None])[0] == cf['refit_mm'] else ''}"
                  f" | {x.get('count_read')} → {x.get('count')} |")

    if J:
        print('\n| id | type / sil / motif / stones / prop / details | legibility, signature | weighted | rubric verdict | '
              'judge call | reason |')
        print('|---|---|---|---|---|---|---|')
        for k in ORDER:
            j = J.get(k)
            if not j:
                continue
            vj = judge.parse_judgment(j, j.get('judge', 'recorded'))
            dv = judge.judge_design_match(vision=vj, silhouette=None)
            sc = ' / '.join(str(j[c]) for c in judge.RUBRIC_CRITERIA)
            print(f"| {k} | {sc} | {j.get('legibility', '–')}, {j.get('signature', '–')} | {vj.weighted:.2f} | "
                  f"{dv.verdict} | {j.get('verdict')} | {j.get('reason')} |")


if __name__ == '__main__':
    main(sys.argv[1:])
