"""Print the per-file calibration table (markdown) from analysis/castability/out/*.json.

usage: uv run python analysis/castability/table.py [out_dir] > table.md"""
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'out'
if len(sys.argv) > 1:
    OUT = Path(sys.argv[1])
ORDER = ['designer', 'originals', 'extracted', 'tripo']


def group(r):
    f = r.get('file', '')
    for g in ORDER:
        if f'{g}/' in f:
            return g
    return 'other'


def why(r):
    """Short reason for every non-pass check: the checks' own reasons, which name the feature class and, for a
    WARN inside the proven range, the proven reference file."""
    c = r.get('checks', {})
    out = []
    for k in ('thickness', 'flow', 'print', 'clearance'):
        ch = c.get(k, {})
        if ch.get('verdict') in ('warn', 'fail'):
            out.append(f"{k}: " + '; '.join(ch.get('reasons') or [ch['verdict']]))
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
