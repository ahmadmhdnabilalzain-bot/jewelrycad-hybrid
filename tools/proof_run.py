"""The proof runner: every design of a set from photo to verdict, on one or many machines (analysis/proof_plan brief 13).

    uv run python tools/proof_run.py known-set --out analysis/proof_plan/sets/known.yaml  # benchmark + recorded readings
    uv run python tools/proof_run.py run   --set <set.yaml> --shard 1/2 --out jobs/proof/m1 [--only id,id] [--attempts 1]
    uv run python tools/proof_run.py merge --out jobs/proof/merged jobs/proof/m1 jobs/proof/m2
    uv run python tools/proof_run.py report jobs/proof/merged/merged.json

This scores the older automatic pipeline, not the agent that builds the pieces now (ledger #79), as the launch gate does.
The score of the agent's jobs is tools/proof_jobs.py.

Each design is a customer job: engine/retry.guarded_job (photo gate, full CAD, every check, retry and escalation), run
with the helpers of the launch gate (tools/launch_gate.py, launch_gate_local.py, gate_rules.py), never a private copy.

Failure rules: only a delivered piece that passes again from its files, inside one hour, is a pass (a photo labelled
`expect: refusal` passes only when it is declined). No result, a crash, a time-out, a memory kill, a pending render and
an unknown outcome word are failures.

The hour is judged by the job's own clock: `verified_after_s` (photo to verified STL) plus the generation time of the
cached sketch. Pictures may follow it, so the process is killed only after the job's own last deadline.
Each design is ordered in the size of its kind (ORDER_SIZES; a set row's `size` overrides it), written in its result.

Offline by default: recorded readings, cached 3D sketches, recorded judgments; the job may make 0 Tripo calls and API
keys are removed from its environment. The one paid step is a Tripo sketch for a design that has none: --paid AND
--budget-credits N, N being all this --out may ever spend (every sketch is reserved in <out>/spend before it is made).

Where things are, for debugging (<key> = engine tree + run options):
    <out>/results/<key>/<id>.<run>.json  the verdict of one design (a new file each time: never overwritten)
    <out>/inputs/<key>/<id>.<run>.json   its photo or sketch could not be fetched: tried again on the next run
    <out>/jobs/<key>/<id>.<run>/         its whole job folder (result.json, job/attempts/NN/job_report.json)
    <out>/logs/<key>/<id>.<run>.log      its output; the last "[job] <step> ..." line is the step that was running
    <out>/jobs/<key>/<id>.<run>/memory.json   peak GB per step, sampled (tools/proof_mem.py)
Blender (--render) is read from data/proof/bpy-venv: run `bash render/setup.sh`, then `mv render/.venv
data/proof/bpy-venv` (a venv under render/ counts as an uncommitted engine file: nothing would be resumed).
One run per machine: a design may use up to --kill-gb, so two runs side by side can get each other's designs killed.
To run one design again after a fix: commit the fix (a new engine gets a new key), then `run --only <id>`.
<key> also changes with this file, with a reading file and with the environment's engine overrides.

Set file (YAML):
    designs:
      - id: CB01
        kind: ring                       # ring | bracelet | bangle | necklace | pendant | earrings
        photo: {release: r, name: n, sha256: ...} | {release: r, zip: z, sha256: ...} | {path: p, sha256: ...}
        glb:   {release: r, name: n, sha256: ...} | {path: p, sha256: ...} | null      # the cached 3D sketch
        reading: {file: analysis/understanding/readings.json, key: CB01} | null
        judgment: gate | bench | phase0b | none
        tripo_seconds: 300               # optional: generation time of the cached sketch
        size: {us: 7}                    # optional: the order size; default ORDER_SIZES[kind]
        expect: piece | refusal          # refusal: a person labelled the photo as one that must be asked again
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import statistics
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
import gate_rules as GR  # noqa: E402
from deadline import PICTURES_SECONDS  # noqa: E402
import launch_gate as G  # noqa: E402
import launch_gate_local as GL  # noqa: E402
from gate_rules import Outcome  # noqa: E402

DATA = ROOT / 'data' / 'proof'                 # downloaded inputs (gitignored)
UNDERSTANDING = 'analysis/understanding/readings.json'
BPY_PYTHON = DATA / 'bpy-venv' / 'bin' / 'python'
JUDGE_PENDING = 'no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet)'
KINDS = ('ring', 'bracelet', 'bangle', 'necklace', 'pendant', 'earrings')
CREDITS_PER_SKETCH = 40                         # one Tripo generation (analysis/benchmark/benchmark.yaml)
ALLOWED = GR.AB_OUTCOMES                        # every other outcome word is a crash (gate_rules.checked)
SECRET_ENV = re.compile(r'(API_KEY|APIKEY|TOKEN|SECRET|TRIPO_KEY)', re.I)
CAUSE_CHARS = 150
KILL_SPARE_SECONDS = 5 * 60   # the job stops itself at its deadline; a process still there this much later is killed
# the order of each kind: a ring's size is the benchmark order's, the lengths are a common adult's (engine/recommend:
# wrist 16 cm + 1.9 cm); a pendant and earrings have none
ORDER_SIZES = {'ring': G.RING_SIZE, 'bracelet': {'length_mm': 180}, 'bangle': {'length_mm': 180},
               'necklace': {'length_mm': 450}, 'pendant': {}, 'earrings': {}}
SIZE_KEYS = {'ring': {'us', 'eu', 'uk', 'id_mm'}, 'bracelet': {'length_mm', 'wrist_mm'},
             'bangle': {'length_mm', 'wrist_mm'}, 'necklace': {'length_mm'}, 'pendant': set(), 'earrings': set()}


# ---------------------------------------------------------------------------------------------------------------
# the set
# ---------------------------------------------------------------------------------------------------------------
def load_set(path: Path) -> list[dict]:
    """The designs of a set file, checked: a wrong row stops the run here, not an hour into it."""
    rows = (yaml.safe_load(Path(path).read_text()) or {}).get('designs') or []
    ids = [r.get('id') for r in rows]
    bad = [f'row {n}: no id' for n, i in enumerate(ids) if not i]
    bad += [f'{i}: listed twice' for i in sorted({i for i in ids if i and ids.count(i) > 1})]
    for r in rows:
        i = r.get('id')
        if i and not re.fullmatch(r'[\w.+-]+', str(i)):
            bad.append(f'{i}: an id holds only letters, digits, _ . + -')
        if r.get('kind') not in KINDS:
            bad.append(f"{i}: kind {r.get('kind')!r}, one of {', '.join(KINDS)}")
        if r.get('expect', 'piece') not in ('piece', 'refusal'):
            bad.append(f"{i}: expect {r.get('expect')!r}, piece or refusal")
        size = r.get('size')
        if size is not None and r.get('kind') in KINDS and not (
                isinstance(size, dict) and set(size) <= SIZE_KEYS[r['kind']] and len(size) <= 1
                and (size or r['kind'] != 'ring')
                and all(isinstance(v, (int, float)) and v > 0 for v in size.values())):
            bad.append(f"{i}: size {size!r} is not a size of a {r['kind']}")
        if not r.get('photo'):
            bad.append(f'{i}: no photo')
        for kind in ('photo', 'glb'):
            s = r.get(kind)
            if s and not GR.is_sha256(s.get('sha256')):
                bad.append(f'{i}: {kind} has no sha256 of 64 hex digits')
    if not rows:
        bad.append('no designs')
    if bad:
        raise SystemExit(f'{path}: ' + '; '.join(bad))
    return rows


def set_sha(rows: list[dict]) -> str:
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:16]


def shard_of(design_id: str, n: int) -> int:
    """1..n, fixed by the hash of the id: adding a design never moves another one to a different machine."""
    return int(hashlib.sha256(design_id.encode()).hexdigest(), 16) % n + 1


def _kind(reading_file: str, key: str, blocks: list[str]) -> str:
    """The kind the recorded reading names; a bracelet the benchmark marks as a bangle is one."""
    if 'piece.bangle' in blocks:
        return 'bangle'
    data = json.loads((ROOT / reading_file).read_text())
    rec = data.get('readings', data)[key]
    category = rec.get('design_spec', rec.get('spec', rec))['piece']['category']
    return 'earrings' if category.startswith('earring') else category


def known_set() -> list[dict]:
    """The 49 benchmark designs (analysis/launch_gate/sources.yaml) plus every recorded reading of
    analysis/understanding/readings.json that is not one of them (part C pairs; their sketch when one is cached)."""
    import launch_gate_c as C
    readings = json.loads((ROOT / UNDERSTANDING).read_text())['readings']
    pair_mesh = {r['id']: r['source'] for r in C.plan()['pairs'] if r['runnable']}
    rows = []

    def files(release, s):
        return ({'release': release, 'name': s['photo'], 'sha256': s['photo_sha256']},
                {'release': release, 'name': s['glb'], 'sha256': s['glb_sha256']})

    for d in G.plan()['designs']:
        if d['part'] != 'A':
            continue
        s = d['source']
        if s is None:
            raise SystemExit(f"{d['id']}: no entry in sources.yaml ({d['reason']})")
        reading = str(G.READINGS[s['reading']].relative_to(ROOT))
        row = {'id': d['id'], 'kind': _kind(reading, d['id'], d['blocks']), 'from': 'benchmark', 'blocks': d['blocks']}
        row['photo'], row['glb'] = files(s['release'], s)
        row['reading'] = {'file': reading, 'key': d['id']}
        row['judgment'] = s.get('judgment', 'none')
        if 'tripo_seconds' in s:
            row['tripo_seconds'] = s['tripo_seconds']
        rows.append(row)
    seen = {r['id'] for r in rows}
    for key, rec in readings.items():
        if key in seen:
            continue
        row = {'id': key, 'kind': _kind(UNDERSTANDING, key, []), 'from': 'recorded reading', 'blocks': []}
        if key in pair_mesh:
            row['photo'], row['glb'] = files(pair_mesh[key]['release'], pair_mesh[key])
        else:  # the original photo, found in the training archive by its recorded hash
            row['photo'] = {'release': 'training-data-v1', 'zip': 'training_originals.zip',
                            'sha256': rec['photo_sha256']}
            row['glb'] = None
        row['reading'] = {'file': UNDERSTANDING, 'key': key}
        row['judgment'] = 'gate' if key in pair_mesh else 'none'
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------------------------------------------
# inputs
# ---------------------------------------------------------------------------------------------------------------
class InputProblem(Exception):
    """A design's photo or sketch could not be had: the design fails with this reason."""


