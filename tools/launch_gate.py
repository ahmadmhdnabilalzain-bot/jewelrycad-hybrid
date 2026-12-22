"""The LAUNCH GATE (founder ledger #50, analysis/LAUNCH_GATE.md): launch only on zero failures.

    part A  the stratified hard benchmark, analysis/benchmark/benchmark.yaml (49 designs)
    part B  a fresh never-seen complex set of >= 15 designs, analysis/launch_gate/fresh_set.yaml (after the freeze)
    part C  the engine vs the designer's own file on every photo with a designer STL, at high-jewelry house level
            (ledger #54, tools/launch_gate_c.py): no axis worse, house bar, blind A/B, house reference

Every design runs as a customer job: photo gate → engine/retry.guarded_job (base ladder + escalation) on its CACHED
Tripo mesh, max 0 Tripo calls, 0 credits. The outcome words, the one-hour limit and the identity of a run are in
tools/gate_rules.py. Only `pass` is a pass (delivered inside the limit, and the delivered files pass again when they
are opened from disk); a declined photo counts as a failure unless a reviewer listed it in justified_declines.yaml.

The verdict is PASS (zero failures in both parts, nothing missing), FAIL (at least one failure) or INCOMPLETE:
nothing failed, but the run cannot decide a launch, because it is partial, ran on uncommitted code, used a recorded
reading or judgment, or the fresh set is not ready. The report lists the reasons.

usage (run by .github/workflows/launch-gate.yml):
    uv run python tools/launch_gate.py plan   --out gate/plan.json [--only CB01,rg154]   # prints the runnable ids
    uv run python tools/launch_gate.py fetch  --id CB01 --dir gate/in/CB01      # cached mesh + photo (gh)
    uv run python tools/launch_gate.py run    --id CB01 --dir gate/in/CB01 --out gate/out/CB01 --nonce <plan's>
                                              [--vision anthropic] [--reading anthropic] [--mesh-path]
    uv run python tools/launch_gate.py report --plan gate/plan.json --results gate/out --out gate/report
    uv run python tools/launch_gate.py final  --run <run id>   # the launch decision, A + B + C, read from the
                                              artifacts of that workflow run (tools/gate_workflow.py)

part C (tools/launch_gate_c.py):
    uv run python tools/launch_gate.py c-plan     --out gate/c_plan.json            # prints the runnable pair ids
    uv run python tools/launch_gate.py c-fetch    --id rg154 --dir gate/c_in/rg154
    uv run python tools/launch_gate.py c-designer --dir gate/designer               # training designer STLs only
    uv run python tools/launch_gate.py c-run      --id rg154 --dir gate/c_in/rg154 --designer gate/designer --out gate/c_out/rg154
    uv run python tools/launch_gate.py c-score    --id H1 --engine gate/c_out/H1 --designer-stl T.stl --out gate/c_scored/H1
    uv run python tools/launch_gate.py c-house    --dir gate/house                  # reference images (run time only)
    uv run python tools/launch_gate.py c-report   --plan gate/c_plan.json --results gate/c_out --judgments gate/judged --out gate/c_report

Never downloads holdout targets: `fetch` and `c-fetch` refuse any asset whose name contains "target"; `c-score` runs
only in the workflow's c_score job, after the engine side of every pair is finished.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
import gate_rules as GR  # noqa: E402
from gate_rules import Outcome, Verdict  # noqa: E402

BENCHMARK = ROOT / 'analysis' / 'benchmark' / 'benchmark.yaml'
SOURCES = ROOT / 'analysis' / 'launch_gate' / 'sources.yaml'
FRESH = ROOT / 'analysis' / 'launch_gate' / 'fresh_set.yaml'
PAIRS = ROOT / 'analysis' / 'launch_gate' / 'part_c' / 'pairs.yaml'
KNOWN_INPUTS = ROOT / 'analysis' / 'launch_gate' / 'known_inputs.json'  # tools/known_inputs.py
JUSTIFIED_DECLINES = ROOT / 'analysis' / 'launch_gate' / 'justified_declines.yaml'
READINGS = {'understanding': ROOT / 'analysis' / 'understanding' / 'readings.json',
            'bench': ROOT / 'analysis' / 'bench_complex' / 'readings.json',
            'fresh': ROOT / 'analysis' / 'launch_gate' / 'fresh_readings.json'}
RING_SIZE = {'us': 7}           # the benchmark order: US 7, 18k, recommended weight (the most common order)
KARAT, WEIGHT = 18, 'recommended'
MIN_FRESH = 15                  # part B (LAUNCH_GATE.md §1): the set file can ask for more, never for fewer
JOB_FILES = ('result.json', 'job')  # what marks a folder as the output of an earlier `run`


class InputMissing(Exception):
    """The gate has no cached mesh, photo or recorded reading of the design."""


def _yaml(p):
    return yaml.safe_load(Path(p).read_text())


def piece_of(blocks) -> str:
    return next((b.split('.', 1)[1] for b in blocks if b.startswith('piece.')), 'other')


def known_input_hashes() -> set[str]:
    """Every photo and mesh that development has seen: the inputs of parts A and C, the original photos of the recorded
    readings, and every mesh and photo on a release, superseded ones too (tools/known_inputs.py)."""
    pairs = _yaml(PAIRS)
    rows = [*_yaml(SOURCES)['sources'].values(), *json.loads(READINGS['understanding'].read_text())['readings'].values(),
            *(p['mesh'] for p in [*pairs['pairs'].values(), *pairs['holdouts'].values()] if p['mesh'])]
    return {r[k] for r in rows for k in ('photo_sha256', 'glb_sha256') if k in r} | set(json.loads(KNOWN_INPUTS.read_text()))


def benchmark_problems(designs: list[dict]) -> list[str]:
    """Why the benchmark cannot decide part A, or cannot tell whether a fresh photo is new; [] when it can."""
    out = GR.set_problems('benchmark', [d['id'] for d in designs], GR.BENCHMARK_IDS)
    bare = [d['id'] for d in designs if not all(
        GR.is_sha256((d['source'] or {}).get(k)) for k in ('photo_sha256', 'glb_sha256'))]
    return out + ([f'no recorded photo and mesh sha256: {", ".join(bare)}'] if bare else [])


def fresh_problems(fresh: dict, benchmark_ids: set[str]) -> list[str]:
    """Why the fresh set cannot decide part B yet (LAUNCH_GATE.md §1); [] when it can."""
    designs = fresh.get('designs') or []
    need = max(MIN_FRESH, fresh.get('min_designs') or 0)
    out = []
    if len(designs) < need:
        out.append(f'{len(designs)} of {need} designs')
    unknown = [f"{d['id']} ({d.get('piece')})" for d in designs if d.get('piece') not in GR.PIECES]
    if unknown:
        out.append(f'unknown piece: {", ".join(unknown)}')
    untested = [p for p in GR.PIECES if p not in {d.get('piece') for d in designs}]
    if untested:
        out.append(f'no design of these pieces: {", ".join(untested)}')
    frozen = fresh.get('frozen_at')
    if not frozen:
        out.append('frozen_at is empty: the set is assembled only after the engine freeze')
    elif not GR.is_commit_id(frozen):
        out.append(f'frozen_at {frozen!r} is not a full 40-character commit id')
    elif not GR.is_ancestor(frozen):
        out.append(f'frozen_at {frozen} is not in the history of the tested commit')
    elif GR.engine_tree(frozen, GR.CODE_PATHS) != GR.engine_tree('HEAD', GR.CODE_PATHS):
        out.append(f'the engine changed after the freeze at {frozen}: the gate needs a new fresh set')
    ids = [d['id'] for d in designs]
    seen = sorted({i for i in ids if i in benchmark_ids or ids.count(i) > 1})
    if seen:
        out.append(f'ids already used: {", ".join(seen)}')
    known = known_input_hashes()
    for kind in ('photo_sha256', 'glb_sha256'):
        hashes = [d.get(kind) for d in designs]
        bad = [i for i, h in zip(ids, hashes) if not GR.is_sha256(h)]
        if bad:
            out.append(f'no {kind} of 64 hex digits: {", ".join(bad)}')
        reused = [i for i, h in zip(ids, hashes) if GR.is_sha256(h)
                  and (h in known or hashes.count(h) > 1)]
        if reused:
            out.append(f'{kind} already used: {", ".join(reused)}')
    return out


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
        s = {k: d[k] for k in ('glb', 'photo', 'reading', 'glb_sha256', 'photo_sha256', 'tripo_seconds') if k in d}
        s |= {'release': fresh.get('release'), 'judgment': 'none'}
        rows.append({'id': d['id'], 'part': 'B', 'group': 'fresh', 'desc': d.get('desc'),
                     'blocks': d.get('blocks', []), 'piece': d.get('piece') or piece_of(d.get('blocks', [])),
                     'source': s, 'runnable': bool(d.get('glb') and d.get('photo')),
                     'reason': None if d.get('glb') and d.get('photo') else 'no mesh or no photo on the release'})
    return {'designs': rows, 'only': [], 'incomplete': [f'part A: {x}' for x in benchmark_problems(
                [r for r in rows if r['part'] == 'A'])],
            'fresh': {'min': max(MIN_FRESH, fresh.get('min_designs') or 0), 'n': len(fresh.get('designs') or []),
                      'frozen_at': fresh.get('frozen_at'),
                      'problems': fresh_problems(fresh, {r['id'] for r in rows if r['part'] == 'A'})}}


def restrict(pl: dict, only: str, pairs=()) -> dict:
    """The plan of a partial run: the designs among `only`, whose names are gate designs or part C `pairs`. Its report
    can never say PASS (`only` is not empty)."""
    want = names(only)
    if not want:
        return pl
    bad = sorted(set(want) - set(runnable_ids(pl)) - set(pairs))
    if bad:
        raise SystemExit(f'not runnable in part A, B or C: {bad}')
    return pl | {'only': want, 'designs': [d for d in pl['designs'] if d['id'] in want]}


def development(pl: dict) -> dict:
    """The plan of a development run. It leaves part B out: a fresh set can be built once, and a run that can never say
    PASS must not use it up."""
    return pl | {'designs': [d for d in pl['designs'] if d['part'] != 'B'],
                 'incomplete': [*pl['incomplete'], 'development run: recorded judges, part B left for the launch run']}


def uses_fresh_set(pl: dict) -> bool:
    return any(d['part'] == 'B' and d['runnable'] for d in pl['designs'])


def names(only: str) -> list[str]:
    return only.replace(',', ' ').split()


def runnable_ids(pl: dict, only: str = '') -> list[str]:
    """The design matrix: every runnable design, or for a partial run the runnable ones among `only`. A name that is
    not a runnable design is an error."""
    ids = [d['id'] for d in pl['designs'] if d['runnable']]
    want = names(only)
    if not want:
        return ids
    bad = [w for w in want if w not in ids]
    if bad:
        raise SystemExit(f'not runnable gate designs: {bad}')
    return [i for i in ids if i in want]


def source_of(design_id: str) -> dict:
    """Where the plan says a design's cached mesh and photo are (part A: sources.yaml, part B: the fresh set)."""
    row = next((d for d in plan()['designs'] if d['id'] == design_id), None)
    if row is None or not row['runnable']:
        raise SystemExit(f"{design_id}: not runnable ({row['reason'] if row else 'not a gate design'})")
    return row['source']


