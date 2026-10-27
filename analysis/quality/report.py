"""The calibration table of the quality gate (analysis/QUALITY_GATE.md) from analysis/quality/calibration.jsonl.

Rows are re-graded with the gate's current rules from what each row stored (castability verdict and sub-floor walls,
house_level failures, the polish numbers), so a rule change does not need the hours-long sweep again:

    gauges   castability FAIL, or a sub-floor wall in quality.WALL_GATE_CLASSES
    surface  a house_level failure, or the polish bar (quality.polish_check on the stored noise_um / plain_frac)

    uv run python -P analysis/quality/report.py analysis/quality/calibration.jsonl [--dedupe]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
from cad import quality as Q  # noqa: E402

# the same file shipped twice in training-data-v1 (byte-identical): counted once
DUPLICATES = {'1 (154) (1).stl': '1 (154).stl'}


def regrade(r):
    c = r['castability']
    walls = [w for w in (c.get('sub_floor_walls') or []) if w.get('class') in Q.WALL_GATE_CLASSES]
    gauges = c['verdict'] != 'fail' and not walls
    pol = Q.polish_check(None, {'noise_um': r['polish'].get('noise_um'), 'plain_frac': r['polish'].get('plain_frac')})
    surface = not r.get('house_failing') and pol['pass']
    failing = [k for k, ok in (('gauges', gauges), ('surface', surface)) if not ok]
    why = []
    if not gauges:
        why.append(f"castability {c['verdict']}: {c.get('reason') or ', '.join(c.get('failing') or [])}"
                   if c['verdict'] == 'fail' else f"shank wall {walls[0]['thickness_mm']} mm")
    if r.get('house_failing'):
        why.append('; '.join(r['house_failing']))
    if not pol['pass']:
        why.append(f"wobble {pol['noise_um']} um > {pol['bar_um']} (plain {100 * pol['plain_frac']:.0f} %)")
    return failing, why, pol


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    rows = [json.loads(x) for x in open(a[0])]
    dedupe = '--dedupe' in a
    out = ['| Set | File | State | Faces | Castability | Wobble µm (plain %) | Bar | Verdict | Why | Gate s |',
           '|---|---|---|---|---|---|---|---|---|---|']
    tally = {}
    for r in sorted(rows, key=lambda r: (r['kind'], r['file'], r.get('state') or '')):
        if dedupe and r['kind'] == 'designer' and r['file'] in DUPLICATES:
            continue
        if 'error' in r:
            out.append(f"| {r['kind']} | {r['file']} | {r.get('state') or ''} | | | | | ERROR | {r['error'][:80]} | |")
            continue
        failing, why, pol = regrade(r)
        key = (r['kind'], r.get('state') or 'as shipped')
        t = tally.setdefault(key, [0, 0])
        t[0 if failing else 1] += 1
        secs = (r.get('gate_seconds') or {}).get('total')
        out.append(f"| {r['kind']} | {r['file']} | {r.get('state') or 'as shipped'} | {r['faces']:,} | "
                   f"{r['castability']['verdict']} | {pol['noise_um']} ({100 * pol['plain_frac']:.0f}) | "
                   f"{pol.get('bar_um', 'n/a')} | {'FAIL' if failing else 'pass'} | {'; '.join(why)} | "
                   f"{secs if secs is not None else ''} |")
    print('\n'.join(out))
    print()
    for (kind, state), (fail, ok) in sorted(tally.items()):
        print(f'- {kind} ({state}): {ok} pass, {fail} fail of {ok + fail}')
    # #194's wall gate, had it been gated: the designer files it would reject, per class
    walls = {}
    for r in rows:
        if r['kind'] != 'designer' or 'error' in r or (dedupe and r['file'] in DUPLICATES):
            continue
        for w in r['castability'].get('sub_floor_walls') or []:
            walls.setdefault(w['class'], {}).setdefault(r['file'], []).append(w['thickness_mm'])
    for c, files in sorted(walls.items()):
        print(f"- wall gate on {c}: would reject {len(files)} designer files: "
              + ', '.join(f'{f} (min {min(v)} mm)' for f, v in sorted(files.items())))


if __name__ == '__main__':
    main()
