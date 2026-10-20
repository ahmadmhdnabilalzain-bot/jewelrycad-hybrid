"""Issue #34 acceptance: the karat warnings never change a verdict on the proven designer files.

usage: uv run python analysis/castability/karat_check.py [22]
Compares out/<file>.json (the calibration run, no karat) with out_<K>k/<file>.json (calibrate.py --karat K) and
prints a markdown table: verdict before/after and the SOFT_KARAT warnings per file (recomputed from the stored
measurements). Exit 1 if any verdict moved."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'engine'))
from castability import karat_warnings  # noqa: E402


def main(k='22'):
    base, alt = HERE / 'out', HERE / f'out_{k}k'
    rows, moved = [], []
    for f in sorted(alt.glob('*.json')):
        b = base / f.name
        if not b.exists() or f.name == 'summary.json':
            continue
        r0, r1 = json.loads(b.read_text()), json.loads(f.read_text())
        # recomputed from the stored measurements, so the table follows the current karat.py rules
        w = karat_warnings(r1, int(k)) if 'checks' in r1 and 'thickness' in r1['checks'] else []
        soft = '; '.join(f"{x['part']} {x['measured_mm']:.2f} < {x['karat_minimum_mm']:.2f}" for x in w
                         if x['code'] == 'SOFT_KARAT')
        same = r0['verdict'] == r1['verdict']
        if not same:
            moved.append(f.stem)
        rows.append(f"| {f.stem} | {r0['verdict'].upper()} | {r1['verdict'].upper()} | {'yes' if same else '**NO**'} "
                    f"| {soft or '-'} |")
    print(f'| File | Verdict | Verdict at {k}k | Same | SOFT_KARAT at {k}k (measured < {k}k minimum, mm) |')
    print('|---|---|---|---|---|')
    print('\n'.join(rows))
    n_soft = sum('<' in r for r in rows)
    print(f'\n{len(rows)} files, {len(moved)} verdicts moved, {n_soft} files with SOFT_KARAT warnings')
    return 1 if moved else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