def fetch(design_id: str, dest: Path) -> list[Path]:
    """The cached mesh and its uploaded photo from the release (gh CLI, GH_TOKEN). Targets are refused."""
    s = source_of(design_id)
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    for name in (s['glb'], s['photo']):
        if 'target' in name.lower():
            raise SystemExit(f'{name}: the launch gate never downloads holdout targets')
        subprocess.run(['gh', 'release', 'download', s['release'], '-p', name, '-D', str(dest), '--clobber'],
                       check=True)
        out.append(dest / name)
    wrong = GR.input_problem(s, dest)
    if wrong:
        raise SystemExit(f'{design_id}: {wrong}')
    return out


def readings_for(design_id: str, kind: str) -> dict:
    """{design_id: {'spec': ...}} for understand.RecordedProvider."""
    data = json.loads(READINGS[kind].read_text())
    data = data.get('readings', data)
    if design_id not in data:
        raise InputMissing(f'no recorded reading in {READINGS[kind].relative_to(ROOT)}')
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


class ReadOnce:
    """A live reader that asks once per design: the stone choice and the job use the same answer."""

    def __init__(self, provider, photo: Path):
        self._provider, self._photo, self._spec, self.name = provider, photo, None, provider.name

    def read(self, image=None, key=None):
        if self._spec is None:
            from PIL import Image
            self._spec = self._provider.read(image if image is not None else Image.open(self._photo), key=key)
        return self._spec

    def read_views(self, images, key=None, stage='views'):
        return self._provider.read_views(images, key=key, stage=stage)


