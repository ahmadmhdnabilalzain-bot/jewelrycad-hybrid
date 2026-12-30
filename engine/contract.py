"""Phase 5: the engine side of web/ENGINE_CONTRACT.md. One run = one stage of one customer's design. The repository
and its workflow logs are public, so a run knows only an opaque id: it asks the app for the work, uploads the files
straight to the app's private storage and reports back, all with the shared secret.

usage (engine.yml):
    python3 engine/contract.py start  --run-id R             tell the app the run has begun (stdlib only)
    uv run python engine/contract.py run --run-id R --work DIR   do the stage
    python3 engine/contract.py close  --run-id R --work DIR  after a stop: send what is still unsent (stdlib only)
by hand, for a build a person finished (web/ENGINE_CONTRACT.md, "Finishing a design by hand"):
    uv run python engine/contract.py deliver --run-id R --job-dir <guarded job folder> --work DIR
env: ENGINE_APP_URL, ENGINE_CALLBACK_SECRET; ENGINE_DEV_PARAMS (JSON, development only, see dev_params)

Stages, each calling the module that owns the work; nothing here re-implements it:
    analyze     photo_gate.check_many -> understand -> recommend -> stone_policy.options_for -> weight.estimate
    variations  understand -> variations.run_job -> variations.to_contract
    build       the requested changes -> retry.guarded_job (run_job -> verify -> retry ladder) -> the delivered files

A stage ends in exactly one final report. A photo too poor to use is the only decline (`needs_attention`); a build
that did not pass, or that broke, is `finalizing` and goes to a person (ledger #50), never `failed`.
ENGINE_AGENT_BUILD=on (off unless set) gives the build to the jeweller agent instead (`agent_build`).
Everything the engine prints goes to DIR/engine.log, which is uploaded privately; the public log gets `say` lines.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import signal
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ROOT / 'tools'))

import pieces  # noqa: E402
import saved_work  # noqa: E402 - stdlib only, like all that `start` and `close` need
from deadline import Deadline, OutOfTime  # noqa: E402
from gate_rules import NEW_ATTEMPT_SECONDS  # noqa: E402

NAME_RE = re.compile(r'[^A-Za-z0-9._-]')
READINGS = (ROOT / 'analysis' / 'understanding' / 'readings.json',
            ROOT / 'analysis' / 'bench_complex' / 'readings.json')
HEARTBEAT_S = 240                 # the app calls a run lost after 45 silent minutes
SAVE_S = 300                      # at most this much of an agent's work is lost with its machine
RETRY_WAITS = (2, 5, 10, 20, 30, 60, 60, 60, 120, 120, 120)  # about 10 minutes: an app redeploy or a short outage
MULTIPART_OVER = 100 * 1024 ** 2  # above this a file goes up in parts
PART_BYTES = 8 * 1024 ** 2
MIN_RENDERS = 6                   # the pictures the app needs to sell a design (web/lib/engineReports.ts)
ETA_MINUTES = 240
PREVIEW_SIDE = 1200
DOWNLOAD_WAITS = (2, 10, 30)      # between the tries of a download that got no clear answer
OTHER_STEP = 'Working on the details'
# job.py step -> what the customer reads while it runs (<= 140 chars), in the order the steps run
STEP_PLAIN = {
    'photo_gate': 'Checking your photo', 'preprocess': 'Preparing your photo', 'understand': 'Reading your design',
    'reading_check': 'Reading your design', 'photo_detail': 'Reading the fine details',
    'recipe': 'Planning the construction', 'recommend': 'Working out every dimension',
    'stone_options': 'Choosing the stone holders', 'cad_intent': 'Planning the construction',
    'cad_build': 'Building the 3D model', 'cad_reference': 'Comparing the design with your photo',
    'image_to_3d': 'Building the 3D model', 'repair': 'Cleaning up the 3D model', 'canonicalise': 'Sizing the piece',
    'symmetry': 'Balancing both sides', 'shank': 'Fitting the band to your size',
    'seat_detect': 'Finding every stone', 'seats': 'Adding stone holders', 'gallery': 'Finishing the setting',
    'regions': 'Rebuilding the fine details', 'detail_reading': 'Reading the fine details',
    'fine_detail': 'Rebuilding the fine details',
    'texture': 'Finishing the surfaces', 'finish': 'Finishing the surfaces', 'findings': 'Adding the clasps and loops',
    'lighten': 'Optimising the gold weight', 'weigh': 'Weighing the gold',
    'castability': 'Checking that it casts cleanly in gold', 'castfix': 'Checking that it casts cleanly in gold',
    'quality': 'Checking every detail', 'render': 'Rendering photos of your design',
    'export': 'Preparing the factory files', 'judge': 'Comparing the design with your photo',
}
LOOK_DEV_PRESETS = ('preview', 'check')  # engine/render.py LOOK_DEV_PRESETS (test_render_step keeps them equal)
# stone_policy's price words -> the contract's `$`...`$$$$`; the word is kept as `price_label`
PRICE_TIER = {'budget': '$', 'budget-mid': '$$', 'mid': '$$', 'mid-premium': '$$$', 'premium': '$$$',
              'luxury': '$$$$'}


# ---------------------------------------------------------------- the public log

_public = None  # where `say` writes while a stage's own output is kept private


def say(event: str, **fields):
    """One structured line for the public workflow log: never a customer's data, link, file or wording."""
    print(json.dumps({'event': event, **fields}), file=_public or sys.stdout, flush=True)


@contextlib.contextmanager
def private_output(log: Path):
    """Send everything the engine and its child processes print to `log`; only `say` still reaches the public log."""
    global _public
    sys.stdout.flush()
    sys.stderr.flush()
    kept = os.dup(1), os.dup(2)
    _public = os.fdopen(os.dup(1), 'w')
    with open(log, 'ab') as f:
        os.dup2(f.fileno(), 1)
        os.dup2(f.fileno(), 2)
    # a line is in the file when it is printed: the log is uploaded while the stage still runs, or after it was cut
    sys.stdout.reconfigure(line_buffering=True)
    try:
        yield
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os.dup2(kept[0], 1)
        os.dup2(kept[1], 2)
        for fd in kept:
            os.close(fd)
        _public.close()
        _public = None


def describe(e: BaseException) -> str:
    """What may be said about an error in public: its type and the engine line it came from, not its text."""
    frames = [f for f in traceback.extract_tb(e.__traceback__) if Path(f.filename).parent in (ENGINE, ROOT / 'tools')]
    return type(e).__name__ + (f' at {Path(frames[-1].filename).name}:{frames[-1].lineno}' if frames else '')


# ---------------------------------------------------------------- the app

class NotCurrent(Exception):
    """The customer moved on, or the run already ended: stop before anything is spent."""


class NotAccepted(Exception):
    """The app did not take a request, also after sending it again."""

    def __init__(self, what, status=None):
        super().__init__(f'{what}: {status or "no answer"}')
        self.status = status


def http(method, url, data=None, headers=None, timeout=60):
    """-> (status, body, headers); OSError when there was no answer. `data`: bytes or an open file."""
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers


class App:
    """The web app's engine API (web/ENGINE_CONTRACT.md) for one run."""
    PART = 'runs'  # field_report.ReportApi speaks to 'reports'

    def __init__(self, run_id, url=None, secret=None, work=None, waits=RETRY_WAITS):
        if not re.fullmatch(r'[0-9a-f-]{36}', run_id or ''):
            raise ValueError('run id: a UUID')
        url = url or os.environ.get('ENGINE_APP_URL') or ''
        if not re.match(r'https://|http://(localhost|127\.0\.0\.1)[:/]', url):  # the secret travels in every request
            raise ValueError('ENGINE_APP_URL: the https address of the app')
        self.run_id, self.waits = run_id, waits
        self.base = f"{url.rstrip('/')}/api/engine/{self.PART}/{run_id}"
        self.auth = {'Authorization': f"Bearer {secret or os.environ['ENGINE_CALLBACK_SECRET']}",
                     'Content-Type': 'application/json'}
        self.outbox = Path(work) / 'report.json' if work else None  # the final report until the app has taken it
        self._lock = threading.Lock()  # a heartbeat never overtakes the final report

    def _insist(self, what, send, again=lambda status: status == 429 or status >= 500):
        """Send until there is an answer that sending again would not change."""
        status = None
        for wait in (*self.waits, None):
            try:
                status, body, headers = send()
                if not again(status):
                    return status, body, headers
            except OSError as e:
                status = None
                say('no_answer', run=self.run_id, what=what, error=type(e).__name__)
            if wait is not None:
                time.sleep(wait)
        raise NotAccepted(what, status)

    def _json(self, what, method, path, body=None):
        data = None if body is None else json.dumps(body, default=str).encode()
        status, raw, _ = self._insist(what, lambda: http(method, self.base + path, data, self.auth))
        if status == 409:
            raise NotCurrent(what)
        if status >= 300:
            raise NotAccepted(what, status)
        return json.loads(raw)

    def order(self) -> dict:
        return self._json('order', 'GET', '')

    def running(self, step, progress=None, stage=None, files=None):
        """Progress is a courtesy: one that gets lost is replaced by the next. False: nobody waits for this run."""
        body = {'status': 'running', 'step': step[:140], 'progress': progress} | ({'stage': stage} if stage else {})
        body |= {'files': files} if files else {}
        try:
            with self._lock:
                status, raw, _ = http('POST', self.base + '/report', json.dumps(body).encode(), self.auth, timeout=20)
            if status >= 300:
                say('progress_not_taken', run=self.run_id, status=status)
                return status != 409
            return 'ignored' not in json.loads(raw)
        except (OSError, ValueError) as e:
            say('progress_not_taken', run=self.run_id, error=type(e).__name__)
            return True

    def finish(self, status, **fields) -> dict:
        """The final report. Kept in the outbox until the app has it, so `close` can send it again."""
        body = {'status': status, **{k: v for k, v in fields.items() if v is not None}}
        if self.outbox:
            self.outbox.write_text(json.dumps({'body': body, 'accepted': False}, default=str))
        with self._lock:
            answer = self._json('final_report', 'POST', '/report', body)
        if self.outbox:
            self.outbox.write_text(json.dumps({'body': body, 'accepted': True}, default=str))
        say('final_report_accepted', run=self.run_id, reported=status, app_status=answer.get('status'),
            ignored=answer.get('ignored'))
        return body

    def upload(self, files: list[dict]) -> list[dict]:
        """[{name, path}] straight to the app's private storage -> what the report says about them."""
        listed = [{'name': f['name'], 'size': Path(f['path']).stat().st_size, 'sha256': sha256_file(f['path'])}
                  for f in files]
        if not listed:
            return []
        targets = {u['name']: u for u in self._json('upload_urls', 'POST', '/files', {'files': listed})['uploads']}
        for f, info in zip(files, listed):
            t = targets[f['name']]
            if info['size'] > MULTIPART_OVER and t.get('multipart_url'):
                self._upload_parts(Path(f['path']), t)
                continue

            def put(path=f['path'], t=t, size=info['size']):
                with open(path, 'rb') as data:
                    return http('PUT', t['url'], data, {**t['headers'], 'Content-Length': str(size)}, timeout=900)
            self._stored(put)
        say('files_uploaded', run=self.run_id, files=len(listed), bytes=sum(i['size'] for i in listed))
        return listed

    def book(self, records: dict[str, str]):
        """Tell the app of everything this stage has paid for. Called before each paid request (saved_work.py):
        when this raises, the request is not sent."""
        self._json('records', 'POST', '/records', {'records': records})

    def _stored(self, send):
        status, body, headers = self._insist('upload', send)
        if status >= 300:
            raise NotAccepted('upload', status)
        return body, headers

    def _upload_parts(self, path: Path, t: dict):
        """The storage's multipart protocol: create, the parts, complete."""
        def step(action, data, **extra):
            head = {**t['headers'], 'x-mpu-action': action, **extra}
            return json.loads(self._stored(lambda: http('POST', t['multipart_url'], data, head, timeout=300))[0])
        up = step('create', b'')
        ids = {'x-mpu-key': urllib.request.quote(up['key'], safe=''), 'x-mpu-upload-id': up['uploadId']}
        parts = []
        with open(path, 'rb') as f:
            while chunk := f.read(PART_BYTES):
                n = len(parts) + 1
                sent = step('upload', chunk, **ids, **{'x-mpu-part-number': str(n)})
                parts.append({'partNumber': n, 'etag': sent['etag']})
        step('complete', json.dumps(parts).encode(), **ids, **{'Content-Type': 'application/json'})


class Progress:
    """What the customer sees while a stage runs: each new step, and the same step again when one takes long, so the
    app never takes a working run for a lost one."""

    def __init__(self, app: App, every=2.0, heartbeat=HEARTBEAT_S, save_every=SAVE_S):
        self.app, self.every, self.heartbeat, self.save_every = app, every, heartbeat, save_every
        self.work, self.saved_turns, self.saved_at, self.checkpoints = None, 0, float('-inf'), 0
        self.job_dir, self.last, self.at, self.sent, self.stage = None, None, 0.0, 0.0, None
        self._stop, self._seen = threading.Event(), None
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def step(self, text, progress, stage=None):
        """`stage`: the app's name for the part of an agent's job (web/ENGINE_CONTRACT.md)."""
        self.last, self.at = text, max(self.at, round(progress, 3))  # a second attempt does not move the bar back
        self.sent, self.stage = time.monotonic(), stage
        self.app.running(text, self.at, stage)

    def watch(self, job_dir: Path, work: Path | None = None):
        """Follow a guarded job's own report, or an agent's job folder, from here on. `work`: the run's work folder,
        for an agent's job, whose saved work then also goes to the app while it runs."""
        self.job_dir, self.work = job_dir, work

    def save(self):
        """Upload the stage's folder when the agent has paid for another turn since the last time."""
        try:
            turns = json.loads((self.job_dir / 'state.json').read_text())['turns']
        except (OSError, ValueError):  # none yet, or caught in the middle of a write: next time
            return
        if turns == self.saved_turns or time.monotonic() - self.saved_at < self.save_every:
            return
        self.saved_at = time.monotonic()
        try:
            zipped, _ = saved_work.archive('build', self.work, paid_only=False, name=f'work-{self.checkpoints + 1}.zip')
            files = self.app.upload([{'name': zipped.name, 'path': str(zipped)}])
            self.app.running(self.last, self.at, self.stage, files)
            zipped.unlink()
        except (NotAccepted, NotCurrent, OSError) as e:  # the job goes on; the next turn tries again
            say('work_not_saved', run=self.app.run_id, error=describe(e))
            return
        self.saved_turns, self.checkpoints = turns, self.checkpoints + 1

    def _loop(self):
        while not self._stop.wait(self.every):
            self.poll()
            if self.work is not None:
                self.save()

    def poll(self):
        new = self._pipeline_step()
        if new and new != self._seen:
            self._seen = new
            attempt, name = new
            order = list(STEP_PLAIN)
            at = 0.05 + 0.9 * order.index(name) / len(order) if name in STEP_PLAIN else self.at
            self.step(STEP_PLAIN.get(name, OTHER_STEP) + (' (refining the design)' if attempt != '00' else ''), at)
        elif self.stage == 'building' and self.job_dir and any(self.job_dir.glob('handover/try_*')):
            self.step('Checking the piece', 0.5, 'checks')
        elif self.last and time.monotonic() - self.sent >= self.heartbeat:
            self.step(self.last, self.at, self.stage)

    def _pipeline_step(self):
        reports = sorted(self.job_dir.glob('attempts/*/job_report.json')) if self.job_dir else []
        if not reports:
            return None
        try:
            steps = json.loads(reports[-1].read_text()).get('steps')
        except (OSError, ValueError):  # caught in the middle of a write: next time
            return None
        return (reports[-1].parent.name, steps[-1].get('step')) if steps else None

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self.thread.join(timeout=30)


