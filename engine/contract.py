"""Phase 5: the engine side of web/ENGINE_CONTRACT.md. One stage of a customer's design job, started by the web app's
`workflow_dispatch` of .github/workflows/engine.yml, reported back by callbacks.

usage (what engine.yml runs; inputs arrive through env, never interpolated into the shell):
    uv run python engine/contract.py --job-id J --stage analyze|variations|build --photo-url URL \
        --params '{"attempt": 1, ...}' --callback-url URL [--work jobs/J]
    ENGINE_CALLBACK_SECRET   the callback bearer secret (a repository secret, referenced by name only)
    GITHUB_TOKEN, GITHUB_REPOSITORY   where build/variation files are published (release `job-<job_id>`)

Stages (contract §3), each calling the module that owns the work; nothing here re-implements it:
    analyze     photo_gate.check_many → understand → recommend → stone_policy.options_for → weight.estimate
    variations  understand → variations.run_job → variations.to_contract
    build       retry.guarded_job (job.run_job → verify → retry ladder → escalation), then the delivered files

Callbacks (contract §2): `running` at each pipeline step (plain-language `step`), then EXACTLY ONE terminal
callback (`done`, `failed`, `finalizing` or `needs_attention`), every one echoing `job_id`, `stage`, `attempt`.
- A photo too poor to use is the only decline: `needs_attention` with `result.needs_attention.photo = true`.
- A build that verify has not passed after its retries is `finalizing` (retry.callback_body): no files, no charge.
- An uncaught exception is `failed` with a plain message (the traceback stays in the workflow log).

Development knobs the web app never sends (ledger #35: no Anthropic key during development):
    params.spec_key   replay a recorded DesignSpec reading; without it a photo whose sha256 is recorded in
                      analysis/understanding or analysis/bench_complex readings is replayed, else the Anthropic
                      reader runs (needs ANTHROPIC_API_KEY)
    params.glb_url    reuse a Tripo GLB (no credits), e.g. a tripo-cache or gate-meshes release asset
    params.judgments + params.judgment_key   recorded vision judgments for verify's design match
    params.max_tripo_calls   0 for runs that must spend no credits (default retry.MAX_TRIPO_CALLS)
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import sys
import threading
import time
import traceback
import urllib.request
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ROOT / 'tools'))

STAGES = ('analyze', 'variations', 'build')
TERMINAL = ('done', 'failed', 'finalizing', 'needs_attention')
MAX_BODY = 4 * 1024 * 1024        # contract §2: the callback body stays under 4 MB
INLINE_MAX = 512 * 1024           # files inlined as data_base64 only when this small
NAME_RE = re.compile(r'[^A-Za-z0-9._-]')
READINGS = (ROOT / 'analysis' / 'understanding' / 'readings.json',
            ROOT / 'analysis' / 'bench_complex' / 'readings.json')
FAILED_MESSAGE = "Something went wrong on our side while working on your design. Please try again in a few minutes."
# job.py step → what the customer reads while it runs (≤ 140 chars)
STEP_PLAIN = {
    'photo_gate': 'Checking your photo', 'preprocess': 'Preparing your photo', 'understand': 'Reading your design',
    'recipe': 'Planning the construction', 'recommend': 'Working out every dimension',
    'stone_options': 'Choosing the stone holders', 'image_to_3d': 'Building the 3D model',
    'repair': 'Cleaning up the 3D model', 'canonicalise': 'Sizing the piece', 'symmetry': 'Balancing both sides',
    'shank': 'Fitting the band to your size', 'seats': 'Adding stone holders', 'gallery': 'Finishing the setting',
    'regions': 'Rebuilding the fine details', 'lighten': 'Optimising the gold weight',
    'castability': 'Checking that it casts cleanly in gold', 'render': 'Rendering photos of your design',
    'export': 'Preparing the factory files', 'judge': 'Comparing the design with your photo',
}
LOOK_DEV_PRESETS = ('preview', 'check')  # engine/render.py LOOK_DEV_PRESETS (test_render_step keeps them equal)
PIECE_TYPES = ('ring', 'bracelet', 'bangle', 'necklace', 'pendant', 'earrings')
NEEDS_SIZE = ('ring', 'bracelet', 'bangle', 'necklace')
# stone_policy's price words → the contract's `$`…`$$$$` (§3 analyze); the word is kept as `price_label`
PRICE_TIER = {'budget': '$', 'budget-mid': '$$', 'mid': '$$', 'mid-premium': '$$$', 'premium': '$$$',
              'luxury': '$$$$'}


# ---------------------------------------------------------------- callbacks

class Callbacks:
    """POSTs contract callbacks; keeps a log (written to callbacks.json by the CLI). Exactly one terminal."""

    def __init__(self, url, job_id, stage, attempt, secret=None, post=None, tries=4):
        self.url, self.job_id, self.stage, self.attempt = url, job_id, stage, attempt
        self.secret = secret if secret is not None else os.environ.get('ENGINE_CALLBACK_SECRET', '')
        self.post, self.tries = post or http_post, tries
        self.log, self.terminal = [], None
        self._lock = threading.Lock()

    def send(self, status, **fields) -> dict:
        body = {'job_id': self.job_id, 'stage': self.stage, 'attempt': self.attempt, 'status': status,
                **{k: v for k, v in fields.items() if v is not None}}
        with self._lock:
            if self.terminal is not None:
                raise RuntimeError(f'a terminal callback ({self.terminal}) was already sent')
            data = json.dumps(body, default=str).encode()
            if len(data) > MAX_BODY:
                raise ValueError(f'callback body {len(data)} B is over the contract 4 MB')
            if status in TERMINAL:
                self.terminal = status
            t0, resp, err = time.time(), None, None
            for i in range(self.tries):
                try:
                    resp = self.post(self.url, data, {'Content-Type': 'application/json',
                                                      'Authorization': f'Bearer {self.secret}'})
                    if resp[0] != 422:  # 422: the app could not fetch a file yet → retry the callback
                        break
                except OSError as e:  # network: retry; a terminal callback must arrive
                    err = f'{type(e).__name__}: {e}'
                time.sleep(min(2 ** i, 8) if i + 1 < self.tries else 0)
            self.log.append({'t': round(t0, 3), 'status': status, 'step': body.get('step'),
                             'bytes': len(data), 'http': resp[0] if resp else None, 'error': None if resp else err})
        return body

    def running(self, step, progress=None):
        return self.send('running', step=step[:140], progress=None if progress is None else round(progress, 3))


def http_post(url, data: bytes, headers: dict):
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def download(url, dest: Path) -> Path:
    """Plain GET, no headers (contract §1: the photo URL is signed). file:// works too (tests, local runs)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=120) as r, open(dest, 'wb') as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    return dest


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def safe_name(name: str) -> str:
    """contract §2: files[].name is [A-Za-z0-9._-], at most 120 chars."""
    n = NAME_RE.sub('_', name)
    if len(n) > 120:
        stem, dot, ext = n.rpartition('.')
        n = (stem[:119 - len(ext)] + '.' + ext) if dot else n[:120]
    return n


