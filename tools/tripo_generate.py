"""Phase 0: image-to-3D for the blind holdout photos via Tripo V3.

usage: uv run python tools/tripo_generate.py [--variant pre] [--only H1,H2] [--model v3.1-20260211]
                                             [--route single|multiview] [--budget 320] [--probe | --preprocess-only]
                                             [--no-cache]
--route multiview: image-to-multiview, then multiview-to-model on the four generated views (two paid tasks per
design, for complex pieces whose back is hidden in the photo); outputs go to <out>-multiview.
--probe: print the balance and the credits this run needs, exit 1 if the balance is short (spends nothing).
--preprocess-only: write the preprocessed inputs of a variant and stop (no API call).
API: https://developers.tripo3d.ai (V3; V2→V3 migration guide checked 2026-10-20)
Tripo cache (engine/tripo_cache.py, ledger #49): before any paid task the content key sha256(uploaded bytes + model
+ settings) is looked up in the `tripo-cache` release; a hit is copied in for free, and every new result is stored
there, so no design is ever paid for twice. --no-cache (or TRIPO_CACHE=off) disables it.
Reads TRIPO_API_KEY from the environment or .env (never printed). Writes <out>/<H>.glb + <H>.task.json, where
<out> is phase0/tripo for the Phase 0 baseline (--variant base) and phase0b/<variant> otherwise (VARIANTS below).
The default variant is pre-autofix, the Phase 0b winner.
Skips designs whose GLB already exists, so reruns don't spend credits. Before every paid task the balance is
checked: the run stops if it is below what the remaining tasks need, or if this run would spend more than
--budget credits.
A paid request is sent again only when Tripo clearly refused it or was never reached. Any other failure (a timeout, a
lost connection, a 5xx) may have started a paid task: <H>.started.json stays, and nothing is paid for that design until
the task is found (find_started) and its id is in <H>.task.json.
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from urllib3.exceptions import NewConnectionError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import tripo_settings  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PHOTOS = ROOT / 'data' / 'holdout' / 'photos'  # from release blind-holdout-v1/holdout_photos.zip
OUT = ROOT / 'phase0' / 'tripo'
# A key works in exactly one region: international first, then China mainland (guide §1, B.1).
BASES = ['https://openapi.tripo3d.ai/v3', 'https://openapi.tripo3d.com/v3']
RETRY_CODES = {1007, 2000}  # rate limit, concurrency cap; never retry 1004/2008/2010 (guide §8)
HOLDOUT = {  # from analysis/BLIND_HOLDOUT.md
    'H1': 'Ring083.png', 'H2': '1-165-@R-viwe4.png', 'H3': '1-240-@R-viwe2.png',
    'H4': 'GLBR-0023-01@R-viwe4.png', 'H5': '12-10013P-01@R-viwe1.png',
    'H6': 'Inked{1501644D-B268-44D0-9566-F180D0EFC501}.png_LI.jpg', 'H7': '001-3.jpg',
}


CREDITS_PER_RUN = tripo_settings.credits()  # detailed geometry, no texture
# variant → (output folder, release tag, preprocess the photo, enable_image_autofix). Phase 0b (PLAN Phase 0
# next experiment 1): the same model and settings as Phase 0, only the input changes.
VARIANTS = {
    'base': ('phase0/tripo', 'phase0-tripo', False, False),  # Phase 0: the raw photo
    'pre': ('phase0b/pre', 'phase0b-tripo-pre', True, False),  # (a) engine/preprocess.py output
    'pre-autofix': ('phase0b/pre-autofix', 'phase0b-tripo-pre-autofix', True, True),  # (b) (a) + autofix
}
DEFAULT_VARIANT = 'pre-autofix'  # Phase 0b winner (analysis/PHASE0B_RESULTS.md); 'base' reproduces Phase 0


class TripoError(Exception):
    pass


class TripoAnswer(TripoError):
    """Tripo answered no to a request. `code` is the body code of the answer."""

    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


class TripoRefused(TripoAnswer):
    """Tripo said no to a PAID request: nothing started, nothing charged, so another one may be sent. A free request
    (balance, upload, task status) that is refused says nothing about what was paid for: that is a TripoAnswer."""


class TripoTaskFailed(TripoError):
    """The paid task ended without a result: there is nothing more to wait for."""


class TripoUnknownCharge(TripoError):
    """A paid request got no clear answer: the task may be running and charged. Count it as spent, do not repeat it."""


def api_key():
    if os.environ.get('TRIPO_API_KEY'):  # GitHub Actions secret
        return os.environ['TRIPO_API_KEY']
    env = ROOT / '.env'
    for line in (env.read_text(encoding='utf-8').splitlines() if env.exists() else []):
        k, _, v = line.partition('=')
        if k.strip() == 'TRIPO_API_KEY':
            return v.strip().strip('"\'')
    raise TripoError('TRIPO_API_KEY not set (env var or .env)')


def never_sent(e):
    """The connection was never made, so the request cannot have started anything."""
    if isinstance(e, requests.ConnectTimeout):
        return True
    reason = getattr(e.args[0], 'reason', None) if e.args else None
    return isinstance(reason, NewConnectionError)


def call(method, url, hdr, tries=5, send=None, pause=None, **kw):
    """One API call. Backoff on 1007/2000/429 (refused before a start); on network errors and 5xx only when the
    request is free: a paid one raises TripoUnknownCharge after its first unclear answer. send, pause: another
    session's request and sleep (engine/variations.py)."""
    send, pause = send or requests.request, pause or time.sleep
    timeout = kw.pop('timeout', 120)
    paid = method == 'POST' and '/generation/' in url
    refusal = TripoRefused if paid else TripoAnswer
    for attempt in range(tries):
        last = attempt == tries - 1
        try:
            r = send(method, url, headers=hdr, timeout=timeout, **kw)
        except requests.RequestException as e:
            if paid and not never_sent(e):
                raise TripoUnknownCharge(f'no answer from {url}: {e!r}') from e
            if last:
                raise TripoError(f'network error at {url}: {e!r}') from e
            pause(2 ** attempt * 3)
            continue
        try:
            body = r.json()
        except ValueError:
            body = {}
        code = body.get('code')
        if r.status_code == 200 and code == 0:
            return body['data']
        if r.status_code == 401:  # auth failure is detected by HTTP status, not body code (§1)
            raise refusal(f'401 unauthorized at {url} (wrong key or wrong region)', code)
        message = (f'HTTP {r.status_code} code {code}: {body.get("message")} '
                   f'| suggestion: {body.get("suggestion")} | request_id: {body.get("request_id")}')
        refused = r.status_code == 429 or code in RETRY_CODES
        if paid and not refused and (r.status_code >= 500 or code is None):
            raise TripoUnknownCharge(f'unclear answer from {url}: {message}')
        if last or not (refused or r.status_code >= 500):
            raise refusal(message, code)
        pause(2 ** attempt * 3)


