"""The LAUNCH GATE (founder ledger #50, analysis/LAUNCH_GATE.md): launch only on zero failures.

    part A  the stratified hard benchmark, analysis/benchmark/benchmark.yaml (49 designs)
    part B  a fresh never-seen complex set of >= 15 designs, analysis/launch_gate/fresh_set.yaml (after the freeze)
    part C  the engine vs the designer's own file on every photo with a designer STL, at high-jewelry house level
            (ledger #54, tools/launch_gate_c.py): no axis worse, house bar, blind A/B, house reference

Every design runs as a customer job: photo gate → engine/retry.guarded_job (base ladder + escalation) on its CACHED
Tripo mesh, max 0 Tripo calls, 0 credits. Outcome per design:
    pass            delivered: every engine/verify.py check passed on the delivered files
    declined_photo  the photo gate declined the photo (listed, not an engine failure; a gate bug if unjustified)
    escalated       the engine could not verify it, even after the escalation   → FAILURE
    not_runnable    no cached mesh / photo / reading for it                      → FAILURE (never a skip)
    crashed         the runner itself crashed                                    → FAILURE
The gate passes only when both parts have zero failures (and part B has its >= 15 designs).

usage (run by .github/workflows/launch-gate.yml):
    uv run python tools/launch_gate.py plan   --out gate/plan.json              # prints the runnable ids (matrix)
    uv run python tools/launch_gate.py fetch  --id CB01 --dir gate/in/CB01      # cached mesh + photo (gh)
    uv run python tools/launch_gate.py run    --id CB01 --dir gate/in/CB01 --out gate/out/CB01 [--vision recorded]
    uv run python tools/launch_gate.py report --plan gate/plan.json --results gate/out --out gate/report

part C (tools/launch_gate_c.py):
    uv run python tools/launch_gate.py c-plan     --out gate/c_plan.json            # prints the runnable pair ids
    uv run python tools/launch_gate.py c-fetch    --id rg154 --dir gate/c_in/rg154
    uv run python tools/launch_gate.py c-designer --dir gate/designer               # training designer STLs only
    uv run python tools/launch_gate.py c-run      --id rg154 --dir gate/c_in/rg154 --designer gate/designer --out gate/c_out/rg154
    uv run python tools/launch_gate.py c-score    --id H1 --engine gate/c_out/H1 --designer-stl T.stl --out gate/c_scored/H1
    uv run python tools/launch_gate.py c-house    --dir gate/house                  # reference images (run time only)
    uv run python tools/launch_gate.py c-report   --plan gate/c_plan.json --results gate/c_out --out gate/c_report

Never downloads holdout targets: `fetch` and `c-fetch` refuse any asset whose name contains "target"; `c-score` runs
only in the phase0 `score-c` stage, after the engine side of every holdout is on the release.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
BENCHMARK = ROOT / 'analysis' / 'benchmark' / 'benchmark.yaml'
SOURCES = ROOT / 'analysis' / 'launch_gate' / 'sources.yaml'
FRESH = ROOT / 'analysis' / 'launch_gate' / 'fresh_set.yaml'
READINGS = {'understanding': ROOT / 'analysis' / 'understanding' / 'readings.json',
            'bench': ROOT / 'analysis' / 'bench_complex' / 'readings.json'}
FAILURES = ('escalated', 'not_runnable', 'crashed', 'render_pending')  # render_pending: final_render=False
RING_SIZE = {'us': 7}           # the benchmark order: US 7, 18k, recommended weight (the most common order)
KARAT, WEIGHT = 18, 'recommended'
MIN_FRESH = 15
MAX_SECONDS = 270 * 60          # per design: no new attempt after 4.5 h (the runner's limit is 6 h)


def _yaml(p):
    return yaml.safe_load(Path(p).read_text())


def piece_of(blocks) -> str:
    return next((b.split('.', 1)[1] for b in blocks if b.startswith('piece.')), 'other')


def plan() -> dict:
    """Every gate design with its part, its blocks and whether a cached mesh exists for it."""
    src = _yaml(SOURCES)['sources']
    fresh = _yaml(FRESH)
    rows = []
    for d in _yaml(BENCHMARK)['designs']:
        s = src.get(d['id'])
        rows.append({'id': d['id'], 'part': 'A', 'group': d['source'], 'desc': d.get('desc'), 'blocks': d['blocks'],
                     'piece': piece_of(d['blocks']), 'source': s,
                     'runnable': s is not None,
                     'reason': None if s else f"no cached Tripo mesh (benchmark status: {d.get('status')})"})
    for d in fresh.get('designs') or []:
        s = {k: d[k] for k in ('glb', 'photo', 'reading') if k in d} | {'release': fresh.get('release'),
                                                                           'judgment': 'none'}
        rows.append({'id': d['id'], 'part': 'B', 'group': 'fresh', 'desc': d.get('desc'),
                     'blocks': d.get('blocks', []), 'piece': d.get('piece') or piece_of(d.get('blocks', [])),
                     'source': s, 'runnable': bool(d.get('glb')), 'reason': None if d.get('glb') else 'no mesh'})
    return {'designs': rows, 'fresh': {'min': fresh.get('min_designs', MIN_FRESH), 'n': len(fresh.get('designs') or []),
                                       'frozen_at': fresh.get('frozen_at')}}


def runnable_ids(pl: dict, only: str = '') -> list[str]:
    """The design matrix: every runnable design, or for a partial re-run (RUN's `only:` line, e.g. after a fix
    for some designs, #209) the runnable ones among `only`. A name that is not a runnable design is an error."""
    ids = [d['id'] for d in pl['designs'] if d['runnable']]
    want = [w for w in only.replace(',', ' ').split() if w]
    if not want:
        return ids
    bad = [w for w in want if w not in ids]
    if bad:
        raise SystemExit(f'not runnable gate designs: {bad}')
    return [i for i in ids if i in want]


def fetch(design_id: str, dest: Path) -> list[Path]:
    """The cached mesh and its uploaded photo from the release (gh CLI, GH_TOKEN). Targets are refused."""
    s = _yaml(SOURCES)['sources'].get(design_id)
    if s is None:
        raise SystemExit(f'{design_id}: not runnable (no source)')
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    for name in (s['glb'], s['photo']):
        if 'target' in name.lower():
            raise SystemExit(f'{name}: the launch gate never downloads holdout targets')
        subprocess.run(['gh', 'release', 'download', s['release'], '-p', name, '-D', str(dest), '--clobber'],
                       check=True)
        out.append(dest / name)
    return out


def readings_for(design_id: str, kind: str) -> dict:
    """{design_id: {'spec': ...}} for understand.RecordedProvider."""
    data = json.loads(READINGS[kind].read_text())
    data = data.get('readings', data)
    rec = data[design_id]
    return {design_id: {'spec': rec.get('design_spec', rec.get('spec', rec))}}


def judgments_for(design_id: str, kind: str) -> dict | None:
    """The design's recorded judgment of its Tripo form, plus any judgment of a form the escalation rebuilt
    ('<id>+<region>', analysis/launch_gate/judgments.json, #146): verify replays one only on an attempt that rebuilt
    those regions (verify.judgment_key)."""
    base = _base_judgment(design_id, kind)
    if base is None:
        return None
    j = json.loads((ROOT / 'analysis' / 'launch_gate' / 'judgments.json').read_text())
    j = j.get('judgments', j)
    return base | {k: v for k, v in j.items() if k.startswith(design_id + '+')}


def _base_judgment(design_id: str, kind: str) -> dict | None:
    if kind == 'bench':
        j = json.loads((ROOT / 'analysis' / 'bench_complex' / 'judgments.json').read_text())
        j = j.get('judgments', j)
        return {design_id: j[design_id]} if design_id in j else None
    if kind == 'gate':  # the gate-meshes designs (tools/gate_generate.py, #177)
        j = json.loads((ROOT / 'analysis' / 'launch_gate' / 'judgments.json').read_text())
        j = j.get('judgments', j)
        return {design_id: j[design_id]} if design_id in j else None
    if kind == 'phase0b':
        key = json.loads((ROOT / 'analysis' / 'phase0b' / 'judge_key.json').read_text())
        j = json.loads((ROOT / 'analysis' / 'phase0b' / 'judgments.json').read_text())
        j = j.get('judgments', j)
        hit = next((j[e['id']] for e in key if e['variant'] == 'pre-autofix' and e['holdout'] == design_id), None)
        return {design_id: hit} if hit is not None else None
    return None


def detail_reading_for(design_id: str) -> dict | None:
    """The design's recorded fine-detail reading (analysis/fine_detail/readings.json, #76) when it is marked for the
    job ("job": true: its rebuild was judged better than the AI's form, CB13); else None and the job keeps the
    AI's own fine detail."""
    import fine_detail
    rd = fine_detail.recorded_reading(design_id)
    return rd if rd and rd.get('job') else None


def pick_stone(spec, karat=KARAT) -> str:
    """The recommended stone type for the design (stone_policy.options_for, the first option), as the web app
    pre-selects it; cz when the design has no stones or the policy cannot read it."""
    try:
        import job as J
        import stone_policy as S
        rec, _ = J.step_recommend(spec, RING_SIZE, J.karat_key(karat))
        opts = S.options_for(J.policy_input(spec, rec, J.karat_key(karat)))
        return opts[0]['stone_type'] if opts else 'cz'
    except Exception:  # the job itself reports the real problem
        return 'cz'


def run(design_id: str, src_dir: Path, out_dir: Path, vision_mode: str = 'recorded', guarded=None,
        job_kwargs: dict | None = None) -> dict:
    """One gate design through the whole guarded job on its cached mesh (0 Tripo calls). job_kwargs go to run_job
    (e.g. {'cad': True}: the full-CAD path, #334; tools/launch_gate_local.py --cad)."""
    import judge
    import retry
    import understand as U
    p = next((d for d in plan()['designs'] if d['id'] == design_id), None)
    if p is None:
        raise SystemExit(f'{design_id}: not in the gate')
    out_dir.mkdir(parents=True, exist_ok=True)
    res = {'id': design_id, 'part': p['part'], 'piece': p['piece'], 'blocks': p['blocks']}
    # written first: if the process is killed (memory, time), the report still shows this design as crashed
    (out_dir / 'result.json').write_text(json.dumps(res | {
        'outcome': 'crashed', 'status': 'crashed', 'failing': [],
        'reason': 'the run was killed before it finished (memory or time)'}, indent=1))
    t0 = time.time()
    try:
        s = p['source'] or {}
        glb, photo = src_dir / s['glb'], src_dir / s['photo']
        if not (glb.exists() and photo.exists()):
            raise FileNotFoundError(f'cached mesh or photo missing in {src_dir}')
        reader = U.RecordedProvider(readings_for(design_id, s['reading']))
        if vision_mode == 'anthropic':
            vision, vsrc = judge.AnthropicVisionProvider(), 'live'
        else:
            j = judgments_for(design_id, s.get('judgment', 'none'))
            vision = judge.RecordedVisionProvider({'judgments': j}) if j else None
            vsrc = f"recorded ({s.get('judgment')}: the Tripo form)" if j else 'none (design_match cannot verify)'
        stone = pick_stone(reader.read(None, key=design_id))
        rep = (guarded or retry.guarded_job)(
            photo, RING_SIZE, KARAT, WEIGHT, stone, out_dir / 'job', glb=glb, vision=vision, vision_key=design_id,
            max_tripo_calls=0, escalation_tripo_calls=0, max_seconds=MAX_SECONDS, record_regression=True,
            spec_key=design_id, detail_reading=detail_reading_for(design_id),
            understand_provider=reader, design=design_id, blocks=p['blocks'], **(job_kwargs or {}))
        status = rep['status']
        res.update(outcome={'delivered': 'pass', 'declined': 'declined_photo',
                            'render_pending': 'render_pending'}.get(status, 'escalated'),
                   status=status, failing=rep.get('failing', []), stone_type=stone, vision=vsrc,
                   attempts=len([a for a in rep.get('attempts', []) if a.get('status') not in ('unavailable', 'skipped')]),
                   escalation=[a['strategy'] for a in rep.get('attempts', []) if a.get('phase') == 'escalation'
                               and a.get('status') != 'unavailable'],
                   first_failing=next((a['verify']['failing'] for a in rep.get('attempts', []) if a.get('verify')),
                                      []),
                   requests=rep.get('requests'), follow_up=rep.get('follow_up'),
                   regression_item=rep.get('regression_item'), reasons=rep.get('reasons', {}),
                   stopped=rep.get('stopped'), job_kwargs=job_kwargs or None, pending=rep.get('pending'),
                   cad=attempt_construction(out_dir / 'job'))
    except FileNotFoundError as e:
        res.update(outcome='not_runnable', status='not_runnable', failing=[], reason=str(e))
    except Exception as e:  # the runner crashed: a failure of the gate run, recorded as such
        res.update(outcome='crashed', status='crashed', failing=[f'{type(e).__name__}: {e}'[:300]])
    res['seconds'] = round(time.time() - t0, 1)
    (out_dir / 'result.json').write_text(json.dumps(res, indent=1, default=str))
    return res


def attempt_construction(job_dir: Path) -> list[dict]:
    """Per attempt of a guarded job: how the piece was built (full_cad | mesh), why the CAD path stopped
    (cad_escalation: the failed cad_* step and its report, e.g. a PlanGap) and the photo-vs-CAD compare steps
    (status + sheet; a 'stub' is a sheet waiting for its judge)."""
    out = []
    for f in sorted(Path(job_dir).glob('attempts/*/job_report.json')):
        try:
            r = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        cmp = [{'step': s['step'], 'status': s.get('status'), 'verdict': s.get('verdict'),
                'sheet': (s.get('report') or {}).get('sheet') if isinstance(s.get('report'), dict) else None,
                'report': s.get('report') if not isinstance(s.get('report'), dict) else
                (s['report'].get('stub') or s['report'].get('judge'))}
               for s in r.get('steps', []) if str(s.get('step', '')).startswith('compare_')]
        out.append({'attempt': f.parent.name, 'construction': r.get('construction'),
                    'cad_escalation': r.get('cad_escalation'), 'error': r.get('error'), 'compare': cmp})
    return out


def report(pl: dict, results_dir: Path, out: Path) -> dict:
    """Aggregate → launch_gate.json, LAUNCH_GATE_REPORT.md, issues.json (one follow-up per failing block)."""
    out.mkdir(parents=True, exist_ok=True)
    got = {}
    for f in Path(results_dir).glob('*/result.json'):
        r = json.loads(f.read_text())
        got[r['id']] = r
    rows = []
    for d in pl['designs']:
        r = got.get(d['id'])
        if r is None and d['runnable']:  # the design job died before writing its result (e.g. the runner was lost)
            r = {'id': d['id'], 'part': d['part'], 'piece': d['piece'], 'blocks': d['blocks'],
                 'outcome': 'crashed', 'status': 'crashed', 'failing': [],
                 'reason': 'no result: the design job died (runner lost, out of memory or time)'}
        elif r is None:
            r = {'id': d['id'], 'part': d['part'], 'piece': d['piece'], 'blocks': d['blocks'],
                 'outcome': 'not_runnable', 'status': 'not_runnable', 'failing': [], 'reason': d['reason']}
        rows.append(r | {'group': d['group'], 'desc': d.get('desc')})
    parts = {}
    for part in ('A', 'B'):
        rs = [r for r in rows if r['part'] == part]
        c = {k: sum(r['outcome'] == k for r in rs) for k in ('pass', 'declined_photo', *FAILURES)}
        fails = sum(c[k] for k in FAILURES)
        ok = fails == 0 and (part == 'A' and len(rs) > 0 or part == 'B' and len(rs) >= pl['fresh']['min'])
        parts[part] = {'designs': len(rs), **c, 'failures': fails, 'passed': ok}
    parts['B']['assembled'] = f"{pl['fresh']['n']}/{pl['fresh']['min']}"
    blocks = {}
    for r in rows:
        if r['outcome'] in FAILURES:
            for b in r['blocks']:
                blocks.setdefault(b, []).append(r['id'])
    verdict = 'PASS' if parts['A']['passed'] and parts['B']['passed'] else 'FAIL'
    res = {'verdict': verdict, 'parts': parts, 'failing_blocks': dict(sorted(blocks.items(), key=lambda kv: -len(kv[1]))),
           'results': rows, 'engine_sha': os.environ.get('GITHUB_SHA'),
           'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    (out / 'launch_gate.json').write_text(json.dumps(res, indent=1, default=str))
    (out / 'LAUNCH_GATE_REPORT.md').write_text(markdown(res))
    (out / 'issues.json').write_text(json.dumps(issues(res), indent=1))
    return res


def markdown(res: dict) -> str:
    a, b = res['parts']['A'], res['parts']['B']
    L = [f"# Launch gate: **{res['verdict']}**", '',
         f"Engine `{res.get('engine_sha') or 'local'}`, {res['at']}. Rule: zero failures on part A and on part B "
         "(analysis/LAUNCH_GATE.md). Cached meshes only, 0 Tripo credits.", '',
         '| Part | Designs | Pass | Declined photo | Escalated | Not runnable | Crashed | Failures | Part verdict |',
         '|---|---|---|---|---|---|---|---|---|',
         f"| A: stratified hard benchmark | {a['designs']} | {a['pass']} | {a['declined_photo']} | {a['escalated']} | "
         f"{a['not_runnable']} | {a['crashed']} | **{a['failures']}** | {'PASS' if a['passed'] else 'FAIL'} |",
         f"| B: fresh never-seen set ({b['assembled']} assembled) | {b['designs']} | {b['pass']} | "
         f"{b['declined_photo']} | {b['escalated']} | {b['not_runnable']} | {b['crashed']} | **{b['failures']}** | "
         f"{'PASS' if b['passed'] else 'FAIL'} |", '']
    if b['designs'] < MIN_FRESH:
        L += [f"Part B fails until the fresh set is assembled after the engine freeze ({b['assembled']}).", '']
    L += ['## Failing building blocks', '', '| Block | Failing designs |', '|---|---|']
    L += [f"| `{k}` | {len(v)}: {', '.join(v)} |" for k, v in res['failing_blocks'].items()] or ['| — | — |']
    L += ['', '## Per design', '',
          '| Design | Part | Group | Piece | Outcome | First failing | Final failing | Escalation run | Stone | Judge | s |',
          '|---|---|---|---|---|---|---|---|---|---|---|']
    for r in res['results']:
        L.append(f"| {r['id']} | {r['part']} | {r['group']} | {r['piece']} | {r['outcome']} | "
                 f"{', '.join(r.get('first_failing') or []) or '—'} | "
                 f"{', '.join(r.get('failing') or []) or (r.get('reason') or '—')} | "
                 f"{', '.join(r.get('escalation') or []) or '—'} | {r.get('stone_type') or '—'} | "
                 f"{r.get('vision') or '—'} | {r.get('seconds') or '—'} |")
    return '\n'.join(L) + '\n'


def issues(res: dict) -> list[dict]:
    """One `follow-up` issue per building block that failed on a design that RAN (escalated or crashed), plus one
    for the designs that have no cached mesh yet (stable titles: the workflow skips an open duplicate)."""
    out = []
    ran_fail = {r['id'] for r in res['results'] if r['outcome'] in ('escalated', 'crashed')}
    missing = [r for r in res['results'] if r['outcome'] == 'not_runnable']
    if missing:
        out.append({'title': 'launch gate: benchmark designs without a cached Tripo mesh',
                    'labels': ['follow-up', 'launch-gate'],
                    'body': (f"{len(missing)} gate designs cannot run, so the gate counts them as failures "
                             "(analysis/LAUNCH_GATE.md): "
                             + ', '.join(r['id'] for r in missing)
                             + ".\n\nGenerate each once through the Tripo cache (analysis/BENCHMARK_POLICY.md "
                             "§2 budget; `bench` workflow) and add it to analysis/launch_gate/sources.yaml. "
                             "Part B (the fresh set) is assembled only after the engine freeze.")})
    for block, ids in res['failing_blocks'].items():
        ids = [i for i in ids if i in ran_fail]
        if not ids:
            continue
        rs = [r for r in res['results'] if r['id'] in ids]
        lines = '\n'.join(f"- {r['id']} ({r.get('desc')}): {r['outcome']}; "
                          f"{', '.join(r.get('failing') or []) or r.get('reason') or ''}" for r in rs)
        out.append({'title': f'launch gate: building block {block} fails',
                    'labels': ['follow-up', 'launch-gate'],
                    'body': (f"The launch gate (analysis/LAUNCH_GATE.md, ledger #50) has {len(ids)} failing "
                             f"design(s) that use `{block}` on engine `{res.get('engine_sha') or 'local'}`:\n\n"
                             f"{lines}\n\nRelease `launch-gate`: launch_gate.json, LAUNCH_GATE_REPORT.md. The gate "
                             "needs zero failures; fix the block until every design that uses it is delivered.")})
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='The launch gate (ledger #50).')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('plan')
    p.add_argument('--out', required=True)
    p.add_argument('--only', default='', help='a partial re-run: these ids only (space or comma separated)')
    f = sub.add_parser('fetch')
    f.add_argument('--id', required=True)
    f.add_argument('--dir', required=True)
    r = sub.add_parser('run')
    r.add_argument('--id', required=True)
    r.add_argument('--dir', required=True)
    r.add_argument('--out', required=True)
    r.add_argument('--vision', choices=('recorded', 'anthropic'), default='recorded')
    g = sub.add_parser('report')
    g.add_argument('--plan', required=True)
    g.add_argument('--results', required=True)
    g.add_argument('--out', required=True)
    cp = sub.add_parser('c-plan')
    cp.add_argument('--out', required=True)
    cp.add_argument('--kind', choices=('training', 'holdout', 'all'), default='all')
    cf = sub.add_parser('c-fetch')
    cf.add_argument('--id', required=True)
    cf.add_argument('--dir', required=True)
    cd = sub.add_parser('c-designer')
    cd.add_argument('--dir', required=True)
    cr = sub.add_parser('c-run')
    cr.add_argument('--id', required=True)
    cr.add_argument('--dir', required=True)
    cr.add_argument('--designer')
    cr.add_argument('--out', required=True)
    cr.add_argument('--vision', choices=('recorded', 'anthropic'), default='recorded')
    cs = sub.add_parser('c-score')
    cs.add_argument('--id', required=True)
    cs.add_argument('--engine', required=True)
    cs.add_argument('--designer-stl', required=True)
    cs.add_argument('--out', required=True)
    ch = sub.add_parser('c-house')
    ch.add_argument('--dir', required=True)
    cg = sub.add_parser('c-report')
    cg.add_argument('--plan', required=True)
    cg.add_argument('--results', required=True)
    cg.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    if a.cmd.startswith('c-'):
        return main_c(a)
    if a.cmd == 'plan':
        pl = plan()
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(pl, indent=1))
        print(json.dumps(runnable_ids(pl, a.only)))
    elif a.cmd == 'fetch':
        print(fetch(a.id, Path(a.dir)))
    elif a.cmd == 'run':
        res = run(a.id, Path(a.dir), Path(a.out), a.vision)
        print(json.dumps({k: res.get(k) for k in ('id', 'outcome', 'failing', 'attempts', 'seconds')}))
    else:
        res = report(json.loads(Path(a.plan).read_text()), Path(a.results), Path(a.out))
        print((Path(a.out) / 'LAUNCH_GATE_REPORT.md').read_text())
        return 0 if res['verdict'] == 'PASS' else 1
    return 0