PHOTO_SUFFIXES = ('.jpg', '.jpeg', '.png', '.webp')


def extract_photos(archive: Path, dest: Path, only: str | None = None) -> dict[str, str]:
    """{sha256: path} of the photos in a zip and in its nested zips. Only photos are written, under their own hash, so
    no member name is trusted and no designer file of the archive reaches the disk. only: the one sha256 to write."""
    dest.mkdir(parents=True, exist_ok=True)
    found: dict[str, str] = {}

    def walk(source):
        with zipfile.ZipFile(source) as z:
            for name in z.namelist():
                suffix = Path(name).suffix.lower()
                if suffix == '.zip':
                    walk(io.BytesIO(z.read(name)))
                elif suffix in PHOTO_SUFFIXES:
                    data = z.read(name)
                    sha = hashlib.sha256(data).hexdigest()
                    if only not in (None, sha):
                        continue
                    f = dest / f'{sha}{suffix}'
                    f.write_bytes(data)
                    found[sha] = str(f)

    walk(archive)
    return found


def _zip_photo(release: str, name: str, want: str) -> Path | None:
    """The one photo of a release archive with this sha256, and no other: the archive is downloaded once."""
    work = DATA / 'archives' / Path(name).stem
    kept = [f for f in (work / 'photos').glob(f'{want}.*') if GR.file_sha256(f) == want]
    found = kept or list(extract_photos(GL.download(release, name, work), work / 'photos', want).values())
    return Path(found[0]) if found else None