def started_path(meta):
    """<id>.task.json → <id>.started.json: a paid request was sent and its task id is not known (yet)."""
    return meta.with_name(meta.name.removesuffix('.task.json') + '.started.json')


def paid_records(folder):
    """One record for every paid request of a folder: its task file, or its .started.json while nobody knows whether
    Tripo charged for it (it has no credits_consumed: a credit cap counts it at its estimate)."""
    folder = Path(folder)
    return sorted([*folder.glob('*.task.json'),
                   *(p for p in folder.glob('*.started.json')
                     if not p.with_name(p.name.removesuffix('.started.json') + '.task.json').exists())])


def find_started(base, hdr, record, ask=None):
    """Tasks of this key created around the request in `record`. The history lists successful tasks only, some
    30 minutes after they end (developers.tripo3d.ai, account usage history, read 2026-12-22)."""
    t = datetime.fromisoformat(record['started_at'])
    window = {'start_time': (t - timedelta(minutes=1)).isoformat(), 'end_time': (t + timedelta(minutes=10)).isoformat()}
    return (ask or call)('GET', f'{base}/account/usage/history', hdr, params=window)['items']


# Set by a run whose folder can be lost with its machine (engine/contract.py): called without arguments when a paid
# request is written down and not yet sent, and again when it is known what became of it. What the first call raises
# stops the request; the second only brings the copy up to date.
keep_records = None


def tell_keeper():
    try:
        if keep_records is not None:
            keep_records()
    except Exception as e:  # noqa: BLE001 - the task is paid for and its id is on disk: go on and fetch the result
        print(f'the paid records could not be brought up to date: {e!r}')


