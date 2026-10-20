"""Verify → retry → fallback around engine/job.py (founder ledger #49): a job is never delivered unverified.

usage (library):
    out = guarded_job('photo.png', 7, karat=18, weight_version='recommended', stone_type='cz', job_dir='jobs/x',
                      vision=RecordedVisionProvider('judgments.json'), vision_key='H1')
    out['status']  delivered | needs_attention | declined (photo quality, the only decline: ledger #50)
usage (CLI):
    uv run python engine/retry.py photo.png --us 7 --karat 18 --stone cz --out jobs/x [--glb a.glb]
        [--judgments j.json --key H1 | --anthropic] [--max-tripo 3]

1. Attempt 0 is the job exactly as engine/job.py runs it (run_job is called, never re-implemented).
2. engine/verify.py gates the result. Pass → delivered.
3. Fail → the ladder below: the first strategy, in order, that targets a failing check, is available, and fits
   the budget runs as the next attempt. Each attempt has its own folder (attempts/NN) and its verdict.
4. Ladder exhausted (or the attempt/Tripo budget spent) → `needs_attention`: nothing is delivered, the
   customer is not charged, the web app shows CUSTOMER_MESSAGE (web/ENGINE_CONTRACT.md §2).
5. Every job that needed a retry, or ended needs_attention, is saved to the regression suite (engine/regression.py).

Strategies only change run_job's inputs: the photo (re-preprocessed), the Tripo mesh (`glb`, or a cached
`generate` with other options), and the job's own knobs. A knob that the current run_job does not take yet
(inspect.signature) makes the strategy `unavailable`, logged with the parameter it needs, at no cost.

Tripo calls go through the Tripo cache (engine/tripo_cache.py when merged; a local content-addressed cache until
then), keyed by the exact upload bytes and options: the same image with the same options is paid once, ever.
"""
from __future__ import annotations

import hashlib
import importlib
import inspect
import json
import os
import shutil
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ROOT / 'tools'))

import verify as V  # noqa: E402

MAX_TRIPO_CALLS = 3     # per job, attempt 0 included (≈ 40 credits each: ≈ $1.5 of the $20)
MAX_ATTEMPTS = 6        # attempt 0 + up to 5 strategies
CUSTOMER_MESSAGE = ("We couldn't make this design to our quality standard automatically, so we stopped before "
                    "making any files. You haven't been charged. A sharp photo of the piece from the front, on a "
                    "plain background, usually fixes it.")
CHECK_PLAIN = {  # failing check → a plain-language reason the customer can read
    'design_match': "the 3D model didn't match your photo closely enough",
    'castability': "the model wasn't safe to cast in gold",
    'ring_id': "the ring size wasn't exact",
    'weight': "the gold weight was outside what we expected for this design",
    'stone_seats': "the stone holders weren't right for the chosen stones",
    'watertight': "the model had holes",
    'render_quality': "the photos of the model weren't good enough to show you",
    'job': "a step of the engine stopped",
}


def module(name):
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as e:
        if e.name == name:
            return None
        raise


class Unavailable(Exception):
    """The strategy cannot run in this engine build (a missing module or run_job parameter): no cost."""


# ---------------------------------------------------------------- the Tripo cache

def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


class LocalTripoCache:
    """Content-addressed GLB store: key = sha256(upload bytes) + the generation options. Used until
    engine/tripo_cache.py (agent generalization) is merged; same idea, so items move over unchanged."""

    def __init__(self, root=None):
        self.root = Path(root or os.environ.get('TRIPO_CACHE_DIR') or ROOT / '.cache' / 'tripo')

    @staticmethod
    def key(image_path, options: dict) -> str:
        opt = json.dumps(options, sort_keys=True)
        return hashlib.sha256((sha256_file(image_path) + '|' + opt).encode()).hexdigest()[:32]

    def get(self, key) -> Path | None:
        p = self.root / f'{key}.glb'
        return p if p.exists() else None

    def put(self, key, glb, meta=None) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        dst = self.root / f'{key}.glb'
        if Path(glb).resolve() != dst.resolve():
            shutil.copy(glb, dst)
        (self.root / f'{key}.json').write_text(json.dumps(meta or {}, indent=1, default=str))
        return dst