# ---------------------------------------------------------------- files

def download(url, dest: Path) -> Path:
    """Plain GET: the link is signed. Tried again unless the answer is a clear no."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    for wait in (*DOWNLOAD_WAITS, None):
        try:
            with urllib.request.urlopen(url, timeout=120) as r, open(dest, 'wb') as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            return dest
        except OSError as e:
            if wait is None or (isinstance(e, urllib.error.HTTPError) and e.code < 500):
                raise
            time.sleep(wait)


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def safe_name(name: str) -> str:
    """A file name the app takes: [A-Za-z0-9._-], at most 120 characters."""
    n = NAME_RE.sub('_', name)
    if len(n) > 120:
        stem, dot, ext = n.rpartition('.')
        n = (stem[:119 - len(ext)] + '.' + ext) if dot else n[:120]
    return n


# ---------------------------------------------------------------- the order

KARATS = ('18k', '21k', '22k', '14k')
MM_PER = {'cm': 10, 'in': 25.4}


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
        return {'length_mm': float(s['value']) * MM_PER[s['unit']]}
    return None


def karat_of(params: dict) -> str:
    k = params.get('karat') or '18k'
    if k not in KARATS:
        raise ValueError(f'karat {k!r}: one of {KARATS}')
    return k


def summary(spec) -> str:
    """One plain sentence (contract §3 analyze)."""
    words = spec.piece.type.split('.')[1:] or [spec.piece.category]
    kind = ' '.join(w.replace('_', ' ') for w in words if w not in ('fashion',))
    noun = pieces.of_spec(spec).noun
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


# ---------------------------------------------------------------- requested changes

STONE_WORDS = {'cz': 'cz', 'cubic zirconia': 'cz', 'moissanite': 'moissanite', 'lab diamond': 'diamond_lab',
               'lab grown diamond': 'diamond_lab', 'natural diamond': 'diamond_natural'}
COLOUR_WORDS = {'yellow': 'yellow', 'white': 'white', 'rose': 'rose', 'pink': 'rose'}
WEIGHT_WORDS = {'lighter': 'lightest', 'lightest': 'lightest', 'heavier': 'recommended', 'sturdier': 'recommended'}
# words that carry no wish of their own. Any other word means the request is about more than the order (one part of
# the piece, a "not", another material) and is not read as a change of the order
FILLER = frozenset((
    'please make it all in to the a an of my this i we want would like could can you change switch use go for with be '
    'as possible instead ring bracelet bangle necklace pendant earrings piece design whole entire gold colour color stone '
    'stones version bit little much have prefer long').split())
SIZE_LIMITS = {'us': (3, 13), 'eu': (41, 76)}
LENGTH_UNITS = {'cm': 'cm', 'centimeters': 'cm', 'centimetres': 'cm', 'in': 'in', 'inch': 'in', 'inches': 'in'}


def read_clause(clause: str, params: dict) -> dict | None:
    """One wish -> the parts of the order it changes ({'karat': '21k', ...}), or None when it is about anything else.
    Strict on purpose: "white gold prongs" is not an order for a white gold ring."""
    t = clause.lower().replace("i'd", 'i').replace('lab-grown', 'lab grown').strip(' .!?')
    t = re.sub(r'\binstead of .*$|\bfrom \w+( gold)?(?= to )|\bnot (yellow|white|rose|pink)( gold)?$', '', t)
    found = {}

    def take(pattern, key, value):
        nonlocal t
        m = re.search(pattern, t)
        if m:
            found[key] = value(m)
            t = t[:m.start()] + ' ' + t[m.end():]
    size = params.get('size') or {}
    if re.search(r'\bstones?\b', t) or re.search(r'\b(' + '|'.join(STONE_WORDS) + r')s?\b', t):
        take(r'\b(' + '|'.join(STONE_WORDS) + r')s?\b', 'stone_type', lambda m: STONE_WORDS[m[1]])
        if re.search(r'\bstones?\b', t) and 'stone_type' not in found:
            return None  # "lighter stones": about the stones, not about the ring's weight
    if size.get('kind') == 'ring':
        take(r'\b(?:size (?:to )?(?:(us|eu) )?|(us|eu) (?:size )?)(\d+(?:\.\d+)?)(?: (us|eu))?\b', 'size',
             lambda m: (m[1] or m[2] or m[4] or str(size.get('system')).lower(), float(m[3])))
    if size.get('kind') == 'length':
        take(r'\b(?:(?:size|length) (?:to )?)?(\d+(?:\.\d+)?) ?(' + '|'.join(LENGTH_UNITS) + r')\b', 'size',
             lambda m: (LENGTH_UNITS[m[2]], float(m[1])))
    take(r'\b(\d\d) ?(?:k|kt|karat|carat)\b', 'karat', lambda m: f'{m[1]}k')
    if re.search(r'\bgold\b', t):  # "white" alone may mean a stone
        take(r'\b(' + '|'.join(COLOUR_WORDS) + r')\b', 'gold_colour', lambda m: COLOUR_WORDS[m[1]])
    if not re.search(r'\bcolou?r\b', t):  # "a lighter colour" is not about weight
        take(r'\b(' + '|'.join(WEIGHT_WORDS) + r')\b', 'weight_version', lambda m: WEIGHT_WORDS[m[1]])
    if not found or set(re.findall(r"[^\s,]+", t)) - FILLER:
        return None
    return found


def clauses(text: str) -> list[str]:
    """A request -> its single wishes. A sentence naming two gold colours stays whole: "yellow and white gold" is one
    wish for a two-tone piece, not an order for white gold."""
    out = []
    for sentence in re.split(r'[;\n]|[.!?](?:\s|$)', text):
        kept = re.sub(r'\binstead of \w+|\bfrom \w+|\bnot \w+', '', sentence.lower())
        two_tone = len(set(re.findall(r'\b(yellow|white|rose|pink)\b', kept))) > 1
        out += [sentence] if two_tone else re.split(r',|\b(?:and|but|also|then)\b', sentence)
    return [c.strip() for c in out if len(re.findall(r'\w', c)) >= 3]


def refusal(found: dict, params: dict) -> str | None:
    """Why the order cannot take this value, in the customer's words, or None when it can."""
    if found.get('karat') and found['karat'] not in KARATS:
        return 'we work in 14k, 18k, 21k and 22k gold'
    if 'stone_type' in found and found['stone_type'] not in (params.get('stone_types') or []):
        return "that stone doesn't suit this design"
    if 'size' in found:
        system, value = found['size']
        if system in LENGTH_UNITS.values():
            piece = piece_ordered(params)
            lo, hi = piece.length_cm
            cm = value * MM_PER[system] / 10
            return None if lo <= cm <= hi else f'a {piece.noun} can be {lo} to {hi} cm long'
        lo, hi = SIZE_LIMITS.get(system, (1, 0))
        if not lo <= value <= hi:
            return 'please tell us a US or EU ring size'
    return None