def cut_out(photo: Path, rings: list) -> Path:
    """The photo with its ground taken away, as cut.png beside it. rings: the piece's outline first, then its openings, in the
    photo's pixels [[x, y], ..]. For a build that needs the cut-out where only the museum's own picture is public."""
    from PIL import Image, ImageDraw, ImageOps
    im = ImageOps.exif_transpose(Image.open(photo)).convert('RGB')        # its glow stays: the outline cuts it off
    alpha = Image.new('L', im.size)
    draw = ImageDraw.Draw(alpha)
    for ring, value in zip(rings, (255, *[0] * (len(rings) - 1))):
        draw.polygon([tuple(p) for p in ring], fill=value)
    im.putalpha(alpha)
    im.save(photo.with_name('cut.png'))
    return photo.with_name('cut.png')


def fetch_file(source: dict, dest: Path) -> Path:
    """One input file, checked against its sha256; with `outline_px` it is then cut out (`cut_out`). Holdout targets are
    refused by GL.download."""
    want = source['sha256']
    try:
        if 'path' in source:
            f = ROOT / source['path']
        elif 'url' in source:          # a piece's own photo.yaml: a public picture, fetched once
            f = dest / 'photo'
            if not f.exists():
                dest.mkdir(parents=True, exist_ok=True)
                request = urllib.request.Request(source['url'], headers={'User-Agent': 'jewelrycad-bench'})
                with urllib.request.urlopen(request, timeout=60) as answer:
                    f.write_bytes(answer.read())
        elif 'zip' in source:
            f = _zip_photo(source['release'], source['zip'], want)
            if f is None:
                raise InputProblem(f"no file with sha256 {want[:12]} in {source['zip']}")
        else:
            f = GL.download(source['release'], source['name'], dest)
        got = GR.file_sha256(f)
    except InputProblem:
        raise
    except (SystemExit, Exception) as e:  # gh, disk, archive: the reason goes into the design's result
        raise InputProblem(f'{type(e).__name__}: {getattr(e, "stderr", None) or e}'.strip()[:300]) from e
    if got != want:
        raise InputProblem(f'{f.name} is another file than the set names (sha256 {got[:12]}, expected {want[:12]})')
    return cut_out(f, source['outline_px']) if source.get('outline_px') else f


def fetch_inputs(row: dict, data: Path = DATA / 'in') -> dict:
    """{'photo': path, 'glb': path | None}."""
    dest = data / row['id']
    return {k: str(fetch_file(row[k], dest)) if row.get(k) else None for k in ('photo', 'glb')}


# ---------------------------------------------------------------------------------------------------------------
# one design, in its own process
# ---------------------------------------------------------------------------------------------------------------
def recorded_spec(row: dict) -> dict:
    r = row.get('reading')
    if not r:
        raise InputProblem('no recorded reading of the photo (offline: the live reader is not used)')
    data = json.loads((ROOT / r['file']).read_text())
    data = data.get('readings', data)
    if r['key'] not in data:
        raise InputProblem(f"no recorded reading {r['key']} in {r['file']}")
    rec = data[r['key']]
    return {r['key']: {'spec': rec.get('design_spec', rec.get('spec', rec))}}


def order_size(row: dict) -> dict:
    """What run_job takes as ring_size: the row's own size, else the default of its kind."""
    return dict(row['size'] if row.get('size') is not None else ORDER_SIZES[row['kind']])