def paid_task(base, route, body, hdr, meta, info, ask=None):
    """Start one paid task and write its id to `meta` before anything else can fail. Returns the task id.
    ask: `call` over another session."""
    started = started_path(meta)
    if started.exists():
        record = json.loads(started.read_text())
        try:
            found = [f"{t['task_id']} ({t['type']}, {t['created_at']}, {t['credits_consumed']} credits)"
                     for t in find_started(base, hdr, record, ask)]
        except TripoError as e:
            found = [f'not known, the history did not answer ({e})']
        raise TripoUnknownCharge(
            f"{started}: a paid {record['route']} was sent at {record['started_at']} and may have been charged. Tasks "
            f"around that time: {'; '.join(found) or 'none listed'}. Write the right one as {{\"task_id\": ...}} to "
            f'{meta.name} and delete {started.name}; delete it alone only when no task was charged')
    started.write_text(json.dumps({'route': route, 'started_at': datetime.now(timezone.utc).isoformat(), **info}))
    if keep_records is not None:
        try:
            keep_records()
        except BaseException:
            started.unlink()  # never sent
            raise
    try:
        answer = (ask or call)('POST', f'{base}/generation/{route}', hdr, timeout=60, json=body)
    except TripoUnknownCharge:
        raise
    except TripoError:
        started.unlink()
        tell_keeper()
        raise
    if not (answer or {}).get('task_id'):
        raise TripoUnknownCharge(f'{route}: accepted without a task id: {answer!r:.200}')
    meta.write_text(json.dumps({'task_id': answer['task_id'], **info}))
    started.unlink()
    tell_keeper()
    return answer['task_id']


def pick_base(hdr):
    """Checklist step 1: balance probe decides the region."""
    why = []
    for base in BASES:
        try:
            bal = call('GET', f'{base}/account/balance', hdr, tries=2)
        except TripoError as e:
            why.append(f'{base}: {e}')
            continue
        print(f'region {base}: balance {float(bal["balance"])}, frozen {float(bal.get("frozen", 0))}')
        return base
    raise TripoError('no region accepted the key: ' + '; '.join(why))


def balance(base, hdr):
    bal = call('GET', f'{base}/account/balance', hdr, tries=3)
    return float(bal['balance'])


def preprocess_photo(hid, photo, out, copies=1):
    """engine/preprocess.py: floor/background removed, cropped, square, transparent. Saved next to the GLB
    (<H>.input.png + <H>.preprocess.json) so the exact upload is on the release. copies >= 2 (the reading's
    view.copies: several views, a pair): ONE copy is uploaded, so Tripo builds one piece (#228)."""
    import preprocess
    png, info = out / f'{hid}.input.png', out / f'{hid}.preprocess.json'
    if not png.exists():
        r = preprocess.preprocess(photo, copies=copies)
        r.image.save(png)
        info.write_text(json.dumps({'photo': photo.name, **r.info}, indent=1))
        print(f'{hid}: preprocessed with {r.info["method"]}, {r.info["source_size"]} → {r.info["output_size"]}')
    return png


def request_body(file_token, model, autofix, extra=None):
    # geometry only (no texture/pbr), Ultra geometry for fine jewelry detail.
    # 'model' is the V3 native name of model_version (migration guide §3.1)
    body = {'input': file_token, 'model': model, 'texture': False, 'pbr': False, 'geometry_quality': 'detailed'}
    if autofix:
        body['enable_image_autofix'] = True
    body.update(extra or {})  # e.g. {'model_seed': 7} from engine/retry.py's Tripo strategies
    return tripo_settings.check(body)


def cache_key_for(photo, model, autofix, extra=None):
    """Content key of this exact request (engine/tripo_cache.py); extra settings (a retry seed) are part of it."""
    import tripo_cache
    return tripo_cache.cache_key(photo.read_bytes(), model,
                                 tripo_cache.settings_from_body(request_body('-', model, autofix, extra)))


def from_cache(cache, hid, photo, model, out, autofix, extra=None):
    """Copy a cached GLB + task record in place of a paid task. True on a hit."""
    if cache is None:
        return False
    import tripo_cache
    key = cache_key_for(photo, model, autofix, extra)
    task = tripo_cache.lookup(cache, key, out / f'{hid}.glb')
    if task is None:
        return False
    (out / f'{hid}.task.json').write_text(json.dumps({**task, 'cache_hit': key}, indent=1))
    print(f'{hid}: cache hit {key[:12]} ({cache.name}), 0 credits')
    return True


