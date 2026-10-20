"""Unit detection audit (issue #89): engine/units.py on every training STL, against the old extent-only rule.

usage: uv run python tools/units_audit.py <dir with STLs> [--out analysis/units]
Writes report.md and results.json: per file the extent, the mean wall 2V/A (file units), the old and the new decision.
Training data only (release training-data-v1); never the blind holdout.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import units  # noqa: E402
from castability import read_triangles  # noqa: E402


def audit(root):
    rows = []
    for p in sorted(Path(root).rglob('*')):
        if p.suffix.lower() not in ('.stl', '.obj') or '__MACOSX' in p.parts:
            continue
        try:
            t = read_triangles(p)
        except Exception as e:  # noqa: BLE001
            rows.append({'file': str(p.relative_to(root)), 'error': repr(e)[:120]})
            continue
        f = units.features(t)
        s, why = units.detect(t)
        rows.append({'file': str(p.relative_to(root)), 'faces': len(t), **{k: round(v, 5) for k, v in f.items()},
                     'old': 10.0 if f['extent'] < units.CM_MAX_EXTENT else 1.0, 'new': s, 'why': why})
    return rows


def report(rows):
    ok = [r for r in rows if 'error' not in r]
    changed = [r for r in ok if r['old'] != r['new']]
    cm = [r for r in ok if r['new'] == 10.0]
    mm = [r for r in ok if r['new'] == 1.0]
    sub8_mm = [r for r in mm if r['extent'] < units.CM_MAX_EXTENT]
    L = ['# Unit detection audit (engine/units.py, issue #89)', '',
         f'{len(ok)} meshes read ({len(rows) - len(ok)} unreadable). Read as cm: {len(cm)}. '
         f'Decisions changed from the old extent-only rule: {len(changed)}.', '',
         f'Mean walls (file units): cm files {min([r["wall"] for r in cm], default=0):.4f}–'
         f'{max([r["wall"] for r in cm], default=0):.4f}; mm files {min([r["wall"] for r in mm], default=0):.4f}–'
         f'{max([r["wall"] for r in mm], default=0):.4f}. Files under {units.CM_MAX_EXTENT:g} read as mm: {len(sub8_mm)}. '
         f'Limit WALL_CM_MAX = {units.WALL_CM_MAX:g}.', '',
         '| file | faces | extent | wall 2V/A | old | new | reason |', '|---|---|---|---|---|---|---|']
    for r in sorted(ok, key=lambda r: r['extent']):
        L.append(f"| {r['file']} | {r['faces']} | {r['extent']:.4g} | {r['wall']:.4g} | ×{r['old']:g} | ×{r['new']:g} "
                 f"| {r['why']} |")
    for r in rows:
        if 'error' in r:
            L.append(f"| {r['file']} | – | – | – | – | – | unreadable: {r['error']} |")
    return '\n'.join(L) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('--out', default='analysis/units')
    a = ap.parse_args()
    rows = audit(a.root)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'results.json').write_text(json.dumps(rows, indent=1))
    md = report(rows)
    (out / 'report.md').write_text(md)
    print(md)


if __name__ == '__main__':
    main()