def photo_reader(design_id: str, source: dict, photo: Path, mode: str):
    import understand as U
    if mode == 'anthropic':
        return ReadOnce(U.AnthropicProvider(), photo)
    return U.RecordedProvider(readings_for(design_id, source['reading']))


def design_judge(design_id: str, source: dict, mode: str):
    """(the design_match judge or None, the words for the report)."""
    import judge
    if mode == 'anthropic':
        return judge.AnthropicVisionProvider(), 'live'
    recorded = judgments_for(design_id, source.get('judgment', 'none'))
    if not recorded:
        return None, 'none (design_match cannot verify)'
    return judge.RecordedVisionProvider({'judgments': recorded}), f"recorded ({source.get('judgment')}: the Tripo form)"


def recheck_delivery(job_dir: Path) -> dict:
    """Open the delivered files again from disk and run the checks a factory depends on: castability, ring ID, weight, stones, one
    clean closed solid, a 3DM that opens with its metal in it. → {'problems': [...], 'stl', 'stl_sha256', ...}."""
    import render as R
    import verify as V
    d = Path(job_dir) / 'delivery'
    view = V.JobView(d)
    try:
        stl = view.stl_path()
    except V.Unverifiable as e:
        return {'problems': [f'delivery: {e}']}
    v = V.verify(d, checks=('castability', 'ring_id', 'watertight', 'weight', 'stone_seats'), rerun_castability=True, write=False)
    problems = [f'{c.name}: {c.reason}' for c in v.checks if not c.ok]
    models = sorted(d.glob('*.3dm'))
    if not models:
        problems.append('3dm: no file delivered')
    for f in models:
        try:
            metal, _ = R.load_3dm(f)
            if not len(metal.faces):
                problems.append(f'3dm: {f.name} has no metal')
        except Exception as e:  # any reader error means the factory cannot open the file either
            problems.append(f'3dm: {f.name} does not open ({type(e).__name__}: {e})'[:300])
    return {'problems': problems, 'stl': stl.name, 'stl_sha256': GR.file_sha256(stl),
            'models_sha256': {f.name: GR.file_sha256(f) for f in models}}