def plan_changes(params: dict) -> tuple[dict, list[dict], list[dict]]:
    """The customer's wishes, oldest first -> (the order with every change it can take, the wishes left for the
    design itself [{id, text, latest}], what became of the latest request so far [{text, applied, note?}])."""
    order, wishes, outcomes = dict(params), [], []
    for change in params.get('changes') or []:
        for clause in clauses(change['text']):
            found = read_clause(clause, order)
            if found is None:
                wishes.append({'id': change['id'], 'text': clause, 'latest': change['latest']})
                continue
            note = refusal(found, order)
            if note is None:
                if 'size' in found:
                    system, value = found.pop('size')
                    found['size'] = ({'kind': 'length', 'value': value, 'unit': system} if system in MM_PER else
                                     {'kind': 'ring', 'system': system.upper(), 'value': f'{value:g}'})
                now = {**order, 'gold_colour': order.get('gold_colour') or spec_colour(order)}
                if all(same_value(k, now.get(k), v) for k, v in found.items()):
                    note = ("it's already our " + ('lightest' if now['weight_version'] == 'lightest' else 'sturdier')
                            + ' version') if set(found) == {'weight_version'} else "it's already like that"
                else:
                    order.update(found)
            if change['latest']:
                outcomes.append({'text': clause, 'applied': note is None, **({'note': note} if note else {})})
    return order, wishes, outcomes


def ordered_spec(params: dict) -> dict:
    """The reading this order builds: the picked variation's, else the photo's."""
    return (params.get('variation') or {}).get('spec') or params.get('spec') or {}


def spec_colour(params: dict) -> str | None:
    return (ordered_spec(params).get('metal') or {}).get('colour')


def piece_ordered(params: dict) -> pieces.Piece:
    if params.get('piece_type') in pieces.PIECES:
        return pieces.named(params['piece_type'])
    return pieces.of_spec(_module('understand').parse_spec(ordered_spec(params)))


def same_value(key, now, new) -> bool:
    if key != 'size':
        return now == new
    if new['kind'] == 'length':
        return abs(size_of({'size': now})['length_mm'] - size_of({'size': new})['length_mm']) < 0.5
    return (now or {}).get('system') == new['system'] and str((now or {}).get('value')) == new['value']


ORDER_FIELDS = ('karat', 'gold_colour', 'weight_version', 'stone_type', 'size')


def run_job_takes(name: str) -> bool:
    """Whether engine/job.py's run_job has this parameter. retry.guarded_job drops unknown ones without a word, so a
    request must not be called applied because it was passed along."""
    import inspect
    return name in inspect.signature(_module('job').run_job).parameters


class ToldReader:
    """The live reader, told what the piece is: the customer said its first reading was wrong."""

    def __init__(self, provider, piece):
        self.provider, self.piece, self.name = provider, piece, provider.name

    def read(self, image, key=None):
        return self.provider._ask(self.provider.build_request(image, f'the piece is {pieces.named(self.piece).reading}'))


class OrderReader:
    """Gives run_job the reading the customer's order was made from (for a variation: with its edit), so the build
    makes what was shown. A second look at an unsure reading still goes to the live reader."""
    name = 'order'

    def __init__(self, spec: dict, live=None):
        self.spec, self.live = spec, live

    def read(self, image=None, key=None):
        return _module('understand').parse_spec(self.spec)

    def read_views(self, images=None, key=None, stage='views'):
        if self.live is None:
            raise KeyError('no live reader for a second look')
        return self.live.read_views(images, key=key, stage=stage)


def live_reader():
    return _module('understand').AnthropicProvider() if os.environ.get('ANTHROPIC_API_KEY') else None


def read_spec(photo: Path, params: dict, provider=None):
    """-> (DesignSpec, how it was read): the order's own reading, a recorded one (development), or the live reader."""
    U = _module('understand')
    if provider is not None:
        return U.understand(photo, key=params.get('spec_key'), provider=provider), getattr(provider, 'name', '?')
    if params.get('spec'):
        return OrderReader(params['spec']).read(), 'order'
    hit = recorded(photo, params)
    if hit:
        return U.understand(photo, key=hit[0], provider=U.RecordedProvider(hit[1])), f'recorded:{hit[0]}'
    reader = live_reader()
    if reader is None:
        raise RuntimeError('no photo reader: no recorded reading for this photo and no ANTHROPIC_API_KEY')
    piece = params.get('piece_type') or 'auto'
    return U.understand(photo, provider=reader if piece == 'auto' else ToldReader(reader, piece)), reader.name


def bought_reading(photo: Path, params: dict, work: Path, provider=None):
    """read_spec, bought once per photo and piece: it is booked with the app as soon as it is there, and a later run of
    the design takes it from the record."""
    note = saved_work.folder('analyze', work) / 'ledger.json'
    key = saved_work.key_of(photo, piece_type=params.get('piece_type'))
    if note.exists() and (kept := json.loads(note.read_text()))['key'] == key:
        return OrderReader(kept['spec']).read(), kept['how']
    spec, how = read_spec(photo, params, provider)
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(json.dumps({'key': key, 'spec': spec.to_dict(), 'how': how}))
    if keep := _module('tripo_generate').keep_records:           # set by booked_first while a stage runs
        keep()
    return spec, how


def _module(name):
    import importlib
    return importlib.import_module(name)


# ---------------------------------------------------------------- stages

def stage_analyze(photo: Path, params: dict, progress: Progress, work: Path, *, provider=None, gate_method=None, **_):
    G, J, S, W = _module('photo_gate'), _module('job'), _module('stone_policy'), _module('weight')
    progress.step(STEP_PLAIN['photo_gate'], 0.1)
    g = G.check_many([photo], method=gate_method or params.get('gate_method') or 'auto')
    if not g.ok:  # the only decline (ledger #50): ask for a better photo, never charged
        return {'status': 'needs_attention', 'message': ' '.join(g.requests),
                'result': {'needs_attention': {'photo': True, 'reasons': g.requests}}}
    progress.step(STEP_PLAIN['understand'], 0.4)
    spec, how = bought_reading(photo, params, work, provider)
    karat = karat_of(params)
    size = size_of(params)
    progress.step(STEP_PLAIN['stone_options'], 0.7)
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
    piece = pieces.of_spec(spec)
    return {'status': 'done', 'result': {
        'piece_type': piece.name, 'summary': summary(spec), 'has_stones': bool(spec.stones),
        'stone_options': options, 'weights': {k: weights[k] for k in W.KARATS if k in weights},
        'gold_colour': spec.metal.colour if spec.metal is not None else None, 'spec': spec.to_dict(),
        'needs_size': piece.size is not None, 'reader': how}}


