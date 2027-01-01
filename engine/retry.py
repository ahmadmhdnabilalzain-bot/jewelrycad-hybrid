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

Tripo calls go through the Tripo cache (engine/tripo_cache.py), keyed by the exact upload bytes and options, and their
records are kept in <job_dir>/tripo for every attempt and every later run of the job: one request is paid once, ever.

One hour (engine/deadline.py): each attempt runs in a child process that is killed when a step hangs or the job's time
is over. The job then ends as `escalated` with everything it built, and `resume=True` goes on from there: a finished
attempt is only judged or rendered, a ladder continues, a newer engine starts again from the best mesh.
"""
from __future__ import annotations

import hashlib
import importlib
import inspect
import json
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

import gate_rules  # noqa: E402
import judge  # noqa: E402
import tripo_settings  # noqa: E402
import verify as V  # noqa: E402
from deadline import ChildFailed, Deadline, OutOfTime, StepClock, Stopped, step_limit, watched  # noqa: E402

MAX_TRIPO_CALLS = 3     # per job, attempt 0 included (≈ 40 credits each: ≈ $1.5 of the $20)
#                         Not a design's whole: the variations' pictures have their own cap of 100 (contract.py),
#                         so one design is up to 220 credits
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


TRIPO_MODEL = tripo_settings.MODEL


class TripoCache:
    """engine/tripo_cache.py for this ladder's requests: keyed by the upload's bytes, the model and every setting,
    multiview included. store None: no cache beyond the job's own folder."""

    def __init__(self, store):
        self.store = store

    @staticmethod
    def key(image_path, options: dict) -> str:
        T, C = module('tripo_generate'), module('tripo_cache')
        extra = {'model_seed': int(options['seed'])} if options.get('seed') is not None else {}
        settings = C.settings_from_body(T.request_body('-', None, bool(options.get('autofix', True)), extra))
        if options.get('multiview'):
            settings['route'] = 'multiview'
        return C.cache_key(Path(image_path).read_bytes(), options.get('model') or TRIPO_MODEL, settings)

    def get(self, key: str, dest: Path) -> bool:
        return self.store is not None and module('tripo_cache').lookup(self.store, key, dest) is not None

    def put(self, key: str, glb: Path, meta: dict):
        if self.store is None:
            return
        record = glb.with_name('tripo.task.json')
        task = json.loads(record.read_text()) if record.exists() else {}
        module('tripo_cache').keep(self.store, key, glb, task, meta)


LOST_REQUEST = 'a paid request of this job has no clear answer: nothing more is bought until it is found'


def default_cache() -> TripoCache:
    return TripoCache(module('tripo_cache').default_store())


def tripo_call(image_path, out_dir, options: dict):
    """One real Tripo V3 image-to-model generation (tools/tripo_generate.py) with `options`:
    {'autofix': bool, 'seed': int|None, 'model': str}. Returns (glb, report). A task that `out_dir` already holds is
    polled, not paid again."""
    T = module('tripo_generate')
    if T is None:
        raise RuntimeError('tools/tripo_generate.py missing')
    hdr = {'Authorization': f'Bearer {T.api_key()}'}
    base = T.pick_base(hdr)
    before = T.balance(base, hdr)
    if before < T.CREDITS_PER_RUN and not (Path(out_dir) / 'tripo.task.json').exists():
        raise RuntimeError(f'Tripo balance {before} is below one generation ({T.CREDITS_PER_RUN})')
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    extra = {'model_seed': int(options['seed'])} if options.get('seed') is not None else None
    model = options.get('model') or TRIPO_MODEL
    if options.get('multiview'):
        T.generate_multiview(base, 'tripo', Path(image_path), model, hdr, out_dir, bool(options.get('autofix', True)))
    else:  # cache=None: `cached_generate` has looked already
        T.generate(base, 'tripo', Path(image_path), model, hdr, out_dir, bool(options.get('autofix', True)),
                   extra=extra, cache=None)
    return out_dir / 'tripo.glb', {'region': base, 'credits': round(before - T.balance(base, hdr), 1)}