DELIVERED_AS = {'delivered': Outcome.PASS, 'declined': Outcome.DECLINED_PHOTO, 'render_pending': Outcome.RENDER_PENDING}


def run(design_id: str, src_dir: Path, out_dir: Path, vision_mode: str = 'recorded', guarded=None,
        job_kwargs: dict | None = None, *, nonce: str | None = None, reading_mode: str = 'recorded',
        recheck=recheck_delivery, new_attempt_seconds: float = GR.NEW_ATTEMPT_SECONDS) -> dict:
    """One gate design through the whole guarded job on its cached mesh (0 Tripo calls). job_kwargs go to run_job
    (e.g. {'cad': True}: the full-CAD path, #334). nonce: the run this result belongs to (gate_rules.RunIdentity)."""
    p = next((d for d in plan()['designs'] if d['id'] == design_id), None)
    if p is None:
        raise SystemExit(f'{design_id}: not in the gate')
    out_dir = GR.fresh_dir(Path(out_dir), JOB_FILES)
    kw, conditions = GR.job_conditions(vision_mode, reading_mode, job_kwargs or {})
    res = {'id': design_id, 'part': p['part'], 'piece': p['piece'], 'blocks': p['blocks'],
           'run': GR.identity(nonce).as_dict(), 'conditions': conditions}
    # written first: if the process is killed (memory, time), the report still shows this design as crashed
    GR.write_json(out_dir / 'result.json', res | {
        'outcome': Outcome.CRASHED, 'status': 'crashed', 'failing': [],
        'reason': 'the run was killed before it finished (memory or time)'})
    t0 = time.time()
    try:
        res |= _guarded_run(design_id, p, src_dir, out_dir, vision_mode, reading_mode, kw, guarded,
                            new_attempt_seconds)
        res['outcome'], res['times'] = GR.timed_outcome(res['outcome'], time.time() - t0,
                                                        p['source'].get('tripo_seconds'))
        if res['outcome'] in (Outcome.PASS, Outcome.OVER_TIME):
            res['delivery'] = recheck(out_dir / 'job')
            if res['delivery']['problems']:
                res.update(outcome=Outcome.BAD_DELIVERY, reason='; '.join(res['delivery']['problems']))
    except InputMissing as e:
        res.update(outcome=Outcome.NOT_RUNNABLE, status='not_runnable', failing=[], reason=str(e))
    except Exception as e:  # the runner crashed: a failure of the gate run, recorded as such
        res.update(outcome=Outcome.CRASHED, status='crashed', failing=[f'{type(e).__name__}: {e}'[:300]])
    res['seconds'] = round(time.time() - t0, 1)
    GR.write_json(out_dir / 'result.json', res)
    return res


