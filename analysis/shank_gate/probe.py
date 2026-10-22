"""Shank gate probe (#138, #139): one gate design on its CACHED mesh (0 Tripo calls).

1. The launch gate's attempt 0 (tools/launch_gate.run with one attempt, no escalation), with every geometry step's
   mesh kept (JOB_KEEP_WORK=1) and the peak memory sampled: where the time and the memory go.
2. The shank on the mesh the shank step received (work/symmetry.stl): engine/job.step_shank at US 5/7/9/12, each
   timed, with the ID error, the solid bodies, every arm's gauge (shank.arm_gauge) and the profile symmetry.
Writes <out>/probe.json and prints it.

    uv run python analysis/shank_gate/probe.py --id CB09 --dir gate/in/CB09 --out gate/probe/CB09
"""
import argparse
import json
import os
import resource
import sys
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]
os.environ['JOB_KEEP_WORK'] = '1'

SIZES = (5, 7, 9, 12)


def rss_gb():
    try:
        for line in open('/proc/self/status'):
            if line.startswith('VmRSS:'):
                return int(line.split()[1]) / 1e6
    except OSError:
        pass
    return 0.0


def sampler(stop, peak):
    while not stop.is_set():
        peak[0] = max(peak[0], rss_gb())
        stop.wait(2.0)


def shank_numbers(S, mesh):
    hole = S.find_finger_hole(mesh)
    g = S.arm_gauge(mesh, hole)
    try:
        bodies = len(S.solid_bodies(mesh))
    except ValueError as e:  # not a manifold shell: the count is unknown, say why
        bodies = str(e)[:120]
    return dict(id_mm=round(hole.id_mm, 4), bodies=bodies, watertight=bool(mesh.is_watertight),
                arm_min_w=g['min_w'], arm_min_t=g['min_t'], arm_median_w=g['median_w'], arm_median_t=g['median_t'],
                strands=g['strands'], symmetry=S.profile_symmetry(mesh, hole))