# ---------------------------------------------------------------- files

class InlinePublisher:
    """Files as data_base64 (tests, and small files when no release can be written)."""

    def publish(self, files: list[dict]) -> list[dict]:
        out = []
        for f in files:
            raw = Path(f['path']).read_bytes()
            if len(raw) > INLINE_MAX:
                raise ValueError(f"{f['name']}: {len(raw)} B is too big to inline; publish to a release")
            out.append({'name': f['name'], 'data_base64': base64.b64encode(raw).decode()})
        return out


class ReleasePublisher:
    """Files as assets of the release `job-<job_id>` of this (private) repo, linked by the API asset URL, which the
    app downloads with its GITHUB_TOKEN (contract §2)."""

    def __init__(self, job_id, repo=None, token=None, api='https://api.github.com',
                 uploads='https://uploads.github.com'):
        self.tag = safe_name(f'job-{job_id}')
        self.repo = repo or os.environ.get('GITHUB_REPOSITORY', 'ahmadmhdnabilalzain-bot/jewelrycad-hybrid')
        self.token = token or os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
        self.api, self.uploads = api, uploads

    def _req(self, method, url, data=None, ctype='application/json'):
        import requests
        h = {'Authorization': f'Bearer {self.token}', 'Accept': 'application/vnd.github+json',
             'X-GitHub-Api-Version': '2022-11-28'}
        if data is not None:
            h['Content-Type'] = ctype
        return requests.request(method, url, headers=h, data=data, timeout=300)

    def release(self) -> dict:
        r = self._req('GET', f'{self.api}/repos/{self.repo}/releases/tags/{self.tag}')
        if r.status_code == 200:
            return r.json()
        r = self._req('POST', f'{self.api}/repos/{self.repo}/releases',
                      json.dumps({'tag_name': self.tag, 'name': self.tag, 'prerelease': True,
                                  'body': 'Files of one web-app design job (engine/contract.py). The app copies '
                                          'them into its own storage; this release can be deleted afterwards.'}))
        r.raise_for_status()
        return r.json()

    def publish(self, files: list[dict]) -> list[dict]:
        rel = self.release()
        have = {a['name']: a for a in rel.get('assets', [])}
        out = []
        for f in files:
            if f['name'] in have:  # a re-run of the same attempt: replace the asset
                self._req('DELETE', f"{self.api}/repos/{self.repo}/releases/assets/{have[f['name']]['id']}")
            r = self._req('POST', f"{self.uploads}/repos/{self.repo}/releases/{rel['id']}/assets?name={f['name']}",
                          Path(f['path']).read_bytes(), 'application/octet-stream')
            r.raise_for_status()
            out.append({'name': f['name'], 'url': f"{self.api}/repos/{self.repo}/releases/assets/{r.json()['id']}"})
        return out