def default_cache():
    """engine/tripo_cache.py when it is merged (its `TripoCache` with key/get/put), else the local one."""
    tc = module('tripo_cache')
    if tc is not None and hasattr(tc, 'TripoCache'):
        return tc.TripoCache()
    return LocalTripoCache()


def tripo_call(image_path, out_dir, options: dict):
    """One real Tripo V3 image-to-model generation (tools/tripo_generate.py) with `options`:
    {'autofix': bool, 'seed': int|None, 'model': str}. Returns (glb, report)."""
    T = module('tripo_generate')
    if T is None:
        raise RuntimeError('tools/tripo_generate.py missing')
    hdr = {'Authorization': f'Bearer {T.api_key()}'}
    base = T.pick_base(hdr)
    before = T.balance(base, hdr)
    if before < T.CREDITS_PER_RUN:
        raise RuntimeError(f'Tripo balance {before} is below one generation ({T.CREDITS_PER_RUN})')
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    extra = {'model_seed': int(options['seed'])} if options.get('seed') is not None else None
    T.generate(base, 'tripo', Path(image_path), options.get('model', 'v3.1-20260211'), hdr, out_dir,
               bool(options.get('autofix', True)), extra)
    return out_dir / 'tripo.glb', {'region': base, 'credits': round(before - T.balance(base, hdr), 1)}


class Budget:
    """Tripo calls actually paid in this job (cache hits are free)."""

    def __init__(self, max_calls=MAX_TRIPO_CALLS):
        self.max_calls, self.calls, self.credits = max_calls, 0, 0.0

    @property
    def left(self) -> int:
        return self.max_calls - self.calls


def cached_generate(options: dict, cache, budget: Budget, call=None, log=None):
    """A `generate` for run_job (signature generate(image, out_dir, credit_budget) → (glb, report)) that looks the
    upload up in the cache first and pays (and counts) only on a miss."""
    def generate(image_path, out_dir, _credit_budget=None):
        key = cache.key(image_path, options)
        hit = cache.get(key)
        if hit is not None:
            rep = {'cache': 'hit', 'cache_key': key, 'options': options, 'tripo_calls': 0}
            if log is not None:
                log.append(rep)
            return Path(hit), rep
        if budget.left <= 0:
            raise RuntimeError(f'Tripo budget spent: {budget.calls}/{budget.max_calls} calls this job')
        budget.calls += 1
        glb, rep = (call or tripo_call)(image_path, out_dir, options)
        budget.credits += float(rep.get('credits') or 0)
        stored = cache.put(key, glb, {'options': options, 'image_sha256': sha256_file(image_path), **rep})
        rep = {**rep, 'cache': 'miss', 'cache_key': key, 'options': options, 'tripo_calls': 1}
        if log is not None:
            log.append(rep)
        return Path(stored), rep
    return generate


# ---------------------------------------------------------------- the strategy ladder

@dataclass
class Context:
    base: dict                      # run_job inputs of the order (photo, ring_size, karat, ...)
    photo: Path                     # the customer's original photo (the design judge always uses this one)
    job_dir: Path
    cache: object
    budget: Budget
    run_params: set                 # parameters the current run_job accepts
    glb: Path | None = None         # the Tripo mesh of the latest attempt (reused by mesh-free strategies)
    tripo_options: dict = field(default_factory=lambda: {'autofix': True, 'seed': None})
    verdicts: list = field(default_factory=list)
    tripo_log: list = field(default_factory=list)

    @property
    def last(self) -> V.Verdict:
        return self.verdicts[-1]