class Budget:
    """The Tripo generations this job paid for (cache hits are free), kept in <folder>/ledger.json. A request is
    written down before it is sent, so an attempt that was killed, or a later run of the same job, still counts it."""

    def __init__(self, max_calls=MAX_TRIPO_CALLS, folder: Path | None = None):
        self.max_calls, self.log = max_calls, []
        self.folder = Path(folder) if folder is not None else None
        self.reload()

    def reload(self):
        """What the child process of an attempt has added."""
        if self.folder is not None and (self.folder / 'ledger.json').exists():
            self.log = json.loads((self.folder / 'ledger.json').read_text())

    def write(self, entry: dict):
        """Add an entry, or replace the one of the same paid request."""
        same = [i for i, e in enumerate(self.log) if entry['cache'] == e['cache'] == 'miss'
                and e['cache_key'] == entry['cache_key']]
        if same:
            self.log[same[0]] = entry
        else:
            self.log.append(entry)
        if self.folder is not None:
            self.folder.mkdir(parents=True, exist_ok=True)
            part = self.folder / 'ledger.part'
            part.write_text(json.dumps(self.log, indent=1, default=str))
            part.replace(self.folder / 'ledger.json')

    def folder_of(self, entry: dict) -> Path:
        return self.folder / entry['cache_key'][:16]

    def state(self, entry: dict, folder: Path | None = None) -> str:
        """Where a request stands, read from its records (a killed attempt could not write it down): 'done' | 'failed'
        | 'refused' | 'unanswered' (sent, perhaps charged) | 'waiting' (paid for, its mesh not here yet) | 'sent' (no
        record: it never left)."""
        folder = folder or self.folder_of(entry)
        if (folder / 'tripo.glb').exists():
            return 'done'
        if entry.get('state') in ('failed', 'refused'):
            return entry['state']
        if any(folder.glob('*.started.json')):
            return 'unanswered'
        return 'waiting' if any(folder.glob('*.task.json')) else 'sent'

    def pending(self, *states) -> list[dict]:
        """The paid requests that have not brought their mesh: until they do, nothing more is bought."""
        if self.folder is None:
            return []
        return [e for e in self.log if e.get('tripo_calls') and self.state(e) in (states or ('unanswered', 'waiting'))]

    def bought(self, entry: dict) -> dict | None:
        """The purchase that brought a mesh from the same photo with the same settings."""
        if self.folder is None or not entry.get('source_sha256'):
            return None
        return next((e for e in self.log if e.get('tripo_calls') and e.get('source_sha256') == entry['source_sha256']
                     and e['options'] == entry['options'] and self.state(e) == 'done'), None)

    def credits_of(self, key: str) -> float:
        return sum(float(e.get('credits') or 0) for e in self.log if e['cache_key'] == key and e['cache'] == 'miss')

    def paid(self, key: str) -> bool:
        return any(e.get('tripo_calls') and e['cache_key'] == key for e in self.log)

    @property
    def calls(self) -> int:
        return sum(e.get('tripo_calls') or 0 for e in self.log)

    @property
    def credits(self) -> float:
        return sum(float(e.get('credits') or 0) for e in self.log)

    @property
    def left(self) -> int:
        return self.max_calls - self.calls


def cached_generate(options: dict, cache, budget: Budget, call=None, source=None):
    """A `generate` for run_job (signature generate(image, out_dir, credit_budget) → (glb, report)) that looks the
    upload up in the job's folder and in the cache first and pays (and counts) only on a miss. The paid task's records
    go to <budget folder>/<key>, the same for every attempt, so one request is never sent by two of them. While another
    paid request of the job has not brought its mesh, that one is fetched and used, and nothing more is bought.
    source: the photo the upload is made from. A later run cuts it out again, and on another processor the cut-out can
    differ in a few pixels: the same photo with the same settings is still the same purchase."""
    def generate(image_path, out_dir, _credit_budget=None):
        key = cache.key(image_path, options)
        entry = {'cache_key': key, 'options': options, 'image_sha256': sha256_file(image_path),
                 'source_sha256': source and sha256_file(source)}
        folder = budget.folder_of(entry) if budget.folder is not None else Path(out_dir)
        folder.mkdir(parents=True, exist_ok=True)
        glb = folder / 'tripo.glb'
        if glb.exists() or cache.get(key, glb):
            hit = {**entry, 'cache': 'hit', 'tripo_calls': 0}
            budget.write(hit)
            return glb, hit
        if (bought := budget.bought(entry)) is not None:
            hit = {**bought, 'cache': 'hit', 'tripo_calls': 0, 'credits': 0}
            budget.write(hit)
            return budget.folder_of(bought) / 'tripo.glb', hit
        others = [e for e in budget.pending() if e['cache_key'] != key]
        if any(budget.state(e) == 'unanswered' for e in others):
            raise RuntimeError(f'{LOST_REQUEST} ({budget.folder_of(others[0])})')
        if others:
            return fetch(others[0], image_path, budget.folder_of(others[0]))
        if budget.left <= 0 and not budget.paid(key):
            raise RuntimeError(f'Tripo budget spent: {budget.calls}/{budget.max_calls} calls this job')
        return fetch(entry, image_path, folder)

    def fetch(entry, image_path, folder):
        """Send the paid request, or go on with it when `folder` holds its records."""
        entry = {**entry, 'cache': 'miss', 'tripo_calls': 1}
        before = budget.credits_of(entry['cache_key'])  # fetched again by its id, a task costs nothing more
        T, glb = module('tripo_generate'), folder / 'tripo.glb'
        budget.write({**entry, 'state': 'sent'})
        try:
            made, rep = (call or tripo_call)(image_path, folder, entry['options'])
        except Exception as e:
            state = 'failed' if isinstance(e, T.TripoTaskFailed) else 'refused' if isinstance(e, T.TripoRefused) \
                else budget.state(entry, folder)
            charged = any(folder.glob('*.task.json')) or state == 'unanswered'
            budget.write({**entry, 'state': state, 'tripo_calls': int(charged)})
            raise
        if Path(made) != glb:
            shutil.copy(made, glb)
        done = {**entry, **rep, 'credits': before + float(rep.get('credits') or 0), 'state': 'done'}
        budget.write(done)
        cache.put(entry['cache_key'], glb, {k: entry[k] for k in ('options', 'image_sha256')} | rep)
        return glb, done
    return generate