def _guarded_run(design_id: str, row: dict, src_dir: Path, out_dir: Path, vision_mode: str, reading_mode: str,
                 job_kwargs: dict, guarded, new_attempt_seconds: float) -> dict:
    """The customer job of one design → the fields of its result."""
    import retry
    s = row['source']
    if s is None:
        raise InputMissing(row['reason'])
    glb, photo = src_dir / s['glb'], src_dir / s['photo']
    wrong = GR.input_problem(s, src_dir)
    if wrong:
        raise InputMissing(wrong)
    reader = photo_reader(design_id, s, photo, reading_mode)
    vision, vision_words = design_judge(design_id, s, vision_mode)
    stone = pick_stone(reader.read(None, key=design_id))
    rep = (guarded or retry.guarded_job)(
        photo, RING_SIZE, KARAT, WEIGHT, stone, out_dir / 'job', glb=glb, vision=vision, vision_key=design_id,
        max_tripo_calls=0, escalation_tripo_calls=0, max_seconds=new_attempt_seconds, record_regression=True,
        spec_key=design_id, detail_reading=detail_reading_for(design_id),
        understand_provider=reader, design=design_id, blocks=row['blocks'], **job_kwargs)
    attempts = rep.get('attempts', [])
    return {'outcome': DELIVERED_AS.get(rep['status'], Outcome.ESCALATED), 'status': rep['status'],
            'failing': rep.get('failing', []), 'stone_type': stone, 'vision': vision_words,
            'attempts': len([a for a in attempts if a.get('status') not in ('unavailable', 'skipped')]),
            'escalation': [a['strategy'] for a in attempts
                           if a.get('phase') == 'escalation' and a.get('status') != 'unavailable'],
            'first_failing': next((a['verify']['failing'] for a in attempts if a.get('verify')), []),
            'requests': rep.get('requests'), 'follow_up': rep.get('follow_up'),
            'regression_item': rep.get('regression_item'), 'reasons': rep.get('reasons', {}),
            'stopped': rep.get('stopped'), 'job_kwargs': job_kwargs or None, 'pending': rep.get('pending'),
            'cad': attempt_construction(out_dir / 'job')}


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


def justified_declines(path: Path | None = None) -> dict[str, dict]:
    rows = _yaml(path or JUSTIFIED_DECLINES).get('declines') or []
    unsigned = [d.get('id') for d in rows if not (d.get('id') and d.get('reason') and d.get('reviewer'))]
    if unsigned:
        raise SystemExit(f'{path or JUSTIFIED_DECLINES}: every decline needs an id, a reason and a reviewer: {unsigned}')
    return {d['id']: d for d in rows}