def ladder_limits(options: dict) -> dict:
    """--attempts N: the customer's retry ladder cut to N attempts and no escalation; without it, the whole ladder."""
    n = options.get('attempts')
    return {} if n is None else {'max_attempts': n, 'escalate': False}


def run_design(row: dict, inputs: dict, out: Path, run: dict, options: dict, guarded=None,
               recheck=G.recheck_delivery) -> dict:
    """The customer job of one design → its result (also <out>/result.json, written first as `crashed`)."""
    import retry
    import understand as U
    out.mkdir(parents=True, exist_ok=True)
    res = {'id': row['id'], 'kind': row['kind'], 'order_size': order_size(row), 'run': run}
    GR.write_json(out / 'result.json', res | {'outcome': Outcome.CRASHED, 'reason': 'the run ended before a verdict'})
    t0 = time.time()
    try:
        key = (row.get('reading') or {}).get('key', row['id'])
        reader = U.RecordedProvider(recorded_spec(row))
        vision, vision_words = G.design_judge(row['id'], {'judgment': row.get('judgment', 'none')}, 'recorded')
        job_kwargs, conditions = GR.job_conditions('recorded', 'recorded', dict(GR.CAD_JOB))
        calls = 1 if options['paid'] and not inputs['glb'] else 0
        stone = G.pick_stone(reader.read(None, key=key))
        rep = (guarded or retry.guarded_job)(
            Path(inputs['photo']), order_size(row), G.KARAT, G.WEIGHT, stone, out / 'job',
            glb=Path(inputs['glb']) if inputs['glb'] else None, vision=vision, vision_key=row['id'],
            max_tripo_calls=calls, escalation_tripo_calls=0, max_seconds=GR.NEW_ATTEMPT_SECONDS,
            record_regression=False, final_render=options['render'], spec_key=key,
            detail_reading=G.detail_reading_for(row['id']), understand_provider=reader, design=row['id'],
            blocks=row.get('blocks') or [], **ladder_limits(options), **job_kwargs)
        outcome = G.DELIVERED_AS.get(rep['status'], Outcome.ESCALATED)
        res |= {'status': rep['status'], 'failing': rep.get('failing', []), 'reasons': rep.get('reasons', {}),
                'stone_type': stone, 'conditions': conditions | {'judge_words': vision_words},
                'tripo_credits': (rep.get('tripo') or {}).get('credits', 0)}
        res['verified_after_s'], res['stopped'] = rep.get('verified_after_s'), rep.get('stopped')
        took = time.time() - t0 if res['verified_after_s'] is None else res['verified_after_s']
        outcome, res['times'] = GR.timed_outcome(outcome, took, row.get('tripo_seconds'))
        if outcome in (Outcome.PASS, Outcome.OVER_TIME):
            res['delivery'] = recheck(out / 'job')
            if res['delivery']['problems']:
                outcome = Outcome.BAD_DELIVERY
                res['reason'] = '; '.join(res['delivery']['problems'])
        res['outcome'] = outcome
    except InputProblem as e:
        res |= {'outcome': Outcome.NOT_RUNNABLE, 'reason': str(e)}
    except Exception as e:  # the engine or this runner broke: a failure of the design, named
        res |= {'outcome': Outcome.CRASHED, 'reason': f'{type(e).__name__}: {e}'[:400]}
    res['seconds'] = round(time.time() - t0, 1)
    GR.write_json(out / 'result.json', res)
    return res


def child_env(paid: bool, env: dict | None = None) -> dict:
    """The design process's environment. Offline: no API key or token reaches it, so no paid call can be made."""
    env = dict(os.environ if env is None else env)
    if not paid:  # and no shared sketch cache: an offline run sees the set's own sketches only
        env = {k: v for k, v in env.items() if not SECRET_ENV.search(k)} | {'TRIPO_CACHE': 'off'}
    return env | {'PYTHONUNBUFFERED': '1', 'MALLOC_ARENA_MAX': env.get('MALLOC_ARENA_MAX', '2'),
                  'JEWELRY_MODELS': env.get('JEWELRY_MODELS', str(DATA / 'models'))}


def child_command(spec_file: Path) -> list[str]:
    return [sys.executable, str(Path(__file__).resolve()), '_child', str(spec_file)]


def launch(row: dict, inputs: dict, out: Path, log: Path, run: dict, options: dict, command=child_command) -> dict:
    """run_design in a child process under the time and memory limits; a killed or broken child is still a result."""
    out.mkdir(parents=True, exist_ok=True)
    log.parent.mkdir(parents=True, exist_ok=True)
    spec = out / 'child.json'
    GR.write_json(spec, {'row': row, 'inputs': inputs, 'out': str(out), 'run': run, 'options': options})
    m = GL.watch(command(spec), child_env(options['paid']), log, options['mem_cap_gb'], options['kill_gb'],
                 options['time_limit'])
    res = GL.child_result(row['id'], out, m, run)
    res = GR.checked(res, ALLOWED) | {'kind': row['kind'], 'order_size': order_size(row), 'seconds': m['seconds'],
                                     'peak_rss_gb': m['peak_rss_gb'], 'step_peak_gb': _read_json(out / 'memory.json')}
    res.update(diagnose(row, res, out / 'job', log))
    return res