def stage_variations(photo: Path, params: dict, progress: Progress, work: Path, *, provider=None, client=None,
                     vrun=None, judge=None, **_):
    VA = _module('variations')
    progress.step(STEP_PLAIN['understand'], 0.1)
    spec, _how = read_spec(photo, params, provider)
    progress.step('Designing variations of your piece', 0.3)
    if judge is None and os.environ.get('ANTHROPIC_API_KEY'):
        judge = VA.AnthropicVariationJudge()
    paid = saved_work.folder(stage='variations', work=work)  # what earlier runs of this design bought is in there
    # a picture belongs to the photo and the design it was made from: another one starts an empty folder, on one budget
    out = paid / saved_work.key_of(photo, spec=spec.to_dict())
    # the pictures' cap, not a design's whole: the build buys forms under its own (retry.MAX_TRIPO_CALLS, 3 of 40
    # credits), so one design is up to 220 credits
    res = (vrun or VA.run_job)({'spec': spec.to_dict(), 'photo': str(photo), 'out_dir': str(out),
                                'n': int(params.get('n') or 4), 'budget_path': str(paid / 'credits.json'),
                                'budget_cap': float(params.get('variation_credit_cap') or 100)},
                               client=client, judge=judge)
    (work / 'variations.json').write_text(json.dumps(res, indent=1, default=str))
    if judge is None:  # nobody looked whether an edited picture still shows the customer's design; a recolour is exact
        for v in res['variations']:
            if v.get('method') != 'recolour':
                v['image'] = None
    result, files = VA.to_contract(res)
    if len(result['variations']) < 2:
        raise RuntimeError(f"only {len(result['variations'])} variation(s) may be shown")
    specs = {v['id']: v.get('spec') for v in res['variations']}
    for v in result['variations']:
        v['spec'] = specs[v['id']]  # what `build` makes when the customer picks this one
    progress.step('Uploading the variation images', 0.9)
    return {'status': 'done', 'result': result, 'files': files}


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
    add('job_report.json')  # kept, never offered as a download: a factory's report is checked against it (#133)
    grams = out.get('grams') or {}
    weights = {k: {'recommended': {'g': v['recommended']}, 'lightest': {'g': v['lightest']}}
               for k, v in grams.items() if isinstance(v, dict) and 'recommended' in v}
    att = next((a for a in report.get('attempts', []) if a.get('attempt') == report.get('delivered_attempt')), {})
    checks = (att.get('verify') or {}).get('checks') or {}
    cast = checks.get('castability', {}).get('status')
    notes = [f"{n}: {c.get('reason')}" for n, c in checks.items() if c.get('status') == 'warn' and c.get('reason')]
    result = {'renders': renders, 'renders_metal_only': renders_metal_only, 'weights': weights, 'deliverables': deliverables,
              'checks': {'castable': cast in ('pass', 'warn') and out.get('castability') != 'fail', 'notes': notes,
                         'renders_deliverable': preset not in LOOK_DEV_PRESETS},
              'karat': karat}
    return result, files


def previews(files: list[dict], names: list[str], out: Path) -> tuple[dict, list[dict]]:
    """A small WebP of each render for the page (the renders themselves are several MB each)."""
    from PIL import Image
    out.mkdir(parents=True, exist_ok=True)
    made, extra = {}, []
    for f in files:
        if f['name'] not in names:
            continue
        name = safe_name(f"small_{Path(f['name']).stem}.webp")
        with Image.open(f['path']) as im:
            im = im.convert('RGB')
            im.thumbnail((PREVIEW_SIDE, PREVIEW_SIDE))
            im.save(out / name, 'WEBP', quality=86)
        made[f['name']] = name
        extra.append({'name': name, 'path': str(out / name)})
    return made, extra


def change_outcomes(outcomes: list[dict], wishes: list[dict], delivery: Path) -> list[dict]:
    """Every wish of the latest request gets an answer. The design's own ones are answered by run_job's
    job_report.json `changes`; one it does not mention was not made."""
    said = {c.get('text'): c for c in json.loads((delivery / 'job_report.json').read_text()).get('changes') or []}
    mine = [{'text': w['text'], 'applied': said.get(w['text'], {}).get('applied') is True,
             **({'note': said[w['text']]['note']} if said.get(w['text'], {}).get('note') else {})}
            for w in wishes if w['latest']]
    return outcomes + mine


def finished_build(report: dict, job_dir: Path, params: dict, work: Path) -> dict:
    """A delivered guarded job -> the stage's answer; `finalizing` when it may not be offered for sale."""
    order, wishes, outcomes = plan_changes(params)
    result, files = build_result(report, job_dir / 'delivery', karat_of(order))
    checks = result['checks']
    # a draft (#348) is rendered again, never shown; a design is not for sale before the app has its pictures
    if not checks['castable'] or not checks['renders_deliverable'] or len(result['renders']) < MIN_RENDERS:
        return finalizing(report)
    result['previews'], small = previews(files, result['renders'] + result['renders_metal_only'], work / 'previews')
    if params.get('changes'):
        result['changes'] = change_outcomes(outcomes, wishes, job_dir / 'delivery')
        result['order'] = {k: order[k] for k in ORDER_FIELDS if order.get(k) != params.get(k)}
    return {'status': 'done', 'result': result, 'files': files + small}


def handed_over_build(job_dir: Path, params: dict, work: Path) -> dict:
    """finished_build for a job folder the jeweller agent handed over."""
    H = _module('handed_over')
    order = plan_changes(params)[0]
    try:
        report, extra, also = H.delivery(job_dir, order, size_of(order), work / 'handed_over')
    except H.NotDeliverable as e:
        raise SystemExit(f'not delivered: {e}') from e
    if held := extra.pop('held'):
        say('TAKE_THIS_PIECE_OVER', agent='delivered', why=held[0])
        return {**finalizing(report), 'message': held[0][:300]}
    out = finished_build(report, work / 'handed_over', params, work)
    if out['status'] == 'done':
        out['result'] |= extra
        named = {f['name'] for f in out['files']}
        out['files'] += [f for f in also if f['name'] not in named]
    return out


def finalizing(report: dict) -> dict:
    return {'status': 'finalizing', 'result': {'finalizing': {
        'eta_minutes': int(report.get('eta_minutes') or ETA_MINUTES), 'attempts': len(report.get('attempts', []))}}}


def not_delivered(made: dict) -> dict:
    """An agent job that ended without both versions -> the build's report. Only a poor photo is ever said to the
    customer (FOUNDER_INSTRUCTIONS row 50); the rest is `finalizing` to them and a reason for us."""
    status, why = made.get('status'), str(made.get('needed') or made.get('why') or '')
    if status == 'needs_better_photo' and why:
        return {'status': 'needs_attention', 'message': why, 'result': {'needs_attention': {'photo': True, 'reasons': [why]}}}
    if status in ('cannot_be_made', 'not_finished'):
        say('TAKE_THIS_PIECE_OVER', agent=status, why=why)
        return {**finalizing({}), 'status': 'cannot_be_made', 'message': f'{status}: {why}'[:300]}
    if status == 'standard_only':
        return {**finalizing({}), 'message': 'only the standard version is done: the lightweight version is still owed'}
    raise SystemExit(f'not delivered: an agent job that ended {status!r} is not understood')


def take_up_saved_work(order: dict, stage: str, work: Path):
    """Put back what earlier runs of this stage left. When there is something and it cannot be had, this raises: the
    stage ends before anything is bought, and the app alerts a person."""
    saved = next((f for f in order.get('saved_files') or [] if f['name'] == 'work.zip'), None)
    texts = order.get('records') or {}
    if saved is None and not texts:
        return
    zipped = None
    if saved is not None:
        try:
            zipped = download(saved['url'], work / 'input' / 'work.zip')
        except OSError as e:
            raise saved_work.Unreadable(f'the saved work cannot be downloaded: {e!r}') from e
        if sha256_file(zipped) != saved['sha256']:
            raise saved_work.Unreadable('the saved work is not the file that was uploaded')
    saved_work.restore(stage, work, zipped, texts)