@dataclass
class Strategy:
    name: str
    targets: tuple                  # verify checks this strategy can fix
    tripo_calls: int                # worst-case paid calls (0 on a cache hit)
    what: str                       # one line for job_report.json and the docs
    plan: object                    # fn(ctx, attempt_dir) → run_job kwargs (overrides), or raises Unavailable
    weight_side: str | None = None  # 'under' | 'over': the weight failure this strategy can fix

    def wanted(self, ctx: Context) -> bool:
        hits = set(self.targets) & set(ctx.last.failing)
        if 'weight' in hits and self.weight_side:
            c = ctx.last.get('weight')
            if (c.data or {}).get('side') not in (None, self.weight_side):
                hits.discard('weight')  # e.g. too heavy is not fixed by thicker walls
        return bool(hits)


def _need_params(ctx, *names):
    missing = [n for n in names if n not in ctx.run_params]
    if missing:
        raise Unavailable(f"run_job has no parameter {', '.join(missing)} yet (engine/job.py)")


def _tripo(ctx, attempt_dir, **opts):
    _need_params(ctx, 'generate', 'glb')
    options = {**ctx.tripo_options, **opts}
    return {'glb': None, 'generate': cached_generate(options, ctx.cache, ctx.budget, log=ctx.tripo_log)}, options


PREPROCESS_VARIANTS = ({'method': 'auto', 'margin': 0.15, 'background': 'white'},
                       {'method': 'classical', 'margin': 0.12, 'background': 'transparent'})


def plan_reprocess(ctx, attempt_dir):
    """Re-preprocess the customer's photo (another matte, a wider crop, white instead of transparent) and
    generate from it: a floor sheet, background fragments or a tight crop are the usual design-match failures."""
    P = module('preprocess')
    if P is None:
        raise Unavailable('engine/preprocess.py missing')
    tried = ctx.base.setdefault('_preprocess_tried', 0)
    if tried >= len(PREPROCESS_VARIANTS):
        raise Unavailable('every preprocess variant tried')
    var = PREPROCESS_VARIANTS[tried]
    ctx.base['_preprocess_tried'] = tried + 1
    r = P.preprocess(ctx.photo, **var)
    (attempt_dir / 'input').mkdir(parents=True, exist_ok=True)
    out = attempt_dir / 'input' / f'reprocessed_{tried}.png'
    r.image.save(out)
    kw, options = _tripo(ctx, attempt_dir)
    return {**kw, 'photo': out, '_options': options, '_note': f'preprocess {var}; Tripo {options}'}


def plan_autofix(ctx, attempt_dir):
    """The same upload with enable_image_autofix flipped (Phase 0b: autofix is the default; some photos do better
    without it)."""
    flip = not ctx.tripo_options.get('autofix', True)
    kw, options = _tripo(ctx, attempt_dir, autofix=flip)
    return {**kw, '_options': options, '_note': f'Tripo {options}'}


def plan_seed(ctx, attempt_dir):
    """A different Tripo seed: same input, another sample of the generator."""
    seed = (ctx.tripo_options.get('seed') or 0) + 7919 * (1 + sum(1 for x in ctx.tripo_log if x.get('options')))
    kw, options = _tripo(ctx, attempt_dir, seed=seed)
    return {**kw, '_options': options, '_note': f'Tripo {options}'}


def plan_multiview(ctx, attempt_dir):
    """Tripo multiview (image-to-multiview → multiview-to-model), when merged (agent complex-construction):
    the hidden sides come from generated views instead of guesses."""
    M = module('tripo_multiview')
    if M is None or not hasattr(M, 'generate'):
        raise Unavailable('engine/tripo_multiview.py (Tripo multiview) not merged')
    _need_params(ctx, 'generate', 'glb')
    options = {**ctx.tripo_options, 'multiview': True}
    budget, cache = ctx.budget, ctx.cache

    def call(image, out_dir, opts):
        return M.generate(image, out_dir, opts)
    return {'glb': None, 'generate': cached_generate(options, cache, budget, call=call, log=ctx.tripo_log),
            '_note': 'Tripo multiview'}


REGION_OF_CHECK = {'ring_id': 'shank', 'castability': 'auto', 'design_match': 'auto', 'stone_seats': 'pave_field'}