# ---------------------------------------------------------------- the order

def size_of(params: dict):
    """contract `params.size` → the engine's size: ring {'id_mm'|'us'}, length → mm, none → None."""
    s = params.get('size') or {'kind': 'none'}
    kind = s.get('kind', 'none')
    if kind == 'ring':
        if s.get('inner_diameter_mm'):
            return {'id_mm': float(s['inner_diameter_mm'])}
        if s.get('us_size') is not None:
            return {'us': float(s['us_size'])}
        if s.get('system', '').upper() == 'EU' and s.get('value'):
            return {'eu': float(s['value'])}
        if s.get('system', '').upper() == 'US' and s.get('value'):
            return {'us': float(s['value'])}
        raise ValueError(f'ring size without a diameter or US size: {s}')
    if kind == 'length':
        if s.get('length_mm'):
            return {'length_mm': float(s['length_mm'])}
        mm = {'mm': 1, 'cm': 10, 'in': 25.4}[s.get('unit', 'mm')]
        return {'length_mm': float(s['value']) * mm}
    return None


def karat_of(params: dict) -> str:
    k = str(params.get('karat') or '18k').lower().rstrip('k')
    if k not in ('18', '21', '22', '14'):
        raise ValueError(f"karat {params.get('karat')!r}: the product is gold 18k, 21k, 22k (rarely 14k)")
    return f'{k}k'


def piece_type(spec) -> str:
    cat, t = spec.piece.category, spec.piece.type
    if cat == 'bracelet' and ('bangle' in t or 'cuff' in t):
        return 'bangle'
    return {'earring': 'earrings'}.get(cat, cat)


def summary(spec) -> str:
    """One plain sentence (contract §3 analyze)."""
    words = spec.piece.type.split('.')[1:] or [spec.piece.category]
    kind = ' '.join(w.replace('_', ' ') for w in words if w not in ('fashion',))
    noun = {'earring': 'pair of earrings', 'bracelet': 'bracelet', 'necklace': 'necklace', 'pendant': 'pendant',
            'ring': 'ring'}[spec.piece.category]
    colour = (spec.metal.colour or 'yellow') if spec.metal is not None else 'yellow'
    head = f"A {colour} gold {noun}" + (f" ({kind})" if kind and kind not in noun else '')
    if not spec.stones:
        return head + ', all metal.'
    parts = []
    for g in spec.stones:
        n = 'one' if g.count == 1 else str(g.count)
        cut = g.shape if g.shape != 'mixed' else 'mixed-cut'
        what = f"{n} {cut} {g.role} stone{'s' if g.count != 1 else ''}"
        parts.append(what + (f" in a {g.setting.replace('_', ' ')} setting" if g.setting else ''))
    return head + ' with ' + ', '.join(parts[:-1]) + (' and ' if len(parts) > 1 else '') + parts[-1] + '.'