# ---------------------------------------------------------------------------------------------------------------
# why it failed, and where the time went
# ---------------------------------------------------------------------------------------------------------------
def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def running_step(log: Path) -> str | None:
    """The step a killed job was in: the last '[job] <step> ...' without a '[job] <step>: ...' after it."""
    try:
        text = log.read_text(errors='replace')
    except OSError:
        return None
    step = None
    for line in text.splitlines():
        if m := re.match(r'\[job\] (\w+) \.\.\.$', line):
            step = m[1]
        elif (m := re.match(r'\[job\] (\w+):', line)) and m[1] == step:
            step = None
    return step


def one_line(cause) -> str:
    if isinstance(cause, dict):
        cause = cause.get('why') or cause.get('error') or cause.get('reason') or json.dumps(cause, default=str)
    if isinstance(cause, list):
        cause = '; '.join(map(str, cause))
    text = ' '.join(str(cause).replace(str(ROOT) + '/', '').split())
    return text[:CAUSE_CHARS] + ('…' if len(text) > CAUSE_CHARS else '')


def first_failure(job_dir: Path) -> tuple[str, str] | None:
    """(step, cause) of the first attempt: its first failed step, else why the CAD path stopped, else its first
    failing check."""
    a0 = _read_json(job_dir / 'attempts' / '00' / 'job_report.json')
    if a0.get('status') == 'declined':
        return 'photo_gate', one_line(a0.get('requests'))
    for s in a0.get('steps', []):
        if s.get('step') == 'image_to_3d' and a0.get('sketch'):
            continue  # the piece was designed without a sketch: its want is not why it failed
        if s.get('status') == 'failed' or s.get('verdict') == 'fail':
            return s['step'], one_line(s.get('report'))
    if esc := a0.get('cad_escalation'):
        return esc.get('step') or 'cad_intent', one_line(esc.get('why'))
    if a0.get('error'):
        return 'job', one_line(a0['error'])
    for attempt in _read_json(job_dir / 'job_report.json').get('attempts', []):
        v = attempt.get('verify') or {}
        if failing := v.get('failing'):
            # 'job' only because nobody judged the build is no defect of the piece: a failing check names one
            if failing[0] == 'job' and judge_pending(a0):
                if len(failing) == 1:
                    return 'compare', JUDGE_PENDING
                failing = failing[1:]
            return f'verify:{failing[0]}', one_line((v.get('checks') or {}).get(failing[0], {}).get('reason'))
    return None


def judge_pending(report: dict) -> bool:
    """Whether the only unfinished steps of an attempt are comparisons still waiting for their judge."""
    sketchless = bool(report.get('sketch'))
    odd = [s for s in report.get('steps', []) if s.get('status') in ('stub', 'missing', 'failed')
           and not (sketchless and s.get('step') == 'image_to_3d')]
    return bool(odd) and all(s['step'].startswith('compare') and 'PENDING' in str(s.get('report')) for s in odd)


def step_seconds(job_dir: Path) -> dict[str, float]:
    """Seconds per step, summed over every attempt."""
    total: dict[str, float] = {}
    for f in sorted(job_dir.glob('attempts/*/job_report.json')):
        for s in _read_json(f).get('steps', []):
            total[s['step']] = round(total.get(s['step'], 0) + float(s.get('seconds') or 0), 2)
    return total


def diagnose(row: dict, res: dict, job_dir: Path, log: Path) -> dict:
    """{'step_seconds', 'failing_step', 'cause'} (the last two None for a pass)."""
    out = {'step_seconds': step_seconds(job_dir), 'failing_step': None, 'cause': None}
    if not is_failure(row, res):
        return out
    outcome, reason = res.get('outcome'), res.get('reason')
    if outcome == Outcome.NOT_RUNNABLE:
        step, cause = 'inputs', one_line(reason)
    elif outcome == Outcome.CRASHED or (outcome == Outcome.OVER_TIME and reason):  # the process did not finish
        step, cause = running_step(log) or 'job', one_line(reason)
        if str(reason).endswith('exited -9 before writing its result'):  # a kill this runner did not make
            cause += ' (killed by the system, most likely out of memory: check what else ran on the machine)'
    elif outcome == Outcome.BAD_DELIVERY:
        step, cause = 'delivery', one_line(reason)
    elif outcome == Outcome.OVER_TIME:
        step, cause = 'time', 'delivered after the one-hour limit'
    elif row.get('expect') == 'refusal':
        step, cause = 'photo_gate', f'a photo that must be refused was accepted ({outcome})'
    elif outcome == Outcome.RENDER_PENDING:  # an attempt passed every other check: earlier attempts are not the cause
        step, cause = 'render', 'render checks pending: the piece was not rendered'
    else:
        step, cause = first_failure(job_dir) or \
            ('job', one_line(reason or res.get('stopped') or f'{outcome} without a failing step'))
        if step == 'image_to_3d' and not row.get('glb'):
            cause = 'no cached 3D sketch of this photo (offline: none is generated)'
    return out | {'failing_step': step, 'cause': cause}


def is_failure(row: dict, res: dict | None) -> bool:
    want = Outcome.DECLINED_PHOTO if row.get('expect') == 'refusal' else Outcome.PASS
    return res is None or res.get('outcome') != want