def stage_build(photo: Path, params: dict, progress: Progress, work: Path, *, deadline: Deadline | None = None,
                guard=None, vision=None, model=None, **_):
    if agent_build_on():
        deadline = deadline or Deadline.start()
        with _module('job_cost').counted(saved_work.folder('build', work) / saved_work.AGENT, deadline.started):
            return agent_build(photo, params, progress, work, deadline, model)
    order, wishes, outcomes = plan_changes(params)
    # what the design cannot answer is said before anything is built: a wish that was not understood changes nothing
    unread = [w for w in wishes if not run_job_takes('changes') or not _module('changes').read(w['text'])]
    outcomes += [{'text': w['text'], 'applied': False} for w in unread if w['latest']]
    wishes = [w for w in wishes if w not in unread]
    asked = any(c['latest'] for c in params.get('changes') or [])
    if asked and not any(w['latest'] for w in wishes) and not any(o['applied'] for o in outcomes):
        return {'status': 'unchanged', 'result': {'changes': outcomes}}  # said before anything is built or paid for

    Rt = _module('retry')
    karat = karat_of(order)
    variation = params.get('variation') or {}
    kw = {'design': 'design', 'deadline': deadline or Deadline.start(), 'gold_colour': order.get('gold_colour'),
          'max_seconds': min(float(params.get('max_seconds') or NEW_ATTEMPT_SECONDS), NEW_ATTEMPT_SECONDS)}
    if wishes:
        kw['changes'] = wishes
    spec = variation.get('spec') or params.get('spec')
    hit = None if spec else recorded(photo, params)
    if spec:
        kw.update(spec_key='order', understand_provider=OrderReader(spec, live_reader()))
    elif hit:  # development
        kw.update(spec_key=hit[0], understand_provider=_module('understand').RecordedProvider(hit[1]))
    if run_job_takes('cad'):  # ledger #59/#66: a customer's piece is CAD, never a repaired mesh
        kw.update(cad=True, cad_only=True)
        if os.environ.get('ANTHROPIC_API_KEY'):
            kw['judge'] = 'anthropic'
    if variation.get('image_url'):
        photo = download(variation['image_url'], work / 'input' / 'variation')
        photo = photo.rename(photo.with_suffix(_photo_ext(photo)))
    glb = download(params['glb_url'], work / 'input' / 'reuse.glb') if params.get('glb_url') else None
    if vision is None:
        J = _module('judge')
        if params.get('judgments'):
            vision = J.RecordedVisionProvider(ROOT / params['judgments'])
        elif os.environ.get('ANTHROPIC_API_KEY'):
            vision = _module('card_judge').CardJudge()
    calls = params.get('max_tripo_calls')
    job_dir = saved_work.folder('build', work)
    asks = {'order': {k: order.get(k) for k in ORDER_FIELDS}, 'spec': spec, 'wishes': wishes}
    if saved_work.same_order(work, saved_work.key_of(photo, **asks)):  # nothing that is built or judged is done twice
        kw['resume'] = True
    progress.step('Starting your design', 0.02)
    progress.watch(job_dir)
    report = (guard or Rt.guarded_job)(
        photo, size_of(order), int(karat.rstrip('k')), order.get('weight_version') or 'recommended',
        order.get('stone_type') or 'cz', job_dir, glb=glb, vision=vision, vision_key=params.get('judgment_key'),
        max_tripo_calls=Rt.MAX_TRIPO_CALLS if calls is None else int(calls), **kw)
    progress.poll()
    if report['status'] == 'declined':  # the photo gate asks for a better photo (the one allowed decline)
        return {'status': 'needs_attention', 'message': report['customer_message'],
                'result': {'needs_attention': {'photo': True, 'reasons': report['requests'], 'attempts': 1}}}
    if report['status'] != 'delivered':
        return finalizing(report)
    progress.step('Uploading your renders and files', 0.97)
    return finished_build(report, job_dir, params, work)


def agent_build_on() -> bool:
    """ENGINE_AGENT_BUILD: who makes a customer's build. Unset or 'off': the older pipeline. 'on': the jeweller agent."""
    value = os.environ.get('ENGINE_AGENT_BUILD') or 'off'
    if value not in ('on', 'off'):
        raise ValueError(f"ENGINE_AGENT_BUILD is 'on' or 'off', not {value!r}")
    return value == 'on'


def lay_job(job_dir: Path, params: dict, photo: Path, saved: Path) -> dict:
    """The jeweller agent's job folder for this order, with what a change round starts from (`saved`: the design's saved
    build folder). -> the order as written. cutout.NotPlain when the photo cannot be used."""
    H, L = _module('handed_over'), _module('jeweller.loop')
    applied, wishes, _ = plan_changes(params)
    asked = H.order_of(applied, size_of(applied))
    if wishes:
        asked['wishes'] = [w['text'] for w in wishes]
    accepted = saved / saved_work.ACCEPTED
    if accepted.is_dir():
        asked['earlier'] = EARLIER
    L.new_job(job_dir, photo, asked)
    if accepted.is_dir():
        for name in ('build.py', 'reading.yaml', 'sizes.yaml'):
            if name != 'sizes.yaml' or (accepted / name).is_file():    # a piece accepted before sizes were listed
                shutil.copyfile(accepted / name, job_dir / 'bench' / name)
        if (accepted / 'piece.stl').is_file():                         # outside the bench: to measure against
            shutil.copyfile(accepted / 'piece.stl', job_dir / 'accepted.stl')
    elif params.get('changes'):
        say('NO_ACCEPTED_PIECE', what='changes were asked and the piece starts from the photo')
    return asked


EARLIER = ('the customer accepted a piece before this request: your folder holds its `build.py` and `reading.yaml`. '
           'Read `build.py` first and change only what the wishes ask. Do not start the piece again. '
           'Before `hand_over`, call `brief` for this `reading.yaml` and `read` the skill pages it names.')


def accepted_piece_opened(job_dir: Path) -> bool:
    """True when the agent read the seeded build.py before it wrote over it, by its talk log."""
    for talk in sorted(job_dir.glob('log/talk_*.jsonl'), key=lambda p: int(p.stem.split('_')[1])):
        for line in talk.read_text(encoding='utf-8').splitlines():
            for block in json.loads(line)['message']['content']:
                if block.get('type') == 'tool_use' and block['input'].get('path') == 'build.py':
                    return block['name'] == 'read'
    return False


def took(job_dir: Path, step: str, since: float, run_id: str):
    """Where the order's hour goes: <job>/times.json, kept with the saved work, seconds added up over lost runs; each
    hand-over's own steps (rebuild, sign-offs, judge) beside them. The public log gets the same numbers."""
    if not job_dir.is_dir():                                           # a photo that was declined has no record
        return
    record = job_dir / 'times.json'
    times = json.loads(record.read_text()) if record.exists() else {'seconds': {}}
    spent = time.time() - since
    times['seconds'][step] = round(times['seconds'].get(step, 0) + spent, 1)
    tries = sorted(job_dir.glob('handover/try_*/handover.json'), key=lambda p: int(p.parent.name[4:]))
    times['hand_overs'] = [json.loads(p.read_text())['seconds'] for p in tries]
    record.write_text(json.dumps(times, indent=1))
    say('step_took', run=run_id, step=step, seconds=round(spent, 1))


def stamp(job_dir: Path, what: str):
    """The clock time `what` happened, beside the durations in <job>/times.json."""
    record = job_dir / 'times.json'
    times = json.loads(record.read_text()) if record.exists() else {'seconds': {}}
    times[what] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    record.write_text(json.dumps(times, indent=1))


CLOSE_SECONDS = 30                      # a job whose time is up still gets this long to end by itself


@contextlib.contextmanager
def cut_at(by: float):
    """OutOfTime in this thread at `by` (time.time()), whatever it waits for: a tool, a check, the judge. A single call into
    native code ends first. Not deadline.watched: the agent's job, its model meter and its app stay in this process."""
    def cut(*_):
        raise OutOfTime("the job's time is over")
    before = signal.signal(signal.SIGALRM, cut)
    signal.setitimer(signal.ITIMER_REAL, max(by - time.time(), 0.01))
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, before)


