"""Turn the calibration reports of the production-proven designer files into engine/castability_proven.json.

Founder rule #23: a check that FAILs a proven file is a wrong check. For every graded feature class this takes
the most extreme value any designer file reaches (each report's 'extremes', measured by castability.analyse
independently of the floors) and the file it comes from. castability.py then fails only beyond those values
by PROVEN_MARGIN (thickness, gap, feeder count) or PROVEN_AREA_FACTOR (web area).

usage: uv run python analysis/castability/proven_floors.py [--check]
  --check: exit 1 if the committed JSON differs from what the reports give (run by the self-check)"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / 'out'
DEST = HERE.parents[1] / 'engine' / 'castability_proven.json'


def is_designer(r):
    """Every training file is proven; the raw Tripo GLBs are not."""
    return 'tripo/' not in (r.get('file') or '') and r.get('verdict') not in (None, 'error')


def mode(key):
    return 'max' if ('area' in key or 'feeders' in key or 'cavity' in key) else 'min'


def derive(reports):
    best = {}
    for name, r in sorted(reports.items()):
        for k, v in r.get('extremes', {}).items():
            if mode(k) == 'max':
                better = k not in best or v > best[k]['value']
            else:
                better = k not in best or v < best[k]['value']
            if better:
                best[k] = {'value': v, 'file': name}
    return dict(sorted(best.items()))


def load():
    reps = {}
    for f in sorted(OUT.glob('*.json')):
        if f.name == 'summary.json':
            continue
        r = json.loads(f.read_text())
        if is_designer(r):
            reps[f.stem] = r
    return reps


def main():
    table = derive(load())
    text = json.dumps(table, indent=1) + '\n'
    if '--check' in sys.argv:
        ok = DEST.exists() and DEST.read_text() == text
        print('castability_proven.json', 'up to date' if ok else 'STALE: rerun proven_floors.py')
        return 0 if ok else 1
    DEST.write_text(text)
    print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
