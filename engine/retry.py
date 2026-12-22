"""Verify → retry → fallback around engine/job.py (founder ledger #49): a job is never delivered unverified.

usage (library):
    out = guarded_job('photo.png', 7, karat=18, weight_version='recommended', stone_type='cz', job_dir='jobs/x',
                      vision=RecordedVisionProvider('judgments.json'), vision_key='H1')
    out['status']  delivered | escalated (internal, ledger #50) | declined (photo quality, the only decline: ledger #50)
usage (CLI):
    uv run python engine/retry.py photo.png --us 7 --karat 18 --stone cz --out jobs/x [--glb a.glb]
        [--judgments j.json --key H1 | --anthropic] [--max-tripo 3]

1. Attempt 0 is the job exactly as engine/job.py runs it (run_job is called, never re-implemented).
2. engine/verify.py gates the result. Pass → delivered.
3. Fail → the ladder below: the first strategy, in order, that targets a failing check, is available, and fits
   the budget runs as the next attempt. Each attempt has its own folder (attempts/NN) and its verdict.
4. Ladder exhausted → the ESCALATION ladder (issue #57, engine/escalate.py): Tripo multiview, region-by-region
   procedural rebuild (surface_pave, lattice, shank, findings), alternative construction recipes
   (recipes.yaml), split into parts. An escalation attempt that fails fewer checks is kept (its knobs stick).
5. Escalation exhausted → `escalated`, an INTERNAL state (ledger #50: never a customer failure): nothing is
   delivered yet, the customer is not charged and sees "your design is being finalized" plus an ETA
   (callback status `finalizing`, web/ENGINE_CONTRACT.md §2); a `follow-up` issue is drafted for the failing
   building block (report['follow_up'], escalate.follow_up_issue).
6. Every job that needed a retry, or escalated, is saved to the regression suite (engine/regression.py); when the
   block is fixed, the regression run delivers it.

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
import re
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
MAX_ESCALATION_ATTEMPTS = 8      # the escalation ladder's own runs, after the base ladder
ESCALATION_TRIPO_CALLS = 1       # one Tripo multiview (2 paid tasks, ≈ 50 credits) when the base budget is spent
FINALIZING_MESSAGE = ("Your design is being finalized. Our engine is still perfecting and checking it; we'll have "
                      "your renders ready soon. You won't be charged until your verified files are ready.")
CUSTOMER_MESSAGE = FINALIZING_MESSAGE  # an escalated job's message (never a failure: ledger #50)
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
    model = options.get('model', 'v3.1-20260211')
    if options.get('multiview'):
        T.generate_multiview(base, 'tripo', Path(image_path), model, hdr, out_dir, bool(options.get('autofix', True)))
    else:
        T.generate(base, 'tripo', Path(image_path), model, hdr, out_dir, bool(options.get('autofix', True)),
                   extra=extra)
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
    """Tripo multiview (tools/tripo_generate.generate_multiview, #95: image-to-multiview → multiview-to-model):
    the hidden sides come from generated views instead of guesses. Cached like every generation."""
    T = module('tripo_generate')
    if T is None or not hasattr(T, 'generate_multiview'):
        raise Unavailable('tools/tripo_generate.py has no multiview route')
    kw, options = _tripo(ctx, attempt_dir, multiview=True)
    return {**kw, '_options': options, '_note': f'Tripo multiview {options}'}


REGION_OF_CHECK = {'ring_id': 'shank', 'stone_seats': 'surface_pave'}  # engine/escalate.py region names


def _pave_seats_veto(verdict) -> bool:
    """design_match failed on the seats measured on the STL (#78: far fewer pavé seats than stones read, a DIFFERENT
    signal that caps the vision MATCH): the pavé field is the region to rebuild (mermaid, #142)."""
    dm = next((c for c in verdict.checks if c.name == 'design_match' and not c.ok), None)
    return bool(dm) and ((dm.data or {}).get('pave_seats') or {}).get('verdict') == 'different'


def plan_regions(ctx, attempt_dir):
    """Rebuild only the failed REGION procedurally (pavé field, lattice, shank) on the same Tripo mesh, instead
    of the whole piece: run_job(regions=[...]) with the regions the failing checks point at (ring_id → shank,
    stone_seats → surface_pave, a design_match vetoed by the measured pavé seats → surface_pave)."""
    _need_params(ctx, 'regions')
    regions = {REGION_OF_CHECK[c] for c in ctx.last.failing if c in REGION_OF_CHECK}
    if _pave_seats_veto(ctx.last):
        regions.add('surface_pave')
    regions = sorted(regions)
    if not regions:
        raise Unavailable('no region named by the failing checks (the escalation rebuilds regions one by one)')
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


# judge.render_quality's failures ("fill=0.1 outside [..]") and render_judge.matrix_check's ("fill_side 0.1 outside [..]")
_RANGE_FAIL = re.compile(r"(\w+)[= ](-?[\d.]+) outside \[(-?[\d.]+), (-?[\d.]+)\]")


def plan_rerender(ctx, attempt_dir):
    """Render again with the studio set-up adjusted from the failed metrics (exposure for object_luma/clip,
    framing for fill/edge_touch/centre): run_job(render_kwargs=...) on the same mesh. Needs the Blender renderer
    (Phase 3b): the judge.render_mesh preview stub is never catalogue quality."""
    _need_params(ctx, 'render_kwargs')
    c = ctx.last.get('render_quality')
    kw = rerender_kwargs(c)
    return {'glb': ctx.glb, 'render_kwargs': kw or {'exposure': 0.3}, '_note': f'render {kw}'}


def rerender_kwargs(c) -> dict:
    """The studio set-up that answers the failures of a render_quality check (its CheckResult or None)."""
    fails = ' '.join(f for r in ((c.data or {}).get('renders') or {}).values() for f in r.get('failures', [])) \
        if c else ''
    kw = {}
    # a metric outside its range says which way: under the floor needs more light, over the ceiling less (a pavé
    # dome's walls of stones push the highlight share over 0.4235: more exposure made it 0.512, #311)
    # and a metric just over is nudged, not swung (0.424 at -0.5 EV left the next view's luma 0.702 under 0.7067)
    over = {m.group(1): float(m.group(2)) / float(m.group(4)) - 1 for m in _RANGE_FAIL.finditer(fails)
            if float(m.group(2)) > float(m.group(4)) and m.group(1) in ('object_luma', 'highlight')}
    if any(k in fails for k in ('object_luma', 'clip_low', 'highlight')):
        kw['exposure'] = 0.5
    if over:
        kw['exposure'] = -0.2 if max(over.values()) < 0.05 else -0.5
    if 'clip_high' in fails:
        kw['exposure'] = -0.5
    # the matrix studio (render_judge.MATRIX_LIMITS): mostly dark metal wants light; reframing only makes a piece smaller
    if any(m.group(1) == 'dark_share' for m in _RANGE_FAIL.finditer(fails)):
        kw['exposure'] = 0.5
    small = any(m.group(1) == 'fill_side' and float(m.group(2)) < float(m.group(3)) for m in _RANGE_FAIL.finditer(fails))
    if any(k in fails for k in ('fill', 'edge_touch', 'center_offset')) and not small:
        kw['reframe'] = True
    return kw


LADDER = (
    Strategy('reprocess_photo', ('design_match', 'watertight', 'weight'), 1,
             'Re-preprocess the photo (matte, crop, background), then Tripo again', plan_reprocess,
             weight_side='over'),
    Strategy('tripo_autofix', ('design_match', 'watertight'), 1,
             'Tripo again with enable_image_autofix flipped', plan_autofix),
    Strategy('tripo_seed', ('design_match', 'watertight'), 1, 'Tripo again with a different seed', plan_seed),
    Strategy('rebuild_region', ('castability', 'ring_id', 'stone_seats', 'design_match'), 0,
             'Rebuild only the failed region procedurally (pavé field, lattice, shank)', plan_regions),
    Strategy('conservative_walls', ('castability', 'weight'), 0, 'Re-lighten with more conservative walls',
             plan_conservative, weight_side='under'),
    Strategy('switch_holder', ('stone_seats', 'castability'), 0, 'Switch the holder style for the stone type',
             plan_holder),
    Strategy('rerender', ('render_quality',), 0, 'Render again with exposure/framing fixed from the failed metrics',
             plan_rerender),
)


# ---------------------------------------------------------------- the escalation ladder (issue #57)

REGION_TARGETS = {'pave_dome': ('weight', 'castability', 'stone_seats', 'design_match'),
                  'channel_band': ('design_match', 'stone_seats', 'castability', 'weight', 'watertight'),
                  'bypass': ('design_match', 'stone_seats', 'castability', 'weight', 'watertight'),
                  'bar_ring': ('design_match', 'stone_seats', 'castability', 'weight', 'watertight'),
                  'surface_pave': ('stone_seats', 'design_match', 'castability'),
                  'envelope': ('design_match', 'castability'),
                  'lattice': ('design_match', 'castability', 'weight'),
                  'shank': ('ring_id', 'castability', 'weight', 'design_match'),
                  'findings': ('castability', 'design_match')}
STICKY = ('regions', 'recipe', 'parts')  # knobs kept when their attempt fails fewer checks than any before


def _spec(ctx):
    """The DesignSpec the latest attempt read (its understand step), or None."""
    D = module('design_spec')
    for a in sorted(ctx.job_dir.glob('attempts/*/job_report.json'), reverse=True):
        try:
            st = next((s for s in json.loads(a.read_text()).get('steps', []) if s.get('step') == 'understand'), None)
        except ValueError:
            continue
        d = ((st or {}).get('report') or {}).get('spec') if isinstance((st or {}).get('report'), dict) else None
        if d and D is not None:
            try:
                return D.from_dict(d)
            except Exception:  # an unreadable spec: the strategies run without the region check
                return None
    return None


def plan_region(region):
    """Rebuild one more region procedurally on the same mesh (engine/escalate.py); earlier regions that helped
    stay in (sticky)."""
    def plan(ctx, attempt_dir):
        _need_params(ctx, 'regions')
        E = module('escalate')
        spec = _spec(ctx)
        if E is not None and spec is not None and region not in E.region_targets(spec):
            raise Unavailable(f'the design has no {region} region')
        if E is not None and spec is not None and region in getattr(E, 'main_path_regions', lambda s: [])(spec):
            raise Unavailable(f'the {region} region is rebuilt on every attempt (main path, #254)')
        regions = sorted(set(ctx.base.get('regions') or []) | {region})
        return {'glb': ctx.glb, 'regions': regions, '_note': f'rebuild regions {regions}'}
    return plan


def plan_recipe(name):
    def plan(ctx, attempt_dir):
        _need_params(ctx, 'recipe')
        return {'glb': ctx.glb, 'recipe': name, '_note': f'alternative recipe {name} (recipes.yaml)'}
    return plan


def plan_parts(ctx, attempt_dir):
    """Split the Tripo mesh into parts, repair each on its own, rejoin (engine/escalate.repair_by_parts)."""
    _need_params(ctx, 'parts')
    if ctx.glb is None:
        raise Unavailable('no Tripo mesh to split')
    return {'glb': ctx.glb, 'parts': True, '_note': 'split into parts, each repaired on its own'}


def escalation_ladder(spec=None) -> tuple:
    """Multiview → one region at a time → alternative recipes of the piece type → split into parts."""
    E = module('escalate')
    regions = E.REGIONS if E is not None else tuple(REGION_TARGETS)
    recipes = E.alternative_recipes(spec)[:3] if E is not None and spec is not None else []
    return (
        Strategy('tripo_multiview', ('design_match', 'watertight', 'castability'), 1,
                 'Tripo multiview (generated hidden sides)', plan_multiview),
        *[Strategy(f'region_{r}', REGION_TARGETS[r], 0, f'Rebuild the {r} region procedurally', plan_region(r))
          for r in regions],
        *[Strategy(f'recipe_{n}', ('stone_seats', 'castability', 'design_match', 'weight'), 0,
                   f'Build it with the {n} recipe (recipes.yaml)', plan_recipe(n)) for n in recipes],
        Strategy('split_parts', ('watertight', 'castability', 'design_match'), 0,
                 'Split into parts, repair each on its own, rejoin', plan_parts),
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
                                      'cut_seats', 'recipe', 'parts'}
    return set(sig.parameters)


RENDER_CHECKS = ('design_match', 'render_quality')  # the checks that read the catalogue renders


# What a full-CAD attempt is built from (run_job(cad=True): engine/job.py cad_geometry and the steps around it). The
# ladder's mesh-path knobs (regions, parts, holder, cut_seats, lighten_walls, shank_mode) and the render's never reach
# the CAD build, so a rung that changes only those would build the identical ring again.
CAD_INPUTS = ('photo', 'ring_size', 'karat', 'weight_version', 'stone_type', 'glb', 'spec_key', 'recipe', 'intent',
              'judge', 'floor', 'extra_photos', 'views', 'multiview_views', 'detail_reading', 'gold_colour',
              'design', 'cad_only', 'tripo_budget')


def cad_inputs_key(kw: dict) -> str | None:
    """A full-CAD attempt's inputs as one key (None for a mesh-path attempt): files by path, size and mtime, the
    understanding provider by its type, everything else by value."""
    if not kw.get('cad') or (kw.get('glb') is None and kw.get('intent') is None):
        return None  # a mesh-path attempt, or a fresh generation (a new sketch): always run

    def norm(v):
        if isinstance(v, (str, Path)) and Path(v).exists():
            st = Path(v).stat()
            return f'{v}:{st.st_size}:{int(st.st_mtime)}'
        if isinstance(v, (list, tuple)):
            return [norm(x) for x in v]
        if isinstance(v, dict):
            return {k: norm(x) for k, x in sorted(v.items())}
        if callable(v):
            return getattr(v, '__name__', type(v).__name__)
        return v if isinstance(v, (int, float, bool, type(None), str)) else repr(v)
    keyed = {k: norm(kw.get(k)) for k in CAD_INPUTS}
    keyed['understand'] = type(kw.get('understand_provider')).__name__
    return json.dumps(keyed, sort_keys=True, default=str)


CHECK_RENDERED = 'rendered after the other checks passed: the check views'
RENDER_PENDING = 'not rendered: the other checks passed, the render checks are pending (final_render=False)'


def _verify_then_render(adir: Path, verifier, photo, vision, vision_key, render=True):
    """Verify a run_job(render=False) attempt without the render checks; only when every other check passed, make the
    check renders (job.render_check: four small views, minutes) and verify in full on them. A failing attempt is not
    rendered: its verdict holds the checks that ran, so the render checks never pick its next strategy. A set of check
    renders that only misses its light or framing is made once more with that corrected, on the same geometry.
    render=False: a passing attempt is not rendered either (RENDER_PENDING; its verdict holds only the checks that ran).
    → (verdict, what happened to the render). The catalogue renders follow the verdict (`_catalogue_renders`)."""
    J = module('job')
    checks = tuple(c for c in V.CHECKS if c not in RENDER_CHECKS)
    first = verifier(adir, photo=photo, vision=vision, vision_key=vision_key, checks=checks)
    inp = adir / J.RENDER_INPUT
    if not first.passed:
        inp.unlink(missing_ok=True)
        return first, f"not rendered: {', '.join(first.failing)} failed first"
    if not render:
        return first, RENDER_PENDING
    if not inp.exists():
        return verifier(adir, photo=photo, vision=vision, vision_key=vision_key), CHECK_RENDERED
    J.render_check(adir)
    full = verifier(adir, photo=photo, vision=vision, vision_key=vision_key)
    kw = rerender_kwargs(full.get('render_quality')) if full.failing == ['render_quality'] else {}
    if kw:
        J.render_check(adir, kw)
        full = verifier(adir, photo=photo, vision=vision, vision_key=vision_key)
    return full, CHECK_RENDERED + (f', again with {kw}' if kw else '')


def _catalogue_renders(adir: Path) -> dict:
    """The catalogue renders of a passed attempt (job.render_deferred). They never change its verdict: what is missing or
    below the bar is reported, the inputs stay in the attempt's folder and engine/render_schedule.py renders the rest."""
    J = module('job')
    if not (adir / J.RENDER_INPUT).exists():
        return {'status': 'none', 'why': 'no render inputs kept'}
    rec = J.render_deferred(adir)
    rep = rec.get('report') if isinstance(rec.get('report'), dict) else {}
    done = rec.get('verdict') == 'pass' and not rep.get('missing')
    return {'status': 'complete' if done else 'incomplete', 'missing': rep.get('missing') or [],
            'gate': rep.get('gate'), 'render_s': rep.get('render_s'), **({} if rep else {'why': str(rec.get('report'))})}


def _verdict_record(v: V.Verdict) -> dict:
    return {'passed': v.passed, 'failing': v.failing,
            'checks': {c.name: {'status': c.status, 'reason': c.reason} for c in v.checks}}


def guarded_job(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *,
                glb=None, vision=None, vision_key=None, runner=None, verifier=None, cache=None,
                max_tripo_calls=MAX_TRIPO_CALLS, max_attempts=MAX_ATTEMPTS, ladder=LADDER, record_regression=True,
                escalate=True, max_escalation_attempts=MAX_ESCALATION_ATTEMPTS,
                escalation_tripo_calls=ESCALATION_TRIPO_CALLS, max_seconds=None, final_render=True,
                **job_kwargs) -> dict:
    """run_job → verify → (strategy → run_job → verify)* → (escalation strategy → run_job → verify)*
    → delivered | escalated. Returns the guarded report (also <job_dir>/job_report.json). The delivered files are
    in <job_dir>/delivery. max_tripo_calls=0 (regression and launch-gate runs) keeps the escalation at 0 too.
    max_seconds: no new attempt starts after this much wall time (the launch gate's per-design budget).
    final_render=False (the scoreboard before GPU renders, Phase 0): the catalogue render never runs; an attempt
    whose other checks all pass ends the job as `render_pending` (no delivery, no charge), with the render checks
    (RENDER_CHECKS) listed as pending, never as passed."""
    # the catalogue render (about 2 h of Cycles on 4 cores) runs only on an attempt whose other checks all passed
    # (#361): the default job and verifier only, a test's own runner or verifier keeps the one-pass verify
    defer = runner is None and verifier is None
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
    defer = defer and 'render' in ctx.run_params
    if not final_render and not defer:
        raise ValueError('final_render=False needs the deferred render (the default job and verifier)')
    report = {'design': job_kwargs.get('design', photo.stem), 'photo': photo.name,
              'photo_sha256': sha256_file(photo),
              'order': {'ring_size': ring_size, 'karat': karat, 'weight_version': weight_version,
                        'stone_type': stone_type},
              'job_kwargs': {k: v for k, v in job_kwargs.items() if isinstance(v, (str, int, float, bool))},
              'vision': {'provider': getattr(vision, 'name', None), 'key': vision_key},
              'budget': {'max_tripo_calls': max_tripo_calls, 'max_attempts': max_attempts,
                         'max_escalation_attempts': max_escalation_attempts if escalate else 0},
              'attempts': [], 'status': 'running'}
    write = lambda: (job_dir / 'job_report.json').write_text(json.dumps(report, indent=1, default=str))  # noqa: E731
    t0 = time.time()
    tried = set()
    phase = {'name': 'base', 'ladder': ladder, 'cap': max_attempts, 'runs': 1}  # attempt 0 counts
    best = {'failing': None}
    cad_seen = {}  # full-CAD attempts: their inputs -> the attempt that built them

    def pick():
        """The next strategy of the current phase; at the end of the base ladder, the escalation ladder."""
        if max_seconds is not None and time.time() - t0 > max_seconds:
            report['stopped'] = f'time budget {max_seconds} s spent'
            return None
        s = next_strategy(ctx, phase['ladder'], tried, budget) if phase['runs'] < phase['cap'] else None
        if s is None and phase['name'] == 'base' and escalate and max_escalation_attempts > 0 and ctx.verdicts:
            phase.update(name='escalation', ladder=escalation_ladder(_spec(ctx)), cap=max_escalation_attempts, runs=0)
            if max_tripo_calls > 0:
                budget.max_calls += escalation_tripo_calls
            report['escalation'] = {'started_at_attempt': len(report['attempts']),
                                    'ladder': [x.name for x in phase['ladder']]}
            s = next_strategy(ctx, phase['ladder'], tried, budget)
        return s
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
                report['attempts'].append({'attempt': n, 'strategy': strategy.name, 'phase': phase['name'],
                                           'status': 'unavailable', 'reason': str(e), 'tripo_calls': 0})
                write()
                strategy = pick()
                if strategy is None:
                    break
                continue
        rec = {'attempt': n, 'strategy': strategy.name if strategy else 'initial', 'phase': phase['name'],
               'what': strategy.what if strategy else 'the job as engine/job.py runs it',
               'note': overrides.pop('_note', None)}
        options = overrides.pop('_options', None)
        kw = {k: v for k, v in {**ctx.base, **overrides}.items() if not k.startswith('_')}
        kw = {k: v for k, v in kw.items() if k in ctx.run_params}
        if defer:
            kw['render'] = False
        key = cad_inputs_key(kw)
        if key is not None and key in cad_seen:  # the CAD build would be identical: never re-run it (#66)
            rec.update(status='skipped', reason=f'identical CAD inputs (attempt {cad_seen[key]})', tripo_calls=0)
            report['attempts'].append(rec)
            write()
            strategy = pick()
            if strategy is None:
                break
            continue
        if key is not None:
            cad_seen[key] = n
        calls0, ta = budget.calls, time.time()
        try:
            runner(job_dir=adir, **kw)
            rec['run'] = 'ok'
        except Exception as e:  # a crashed attempt is a failed attempt; its report (if any) is still verified
            rec['run'] = f'{type(e).__name__}: {e}'[:400]
        rec['tripo_calls'] = budget.calls - calls0
        rec['seconds'] = round(time.time() - ta, 1)
        if strategy is not None:
            phase['runs'] += 1  # (attempt 0 is counted at the start of the base phase)
        declined = _declined(adir)
        if declined is not None:  # photo quality (engine/photo_gate.py): ask for a better photo, never retry
            rec.update(status='declined', requests=declined)
            report['attempts'].append(rec)
            report.update(status='declined', deliver=False, charge=False, requests=declined,
                          customer_message=' '.join(declined))
            break
        if defer:
            verdict, rec['render'] = _verify_then_render(adir, verifier, photo, vision, vision_key, final_render)
        else:
            verdict = verifier(adir, photo=photo, vision=vision, vision_key=vision_key)
        ctx.verdicts.append(verdict)
        rec.update(status='passed' if verdict.passed else 'failed', verify=_verdict_record(verdict))
        report['attempts'].append(rec)
        ctx.glb = _attempt_glb(adir) or ctx.glb
        if options is not None:  # later mesh-free strategies build on this attempt's Tripo mesh
            ctx.tripo_options = options
            ctx.base['generate'] = cached_generate(options, ctx.cache, budget, log=ctx.tripo_log)
        if best['failing'] is not None and len(verdict.failing) < best['failing']:
            kept = {k: overrides[k] for k in STICKY if k in overrides}
            ctx.base.update(kept)  # this attempt helped: later attempts build on its regions / recipe / parts
            if kept:
                rec['kept'] = sorted(kept)
        best['failing'] = min(len(verdict.failing), best['failing'] if best['failing'] is not None else 99)
        write()
        unread = _reading_failed(adir)
        if unread is not None and not verdict.passed:  # no strategy rebuilds a reading: escalate now, no Tripo spend
            rec['reading'] = unread
            report['reading'] = unread
            break
        if verdict.passed and rec.get('render') == RENDER_PENDING:
            report.update(status='render_pending', deliver=False, charge=False, pending_attempt=n,
                          pending=list(RENDER_CHECKS))
            break
        if verdict.passed:
            report['status'] = 'delivered'
            report['delivered_attempt'] = n
            report.update(deliver=True, charge=True)
            if defer:  # the STL is verified; its catalogue pictures can only add to it
                write()
                report['catalogue_renders'] = _catalogue_renders(adir)
            _promote(adir, job_dir / 'delivery')
            break
        strategy = pick()
        if strategy is None:
            break
    if report['status'] not in ('delivered', 'declined', 'render_pending'):
        report.update(escalated(ctx, report))
    report['tripo'] = {'calls': budget.calls, 'credits': budget.credits, 'log': ctx.tripo_log}
    report['seconds'] = round(time.time() - t0, 1)
    write()
    if record_regression and report['status'] not in ('declined', 'render_pending') and \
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
    if report['status'] == 'escalated':
        E = module('escalate')
        if E is not None:  # drafted here, opened by the workflows (one issue per building block)
            report['follow_up'] = E.follow_up_issue(report, job_kwargs.get('blocks'))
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


def escalated(ctx: Context, report: dict) -> dict:
    """The internal escalation (ledger #50): no files yet, no charge, and the customer is told the design is being
    finalized, with an ETA. Never a failure message (web/ENGINE_CONTRACT.md §2)."""
    # the closest attempt (fewest failing checks, earliest on a tie) names what is still missing: a later
    # escalation attempt that broke more (e.g. a crashed shank rebuild) must not hide it
    best = min(range(len(ctx.verdicts)), key=lambda i: (len(ctx.verdicts[i].failing), i)) if ctx.verdicts else None
    v = ctx.verdicts[best] if best is not None else None
    failing = v.failing if v is not None else ['job']
    E = module('escalate')
    out = {'status': 'escalated', 'deliver': False, 'charge': False, 'failing': failing,
           'best_attempt': next((a['attempt'] for a in report['attempts'] if a.get('verify') is not None
                                 and a['verify'] == _verdict_record(v)), None) if v is not None else None,
           'failing_last': ctx.last.failing if ctx.verdicts else ['job'],
           'reasons': {c.name: c.reason for c in v.checks if not c.ok} if v is not None else {},
           'internal_reasons': [CHECK_PLAIN.get(c, c) for c in failing],
           'customer_status': 'finalizing', 'customer_message': FINALIZING_MESSAGE}
    out['eta_minutes'] = E.eta_minutes(out) if E is not None else 240
    return out


def callback_body(report: dict, job_id: str, stage: str = 'build', attempt: int = 1) -> dict:
    """The web callback for a finished guarded job (web/ENGINE_CONTRACT.md §2). An escalated job is `finalizing`:
    no files, no payment, "your design is being finalized" plus the ETA; a later `done` for the same attempt
    delivers it. Only a photo too poor to use is `needs_attention` (ledger #50: the one allowed decline)."""
    if report['status'] == 'delivered':
        return {'job_id': job_id, 'stage': stage, 'attempt': attempt, 'status': 'done'}
    if report['status'] == 'declined':  # same no-charge state; the message asks for the photo it needs
        return {'job_id': job_id, 'stage': stage, 'attempt': attempt, 'status': 'needs_attention',
                'message': report['customer_message'],
                'result': {'needs_attention': {'reasons': report['requests'], 'photo': True, 'attempts': 1}}}
    return {'job_id': job_id, 'stage': stage, 'attempt': attempt, 'status': 'finalizing',
            'message': FINALIZING_MESSAGE,
            'result': {'finalizing': {'eta_minutes': int(report.get('eta_minutes') or 240),
                                      'attempts': len(report.get('attempts', []))}}}


def _declined(adir: Path) -> list[str] | None:
    """The photo gate's requests when run_job declined this attempt's photo, else None."""
    rp = Path(adir) / 'job_report.json'
    try:
        r = json.loads(rp.read_text())
    except (OSError, ValueError):
        return None
    return list(r.get('requests') or []) if r.get('status') == 'declined' else None


def _reading_failed(adir: Path) -> dict | None:
    """run_job's escalation when the photo could not be read (#285), else None. The ladder retries the mesh, the
    regions and the render; none of them gives the job its DesignSpec, so a retry would only spend Tripo credits."""
    try:
        r = json.loads((Path(adir) / 'job_report.json').read_text())
    except (OSError, ValueError):
        return None
    e = r.get('escalation') if r.get('status') == 'escalated' else None
    return e if isinstance(e, dict) and e.get('reason') == 'reading' else None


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
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns('work', module('job').RENDER_INPUT))


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='One self-verifying job: verify → retry → escalate.')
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
