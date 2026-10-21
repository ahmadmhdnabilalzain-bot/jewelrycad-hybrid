"""Tables for analysis/FINISH_RESULTS.md (#197) from analysis/finish/calibration.jsonl, analysis/finish/verify/*.json
and the symmetry calibration (analysis/symmetry/calibration.json, tripo.json).

    uv run python analysis/finish/report.py > analysis/finish/tables.md
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import numpy as np  # noqa: E402

import finish_surface as FM  # noqa: E402

HERE = ROOT / 'analysis' / 'finish'
SYM_SCORE = 0.95   # a designer file counts as symmetric by design when its mirror plane scores this and matches 1.0


def rows():
    p = HERE / 'calibration.jsonl'
    out = [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []
    return [r for r in out if 'error' not in r], [r for r in out if 'error' in r]


def flat(r):
    return {'noise_um': r['noise']['noise_um'], 'edge_radius_mm': r['edges']['edge_radius_mm'],
            'cv_size': r['repeated']['cv_size'], 'cv_spacing': r['repeated']['cv_spacing']}


def symmetry_rows():
    d = json.loads((ROOT / 'analysis/symmetry/calibration.json').read_text())
    t = json.loads((ROOT / 'analysis/symmetry/tripo.json').read_text())
    out = []
    for x in d:   # rings (the left/right plane through the finger axis, as the job measures them)
        if not x['ring']:
            continue
        p = x['planes']['x']
        if p['score'] >= SYM_SCORE and p['match'] >= 0.999:
            out.append(('designer', x['file'], p['rms_mm']))
    for x in t:
        if x.get('reading') == 'mirror':
            p = x['planes'].get('x') if x.get('ring') else max(x['planes'].values(), key=lambda q: q['score'])
            out.append(('tripo', x['file'], p['rms_mm']))
    return out


def stats(v):
    v = [x for x in v if x is not None]
    if not v:
        return 'n/a'
    return f"{min(v):.3g} / {np.median(v):.3g} / {np.percentile(v, 90):.3g} / {max(v):.3g} (n={len(v)})"


def calibration_md():
    ok, bad = rows()
    lines = ['## Calibration: designer STLs vs raw Tripo GLBs', '',
             '| Metric | House bound | Designer min / median / p90 / max | Raw Tripo min / median / p90 / max |',
             '|---|---|---|---|']
    des = [flat(r) for r in ok if r['kind'] == 'designer']
    tri = [flat(r) for r in ok if r['kind'] == 'tripo']
    for k in ('noise_um', 'edge_radius_mm', 'cv_size', 'cv_spacing'):
        lines.append(f"| `{k}` | ≤ {FM.HOUSE[k]} | {stats([d[k] for d in des])} | {stats([t[k] for t in tri])} |")
    sym = symmetry_rows()
    lines.append(f"| `symmetry_rms_mm` (symmetric designs) | ≤ {FM.HOUSE['symmetry_rms_mm']} | "
                 f"{stats([s[2] for s in sym if s[0] == 'designer'])} | {stats([s[2] for s in sym if s[0] == 'tripo'])} |")
    lines += ['', '### Per file', '', '| Kind | File | noise µm | edge radius mm | beads/scales n | cv size | cv spacing | House level |',
              '|---|---|---|---|---|---|---|---|']
    for r in sorted(ok, key=lambda r: (r['kind'], r['file'])):
        f = flat(r)
        g = FM.grade({'noise': r['noise'], 'edges': r['edges'], 'repeated': r['repeated'], 'symmetric': None,
                      'symmetry': {'symmetry_rms_mm': None}})
        n = max(r['repeated']['beads']['n'], r['repeated']['scales']['n'])
        fails = [k for k, v in g.items() if v == 'fail']
        lines.append(f"| {r['kind']} | {r['file'][:60]} | {f['noise_um']} | {f['edge_radius_mm']} | {n} | {f['cv_size']} | "
                     f"{f['cv_spacing']} | {'yes' if g['house_level'] else 'no (' + ', '.join(fails) + ')'} |")
    if bad:
        lines += ['', 'Not measured: ' + '; '.join(f"{r['file']} ({r['error'][:80]})" for r in bad)]
    des_ok = sum(FM.grade({'noise': r['noise'], 'edges': r['edges'], 'repeated': r['repeated'], 'symmetric': None,
                           'symmetry': {'symmetry_rms_mm': None}})['house_level'] for r in ok if r['kind'] == 'designer')
    tri_fail = sum(not FM.grade({'noise': r['noise'], 'edges': r['edges'], 'repeated': r['repeated'], 'symmetric': None,
                                 'symmetry': {'symmetry_rms_mm': None}})['house_level'] for r in ok if r['kind'] == 'tripo')
    lines += ['', f"**Designer files at house level: {des_ok}/{len(des)}. Raw Tripo GLBs failing: {tri_fail}/{len(tri)}.**"]
    return '\n'.join(lines)


def gate_md():
    """The launch gate's own finish metrics (engine/finish_metrics.py, #196), as finish.apply reports them."""
    lines = ['| Piece | surface noise µm (bar 20) | normal jitter ° (bar 4.5) | edge crispness (↑) | bead size cv | gate house bar before → after |',
             '|---|---|---|---|---|---|']
    for p in sorted((HERE / 'verify').glob('*.json')):
        r = json.loads(p.read_text())
        g = r['finish'].get('gate_metrics') or {}
        if not g:
            continue
        b, a = g['before']['metrics'], g['after']['metrics']
        hb, ha = g['before']['house_level'], g['after']['house_level']
        f = lambda k: f"{b.get(k)} → {a.get(k)}"
        lines.append(f"| {r['name']} | {f('surface_noise_um')} | {f('normal_jitter_deg')} | {f('edge_crispness')} | "
                     f"{f('repeated_size_cv')} | {'pass' if hb['passed'] else 'fail (' + ', '.join(hb['failing']) + ')'} → "
                     f"{'pass' if ha['passed'] else 'fail (' + ', '.join(ha['failing']) + ')'} |")
    return '\n'.join(lines)