def sector_numbers(S, mesh):
    """Why detect_sectors finds what it finds: the median section T, the threshold, the bottom T (+-30 deg of the
    bottom, the reference detect_head uses) and the share of bins over the threshold."""
    import numpy as np
    hole = S.find_finger_hole(mesh)
    prof = S.shank_profile(mesh, hole)
    t, c = prof['t'], prof['centers']
    tb = float(np.nanmedian(t))
    bottom = float(np.nanmedian(t[np.abs(c) > 150])) if np.isfinite(t[np.abs(c) > 150]).any() else None
    thr = max(1.5 * tb, tb + 0.8)
    sectors, _ = S.detect_sectors(mesh, hole, prof)
    return dict(t_median=round(tb, 3), t_bottom=None if bottom is None else round(bottom, 3), thr=round(thr, 3),
                over_thr_deg=float((np.nan_to_num(t, nan=-1) > thr).sum() * prof['bin_deg']),
                empty_deg=float(prof['empty'].sum() * prof['bin_deg']), sectors=sectors,
                head_deg=[round(x, 1) for x in S.detect_head(mesh, hole)[:3]])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--id', required=True)
    ap.add_argument('--dir', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--skip-job', action='store_true')
    ap.add_argument('--profile', action='store_true', help='cProfile step_shank at US 7 and 12 (top 25 by cumulative time)')
    a = ap.parse_args()
    import launch_gate as G
    import retry
    import shank as S
    import trimesh
    a.out.mkdir(parents=True, exist_ok=True)
    res = {'id': a.id}
    stop, peak = threading.Event(), [0.0]
    threading.Thread(target=sampler, args=(stop, peak), daemon=True).start()
    t0 = time.time()
    if not a.skip_job:
        def one(*args, **kw):
            kw.update(max_attempts=1, escalate=False, record_regression=False)
            return retry.guarded_job(*args, **kw)
        try:
            r = G.run(a.id, a.dir, a.out, guarded=one)
            res['gate_attempt0'] = {k: r.get(k) for k in ('outcome', 'failing', 'reasons', 'seconds')}
        except Exception as e:
            res['gate_attempt0'] = {'error': f'{type(e).__name__}: {e}'[:600]}
        res['job_seconds'] = round(time.time() - t0, 1)
        res['job_peak_rss_gb'] = round(peak[0], 2)
        rep = next(iter(sorted((a.out / 'job' / 'attempts').glob('*/job_report.json'))), None)
        if rep is not None:
            jr = json.loads(rep.read_text())
            res['steps'] = [(s.get('step'), s.get('status'), s.get('verdict'), s.get('seconds')) for s in jr.get('steps', [])]
            res['job_error'] = jr.get('error')
            res['shank_step'] = next((s.get('report') for s in jr.get('steps', []) if s.get('step') == 'shank'), None)
        att = a.out / 'job' / 'job_report.json'
        if att.exists():
            g = json.loads(att.read_text())
            res['verify'] = [(x.get('strategy'), x.get('status'), (x.get('verify') or {}).get('checks'))
                             for x in g.get('attempts', [])]
    work = next(iter(sorted((a.out / 'job').rglob('work/repair.stl'))), None)
    if work is None:
        res['probe'] = 'no work/repair.stl: the job stopped before the shank steps'
    else:
        import job as J
        import understand as U
        repaired = trimesh.load(work, force='mesh')
        src = G._yaml(G.SOURCES)['sources'][a.id]
        spec = U.RecordedProvider(G.readings_for(a.id, src['reading'])).read(None, key=a.id)
        res['shank_style'] = getattr(spec.shank, 'style', None) if spec.shank is not None else None
        res['shank_open'] = getattr(spec.shank, 'open', None) if spec.shank is not None else None
        try:
            (pre, mask), _ = J.step_preprocess(a.dir / src['photo'], a.out / 'pre')
        except Exception as e:  # the hidden-shank completion needs it (CB08); everything else runs without
            pre = mask = None
            res['preprocess'] = f'{type(e).__name__}: {e}'[:300]
        res['sizes'] = {}
        for us in SIZES:
            # the job's own order per size: canonicalise (scale to the order, or the nominal size for split /
            # bypass figures) -> symmetry -> shank (fit_section, then resize_shank / resize_ring)
            target = S.ring_size_to_id(us=us)
            t, peak[0] = time.time(), rss_gb()
            row = {'target_mm': round(target, 4)}
            try:
                rec, _ = J.step_recommend(spec, {'us': us}, '18k')
                m, crep = J.step_canonicalise(repaired.copy(), target, spec, pre, mask)
                row['canonicalise'] = {k: crep.get(k) for k in ('scale', 'id_after_scale_mm', 'scale_policy',
                                                                'rigid_sectors')}
                if us == 7:
                    row['input'] = shank_numbers(S, m) | {'faces': len(m.faces)}
                try:
                    row['sectors_canonical'] = sector_numbers(S, m)
                except Exception as e:
                    row['sectors_canonical'] = f'{type(e).__name__}: {e}'[:200]
                try:
                    m = J.step_symmetry(m, spec)[0] or m
                except Exception as e:
                    row['symmetry_step'] = f'{type(e).__name__}: {e}'[:200]
                t1 = time.time()
                if a.profile and us in (7, 12):
                    import cProfile
                    import io
                    import pstats
                    pr = cProfile.Profile()
                    out, rep = pr.runcall(J.step_shank, m, target, rec, 'fit', spec)
                    buf = io.StringIO()
                    pstats.Stats(pr, stream=buf).sort_stats('cumtime').print_stats(25)
                    print(f'[profile] {a.id} US{us} step_shank\n' + buf.getvalue(), flush=True)
                else:
                    out, rep = J.step_shank(m, target, rec, 'fit', spec)
                row['shank_seconds'] = round(time.time() - t1, 1)
                row.update({k: rep.get(k) for k in ('mode', 'family', 'id_before_mm', 'id_measured_mm', 'id_error_mm',
                                                    'verdict', 'resize', 'sectors', 'lifts_mm', 'lift_mm',
                                                    'head_deg', 'kt_min', 'kw_min')})
                row.update(shank_numbers(S, out))
                if abs(rep.get('id_before_mm', target) - target) > 0.05 and rep.get('family'):
                    # the follow-up fix: fit_section measures heights from the mesh's own bore, not target / 2
                    fit0 = J.fit_section
                    J.fit_section = lambda mm, rc, tid, **kw: fit0(mm, rc, S.measure_id(mm), **kw)
                    try:
                        o2, r2 = J.step_shank(m, target, rec, 'fit', spec)
                        row['fit_at_bore'] = {k: r2.get(k) for k in ('id_error_mm', 'sectors', 'lifts_mm', 'kt_min',
                                                                     'family', 'verdict')} | shank_numbers(S, o2)
                    finally:
                        J.fit_section = fit0
            except Exception as e:
                row['error'] = f'{type(e).__name__}: {e}'[:400]
                row['trace'] = traceback.format_exc()[-1500:]
            row['seconds'] = round(time.time() - t, 1)
            row['peak_rss_gb'] = round(peak[0], 2)
            res['sizes'][f'US{us}'] = row
            print(f"[probe] {a.id} US{us}: {json.dumps(row, default=str)[:900]}", flush=True)
    stop.set()
    res['max_rss_kernel_gb'] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2)
    (a.out / 'probe.json').write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str)[:20000])


if __name__ == '__main__':
    main()
