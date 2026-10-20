"""Phase 3 reveal + score: the four blind ring jobs vs the sealed designer targets (PLAN.md Phase 3 exit).

usage: uv run python tools/score_phase3.py phase3/jobs --out phase3/score
Run ONLY after all four jobs (H1, H2, H3, H6) exist and their vision judgments are recorded
(analysis/phase3/judgments.json + key.json): .github/workflows/job.yml stage `score` enforces both.

Exit criteria, per design:
- ID exact:   the delivered STL's ID (shank.measure_id) is the ordered ID within ±0.05 mm
- castable:   engine/castability.py verdict pass (warn counts, with its reasons listed) on the delivered STL
- weight:     within ±20 % of the designer's file. The job is ordered blind at US 7, so the delivered weight is
              corrected to the designer's own ID by the delivered band's bottom cross-section A:
              ΔV = A × π × (ID_designer − ID_ordered) (the band lengthens with the bore; the head does not). 18k.
- design:     the automated design judge: the recorded vision rubric (photo vs delivered renders) combined with
              the geometry features (delivered vs target) by judge.judge_design_match; MATCH on ≥ 3/4
Also: Chamfer / F-score after alignment (shape only, scale matched), as in Phase 0.
"""
import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'analysis' / 'phase3'))
import judge as J  # noqa: E402
import score_phase0 as S0  # noqa: E402

RINGS = ('H1', 'H2', 'H3', 'H6')
GOLD_18K = 15.5  # g/cm3, the density every module uses for 18k yellow
ID_TOL, WEIGHT_TOL = 0.05, 0.20


def volume(mesh):
    """Union volume (mm³) by engine/castability.py's repair-lite + manifold3d union, the same path for the designer
    file (often several overlapping shells, CONVENTIONS §7) and ours; sprues/supports are not removed."""
    import castability
    rep, _ = castability.analyse(np.asarray(mesh.triangles, np.float64))
    return float(rep['checks']['weight']['volume_mm3'])


def bottom_section_mm2(mesh):
    """Area of the band's cross-section at the bottom of the ring (plane x = 0, z < 0; canonical frame: finger
    axis Y, head +Z, as every job delivers)."""
    sec = mesh.section(plane_origin=[0, 0, 0], plane_normal=[1, 0, 0])
    if sec is None:
        return 0.0
    planar, T = sec.to_planar()
    centre_z = np.asarray([trimesh.transformations.transform_points(np.c_[p.centroid.x, p.centroid.y, 0.0], T)[0, 2]
                           for p in planar.polygons_full])
    return float(sum(p.area for p, z in zip(planar.polygons_full, centre_z) if z < 0))


def score_one(h, job_dir, vision):
    import shank
    rep = json.loads((job_dir / 'job_report.json').read_text())
    ours = trimesh.load(job_dir / rep['output']['files']['stl'], force='mesh')
    target = S0.load_target(S0.TARGET[h])
    ordered = rep['order']['target_id_mm']
    id_ours, id_target = float(shank.measure_id(ours)), float(shank.measure_id(target))
    v_ours, v_target = volume(ours), volume(target)
    a_bottom = bottom_section_mm2(ours)
    v_sized = v_ours + a_bottom * np.pi * (id_target - id_ours)
    cast = next(s for s in rep['steps'] if s['step'] == 'castability')
    cast_v = cast['verdict'] if cast['status'] == 'ok' else 'not run'
    g = J.compare_features(J.geometry_features(ours), J.geometry_features(target))
    design = J.judge_design_match(vision['judgment'] if vision else None, g)
    a = trimesh.sample.sample_surface(ours, S0.N, seed=0)[0]
    b = trimesh.sample.sample_surface(target, S0.N, seed=0)[0]
    a = (a - a.mean(0)) * (np.linalg.norm(np.ptp(b, 0)) / np.linalg.norm(np.ptp(a, 0))) + b.mean(0)
    moved, _ = S0.align(a, b)
    shape = S0.score(moved, b)
    w = lambda v: round(v * GOLD_18K / 1000, 2)  # noqa: E731
    ratio = v_sized / v_target
    return {
        'id': h, 'status': rep['status'],
        'id_ordered_mm': round(ordered, 3), 'id_delivered_mm': round(id_ours, 3),
        'id_error_mm': round(id_ours - ordered, 3), 'id_exact': abs(id_ours - ordered) <= ID_TOL,
        'id_designer_mm': round(id_target, 3),
        'castability': cast_v, 'castable': cast_v in ('pass', 'warn'),
        'castability_reasons': {k: v.get('reasons') for k, v in (cast['report'].get('checks') or {}).items()
                                if isinstance(v, dict) and v.get('verdict') != 'pass'} if cast['status'] == 'ok' else None,
        'band_bottom_section_mm2': round(a_bottom, 3),
        'weight_g_18k_delivered': w(v_ours), 'weight_g_18k_at_designer_id': w(v_sized),
        'weight_g_18k_designer': w(v_target), 'weight_ratio': round(ratio, 3),
        'weight_ok': abs(ratio - 1) <= WEIGHT_TOL,
        'design_verdict': design.verdict, 'design_match': design.verdict == J.MATCH,
        'vision': {k: v for k, v in vision.items() if k != 'judgment'} if vision else None,
        'geometry': asdict(g), **shape,
    }