def recorded_key(photo: Path, paths=READINGS) -> tuple[str, Path] | None:
    """(key, readings file) of a recorded reading whose photo sha256 matches this photo (development)."""
    sha = sha256_file(photo)
    for p in paths:
        if not p.exists():
            continue
        data = json.loads(p.read_text())
        for k, r in (data.get('readings', data)).items():
            if isinstance(r, dict) and r.get('photo_sha256') == sha:
                return k, p
    return None


def recorded(photo: Path, params: dict, paths=READINGS) -> tuple[str, Path] | None:
    """params.spec_key (in whichever readings file holds it), else the photo's sha256; None at launch."""
    key = params.get('spec_key')
    if not key:
        return recorded_key(photo, paths)
    for p in paths:
        if p.exists():
            data = json.loads(p.read_text())
            if key in data.get('readings', data):
                return key, p
    raise KeyError(f'no recorded reading {key!r}')


def read_spec(photo: Path, params: dict, provider=None):
    """→ (DesignSpec, how). The launch reader is the Anthropic API; in development a recorded reading."""
    U = _module('understand')
    if provider is not None:
        return U.understand(photo, key=params.get('spec_key'), provider=provider), getattr(provider, 'name', '?')
    hit = recorded(photo, params)
    if hit:
        return U.understand(photo, key=hit[0], provider=U.RecordedProvider(hit[1])), f'recorded:{hit[0]}'
    if os.environ.get('ANTHROPIC_API_KEY'):
        pr = U.AnthropicProvider()
        return U.understand(photo, provider=pr), pr.name
    raise RuntimeError('no photo reader: no recorded reading for this photo and no ANTHROPIC_API_KEY '
                       '(development uses recorded readings, ledger #35)')


def _module(name):
    import importlib
    return importlib.import_module(name)


# ---------------------------------------------------------------- stages

def stage_analyze(photo: Path, params: dict, cb: Callbacks, *, provider=None, gate_method='auto', **_):
    G, J, S, W = _module('photo_gate'), _module('job'), _module('stone_policy'), _module('weight')
    cb.running(STEP_PLAIN['photo_gate'], 0.1)
    g = G.check_many([photo], method=gate_method)
    if not g.ok:  # the only decline (ledger #50): ask for a better photo, never charged
        return {'status': 'needs_attention', 'message': ' '.join(g.requests),
                'result': {'needs_attention': {'photo': True, 'reasons': g.requests}}}
    cb.running(STEP_PLAIN['understand'], 0.4)
    spec, how = read_spec(photo, params, provider)
    karat = karat_of(params)
    size = size_of(params)
    cb.running(STEP_PLAIN['stone_options'], 0.7)
    options = []
    if spec.stones:
        ring = size if spec.piece.category == 'ring' and size else {'us': 7}
        rec, _ = J.step_recommend(spec, ring, karat)
        options = [{**o, 'price_label': o.get('price_tier'),
                    'price_tier': PRICE_TIER.get(o.get('price_tier'), o.get('price_tier'))}
                   for o in S.options_for(J.policy_input(spec, rec, karat), int(karat.rstrip('k')))]
    if size and 'length_mm' in size:
        wsize = size['length_mm']
    elif size:
        wsize = {'id_mm': J.target_id_mm(size)}
    else:
        wsize = None
    weights = W.estimate(spec, wsize)
    ptype = piece_type(spec)
    return {'status': 'done', 'result': {
        'piece_type': ptype, 'summary': summary(spec), 'has_stones': bool(spec.stones),
        'stone_options': options, 'weights': {k: weights[k] for k in W.KARATS if k in weights},
        'needs_size': ptype in NEEDS_SIZE, 'reader': how}}