# ---------------------------------------------------------------- the strategy ladder

@dataclass
class Best:
    """The attempt closest to a delivery: what the next strategies start from, and what an escalation reports."""
    attempt: int
    verdict: V.Verdict
    glb: Path | None
    tripo_options: dict


@dataclass
class Context:
    base: dict                      # run_job inputs of the order (photo, ring_size, karat, ...)
    photo: Path                     # the customer's original photo (the design judge always uses this one)
    job_dir: Path
    cache: TripoCache
    budget: Budget
    run_params: set                 # parameters the current run_job accepts
    given_glb: Path | None = None   # the mesh the job was given (no Tripo call)
    best: Best | None = None
    heavy: object = field(default=lambda fn: fn())  # runs image work of a plan (in a child process, when attempts are)

    @property
    def last(self) -> V.Verdict:
        return self.best.verdict

    @property
    def glb(self) -> Path | None:
        return (self.best.glb if self.best else None) or self.given_glb

    @property
    def tripo_options(self) -> dict:
        return self.best.tripo_options if self.best else dict(FIRST_OPTIONS)


FIRST_OPTIONS = {'autofix': True, 'seed': None}


@dataclass
class Strategy:
    name: str
    targets: tuple                  # verify checks this strategy can fix
    tripo_calls: int                # worst-case paid calls (0 on a cache hit)
    what: str                       # one line for job_report.json and the docs
    plan: object                    # fn(ctx, attempt_dir) → run_job kwargs (overrides), or raises Unavailable
    weight_side: str | None = None  # 'under' | 'over': the weight failure this strategy can fix

    def wanted(self, ctx: Context) -> bool:
        failing = set(ctx.last.failing)
        if self.tripo_calls and 'job' not in failing:  # no credits for a check that could not run
            failing -= set(unverifiable(ctx.last))
        hits = set(self.targets) & failing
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
    if ctx.budget.pending('unanswered'):
        raise Unavailable(LOST_REQUEST)
    options = {**ctx.tripo_options, **opts}
    return {'glb': None}, options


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
    (attempt_dir / 'input').mkdir(parents=True, exist_ok=True)
    out = attempt_dir / 'input' / f'reprocessed_{tried}.png'
    ctx.heavy(lambda: P.preprocess(ctx.photo, **var).image.save(out))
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
    seed = (ctx.tripo_options.get('seed') or 0) + 7919 * (1 + len(ctx.budget.log))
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
    """Switch the holder style for the stone type: the policy's next allowed holder. Never by leaving the seat out: a
    stone without a seat is not a holder."""
    _need_params(ctx, 'holder')
    return {'glb': ctx.glb, 'holder': 'next', '_note': 'holder: next allowed for the stone type'}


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
              'judge', 'floor', 'changes', 'extra_photos', 'views', 'multiview_views', 'detail_reading', 'gold_colour',
              'design', 'cad_only', 'tripo_budget')


def cad_inputs_key(kw: dict, sketch=None) -> str | None:
    """A full-CAD attempt's inputs as one key (None for a mesh-path attempt): files by path, size and mtime, the
    understanding provider by its type, everything else by value. sketch: the settings of the 3D sketch this attempt
    asks for when no new one can be bought any more (the same settings then give the same sketch, or again none)."""
    if not kw.get('cad') or (kw.get('glb') is None and kw.get('intent') is None and sketch is None):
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
    keyed['sketch'] = norm(sketch) if kw.get('glb') is None else None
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
    if not first.passed:  # (an attempt that is built again keeps nothing for the renderer)
        inp.unlink(missing_ok=True)
        return first, f"not rendered: {', '.join(first.failing)} failed first"
    if not render:
        return first, RENDER_PENDING
    if not inp.exists():
        return _judged(adir, verifier, photo, vision, vision_key), CHECK_RENDERED
    J.render_check(adir)
    full = _judged(adir, verifier, photo, vision, vision_key)
    kw = rerender_kwargs(full.get('render_quality')) if full.failing == ['render_quality'] else {}
    if kw:
        J.render_check(adir, kw)
        full = _judged(adir, verifier, photo, vision, vision_key)
    return full, CHECK_RENDERED + (f', again with {kw}' if kw else '')