DEFAULT_CACHE = object()


def wait(base, tid, hdr, label, limit=1800):
    """Poll a task until success; any other final status raises (unknown status = failed, §5.1)."""
    t0 = time.time()
    while True:
        d = call('GET', f'{base}/tasks/{tid}', hdr, timeout=60)
        if d['status'] == 'success':
            return d, time.time() - t0
        if d['status'] not in ('queued', 'running'):  # 2008 = moderation, 2018 = queue timeout
            raise TripoTaskFailed(
                f'{label}: task {tid} {d["status"]} error {d.get("error_code")}: {d.get("error_message")}')
        if time.time() - t0 > limit:
            raise TripoError(f'{label}: task {tid} is still {d["status"]} after {limit} s')
        time.sleep(5)


def download(url, path, magic=None, tries=4):
    for attempt in range(tries):
        try:
            r = requests.get(url, timeout=300)
            r.raise_for_status()
            break
        except requests.RequestException as e:
            if attempt == tries - 1:
                raise TripoError(f'{path.name}: download failed {tries} times: {e!r}') from e
            time.sleep(2 ** attempt * 3)
    if magic and r.content[:len(magic)] != magic:
        raise TripoError(f'{path.name}: download is not {magic!r} ({r.content[:40]!r})')
    path.write_bytes(r.content)


def upload(base, photo, hdr):
    # bytes, not a file handle, so a retried upload isn't empty
    return call('POST', f'{base}/files', hdr, files={'file': (photo.name, photo.read_bytes())})['file_token']


def generate(base, hid, photo, model, hdr, out=None, autofix=False, before_paid=None, extra=None,
             cache=DEFAULT_CACHE, limit=1800):
    """Single-image route: image-to-model. before_paid(step), if given, runs right before the paid request
    (budget checks) and may raise to stop. cache: a tripo_cache store, None for no cache, or (default)
    tripo_cache.default_store(), so every caller (tools, jobs) looks the content key up before paying."""
    out = out or OUT
    if cache is DEFAULT_CACHE:
        import tripo_cache
        cache = tripo_cache.default_store()
    meta = out / f'{hid}.task.json'
    if not meta.exists() and from_cache(cache, hid, photo, model, out, autofix, extra):
        return
    if meta.exists():  # paid task from an earlier run: resume polling, don't pay again
        tid = json.loads(meta.read_text())['task_id']
        print(f'{hid}: resuming task {tid}')
    else:
        token = upload(base, photo, hdr)
        if before_paid:
            before_paid('image-to-model')
        tid = paid_task(base, 'image-to-model', request_body(token, model, autofix, extra), hdr, meta,
                        {'photo': photo.name, 'model': model, 'autofix': autofix})
    d, secs = wait(base, tid, hdr, hid, limit)
    # single merged key in V3 (§5.2); signed URL valid ~24 h, downloaded right away anyway
    download(d['output']['model_url'], out / f'{hid}.glb', b'glTF')
    rec = {'photo': photo.name, 'model': model, 'autofix': autofix, 'seconds': round(secs), **d}
    meta.write_text(json.dumps(rec, indent=1))
    print(f'{hid}: ok in {secs:.0f}s, credits {d.get("credits_consumed")}')
    if cache is not None:  # paid once: from now on every rerun of this exact request is free
        import tripo_cache
        key = cache_key_for(photo, model, autofix, extra)
        tripo_cache.keep(cache, key, out / f'{hid}.glb', rec, {
            'model': model, 'source': 'tools/tripo_generate.py', 'design': hid, 'photo': photo.name,
            'settings': tripo_cache.settings_from_body(request_body('-', model, autofix, extra))})
    return d