def stage_variations(photo: Path, params: dict, cb: Callbacks, work: Path, *, provider=None, publisher=None,
                     client=None, vrun=None, **_):
    VA = _module('variations')
    vrun = vrun or VA.run_job
    cb.running(STEP_PLAIN['understand'], 0.1)
    spec, how = read_spec(photo, params, provider)
    cb.running('Designing variations of your piece', 0.3)
    res = vrun({'spec': spec.to_dict(), 'photo': str(photo), 'out_dir': str(work / 'variations'),
                      'n': int(params.get('n') or 4), 'request': '; '.join(params.get('change_requests') or [])
                      or None, 'budget_path': str(work / 'variation_credits.json'),
                      'budget_cap': float(params.get('variation_credit_cap') or 100)}, client=client)
    result, files = VA.to_contract(res)
    (work / 'variations.json').write_text(json.dumps(res, indent=1, default=str))
    if len(result['variations']) < 2:
        raise RuntimeError(f"only {len(result['variations'])} variation image(s) were made")
    cb.running('Uploading the variation images', 0.9)
    return {'status': 'done', 'result': result, 'files': publisher.publish(files)}


class StepWatcher:
    """Posts a `running` callback each time a guarded attempt's job_report.json reaches a new step."""

    def __init__(self, job_dir: Path, cb: Callbacks, every=2.0):
        self.job_dir, self.cb, self.every = job_dir, cb, every
        self.seen, self._stop = set(), threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self):
        while not self._stop.wait(self.every):
            self.poll()

    def poll(self):
        reps = sorted(self.job_dir.glob('attempts/*/job_report.json'))
        if not reps:
            return
        attempt = reps[-1].parent.name
        try:
            steps = json.loads(reps[-1].read_text()).get('steps', [])
        except (OSError, ValueError):  # mid-write
            return
        if not steps:
            return
        name = steps[-1].get('step')
        key = (attempt, name)
        if name in STEP_PLAIN and key not in self.seen:
            self.seen.add(key)
            order = list(STEP_PLAIN)
            step = STEP_PLAIN[name] + (' (refining the design)' if attempt != '00' else '')
            self.cb.running(step, 0.05 + 0.9 * order.index(name) / len(order))

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *a):
        self._stop.set()
        self.thread.join(timeout=5)
        self.poll()


def build_result(report: dict, delivery: Path, karat: str) -> tuple[dict, list[dict]]:
    """A delivered guarded job → (contract §3 build result, files to publish)."""
    jr = json.loads((delivery / 'job_report.json').read_text())
    out = jr.get('output') or {}
    # a look-dev preset (LOOK_DEV_PRESETS: the 1024 px preview) is graded at its own size for development runs
    # (#348) and never offered to a customer: ledger #53/#58 ask for catalogue renders of 3000 px or more
    preset = next(((s.get('report') or {}).get('preset') for s in jr.get('steps') or []
                   if s.get('step') == 'render' and isinstance(s.get('report'), dict)), None)
    files, names = [], set()

    def add(rel):
        p = delivery / rel
        if not p.exists():
            return None
        parts = Path(rel).parts
        # render_job's two options both hold render_01.png …: renders/metal_only/render_01.png → metal_only_render_01.png
        sub = parts[1:-1] if len(parts) > 2 and parts[0] == 'renders' else ()
        name = safe_name('_'.join((*sub, p.name)))
        if name not in names:
            names.add(name)
            files.append({'name': name, 'path': str(p)})
        return name
    rels = out.get('renders') or []
    metal_only = [r for r in rels if 'metal_only' in Path(r).parts]
    # ledger #53: the approval set shows the stones; the metal-only set (empty seats by design) goes alongside
    renders = [n for n in (add(r) for r in rels if r not in metal_only) if n][:8]
    renders_metal_only = [n for n in (add(r) for r in metal_only) if n][:8]
    fl = out.get('files') or {}
    deliverables = {k: add(fl[k]) for k in ('stl', '3dm', 'pdf') if isinstance(fl.get(k), str)}
    add('job_report.json')  # published, never offered as a download: engine/field_report.py re-checks it (#133)
    grams = out.get('grams') or {}
    weights = {k: {'recommended': {'g': v['recommended']}, 'lightest': {'g': v['lightest']}}
               for k, v in grams.items() if isinstance(v, dict) and 'recommended' in v}
    att = next((a for a in report.get('attempts', []) if a.get('attempt') == report.get('delivered_attempt')), {})
    checks = (att.get('verify') or {}).get('checks') or {}
    cast = checks.get('castability', {}).get('status')
    notes = [f"{n}: {c.get('reason')}" for n, c in checks.items() if c.get('status') == 'warn' and c.get('reason')]
    if report.get('change_requests'):
        notes.append('change requests: ' + '; '.join(report['change_requests']))
    result = {'renders': renders, 'renders_metal_only': renders_metal_only, 'weights': weights, 'deliverables': deliverables,
              'checks': {'castable': cast in ('pass', 'warn') and out.get('castability') != 'fail', 'notes': notes,
                         'renders_deliverable': preset not in LOOK_DEV_PRESETS},
              'karat': karat}
    return result, files