# ---------------------------------------------------------------------------------------------------------------
# run one shard
# ---------------------------------------------------------------------------------------------------------------
def files_digest(paths) -> str:
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(f'{p}:{GR.file_sha256(ROOT / p) if (ROOT / p).is_file() else "missing"};'.encode())
    return h.hexdigest()[:16]


def options_of(a, rows: list[dict]) -> dict:
    """Everything besides the engine and the set that can change a verdict."""
    import render
    if a.paid != (a.budget_credits is not None):
        raise SystemExit('a paid step needs both --paid and --budget-credits N')
    readings = {r['reading']['file'] for r in rows if r.get('reading')}
    limit = a.time_limit
    if limit is None:
        limit = GR.LIMIT_SECONDS + (PICTURES_SECONDS if a.render else 0) + KILL_SPARE_SECONDS
    if a.render and render.find_blender() is None:
        raise SystemExit('--render: no Blender found (bash render/setup.sh installs it)')
    if a.attempts is not None and a.attempts < 1:
        raise SystemExit('--attempts: at least 1')
    return {'attempts': a.attempts, 'render': a.render, 'paid': a.paid, 'time_limit': limit, 'mem_cap_gb': a.mem_cap_gb,
            'kill_gb': a.kill_gb, 'runner': files_digest([Path(__file__).resolve(), ROOT / 'tools' / 'proof_mem.py']),
            'readings': files_digest(readings), 'overrides': GR.overrides()}


def result_key(identity: GR.RunIdentity, options: dict) -> str:
    digest = hashlib.sha256(json.dumps(options, sort_keys=True).encode()).hexdigest()[:8]
    return f'{identity.engine_tree}-{digest}' + (f'-dirty-{identity.nonce}' if identity.dirty else '')


def reserve_sketch(out: Path, design_id: str, nonce: str, budget_credits: int) -> bool:
    """One sketch's credits, written down before the job can spend them: a killed job, a new engine or a resumed run
    never gives them back."""
    spent = sum(_read_json(f).get('credits', CREDITS_PER_SKETCH) for f in out.glob('spend/*.json'))
    if budget_credits - spent < CREDITS_PER_SKETCH:
        return False
    GR.write_json(out / 'spend' / f'{design_id}.{nonce}.json', {'credits': CREDITS_PER_SKETCH})
    return True


def run_shard(rows: list[dict], shard: tuple[int, int], out: Path, options: dict, *, identity: GR.RunIdentity,
              budget_credits: int = 0, only: str = '', fetch=fetch_inputs, launcher=launch) -> dict[str, dict]:
    """Every design of the shard that has no verdict for this engine and these options yet → {id: result}."""
    i, n = shard
    mine = [r for r in rows if shard_of(r['id'], n) == i]
    if only:
        want = only.replace(',', ' ').split()
        unknown = sorted(set(want) - {r['id'] for r in rows})
        if unknown:
            raise SystemExit(f"--only: not in the set: {', '.join(unknown)}")
        mine = [r for r in mine if r['id'] in want]
    key, sha = result_key(identity, options), set_sha(rows)
    results_dir = out / 'results' / key
    done = {r['id']: r for r in map(_read_json, sorted(results_dir.glob('*.json')))}
    other = sorted({d.get('set_sha') for d in done.values()} - {sha})
    if other:
        raise SystemExit(f'{results_dir}: results of another set file ({other}): choose another --out')
    GR.write_json(out / 'sets' / f'{sha}.json', rows)  # merge and report need the rows of designs without a result
    print(f"shard {i}/{n}: {len(mine)} designs, {sum(r['id'] in done for r in mine)} done, engine "
          f"{identity.engine_sha[:9]}{' (dirty: nothing is resumed)' if identity.dirty else ''}", flush=True)
    got: dict[str, dict] = {}
    for row in mine:
        d = row['id']
        if d in done:
            got[d] = done[d]
            continue
        run = identity.as_dict()
        stamp = {'set_sha': sha, 'key': key, 'options': options}
        try:
            inputs = fetch(row)
        except InputProblem as e:  # often passing (network): not a verdict, so the next run fetches again
            res = {'id': d, 'kind': row['kind'], 'outcome': Outcome.NOT_RUNNABLE, 'run': run, 'seconds': 0.0,
                   'peak_rss_gb': 0.0, 'reason': str(e), 'step_seconds': {}, 'failing_step': 'inputs',
                   'cause': one_line(e), 'order_size': order_size(row), 'step_peak_gb': {}} | stamp
            GR.write_json(out / 'inputs' / key / f'{d}.{identity.nonce}.json', res)
        else:
            paid = options['paid'] and not row.get('glb') and reserve_sketch(out, d, identity.nonce, budget_credits)
            res = launcher(row, inputs, out / 'jobs' / key / f'{d}.{identity.nonce}',
                           out / 'logs' / key / f'{d}.{identity.nonce}.log', run, options | {'paid': paid}) | stamp
            GR.write_json(results_dir / f'{d}.{identity.nonce}.json', res)
        got[d] = res
        print(f"{d}: {res['outcome']} {res.get('failing_step') or ''} {res.get('cause') or ''} | "
              f"{res['seconds']:.0f} s, peak {res['peak_rss_gb']:.2f} GB", flush=True)
    return got