def judgments_md():
    import judge as J
    d = json.loads((HERE / 'judgments.json').read_text())['judgments']
    lines = ['| Piece | Vision rubric before | after | Weighted before → after |', '|---|---|---|---|']
    for n in ('CB05', 'mermaid', 'panther', 'dragon'):
        b, a = J.parse_judgment(d[f'{n}:before']), J.parse_judgment(d[f'{n}:after'])
        lines.append(f"| {n} | {J.rubric_verdict(b).upper()} | {J.rubric_verdict(a).upper()} | {b.weighted:.2f} → {a.weighted:.2f} |")
    return '\n'.join(lines)


def verify_md():
    lines = ['## Verification on the cached Tripo meshes (0 credits)', '',
             '| Piece | noise µm before → after | edge radius mm | cv size | cv spacing | symmetry rms mm | House level | '
             'Castability before → after | Thinnest wall p1 | Volume | Geometry (finished vs input) | Photo silhouette IoU |',
             '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for p in sorted((HERE / 'verify').glob('*.json')):
        r = json.loads(p.read_text())
        f = r['finish']
        b, a = FM.flat(f['before']), FM.flat(f['after'])
        b['symmetry_rms_mm'] = f['before']['symmetry']['symmetry_rms_mm']
        a['symmetry_rms_mm'] = f['after']['symmetry']['symmetry_rms_mm']
        c = f.get('castability') or {}
        g = r['judge']['geometry_finished_vs_input']
        ga = FM.grade(f['after']) if f.get('after') else {}
        lines.append(
            f"| {r['name']} | {b['noise_um']} → {a['noise_um']} | {b['edge_radius_mm']} → {a['edge_radius_mm']} | "
            f"{b['cv_size']} → {a['cv_size']} | {b['cv_spacing']} → {a['cv_spacing']} | "
            f"{b['symmetry_rms_mm']} → {a['symmetry_rms_mm']}{' (graded)' if r['spec']['symmetry'] == 'mirror' else ''} | "
            f"{'yes' if ga.get('house_level') else 'no'} | {c.get('before')} → {c.get('after')}"
            f"{'' if c.get('not_worse', True) else ' (' + '; '.join(c.get('why', [])) + ')'} | "
            f"{c.get('p1_before')} → {c.get('p1_after')} | {f.get('volume_change')} | {g['verdict']} ({g['score']}) | "
            f"{r['judge']['silhouette_iou_before']} → {r['judge']['silhouette_iou_after']} |")
    return '\n'.join(lines)


if __name__ == '__main__':
    print(calibration_md())
    print()
    print(verify_md())
    print()
    print(judgments_md())
    print()
    print(gate_md())