JUDGE_WAITS = judge.WAITS


def _judged(adir: Path, verifier, photo, vision, vision_key):
    """The full verdict. When the live judge could not be asked (an outage, not a "no"), it is asked again; recorded
    judgments (their provider holds `data`) never change."""
    verdict = verifier(adir, photo=photo, vision=vision, vision_key=vision_key)
    for wait in JUDGE_WAITS if vision is not None and not hasattr(vision, 'data') else ():
        if 'design_match' not in unverifiable(verdict):
            break
        time.sleep(wait)
        verdict = verifier(adir, photo=photo, vision=vision, vision_key=vision_key)
    return verdict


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


def unverifiable(verdict: V.Verdict) -> list[str]:
    """The failing checks that could not run: nobody knows whether the piece is wrong."""
    return [c.name for c in verdict.checks if not c.ok and (c.data or {}).get('unverifiable')]


def only_unjudged(verdict: V.Verdict) -> bool:
    """Everything that could be measured passed; only the look at the renders is missing. No rebuild answers that."""
    return bool(verdict.failing) and set(verdict.failing) <= set(unverifiable(verdict)) & set(RENDER_CHECKS)


def rank(verdict: V.Verdict) -> tuple[int, int]:
    """How far an attempt is from a delivery, lowest first. What fails on the metal counts before what fails on the
    renders: an attempt whose metal fails is not rendered, so its verdict does not list the render checks."""
    looks = sum(c in RENDER_CHECKS for c in verdict.failing)
    return len(verdict.failing) - looks, looks


def _verdict_record(v: V.Verdict) -> dict:
    return {'passed': v.passed, 'failing': v.failing,
            'checks': {c.name: {'status': c.status, 'reason': c.reason} for c in v.checks}}


def guarded_job(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *,
                glb=None, vision=None, vision_key=None, runner=None, verifier=None, cache=None,
                max_tripo_calls=MAX_TRIPO_CALLS, max_attempts=MAX_ATTEMPTS, ladder=LADDER, record_regression=True,
                escalate=True, max_escalation_attempts=MAX_ESCALATION_ATTEMPTS,
                escalation_tripo_calls=ESCALATION_TRIPO_CALLS, max_seconds=None, final_render=True,
                deadline: Deadline | None = None, isolate: bool | None = None, resume=False, **job_kwargs) -> dict:
    """run_job → verify → (strategy → run_job → verify)* → (escalation strategy → run_job → verify)*
    → delivered | escalated. Returns the guarded report (also <job_dir>/job_report.json). The delivered files are
    in <job_dir>/delivery. max_tripo_calls=0 (regression and launch-gate runs) keeps the escalation at 0 too.
    deadline: the job's one hour (engine/deadline.py), started here when not given. No step begins after its time, and
    what runs then is killed: the job ends as `escalated` with its work kept, never with an unverified delivery.
    max_seconds: no new attempt starts after this much wall time, when that is sooner.
    isolate: each attempt runs in a process of its own, which is what makes the kill possible (default: always, except
    with a test's own runner or verifier).
    resume: go on with the unfinished job in job_dir (`GuardedRun.restore`).
    final_render=False (the scoreboard before GPU renders, Phase 0): the catalogue render never runs; an attempt
    whose other checks all pass ends the job as `render_pending` (no delivery, no charge), with the render checks
    (RENDER_CHECKS) listed as pending, never as passed."""
    # the catalogue render (about 2 h of Cycles on 4 cores) runs only on an attempt whose other checks all passed
    # (#361): the default job and verifier only, a test's own runner or verifier keeps the one-pass verify
    own = runner is None and verifier is None
    runner = runner or default_runner()
    params = _params(runner)
    defer = own and 'render' in params
    if not final_render and not defer:
        raise ValueError('final_render=False needs the deferred render (the default job and verifier)')
    photo = Path(photo)
    job_dir = Path(job_dir or ROOT / 'jobs' / photo.stem)
    job_dir.mkdir(parents=True, exist_ok=True)
    isolate = own if isolate is None else isolate
    budget = Budget(max_tripo_calls, job_dir / 'tripo')
    ctx = Context(base={'photo': photo, 'ring_size': ring_size, 'karat': karat, 'weight_version': weight_version,
                        'stone_type': stone_type, **job_kwargs},
                  photo=photo, job_dir=job_dir, cache=cache or default_cache(), budget=budget, run_params=params,
                  given_glb=Path(glb) if isinstance(glb, (str, Path)) else None)
    report = {'design': job_kwargs.get('design', photo.stem), 'photo': photo.name,
              'photo_sha256': sha256_file(photo),
              'order': {'ring_size': ring_size, 'karat': karat, 'weight_version': weight_version,
                        'stone_type': stone_type},
              'job_kwargs': {k: v for k, v in job_kwargs.items() if isinstance(v, (str, int, float, bool))},
              'vision': {'provider': getattr(vision, 'name', None), 'key': vision_key},
              'budget': {'max_tripo_calls': max_tripo_calls, 'max_attempts': max_attempts,
                         'max_escalation_attempts': max_escalation_attempts if escalate else 0},
              'engine': gate_rules.engine_tree(), 'attempts': [], 'status': 'running'}
    run = GuardedRun(ctx=ctx, report=report, runner=runner, verifier=verifier or V.verify, vision=vision,
                     vision_key=vision_key, deadline=deadline or Deadline.start(), isolate=isolate, defer=defer,
                     final_render=final_render, max_seconds=max_seconds, ladder=ladder, cap=max_attempts,
                     escalation_cap=max_escalation_attempts if escalate else 0,
                     escalation_tripo_calls=escalation_tripo_calls if max_tripo_calls > 0 else 0,
                     first_glb=glb)
    run.go(resume)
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
            run.write()
    if report['status'] == 'escalated':
        E = module('escalate')
        if E is not None:  # drafted here, opened by the workflows (one issue per building block)
            report['follow_up'] = E.follow_up_issue(report, job_kwargs.get('blocks'))
            run.write()
    return report