# ---------------------------------------------------------------------------------------------------------------
# merge and report
# ---------------------------------------------------------------------------------------------------------------
def merge(dirs: list[Path], engine: str | None = None) -> dict:
    """The results of several --out folders of one set and one key (engine and options). A design with two results
    keeps the failing, worse one; a design with none stays in the set and counts as a failure."""
    def read(folder: str) -> list[dict]:
        files = [f for d in dirs for f in sorted(Path(d).glob(f'{folder}/*/*.json'))]
        return [GR.checked(json.loads(f.read_text()), ALLOWED) for f in files
                if not engine or f.parent.name.startswith(engine)]

    results, unfetched = read('results'), read('inputs')
    if not results + unfetched:
        raise SystemExit(f'no results in {", ".join(map(str, dirs))}')
    groups = sorted({(r['set_sha'], r['key']) for r in results + unfetched})
    if len(groups) > 1:
        raise SystemExit('results of different sets, engines or options; pick one with --engine <key>:\n  '
                         + '\n  '.join(f'set {s}, key {k}' for s, k in groups))
    sha, key = groups[0]
    rows_file = next((f for d in dirs if (f := Path(d) / 'sets' / f'{sha}.json').exists()), None)
    if rows_file is None:
        raise SystemExit(f'no set {sha} under {", ".join(map(str, dirs))}')
    rows = json.loads(rows_file.read_text())
    row_of = {r['id']: r for r in rows}
    by_id: dict[str, list[dict]] = {}
    for r in results:
        by_id.setdefault(r['id'], []).append(r)
    for r in unfetched:  # a fetch failure stands only while no run got a verdict
        if not any(v['id'] == r['id'] for v in results):
            by_id[r['id']] = [r]
    chosen = {i: min(rs, key=lambda r: (not is_failure(row_of[i], r), GR.SEVERITY[r['outcome']]))
              for i, rs in sorted(by_id.items())}
    every = results + unfetched
    return {'set_sha': sha, 'key': key, 'engine_sha': sorted({r['run']['engine_sha'] for r in every}),
            'dirty': any(r['run']['dirty'] for r in every), 'options': every[0]['options'], 'designs': rows,
            'results': chosen}


def _cell(text) -> str:
    return str(text or '').replace('|', '/')


def size_words(size: dict) -> str:
    return ', '.join(f'{k} {v}' for k, v in size.items()) or 'no size'


def peak_words(res: dict) -> str:
    """The design's peak memory and the step it was reached in."""
    total, steps = res.get('peak_rss_gb', ''), res.get('step_peak_gb') or {}
    return f'{total} ({max(steps, key=steps.get)})' if steps else str(total)


def cause_group(cause: str) -> str:
    """The cause without its numbers, so that one cause on many designs is one line."""
    return re.sub(r'-?\d+(\.\d+)?', 'N', cause)


