"""Markdown tables for analysis/OPEN_SHANKS.md from analysis/open_shanks/results/*.json.
usage: uv run python analysis/open_shanks/table.py"""
import json
from pathlib import Path

RES = Path(__file__).resolve().parent / 'results'
ORDER = ['B190', 'B193', 'R46_shank', 'R46_assembled', 'CB01', 'CB02', 'CB03', 'CB09', 'CB21',
         'synth_bypass', 'synth_coil', 'synth_between', 'synth_open', 'synth_split', 'synth_double', 'synth_cuff']


def f(x, d=3):
    return '–' if x is None else (f'{x:+.{d}f}' if isinstance(x, float) and d == 4 else f'{x:.{d}f}')


def main():
    rows = [json.loads((RES / f'{n}.json').read_text()) for n in ORDER if (RES / f'{n}.json').exists()]
    print('| piece | family | input size (mm) | rigid sectors (deg from the head) | gap kept (mm) | '
          'castability in |')
    print('|---|---|---|---|---|---|')
    for r in rows:
        sec = ', '.join(f'{a:.0f}+{w:.0f}' for a, w in r['sectors']) or 'none'
        print(f"| {r['piece']} | {r['family']} | {r['id_mm']:.3f}{' (US %.2f)' % r['us'] if r.get('us') else ''} | "
              f"{sec} | {f(r['gap_mm'], 2)} | {r['cast_in']['verdict'].upper()} |")
    print()
    print('| piece | size | target | measured | error | rigid max dev | relief (mm) | gap before → after | bodies | '
          'watertight | castability out | s |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|')
    worst, n, ok = 0.0, 0, 0
    for r in rows:
        for s in r['sizes']:
            if 'error' in s:
                print(f"| {r['piece']} | {s['size']} | {s['target']:.3f} | ERROR | {s['error'][:80]} |||||||")
                n += 1
                continue
            n += 1
            worst = max(worst, abs(s['err']))
            good = (abs(s['err']) <= 0.05 and (s['rigid_err_mm'] or 0) < 1e-9 and s['bodies_after'] <= s['bodies_before']
                    and s['manifold_out'])
            ok += good
            dr = (s['target'] - r['id_mm']) / 2
            rel = max((L - dr for L in s['lifts'] if L is not None), default=None)
            gap = ('–' if s['gap_before'] is None else f"{s['gap_before']:.3f} → {s['gap_after']:.3f}")
            print(f"| {r['piece']} | {s['size']} | {s['target']:.3f} | {s['measured']:.4f} | {s['err']:+.4f} | "
                  f"{s['rigid_err_mm']:.0e} ({s['rigid_vertices']} v) | {f(rel, 2)} | {gap} | {s['bodies_before']}→{s['bodies_after']} | "
                  f"{'yes' if s['manifold_out'] else 'no'} | {s['cast_out']['verdict'].upper()} | {s['seconds']:.0f} |")
    print(f'\n{ok}/{n} resizes meet ID ±0.05, rigid sectors exact, no new body, watertight; worst |error| {worst:.4f} mm')


if __name__ == '__main__':
    main()