def main_c(a) -> int:
    """Part C subcommands (tools/launch_gate_c.py)."""
    import launch_gate_c as C
    if a.cmd == 'c-plan':
        pl = C.plan()
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(pl, indent=1))
        print(json.dumps([r['id'] for r in pl['pairs'] if r['runnable'] and a.kind in ('all', r['kind'])]))
    elif a.cmd == 'c-fetch':
        print(C.fetch(a.id, Path(a.dir)))
    elif a.cmd == 'c-designer':
        print(json.dumps(C.fetch_designer(Path(a.dir))))
    elif a.cmd == 'c-run':
        res = C.run(a.id, Path(a.dir), Path(a.designer) if a.designer else None, Path(a.out), a.vision)
        print(json.dumps({k: res.get(k) for k in ('id', 'outcome', 'reason', 'seconds')}))
    elif a.cmd == 'c-house':
        rows = C.house_images(Path(a.dir))
        print(json.dumps([{k: r.get(k) for k in ('house', 'name', 'file', 'error')} for r in rows], indent=1))
    elif a.cmd == 'c-score':
        res = C.score_holdout(a.id, Path(a.engine), Path(a.designer_stl), Path(a.out))
        print(json.dumps({k: res.get(k) for k in ('id', 'outcome', 'reason')}))
    else:
        res = C.report(json.loads(Path(a.plan).read_text()), Path(a.results), Path(a.out))
        print((Path(a.out) / 'PART_C_REPORT.md').read_text())
        return 0 if res['verdict'] == 'PASS' else 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
