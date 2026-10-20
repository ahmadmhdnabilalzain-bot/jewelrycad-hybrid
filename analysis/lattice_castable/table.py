"""Markdown tables for analysis/LATTICE_CASTABLE.md from the run.py results.

usage: uv run python analysis/lattice_castable/table.py <bench out dir> <training out dir>
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import judge as J  # noqa: E402

BENCH = ['CB11', 'H7', 'CB02', 'CB18', 'CB03', 'CB09']
TRAIN = ['takim6r', '5_7', 'takim6', '011']


def peaks(c):
    p = sorted(c.get('wire_peaks', []), key=lambda x: -x['area_frac'])[:3]
    return ', '.join(f"{x['gauge']:.2f} ({x['area_frac']:.0%})" for x in sorted(p, key=lambda x: x['gauge']))


def cast_cell(a):
    th = a['thin_area_mm2'] or {}
    return (f"**{a['verdict'].upper()}** (thickness {a['checks']['thickness']}, flow {a['checks']['flow']}); "
            f"p5 {a['thickness_mm']['p5']:.2f}; < 0.18: {th.get('below_fail', 0):.2f} mm²; "
            f"feeders {a['hot_feeders']}")


def verdict(rec, key):
    if key not in rec.data:
        return '–'
    j = rec.judge([], None, key=key)
    return f"{J.rubric_verdict(j).upper()} ({j.weighted:.2f})"


def main(bench, train):
    jb = J.RecordedVisionProvider(str(ROOT / 'analysis' / 'bench_complex' / 'judgments.json'))
    jl = J.RecordedVisionProvider(str(ROOT / 'analysis' / 'lattice_castable' / 'judgments.json'))
    print('| Piece | Castability before | Castability after | Wire peaks before → after (mm, share) | Bodies / genus | '
          '18k g | Judge before → after |')
    print('|---|---|---|---|---|---|---|')
    for k in BENCH:
        p = bench / f'{k}.json'
        if not p.exists():
            continue
        r = json.loads(p.read_text())
        b, a = r['before'], r['after']
        print(f"| {k} | {cast_cell(b)} | {cast_cell(a)} | {peaks(r['census_before'])} → {peaks(r['census_after'])} | "
              f"{b['bodies']}/{b['genus']} → {a['bodies']}/{a['genus']} | {b['grams_18k']} → {a['grams_18k']} | "
              f"{verdict(jb, k)} → {verdict(jl, k)} |")
    print()
    print('| Designer file (12 mm crop) | Designer | Thinned 0.08/side | Restored | Wire peaks designer / thinned / '
          'restored | Volume mm³ d / t / r | Idempotence (vol. added) |')
    print('|---|---|---|---|---|---|---|')
    for k in TRAIN:
        p = train / f'{k}.json'
        if not p.exists():
            continue
        r = json.loads(p.read_text())
        d, t, s = r['designer'], r['thinned'], r['restored']
        print(f"| {k} | {cast_cell(d)} | {cast_cell(t)} | {cast_cell(s)} | {peaks(r['census_designer'])} / "
              f"{peaks(r['census_thinned'])} / {peaks(r['census_restored'])} | {d['volume_mm3']} / {t['volume_mm3']} / "
              f"{s['volume_mm3']} | {r['idempotence']['volume_added_pct']} % |")


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