def _missing_result(d: dict) -> dict:
    """A planned design that left no result: its job died (runnable) or could never start."""
    outcome, reason = (Outcome.CRASHED, 'no result: the design job died (runner lost, out of memory or time)') \
        if d['runnable'] else (Outcome.NOT_RUNNABLE, d['reason'])
    return {'id': d['id'], 'part': d['part'], 'piece': d['piece'], 'blocks': d['blocks'], 'outcome': outcome,
            'status': str(outcome), 'failing': [], 'reason': reason}


def is_failure(row: dict, declines: dict) -> bool:
    return not (row['outcome'] == Outcome.PASS or row['outcome'] == Outcome.DECLINED_PHOTO and row['id'] in declines)


def not_a_gate_run(pl: dict, rows: list[dict]) -> list[str]:
    """Why this run could not say PASS even with zero failures; [] for a full, clean, live run on a ready set."""
    return GR.run_problems(pl, rows) + [f'part B: {p}' for p in pl['fresh'].get('problems') or []]


def report(pl: dict, results_dir: Path, out: Path) -> dict:
    return build_report(pl, GR.load_results(results_dir, pl.get('run'), GR.AB_OUTCOMES), out)


def build_report(pl: dict, got: dict[str, dict], out: Path) -> dict:
    """Aggregate → launch_gate.json, LAUNCH_GATE_REPORT.md, issues.json (one follow-up per failing block)."""
    out.mkdir(parents=True, exist_ok=True)
    declines = justified_declines()
    rows = [got.get(d['id'], _missing_result(d)) | {'group': d['group'], 'part': d['part'], 'desc': d.get('desc')}
            for d in pl['designs']]
    parts, blocks, failures = {}, {}, 0
    for part, needed in (('A', 1), ('B', pl['fresh']['min'])):
        rs = [r for r in rows if r['part'] == part]
        failed = sum(is_failure(r, declines) for r in rs)
        counts = {str(o): sum(r['outcome'] == o for r in rs) for o in GR.AB_OUTCOMES}
        # part B needs its designs DELIVERED: a justified decline does not count towards the minimum
        passed = failed == 0 and counts['pass'] >= needed and not (part == 'B' and pl['fresh'].get('problems'))
        parts[part] = {'designs': len(rs), **counts, 'failures': failed, 'passed': passed}
        failures += failed
    parts['B']['assembled'] = f"{pl['fresh']['n']}/{pl['fresh']['min']}"
    for r in rows:
        if is_failure(r, declines):
            for b in r['blocks']:
                blocks.setdefault(b, []).append(r['id'])
    incomplete = not_a_gate_run(pl, rows)
    if not all(p['passed'] for p in parts.values()) and not failures and not incomplete:
        incomplete.append('a part has too few delivered designs')
    run_id = pl.get('run') or {}
    res = {'verdict': GR.verdict(failures, incomplete), 'incomplete': incomplete, 'parts': parts,
           'failing_blocks': dict(sorted(blocks.items(), key=lambda kv: -len(kv[1]))), 'results': rows,
           'justified_declines': [declines[r['id']] for r in rows
                                  if r['outcome'] == Outcome.DECLINED_PHOTO and r['id'] in declines],
           'run': run_id, 'engine_sha': run_id.get('engine_sha'),
           'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    GR.write_json(out / 'launch_gate.json', res)
    (out / 'LAUNCH_GATE_REPORT.md').write_text(markdown(res))
    GR.write_json(out / 'issues.json', issues(res))
    return res


def part_table(parts: dict) -> list[str]:
    """The markdown table of parts A and B: every outcome that occurred, plus pass."""
    cols = [o for o in GR.AB_OUTCOMES if o == Outcome.PASS or any(p[o] for p in parts.values())]
    L = ['| Part | Designs | ' + ' | '.join(o.replace('_', ' ').capitalize() for o in cols)
         + ' | Failures | Part verdict |', '|---' * (len(cols) + 4) + '|']
    names = {'A': 'A: stratified hard benchmark', 'B': f"B: fresh never-seen set ({parts['B']['assembled']} assembled)"}
    for k, name in names.items():
        p = parts[k]
        state = 'PASS' if p['passed'] else 'FAIL' if p['failures'] else 'INCOMPLETE'
        L.append(f"| {name} | {p['designs']} | " + ' | '.join(str(p[o]) for o in cols)
                 + f" | **{p['failures']}** | {state} |")
    return L


def why_incomplete(res: dict) -> list[str]:
    """The report lines that say why the run cannot decide a launch."""
    return ['', '**This run cannot decide a launch:**', ''] + [f'- {x}' for x in res['incomplete']] \
        if res['incomplete'] else []


def accepted_declines(res: dict) -> list[str]:
    """The declines that did not count as failures, with who accepted each: a reader must see them."""
    rows = res.get('justified_declines') or []
    return ['', '**Accepted declines (not counted as failures):**', ''] + [
        f"- {d['id']}: {d['reason']} (reviewer {d['reviewer']})" for d in rows] if rows else []


def markdown(res: dict) -> str:
    L = [f"# Launch gate: **{res['verdict']}**", '',
         f"Engine `{res.get('engine_sha') or 'unknown'}`, {res['at']}. Rule: zero failures on part A and on part B, every "
         f"design inside {GR.LIMIT_SECONDS // 60} minutes (analysis/LAUNCH_GATE.md). Cached meshes only, 0 Tripo "
         "credits.", '', *part_table(res['parts']), *why_incomplete(res), *accepted_declines(res), '']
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
                 f"{r.get('vision') or '—'} | {(r.get('times') or {}).get('total_seconds') or r.get('seconds') or '—'} |")
    return '\n'.join(L) + '\n'