# --- Multiview route (complex pieces: the hidden back and sides) ---------------------------------------------
# Two paid tasks (developers.tripo3d.ai "Image to Multiview" and "Multiview to 3D Model — H Series", read
# 2026-10-20):
# 1. POST /generation/image-to-multiview {"input": <file_token | url>} → output {front,left,back,right}_view_url
#    (the V2 nesting output.generate_multiview_image.{...} is read too). The endpoint takes no model field.
# 2. POST /generation/multiview-to-model {"inputs": [{"task_id": <step-1 task id>}], ...the image-to-model
#    geometry options}: the server reuses step 1's four views; the source task must be `success`.
# The docs publish no per-task price (they say: read credits_consumed); costs are measured from the balance.
VIEWS = ('front', 'left', 'back', 'right')
CREDITS_MULTIVIEW = 50  # observed 2026-10-20: image-to-multiview 10 + multiview-to-model 40 (analysis/multiview/)


def multiview_body(file_token):
    return {'input': file_token}


def multiview_model_body(multiview_task_id, model, autofix):
    body = {'inputs': [{'task_id': multiview_task_id}], 'model': model, 'texture': False, 'pbr': False,
            'geometry_quality': 'detailed'}
    if autofix:  # listed for multiview by the migration guide (A.3, "same option fields as image_to_model")
        body['enable_image_autofix'] = True
    return body


def view_urls(output):
    o = output.get('generate_multiview_image', output) if isinstance(output, dict) else {}
    urls = {v: o.get(f'{v}_view_url') for v in VIEWS}
    if not urls['front']:
        raise TripoError(f'multiview output without a front view: {output!r:.300}')
    return urls


def generate_multiview(base, hid, photo, model, hdr, out=None, autofix=False, before_paid=None):
    """Multiview route: image-to-multiview, then multiview-to-model on its four views. Resumable per step:
    <hid>.mv.task.json (step 1) and <hid>.task.json (step 2) are written before polling, so a rerun never
    pays a step twice. The views are kept as <hid>.view_<front|left|back|right>.png, the model as <hid>.glb."""
    out = out or OUT
    mv_meta, meta = out / f'{hid}.mv.task.json', out / f'{hid}.task.json'
    if mv_meta.exists():
        mv = json.loads(mv_meta.read_text())
        mv_tid = mv['task_id']
        print(f'{hid}: resuming multiview task {mv_tid}')
    else:
        token = upload(base, photo, hdr)
        if before_paid:
            before_paid('image-to-multiview')
        mv_tid = paid_task(base, 'image-to-multiview', multiview_body(token), hdr, mv_meta, {'photo': photo.name})
        mv = json.loads(mv_meta.read_text())
    if mv.get('status') != 'success' or not meta.exists():  # fresh view URLs (signed, ~24 h) for the record
        d, secs = wait(base, mv_tid, hdr, f'{hid} multiview')
        mv = {'photo': photo.name, 'seconds': mv.get('seconds', round(secs)), **d}
        mv_meta.write_text(json.dumps(mv, indent=1))
        print(f'{hid}: views ready, credits {d.get("credits_consumed")}')
        for v, url in view_urls(d['output']).items():
            if url and not (out / f'{hid}.view_{v}.png').exists():
                try:
                    download(url, out / f'{hid}.view_{v}.png')
                except TripoError as e:  # a record only; step 2 reads the task
                    print(f'{hid}: view {v} not saved: {e}')
    if meta.exists():
        tid = json.loads(meta.read_text())['task_id']
        print(f'{hid}: resuming model task {tid}')
    else:
        if before_paid:
            before_paid('multiview-to-model')
        def start(fix):
            return paid_task(base, 'multiview-to-model', multiview_model_body(mv_tid, model, fix), hdr, meta,
                             {'multiview_task_id': mv_tid, 'photo': photo.name, 'model': model, 'autofix': fix})
        try:
            tid = start(autofix)
        except TripoRefused as e:  # 1004 = invalid parameter (nothing charged): once more without autofix
            if not autofix or e.code != 1004:
                raise
            print(f'{hid}: autofix rejected by multiview-to-model ({e}); retrying without it')
            autofix = False
            tid = start(autofix)
    d, secs = wait(base, tid, hdr, hid)
    download(d['output']['model_url'], out / f'{hid}.glb', b'glTF')
    meta.write_text(json.dumps({'photo': photo.name, 'model': model, 'autofix': autofix,
                                'multiview_task_id': mv_tid, 'seconds': round(secs), **d}, indent=1))
    print(f'{hid}: ok in {secs:.0f}s, credits {d.get("credits_consumed")}')
    return d