@dataclass
class GuardedRun:
    """The attempts of one guarded job, in order, until one is delivered or nothing more can be tried in time."""
    ctx: Context
    report: dict
    runner: object
    verifier: object
    vision: object
    vision_key: str | None
    deadline: Deadline
    isolate: bool
    defer: bool                      # the renders wait for the other checks (#361)
    final_render: bool
    max_seconds: float | None
    ladder: tuple
    cap: int
    escalation_cap: int
    escalation_tripo_calls: int
    first_glb: object                # the mesh(es) attempt 0 was given
    phase: str = 'base'
    runs: int = 0                    # attempts of this phase
    tried: set = field(default_factory=set)
    cad_seen: dict = field(default_factory=dict)  # full-CAD attempts: their inputs -> the attempt that built them

    def __post_init__(self):
        self.t0 = time.time()
        self.ctx.heavy = lambda fn: self.contained(fn, self.deadline.build_by, None)

    def write(self):
        (self.ctx.job_dir / 'job_report.json').write_text(json.dumps(self.report, indent=1, default=str))

    def folder(self, n: int) -> Path:
        return self.ctx.job_dir / 'attempts' / f'{n:02d}'

    def contained(self, fn, by: float, folder: Path | None):
        """fn() within its time, in a process of its own when attempts are isolated. Stopped when it was not."""
        if self.isolate:
            return watched(fn, by, folder)
        try:
            return fn()
        except OutOfTime as e:
            raise Stopped(str(e), out_of_time=True) from e

    def go(self, resume: bool):
        strategy, overrides = None, {'glb': self.first_glb}
        going = True
        if resume and (self.ctx.job_dir / 'job_report.json').exists():
            going, strategy, overrides = self.restore()
        while going:
            if strategy is not None:
                overrides = self.planned(strategy)
            if overrides is not None:
                going = self.attempt(strategy, overrides)
            strategy = self.pick() if going else None
            going = strategy is not None
        if self.report['status'] not in ('delivered', 'declined', 'render_pending'):
            self.report.update(escalated(self.ctx, self.report))
        budget = self.ctx.budget
        self.report['tripo'] = {'calls': budget.calls, 'credits': budget.credits, 'log': budget.log}
        self.report['seconds'] = round(time.time() - self.t0, 1)
        self.report['time'] = time_report(self.ctx.job_dir, self.deadline)
        self.write()

    def pick(self):
        """The next strategy of the current phase; at the end of the base ladder, the escalation ladder."""
        if why := self.no_time():
            self.report['stopped'] = why
            return None
        if self.ctx.glb is None and self.ctx.budget.pending('unanswered'):  # no mesh, and none may be bought
            self.report['stopped'] = LOST_REQUEST
            return None
        s = next_strategy(self.ctx, self.ladder, self.tried, self.ctx.budget) if self.runs < self.cap else None
        if s is None and self.phase == 'base' and self.escalation_cap > 0 and self.ctx.best:
            self.escalate()
            s = next_strategy(self.ctx, self.ladder, self.tried, self.ctx.budget)
        return s

    def escalate(self):
        self.phase, self.ladder = 'escalation', escalation_ladder(_spec(self.ctx))
        self.cap, self.runs = self.escalation_cap, 0
        self.ctx.budget.max_calls += self.escalation_tripo_calls
        self.report['escalation'] = {'started_at_attempt': len(self.report['attempts']),
                                     'ladder': [x.name for x in self.ladder]}

    def no_time(self) -> str | None:
        """Why no new attempt may start: one as quick as the quickest so far must still end inside the hour."""
        now = time.time()
        if self.max_seconds is not None and now - self.t0 > self.max_seconds:
            return f'time budget {self.max_seconds} s spent'
        took = [a['seconds'] for a in self.report['attempts'] if a.get('seconds') is not None]
        if now >= self.deadline.build_by or now + min(took, default=0) > self.deadline.stl_by:
            return f'the time is nearly over ({now - self.deadline.started:.0f} s): another attempt would not end in it'
        return None

    def planned(self, strategy) -> dict | None:
        """The run_job inputs `strategy` changes, or None when it cannot run (recorded, at no cost)."""
        n = len(self.report['attempts'])
        self.folder(n).mkdir(parents=True, exist_ok=True)
        try:
            return strategy.plan(self.ctx, self.folder(n))
        except Unavailable as e:
            status, why = 'unavailable', str(e)
        except (Stopped, ChildFailed) as e:  # the image work of the plan itself
            status, why = 'failed', str(e)
        self.report['attempts'].append({'attempt': n, 'strategy': strategy.name, 'phase': self.phase,
                                        'status': status, 'reason': why, 'tripo_calls': 0})
        self.write()
        return None

    def attempt(self, strategy, overrides: dict) -> bool:
        """Build and verify one attempt -> whether another may follow."""
        n, adir, budget = len(self.report['attempts']), self.folder(len(self.report['attempts'])), self.ctx.budget
        rec = {'attempt': n, 'strategy': strategy.name if strategy else 'initial', 'phase': self.phase,
               'what': strategy.what if strategy else 'the job as engine/job.py runs it',
               'note': overrides.pop('_note', None)}
        options = overrides.pop('_options', None) or self.ctx.tripo_options
        base = {**self.ctx.base, **overrides}
        base['generate'] = cached_generate(options, self.ctx.cache, budget, source=base['photo'])
        kw = {k: v for k, v in base.items() if not k.startswith('_')}
        if self.defer:
            kw['render'] = False
        kw['clock'] = StepClock(adir, self.deadline.build_by)
        kw = {k: v for k, v in kw.items() if k in self.ctx.run_params}
        self.report['attempts'].append(rec)
        key = cad_inputs_key(kw, options if budget.left <= 0 else None)
        if key is not None and key in self.cad_seen:  # the CAD build would be identical: never re-run it (#66)
            rec.update(status='skipped', reason=f'identical CAD inputs (attempt {self.cad_seen[key]})', tripo_calls=0)
            self.write()
            return True
        if key is not None:
            self.cad_seen[key] = n
        self.runs += 1
        calls0, ta = budget.calls, time.time()
        rec.update(status='running', tripo_options=options, knobs={k: overrides[k] for k in STICKY if k in overrides})
        self.write()
        out = self.built(adir, kw)
        budget.reload()
        rec['tripo_calls'] = budget.calls - calls0
        rec['seconds'] = round(time.time() - ta, 1)
        rec['run'] = out['run']
        if out.get('declined') is not None and kw['photo'] == self.ctx.photo:
            # photo quality (engine/photo_gate.py): ask for a better photo, never retry
            rec.update(status='declined', requests=out['declined'])
            self.report.update(status='declined', deliver=False, charge=False, requests=out['declined'],
                               customer_message=' '.join(out['declined']))
            return False
        return self.settle(rec, out)

    def built(self, adir: Path, kw: dict) -> dict:
        """run_job and its verdict: {'run', 'declined' | 'verdict', 'render', 'out_of_time'}. A run that crashed or was
        stopped is a failed attempt; what it left is still verified while there is time."""
        def work():
            try:
                self.runner(job_dir=adir, **kw)
                run = 'ok'
            except Exception as e:  # a crashed attempt is a failed attempt
                run = f'{type(e).__name__}: {e}'[:400]
            declined = _declined(adir)
            return {'run': run, 'declined': declined} if declined is not None else {'run': run, **self.judge(adir)}
        try:
            return self.contained(work, self.deadline.stl_by, adir)
        except (Stopped, ChildFailed) as e:
            why, over, step = str(e), getattr(e, 'out_of_time', False), getattr(e, 'step', None)
        if over and _complete(adir):  # built, and stopped while it was rendered or judged
            return {'run': 'ok', 'out_of_time': why}
        _mark_stopped(adir, why, step)
        return {'run': why, 'out_of_time': why} if over else {'run': why, **self.judged(adir)}

    def judge(self, adir: Path) -> dict:
        """The verdict on what is in the attempt's folder."""
        with StepClock(adir, self.deadline.stl_by).step('check'):
            seen = self.ctx.photo, self.vision, self.vision_key
            if self.defer:
                verdict, render = _verify_then_render(adir, self.verifier, *seen, self.final_render)
                return {'verdict': verdict, 'render': render}
            return {'verdict': _judged(adir, self.verifier, *seen)}

    def judged(self, adir: Path) -> dict:
        """`judge` on its own, for an attempt that is already built."""
        try:
            return self.contained(lambda: self.judge(adir), self.deadline.stl_by, adir)
        except Stopped as e:
            if e.out_of_time:
                return {'out_of_time': str(e)}
            return {'verdict': V.Verdict([V.Check('job', V.FAIL, f'the checks stopped: {e}')])}

    def settle(self, rec: dict, out: dict) -> bool:
        """Record an attempt's outcome -> whether another may follow."""
        report, n = self.report, rec['attempt']
        adir = self.folder(n)
        if out.get('out_of_time'):
            rec.update(status='out_of_time', reason=out['out_of_time'])
            report['stopped'] = out['out_of_time']
            if _complete(adir):
                report['resume'] = {'do': 'judge', 'attempt': n}
            self.write()
            return False
        if out.get('declined') is not None:  # our own reworked copy of a photo that was accepted
            rec.update(status='failed', reason="the photo check did not take the engine's own copy of the photo")
            self.write()
            return True
        verdict = out['verdict']
        rec.update(status='passed' if verdict.passed else 'failed', verify=_verdict_record(verdict))
        (adir / 'verify.json').write_text(json.dumps(verdict.to_dict(), indent=1))  # what `restore` reads
        if 'render' in out:
            rec['render'] = out['render']
        self.compare(rec, verdict)
        self.write()
        unread = _reading_failed(adir)
        if unread is not None and not verdict.passed:  # no strategy rebuilds a reading: escalate now, no Tripo spend
            rec['reading'] = report['reading'] = unread
            return False
        category = (_job_report(adir).get('cad_escalation') or {}).get('no_builder_for')
        if category and not verdict.passed:  # no strategy brings a builder: a person makes it, or a newer engine
            report['stopped'] = f'the full CAD has no builder for a {category} yet'
            return False
        if only_unjudged(verdict):  # nobody could look: ask again later, build nothing
            report['stopped'] = f"not judged: {'; '.join(c.reason for c in verdict.checks if not c.ok)}"
            report['resume'] = {'do': 'judge', 'attempt': n}
            return False
        if not verdict.passed:
            return True
        if rec.get('render') == RENDER_PENDING:
            report.update(status='render_pending', deliver=False, charge=False, pending_attempt=n,
                          pending=list(RENDER_CHECKS))
            return False
        report.update(status='delivered', delivered_attempt=n, deliver=True, charge=True,
                      verified_after_s=round(time.time() - self.deadline.started, 1))
        self.write()
        self.pictures(adir)
        return False

    def compare(self, rec: dict, verdict: V.Verdict):
        """Keep the attempt closest to a delivery, with its mesh and the knobs that helped."""
        glb, best = _attempt_glb(self.folder(rec['attempt'])), self.ctx.best
        closer = best is None or rank(verdict) < rank(best.verdict)
        if not closer and not (rank(verdict) == rank(best.verdict) and best.glb is None and glb is not None):
            return
        if best is not None and closer and rec['knobs']:
            self.ctx.base.update(rec['knobs'])  # this attempt helped: later attempts build on its regions, recipe, parts
            rec['kept'] = sorted(rec['knobs'])
        self.ctx.best = Best(rec['attempt'], verdict, glb or (best.glb if best else None), rec['tripo_options'])

    def pictures(self, adir: Path):
        """The verified attempt's catalogue pictures, then the delivery folder. They can only add to it: pictures that
        do not get ready in time are listed as missing, and `resume` makes the rest."""
        if self.defer:
            try:
                made = self.contained(lambda: _catalogue_renders(adir), self.deadline.pictures_by, None)
            except (Stopped, ChildFailed) as e:
                made = {'status': 'incomplete', 'why': str(e)}
            self.report['catalogue_renders'] = made
            if made['status'] == 'incomplete':
                self.report['resume'] = {'do': 'pictures', 'attempt': int(adir.name)}
        _promote(adir, self.ctx.job_dir / 'delivery')

    def restore(self):
        """Go on with the unfinished job in job_dir -> (whether an attempt follows, its strategy, its inputs). The
        paid meshes and the ledger are in the folder already. A verified attempt only gets its missing pictures; a
        finished one that nobody could judge is judged; a ladder that ran out of time goes on where it was. A newer
        engine builds again from the best mesh, with the whole ladder before it."""
        old = json.loads((self.ctx.job_dir / 'job_report.json').read_text())
        todo = old.get('resume') or {}
        same = old.get('engine') is not None and old['engine'] == self.report['engine']
        self.report['attempts'] = attempts = old.get('attempts') or []
        self.report['resumed'] = [*(old.get('resumed') or []), {'at_attempt': len(attempts), 'do': todo.get('do') or 'ladder',
                                                                'same_engine': same}]
        for rec in attempts:
            verdict = _saved_verdict(self.folder(rec['attempt'])) if rec.get('verify') else None
            if verdict is not None:
                self.compare(rec, verdict)
        if todo.get('do') == 'pictures':
            self.report.update({k: old[k] for k in ('status', 'delivered_attempt', 'deliver', 'charge', 'verified_after_s')})
            self.pictures(self.folder(todo['attempt']))
            return False, None, None
        if same:
            cut = ('out_of_time', 'running')
            done = [a for a in attempts if a['status'] not in cut or a['attempt'] == todo.get('attempt')]
            self.tried = {a['strategy'] for a in done}
            if any(a['phase'] == 'escalation' for a in attempts):
                self.escalate()
            self.runs = sum(a['phase'] == self.phase and 'run' in a for a in done)
        if todo.get('do') == 'judge':
            rec = attempts[todo['attempt']]
            going = self.settle(rec, self.judged(self.folder(todo['attempt'])))
            strategy = self.pick() if going else None
            return strategy is not None, strategy, None
        fetch = self.ctx.glb is None and self.ctx.budget.pending()  # its first mesh is paid for: go and get it
        if same and 'initial' in self.tried and self.ctx.best and not fetch:
            strategy = self.pick()
            return strategy is not None, strategy, None
        return True, None, {'glb': self.ctx.glb or self.first_glb}