def report_md(m: dict) -> str:
    rows, results = m['designs'], m['results']
    none = {'outcome': 'no result', 'failing_step': 'no result', 'cause': 'no result: not run or the run was lost'}
    got = {r['id']: results.get(r['id'], none) for r in rows}
    failed = [r for r in rows if is_failure(r, results.get(r['id']))]
    o = m['options']
    L = ['# Proof run', '',
         f"**{len(rows) - len(failed)} of {len(rows)} designs pass, {len(failed)} fail.** Engine "
         f"{', '.join(s[:9] for s in m['engine_sha'])} (key {m['key']}{', DIRTY' if m['dirty'] else ''}), "
         f"set {m['set_sha']}.", '',
         f"Conditions: recorded readings and judgments, cached 3D sketches, {'PAID sketches allowed' if o['paid'] else 'no paid call'}; "
         f"renders {'on' if o['render'] else 'OFF (render checks stay pending: nothing can pass)'}; "
         f"{'the whole retry ladder' if o.get('attempts') is None else str(o['attempts']) + ' attempt(s), no escalation'}; "
         f"one hour judged on the job's clock, process killed after {o['time_limit']:.0f} s or {o['kill_gb']} GB.", '',
         '## By kind', '', '| Kind | Designs | Pass | Fail |', '|---|---|---|---|']
    for k in KINDS:
        of = [r for r in rows if r['kind'] == k]
        bad = sum(r in failed for r in of)
        L.append(f'| {k} | {len(of)} | {len(of) - bad} | {bad} |')
    groups: dict[tuple[str, str], list[str]] = {}
    for r in failed:
        g = got[r['id']]
        groups.setdefault((g.get('failing_step') or 'job', cause_group(g.get('cause') or str(g['outcome']))),
                          []).append(r['id'])
    L += ['', '## Failures by cause (most designs blocked first)', '', '| Designs | First failing step | Cause | Ids |',
          '|---|---|---|---|']
    for (step, cause), ids in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        L.append(f"| {len(ids)} | {step} | {_cell(cause)} | {', '.join(ids)} |")
    checks: dict[str, list[str]] = {}
    for r in failed:
        for check in got[r['id']].get('failing') or []:
            checks.setdefault(check, []).append(r['id'])
    L += ['', '## Every failing check of the closest attempt', '',
          'A design fails on all of these, not only on its first. `job`: a step did not finish (offline, often the '
          'photo-vs-CAD judge).', '', '| Designs | Check | Ids |', '|---|---|---|']
    for check, ids in sorted(checks.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        L.append(f"| {len(ids)} | {check} | {', '.join(ids)} |")
    for k in KINDS:
        of = [r for r in rows if r['kind'] == k]
        if not of:
            continue
        L += ['', f'## {k.capitalize()}', '',
              '| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |',
              '|---|---|---|---|---|---|---|---|']
        for r in of:
            g = got[r['id']]
            L.append(f"| {r['id']} | {size_words(order_size(r))} | {g['outcome']} | {g.get('failing_step') or ''} | "
                     f"{_cell(g.get('cause'))} | {', '.join(g.get('failing') or [])} | {g.get('seconds', '')} | {peak_words(g)} |")
    times: dict[str, list[float]] = {}
    peaks: dict[str, float] = {}
    for res in results.values():
        for step, s in (res.get('step_seconds') or {}).items():
            times.setdefault(step, []).append(s)
        for step, gb in (res.get('step_peak_gb') or {}).items():
            peaks[step] = max(gb, peaks.get(step, 0))
    L += ['', '## Time and memory per step', '',
          'Seconds: all attempts of a design summed. Peak GB: of the whole process tree while the step ran, sampled '
          '(a step shorter than the sampling period has none).', '',
          '| Step | Designs | Median s | Max s | Peak GB |', '|---|---|---|---|---|']
    for step in sorted({*times, *peaks}, key=lambda k: (-max(times.get(k, [0])), k)):
        ss = times.get(step)
        L.append(f"| {step} | {len(ss or [])} | {f'{statistics.median(ss):.1f}' if ss else ''} | "
                 f"{f'{max(ss):.1f}' if ss else ''} | {peaks.get(step, '')} |")
    return '\n'.join(L) + '\n'


# ---------------------------------------------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    k = sub.add_parser('known-set', help='write the set of the benchmark designs and the recorded readings')
    k.add_argument('--out', type=Path, required=True)
    r = sub.add_parser('run', help='one shard of a set')
    r.add_argument('--set', type=Path, required=True)
    r.add_argument('--shard', default='1/1')
    r.add_argument('--out', type=Path, required=True)
    r.add_argument('--only', default='')
    r.add_argument('--attempts', type=int, help='attempts per design, without escalation (default: the whole ladder)')
    r.add_argument('--render', action='store_true',
                   help='check renders, render checks and catalogue pictures (needs Blender: render/setup.sh)')
    r.add_argument('--paid', action='store_true', help='allow Tripo sketches; needs --budget-credits')
    r.add_argument('--budget-credits', type=int, help='Tripo credits this --out may spend in total')
    r.add_argument('--time-limit', type=float, help='kill after this many seconds (default: past the job\'s deadline)')
    r.add_argument('--mem-cap-gb', type=float, default=13.0)
    r.add_argument('--kill-gb', type=float, default=14.0)
    g = sub.add_parser('merge', help='join the results of several --out folders and write the report')
    g.add_argument('dirs', type=Path, nargs='+')
    g.add_argument('--out', type=Path, required=True)
    g.add_argument('--engine', help='which results when the folders hold several engines or options (results/<key>)')
    p = sub.add_parser('report', help='print the report of a merged.json')
    p.add_argument('merged', type=Path)
    c = sub.add_parser('_child')
    c.add_argument('spec', type=Path)
    a = ap.parse_args(argv)
    if BPY_PYTHON.exists():
        os.environ.setdefault('JEWELRY_BPY_PYTHON', str(BPY_PYTHON))

    if a.cmd == '_child':
        import faulthandler
        faulthandler.enable()  # a native crash (OCC) leaves its Python stack in the design's log
        s = json.loads(a.spec.read_text())
        out = Path(s['out'])
        subprocess.Popen([sys.executable, str(ROOT / 'tools' / 'proof_mem.py'), str(os.getpid()), str(out / 'job'),
                          str(out / 'memory.json')])
        run_design(s['row'], s['inputs'], Path(s['out']), s['run'], s['options'])
    elif a.cmd == 'known-set':
        rows = known_set()
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text('# Written by `tools/proof_run.py known-set`: do not edit by hand.\n'
                         + yaml.safe_dump({'schema_version': 1, 'designs': rows}, sort_keys=False, width=200))
        print(f'{a.out}: {len(rows)} designs')
    elif a.cmd == 'run':
        rows = load_set(a.set)
        run_shard(rows, GL.parse_shard(a.shard), a.out.resolve(), options_of(a, rows), identity=GR.identity(),
                  budget_credits=a.budget_credits or 0, only=a.only)
    elif a.cmd == 'merge':
        merged = merge(a.dirs, a.engine)
        GR.write_json(a.out / 'merged.json', merged)
        (a.out / 'REPORT.md').write_text(report_md(merged))
        print(f"{a.out / 'REPORT.md'}: {len(merged['results'])} of {len(merged['designs'])} designs have a result")
    else:
        print(report_md(json.loads(a.merged.read_text())), end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