def plan_regions(ctx, attempt_dir):
    """Rebuild only the failed REGION procedurally (pavé field, lattice, shank) on the same Tripo mesh, instead
    of the whole piece: run_job(regions=[...]) with the regions the failing checks point at ('auto' lets the
    job pick the region from the check's locations)."""
    _need_params(ctx, 'regions')
    regions = sorted({REGION_OF_CHECK[c] for c in ctx.last.failing if c in REGION_OF_CHECK})
    return {'glb': ctx.glb, 'regions': regions, '_note': f'rebuild regions {regions}'}


def plan_conservative(ctx, attempt_dir):
    """Re-lighten with more conservative walls. With the current run_job: the customer's `lightest` order is
    rebuilt with the recommended (designer-standard, thicker) walls, and the job report says so. With
    run_job(lighten_walls='conservative') any order gets the next thicker wall set."""
    if 'lighten_walls' in ctx.run_params:
        return {'glb': ctx.glb, 'lighten_walls': 'conservative', '_note': 'lighten_walls=conservative'}
    if ctx.base.get('weight_version') == 'lightest':
        return {'glb': ctx.glb, 'weight_version': 'recommended',
                '_note': 'lightest was not castable: rebuilt with the recommended walls (customer told)'}
    raise Unavailable('already at the recommended walls; thicker walls need run_job(lighten_walls=...)')


def plan_holder(ctx, attempt_dir):
    """Switch the holder style for the stone type: the policy's next allowed holder when run_job takes
    `holder`; with the current run_job, a nominal setter-set seat (the setter cuts it after casting)."""
    if 'holder' in ctx.run_params:
        return {'glb': ctx.glb, 'holder': 'next', '_note': 'holder: next allowed for the stone type'}
    _need_params(ctx, 'cut_seats')
    if ctx.base.get('cut_seats') is False:
        raise Unavailable('seats already setter-cut; another holder needs run_job(holder=...)')
    return {'glb': ctx.glb, 'cut_seats': False, '_note': 'seats placed only, cut by the setter'}


def plan_rerender(ctx, attempt_dir):
    """Render again with the studio set-up adjusted from the failed metrics (exposure for object_luma/clip,
    framing for fill/edge_touch/centre): run_job(render_kwargs=...) on the same mesh. Needs the Blender renderer
    (Phase 3b): the judge.render_mesh preview stub is never catalogue quality."""
    _need_params(ctx, 'render_kwargs')
    c = ctx.last.get('render_quality')
    fails = ' '.join(f for r in ((c.data or {}).get('renders') or {}).values() for f in r.get('failures', [])) \
        if c else ''
    kw = {}
    if any(k in fails for k in ('object_luma', 'clip_low', 'highlight')):
        kw['exposure'] = 0.5
    if 'clip_high' in fails:
        kw['exposure'] = -0.5
    if any(k in fails for k in ('fill', 'edge_touch', 'center_offset')):
        kw['reframe'] = True
    return {'glb': ctx.glb, 'render_kwargs': kw or {'exposure': 0.3}, '_note': f'render {kw}'}


LADDER = (
    Strategy('reprocess_photo', ('design_match', 'watertight', 'weight'), 1,
             'Re-preprocess the photo (matte, crop, background), then Tripo again', plan_reprocess,
             weight_side='over'),
    Strategy('tripo_autofix', ('design_match', 'watertight'), 1,
             'Tripo again with enable_image_autofix flipped', plan_autofix),
    Strategy('tripo_seed', ('design_match', 'watertight'), 1, 'Tripo again with a different seed', plan_seed),
    Strategy('tripo_multiview', ('design_match',), 1, 'Tripo multiview (generated hidden sides)', plan_multiview),
    Strategy('rebuild_region', ('castability', 'ring_id', 'stone_seats', 'design_match'), 0,
             'Rebuild only the failed region procedurally (pavé field, lattice, shank)', plan_regions),
    Strategy('conservative_walls', ('castability', 'weight'), 0, 'Re-lighten with more conservative walls',
             plan_conservative, weight_side='under'),
    Strategy('switch_holder', ('stone_seats', 'castability'), 0, 'Switch the holder style for the stone type',
             plan_holder),
    Strategy('rerender', ('render_quality',), 0, 'Render again with exposure/framing fixed from the failed metrics',
             plan_rerender),
)


