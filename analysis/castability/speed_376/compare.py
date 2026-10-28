"""Before/after table of the castability calibration (issue #376, #368): the committed reports in ../out (main's engine)
against a re-run of calibrate.py on this branch's engine into another directory.

usage: uv run python analysis/castability/speed_376/compare.py <new_dir> [--json calibration.json]
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'out'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('new')
    ap.add_argument('--json')
    a = ap.parse_args()
    rows = []
    for f in sorted(Path(a.new).glob('*.json')):
        if f.name == 'summary.json':
            continue
        o = json.loads((OLD / f.name).read_text()) if (OLD / f.name).exists() else {}
        n = json.loads(f.read_text())
        tripo = f.stem.startswith('H') and f.stem[1:].isdigit()
        rows.append({'file': f.stem, 'group': 'tripo' if tripo else 'designer',
                     'verdict_before': o.get('verdict'), 'verdict_after': n.get('verdict'),
                     'checks_before': {k: v['verdict'] for k, v in o.get('checks', {}).items()},
                     'checks_after': {k: v['verdict'] for k, v in n.get('checks', {}).items()},
                     'seconds_before': o.get('seconds'), 'seconds_after': n.get('seconds'),
                     'samples_before': o.get('samples'), 'samples_after': n.get('samples')})
    for g in ('designer', 'tripo'):
        rs = [r for r in rows if r['group'] == g]
        cnt = lambda k, v: sum(r[k] == v for r in rs)  # noqa: E731
        print(f"{g}: {len(rs)} files; FAIL {cnt('verdict_before', 'fail')} -> {cnt('verdict_after', 'fail')}, "
              f"WARN {cnt('verdict_before', 'warn')} -> {cnt('verdict_after', 'warn')}, "
              f"PASS {cnt('verdict_before', 'pass')} -> {cnt('verdict_after', 'pass')}")
    print('| file | verdict | checks changed | s before | s after |\n|---|---|---|---|---|')
    for r in sorted(rows, key=lambda r: -(r['seconds_before'] or 0)):
        ch = {k: f"{r['checks_before'].get(k)}→{v}" for k, v in r['checks_after'].items() if r['checks_before'].get(k) != v}
        if (r['seconds_before'] or 0) >= 40 or ch or r['verdict_before'] != r['verdict_after']:
            vb, va = r['verdict_before'], r['verdict_after']
            print(f"| {r['file']} | {vb if vb == va else f'{vb} → **{va}**'} | {', '.join(f'{k} {v}' for k, v in ch.items()) or '–'} "
                  f"| {r['seconds_before']} | {r['seconds_after']} |")
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1))


if __name__ == '__main__':
    main()