def issues(res: dict) -> list[dict]:
    """One `follow-up` issue per building block that failed on a design that RAN (escalated or crashed), plus one
    for the designs that have no cached mesh yet (stable titles: the workflow skips an open duplicate)."""
    out = []
    missing = [r for r in res['results'] if r['outcome'] == Outcome.NOT_RUNNABLE]
    ran_fail = {i for ids in res['failing_blocks'].values() for i in ids} - {r['id'] for r in missing}
    if missing:
        out.append({'title': 'launch gate: benchmark designs without a cached Tripo mesh',
                    'labels': ['follow-up', 'launch-gate'],
                    'body': (f"{len(missing)} gate designs cannot run, so the gate counts them as failures "
                             "(analysis/LAUNCH_GATE.md): "
                             + ', '.join(r['id'] for r in missing)
                             + ".\n\nGenerate each once through the Tripo cache (analysis/BENCHMARK_POLICY.md "
                             "§2 budget; `tripo` workflow) and add it to analysis/launch_gate/sources.yaml. "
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
                             f"design(s) that use `{block}` on engine `{res.get('engine_sha') or 'unknown'}`:\n\n"
                             f"{lines}\n\nRelease `launch-gate`: launch_gate.json, LAUNCH_GATE_REPORT.md. The gate "
                             "needs zero failures; fix the block until every design that uses it is delivered.")})
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='The launch gate (ledger #50).')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('plan')
    p.add_argument('--out', required=True)
    p.add_argument('--only', default='', help='a partial run: these ids only (space or comma separated)')
    p.add_argument('--nonce', help='name of this run (default: random)')
    p.add_argument('--development', action='store_true', help='a run on recorded judges: without the fresh set')
    f = sub.add_parser('fetch')
    f.add_argument('--id', required=True)
    f.add_argument('--dir', required=True)
    r = sub.add_parser('run')
    r.add_argument('--id', required=True)
    r.add_argument('--dir', required=True)
    r.add_argument('--out', required=True)
    r.add_argument('--vision', choices=('recorded', 'anthropic'), default='recorded')
    r.add_argument('--reading', choices=('recorded', 'anthropic'), default='recorded', help='the photo reader')
    r.add_argument('--nonce', help="the run this result belongs to (plan.json run.nonce)")
    r.add_argument('--mesh-path', action='store_true',
                   help='the old mesh path instead of the full-CAD job (comparison only, ledger #66)')
    g = sub.add_parser('report')
    g.add_argument('--plan', required=True)
    g.add_argument('--results', required=True)
    g.add_argument('--out', required=True)
    fi = sub.add_parser('final')
    fi.add_argument('--run', required=True, help='the launch-gate workflow run')
    cp = sub.add_parser('c-plan')
    cp.add_argument('--out', required=True)
    cp.add_argument('--nonce', help='name of this run (default: random)')
    cp.add_argument('--kind', choices=('training', 'holdout', 'all'), default='all')
    cp.add_argument('--only', default='', help='a partial run: the pairs among these ids')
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
    cr.add_argument('--reading', choices=('recorded', 'anthropic'), default='recorded', help='the photo reader')
    cr.add_argument('--nonce', help="the run this result belongs to (c_plan.json run.nonce)")
    cr.add_argument('--mesh-path', action='store_true', help='the old mesh path (comparison only, ledger #66)')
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
    cg.add_argument('--judgments', help='the folder of the judge step (tools/launch_gate_judge.py)')
    a = ap.parse_args(argv)
    if a.cmd.startswith('c-'):
        return main_c(a)
    if a.cmd == 'plan':
        import launch_gate_c as C
        pairs = [r['id'] for r in C.plan()['pairs'] if r['runnable']]
        pl = restrict(development(plan()) if a.development else plan(), a.only, pairs)
        pl |= {'run': GR.identity(a.nonce).as_dict(), 'uses_fresh_set': uses_fresh_set(pl)}
        GR.write_json(Path(a.out), pl)
        for problem in pl['fresh']['problems']:
            print(f'part B is not ready: {problem}', file=sys.stderr)
        print(json.dumps(runnable_ids(pl)))
    elif a.cmd == 'fetch':
        print(fetch(a.id, Path(a.dir)))
    elif a.cmd == 'run':
        res = run(a.id, Path(a.dir), Path(a.out), a.vision, nonce=a.nonce, reading_mode=a.reading,
                  job_kwargs=None if a.mesh_path else GR.CAD_JOB)
        print(json.dumps({k: res.get(k) for k in ('id', 'outcome', 'failing', 'attempts', 'seconds')}))
    elif a.cmd == 'final':
        import gate_workflow
        res = gate_workflow.final(a.run)
        print(f"LAUNCH: {res['verdict']}" + ''.join(f'\n- {x}' for x in res['reasons']))
        return 0 if res['verdict'] == Verdict.PASS else 1
    else:
        res = report(json.loads(Path(a.plan).read_text()), Path(a.results), Path(a.out))
        print((Path(a.out) / 'LAUNCH_GATE_REPORT.md').read_text())
        return 0 if res['verdict'] == Verdict.PASS else 1
    return 0


