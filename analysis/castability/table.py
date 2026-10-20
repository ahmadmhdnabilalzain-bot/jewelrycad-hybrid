"""Print the per-file calibration table (markdown) from analysis/castability/out/*.json.

usage: uv run python analysis/castability/table.py > /tmp/table.md"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'out'
ORDER = ['designer', 'originals', 'extracted', 'tripo']


def group(r):
    f = r.get('file', '')
    for g in ORDER:
        if f'/{g}/' in f:
            return g
    return 'other'


def why(r):
    """Short reason for every non-pass check."""
    c = r.get('checks', {})
    out = []
    t = c.get('thickness', {})
    if t.get('verdict') in ('warn', 'fail'):
        locs = t.get('locations', [])
        nf = sum(1 for l in locs if l['level'] == 'fail')
        tips = t.get('tips_below_fail_floor', 0)
        tmin = min((l['thickness_mm'] for l in locs), default=None)
        sh = t.get('shank', {})
        s = f"thin: {t.get('n_locations', 0)} patches, min {tmin}"
        if nf:
            s += f", {nf} fail"
        if tips:
            s += f", {tips} tips"
        if sh.get('verdict') in ('warn', 'fail'):
            s += f", shank {sh['thickness_mm']}"
        out.append(s)
    fl = c.get('flow', {})
    if fl.get('verdict') in ('warn', 'fail'):
        s = f"flow: {fl.get('n_porosity_risk', 0)} starved masses ({fl.get('n_severe', 0)} severe), " \
            f"{fl.get('hot_spot_sprues_max_per_part', 0)} hot-spot feeders/part"
        if fl.get('transitions', {}).get('abrupt_count'):
            s += f", {fl['transitions']['abrupt_count']} abrupt steps"
        out.append(s)
    p = c.get('print', {})
    if p.get('verdict') in ('warn', 'fail'):
        out.append('print: ' + '; '.join(p.get('reasons', [])))
    cl = c.get('clearance', {})
    if cl.get('verdict') in ('warn', 'fail'):
        s = 'clearance:'
        if cl.get('n_fusing_pairs'):
            s += f" {cl['n_fusing_pairs']} pairs, min gap {cl['min_gap_mm']}"
        if cl.get('thin_prongs'):
            s += f" {len(cl['thin_prongs'])} thin prongs"
        out.append(s)
    if r.get('reason'):
        out.append(r['reason'])
    return '<br>'.join(out)


def main():
    rows = [json.load(open(f)) for f in sorted(OUT.glob('*.json')) if f.name != 'summary.json']
    rows.sort(key=lambda r: (ORDER.index(group(r)) if group(r) in ORDER else 9, Path(r.get('file', '')).stem.lower()))
    print('| group | file | verdict | thick | flow | print | clear | 18k g | 925 g | t p5/p50 mm | feeders | reasons |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in rows:
        c = r.get('checks', {})
        v = lambda k: c.get(k, {}).get('verdict', '–')  # noqa: E731
        w = c.get('weight', {}).get('grams', {})
        th = c.get('thickness', {}).get('thickness_mm', {})
        fl = c.get('flow', {})
        print(f"| {group(r)} | {Path(r.get('file', '?')).stem} | **{r['verdict'].upper()}** | {v('thickness')} | "
              f"{v('flow')} | {v('print')} | {v('clearance')} | {w.get('gold_18k_yellow', '–')} | "
              f"{w.get('silver_925', '–')} | {th.get('p5', '–')}/{th.get('p50', '–')} | "
              f"{fl.get('n_suggested_sprues', '–')} | {why(r)} |")
    summ = {Path(r.get('file', '')).stem: {'verdict': r['verdict'], 'checks': {k: v['verdict'] for k, v in r.get('checks', {}).items()}}
            for r in rows}
    json.dump(summ, open(OUT / 'summary.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