def stage_build(photo: Path, params: dict, cb: Callbacks, work: Path, *, publisher=None, guard=None, vision=None,
                **_):
    Rt = _module('retry')
    guard = guard or Rt.guarded_job
    karat = karat_of(params)
    size = size_of(params)  # a length or no size goes through as is: the non-ring job path is #208 (PR #216);
    kw = {'design': 'design'}  # until it merges, run_job refuses it, the guarded job escalates, and the app hears
                               # `finalizing` (ledger #50), never a failure. Files: design_*.stl/.3dm/_spec.pdf
    hit = recorded(photo, params)
    if hit:  # development: the recorded reading of the customer's photo (launch: the Anthropic reader in run_job)
        kw.update(spec_key=hit[0], understand_provider=_module('understand').RecordedProvider(hit[1]))
    if params.get('max_seconds'):
        kw['max_seconds'] = float(params['max_seconds'])
    tripo_photo = photo
    var = params.get('variation') or None
    if var and var.get('image_url'):  # re-enter at image-to-3D with the chosen variation's image
        tripo_photo = download(var['image_url'], work / 'input' / safe_name(f"variation_{var.get('id', 'v')}.png"))
        kw['design'] = safe_name(f"design_{var.get('id', 'v')}")
    glb = download(params['glb_url'], work / 'input' / 'reuse.glb') if params.get('glb_url') else None
    if vision is None:
        J = _module('judge')
        if params.get('judgments'):
            vision = J.RecordedVisionProvider(ROOT / params['judgments'])
        elif os.environ.get('ANTHROPIC_API_KEY'):
            vision = J.AnthropicVisionProvider()
    max_calls = int(params['max_tripo_calls']) if params.get('max_tripo_calls') is not None else Rt.MAX_TRIPO_CALLS
    job_dir = work / 'build'
    cb.running('Starting your design', 0.02)
    with StepWatcher(job_dir, cb):
        report = guard(tripo_photo, size, int(karat.rstrip('k')), params.get('weight_version') or 'recommended',
                       params.get('stone_type') or 'cz', job_dir, glb=glb, vision=vision,
                       vision_key=params.get('judgment_key'), max_tripo_calls=max_calls, **kw)
    report['change_requests'] = list(params.get('change_requests') or [])
    body = Rt.callback_body(report, cb.job_id, cb.stage, cb.attempt)
    if body['status'] != 'done':
        return {k: v for k, v in body.items() if k not in ('job_id', 'stage', 'attempt')}
    result, files = build_result(report, job_dir / 'delivery', karat)
    if not result['checks']['castable']:  # contract §2: a non-castable done would be read as finalizing anyway
        return {'status': 'finalizing', 'message': Rt.FINALIZING_MESSAGE,
                'result': {'finalizing': {'eta_minutes': 240, 'attempts': len(report.get('attempts', []))}}}
    if not result['checks']['renders_deliverable']:  # a preview draft (#348): re-rendered at final, never shown
        return {'status': 'finalizing', 'message': Rt.FINALIZING_MESSAGE,
                'result': {'finalizing': {'eta_minutes': 240, 'attempts': len(report.get('attempts', []))}}}
    cb.running('Uploading your renders and files', 0.97)
    return {'status': 'done', 'result': result, 'files': publisher.publish(files)}