def opt(args, name, default=None):
    return args[args.index(name) + 1] if name in args else default


def main(args):
    model = opt(args, '--model', 'v3.1-20260211')
    variant = opt(args, '--variant', DEFAULT_VARIANT)
    if variant not in VARIANTS:
        sys.exit(f'unknown variant {variant!r}; one of {list(VARIANTS)}')
    folder, _, pre, autofix = VARIANTS[variant]
    route = opt(args, '--route', 'single')  # multiview: image-to-multiview → multiview-to-model (2 paid tasks)
    if route not in ('single', 'multiview'):
        sys.exit(f'unknown route {route!r}; single or multiview')
    out = ROOT / (folder if route == 'single' else f'{folder}-multiview')
    per_design = CREDITS_PER_RUN if route == 'single' else CREDITS_MULTIVIEW
    only = opt(args, '--only')
    ids = [h for h in HOLDOUT if not only or h in only.split(',')]
    if only and len(ids) != len(only.split(',')):
        sys.exit(f'unknown id in --only {only!r}')
    budget = float(opt(args, '--budget', per_design * len(ids)))
    out.mkdir(parents=True, exist_ok=True)
    if '--preprocess-only' in args:
        if not pre:
            sys.exit(f'variant {variant} does not preprocess')
        for hid in ids:
            preprocess_photo(hid, PHOTOS / HOLDOUT[hid], out)
        sys.exit(0)
    cache = None
    if '--no-cache' not in args and route == 'single':  # the cache keys single-image requests only
        import tripo_cache
        cache = tripo_cache.default_store()
    hdr = {'Authorization': f'Bearer {api_key()}'}
    base = pick_base(hdr)
    todo = [h for h in ids if not (out / f'{h}.glb').exists()]
    unpaid = lambda h: not (out / f'{h}.task.json').exists()  # noqa: E731 - a paid step is still to come
    new = [h for h in todo if unpaid(h)]  # designs that still cost credits

    def upload_file(h):  # the exact bytes Tripo would receive, if they exist without preprocessing
        p = out / f'{h}.input.png' if pre else PHOTOS / HOLDOUT[h]
        return p if p.exists() else None
    hits = [h for h in new if cache is not None and upload_file(h) is not None
            and cache.has(cache_key_for(upload_file(h), model, autofix))]
    if hits:
        print(f'cache: {len(hits)} of {len(new)} new tasks already paid for ({", ".join(hits)}): 0 credits')
    new = [h for h in new if h not in hits]
    need = per_design * len(new)
    print(f'variant {variant}, route {route}: {len(ids)} designs, {len(todo)} to do, {len(new)} new tasks ≈ {need} credits, '
          f'budget {budget:.0f}')
    if need > budget:
        sys.exit(f'stop: {need} credits needed > budget {budget:.0f}')
    if '--probe' in args:
        bal = balance(base, hdr)
        print(f'probe: balance {bal}, this run needs {need}: {"OK" if bal >= need else "SHORT"}')
        sys.exit(0 if bal >= need else 1)
    spent, per_run = 0.0, float(per_design)  # per_run: raised to the observed cost (autofix may cost more)
    for hid in ids:
        if hid not in todo:
            print(f'{hid}: exists, skipped'); continue
        photo = PHOTOS / HOLDOUT[hid]
        if pre:
            photo = preprocess_photo(hid, photo, out)
        if hid in hits:  # already paid for in an earlier run (any variant folder, any workflow): free
            from_cache(cache, hid, photo, model, out, autofix)
            continue
        before = None
        if unpaid(hid):  # a paid task: check the balance first
            left = per_run * len([h for h in new if unpaid(h)])
            before = balance(base, hdr)
            if before < left or spent + per_run > budget:
                sys.exit(f'stop before {hid}: balance {before}, remaining tasks need {left}, '
                         f'spent {spent:.0f} of {budget:.0f}')
        if route == 'single':
            generate(base, hid, photo, model, hdr, out, autofix, cache=cache)
        else:
            generate_multiview(base, hid, photo, model, hdr, out, autofix)
        if before is not None:
            cost = before - balance(base, hdr)
            spent, per_run = spent + cost, max(per_run, cost)
            print(f'{hid}: cost {cost:.0f} credits, spent so far {spent:.0f}')


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except TripoError as e:
        sys.exit(str(e))