def _complete(adir: Path) -> bool:
    """run_job reached its end: the files are there, whatever the checks will say of them."""
    return _job_report(adir).get('status') in ('ok', 'partial')


def _mark_stopped(adir: Path, why: str, step: dict | None):
    """run_job could not say how it ended: its report does, with the step it ended in."""
    r = _job_report(adir)
    r.update(status='failed', error=why)
    r.setdefault('steps', [])
    if step:
        r['steps'].append({'step': step['step'], 'status': 'failed', 'verdict': 'fail', 'report': why,
                           'seconds': round(time.time() - step['started'], 2)})
    adir.mkdir(parents=True, exist_ok=True)
    (adir / 'job_report.json').write_text(json.dumps(r, indent=1))


def _saved_verdict(adir: Path) -> V.Verdict | None:
    f = adir / 'verify.json'
    return V.Verdict([V.Check(**c) for c in json.loads(f.read_text())['checks']]) if f.exists() else None


def time_report(job_dir: Path, deadline: Deadline) -> dict:
    """Where the hour went: every step's total over the attempts, against the longest it may take once."""
    steps: dict[str, dict] = {}
    for f in sorted(job_dir.glob('attempts/*')):
        for s in _job_report(f).get('steps') or []:
            t = steps.setdefault(s['step'], {'runs': 0, 'seconds': 0.0, 'limit_s': step_limit(s['step'])})
            t['runs'] += 1
            t['seconds'] = round(t['seconds'] + (s.get('seconds') or 0), 2)
    return {**deadline.summary(), 'steps': steps}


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
    # the closest attempt (`rank`, earliest on a tie) names what is still missing: a later
    # escalation attempt that broke more (e.g. a crashed shank rebuild) must not hide it
    v = ctx.best.verdict if ctx.best else None
    failing = v.failing if v is not None else ['job']
    E = module('escalate')
    out = {'status': 'escalated', 'deliver': False, 'charge': False, 'failing': failing,
           'best_attempt': ctx.best.attempt if ctx.best else None,
           'failing_last': next((a['verify']['failing'] for a in reversed(report['attempts']) if a.get('verify')), ['job']),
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


def _job_report(adir: Path) -> dict:
    """run_job's own report of an attempt, {} when it wrote none."""
    try:
        return json.loads((Path(adir) / 'job_report.json').read_text())
    except FileNotFoundError:
        return {}


def _declined(adir: Path) -> list[str] | None:
    """The photo gate's requests when run_job declined this attempt's photo, else None."""
    r = _job_report(adir)
    return list(r.get('requests') or []) if r.get('status') == 'declined' else None


def _reading_failed(adir: Path) -> dict | None:
    """run_job's escalation when the photo could not be read (#285), else None. The ladder retries the mesh, the
    regions and the render; none of them gives the job its DesignSpec, so a retry would only spend Tripo credits."""
    r = _job_report(adir)
    e = r.get('escalation') if r.get('status') == 'escalated' else None
    return e if isinstance(e, dict) and e.get('reason') == 'reading' else None


def _attempt_glb(adir: Path) -> Path | None:
    """The mesh this attempt was built on. A resumed job may stand in another folder than the one the report names."""
    st = next((s for s in _job_report(adir).get('steps') or [] if s.get('step') == 'image_to_3d'), None)
    chosen = ((st or {}).get('report') or {}).get('chosen') if isinstance((st or {}).get('report'), dict) else None
    if not chosen:
        return None
    here = adir.parents[1] / 'tripo' / Path(chosen).parent.name / Path(chosen).name
    return next((p for p in (Path(chosen), here) if p.exists()), None)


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
    ap.add_argument('--karat', required=True)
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
              importlib.import_module('card_judge').CardJudge() if a.anthropic else None)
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