def step_cut(job) -> str:
    """The tool the agent's job was in, for us to read: its last call, and for a hand-over the checker's steps."""
    lines = job.talk.read_text(encoding='utf-8').splitlines() if job.talk.exists() else []
    calls = [block for line in lines
             for block in json.loads(line)['message']['content'] if block.get('type') == 'tool_use']
    if not calls:
        return 'designing'
    if calls[-1]['name'] != 'hand_over':
        return calls[-1]['name']
    return f'hand_over ({", ".join(job.shop.handover.seconds) or "started"})'


def agent_build(photo: Path, params: dict, progress: Progress, work: Path, deadline: Deadline, model=None) -> dict:
    """The build stage by the jeweller agent, in the design's saved work, so that a run that was lost goes on from its
    last turn: nothing is bought twice, and time and money already spent count to the same limits."""
    H, L, G = _module('handed_over'), _module('jeweller.loop'), _module('photo_gate')
    cutout = _module('bench.cutout')
    applied, wishes, _ = plan_changes(params)
    variation = params.get('variation') or {}
    if variation.get('image_url'):
        photo = download(variation['image_url'], work / 'input' / 'variation')
        photo = photo.rename(photo.with_suffix(_photo_ext(photo)))
    build = saved_work.folder('build', work)
    saved_work.same_order(work, saved_work.key_of(photo, order={k: applied.get(k) for k in ORDER_FIELDS}, wishes=wishes))
    job_dir = build / saved_work.AGENT
    since = time.time()
    if not (job_dir / 'order.json').exists():                        # else the agent goes on where it was
        progress.step(STEP_PLAIN['photo_gate'], 0.05, 'reading')
        gate = G.check_many([photo], method=params.get('gate_method') or 'auto')
        reasons = list(gate.requests) if not gate.ok else []
        if not reasons:
            try:
                lay_job(job_dir, params, photo, build)
            except cutout.NotPlain as e:
                reasons = [str(e)]
        if reasons:                                                  # the only decline (ledger #50)
            return {'status': 'needs_attention', 'message': ' '.join(reasons),
                    'result': {'needs_attention': {'photo': True, 'reasons': reasons, 'attempts': 1}}}
    forms = build / saved_work.PAID['build'] / 'forms'               # under the records booked_first books
    forms.mkdir(parents=True, exist_ok=True)
    if not (job_dir / 'forms').exists():
        (job_dir / 'forms').symlink_to(Path('..') / saved_work.PAID['build'] / 'forms')
    took(job_dir, 'photo_check', since, progress.app.run_id)
    state = job_dir / 'state.json'
    used = json.loads(state.read_text())['seconds'] if state.exists() else 0
    minutes = min(L.Limits.minutes, (used + max(deadline.stl_by - time.time(), 0)) / 60)
    progress.step('Designing your piece', 0.1, 'building')
    progress.watch(job_dir, work)
    order = json.loads((job_dir / 'order.json').read_text())
    model = model or _module('jeweller.model').Model()
    ask = model.say

    def ask_while_wanted(*a, **k):                                   # a replaced run pays for no more turns
        if not progress.app.running(progress.last, progress.at, progress.stage):
            raise NotCurrent('progress')
        return ask(*a, **k)
    model.say = _module('job_cost').metered(model, ask_while_wanted, job_dir)
    since = time.time()
    job = L.Job(job_dir, order, model, L.Limits(minutes=minutes))
    try:
        with cut_at(max(deadline.stl_by, time.time() + CLOSE_SECONDS)):
            made = job.run()
    except OutOfTime:                                                  # what is on disk stays; we are told where it stood
        step = step_cut(job)
        say('CUT_AT_THE_HOUR', run=progress.app.run_id, step=step)
        made = job.close({'status': 'not_finished', 'why': f'the time limit ended during {step}'})
    took(job_dir, 'design', since, progress.app.run_id)                # its own checks and hand-overs included
    if 'earlier' in order:                                             # a change round: was the accepted piece used?
        say('accepted_piece', run=progress.app.run_id, opened=accepted_piece_opened(job_dir))
    if made['status'] != 'delivered':
        return not_delivered(made)
    asked = plan_changes(params)[0]
    try:                                        # the files first: they are checked and stamped before any picture
        H.signed_off_files(job_dir, asked, size_of(asked))
    except H.NotDeliverable as e:
        raise SystemExit(f'not delivered: {e}') from e
    stamp(job_dir, 'files_verified_at')
    progress.step('Drawing your pictures', 0.8, 'pictures')
    H.keep_accepted(job_dir, build / saved_work.ACCEPTED)   # saved first: late pictures must not lose the piece
    if (job_dir / 'accepted.stl').is_file():                           # what changed, asked for or not
        moved = H.moved_since_accepted(job_dir)
        (job_dir / 'against_accepted.json').write_text(json.dumps(moved, indent=1))
        say('against_accepted', run=progress.app.run_id, **moved)
    since = time.time()
    try:
        H.render(job_dir, params.get('weight_version') or 'recommended', by=deadline.pictures_by)
    except H.PicturesLate as e:
        say('PICTURES_LATE', why=str(e))
        return finalizing({})
    finally:
        took(job_dir, 'pictures', since, progress.app.run_id)
    out = handed_over_build(job_dir, params, work)
    progress.step('Uploading your renders and files', 0.97, 'pictures')
    return out


STAGE_FNS = {'analyze': stage_analyze, 'variations': stage_variations, 'build': stage_build}


# ---------------------------------------------------------------- one run

def dev_params() -> dict:
    """Development only (ledger #35), never sent by the app:
    spec_key         replay a recorded DesignSpec reading (without it, one recorded for this exact photo is used)
    gate_method      'classical': the photo gate without its segmentation model
    glb_url          reuse a Tripo GLB (no credits)
    judgments, judgment_key   recorded vision judgments for verify's design match
    max_tripo_calls  0 for runs that must spend no credits (default retry.MAX_TRIPO_CALLS)"""
    return json.loads(os.environ.get('ENGINE_DEV_PARAMS') or '{}')


def mask(value):
    """Tell the workflow runner to hide a value should anything print it."""
    if value and os.environ.get('GITHUB_ACTIONS'):
        print(f'::add-mask::{value}', flush=True)


def stopped(stage: str) -> dict:
    """What a stage that broke answers: a build goes to a person (ledger #50), the others are offered again."""
    return finalizing({}) if stage == 'build' else {'status': 'failed'}


def upload_saved_work(app: App, stage: str, work: Path, done=False) -> list[dict]:
    """What the next run of this stage goes on with, or the person who finishes it: the records of everything paid for,
    then the work folder (of a finished build only its paid part, for a change round) and the log. Best effort: the
    final report must go out even when this cannot be saved. The records go first: an archive never says less than they."""
    log = work / 'engine.log'
    files = [{'name': log.name, 'path': str(log)}] if log.exists() and not done else []
    try:
        if stage in saved_work.FOLDER:
            if texts := saved_work.records(stage, work):
                app.book(texts)
            zipped, left_out = saved_work.archive(stage, work, paid_only=done)
            if left_out:
                say('work_not_all_saved', bytes_over=left_out)
            if zipped is not None:
                files.append({'name': zipped.name, 'path': str(zipped)})
        return app.upload(files)
    except (NotAccepted, NotCurrent, OSError) as e:
        say('work_not_saved', run=app.run_id, error=describe(e))
        return []


@contextlib.contextmanager
def booked_first(app: App, stage: str, work: Path):
    """While a stage that can buy something runs, every paid request is booked with the app before it is sent."""
    if stage not in saved_work.FOLDER:
        yield
        return
    T = _module('tripo_generate')
    T.keep_records = lambda: app.book(saved_work.records(stage, work))
    try:
        yield
    finally:
        T.keep_records = None