def table(rows):
    out = ['| id | ID ordered → delivered (designer) | castability | 18k g: ours at designer ID / designer (ratio) '
           '| vision | geometry | design | chamfer mm | F@0.5 |', '|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        out.append(f"| {r['id']} | {r['id_ordered_mm']} → {r['id_delivered_mm']} ({r['id_designer_mm']}) "
                   f"{'✅' if r['id_exact'] else '❌'} | {r['castability']} {'✅' if r['castable'] else '❌'} | "
                   f"{r['weight_g_18k_at_designer_id']} / {r['weight_g_18k_designer']} ({r['weight_ratio']}) "
                   f"{'✅' if r['weight_ok'] else '❌'} | {(r['vision'] or {}).get('verdict')} | "
                   f"{r['geometry']['verdict']} | {r['design_verdict']} {'✅' if r['design_match'] else '❌'} | "
                   f"{r['chamfer_mm']} | {r['f@0.5']} |")
    n = len(rows)
    tot = {k: sum(r[k] for r in rows) for k in ('id_exact', 'castable', 'weight_ok', 'design_match')}
    out.append('')
    out.append(f"**Exit:** ID exact {tot['id_exact']}/{n} · castable {tot['castable']}/{n} · weight ±20 % "
               f"{tot['weight_ok']}/{n} · design MATCH {tot['design_match']}/{n} (needs ≥ 3) → "
               f"{'PASS' if tot['id_exact'] == n and tot['castable'] == n and tot['weight_ok'] == n and tot['design_match'] >= 3 else 'NOT MET'}")
    return '\n'.join(out), tot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('jobs')
    ap.add_argument('--out', default='phase3/score')
    ap.add_argument('--only')
    ap.add_argument('--judged', default=str(ROOT / 'analysis' / 'phase3'),
                    help='folder with the recorded judgments.json + key.json of THESE jobs (a re-run has its own)')
    a = ap.parse_args()
    jobs = Path(a.jobs)
    missing = [h for h in RINGS if not (jobs / h / 'job_report.json').exists()]
    if missing:
        sys.exit(f'blind protocol: jobs missing for {missing}')
    import judge_phase3
    judged = Path(a.judged)
    vis = judge_phase3.verdicts(judged / 'key.json', str(judged / 'judgments.json'))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for h in RINGS:
        if a.only and h not in a.only.split(','):
            continue
        r = score_one(h, jobs / h, vis.get(h))
        rows.append(r)
        print(json.dumps(r, default=str), flush=True)
    md, tot = table(rows)
    (out / 'phase3_scores.json').write_text(json.dumps({'rows': rows, 'totals': tot}, indent=1, default=str))
    (out / 'PHASE3_TABLE.md').write_text(md + '\n')
    print(md)


if __name__ == '__main__':
    main()