# ---------------------------------------------------------------- the guarded job

def default_runner():
    J = module('job')
    if J is None or not hasattr(J, 'run_job'):
        raise RuntimeError('engine/job.py (PR #46) is not merged')
    return J.run_job


def _params(fn) -> set:
    sig = inspect.signature(fn)
    if any(p.kind == p.VAR_KEYWORD for p in sig.parameters.values()):
        return set(sig.parameters) | {'regions', 'lighten_walls', 'holder', 'render_kwargs', 'generate', 'glb',
                                      'cut_seats'}
    return set(sig.parameters)


def _verdict_record(v: V.Verdict) -> dict:
    return {'passed': v.passed, 'failing': v.failing,
            'checks': {c.name: {'status': c.status, 'reason': c.reason} for c in v.checks}}


def guarded_job(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *,
                glb=None, vision=None, vision_key=None, runner=None, verifier=None, cache=None,
                max_tripo_calls=MAX_TRIPO_CALLS, max_attempts=MAX_ATTEMPTS, ladder=LADDER, record_regression=True,
                **job_kwargs) -> dict:
    """run_job → verify → (strategy → run_job → verify)* → delivered | needs_attention.
    Returns the guarded report (also <job_dir>/job_report.json). The delivered files are in <job_dir>/delivery."""
    runner = runner or default_runner()
    verifier = verifier or V.verify
    photo = Path(photo)
    job_dir = Path(job_dir or ROOT / 'jobs' / photo.stem)
    job_dir.mkdir(parents=True, exist_ok=True)
    budget = Budget(max_tripo_calls)
    ctx = Context(base={'photo': photo, 'ring_size': ring_size, 'karat': karat, 'weight_version': weight_version,
                        'stone_type': stone_type, **job_kwargs},
                  photo=photo, job_dir=job_dir, cache=cache or default_cache(), budget=budget,
                  run_params=_params(runner), glb=Path(glb) if isinstance(glb, (str, Path)) else None)
    report = {'design': job_kwargs.get('design', photo.stem), 'photo': photo.name,
              'photo_sha256': sha256_file(photo),
              'order': {'ring_size': ring_size, 'karat': karat, 'weight_version': weight_version,
                        'stone_type': stone_type},
              'job_kwargs': {k: v for k, v in job_kwargs.items() if isinstance(v, (str, int, float, bool))},
              'vision': {'provider': getattr(vision, 'name', None), 'key': vision_key},
              'budget': {'max_tripo_calls': max_tripo_calls, 'max_attempts': max_attempts},
              'attempts': [], 'status': 'running'}
    write = lambda: (job_dir / 'job_report.json').write_text(json.dumps(report, indent=1, default=str))  # noqa: E731
    t0 = time.time()
    tried = set()
    # every attempt generates through the cache and the budget, never run_job's uncached default
    ctx.base['generate'] = cached_generate(ctx.tripo_options, ctx.cache, budget, log=ctx.tripo_log)
    overrides = {'glb': glb}
    strategy = None
    while True:
        n = len(report['attempts'])
        adir = job_dir / 'attempts' / f'{n:02d}'
        if strategy is not None:
            adir.mkdir(parents=True, exist_ok=True)
            try:
                overrides = strategy.plan(ctx, adir)
            except Unavailable as e:
                report['attempts'].append({'attempt': n, 'strategy': strategy.name, 'status': 'unavailable',
                                           'reason': str(e), 'tripo_calls': 0})
                write()
                strategy = next_strategy(ctx, ladder, tried, budget)
                if strategy is None or len([a for a in report['attempts'] if a['status'] != 'unavailable']) \
                        >= max_attempts:
                    break
                continue
        rec = {'attempt': n, 'strategy': strategy.name if strategy else 'initial',
               'what': strategy.what if strategy else 'the job as engine/job.py runs it',
               'note': overrides.pop('_note', None)}
        options = overrides.pop('_options', None)
        kw = {k: v for k, v in {**ctx.base, **overrides}.items() if not k.startswith('_')}
        kw = {k: v for k, v in kw.items() if k in ctx.run_params}
        calls0, ta = budget.calls, time.time()
        try:
            runner(job_dir=adir, **kw)
            rec['run'] = 'ok'
        except Exception as e:  # a crashed attempt is a failed attempt; its report (if any) is still verified
            rec['run'] = f'{type(e).__name__}: {e}'[:400]
        rec['tripo_calls'] = budget.calls - calls0
        rec['seconds'] = round(time.time() - ta, 1)
        declined = _declined(adir)
        if declined is not None:  # photo quality (engine/photo_gate.py): ask for a better photo, never retry
            rec.update(status='declined', requests=declined)
            report['attempts'].append(rec)
            report.update(status='declined', deliver=False, charge=False, requests=declined,
                          customer_message=' '.join(declined))
            break
        verdict = verifier(adir, photo=photo, vision=vision, vision_key=vision_key)
        ctx.verdicts.append(verdict)
        rec.update(status='passed' if verdict.passed else 'failed', verify=_verdict_record(verdict))
        report['attempts'].append(rec)
        ctx.glb = _attempt_glb(adir) or ctx.glb
        if options is not None:  # later mesh-free strategies build on this attempt's Tripo mesh
            ctx.tripo_options = options
            ctx.base['generate'] = cached_generate(options, ctx.cache, budget, log=ctx.tripo_log)
        write()
        if verdict.passed:
            report['status'] = 'delivered'
            report['delivered_attempt'] = n
            _promote(adir, job_dir / 'delivery')
            break
        runs = len([a for a in report['attempts'] if a['status'] != 'unavailable'])
        strategy = next_strategy(ctx, ladder, tried, budget) if runs < max_attempts else None
        if strategy is None:
            break
    if report['status'] not in ('delivered', 'declined'):
        report.update(needs_attention(ctx, report))
    report['tripo'] = {'calls': budget.calls, 'credits': budget.credits, 'log': ctx.tripo_log}
    report['seconds'] = round(time.time() - t0, 1)
    write()
    if record_regression and report['status'] != 'declined' and \
            (len(report['attempts']) > 1 or report['status'] != 'delivered'):
        R = module('regression')
        if R is not None:
            try:
                recorded = (getattr(vision, 'data', None) or {}).get(vision_key)
                report['regression_item'] = R.record(job_dir, report, photo, glbs=_all_glbs(job_dir, glb),
                                                     judgment=recorded)
            except Exception as e:  # the suite is best-effort; the customer outcome never depends on it
                report['regression_item'] = f'not recorded: {type(e).__name__}: {e}'
            write()
    return report