STAGE_FNS = {'analyze': stage_analyze, 'variations': stage_variations, 'build': stage_build}


def run_stage(job_id, stage, photo_url, params, callback_url, work=None, *, post=None, secret=None, publisher=None,
              **kw) -> dict:
    """One contract stage, start to terminal callback. Returns {'terminal': body, 'log': [...], 'seconds': s}.
    Never raises for a stage failure: it becomes the `failed` callback (the customer never sees a traceback)."""
    params = json.loads(params) if isinstance(params, str) else dict(params or {})
    attempt = int(params.get('attempt') or 1)
    cb = Callbacks(callback_url, job_id, stage, attempt, secret=secret, post=post)
    work = Path(work or ROOT / 'jobs' / safe_name(f'{job_id}-{stage}-{attempt}'))
    work.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    terminal, error = None, None
    try:
        if stage not in STAGES:
            raise ValueError(f'stage {stage!r}: one of {STAGES}')
        if params.get('stage') not in (None, stage):
            raise ValueError(f"params.stage {params.get('stage')!r} is not the dispatched stage {stage!r}")
        photo = download(photo_url, work / 'input' / 'photo')
        photo = photo.rename(photo.with_suffix(_photo_ext(photo)))
        publisher = publisher or ReleasePublisher(job_id)
        out = STAGE_FNS[stage](photo, params, cb, work=work, publisher=publisher, **kw)
        status = out.pop('status')
        terminal = cb.send(status, **out)
    except Exception as e:
        error = f'{type(e).__name__}: {e}'
        traceback.print_exc()
        if cb.terminal is None:
            terminal = cb.send('failed', message=FAILED_MESSAGE)
    seconds = round(time.time() - t0, 2)
    rec = {'job_id': job_id, 'stage': stage, 'attempt': attempt, 'seconds': seconds, 'error': error,
           'terminal': {k: v for k, v in (terminal or {}).items() if k != 'files'} | (
               {'files': [f['name'] for f in terminal['files']]} if terminal and terminal.get('files') else {}),
           'log': cb.log}
    (work / 'callbacks.json').write_text(json.dumps(rec, indent=1, default=str))
    return {**rec, 'terminal': terminal}


def _photo_ext(p: Path) -> str:
    head = p.read_bytes()[:12]
    if head.startswith(b'\x89PNG'):
        return '.png'
    if head[:3] == b'\xff\xd8\xff':
        return '.jpg'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return '.webp'
    return '.png'


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='One web-app job stage (web/ENGINE_CONTRACT.md).')
    ap.add_argument('--job-id', default=os.environ.get('JOB_ID'))
    ap.add_argument('--stage', default=os.environ.get('STAGE'))
    ap.add_argument('--photo-url', default=os.environ.get('PHOTO_URL'))
    ap.add_argument('--params', default=os.environ.get('PARAMS'))
    ap.add_argument('--callback-url', default=os.environ.get('CALLBACK_URL'))
    ap.add_argument('--work')
    a = ap.parse_args(argv)
    for k in ('job_id', 'stage', 'photo_url', 'params', 'callback_url'):
        if not getattr(a, k):
            ap.error(f'--{k.replace("_", "-")} is required')
    r = run_stage(a.job_id, a.stage, a.photo_url, a.params, a.callback_url, a.work)
    print(json.dumps({k: v for k, v in r.items() if k != 'terminal'} |
                     {'terminal_status': (r['terminal'] or {}).get('status')}, indent=1, default=str))
    return 0 if r['error'] is None else 1


if __name__ == '__main__':
    sys.exit(main())
