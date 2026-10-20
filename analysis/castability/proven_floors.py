"""Turn the calibration reports of the production-proven designer files into engine/castability_proven.json.

Founder rule #23: a check that FAILs a proven file is a wrong check. For every graded feature class this takes
the most extreme value any designer file reaches (each report's 'extremes', measured by castability.analyse
independently of the floors) and the file it comes from. The reports of out/ (raw files) and of out_repaired/
(calibrate.py --repaired: the same files after engine/repair.py, as the pipeline sees them) both count: the
repaired mesh of a proven file is the same proven metal. castability.py then fails only beyond those values
by PROVEN_MARGIN (thickness, gap, feeder count).

After writing the table it re-grades every committed report against it (castability.regrade), so no report
carries a verdict from an older table.

usage: uv run python analysis/castability/proven_floors.py [--check]
  --check: exit 1 if the committed JSON or any report differs from what the reports give (run by the self-check)"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTS = (HERE / 'out',)   # out_repaired/ verifies the floors, it does not define them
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
            if '_area.' in k:   # reports from before area was dropped from grading (castability.grade_patch)
                continue
            if mode(k) == 'max':
                better = k not in best or v > best[k]['value']
            else:
                better = k not in best or v < best[k]['value']
            if better:
                best[k] = {'value': v, 'file': name}
    return dict(sorted(best.items()))


def load():
    reps = {}
    for out in OUTS:
        tag = '' if out.name == 'out' else ' (repaired)'
        for f in sorted(out.glob('*.json')):
            if f.name == 'summary.json':
                continue
            r = json.loads(f.read_text())
            if is_designer(r):
                reps[f.stem + tag] = r
    return reps


def regrade_all(table):
    """Re-grade every committed report (out/, out_repaired/, out_<K>k/) against `table`; returns the files whose
    verdicts or reasons change. Extremes are measured independently of the floors, so this never changes the table."""
    sys.path.insert(0, str(HERE.parents[1] / 'engine'))
    import castability as C
    C.PROVEN = table
    changed = {}
    for out in sorted(HERE.glob('out*')):
        for f in sorted(out.glob('*.json')):
            if f.name == 'summary.json':
                continue
            text = f.read_text()
            new = json.dumps(C.regrade(json.loads(text)), indent=1, default=C._json_default)
            if json.loads(new) != json.loads(text):
                changed[f] = new
    return changed


def main():
    table = derive(load())
    text = json.dumps(table, indent=1) + '\n'
    changed = regrade_all(table)
    if '--check' in sys.argv:
        ok = DEST.exists() and DEST.read_text() == text
        print('castability_proven.json', 'up to date' if ok else 'STALE: rerun proven_floors.py')
        if changed:
            print('reports graded against an older table:', ', '.join(f'{f.parent.name}/{f.name}' for f in changed))
        return 0 if ok and not changed else 1
    DEST.write_text(text)
    for f, new in changed.items():
        f.write_text(new)
        print('regraded', f'{f.parent.name}/{f.name}')
    print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