def next_strategy(ctx: Context, ladder, tried: set, budget: Budget):
    for s in ladder:
        if s.name in tried or not s.wanted(ctx):
            continue
        if s.tripo_calls > budget.left:
            tried.add(s.name)
            continue
        tried.add(s.name)
        return s
    return None


def needs_attention(ctx: Context, report: dict) -> dict:
    """The fallback: no files, no charge, a plain message (the web app shows it; ENGINE_CONTRACT §2)."""
    failing = ctx.last.failing if ctx.verdicts else ['job']
    plain = [CHECK_PLAIN.get(c, c) for c in failing]
    return {'status': 'needs_attention', 'deliver': False, 'charge': False, 'failing': failing,
            'reasons': {c.name: c.reason for c in ctx.last.checks if not c.ok} if ctx.verdicts else {},
            'customer_message': CUSTOMER_MESSAGE, 'customer_reasons': plain}


def callback_body(report: dict, job_id: str, stage: str = 'build', attempt: int = 1) -> dict:
    """The web callback for a finished guarded job (web/ENGINE_CONTRACT.md §2). needs_attention never carries
    deliverables; the app shows `message` and never asks for payment."""
    if report['status'] == 'delivered':
        return {'job_id': job_id, 'stage': stage, 'attempt': attempt, 'status': 'done'}
    if report['status'] == 'declined':  # same no-charge state; the message asks for the photo it needs
        return {'job_id': job_id, 'stage': stage, 'attempt': attempt, 'status': 'needs_attention',
                'message': report['customer_message'],
                'result': {'needs_attention': {'reasons': report['requests'], 'photo': True, 'attempts': 1}}}
    return {'job_id': job_id, 'stage': stage, 'attempt': attempt, 'status': 'needs_attention',
            'message': report.get('customer_message', CUSTOMER_MESSAGE),
            'result': {'needs_attention': {'reasons': report.get('customer_reasons', []),
                                           'attempts': len(report.get('attempts', []))}}}