def run_stage(app: App, work: Path, **kw) -> dict:
    """One stage, from the app's order to the accepted final report -> {'stage', 'report', 'error'}.
    NotCurrent: there is nothing to do. NotAccepted: the app could not be reached; the report waits in the outbox."""
    order = app.order()
    stage, params = order['stage'], {**order['params'], **dev_params()}
    for url in (order['photo_url'], (params.get('variation') or {}).get('image_url'),
                *(f['url'] for f in order.get('saved_files') or [])):
        mask(url)
    say('stage_started', run=app.run_id, stage=stage, attempt=order['attempt'])
    t0, error = time.time(), None
    # the clock runs from the moment the workflow began (engine.yml), the install included
    deadline = Deadline.start(os.environ.get('ENGINE_STARTED_AT') or None)
    with private_output(work / 'engine.log'):
        try:
            with Progress(app) as progress, booked_first(app, stage, work):
                take_up_saved_work(order, stage, work)
                photo = download(order['photo_url'], work / 'input' / 'photo')
                photo = photo.rename(photo.with_suffix(_photo_ext(photo)))
                out = STAGE_FNS[stage](photo, params, progress, work=work, deadline=deadline, **kw)
                if out.get('files'):
                    out['files'] = app.upload(out['files'])
                agent = (work / 'build' / saved_work.AGENT).exists()
                if stage == 'build' and (out['status'] == 'done' or agent and out['status'] != 'finalizing'):
                    out['files'] = out.get('files', []) + upload_saved_work(app, stage, work, done=True)
            report = None if out['status'] == 'finalizing' else app.finish(**out)
        except NotCurrent:
            raise
        except NotAccepted as e:
            if e.status is None or e.status == 429 or e.status >= 500:
                raise
            error, out, report = describe(e), stopped(stage), None  # refused for what it says: a person looks at it
        except (Exception, SystemExit) as e:  # noqa: BLE001 - a helper's sys.exit is one more way to break
            traceback.print_exc()
            error, out, report = describe(e), stopped(stage), None
        if error:
            say('stage_broke', run=app.run_id, stage=stage, error=error)
        if report is None:
            report = app.finish(**{**out, 'message': error, 'files': upload_saved_work(app, stage, work)})
    say('stage_ended', run=app.run_id, stage=stage, reported=report['status'], seconds=round(time.time() - t0))
    return {'stage': stage, 'report': report, 'error': error}


def start(app: App):
    """Before the long install: the customer sees that work has begun, and a run nobody waits for ends here."""
    try:
        order = app.order()
        current, stage = 'true', order['stage']
        app.running('Starting', 0.01)
    except NotCurrent:
        current, stage = 'false', ''
    say('run_checked', run=app.run_id, current=current, stage=stage)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write(f'current={current}\nstage={stage}\n')


def close(app: App, work: Path):
    """After the stage was cut off (out of time, cancelled, out of memory): the app still gets its final report."""
    kept = json.loads(app.outbox.read_text()) if app.outbox.exists() else None
    if kept and kept['accepted']:
        say('nothing_to_close', run=app.run_id)
        return
    if kept:
        app.finish(**kept['body'])
    else:
        stage = app.order()['stage']
        app.finish(**{**stopped(stage), 'message': 'cut off', 'files': upload_saved_work(app, stage, work)})


def deliver(app: App, job_dir: Path, work: Path):
    """Send a build made outside this run: `job_dir` is a delivered guarded job, or a job folder the jeweller agent
    handed over (handed_over.py). Either passes the same checks as any other."""
    order = app.order()
    if order['stage'] != 'build':
        raise SystemExit('only a build can be delivered')
    if (job_dir / 'result.json').exists():
        made = json.loads((job_dir / 'result.json').read_text())
        if made.get('status') != 'delivered':
            end = not_delivered(made)
            app.finish(**end, files=save_design(app, order, job_dir, work, accepted=False))
            return
        out = handed_over_build(job_dir, order['params'], work)
        if out['status'] == 'finalizing' and out.get('message'):     # held for a person: the work is kept, nothing sold
            app.finish(**out, files=save_design(app, order, job_dir, work, accepted=False))
            return
    else:
        out = finished_build(json.loads((job_dir / 'job_report.json').read_text()), job_dir, order['params'], work)
    if out['status'] != 'done':
        raise SystemExit('not delivered: castability or the final renders are missing')
    if not (job_dir / 'result.json').exists():
        app.finish(**{**out, 'files': app.upload(out['files'])})
        return
    app.finish(**{**out, 'files': app.upload(out['files']) + save_design(app, order, job_dir, work, accepted=True)})


def prepare(app: App, job_dir: Path, work: Path):
    """Lay an app build order out as the jeweller agent's job folder, for whoever works it: order.json and photo.png
    (the picked variation's picture, when there is one). What came of it goes back with `deliver`."""
    order = app.order()
    if order['stage'] != 'build':
        raise SystemExit('only a build can be prepared')
    if (job_dir / 'order.json').exists():
        raise SystemExit(f'{job_dir} already holds a job: give an empty folder')
    params = order['params']
    url = (params.get('variation') or {}).get('image_url') or order['photo_url']
    photo = download(url, work / 'input' / 'photo')
    with tempfile.TemporaryDirectory(dir=work) as tmp:           # a change round edits the piece the customer accepted
        take_up_saved_work(order, 'build', Path(tmp))
        saved = saved_work.folder('build', Path(tmp))
        asked = lay_job(job_dir, params, photo, saved)
        forms = saved / saved_work.PAID['build'] / 'forms'
        if forms.is_dir():                                       # bought once per design; they count to the job's cap
            shutil.copytree(forms, job_dir / 'forms')
    say('job_prepared', run=app.run_id, kind=asked.get('kind'), wishes=len(asked.get('wishes', [])))


def save_design(app: App, order: dict, job_dir: Path, work: Path, accepted: bool) -> list[dict]:
    """Put an agent job into the design's saved work, with what earlier runs left there: the forms it bought (their
    records are booked with the app) and, after a delivery, the accepted piece. -> the uploaded files."""
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        take_up_saved_work(order, 'build', Path(tmp))
        root = saved_work.folder('build', Path(tmp))
        if accepted:
            _module('handed_over').keep_accepted(job_dir, root / saved_work.ACCEPTED)
        if (job_dir / 'forms').is_dir():
            shutil.copytree(job_dir / 'forms', root / saved_work.PAID['build'] / 'forms', dirs_exist_ok=True)
        return upload_saved_work(app, 'build', Path(tmp), done=True)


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
    ap = argparse.ArgumentParser(description="One stage of a customer's design (web/ENGINE_CONTRACT.md).")
    ap.add_argument('command', choices=('start', 'run', 'close', 'prepare', 'deliver'))
    ap.add_argument('--run-id', default=os.environ.get('RUN_ID'))
    ap.add_argument('--work', type=Path, default=ROOT / 'jobs' / 'stage')
    ap.add_argument('--job-dir', type=Path)
    a = ap.parse_args(argv)
    if a.command in ('prepare', 'deliver') and not a.job_dir:
        ap.error(f'{a.command} needs --job-dir')
    a.work.mkdir(parents=True, exist_ok=True)
    app = App(a.run_id, work=a.work)
    os.environ.pop('ENGINE_CALLBACK_SECRET', None)  # nothing the stage starts needs it
    try:
        if a.command == 'start':
            start(app)
        elif a.command == 'run':
            run_stage(app, a.work)
        elif a.command == 'close':
            close(app, a.work)
        elif a.command == 'prepare':
            prepare(app, a.job_dir, a.work)
        else:
            deliver(app, a.job_dir, a.work)
    except NotCurrent:
        say('not_current', run=a.run_id)
    except NotAccepted as e:
        say('app_did_not_take_it', run=a.run_id, what=str(e))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