def main_c(a) -> int:
    """Part C subcommands (tools/launch_gate_c.py)."""
    import launch_gate_c as C
    if a.cmd == 'c-plan':
        pl = C.restrict(C.plan(), names(a.only)) | {'run': GR.identity(a.nonce).as_dict()}
        GR.write_json(Path(a.out), pl)
        print(json.dumps([r['id'] for r in pl['pairs'] if r['runnable'] and a.kind in ('all', r['kind'])]))
    elif a.cmd == 'c-fetch':
        print(C.fetch(a.id, Path(a.dir)))
    elif a.cmd == 'c-designer':
        print(json.dumps(C.fetch_designer(Path(a.dir))))
    elif a.cmd == 'c-run':
        res = C.run(a.id, Path(a.dir), Path(a.designer) if a.designer else None, Path(a.out), a.vision,
                    nonce=a.nonce, reading_mode=a.reading, job_kwargs=None if a.mesh_path else GR.CAD_JOB)
        print(json.dumps({k: res.get(k) for k in ('id', 'outcome', 'reason', 'seconds')}))
    elif a.cmd == 'c-house':
        rows = C.house_images(Path(a.dir))
        print(json.dumps([{k: r.get(k) for k in ('house', 'name', 'file', 'error')} for r in rows], indent=1))
    elif a.cmd == 'c-score':
        res = C.score_holdout(a.id, Path(a.engine), Path(a.designer_stl), Path(a.out))
        print(json.dumps({k: res.get(k) for k in ('id', 'outcome', 'reason')}))
    else:
        res = C.report(json.loads(Path(a.plan).read_text()), Path(a.results), Path(a.out),
                       Path(a.judgments) if a.judgments else None)
        print((Path(a.out) / 'PART_C_REPORT.md').read_text())
        return 0 if res['verdict'] == Verdict.PASS else 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