def _declined(adir: Path) -> list[str] | None:
    """The photo gate's requests when run_job declined this attempt's photo, else None."""
    rp = Path(adir) / 'job_report.json'
    try:
        r = json.loads(rp.read_text())
    except (OSError, ValueError):
        return None
    return list(r.get('requests') or []) if r.get('status') == 'declined' else None


def _attempt_glb(adir: Path) -> Path | None:
    r = adir / 'job_report.json'
    if not r.exists():
        return None
    try:
        st = next((s for s in json.loads(r.read_text()).get('steps', []) if s.get('step') == 'image_to_3d'), None)
    except json.JSONDecodeError:
        return None
    chosen = ((st or {}).get('report') or {}).get('chosen') if isinstance((st or {}).get('report'), dict) else None
    return Path(chosen) if chosen and Path(chosen).exists() else None


def _all_glbs(job_dir: Path, glb) -> list[Path]:
    out = [Path(g) for g in ([glb] if isinstance(glb, (str, Path)) else list(glb or []))]
    for a in sorted((job_dir / 'attempts').glob('*')):
        g = _attempt_glb(a)
        if g is not None and g not in out:
            out.append(g)
    return out


def _promote(src: Path, dst: Path):
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns('work'))


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='One self-verifying job: verify → retry → needs_attention.')
    ap.add_argument('photo')
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--us', type=float)
    g.add_argument('--eu', type=float)
    g.add_argument('--id-mm', type=float)
    ap.add_argument('--karat', default='18')
    ap.add_argument('--weight', default='recommended', choices=('recommended', 'lightest'))
    ap.add_argument('--stone', default='cz')
    ap.add_argument('--glb', help='reuse a Tripo GLB (no Tripo call for attempt 0)')
    ap.add_argument('--spec-key')
    ap.add_argument('--design')
    ap.add_argument('--judgments', help='recorded vision judgments (development)')
    ap.add_argument('--key', help='key of this job in --judgments')
    ap.add_argument('--anthropic', action='store_true', help='launch: the Anthropic vision judge')
    ap.add_argument('--max-tripo', type=int, default=MAX_TRIPO_CALLS)
    ap.add_argument('--max-attempts', type=int, default=MAX_ATTEMPTS)
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    size = {'us': a.us} if a.us is not None else {'eu': a.eu} if a.eu is not None else {'id_mm': a.id_mm}
    J = module('judge')
    vision = (J.RecordedVisionProvider(a.judgments) if a.judgments else
              J.AnthropicVisionProvider() if a.anthropic else None)
    extra = {k: v for k, v in {'spec_key': a.spec_key, 'design': a.design}.items() if v}
    rep = guarded_job(a.photo, size, a.karat, a.weight, a.stone, a.out, glb=a.glb, vision=vision,
                      vision_key=a.key, max_tripo_calls=a.max_tripo, max_attempts=a.max_attempts, **extra)
    print(json.dumps({'status': rep['status'], 'attempts': [(x['attempt'], x['strategy'], x['status'],
                                                             (x.get('verify') or {}).get('failing'))
                                                            for x in rep['attempts']],
                      'tripo': {k: v for k, v in rep['tripo'].items() if k != 'log'}}, indent=1))
    return 0 if rep['status'] == 'delivered' else 2


if __name__ == '__main__':
    sys.exit(main())
